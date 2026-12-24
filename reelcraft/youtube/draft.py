"""Theme doc parsing, timeline chapter syncing, Gemini SEO copy generation, and draft JSON builder."""

import re
import textwrap
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from reelcraft.curator import DEFAULT_VLM_MODEL, call_gemini_json, resolve_gemini_api_key
from reelcraft.models import REPO_ROOT, ThemeProject
from reelcraft.timeline import (
    compute_timeline_plan,
    extract_chapters_from_description,
    format_youtube_chapters,
)

_FENCE_RE = re.compile(r"^[ \t]*```(?:[a-zA-Z0-9_-]*)?[ \t]*\n(.*?)\n[ \t]*```", re.MULTILINE | re.DOTALL)
_HASHTAG_RE = re.compile(r"#([^\s#]+)")
_THUMB_LINE_RE = re.compile(r"對應縮圖[：:]\s*`([^`]+)`")
_CHAPTER_HEADER_RE = re.compile(r"^.*(?:章節時間軸|Chapters).*$", re.IGNORECASE)
_CHAPTER_TS_RE = re.compile(r"^\s*(?:\d+:)?\d{1,2}:\d{2}\s+\S")
_TIMELINE_ED_RE = re.compile(r"\(`([^`]+)`\)")


def default_draft_path(theme_id: str, ed_key: str) -> Path:
    """Return the default editable draft JSON location under `tmp/`."""
    return REPO_ROOT / "tmp" / f"publish_{theme_id}_{ed_key}.json"


def _trim_tags_to_limit(tags: List[str], max_len: int = 500) -> List[str]:
    from reelcraft.youtube.metadata import compute_tags_char_length

    seen = set()
    kept: List[str] = []
    for raw in tags:
        tag = str(raw).strip().lstrip("#")
        if not tag or tag.lower() in seen:
            continue
        candidate = [*kept, tag]
        if compute_tags_char_length(candidate) > max_len:
            break
        kept.append(tag)
        seen.add(tag.lower())
    return kept


def _extract_hashtags_as_tags(description: str) -> List[str]:
    found = _HASHTAG_RE.findall(description or "")
    return _trim_tags_to_limit(found)


def _split_csv_tags(raw_text: str) -> List[str]:
    cleaned = raw_text.replace("\n", ",")
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    return _trim_tags_to_limit(parts)


def parse_timeline_chapters_doc(timeline_path: Path) -> Tuple[Optional[str], List[str]]:
    """Parse `(edition_key, chapter_lines)` from `docs/themes/<theme_id>_timeline.md`."""
    path = Path(timeline_path)
    if not path.is_file():
        return None, []
    text = path.read_text(encoding="utf-8")
    first_line = text.splitlines()[0] if text else ""
    m_ed = _TIMELINE_ED_RE.search(first_line)
    ed_key = m_ed.group(1).strip() if m_ed else None

    sec_match = re.search(r"^##\s+.*(?:YouTube\s*自動章節|Chapters).*$", text, re.MULTILINE | re.IGNORECASE)
    if not sec_match:
        return ed_key, []
    rest = text[sec_match.end():]
    next_sec = re.search(r"^##\s+", rest, re.MULTILINE)
    section_body = rest[: next_sec.start()] if next_sec else rest

    fence_m = _FENCE_RE.search(section_body)
    if fence_m:
        chapters = extract_chapters_from_description(fence_m.group(1))
        if chapters:
            return ed_key, chapters
    return ed_key, extract_chapters_from_description(section_body)


def _heading_matches_edition(heading: str, ed_key: str) -> bool:
    h = heading.strip()
    key = ed_key.strip()
    if len(key) == 1 and key.isalpha() and key.isupper():
        if re.search(rf"方案\s*{re.escape(key)}\b", h):
            return True
        if re.search(rf"\b{re.escape(key)}\b", h):
            return True
        if key == "C" and re.search(r"Slow\s*TV|完整.*版", h, re.IGNORECASE) and not re.search(r"方案\s*[ABDE-Z]", h):
            return True
        return False
    if key.lower() == "short":
        if re.search(r"方案\s*[A-Z]", h):
            return False
        if re.search(r"Slow\s*TV", h, re.IGNORECASE):
            return False
        return bool(re.search(r"終極電影版|精華.*版|電影版|\bshort\b", h, re.IGNORECASE))
    return bool(re.search(rf"\b{re.escape(key)}\b", h, re.IGNORECASE))


