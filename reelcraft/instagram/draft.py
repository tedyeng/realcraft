"""Instagram Reels dedicated draft generator (native IG doc block, rule fallback, and IG Gemini prompt)."""

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from reelcraft.curator import DEFAULT_VLM_MODEL, call_gemini_json, resolve_gemini_api_key
from reelcraft.instagram.metadata import (
    DEFAULT_THUMB_OFFSET_MS,
    MAX_CAPTION_LEN,
    MAX_HASHTAGS,
    resolve_ig_video_path,
)
from reelcraft.models import REPO_ROOT, ThemeProject
from reelcraft.youtube.draft import parse_theme_publish_doc

_FENCE_RE = re.compile(r"^[ \t]*```(?:[a-zA-Z0-9_-]*)?[ \t]*\n(.*?)\n[ \t]*```", re.MULTILINE | re.DOTALL)
_IG_SECTION_RE = re.compile(r"^###\s+.*Instagram\s+Reels.*$", re.MULTILINE | re.IGNORECASE)
_CHAPTER_TS_LINE_RE = re.compile(r"^\s*(?:\d+:)?\d{1,2}:\d{2}\s+\S")
_CHAPTER_HEADER_LINE_RE = re.compile(r"^\s*(?:[#*>\-]+\s*)?.*(?:章節時間軸|Chapters).*$", re.IGNORECASE)
_YT_CTA_LINE_RE = re.compile(r"(?:訂閱|開啟小鈴鐺|按讚訂閱|YouTube\s*頻道|完整版.*YouTube)", re.IGNORECASE)
_URL_RE = re.compile(r"https?://\S+")
_HASHTAG_RE = re.compile(r"(?<!\w)#([^\s#]+)")


def default_ig_draft_path(theme_id: str, ed_key: str) -> Path:
    """Return the default editable Instagram draft JSON path under `tmp/`."""
    return REPO_ROOT / "tmp" / f"publish_{theme_id}_{ed_key}_ig.json"


def parse_ig_reels_section(doc_path: Path) -> Optional[str]:
    """Extract the first fenced block under a `### Instagram Reels...` heading in `docs/themes/<id>.md`."""
    path = Path(doc_path)
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    m = _IG_SECTION_RE.search(text)
    if not m:
        return None
    rest = text[m.end():]
    next_heading = re.search(r"^#{2,3}\s+", rest, re.MULTILINE)
    section_body = rest[: next_heading.start()] if next_heading else rest
    fm = _FENCE_RE.search(section_body)
    if fm:
        cleaned = fm.group(1).strip()
        return cleaned if cleaned else None
    return None


def _dedupe_hashtags(raw_tags: List[str], max_hashtags: int = MAX_HASHTAGS) -> List[str]:
    seen = set()
    kept: List[str] = []
    for raw in raw_tags:
        tag = str(raw).strip().lstrip("#").rstrip(".,;:!?)】）")
        if not tag or tag.lower() == "shorts":
            continue
        low = tag.lower()
        if low in seen:
            continue
        seen.add(low)
        kept.append(tag)
        if len(kept) >= max_hashtags:
            break
    return kept


