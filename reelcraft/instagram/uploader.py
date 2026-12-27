"""4-step resumable Instagram Reels uploader via Meta Graph API and `rupload.facebook.com`."""

import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from reelcraft.instagram.auth import IG_GRAPH_API_VERSION
from reelcraft.publish_common import (
    build_no_redirect_opener,
    compute_file_fingerprint,
    compute_metadata_hash,
    redact_secret,
    validate_https_url,
    write_secure_json,
)

ALLOWED_IG_UPLOAD_HOSTS = ("rupload.facebook.com", ".facebook.com", ".instagram.com")
DEFAULT_UPLOAD_CHUNK_SIZE = 8 * 1024 * 1024  # 8 MiB
DEFAULT_SESSION_CACHE_DIR = Path.home() / ".cache" / "reelcraft" / "instagram" / "sessions"
CONTAINER_TTL_SEC = 20 * 3600  # Meta containers expire after 24h; refresh proactively at 20h


def _validate_upload_uri(upload_uri: str, label: str = "rupload uri") -> str:
    return validate_https_url(upload_uri, label, allowed_host_suffixes=ALLOWED_IG_UPLOAD_HOSTS)


def session_checkpoint_path(video_path: Path, session_dir: Path = DEFAULT_SESSION_CACHE_DIR) -> Path:
    """Return the deterministic checkpoint file path for an Instagram Reel upload."""
    key = hashlib.sha256(str(Path(video_path).resolve()).encode("utf-8")).hexdigest()[:24]
    return Path(session_dir).expanduser() / f"upload_{key}.json"


