"""YouTube publishing metadata resolution, ffprobe inspection, and preflight validation."""

import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from reelcraft.models import FFPROBE_BIN, ThemeProject, YouTubePublishSpec
from reelcraft.timeline import extract_chapters_from_description, validate_youtube_chapters

MAX_TITLE_LEN = 100
MAX_DESCRIPTION_LEN = 5000
MAX_TAGS_TOTAL_LEN = 500
MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024
SHORTS_MAX_DURATION_SEC = 180.0
VALID_PRIVACY_STATUSES = ("private", "unlisted", "public")
SUPPORTED_THUMBNAIL_SUFFIXES = {".jpg", ".jpeg", ".png"}


def probe_video_details(video_path: Path) -> Dict[str, object]:
    """Probe video dimensions (rotation-adjusted), duration, and audio presence via ffprobe."""
    cmd = [
        FFPROBE_BIN, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path),
    ]
    info = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    streams = info.get("streams") or []
    v_st = next((s for s in streams if s.get("codec_type") == "video"), None)
    if v_st is None:
        raise RuntimeError(f"找不到視訊串流：{video_path}")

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

    raw_dur = v_st.get("duration") or (info.get("format") or {}).get("duration")
    if raw_dur is None:
        raise RuntimeError(f"無法讀取影片長度：{video_path}")
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    return {
        "width": width,
        "height": height,
        "duration": float(raw_dur),
        "has_audio": has_audio,
    }


def compute_tags_char_length(tags: List[str]) -> int:
    """Conservatively calculate YouTube tag character length including commas and quotes for spaced tags."""
    cleaned = [str(t).strip() for t in tags if str(t).strip()]
    if not cleaned:
        return 0
    return len(",".join(f'"{t}"' if " " in t else t for t in cleaned))


def parse_tags_arg(raw: Optional[str]) -> Optional[List[str]]:
    """Parse a comma-separated tags CLI argument into a clean list (None if omitted)."""
    if raw is None:
        return None
    return [part.strip() for part in raw.split(",") if part.strip()]


def validate_rfc3339_future(publish_at: str, *, now_utc: Optional[datetime] = None) -> datetime:
    """Validate an RFC 3339 timestamp with explicit timezone offset is in the future."""
    raw = str(publish_at or "").strip()
    if not raw:
        raise ValueError("publish_at 不可為空字串。")
    normalized = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"publish_at 須為合法 RFC 3339 格式（收到：{raw!r}）：{exc}") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"publish_at 必須包含明確時區偏移（例如 +08:00 或 Z）：{raw!r}")
    ref_now = now_utc or datetime.now(timezone.utc)
    if dt.astimezone(timezone.utc) <= ref_now.astimezone(timezone.utc):
        raise ValueError(f"publish_at 必須是未來時間（收到：{raw}）。")
    return dt


def compute_staggered_publish_times(
    start_publish_at: str,
    count: int,
    interval_hours: float,
    *,
    now_utc: Optional[datetime] = None,
) -> List[str]:
    """Compute staggered RFC 3339 publishAt timestamps preserving the original timezone offset."""
    if count <= 0:
        return []
    if interval_hours <= 0:
        raise ValueError(f"interval_hours 必須大於 0（收到：{interval_hours}）。")
    start_dt = validate_rfc3339_future(start_publish_at, now_utc=now_utc)
    return [(start_dt + timedelta(hours=i * float(interval_hours))).isoformat() for i in range(count)]


def _trim_body_to_fit(body: str, budget: int) -> str:
    if budget <= 0 or not body:
        return ""
    if len(body) <= budget:
        return body
    candidate = body[:budget]
    # Prefer breaking at a newline or whitespace so words/URLs are not chopped mid-token
    cut_nl = candidate.rfind("\n")
    if cut_nl >= max(0, budget - 200):
        candidate = candidate[:cut_nl]
    else:
        cut_sp = candidate.rfind(" ")
        if cut_sp >= max(0, budget - 80):
            candidate = candidate[:cut_sp]
    return candidate.rstrip()