def _parse_pattern_a_blocks(text: str, ed_key: str) -> Optional[dict]:
    """Parse multi-edition fenced blocks containing `【標題】` and `【說明】`."""
    parts = re.split(r"(?m)^###\s+(.+)$", text)
    entries: List[Tuple[str, str, Optional[str]]] = []

    if len(parts) > 1:
        for idx in range(1, len(parts), 2):
            heading = parts[idx].strip()
            body = parts[idx + 1]
            for fm in _FENCE_RE.finditer(body):
                content = fm.group(1)
                if "【標題】" in content and "【說明】" in content:
                    thumb_m = _THUMB_LINE_RE.search(body[: fm.start()])
                    thumb_raw = thumb_m.group(1).strip() if thumb_m else None
                    entries.append((heading, content, thumb_raw))
                    break
    else:
        for fm in _FENCE_RE.finditer(text):
            content = fm.group(1)
            if "【標題】" in content and "【說明】" in content:
                thumb_m = _THUMB_LINE_RE.search(text[: fm.start()])
                thumb_raw = thumb_m.group(1).strip() if thumb_m else None
                entries.append(("", content, thumb_raw))

    if not entries:
        return None

    chosen = next((e for e in entries if _heading_matches_edition(e[0], ed_key)), None)
    if chosen is None:
        if len(entries) == 1:
            chosen = entries[0]
        else:
            return None

    _, block, thumb_raw = chosen
    after_title = block.split("【標題】", 1)[1]
    title_part, desc_part = after_title.split("【說明】", 1)
    title_lines = [ln.strip() for ln in title_part.splitlines() if ln.strip()]
    title = title_lines[0] if title_lines else None
    description = desc_part.strip()
    tags = _extract_hashtags_as_tags(description)
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "thumbnail_path": thumb_raw,
    }


def _parse_pattern_b_sections(text: str) -> Optional[dict]:
    """Parse separate `### 標題建議`, `### 說明欄`, `### YouTube Studio 標籤` subsections."""
    parts = re.split(r"(?m)^###\s+(.+)$", text)
    if len(parts) < 3:
        return None
    title: Optional[str] = None
    description: Optional[str] = None
    tags: List[str] = []

    for idx in range(1, len(parts), 2):
        heading = parts[idx].strip()
        body = parts[idx + 1]
        fm = _FENCE_RE.search(body)
        if not fm:
            continue
        fenced = fm.group(1).strip()
        if title is None and re.search(r"標題建議|影片標題", heading):
            t_lines = [ln.strip() for ln in fenced.splitlines() if ln.strip()]
            if t_lines:
                title = t_lines[0]
        elif description is None and re.search(r"^說明欄|影片說明", heading):
            description = fenced
        elif not tags and re.search(r"標籤|Tags", heading, re.IGNORECASE):
            tags = _split_csv_tags(fenced)

    if title is None and description is None and not tags:
        return None
    if not tags and description:
        tags = _extract_hashtags_as_tags(description)
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "thumbnail_path": None,
    }


def _parse_pattern_c_shorts(text: str) -> Optional[dict]:
    """Parse `### YouTube Shorts ...` inline bullet format."""
    m_sec = re.search(r"(?m)^###\s+YouTube\s+Shorts.*$", text, re.IGNORECASE)
    if not m_sec:
        return None
    rest = text[m_sec.end():]
    next_h = re.search(r"(?m)^#{2,3}\s+", rest)
    body = rest[: next_h.start()] if next_h else rest

    m_title = re.search(r"-\s*\*\*標題\*\*[：:]\s*`([^`]+)`", body)
    title = m_title.group(1).strip() if m_title else None

    description: Optional[str] = None
    m_desc_hdr = re.search(r"-\s*\*\*說明\*\*[：:]", body)
    if m_desc_hdr:
        fm = _FENCE_RE.search(body[m_desc_hdr.end():])
        if fm:
            description = textwrap.dedent(fm.group(1)).strip()

    tags: List[str] = []
    m_tags_hdr = re.search(r"-\s*\*\*(?:Tags|標籤)\*\*[：:]", body, re.IGNORECASE)
    if m_tags_hdr:
        fm = _FENCE_RE.search(body[m_tags_hdr.end():])
        if fm:
            tags = _split_csv_tags(textwrap.dedent(fm.group(1)).strip())

    if title is None and description is None and not tags:
        return None
    if not tags and description:
        tags = _extract_hashtags_as_tags(description)
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "thumbnail_path": None,
    }


