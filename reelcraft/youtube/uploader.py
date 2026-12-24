"""Streaming 16 MB resumable uploader, Shorts processing poll, thumbnails, and Read-Modify-Write updates."""

import hashlib
import json
import mimetypes
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from reelcraft.youtube.auth import _validate_https_url, write_secure_json
from reelcraft.youtube.metadata import (
    MAX_DESCRIPTION_LEN,
    MAX_TAGS_TOTAL_LEN,
    MAX_TITLE_LEN,
    VALID_PRIVACY_STATUSES,
    compute_tags_char_length,
    validate_rfc3339_future,
)

YT_UPLOAD_VIDEOS_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
YT_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
YT_UPLOAD_THUMBNAILS_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"

DEFAULT_CHUNK_SIZE = 16 * 1024 * 1024  # 16 MiB (multiple of YouTube's 256 KiB requirement)
MIN_CHUNK_GRANULARITY = 256 * 1024
FINGERPRINT_EDGE_BYTES = 1 * 1024 * 1024

DEFAULT_SESSION_CACHE_DIR = Path.home() / ".cache" / "reelcraft" / "youtube" / "sessions"

WRITABLE_SNIPPET_FIELDS = (
    "title",
    "description",
    "tags",
    "categoryId",
    "defaultLanguage",
    "defaultAudioLanguage",
)
WRITABLE_STATUS_FIELDS = (
    "privacyStatus",
    "publishAt",
    "selfDeclaredMadeForKids",
    "embeddable",
    "license",
    "publicStatsViewable",
)

_RANGE_END_RE = re.compile(r"bytes=\s*0-(\d+)")


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Disable automatic HTTP redirects so 308 Resume Incomplete never forwards body or Bearer token."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

    def http_error_301(self, req, fp, code, msg, headers):
        return None

    def http_error_302(self, req, fp, code, msg, headers):
        return None

    def http_error_303(self, req, fp, code, msg, headers):
        return None

    def http_error_307(self, req, fp, code, msg, headers):
        return None

    def http_error_308(self, req, fp, code, msg, headers):
        return None


def build_no_redirect_opener() -> urllib.request.OpenerDirector:
    """Create a urllib opener that surfaces 3xx responses (including 308) as HTTPError."""
    return urllib.request.build_opener(NoRedirectHandler())


def compute_file_fingerprint(video_path: Path) -> str:
    """Fast file fingerprint combining size and SHA-256 of first+last 1 MiB (full hash if <= 2 MiB)."""
    path = Path(video_path)
    size = path.stat().st_size
    h = hashlib.sha256()
    h.update(f"{size}:".encode("ascii"))
    with open(path, "rb") as fh:
        if size <= FINGERPRINT_EDGE_BYTES * 2:
            while True:
                buf = fh.read(FINGERPRINT_EDGE_BYTES)
                if not buf:
                    break
                h.update(buf)
        else:
            h.update(fh.read(FINGERPRINT_EDGE_BYTES))
            fh.seek(size - FINGERPRINT_EDGE_BYTES)
            h.update(fh.read(FINGERPRINT_EDGE_BYTES))
    return f"{size}:{h.hexdigest()}"


