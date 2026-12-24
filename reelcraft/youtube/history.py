"""Publish history duplicate-upload guard and YouTube playlist helpers."""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

from reelcraft.youtube.auth import DEFAULT_CONFIG_DIR, _resolve_config_path, write_secure_json
from reelcraft.youtube.uploader import _authed_json_request

YT_PLAYLISTS_URL = "https://www.googleapis.com/youtube/v3/playlists"
YT_PLAYLIST_ITEMS_URL = "https://www.googleapis.com/youtube/v3/playlistItems"

DEFAULT_HISTORY_PATH = DEFAULT_CONFIG_DIR / "publish_history.json"


def resolve_history_path(cli_path: Optional[Path] = None) -> Path:
    """Resolve publish_history.json path (CLI -> env -> .env -> ~/.config/reelcraft/youtube/)."""
    return _resolve_config_path(cli_path, "REELCRAFT_YT_HISTORY_PATH", DEFAULT_HISTORY_PATH)


def make_history_key(
    theme_id: Optional[str],
    edition: Optional[str],
    file_fingerprint: str,
) -> str:
    """Build deterministic key `(theme_id, edition, file_fingerprint)` for duplicate detection."""
    t_part = (theme_id or "_standalone").strip() or "_standalone"
    e_part = (edition or "_default").strip() or "_default"
    return f"{t_part}::{e_part}::{file_fingerprint}"


def load_publish_history(history_path: Path) -> dict:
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


def find_duplicate_upload(
    history_path: Path,
    *,
    theme_id: Optional[str],
    edition: Optional[str],
    file_fingerprint: str,
) -> Optional[dict]:
    """Return prior publish history record matching `(theme_id, edition, file_fingerprint)` if present."""
    data = load_publish_history(history_path)
    key = make_history_key(theme_id, edition, file_fingerprint)
    rec = data["records"].get(key)
    return dict(rec) if isinstance(rec, dict) else None


def record_upload_step(
    history_path: Path,
    *,
    theme_id: Optional[str],
    edition: Optional[str],
    file_fingerprint: str,
    video_path: Path,
    video_id: str,
    title: str,
    privacy_status: str,
    publish_at: Optional[str] = None,
    playlist: Optional[str] = None,
    video_uploaded: bool = True,
    thumbnail_set: Optional[bool] = None,
    playlist_added: Optional[bool] = None,
) -> dict:
    """Atomically upsert upload status immediately after obtaining video_id and after each post-upload step."""
    data = load_publish_history(history_path)
    key = make_history_key(theme_id, edition, file_fingerprint)
    existing = data["records"].get(key)
    prev = existing if isinstance(existing, dict) else {}
    now_iso = datetime.now(timezone.utc).isoformat()

    record: Dict[str, object] = {
        "theme_id": theme_id,
        "edition": edition,
        "file_fingerprint": file_fingerprint,
        "video_path": str(Path(video_path).resolve()),
        "video_id": video_id,
        "url": f"https://youtu.be/{video_id}",
        "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
        "title": title,
        "privacy_status": privacy_status,
        "publish_at": publish_at,
        "playlist": playlist if playlist is not None else prev.get("playlist"),
        "video_uploaded": bool(video_uploaded),
        "thumbnail_set": bool(prev.get("thumbnail_set", False)) if thumbnail_set is None else bool(thumbnail_set),
        "playlist_added": bool(prev.get("playlist_added", False)) if playlist_added is None else bool(playlist_added),
        "uploaded_at": prev.get("uploaded_at") or now_iso,
        "updated_at": now_iso,
    }
    data["schema_version"] = 1
    data["records"][key] = record
    write_secure_json(history_path, data)
    return record


def list_my_playlists(
    get_token_fn: Callable[..., str],
    *,
    opener: Optional[urllib.request.OpenerDirector] = None,
    timeout_sec: float = 30.0,
) -> List[dict]:
    """List all playlists owned by the authenticated channel across paginated responses."""
    items: List[dict] = []
    page_token: Optional[str] = None
    while True:
        params = {"part": "snippet,status", "mine": "true", "maxResults": "50"}
        if page_token:
            params["pageToken"] = page_token
        url = f"{YT_PLAYLISTS_URL}?{urllib.parse.urlencode(params)}"
        payload = _authed_json_request("GET", url, get_token_fn, opener=opener, timeout_sec=timeout_sec)
        for item in payload.get("items") or []:
            if isinstance(item, dict):
                items.append(item)
        page_token = payload.get("nextPageToken")
        if not page_token:
            break
    return items


def find_playlist_by_name(playlists: List[dict], name_or_id: str) -> Optional[dict]:
    """Find a playlist by exact ID match first, then case-insensitive title match."""
    target = str(name_or_id or "").strip()
    if not target:
        return None
    for pl in playlists:
        if str(pl.get("id") or "") == target:
            return pl
    target_lower = target.lower()
    for pl in playlists:
        title = str((pl.get("snippet") or {}).get("title") or "").strip()
        if title.lower() == target_lower:
            return pl
    return None


def create_playlist(
    title: str,
    get_token_fn: Callable[..., str],
    *,
    privacy_status: str = "private",
    description: str = "",
    opener: Optional[urllib.request.OpenerDirector] = None,
    timeout_sec: float = 30.0,
) -> dict:
    """Create a new YouTube playlist on the authenticated channel."""
    url = f"{YT_PLAYLISTS_URL}?{urllib.parse.urlencode({'part': 'snippet,status'})}"
    body = {
        "snippet": {"title": title.strip(), "description": description},
        "status": {"privacyStatus": privacy_status},
    }
    return _authed_json_request("POST", url, get_token_fn, body_obj=body, opener=opener, timeout_sec=timeout_sec)


def add_video_to_playlist(
    playlist_id: str,
    video_id: str,
    get_token_fn: Callable[..., str],
    *,
    opener: Optional[urllib.request.OpenerDirector] = None,
    timeout_sec: float = 30.0,
) -> dict:
    """Insert a video into a YouTube playlist."""
    url = f"{YT_PLAYLIST_ITEMS_URL}?{urllib.parse.urlencode({'part': 'snippet'})}"
    body = {
        "snippet": {
            "playlistId": playlist_id,
            "resourceId": {
                "kind": "youtube#video",
                "videoId": video_id,
            },
        }
    }
    return _authed_json_request("POST", url, get_token_fn, body_obj=body, opener=opener, timeout_sec=timeout_sec)