def _fit_suffix_lines(suffix_lines: List[str], max_len: int) -> str:
    kept = list(suffix_lines)
    while kept:
        text = "\n".join(kept).strip()
        if len(text) <= max_len:
            return text
        kept.pop()
    return ""


def append_cross_links_to_description(
    description: str,
    current_ed_key: str,
    uploaded_items: List[Tuple[str, str, str]],
) -> str:
    """Insert a sibling-edition cross-links block before trailing hashtags, capped at MAX_DESCRIPTION_LEN."""
    others = [(ed_k, label, vid) for ed_k, label, vid in uploaded_items if ed_k != current_ed_key and vid]
    if not others:
        return description

    link_lines = ["🎬 本系列其他版本", *[f"・{label}：https://youtu.be/{vid}" for _, label, vid in others]]
    desc = (description or "").strip()
    if not desc:
        return _fit_suffix_lines(link_lines, MAX_DESCRIPTION_LEN)

    lines = desc.splitlines()
    # Strip any prior auto-generated cross-links block to keep updates idempotent
    filtered: List[str] = []
    skipping = False
    for line in lines:
        if line.strip() == "🎬 本系列其他版本":
            skipping = True
            continue
        if skipping:
            if line.strip().startswith("・") or line.strip() == "":
                continue
            skipping = False
        filtered.append(line)
    lines = filtered

    insert_at = len(lines)
    while insert_at > 0 and lines[insert_at - 1].strip() == "":
        insert_at -= 1
    if insert_at > 0 and lines[insert_at - 1].strip().startswith("#"):
        hash_start = insert_at - 1
        while hash_start > 0 and lines[hash_start - 1].strip().startswith("#"):
            hash_start -= 1
        body_end = hash_start
        while body_end > 0 and lines[body_end - 1].strip() == "":
            body_end -= 1
        body_text = "\n".join(lines[:body_end]).strip()
        suffix_lines = [*link_lines, "", *lines[hash_start:insert_at]]
    else:
        body_text = "\n".join(lines[:insert_at]).strip()
        suffix_lines = list(link_lines)

    suffix_text = _fit_suffix_lines(suffix_lines, MAX_DESCRIPTION_LEN)
    if not suffix_text:
        return _trim_body_to_fit(body_text, MAX_DESCRIPTION_LEN)
    if not body_text:
        return suffix_text
    if len(body_text) + 2 + len(suffix_text) <= MAX_DESCRIPTION_LEN:
        return f"{body_text}\n\n{suffix_text}"

    budget = MAX_DESCRIPTION_LEN - 2 - len(suffix_text)
    trimmed_body = _trim_body_to_fit(body_text, budget)
    if not trimmed_body:
        return suffix_text
    return f"{trimmed_body}\n\n{suffix_text}"