def _merge_chapters_into_description(
    description: str,
    chapters: List[str],
    *,
    is_vertical: bool = False,
) -> str:
    """Replace existing chapter timestamp block or insert chapters before trailing hashtags."""
    if not chapters:
        return description
    desc = (description or "").strip()
    if not desc:
        if is_vertical:
            return ""
        return "⏱ 章節時間軸 (Chapters)\n" + "\n".join(chapters)

    lines = desc.splitlines()
    for idx, line in enumerate(lines):
        if _CHAPTER_HEADER_RE.match(line):
            end_idx = idx + 1
            while end_idx < len(lines) and _CHAPTER_TS_RE.match(lines[end_idx]):
                end_idx += 1
            new_lines = [*lines[: idx + 1], *chapters, *lines[end_idx:]]
            return "\n".join(new_lines).strip()

    if is_vertical or extract_chapters_from_description(desc):
        return desc

    chapter_block = ["", "⏱ 章節時間軸 (Chapters)", *chapters]
    # Insert before trailing pure-hashtag line(s) if present
    insert_at = len(lines)
    while insert_at > 0 and lines[insert_at - 1].strip() == "":
        insert_at -= 1
    if insert_at > 0 and lines[insert_at - 1].strip().startswith("#"):
        hash_start = insert_at - 1
        while hash_start > 0 and lines[hash_start - 1].strip().startswith("#"):
            hash_start -= 1
        merged = [*lines[:hash_start], *chapter_block[1:], "", *lines[hash_start:]]
        return "\n".join(merged).strip()

    return "\n".join([*lines, *chapter_block]).strip()


def parse_theme_publish_doc(
    theme_id: str,
    ed_key: str,
    *,
    docs_themes_dir: Optional[Path] = None,
    is_vertical: bool = False,
) -> dict:
    """Parse title/description/tags/thumbnail from `docs/themes/<theme_id>.md` and sync matching `_timeline.md` chapters."""
    docs_dir = Path(docs_themes_dir) if docs_themes_dir is not None else (REPO_ROOT / "docs" / "themes")
    doc_path = docs_dir / f"{theme_id}.md"
    timeline_path = docs_dir / f"{theme_id}_timeline.md"

    parsed: Dict[str, object] = {
        "title": None,
        "description": None,
        "tags": [],
        "thumbnail_path": None,
        "chapters": [],
        "source_doc": None,
    }

    if doc_path.is_file():
        text = doc_path.read_text(encoding="utf-8")
        matched = (
            _parse_pattern_a_blocks(text, ed_key)
            or _parse_pattern_c_shorts(text)
            or _parse_pattern_b_sections(text)
        )
        if matched is not None:
            parsed.update(matched)
            parsed["source_doc"] = str(doc_path)

    tl_ed_key, tl_chapters = parse_timeline_chapters_doc(timeline_path)
    if tl_chapters and (tl_ed_key is None or tl_ed_key == ed_key):
        parsed["chapters"] = tl_chapters
        cur_desc = str(parsed.get("description") or "")
        merged_desc = _merge_chapters_into_description(cur_desc, tl_chapters, is_vertical=is_vertical)
        parsed["description"] = merged_desc or None
        if parsed["source_doc"] is None:
            parsed["source_doc"] = str(timeline_path)
    elif parsed.get("description"):
        parsed["chapters"] = extract_chapters_from_description(str(parsed["description"]))

    return parsed


def _estimate_edition_chapters(project: ThemeProject, ed_key: str) -> List[str]:
    ed = project.editions[ed_key]
    if not ed.clips:
        return []
    durations = [float(c["dur"]) for c in ed.clips]
    xfade = float(project.scene_xfade_sec or (0.30 if project.is_vertical else 0.50))
    plan = compute_timeline_plan(ed.clips, durations, xfade, chapter2_keyword=ed.chapter2_keyword)
    return format_youtube_chapters(project, plan["caption_events"])