def _parse_iso_utc(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    text = str(raw).strip()
    normalized = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def save_session_checkpoint(
    checkpoint_path: Path,
    *,
    container_id: str,
    upload_uri: str,
    file_fingerprint: str,
    metadata_hash: str,
    video_path: Path,
    created_at: Optional[datetime] = None,
) -> dict:
    """Persist an in-progress Instagram container checkpoint with `0600` permissions."""
    now = (created_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    payload = {
        "container_id": str(container_id),
        "upload_uri": _validate_upload_uri(upload_uri, "upload_uri"),
        "file_fingerprint": str(file_fingerprint),
        "metadata_hash": str(metadata_hash),
        "video_path": str(Path(video_path).resolve()),
        "created_at": now.isoformat(),
    }
    write_secure_json(checkpoint_path, payload)
    return payload


def clear_session_checkpoint(checkpoint_path: Path) -> None:
    """Remove an Instagram upload checkpoint if present."""
    Path(checkpoint_path).expanduser().unlink(missing_ok=True)


def load_session_checkpoint(
    checkpoint_path: Path,
    *,
    file_fingerprint: str,
    metadata_hash: str,
    now_utc: Optional[datetime] = None,
) -> Optional[dict]:
    """Load checkpoint if valid, matching fingerprint/metadata, and younger than `CONTAINER_TTL_SEC`."""
    path = Path(checkpoint_path).expanduser()
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        clear_session_checkpoint(path)
        return None
    if not isinstance(data, dict):
        clear_session_checkpoint(path)
        return None

    if data.get("file_fingerprint") != file_fingerprint or data.get("metadata_hash") != metadata_hash:
        clear_session_checkpoint(path)
        return None

    created_dt = _parse_iso_utc(data.get("created_at"))
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if created_dt is None or (now - created_dt).total_seconds() >= CONTAINER_TTL_SEC:
        clear_session_checkpoint(path)
        return None

    container_id = str(data.get("container_id") or "").strip()
    upload_uri = str(data.get("upload_uri") or "").strip()
    if not container_id or not upload_uri:
        clear_session_checkpoint(path)
        return None
    try:
        _validate_upload_uri(upload_uri, "upload_uri")
    except ValueError:
        clear_session_checkpoint(path)
        return None
    return data


class _ChunkedOffsetReader:
    """Streaming iterable reader starting at `offset` with exact `__len__` for `Content-Length`."""

    def __init__(
        self,
        video_path: Path,
        offset: int,
        total_size: int,
        chunk_size: int = DEFAULT_UPLOAD_CHUNK_SIZE,
        on_progress: Optional[Callable[[int, int, float], None]] = None,
    ):
        self._path = Path(video_path)
        self._offset = max(0, int(offset))
        self._total_size = int(total_size)
        self._chunk_size = max(1, int(chunk_size))
        self._remaining = max(0, self._total_size - self._offset)
        self._on_progress = on_progress

    def __len__(self) -> int:
        return max(0, self._total_size - self._offset)

    def __iter__(self):
        t0 = time.monotonic()
        sent_from_offset = 0
        with open(self._path, "rb") as fh:
            fh.seek(self._offset)
            while self._remaining > 0:
                buf = fh.read(min(self._chunk_size, self._remaining))
                if not buf:
                    break
                n = len(buf)
                self._remaining -= n
                sent_from_offset += n
                if self._on_progress is not None:
                    elapsed = max(time.monotonic() - t0, 0.001)
                    speed_mb_s = (sent_from_offset / (1024.0 * 1024.0)) / elapsed
                    self._on_progress(self._offset + sent_from_offset, self._total_size, speed_mb_s)
                yield buf


def _graph_request_json(
    url: str,
    *,
    access_token: str,
    method: str = "GET",
    json_body: Optional[dict] = None,
    timeout: float = 30.0,
) -> dict:
    validated_url = validate_https_url(url, "Instagram Graph URL")
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }
    data = None
    if json_body is not None:
        data = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(validated_url, data=data, method=method, headers=headers)
    try:
        with build_no_redirect_opener().open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        try:
            raw_err = exc.read().decode("utf-8", errors="replace").strip()
        finally:
            exc.close()
        err_body = redact_secret(raw_err, access_token)
        safe_url = redact_secret(validated_url, access_token)
        raise RuntimeError(f"Instagram Graph API 錯誤 HTTP {exc.code} ({safe_url})：{err_body}") from None
    except urllib.error.URLError as exc:
        safe_reason = redact_secret(str(exc.reason), access_token)
        safe_url = redact_secret(validated_url, access_token)
        raise RuntimeError(f"Instagram Graph API 連線失敗 ({safe_url})：{safe_reason}") from None

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Instagram Graph API 回應非 JSON：{redact_secret(raw, access_token)[:300]}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError(f"Instagram Graph API 回應格式異常：{type(parsed).__name__}")
    return parsed


def _session_parts(session: dict) -> tuple[str, str, str]:
    token = str(session.get("access_token") or "").strip()
    user_id = str(session.get("user_id") or "").strip()
    base = validate_https_url(
        str(session.get("graph_base_url") or "https://graph.facebook.com").strip().rstrip("/"),
        "graph_base_url",
    ).rstrip("/")
    if not token:
        raise ValueError("Instagram session 缺少 `access_token`。")
    if not user_id:
        raise ValueError("Instagram session 缺少 `user_id`。")
    return token, user_id, base


def _build_init_payload(*, caption: str, thumb_offset_ms: int, share_to_feed: bool = True) -> dict:
    return {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": str(caption or ""),
        "thumb_offset": int(thumb_offset_ms),
        "share_to_feed": bool(share_to_feed),
    }


def init_reels_container(
    session: dict,
    *,
    caption: str,
    thumb_offset_ms: int,
    share_to_feed: bool = True,
    timeout: float = 30.0,
) -> dict:
    """Step 1: Create a resumable Instagram Reels media container and return `{id, uri}`."""
    token, user_id, base = _session_parts(session)
    url = f"{base}/{IG_GRAPH_API_VERSION}/{urllib.parse.quote(user_id, safe='')}/media"
    payload = _build_init_payload(caption=caption, thumb_offset_ms=thumb_offset_ms, share_to_feed=share_to_feed)
    res = _graph_request_json(url, access_token=token, method="POST", json_body=payload, timeout=timeout)

    container_id = str(res.get("id") or "").strip()
    upload_uri = str(res.get("uri") or "").strip()
    if not container_id or not upload_uri:
        safe = redact_secret(json.dumps(res, ensure_ascii=False), token)
        raise RuntimeError(f"建立 Reels 容器缺少 `id` 或 `uri`：{safe}")
    _validate_upload_uri(upload_uri, "rupload uri")
    return {"id": container_id, "uri": upload_uri}


def query_rupload_offset(upload_uri: str, access_token: str, *, timeout: float = 30.0) -> int:
    """Query the byte offset already received by `rupload.facebook.com` for an upload URI."""
    validated_uri = _validate_upload_uri(upload_uri, "rupload uri")
    req = urllib.request.Request(
        validated_uri,
        method="GET",
        headers={"Authorization": f"OAuth {access_token}"},
    )
    try:
        with build_no_redirect_opener().open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        if isinstance(data, dict) and data.get("offset") is not None:
            return max(0, int(data["offset"]))
    except (urllib.error.HTTPError, urllib.error.URLError, json.JSONDecodeError, ValueError):
        return 0
    return 0


def upload_video_to_rupload(
    video_path: Path,
    upload_uri: str,
    access_token: str,
    *,
    offset: int = 0,
    chunk_size: int = DEFAULT_UPLOAD_CHUNK_SIZE,
    timeout: float = 600.0,
) -> dict:
    """Step 2: Stream local MP4 bytes from `offset` to `rupload.facebook.com` with explicit `Content-Length`."""
    path = Path(video_path)
    validated_uri = _validate_upload_uri(upload_uri, "rupload uri")
    file_size = path.stat().st_size
    eff_offset = max(0, min(int(offset), file_size))
    content_length = file_size - eff_offset

    if content_length == 0:
        return {"success": True, "message": "Already fully uploaded.", "offset": file_size}

    def _log_progress(sent: int, total: int, speed_mb_s: float) -> None:
        pct = (sent * 100.0 / total) if total > 0 else 100.0
        sent_mb = sent / (1024.0 * 1024.0)
        total_mb = total / (1024.0 * 1024.0)
        eta_s = int(max(0.0, (total - sent) / (1024.0 * 1024.0)) / speed_mb_s) if speed_mb_s > 0 else 0
        print(
            f"  上傳進度：{sent_mb:.1f}/{total_mb:.1f} MB ({pct:5.1f}%) | {speed_mb_s:.1f} MB/s | 預估剩餘 {eta_s}s",
            flush=True,
        )

    reader = _ChunkedOffsetReader(
        path,
        eff_offset,
        file_size,
        chunk_size=chunk_size,
        on_progress=_log_progress,
    )
    req = urllib.request.Request(
        validated_uri,
        data=reader,
        method="POST",
        headers={
            "Authorization": f"OAuth {access_token}",
            "offset": str(eff_offset),
            "file_size": str(file_size),
            "Content-Length": str(content_length),
            "Content-Type": "application/octet-stream",
        },
    )
    try:
        with build_no_redirect_opener().open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        try:
            raw_err = exc.read().decode("utf-8", errors="replace").strip()
        finally:
            exc.close()
        err_body = redact_secret(raw_err, access_token)
        err = RuntimeError(f"rupload 上傳失敗 HTTP {exc.code}：{err_body}")
        err.http_code = exc.code  # type: ignore[attr-defined]
        raise err from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"rupload 連線失敗：{redact_secret(str(exc.reason), access_token)}") from None

    try:
        parsed = json.loads(raw) if raw.strip() else {"success": True}
    except json.JSONDecodeError:
        parsed = {"success": True, "raw": redact_secret(raw, access_token)[:300]}
    return parsed if isinstance(parsed, dict) else {"success": True, "raw": parsed}