def compute_metadata_hash(resource_body: dict) -> str:
    """Canonical SHA-256 hash of video resource metadata used to invalidate stale upload sessions."""
    canonical = json.dumps(resource_body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def session_checkpoint_path(video_path: Path, session_dir: Path = DEFAULT_SESSION_CACHE_DIR) -> Path:
    """Return the deterministic checkpoint file path for a local video path."""
    key = hashlib.sha256(str(Path(video_path).resolve()).encode("utf-8")).hexdigest()[:24]
    return Path(session_dir).expanduser() / f"upload_{key}.json"


def load_session_checkpoint(
    checkpoint_path: Path,
    *,
    file_fingerprint: str,
    metadata_hash: str,
) -> Optional[dict]:
    """Load an active resumable session checkpoint, discarding it if file or metadata changed."""
    if not checkpoint_path.is_file():
        return None
    try:
        data = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    except Exception:
        checkpoint_path.unlink(missing_ok=True)
        return None
    if not isinstance(data, dict) or not data.get("upload_uri"):
        checkpoint_path.unlink(missing_ok=True)
        return None
    parsed_uri = urllib.parse.urlparse(str(data["upload_uri"]).strip())
    if parsed_uri.scheme.lower() != "https" or not parsed_uri.netloc:
        checkpoint_path.unlink(missing_ok=True)
        return None
    if data.get("file_fingerprint") != file_fingerprint or data.get("metadata_hash") != metadata_hash:
        checkpoint_path.unlink(missing_ok=True)
        return None
    return data


def save_session_checkpoint(
    checkpoint_path: Path,
    *,
    upload_uri: str,
    file_fingerprint: str,
    metadata_hash: str,
    video_path: Path,
) -> None:
    write_secure_json(
        checkpoint_path,
        {
            "upload_uri": upload_uri,
            "file_fingerprint": file_fingerprint,
            "metadata_hash": metadata_hash,
            "video_path": str(Path(video_path).resolve()),
            "updated_at": time.time(),
        },
    )


def clear_session_checkpoint(checkpoint_path: Path) -> None:
    checkpoint_path.unlink(missing_ok=True)


def _parse_range_next_offset(range_header: Optional[str]) -> int:
    if not range_header:
        return 0
    m = _RANGE_END_RE.search(range_header)
    if not m:
        return 0
    return int(m.group(1)) + 1


def _read_and_close_http_error(err: urllib.error.HTTPError) -> str:
    try:
        return err.read().decode("utf-8", errors="replace").strip()
    except Exception:
        return ""
    finally:
        try:
            err.close()
        except Exception:
            pass


def _is_quota_exceeded(body_text: str) -> bool:
    return "quotaExceeded" in body_text or "dailyLimitExceeded" in body_text


def _format_upload_progress(offset: int, total_size: int, start_ts: float) -> str:
    mb_done = offset / (1024.0 * 1024.0)
    mb_total = total_size / (1024.0 * 1024.0)
    pct = (offset / total_size * 100.0) if total_size > 0 else 100.0
    elapsed = max(1e-3, time.monotonic() - start_ts)
    speed = mb_done / elapsed
    eta = ((mb_total - mb_done) / speed) if speed > 1e-3 else 0.0
    return f"  上傳進度：{mb_done:.1f}/{mb_total:.1f} MB ({pct:5.1f}%) | {speed:.1f} MB/s | 預估剩餘 {eta:.0f}s"


def _create_resumable_session(
    opener: urllib.request.OpenerDirector,
    resource_body: dict,
    total_size: int,
    access_token: str,
    timeout_sec: float,
) -> str:
    parts = [p for p in ("snippet", "status", "recordingDetails") if p in resource_body]
    url = f"{YT_UPLOAD_VIDEOS_URL}?uploadType=resumable&part={','.join(parts)}"
    body_bytes = json.dumps(resource_body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body_bytes,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(total_size),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    with opener.open(req, timeout=timeout_sec) as resp:
        upload_uri = resp.headers.get("Location") or resp.headers.get("location")
    if not upload_uri:
        raise RuntimeError("YouTube resumable upload 初始化成功，但回應缺少 Location (upload_uri)。")
    return _validate_https_url(upload_uri, "upload_uri")


def _query_upload_offset(
    opener: urllib.request.OpenerDirector,
    upload_uri: str,
    total_size: int,
    access_token: str,
    timeout_sec: float,
) -> Tuple[str, Optional[int], Optional[dict]]:
    """Query current received byte offset. Returns (state, next_offset, video_json)."""
    safe_uri = _validate_https_url(upload_uri, "upload_uri")
    req = urllib.request.Request(
        safe_uri,
        data=b"",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Length": "0",
            "Content-Range": f"bytes */{total_size}",
        },
        method="PUT",
    )
    try:
        with opener.open(req, timeout=timeout_sec) as resp:
            if resp.status in (200, 201):
                return "done", total_size, json.loads(resp.read().decode("utf-8"))
            raise RuntimeError(f"查詢上傳進度收到非預期狀態碼 HTTP {resp.status}")
    except urllib.error.HTTPError as err:
        code = err.code
        range_hdr = err.headers.get("Range") if err.headers else None
        body = _read_and_close_http_error(err)
        if code == 308:
            return "resume", _parse_range_next_offset(range_hdr), None
        if code == 401:
            return "unauthorized", None, None
        if code in (404, 410):
            return "expired", None, None
        if code == 403 and _is_quota_exceeded(body):
            raise RuntimeError(f"YouTube API 配額已用盡 (quotaExceeded)：{body[:400]}") from None
        raise RuntimeError(f"查詢上傳進度失敗 (HTTP {code})：{body[:400]}") from None


def upload_video_resumable(
    video_path: Path,
    resource_body: dict,
    get_token_fn: Callable[..., str],
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    session_dir: Path = DEFAULT_SESSION_CACHE_DIR,
    opener: Optional[urllib.request.OpenerDirector] = None,
    timeout_sec: float = 120.0,
    max_retries: int = 5,
    sleep_fn: Callable[[float], None] = time.sleep,
    progress_fn: Optional[Callable[[int, int, float], None]] = None,
) -> dict:
    """Stream-upload a video in fixed chunks (multiple of 256 KiB) with 308 resume and checkpoints."""
    if chunk_size <= 0 or chunk_size % MIN_CHUNK_GRANULARITY != 0:
        raise ValueError(f"chunk_size 必須為 256 KiB 的正整數倍，收到：{chunk_size}")

    path = Path(video_path)
    total_size = path.stat().st_size
    if total_size <= 0:
        raise ValueError(f"影片檔案大小必須大於 0：{path}")

    http_opener = opener or build_no_redirect_opener()
    fingerprint = compute_file_fingerprint(path)
    meta_hash = compute_metadata_hash(resource_body)
    ckpt_path = session_checkpoint_path(path, session_dir=session_dir)

    access_token = get_token_fn(force_refresh=False)
    existing = load_session_checkpoint(ckpt_path, file_fingerprint=fingerprint, metadata_hash=meta_hash)
    upload_uri: Optional[str] = existing["upload_uri"] if existing else None
    offset = 0
    rebuilt_count = 0
    start_ts = time.monotonic()

    def _init_session(token: str) -> str:
        nonlocal access_token
        cur_token = token
        uri: Optional[str] = None
        for attempt in range(2):
            try:
                uri = _create_resumable_session(http_opener, resource_body, total_size, cur_token, timeout_sec)
                break
            except urllib.error.HTTPError as err:
                code = err.code
                body = _read_and_close_http_error(err)
                if code == 401 and attempt == 0:
                    cur_token = get_token_fn(force_refresh=True)
                    access_token = cur_token
                    continue
                if code == 403 and _is_quota_exceeded(body):
                    raise RuntimeError(f"YouTube API 配額已用盡 (quotaExceeded)：{body[:400]}") from None
                raise RuntimeError(f"建立上傳 session 失敗 (HTTP {code})：{body[:400]}") from None
        if not uri:
            raise RuntimeError("建立上傳 session 失敗：未取得 upload_uri。")
        save_session_checkpoint(
            ckpt_path,
            upload_uri=uri,
            file_fingerprint=fingerprint,
            metadata_hash=meta_hash,
            video_path=path,
        )
        return uri

    if upload_uri is not None:
        print(f"偵測到未完成的上傳斷點，嘗試查詢進度並續傳：{path.name}", flush=True)
        q_state, q_offset, q_video = _query_upload_offset(http_opener, upload_uri, total_size, access_token, timeout_sec)
        if q_state == "unauthorized":
            access_token = get_token_fn(force_refresh=True)
            q_state, q_offset, q_video = _query_upload_offset(http_opener, upload_uri, total_size, access_token, timeout_sec)
        if q_state == "done" and q_video is not None:
            clear_session_checkpoint(ckpt_path)
            return q_video
        if q_state == "resume" and q_offset is not None:
            offset = q_offset
            print(f"  已從斷點 {offset / (1024 * 1024):.1f} MB 繼續上傳。", flush=True)
        elif q_state == "expired":
            print("  既有上傳 session 已失效，重新建立上傳 session。", flush=True)
            clear_session_checkpoint(ckpt_path)
            upload_uri = _init_session(access_token)
            offset = 0
        else:
            raise RuntimeError(f"無法續傳既有上傳 session（state={q_state}），請檢查憑證狀態後重試。")
    else:
        upload_uri = _init_session(access_token)

    with open(path, "rb") as fh:
        transient_retries = 0
        refreshed_on_chunk = False

        def _query_offset_with_refresh() -> Tuple[str, Optional[int], Optional[dict]]:
            nonlocal access_token, refreshed_on_chunk
            q_st, q_off, q_vid = _query_upload_offset(http_opener, upload_uri, total_size, access_token, timeout_sec)
            if q_st == "unauthorized" and not refreshed_on_chunk:
                refreshed_on_chunk = True
                access_token = get_token_fn(force_refresh=True)
                q_st, q_off, q_vid = _query_upload_offset(http_opener, upload_uri, total_size, access_token, timeout_sec)
            return q_st, q_off, q_vid

        while offset < total_size:
            fh.seek(offset)
            chunk = fh.read(min(chunk_size, total_size - offset))
            if not chunk:
                break
            end_byte = offset + len(chunk) - 1
            req = urllib.request.Request(
                upload_uri,
                data=chunk,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {offset}-{end_byte}/{total_size}",
                    "Content-Type": "video/mp4",
                },
                method="PUT",
            )
            try:
                with http_opener.open(req, timeout=timeout_sec) as resp:
                    if resp.status in (200, 201):
                        result = json.loads(resp.read().decode("utf-8"))
                        clear_session_checkpoint(ckpt_path)
                        if progress_fn:
                            progress_fn(total_size, total_size, start_ts)
                        else:
                            print(_format_upload_progress(total_size, total_size, start_ts), flush=True)
                        return result
                    raise RuntimeError(f"上傳分塊收到非預期狀態碼 HTTP {resp.status}")
            except urllib.error.HTTPError as err:
                code = err.code
                range_hdr = err.headers.get("Range") if err.headers else None
                body = _read_and_close_http_error(err)
                if code == 308:
                    offset = _parse_range_next_offset(range_hdr)
                    transient_retries = 0
                    refreshed_on_chunk = False
                    if progress_fn:
                        progress_fn(offset, total_size, start_ts)
                    else:
                        print(_format_upload_progress(offset, total_size, start_ts), flush=True)
                    continue
                if code == 401 and not refreshed_on_chunk:
                    refreshed_on_chunk = True
                    access_token = get_token_fn(force_refresh=True)
                    q_state, q_offset, q_video = _query_upload_offset(
                        http_opener, upload_uri, total_size, access_token, timeout_sec
                    )
                    if q_state == "done" and q_video is not None:
                        clear_session_checkpoint(ckpt_path)
                        return q_video
                    if q_state == "resume" and q_offset is not None:
                        offset = q_offset
                        continue
                    if q_state == "expired" and rebuilt_count < 1:
                        rebuilt_count += 1
                        clear_session_checkpoint(ckpt_path)
                        upload_uri = _init_session(access_token)
                        offset = 0
                        refreshed_on_chunk = False
                        continue
                    raise RuntimeError(f"刷新 Token 後仍無法續傳（state={q_state}）。") from None
                if code in (404, 410) and rebuilt_count < 1:
                    rebuilt_count += 1
                    print(f"  上傳 session 已過期 (HTTP {code})，清除斷點並重新建立 session...", flush=True)
                    clear_session_checkpoint(ckpt_path)
                    upload_uri = _init_session(access_token)
                    offset = 0
                    transient_retries = 0
                    refreshed_on_chunk = False
                    continue
                if code == 403 and _is_quota_exceeded(body):
                    raise RuntimeError(f"YouTube API 配額已用盡 (quotaExceeded)：{body[:400]}") from None
                if code in (500, 502, 503, 504) and transient_retries < max_retries:
                    transient_retries += 1
                    sleep_fn(min(30.0, 1.5 * (2 ** (transient_retries - 1))))
                    q_state, q_offset, q_video = _query_offset_with_refresh()
                    if q_state == "done" and q_video is not None:
                        clear_session_checkpoint(ckpt_path)
                        return q_video
                    if q_state == "resume" and q_offset is not None:
                        offset = q_offset
                        continue
                    if q_state == "expired" and rebuilt_count < 1:
                        rebuilt_count += 1
                        clear_session_checkpoint(ckpt_path)
                        upload_uri = _init_session(access_token)
                        offset = 0
                        refreshed_on_chunk = False
                        continue
                raise RuntimeError(f"影片分塊上傳失敗 (HTTP {code})：{body[:400]}") from None
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                if transient_retries >= max_retries:
                    raise RuntimeError(
                        f"影片上傳因網路錯誤中止（斷點已保存於 {ckpt_path}，可重跑同一指令續傳）：{exc}"
                    ) from exc
                transient_retries += 1
                sleep_fn(min(30.0, 1.5 * (2 ** (transient_retries - 1))))
                q_state, q_offset, q_video = _query_offset_with_refresh()
                if q_state == "done" and q_video is not None:
                    clear_session_checkpoint(ckpt_path)
                    return q_video
                if q_state == "resume" and q_offset is not None:
                    offset = q_offset
                    continue
                if q_state == "expired" and rebuilt_count < 1:
                    rebuilt_count += 1
                    clear_session_checkpoint(ckpt_path)
                    upload_uri = _init_session(access_token)
                    offset = 0
                    refreshed_on_chunk = False
                    continue
                raise RuntimeError(f"網路中斷後無法查詢上傳偏移量（state={q_state}）：{exc}") from exc

    raise RuntimeError("影片上傳迴圈未收到最終完成回應，請重跑同一指令確認斷點狀態。")