def generate_ai_publish_copy(
    project: ThemeProject,
    ed_key: str,
    *,
    chapters: Optional[List[str]] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> dict:
    """Generate YouTube SEO title, description, and tags via Gemini following docs/04 guidelines."""
    key = resolve_gemini_api_key(api_key)
    if not key:
        raise RuntimeError(
            "找不到有效的 GEMINI_API_KEY。請在專案根目錄 `.env` 填入 `GEMINI_API_KEY=\"...\"` 或設定環境變數後再使用 `--ai`。"
        )
    ed = project.editions[ed_key]
    eff_chapters = list(chapters) if chapters is not None else _estimate_edition_chapters(project, ed_key)
    captions = [str(c["caption"][0]) for c in ed.clips if c.get("caption")]
    is_vert = project.is_vertical
    eff_model = (model or "").strip() or DEFAULT_VLM_MODEL

    prompt = (
        "你是一位擅長旅遊紀錄片與短影音 SEO 的 YouTube 頻道主編。\n"
        f"【影片主標題】{project.title_main}\n"
        f"【副標題】{project.title_sub}\n"
        f"【片尾落款】{project.outro_text}\n"
        f"【畫幅格式】{'9:16 直式 YouTube Shorts' if is_vert else '16:9 橫式 4K 60fps 紀錄片'}\n"
        f"【版本名稱】{ed.name} (key={ed_key})\n"
        f"【關鍵章節小標】{', '.join(captions) if captions else '（無）'}\n"
        f"【章節時間軸】\n" + ("\n".join(eff_chapters) if eff_chapters else "（無）") + "\n\n"
        "請參考以下規範撰寫繁體中文 YouTube 發布文案：\n"
        "1. title 須 <= 100 字元且不可包含 `<` 或 `>`，直式 Shorts 建議含 `#Shorts`。\n"
        "2. description 須 <= 5000 字元；橫式影片請完整保留上述章節時間軸（若達 3 段以上）並於末尾附上 5–10 個 `#hashtag`。\n"
        "3. tags 為字串陣列，換算含逗號與引號總長度須 <= 500 字元。\n\n"
        '請嚴格回傳 JSON 物件：{"title":"...","description":"...","tags":["..."]}'
    )

    resp = call_gemini_json([{"text": prompt}], api_key=key, model=eff_model)
    title = str(resp.get("title") or "").replace("<", "").replace(">", "").strip()[:100]
    description = str(resp.get("description") or "").strip()[:5000]
    raw_tags = resp.get("tags") if isinstance(resp.get("tags"), list) else []
    tags = _trim_tags_to_limit([str(t) for t in raw_tags])
    return {"title": title, "description": description, "tags": tags}


def build_publish_draft(
    project: ThemeProject,
    ed_key: str,
    *,
    use_ai: bool = False,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    docs_themes_dir: Optional[Path] = None,
) -> dict:
    """Build an editable YouTube publish draft dict combining spec, theme docs, and optional Gemini AI copy."""
    from reelcraft.youtube.metadata import resolve_edition_thumbnail

    ed = project.editions[ed_key]
    yt_spec = ed.youtube
    doc_meta = parse_theme_publish_doc(
        project.theme_id,
        ed_key,
        docs_themes_dir=docs_themes_dir,
        is_vertical=project.is_vertical,
    )

    if use_ai:
        ai_meta = generate_ai_publish_copy(
            project,
            ed_key,
            chapters=doc_meta.get("chapters") or None,
            api_key=api_key,
            model=model,
        )
        title = ai_meta["title"] or (yt_spec.title if yt_spec else None) or doc_meta.get("title") or f"{project.title_main} — {ed.name}"
        description = ai_meta["description"] or (yt_spec.description if yt_spec else None) or doc_meta.get("description") or ""
        tags = ai_meta["tags"] or (list(yt_spec.tags) if yt_spec and yt_spec.tags else list(doc_meta.get("tags") or []))
    else:
        title = (yt_spec.title if yt_spec and yt_spec.title else None) or doc_meta.get("title") or f"{project.title_main} — {ed.name}"
        description = (yt_spec.description if yt_spec and yt_spec.description is not None else None)
        if description is None:
            description = doc_meta.get("description") or ""
        tags = list(yt_spec.tags) if (yt_spec and yt_spec.tags) else list(doc_meta.get("tags") or [])

    thumb_path = resolve_edition_thumbnail(project, ed_key, yt_spec=yt_spec)
    if thumb_path is None and doc_meta.get("thumbnail_path"):
        cand = Path(str(doc_meta["thumbnail_path"])).expanduser()
        if cand.is_file():
            thumb_path = cand
        elif (project.output_dir / cand.name).is_file():
            thumb_path = project.output_dir / cand.name

    video_path = project.output_dir / f"{ed.output_stem}_4K.mp4"
    return {
        "theme_id": project.theme_id,
        "edition": ed_key,
        "video_path": str(video_path),
        "thumbnail_path": str(thumb_path) if thumb_path is not None else None,
        "title": str(title).strip(),
        "description": str(description),
        "tags": _trim_tags_to_limit(tags),
        "category_id": str(yt_spec.category_id if yt_spec else "19"),
        "default_language": str(yt_spec.default_language if yt_spec else "zh-Hant"),
        "privacy_status": str(yt_spec.privacy_status if yt_spec else "private"),
        "publish_at": None,
        "made_for_kids": bool(yt_spec.made_for_kids if yt_spec else False),
        "playlist": yt_spec.playlist if yt_spec else None,
        "recording_date": yt_spec.recording_date if yt_spec else None,
    }