def clean_caption_for_ig(
    text: str,
    *,
    extra_hashtags: Optional[List[str]] = None,
    max_len: int = MAX_CAPTION_LEN,
    max_hashtags: int = MAX_HASHTAGS,
) -> Tuple[str, List[str]]:
    """Strip YouTube chapters, URLs, `#Shorts`, and YT CTAs while enforcing IG length/hashtag limits."""
    raw_lines = (text or "").splitlines()
    found_tags = _HASHTAG_RE.findall(text or "")
    if extra_hashtags:
        found_tags.extend(extra_hashtags)
    hashtags = _dedupe_hashtags(found_tags, max_hashtags=max_hashtags)

    body_lines: List[str] = []
    in_chapters = False
    for line in raw_lines:
        stripped = line.strip()
        if _CHAPTER_HEADER_LINE_RE.match(stripped):
            in_chapters = True
            continue
        if in_chapters:
            if not stripped:
                in_chapters = False
            continue
        if _CHAPTER_TS_LINE_RE.match(stripped):
            continue
        if _YT_CTA_LINE_RE.search(stripped):
            continue
        no_url = _URL_RE.sub("", line)
        # Remove pure hashtag-only lines; we append a clean deduplicated hashtag line at the bottom.
        without_tags = _HASHTAG_RE.sub("", no_url).strip()
        if not without_tags and stripped:
            continue
        cleaned_line = re.sub(r"[ \t]{2,}", " ", re.sub(r"(?i)#shorts\b", "", no_url)).rstrip()
        body_lines.append(cleaned_line)

    # Collapse excessive blank lines
    body_text = re.sub(r"\n{3,}", "\n\n", "\n".join(body_lines)).strip()
    # Strip trailing inline `#tag` leftovers from body if already emitted in tag block
    if hashtags:
        body_text = re.sub(r"[ \t]+$", "", _HASHTAG_RE.sub("", body_text), flags=re.MULTILINE).strip()
        body_text = re.sub(r"\n{3,}", "\n\n", body_text).strip()

    tag_line = " ".join(f"#{t}" for t in hashtags)
    if not tag_line:
        final_caption = body_text[:max_len].rstrip()
        return final_caption, []

    if not body_text:
        while hashtags and len(" ".join(f"#{t}" for t in hashtags)) > max_len:
            hashtags.pop()
        return " ".join(f"#{t}" for t in hashtags), hashtags

    tag_block = f"\n\n{tag_line}"
    budget = max_len - len(tag_block)
    if budget <= 0:
        while hashtags and len(" ".join(f"#{t}" for t in hashtags)) > max_len:
            hashtags.pop()
        return " ".join(f"#{t}" for t in hashtags), hashtags

    if len(body_text) > budget:
        trimmed = body_text[:budget]
        cut = max(trimmed.rfind("\n"), trimmed.rfind("。"), trimmed.rfind(" "))
        if cut >= int(budget * 0.5):
            trimmed = trimmed[:cut]
        body_text = trimmed.rstrip()

    return f"{body_text}{tag_block}", hashtags


def generate_ig_ai_copy(
    project: ThemeProject,
    ed_key: str,
    *,
    base_caption: str = "",
    model: str = DEFAULT_VLM_MODEL,
) -> Dict[str, object]:
    """Generate Instagram Reels-specific copy via Gemini using a dedicated IG Reels prompt."""
    api_key = resolve_gemini_api_key()
    if not api_key:
        raise RuntimeError("啟用 `--ai` 需要在 `.env` 或環境變數設定有效的 `GEMINI_API_KEY`。")

    ed = project.editions[ed_key]
    prompt = (
        "你是一位擅長旅遊與生活紀實電影感短影音的 Instagram Reels 文案編輯。\n"
        "請根據以下資訊，撰寫一則專為 Instagram Reels 設計的繁體中文貼文文案與精選 Hashtags。\n"
        "要求：\n"
        "1. 第一句必須是吸引滑動者停下來的開場 Hook（有畫面感、簡短有力）。\n"
        "2. 內文採用短段落與適當換行，易在手機螢幕快速掃讀，語氣自然、具旅行電影感。\n"
        "3. 嚴禁包含任何 YouTube Chapters 時間戳（例如 00:00 開場）、任何網址（http/https）、"
        "`#Shorts` 標籤，以及「按讚訂閱開啟小鈴鐺」等 YouTube 用語。\n"
        "4. 產出 8～15 個精選 Instagram Hashtags（兼顧地點、氛圍與攝影標籤，不含 # 符號，最多 30 個）。\n"
        "5. 總字數（含 Hashtags）必須 <= 2200 字元。\n"
        "請只回傳 JSON 物件：{\"caption\": \"不含 hashtag 區塊的正文\", \"hashtags\": [\"標籤1\", \"標籤2\"]}\n\n"
        f"主題標題：{project.title_main}\n"
        f"副標題：{project.title_sub}\n"
        f"版本：{ed.name} ({ed_key})\n"
        f"既有參考文案：\n{base_caption[:1800]}\n"
    )
    res = call_gemini_json([{"text": prompt}], api_key=api_key, model=model)
    raw_caption = str(res.get("caption") or "").strip() if isinstance(res, dict) else ""
    raw_tags = res.get("hashtags") if isinstance(res, dict) and isinstance(res.get("hashtags"), list) else []
    cleaned, tags = clean_caption_for_ig(
        raw_caption,
        extra_hashtags=[str(t) for t in raw_tags],
        max_len=MAX_CAPTION_LEN,
        max_hashtags=MAX_HASHTAGS,
    )
    return {"caption": cleaned, "hashtags": tags}