def _authed_json_request(
    method: str,
    url: str,
    get_token_fn: Callable[..., str],
    *,
    body_obj: Optional[dict] = None,
    opener: Optional[urllib.request.OpenerDirector] = None,
    timeout_sec: float = 30.0,
) -> dict:
    http_opener = opener or build_no_redirect_opener()
    data = json.dumps(body_obj, ensure_ascii=False).encode("utf-8") if body_obj is not None else None
    refreshed = False
    while True:
        token = get_token_fn(force_refresh=refreshed)
        headers = {"Authorization": f"Bearer {token}"}
        if data is not None:
            headers["Content-Type"] = "application/json; charset=UTF-8"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with http_opener.open(req, timeout=timeout_sec) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as err:
            code = err.code
            body = _read_and_close_http_error(err)
            if code == 401 and not refreshed:
                refreshed = True
                continue
            if code == 403 and _is_quota_exceeded(body):
                raise RuntimeError(f"YouTube API 配額已用盡 (quotaExceeded)：{body[:400]}") from None
            raise RuntimeError(f"YouTube API 呼叫失敗 ({method} HTTP {code})：{body[:400]}") from None


def get_video_status(
    video_id: str,
    get_token_fn: Callable[..., str],
    *,
    opener: Optional[urllib.request.OpenerDirector] = None,
    timeout_sec: float = 30.0,
) -> dict:
    """Query snippet, status, and processingDetails for a YouTube video."""
    qs = urllib.parse.urlencode({"part": "snippet,status,processingDetails", "id": video_id})
    payload = _authed_json_request("GET", f"{YT_VIDEOS_URL}?{qs}", get_token_fn, opener=opener, timeout_sec=timeout_sec)
    items = payload.get("items") or []
    if not items:
        raise LookupError(f"找不到指定的 YouTube 影片：{video_id}")
    return items[0]