def get_container_status(container_id: str, session: dict, *, timeout: float = 30.0) -> dict:
    """Query Instagram media container processing status."""
    token, _, base = _session_parts(session)
    cid = urllib.parse.quote(str(container_id).strip(), safe="")
    url = f"{base}/{IG_GRAPH_API_VERSION}/{cid}?fields=status_code,status"
    return _graph_request_json(url, access_token=token, method="GET", timeout=timeout)


def wait_for_container_processing(
    container_id: str,
    session: dict,
    *,
    timeout_sec: float = 300.0,
    poll_interval: float = 5.0,
) -> dict:
    """Step 3: Poll container `status_code` until `FINISHED`, failing fast on `ERROR`/`EXPIRED`."""
    deadline = time.monotonic() + float(timeout_sec)
    last_code: Optional[str] = None
    interval = max(0.1, float(poll_interval))

    while True:
        info = get_container_status(container_id, session)
        code = str(info.get("status_code") or "").upper()
        if code != last_code:
            print(f"  [轉檔狀態] container={container_id} status_code={code or '?'}", flush=True)
            last_code = code
        if code == "FINISHED":
            return info
        if code in ("ERROR", "EXPIRED"):
            detail = redact_secret(json.dumps(info, ensure_ascii=False), session.get("access_token"))
            raise RuntimeError(f"Instagram 容器轉檔失敗（container_id={container_id}, status_code={code}）：{detail}")
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"等待 Instagram 容器轉檔逾時（{timeout_sec:.0f}s，container_id={container_id}，最後狀態={last_code}）。"
                f"可稍後執行 `reelcraft publish status {container_id} --platform ig` 查詢。"
            )
        time.sleep(min(interval, max(0.05, deadline - time.monotonic())))


def publish_reels_container(container_id: str, session: dict, *, timeout: float = 30.0) -> str:
    """Step 4: Publish a `FINISHED` Reels container (immediately public)."""
    token, user_id, base = _session_parts(session)
    url = f"{base}/{IG_GRAPH_API_VERSION}/{urllib.parse.quote(user_id, safe='')}/media_publish"
    res = _graph_request_json(
        url,
        access_token=token,
        method="POST",
        json_body={"creation_id": str(container_id)},
        timeout=timeout,
    )
    media_id = str(res.get("id") or "").strip()
    if not media_id:
        safe = redact_secret(json.dumps(res, ensure_ascii=False), token)
        raise RuntimeError(f"Instagram media_publish 未回傳 media id：{safe}")
    return media_id


