"""Shared pure-stdlib helpers for multi-platform publishing (YouTube & Instagram)."""

import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Optional, Sequence

from reelcraft.curator import parse_dotenv_file
from reelcraft.models import FFPROBE_BIN, REPO_ROOT

FINGERPRINT_EDGE_BYTES = 1 * 1024 * 1024


def resolve_config_path(
    cli_path: Optional[Path],
    env_var: str,
    default_path: Path,
) -> Path:
    """Resolve a config/credential file path via CLI -> env -> .env -> default."""
    if cli_path is not None:
        return Path(cli_path).expanduser()
    env_val = os.environ.get(env_var, "").strip()
    if env_val:
        return Path(env_val).expanduser()
    dotenv_vals = parse_dotenv_file(REPO_ROOT / ".env")
    dotenv_val = dotenv_vals.get(env_var, "").strip()
    if dotenv_val:
        return Path(dotenv_val).expanduser()
    return default_path.expanduser()


def validate_https_url(
    url: str,
    label: str,
    *,
    allowed_host_suffixes: Optional[Sequence[str]] = None,
) -> str:
    """Validate that a URL uses HTTPS with a non-empty host (and optional host allowlist)."""
    cleaned = str(url or "").strip()
    parsed = urllib.parse.urlparse(cleaned)
    host = (parsed.hostname or "").strip().lower()
    if parsed.scheme.lower() != "https" or not parsed.netloc or not host:
        raise ValueError(f"{label} 必須使用 https:// URL（收到：{url!r}）。")
    if allowed_host_suffixes is not None:
        allowed = False
        for raw_entry in allowed_host_suffixes:
            entry = str(raw_entry or "").strip().lower()
            if not entry:
                continue
            if entry.startswith("."):
                if host.endswith(entry) and len(host) > len(entry):
                    allowed = True
                    break
            elif host == entry:
                allowed = True
                break
        if not allowed:
            allow_text = ", ".join(allowed_host_suffixes)
            raise ValueError(f"{label} 主機不在允許清單中（host={host!r}，允許：{allow_text}）。")
    return cleaned


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Disable automatic HTTP redirects so 3xx responses never forward body or Authorization headers off-origin."""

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


def redact_secret(text: str, *secrets: Optional[str]) -> str:
    """Replace any non-empty secret string occurrences in `text` with `***REDACTED***`."""
    result = str(text or "")
    for secret in secrets:
        if secret:
            val = str(secret)
            if val:
                result = result.replace(val, "***REDACTED***")
                quoted = urllib.parse.quote(val, safe="")
                if quoted and quoted != val:
                    result = result.replace(quoted, "***REDACTED***")
    return result


def is_within_managed_root(parent: Path) -> bool:
    """Return True if `parent` is inside `~/.config/reelcraft` or `~/.cache/reelcraft`."""
    try:
        resolved = parent.resolve()
    except OSError:
        return False
    managed_roots = (
        (Path.home() / ".config" / "reelcraft").resolve(),
        (Path.home() / ".cache" / "reelcraft").resolve(),
    )
    return any(resolved == root or root in resolved.parents for root in managed_roots)


def write_secure_json(path: Path, payload: dict) -> None:
    """Atomically write JSON with restrictive POSIX permissions (0600 file; 0700 only for new or ReelCraft-managed dirs)."""
    target = Path(path).expanduser()
    parent_existed = target.parent.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt" and (not parent_existed or is_within_managed_root(target.parent)):
        os.chmod(target.parent, 0o700)

    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        if os.name != "nt":
            os.chmod(tmp_path, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_path, target)
        if os.name != "nt":
            os.chmod(target, 0o600)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def confirm_action(prompt: str, assume_yes: bool) -> bool:
    """Prompt the user for interactive yes/no confirmation unless `assume_yes` is True."""
    if assume_yes:
        return True
    try:
        ans = input(f"{prompt} [y/N]: ").strip().lower()
    except EOFError:
        return False
    return ans in ("y", "yes")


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
    """Canonical SHA-256 hash of upload metadata used to invalidate stale upload sessions."""
    canonical = json.dumps(resource_body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def make_history_key(
    theme_id: Optional[str],
    edition: Optional[str],
    file_fingerprint: str,
) -> str:
    """Build deterministic key `(theme_id, edition, file_fingerprint)` for duplicate detection."""
    t_part = (theme_id or "_standalone").strip() or "_standalone"
    e_part = (edition or "_default").strip() or "_default"
    return f"{t_part}::{e_part}::{file_fingerprint}"


def load_json_history(history_path: Path) -> dict:
    """Load local publish history JSON, backing up corrupt files to `.bak` with a warning."""
    path = Path(history_path).expanduser()
    if not path.is_file():
        return {"schema_version": 1, "records": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        backup_path = path.with_name(f"{path.name}.bak")
        try:
            os.replace(path, backup_path)
            print(
                f"⚠️  publish_history 檔案損毀 ({path}: {exc})，已備份至 {backup_path} 並重新建立。",
                file=sys.stderr,
            )
        except OSError as os_exc:
            print(
                f"⚠️  publish_history 檔案損毀 ({path}: {exc})，且無法備份至 {backup_path}：{os_exc}",
                file=sys.stderr,
            )
        return {"schema_version": 1, "records": {}}
    if not isinstance(data, dict) or not isinstance(data.get("records"), dict):
        return {"schema_version": 1, "records": {}}
    return data


def probe_mp4_faststart(video_path: Path) -> Optional[bool]:
    """Check whether top-level MP4 `moov` atom appears before `mdat` without reading payload data.

    Returns True (faststart), False (moov after mdat), or None (missing/unreadable/non-MP4).
    """
    path = Path(video_path)
    if not path.is_file():
        return None
    try:
        file_size = path.stat().st_size
        if file_size < 8:
            return None
        pos = 0
        moov_pos: Optional[int] = None
        mdat_pos: Optional[int] = None
        with open(path, "rb") as fh:
            while pos + 8 <= file_size:
                fh.seek(pos)
                hdr = fh.read(8)
                if len(hdr) < 8:
                    break
                size, box_type = struct.unpack(">I4s", hdr)
                hdr_len = 8
                if size == 1:
                    ext = fh.read(8)
                    if len(ext) < 8:
                        break
                    size = struct.unpack(">Q", ext)[0]
                    hdr_len = 16
                elif size == 0:
                    size = file_size - pos
                if size < hdr_len:
                    break
                if box_type == b"moov" and moov_pos is None:
                    moov_pos = pos
                elif box_type == b"mdat" and mdat_pos is None:
                    mdat_pos = pos
                if moov_pos is not None and mdat_pos is not None:
                    break
                pos += size
    except OSError:
        return None
    if moov_pos is None or mdat_pos is None:
        return None
    return moov_pos < mdat_pos


def _parse_int_or_none(value: object) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_fps(v_st: dict) -> Optional[float]:
    for key in ("r_frame_rate", "avg_frame_rate"):
        raw = str(v_st.get(key) or "").strip()
        if not raw or raw == "0/0":
            continue
        if "/" in raw:
            num_s, den_s = raw.split("/", 1)
            try:
                num = float(num_s)
                den = float(den_s)
            except ValueError:
                continue
            if den > 0:
                return num / den
        else:
            try:
                val = float(raw)
            except ValueError:
                continue
            if val > 0:
                return val
    return None


def probe_video_details(video_path: Path) -> Dict[str, object]:
    """Probe video dimensions (rotation-adjusted), duration, codecs, bitrate, size, fps, and faststart."""
    path = Path(video_path)
    cmd = [
        FFPROBE_BIN, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    info = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    streams = info.get("streams") or []
    fmt = info.get("format") or {}
    v_st = next((s for s in streams if s.get("codec_type") == "video"), None)
    if v_st is None:
        raise RuntimeError(f"找不到視訊串流：{path}")
    a_st = next((s for s in streams if s.get("codec_type") == "audio"), None)

    width = int(v_st.get("width") or 0)
    height = int(v_st.get("height") or 0)
    rotation = 0
    tags = v_st.get("tags") or {}
    if "rotate" in tags:
        try:
            rotation = int(float(tags["rotate"]))
        except (TypeError, ValueError):
            rotation = 0
    else:
        for sd in v_st.get("side_data_list") or []:
            if isinstance(sd, dict) and sd.get("rotation") is not None:
                try:
                    rotation = int(float(sd["rotation"]))
                    break
                except (TypeError, ValueError):
                    pass
    if abs(rotation) % 180 == 90:
        width, height = height, width

    raw_dur = v_st.get("duration") or fmt.get("duration")
    if raw_dur is None:
        raise RuntimeError(f"無法讀取影片長度：{path}")

    video_codec = str(v_st.get("codec_name") or "").strip().lower() or None
    audio_codec = str(a_st.get("codec_name") or "").strip().lower() or None if a_st else None
    pix_fmt = str(v_st.get("pix_fmt") or "").strip().lower() or None
    bit_rate = _parse_int_or_none(v_st.get("bit_rate"))
    if bit_rate is None:
        bit_rate = _parse_int_or_none(fmt.get("bit_rate"))
    file_size = _parse_int_or_none(fmt.get("size"))
    if file_size is None and path.is_file():
        try:
            file_size = int(path.stat().st_size)
        except OSError:
            file_size = None
    fps = _parse_fps(v_st)
    has_faststart = probe_mp4_faststart(path) if path.is_file() else None

    return {
        "width": width,
        "height": height,
        "duration": float(raw_dur),
        "has_audio": a_st is not None,
        "video_codec": video_codec,
        "audio_codec": audio_codec,
        "pix_fmt": pix_fmt,
        "bit_rate": bit_rate,
        "file_size": file_size,
        "fps": fps,
        "has_faststart": has_faststart,
    }