def wait_for_video_processing(
    video_id: str,
    get_token_fn: Callable[..., str],
    *,
    poll_interval: float = 8.0,
    timeout_sec: float = 300.0,
    opener: Optional[urllib.request.OpenerDirector] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> dict:
    """Poll processingDetails until succeeded; fail fast on failed/terminated (required for Shorts thumbnails)."""
    deadline = monotonic_fn() + float(timeout_sec)
    while True:
        info = get_video_status(video_id, get_token_fn, opener=opener)
        proc = info.get("processingDetails") or {}
        proc_status = str(proc.get("processingStatus") or "").lower()
        if proc_status == "succeeded":
            return info
        if proc_status in ("failed", "terminated"):
            reason = proc.get("processingFailureReason") or proc_status
            raise RuntimeError(f"YouTube 影片轉檔失敗 ({video_id})：{reason}")
        remaining = deadline - monotonic_fn()
        if remaining <= 0:
            break
        sleep_fn(min(float(poll_interval), remaining))
    raise TimeoutError(f"等待 YouTube 影片轉檔完成逾時 (>{timeout_sec:.0f}s)：{video_id}")


def upload_thumbnail(
    video_id: str,
    thumbnail_path: Path,
    get_token_fn: Callable[..., str],
    *,
    opener: Optional[urllib.request.OpenerDirector] = None,
    timeout_sec: float = 60.0,
) -> dict:
    """Upload a custom JPEG/PNG thumbnail for a video via `/upload/youtube/v3/thumbnails/set`."""
    path = Path(thumbnail_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"找不到縮圖檔案：{path}")
    raw_bytes = path.read_bytes()
    mime_type = mimetypes.guess_type(path.name)[0] or ("image/png" if path.suffix.lower() == ".png" else "image/jpeg")
    url = f"{YT_UPLOAD_THUMBNAILS_URL}?{urllib.parse.urlencode({'videoId': video_id, 'uploadType': 'media'})}"

    http_opener = opener or build_no_redirect_opener()
    refreshed = False
    while True:
        token = get_token_fn(force_refresh=refreshed)
        req = urllib.request.Request(
            url,
            data=raw_bytes,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": mime_type,
                "Content-Length": str(len(raw_bytes)),
            },
            method="POST",
        )
        try:
            with http_opener.open(req, timeout=timeout_sec) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as err:
            code = err.code
            body = _read_and_close_http_error(err)
            if code == 401 and not refreshed:
                refreshed = True
                continue
            if code == 403 and _is_quota_exceeded(body):
                raise RuntimeError(f"YouTube API 配額已用盡 (quotaExceeded)：{body[:400]}") from None
            raise RuntimeError(f"縮圖上傳失敗 (HTTP {code})：{body[:400]}") from None