def resolve_ig_caption_from_project(
    project: ThemeProject,
    ed_key: str,
    *,
    docs_themes_dir: Optional[Path] = None,
) -> Tuple[str, List[str], str]:
    """Resolve Instagram caption, hashtags, and source tag for `(project, ed_key)`.

    Priority:
    1. Dedicated `### Instagram Reels...` fenced block in `docs/themes/<theme_id>.md`
    2. Converted YouTube publish doc via `parse_theme_publish_doc(theme_id, ed_key, is_vertical=True)`
    3. Fallback to `project.title_main` / `project.title_sub`
    """
    themes_dir = Path(docs_themes_dir) if docs_themes_dir is not None else (REPO_ROOT / "docs" / "themes")
    doc_path = themes_dir / f"{project.theme_id}.md"

    native_ig = parse_ig_reels_section(doc_path)
    if native_ig:
        caption, hashtags = clean_caption_for_ig(native_ig)
        return caption, hashtags, "ig_doc_section"

    parsed_yt = parse_theme_publish_doc(
        project.theme_id,
        ed_key,
        docs_themes_dir=themes_dir,
        is_vertical=True,
    )
    fallback_parts: List[str] = []
    if parsed_yt.get("title"):
        fallback_parts.append(str(parsed_yt["title"]))
    if parsed_yt.get("description"):
        fallback_parts.append(str(parsed_yt["description"]))
    if fallback_parts:
        caption, hashtags = clean_caption_for_ig(
            "\n\n".join(fallback_parts),
            extra_hashtags=list(parsed_yt.get("tags") or []),
        )
        return caption, hashtags, "theme_doc_converted"

    caption, hashtags = clean_caption_for_ig(f"{project.title_main}\n{project.title_sub}".strip())
    return caption, hashtags, "project_title_fallback"


def build_ig_publish_draft(
    project: ThemeProject,
    ed_key: str,
    *,
    use_ai: bool = False,
    model: str = DEFAULT_VLM_MODEL,
    prefer_4k: bool = False,
) -> dict:
    """Build an editable Instagram Reels publish draft JSON for `(project, ed_key)`."""
    video_path, _ = resolve_ig_video_path(project, ed_key, prefer_4k=prefer_4k)
    caption, hashtags, source = resolve_ig_caption_from_project(project, ed_key)

    if use_ai:
        ai_context = caption
        timeline_path = REPO_ROOT / "docs" / "themes" / f"{project.theme_id}_timeline.md"
        if source == "project_title_fallback" and timeline_path.is_file():
            tl_text = timeline_path.read_text(encoding="utf-8")
            ai_context = f"{caption}\n\n分鏡與場景參考（僅供理解內容，勿輸出時間戳）：\n{tl_text[:1400]}"
        ai_res = generate_ig_ai_copy(project, ed_key, base_caption=ai_context, model=model)
        caption = str(ai_res["caption"])
        hashtags = list(ai_res["hashtags"])
        source = f"{source}+ai"

    return {
        "platform": "ig",
        "theme_id": project.theme_id,
        "edition": ed_key,
        "video_path": str(video_path),
        "caption": caption,
        "hashtags": hashtags,
        "thumb_offset_ms": DEFAULT_THUMB_OFFSET_MS,
        "share_to_feed": True,
        "source": source,
    }