def load_draft_json(draft_path: Path) -> dict:
    """Load an editable publish draft JSON file and verify it is a dict."""
    path = Path(draft_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"找不到發布草稿檔：{path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"發布草稿檔必須為 JSON 物件：{path}")
    return data


def resolve_edition_thumbnail(
    project: ThemeProject,
    ed_key: str,
    yt_spec: Optional[YouTubePublishSpec] = None,
) -> Optional[Path]:
    """Resolve the thumbnail path for a given edition using explicit hints before single-thumb fallback."""
    if yt_spec and yt_spec.thumbnail_filename:
        cand = Path(yt_spec.thumbnail_filename).expanduser()
        return cand if cand.is_absolute() else (project.output_dir / cand)
    for spec in project.thumbnails:
        if spec.edition == ed_key:
            return project.output_dir / spec.output_filename
    if len(project.thumbnails) == 1 and len(project.editions) == 1:
        return project.output_dir / project.thumbnails[0].output_filename
    return None


def resolve_upload_metadata(
    *,
    project: Optional[ThemeProject] = None,
    ed_key: Optional[str] = None,
    video_path: Optional[Path] = None,
    draft_path: Optional[Path] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    tags: Optional[List[str]] = None,
    thumbnail_path: Optional[Path] = None,
    category_id: Optional[str] = None,
    default_language: Optional[str] = None,
    privacy_status: Optional[str] = None,
    publish_at: Optional[str] = None,
    made_for_kids: Optional[bool] = None,
    playlist: Optional[str] = None,
    recording_date: Optional[str] = None,
    docs_themes_dir: Optional[Path] = None,
) -> dict:
    """Merge upload metadata using priority: CLI > draft JSON > EditionSpec.youtube > docs/themes/ > fallback."""
    draft = load_draft_json(draft_path) if draft_path is not None else {}
    ed = project.editions[ed_key] if (project is not None and ed_key is not None) else None
    yt_spec: Optional[YouTubePublishSpec] = ed.youtube if ed is not None else None

    doc_meta: dict = {}
    if project is not None and ed_key is not None:
        from reelcraft.youtube.draft import parse_theme_publish_doc

        doc_meta = parse_theme_publish_doc(
            project.theme_id,
            ed_key,
            docs_themes_dir=docs_themes_dir,
            is_vertical=project.is_vertical,
        )

    if video_path is not None:
        eff_video = Path(video_path).expanduser()
    elif draft.get("video_path"):
        eff_video = Path(str(draft["video_path"])).expanduser()
    elif project is not None and ed is not None:
        eff_video = project.output_dir / f"{ed.output_stem}_4K.mp4"
    else:
        raise ValueError("必須指定 `<theme_id>` 或 `--video <path>`。")

    if title is not None:
        eff_title = title
    elif draft.get("title") is not None:
        eff_title = str(draft["title"])
    elif yt_spec and yt_spec.title:
        eff_title = yt_spec.title
    elif doc_meta.get("title"):
        eff_title = str(doc_meta["title"])
    elif project is not None and ed is not None:
        eff_title = f"{project.title_main} — {ed.name}" if project.title_main else ed.name
    else:
        eff_title = eff_video.stem

    if description is not None:
        eff_desc = description
    elif draft.get("description") is not None:
        eff_desc = str(draft["description"])
    elif yt_spec and yt_spec.description is not None:
        eff_desc = yt_spec.description
    elif doc_meta.get("description") is not None:
        eff_desc = str(doc_meta["description"])
    else:
        eff_desc = ""

    if tags is not None:
        eff_tags = list(tags)
    elif draft.get("tags") is not None:
        raw_tags = draft["tags"]
        eff_tags = [str(t).strip() for t in raw_tags if str(t).strip()] if isinstance(raw_tags, list) else []
    elif yt_spec and yt_spec.tags:
        eff_tags = list(yt_spec.tags)
    elif doc_meta.get("tags"):
        eff_tags = list(doc_meta["tags"])
    else:
        eff_tags = []

    if thumbnail_path is not None:
        eff_thumb: Optional[Path] = Path(thumbnail_path).expanduser()
    elif draft.get("thumbnail_path"):
        eff_thumb = Path(str(draft["thumbnail_path"])).expanduser()
    elif project is not None and ed_key is not None:
        eff_thumb = resolve_edition_thumbnail(project, ed_key, yt_spec=yt_spec)
        if eff_thumb is None and doc_meta.get("thumbnail_path"):
            cand = Path(str(doc_meta["thumbnail_path"])).expanduser()
            if cand.is_file():
                eff_thumb = cand
            elif (project.output_dir / cand.name).is_file():
                eff_thumb = project.output_dir / cand.name
    else:
        eff_thumb = None

    eff_category = str(
        category_id
        or draft.get("category_id")
        or (yt_spec.category_id if yt_spec else None)
        or "19"
    )
    eff_lang = str(
        default_language
        or draft.get("default_language")
        or (yt_spec.default_language if yt_spec else None)
        or "zh-Hant"
    )
    eff_privacy = str(
        privacy_status
        or draft.get("privacy_status")
        or (yt_spec.privacy_status if yt_spec else None)
        or "private"
    ).lower()
    eff_publish_at = publish_at if publish_at is not None else draft.get("publish_at")
    if made_for_kids is not None:
        eff_mfk = bool(made_for_kids)
    elif draft.get("made_for_kids") is not None:
        eff_mfk = bool(draft["made_for_kids"])
    elif yt_spec is not None:
        eff_mfk = bool(yt_spec.made_for_kids)
    else:
        eff_mfk = False

    eff_playlist = playlist if playlist is not None else (draft.get("playlist") or (yt_spec.playlist if yt_spec else None))
    eff_rec_date = (
        recording_date
        if recording_date is not None
        else (draft.get("recording_date") or (yt_spec.recording_date if yt_spec else None))
    )

    return {
        "theme_id": project.theme_id if project is not None else draft.get("theme_id"),
        "edition": ed_key if ed_key is not None else draft.get("edition"),
        "video_path": eff_video,
        "thumbnail_path": eff_thumb,
        "title": eff_title.strip(),
        "description": eff_desc,
        "tags": eff_tags,
        "category_id": eff_category,
        "default_language": eff_lang,
        "privacy_status": eff_privacy,
        "publish_at": str(eff_publish_at).strip() if eff_publish_at else None,
        "made_for_kids": eff_mfk,
        "playlist": str(eff_playlist).strip() if eff_playlist else None,
        "recording_date": str(eff_rec_date).strip() if eff_rec_date else None,
    }


def build_video_resource_body(meta: dict) -> dict:
    """Build the JSON metadata body for YouTube `videos.insert`."""
    snippet: Dict[str, object] = {
        "title": meta["title"],
        "description": meta["description"],
        "categoryId": str(meta.get("category_id") or "19"),
        "defaultLanguage": str(meta.get("default_language") or "zh-Hant"),
    }
    if meta.get("tags"):
        snippet["tags"] = list(meta["tags"])

    status: Dict[str, object] = {
        "privacyStatus": str(meta.get("privacy_status") or "private"),
        "selfDeclaredMadeForKids": bool(meta.get("made_for_kids", False)),
    }
    if meta.get("publish_at"):
        status["publishAt"] = meta["publish_at"]

    body: Dict[str, object] = {"snippet": snippet, "status": status}
    if meta.get("recording_date"):
        body["recordingDetails"] = {"recordingDate": meta["recording_date"]}
    return body


def validate_upload_request(
    meta: dict,
    *,
    allow_preview: bool = False,
    probe_fn: Optional[Callable[[Path], Dict[str, object]]] = None,
    now_utc: Optional[datetime] = None,
) -> Dict[str, object]:
    """Validate video file, metadata limits, chapters, schedule, thumbnail, and Shorts rules."""
    eff_probe_fn = probe_fn or probe_video_details
    errors: List[str] = []
    warnings: List[str] = []
    probe: Optional[Dict[str, object]] = None
    is_shorts = False

    video_path = Path(meta["video_path"])
    if not video_path.is_file():
        errors.append(f"找不到要上傳的影片檔案：{video_path}")
    elif video_path.stat().st_size == 0:
        errors.append(f"影片檔案大小為 0 bytes：{video_path}")
    else:
        name_upper = video_path.name.upper()
        if not allow_preview and ("_PREVIEW" in name_upper or "_720P" in name_upper):
            errors.append(
                f"偵測到預覽／720p 分享版檔名 ({video_path.name})，預設阻擋上傳（若確定上傳請加 --allow-preview）。"
            )
        try:
            probe = eff_probe_fn(video_path)
        except Exception as exc:
            errors.append(f"無法解析影片串流資訊 ({video_path.name})：{exc}")

    if probe is not None:
        w = int(probe.get("width") or 0)
        h = int(probe.get("height") or 0)
        dur = float(probe.get("duration") or 0.0)
        if not probe.get("has_audio"):
            warnings.append("影片未偵測到音軌（將以純影像上傳）。")
        if not allow_preview and w > 0 and h > 0 and max(w, h) <= 1280 and min(w, h) <= 720:
            errors.append(
                f"影片解析度僅 {w}x{h}（疑似預覽版或 720p 分享版），預設阻擋上傳（若確定上傳請加 --allow-preview）。"
            )
        if h > w and dur <= SHORTS_MAX_DURATION_SEC:
            is_shorts = True
            if dur > 60.0:
                warnings.append(
                    f"此為超過 60 秒的直式 YouTube Shorts ({dur:.1f}s)；若使用含 Content ID 宣告的配樂，可能會被全球封鎖。"
                )
        if h > w and 179.5 <= dur <= 180.5:
            warnings.append(
                f"直式影片長度 {dur:.2f}s 接近 Shorts 3 分鐘上限邊界，YouTube 可能歸類為一般長片或 Shorts。"
            )
        if is_shorts:
            combined_text = f"{meta.get('title', '')} {meta.get('description', '')} {' '.join(meta.get('tags') or [])}"
            if "#shorts" not in combined_text.lower():
                warnings.append("建議於標題、說明或標籤加入 `#Shorts` 標記以利 Shorts 檢索。")

    title = str(meta.get("title") or "")
    if not title:
        errors.append("影片標題 (title) 不可為空。")
    if len(title) > MAX_TITLE_LEN:
        errors.append(f"影片標題長度超過上限 ({len(title)} > {MAX_TITLE_LEN} 字元)。")
    if "<" in title or ">" in title:
        errors.append("影片標題不可包含 `<` 或 `>` 字元。")

    description = str(meta.get("description") or "")
    if len(description) > MAX_DESCRIPTION_LEN:
        errors.append(f"影片說明長度超過上限 ({len(description)} > {MAX_DESCRIPTION_LEN} 字元)。")
    if "<" in description or ">" in description:
        errors.append("影片說明 (description) 不可包含 `<` 或 `>` 字元。")

    tags = list(meta.get("tags") or [])
    tags_len = compute_tags_char_length(tags)
    if tags_len > MAX_TAGS_TOTAL_LEN:
        errors.append(f"標籤 (tags) 換算總長度超過 YouTube 上限 ({tags_len} > {MAX_TAGS_TOTAL_LEN} 字元，含逗號與引號)。")

    privacy = str(meta.get("privacy_status") or "").lower()
    if privacy not in VALID_PRIVACY_STATUSES:
        errors.append(f"無效的隱私狀態：{privacy!r}（可選：{', '.join(VALID_PRIVACY_STATUSES)}）。")

    publish_at = meta.get("publish_at")
    if publish_at:
        try:
            validate_rfc3339_future(str(publish_at), now_utc=now_utc)
        except ValueError as exc:
            errors.append(str(exc))
        if privacy != "private":
            errors.append("設定排程發布時間 (`--publish-at`) 時，隱私狀態必須為 `private`。")

    thumb_path = meta.get("thumbnail_path")
    if thumb_path is not None:
        tp = Path(thumb_path)
        if not tp.is_file():
            errors.append(f"找不到指定的縮圖檔案：{tp}")
        else:
            if tp.suffix.lower() not in SUPPORTED_THUMBNAIL_SUFFIXES:
                errors.append(f"縮圖格式不支援 ({tp.suffix})，僅接受 JPEG / PNG。")
            t_size = tp.stat().st_size
            if t_size < 4:
                errors.append(f"縮圖檔案過小或已損毀 ({t_size} bytes)：{tp}")
            elif t_size > MAX_THUMBNAIL_BYTES:
                errors.append(
                    f"縮圖檔案超過 YouTube 2 MB 建議上限 ({t_size / (1024 * 1024):.2f} MB)：{tp}"
                )

    chapters = extract_chapters_from_description(description)
    if chapters:
        total_dur = float(probe["duration"]) if (probe is not None and probe.get("duration") is not None) else None
        for issue in validate_youtube_chapters(chapters, total_dur=total_dur):
            warnings.append(f"章節預檢：{issue}")

    return {
        "errors": errors,
        "warnings": warnings,
        "probe": probe,
        "is_shorts": is_shorts,
    }