def update_video_metadata(
    video_id: str,
    get_token_fn: Callable[..., str],
    *,
    title: Optional[str] = None,
    description: Optional[str] = None,
    tags: Optional[List[str]] = None,
    category_id: Optional[str] = None,
    default_language: Optional[str] = None,
    privacy_status: Optional[str] = None,
    publish_at: Optional[str] = None,
    made_for_kids: Optional[bool] = None,
    thumbnail_path: Optional[Path] = None,
    opener: Optional[urllib.request.OpenerDirector] = None,
    timeout_sec: float = 60.0,
) -> dict:
    """Update video metadata using Read-Modify-Write with writable-field whitelisting; skip videos.update for thumbnail-only."""
    has_snippet_updates = any(v is not None for v in (title, description, tags, category_id, default_language))
    has_status_updates = any(v is not None for v in (privacy_status, publish_at, made_for_kids))

    if not has_snippet_updates and not has_status_updates:
        if thumbnail_path is None:
            raise ValueError("未指定任何要更新的欄位或縮圖。")
        thumb_res = upload_thumbnail(video_id, thumbnail_path, get_token_fn, opener=opener, timeout_sec=timeout_sec)
        return {"id": video_id, "metadata_updated": False, "thumbnail": thumb_res}

    if privacy_status is not None and privacy_status.strip().lower() not in VALID_PRIVACY_STATUSES:
        raise ValueError(f"無效的隱私狀態：{privacy_status!r}（可選：{', '.join(VALID_PRIVACY_STATUSES)}）。")

    if publish_at is not None:
        validate_rfc3339_future(publish_at)
        if privacy_status is not None and privacy_status.strip().lower() != "private":
            raise ValueError("設定排程發布時間 (`--publish-at`) 時，隱私狀態必須為 `private`。")

    # Read current state so unspecified fields and required categoryId are preserved
    qs = urllib.parse.urlencode({"part": "snippet,status", "id": video_id})
    cur_resp = _authed_json_request("GET", f"{YT_VIDEOS_URL}?{qs}", get_token_fn, opener=opener, timeout_sec=timeout_sec)
    items = cur_resp.get("items") or []
    if not items:
        raise LookupError(f"找不到指定的 YouTube 影片：{video_id}")
    current = items[0]

    update_body: Dict[str, object] = {"id": video_id}
    parts: List[str] = []

    if has_snippet_updates:
        cur_snippet = current.get("snippet") or {}
        new_snippet = {k: cur_snippet[k] for k in WRITABLE_SNIPPET_FIELDS if k in cur_snippet}
        if title is not None:
            new_snippet["title"] = title
        if description is not None:
            new_snippet["description"] = description
        if tags is not None:
            new_snippet["tags"] = list(tags)
        if category_id is not None:
            new_snippet["categoryId"] = str(category_id)
        if default_language is not None:
            new_snippet["defaultLanguage"] = str(default_language)
        if not new_snippet.get("categoryId"):
            new_snippet["categoryId"] = "19"

        final_title = str(new_snippet.get("title") or "").strip()
        if not final_title:
            raise ValueError("影片標題 (title) 不可為空。")
        if len(final_title) > MAX_TITLE_LEN:
            raise ValueError(f"影片標題長度超過上限 ({len(final_title)} > {MAX_TITLE_LEN} 字元)。")
        if "<" in final_title or ">" in final_title:
            raise ValueError("影片標題不可包含 `<` 或 `>` 字元。")

        final_desc = str(new_snippet.get("description") or "")
        if len(final_desc) > MAX_DESCRIPTION_LEN:
            raise ValueError(f"影片說明長度超過上限 ({len(final_desc)} > {MAX_DESCRIPTION_LEN} 字元)。")
        if "<" in final_desc or ">" in final_desc:
            raise ValueError("影片說明 (description) 不可包含 `<` 或 `>` 字元。")

        final_tags = list(new_snippet.get("tags") or [])
        tags_len = compute_tags_char_length(final_tags)
        if tags_len > MAX_TAGS_TOTAL_LEN:
            raise ValueError(f"標籤 (tags) 換算總長度超過 YouTube 上限 ({tags_len} > {MAX_TAGS_TOTAL_LEN} 字元，含逗號與引號)。")

        update_body["snippet"] = new_snippet
        parts.append("snippet")

    if has_status_updates:
        cur_status = current.get("status") or {}
        new_status = {k: cur_status[k] for k in WRITABLE_STATUS_FIELDS if k in cur_status}
        if privacy_status is not None:
            eff_priv = privacy_status.strip().lower()
            new_status["privacyStatus"] = eff_priv
            if eff_priv in ("public", "unlisted") and "publishAt" in new_status:
                del new_status["publishAt"]
        if publish_at is not None:
            new_status["publishAt"] = publish_at
            new_status["privacyStatus"] = "private"
        if made_for_kids is not None:
            new_status["selfDeclaredMadeForKids"] = bool(made_for_kids)
        update_body["status"] = new_status
        parts.append("status")

    put_url = f"{YT_VIDEOS_URL}?{urllib.parse.urlencode({'part': ','.join(parts)})}"
    res = _authed_json_request("PUT", put_url, get_token_fn, body_obj=update_body, opener=opener, timeout_sec=timeout_sec)

    out: Dict[str, object] = {"id": video_id, "metadata_updated": True, "video": res}
    if thumbnail_path is not None:
        out["thumbnail"] = upload_thumbnail(video_id, thumbnail_path, get_token_fn, opener=opener, timeout_sec=timeout_sec)
    return out
