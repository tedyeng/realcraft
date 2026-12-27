"""Instagram Reels local publish history duplicate-upload guard."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from reelcraft.instagram.auth import DEFAULT_CONFIG_DIR
from reelcraft.publish_common import (
    load_json_history,
    make_history_key,
    resolve_config_path,
    write_secure_json,
)

DEFAULT_HISTORY_PATH = DEFAULT_CONFIG_DIR / "publish_history.json"


def resolve_ig_history_path(cli_path: Optional[Path] = None) -> Path:
    """Resolve Instagram publish_history.json path (CLI -> env -> .env -> ~/.config/reelcraft/instagram/)."""
    return resolve_config_path(cli_path, "REELCRAFT_IG_HISTORY_PATH", DEFAULT_HISTORY_PATH)


def load_ig_publish_history(history_path: Path) -> dict:
    """Load local Instagram publish history JSON, backing up corrupt files to `.bak`."""
    return load_json_history(history_path)


def find_duplicate_ig_upload(
    history_path: Path,
    *,
    theme_id: Optional[str],
    edition: Optional[str],
    file_fingerprint: str,
) -> Optional[dict]:
    """Return prior Instagram publish record matching `(theme_id, edition, file_fingerprint)` if present."""
    data = load_ig_publish_history(history_path)
    key = make_history_key(theme_id, edition, file_fingerprint)
    rec = data["records"].get(key)
    return dict(rec) if isinstance(rec, dict) else None


def record_ig_upload_step(
    history_path: Path,
    *,
    theme_id: Optional[str],
    edition: Optional[str],
    file_fingerprint: str,
    video_path: Path,
    media_id: str,
    container_id: Optional[str],
    caption: str,
    thumb_offset_ms: int,
    permalink: Optional[str] = None,
    shortcode: Optional[str] = None,
    username: Optional[str] = None,
) -> dict:
    """Atomically upsert an Instagram Reels publish record immediately after obtaining `media_id`."""
    data = load_ig_publish_history(history_path)
    key = make_history_key(theme_id, edition, file_fingerprint)
    existing = data["records"].get(key)
    prev = existing if isinstance(existing, dict) else {}
    now_iso = datetime.now(timezone.utc).isoformat()

    record: Dict[str, object] = {
        "platform": "ig",
        "theme_id": theme_id,
        "edition": edition,
        "file_fingerprint": file_fingerprint,
        "video_path": str(Path(video_path).resolve()),
        "media_id": str(media_id),
        "container_id": str(container_id) if container_id is not None else prev.get("container_id"),
        "permalink": permalink if permalink is not None else prev.get("permalink"),
        "shortcode": shortcode if shortcode is not None else prev.get("shortcode"),
        "username": username if username is not None else prev.get("username"),
        "caption": caption,
        "thumb_offset_ms": int(thumb_offset_ms),
        "published_at": prev.get("published_at") or now_iso,
        "updated_at": now_iso,
    }
    data["schema_version"] = 1
    data["records"][key] = record
    write_secure_json(history_path, data)
    return record