def fetch_media_permalink(media_id: str, session: dict, *, timeout: float = 20.0) -> dict:
    """Fetch metadata and permalink for a published Instagram media ID."""
    token, _, base = _session_parts(session)
    mid = urllib.parse.quote(str(media_id).strip(), safe="")
    url = f"{base}/{IG_GRAPH_API_VERSION}/{mid}?fields=id,permalink,shortcode,caption,media_type,timestamp"
    return _graph_request_json(url, access_token=token, method="GET", timeout=timeout)


def upload_and_publish_reel(
    video_path: Path,
    *,
    caption: str,
    thumb_offset_ms: int,
    session: dict,
    share_to_feed: bool = True,
    session_dir: Path = DEFAULT_SESSION_CACHE_DIR,
    chunk_size: int = DEFAULT_UPLOAD_CHUNK_SIZE,
    wait_processing_timeout: float = 300.0,
    poll_interval: float = 5.0,
    on_published: Optional[Callable[[str, str], None]] = None,
) -> dict:
    """Run the full 4-step resumable Instagram Reels publish flow with checkpoint resume and rebuild retry."""
    path = Path(video_path)
    token, _, _ = _session_parts(session)
    fingerprint = compute_file_fingerprint(path)
    meta_hash = compute_metadata_hash(
        _build_init_payload(caption=caption, thumb_offset_ms=thumb_offset_ms, share_to_feed=share_to_feed)
    )
    ckpt_path = session_checkpoint_path(path, session_dir=session_dir)

    ckpt = load_session_checkpoint(ckpt_path, file_fingerprint=fingerprint, metadata_hash=meta_hash)
    resumed = ckpt is not None
    if ckpt is not None:
        container_id = str(ckpt["container_id"])
        upload_uri = str(ckpt["upload_uri"])
        offset = query_rupload_offset(upload_uri, token)
        print(f"  [斷點續傳] 重用未過期容器 {container_id}（伺服器已接收 {offset} bytes）", flush=True)
    else:
        init_res = init_reels_container(
            session,
            caption=caption,
            thumb_offset_ms=thumb_offset_ms,
            share_to_feed=share_to_feed,
        )
        container_id = init_res["id"]
        upload_uri = init_res["uri"]
        offset = 0
        save_session_checkpoint(
            ckpt_path,
            container_id=container_id,
            upload_uri=upload_uri,
            file_fingerprint=fingerprint,
            metadata_hash=meta_hash,
            video_path=path,
        )

    try:
        upload_video_to_rupload(path, upload_uri, token, offset=offset, chunk_size=chunk_size)
    except RuntimeError as exc:
        http_code = getattr(exc, "http_code", None)
        if resumed and http_code is not None and 400 <= int(http_code) < 500:
            print(f"  [容器重試] 舊容器 {container_id} 回傳 HTTP {http_code}，清除斷點並重建新容器...", file=sys.stderr)
            clear_session_checkpoint(ckpt_path)
            init_res = init_reels_container(
                session,
                caption=caption,
                thumb_offset_ms=thumb_offset_ms,
                share_to_feed=share_to_feed,
            )
            container_id = init_res["id"]
            upload_uri = init_res["uri"]
            save_session_checkpoint(
                ckpt_path,
                container_id=container_id,
                upload_uri=upload_uri,
                file_fingerprint=fingerprint,
                metadata_hash=meta_hash,
                video_path=path,
            )
            upload_video_to_rupload(path, upload_uri, token, offset=0, chunk_size=chunk_size)
        else:
            raise

    try:
        wait_for_container_processing(
            container_id,
            session,
            timeout_sec=wait_processing_timeout,
            poll_interval=poll_interval,
        )
    except RuntimeError:
        clear_session_checkpoint(ckpt_path)
        raise

    media_id = publish_reels_container(container_id, session)
    clear_session_checkpoint(ckpt_path)

    if on_published is not None:
        on_published(media_id, container_id)

    permalink: Optional[str] = None
    shortcode: Optional[str] = None
    try:
        media_info = fetch_media_permalink(media_id, session)
        permalink = str(media_info.get("permalink") or "").strip() or None
        shortcode = str(media_info.get("shortcode") or "").strip() or None
    except Exception as exc:
        print(f"⚠️  已發布成功（media_id={media_id}），但取得 permalink 失敗：{exc}", file=sys.stderr)

    return {
        "media_id": media_id,
        "container_id": container_id,
        "permalink": permalink,
        "shortcode": shortcode,
        "file_fingerprint": fingerprint,
    }
