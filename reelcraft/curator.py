#!/usr/bin/env python3
"""
主題驅動「看菜點菜」式 VLM 槽位策展與草稿主題檔生成器 (theme_slot_curator.py)
功能：
  1. 讀取 Stage 1A 高召回分析 JSON 與三聯格縮圖聯絡表清單（contact_sheets manifest）
  2. 透過標準庫 urllib.request 以 HTTP Header `x-goog-api-key` 呼叫 Gemini Vision API
     - <= 4 張聯絡表：單批視覺盤點並動態歸納 4~6 個敘事槽位
     - > 4 張聯絡表：自動切換 Pass 1 逐批視覺篩選摘要 -> Pass 2 純文字全局開槽位
  3. 套用與 cinematic_render_engine.py 對齊之安全護欄：
     - recommend_ambient 防爆音正規化 (0 -> mute, 1<x<=100 -> /100, clamp [0.05, 1.0])
     - 時間軸字幕保護區（避開橫式 5.6s / 直式 3.2s 片頭大標題與片尾落款）及動態 cap_dur 夾限
     - 確定性轉場 trans 映射與同槽位拍攝時間排序
  4. 輸出結構化策展紀錄 curated_<theme_id>.json 與可直接執行 --preview 的 projects/<theme_id>_draft.py
"""

import argparse
import base64
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image

from reelcraft.models import REPO_ROOT

DEFAULT_VLM_MODEL = "gemini-flash-latest"
FALLBACK_VLM_MODELS = (
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-pro-latest",
    "gemini-2.5-flash",
)
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_SHEETS_PER_BATCH = 4
MAX_IMAGE_SIDE_PX = 2048
JPEG_QUALITY = 82
PLACEHOLDER_KEYS = {"your_gemini_api_key_here", "your_api_key_here", "changeme", "todo", "xxx"}


def parse_dotenv_file(dotenv_path: Path) -> Dict[str, str]:
    """零依賴解析專案 `.env` 設定檔（支援註解 `#`、`export KEY=VAL` 與單雙引號）。"""
    values: Dict[str, str] = {}
    if not dotenv_path.exists() or not dotenv_path.is_file():
        return values
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        key = k.strip()
        val = v.strip()
        if (val.startswith('"') and '"' in val[1:]):
            val = val[1: val.index('"', 1)].strip()
        elif (val.startswith("'") and "'" in val[1:]):
            val = val[1: val.index("'", 1)].strip()
        elif " #" in val:
            val = val.split(" #", 1)[0].strip()
        if key:
            values[key] = val
    return values


def resolve_gemini_api_key(explicit_key: Optional[str] = None, dotenv_path: Optional[Path] = None) -> str:
    """依序從明確參數 -> 環境變數 GEMINI_API_KEY -> 專案根目錄 `.env` 讀取有效金鑰（自動略過範例預設字串）。"""
    for candidate in (explicit_key, os.environ.get("GEMINI_API_KEY")):
        if candidate:
            cleaned = candidate.strip()
            if cleaned and cleaned.lower() not in PLACEHOLDER_KEYS:
                return cleaned

    env_override = os.environ.get("REELCRAFT_ENV_FILE")
    if dotenv_path is not None:
        target_env = dotenv_path
    elif env_override is not None:
        target_env = Path(env_override).expanduser() if env_override.strip() else None
    else:
        target_env = REPO_ROOT / ".env"

    if target_env is not None:
        file_vals = parse_dotenv_file(target_env)
        val = (file_vals.get("GEMINI_API_KEY") or "").strip()
        if val and val.lower() not in PLACEHOLDER_KEYS:
            return val
    return ""

LANE_BADGE_MAP = {
    "scenic_stable": "STAB",
    "action_focus": "ACT",
    "audio_moment": "AUD",
    "default": "DEF",
}


def sanitize_theme_id(raw: Optional[str], fallback: str = "custom_theme") -> str:
    """將主題名稱或資料夾名稱轉為安全、無路徑遍歷字元的檔案識別碼。"""
    if not raw:
        return fallback
    cleaned = re.sub(r"[\\/\s]+", "_", raw.strip())
    cleaned = cleaned.replace("..", "_")
    cleaned = re.sub(r"[^a-zA-Z0-9_\u4e00-\u9fff-]+", "_", cleaned)
    cleaned = cleaned.strip("._-")
    if not cleaned:
        return fallback
    return cleaned[:48]


def resolve_format_mode(videos: List[dict], requested: str = "auto") -> str:
    """依使用者指定或素材過半數寬高比決定畫幅模式 (landscape / reel)。"""
    if requested in ("landscape", "reel"):
        return requested
    if not videos:
        return "landscape"
    vert = sum(1 for v in videos if int(v.get("height", 0)) > int(v.get("width", 0)))
    return "reel" if vert >= (len(videos) / 2.0) else "landscape"


def default_target_duration(format_mode: str) -> float:
    return 32.0 if format_mode == "reel" else 70.0


def load_candidate_inventory(analysis_data: dict) -> Dict[int, dict]:
    """由 Stage 1A JSON 建立全域 #1..#N 候選片段索引表。"""
    inventory: Dict[int, dict] = {}
    seq = 0
    for v in analysis_data.get("videos", []):
        for seg in v.get("segments", []):
            seq += 1
            cid = int(seg.get("candidate_id") or seq)
            inventory[cid] = {
                "candidate_id": cid,
                "filename": v["filename"],
                "filepath": v["filepath"],
                "creation_epoch": float(v.get("creation_epoch", 0.0)),
                "creation_time_iso": v.get("creation_time_iso", ""),
                "is_hdr": bool(v.get("is_hdr", False)),
                "width": int(v.get("width", 0)),
                "height": int(v.get("height", 0)),
                "start": float(seg["start"]),
                "end": float(seg["end"]),
                "duration": float(seg["duration"]),
                "lane": seg.get("lane", "default"),
                "stability_score": float(seg.get("stability_score", 0.0)),
                "visual_score": float(seg.get("visual_score", 0.0)),
                "composite_score": float(seg.get("composite_score", 0.0)),
                "audio_score": float(seg.get("audio_score", 0.0)),
            }
    return inventory


def normalize_ambient(raw_val) -> Tuple[Optional[float], bool]:
    """正規化 VLM 回傳的原音倍率，防呆 500 倍爆音或轉型崩潰。回傳 (ambient, mute)。"""
    if raw_val is None or isinstance(raw_val, bool):
        return None, False
    try:
        val = float(raw_val)
    except (TypeError, ValueError):
        return None, False
    if math.isnan(val) or math.isinf(val):
        return None, False
    if val <= 0.0:
        return None, True
    if 1.0 < val <= 100.0:
        val = val / 100.0
    elif val > 100.0:
        return None, False
    clamped = max(0.05, min(1.0, val))
    return round(clamped, 2), False


def strip_json_fences(text: str) -> str:
    """移除模型偶發附加的 Markdown ```json ... ``` 外框。"""
    s = text.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    return s.strip()


def validate_and_normalize_curation(
    raw_curation: dict,
    candidates_by_id: Dict[int, dict],
    format_mode: str = "landscape",
    allow_vlm_reorder: bool = False,
) -> dict:
    """校驗 VLM 策展結果並套用防重複、時間排序、音量防呆、確定性轉場與時間軸字幕保護區。"""
    is_reel = format_mode == "reel"
    scene_xfade = 0.30 if is_reel else 0.50
    intro_safe_sec = 3.20 if is_reel else 5.60
    outro_safe_sec = 2.80 if is_reel else 3.00

    seen_ids = set()
    normalized_slots: List[dict] = []

    for s_idx, slot in enumerate(raw_curation.get("slots", []) or [], start=1):
        if not isinstance(slot, dict):
            continue
        raw_picks = slot.get("picks") or []
        valid_picks: List[dict] = []
        for p in raw_picks:
            if not isinstance(p, dict):
                continue
            try:
                cid = int(p.get("candidate_id"))
            except (TypeError, ValueError):
                continue
            if cid not in candidates_by_id or cid in seen_ids:
                continue
            seen_ids.add(cid)
            amb, is_mute = normalize_ambient(p.get("recommend_ambient"))
            cap_text = p.get("caption")
            if isinstance(cap_text, str):
                cap_text = re.sub(r"[\r\n]+", " ", cap_text).strip() or None
            else:
                cap_text = None
            role_note = re.sub(r"[\r\n]+", " ", str(p.get("role_note") or "")).strip()
            valid_picks.append({
                "candidate_id": cid,
                "role_note": role_note,
                "recommend_zoom": bool(p.get("recommend_zoom", False)),
                "ambient": amb,
                "mute": is_mute,
                "caption_raw": cap_text,
            })

        if not valid_picks:
            continue

        if not allow_vlm_reorder:
            valid_picks.sort(
                key=lambda item: (
                    candidates_by_id[item["candidate_id"]]["creation_epoch"],
                    candidates_by_id[item["candidate_id"]]["filename"],
                    candidates_by_id[item["candidate_id"]]["start"],
                )
            )

        slot_trans = str(slot.get("slot_transition") or "none").strip().lower()
        if slot_trans not in ("none", "fade", "fadeblack"):
            slot_trans = "none"

        normalized_slots.append({
            "slot_id": sanitize_theme_id(str(slot.get("slot_id") or f"slot_{s_idx}"), fallback=f"slot_{s_idx}"),
            "slot_name": re.sub(r"[\r\n]+", " ", str(slot.get("slot_name") or f"章節 {s_idx}")).strip(),
            "slot_transition": slot_trans,
            "rationale": re.sub(r"[\r\n]+", " ", str(slot.get("rationale") or "")).strip(),
            "picks": valid_picks,
        })

    # 1. 確定性轉場 (trans / trans_dur) 與模擬時間軸游標計算
    flat_clips: List[Tuple[int, dict]] = []
    timeline_cursor = 0.0
    prev_lane: Optional[str] = None
    global_idx = 0

    for slot_idx, slot in enumerate(normalized_slots):
        for in_slot_idx, pick in enumerate(slot["picks"]):
            cand = candidates_by_id[pick["candidate_id"]]
            dur = cand["duration"]
            if global_idx == 0:
                trans, trans_dur = "none", None
            elif in_slot_idx == 0:
                if slot["slot_transition"] == "fadeblack":
                    trans, trans_dur = "fadeblack", 0.8
                elif slot["slot_transition"] == "fade":
                    trans, trans_dur = "fade", None
                else:
                    trans, trans_dur = "none", None
            else:
                # 跨特寫／人聲互動與風景之間一律硬切，避免人臉浮在樹枝／河面上的半透明殘影
                if prev_lane in ("action_focus", "audio_moment") or cand["lane"] in ("action_focus", "audio_moment"):
                    trans, trans_dur = "none", None
                else:
                    trans, trans_dur = "fade", None

            eff_td = 0.0 if trans == "none" else (float(trans_dur) if trans_dur is not None else scene_xfade)
            if global_idx > 0:
                timeline_cursor = max(0.0, timeline_cursor - eff_td)
            clip_st = round(timeline_cursor, 2)
            clip_et = round(timeline_cursor + dur, 2)
            timeline_cursor += dur

            pick["trans"] = trans
            pick["trans_dur"] = trans_dur
            pick["timeline_start"] = clip_st
            pick["timeline_end"] = clip_et
            pick["caption"] = None
            flat_clips.append((slot_idx, pick))
            prev_lane = cand["lane"]
            global_idx += 1

    total_est_dur = round(timeline_cursor, 2)

    # 2. 時間軸字幕保護區（片頭大標題 + 片尾落款 + 動態 cap_dur 夾限 + 同槽位順延）
    total_count = len(flat_clips)
    for slot_idx, slot in enumerate(normalized_slots):
        pending_caption: Optional[str] = None
        for pick in slot["picks"]:
            cand = candidates_by_id[pick["candidate_id"]]
            dur = cand["duration"]
            cap_text = pick.get("caption_raw") or pending_caption
            if not cap_text:
                continue

            is_last_overall = (total_count > 0 and pick is flat_clips[-1][1])
            in_intro_zone = pick["timeline_start"] < intro_safe_sec
            if in_intro_zone:
                # 落入片頭大標題保護區：暫存嘗試順延給同槽位下一合規鏡
                pending_caption = cap_text
                continue

            if is_last_overall or dur < 2.6:
                pending_caption = None
                continue

            cap_dur = round(min(4.0, max(1.8, dur - 0.8)), 1)
            cap_end = pick["timeline_start"] + 0.25 + cap_dur
            if cap_end > total_est_dur - outro_safe_sec:
                pending_caption = None
                continue

            pick["caption"] = (cap_text, cap_dur)
            pending_caption = None

    for slot in normalized_slots:
        for pick in slot["picks"]:
            pick.pop("caption_raw", None)

    rejected_clean: List[dict] = []
    seen_rej = set()
    for rej in raw_curation.get("rejected_notable", []) or []:
        if not isinstance(rej, dict):
            continue
        try:
            cid = int(rej.get("candidate_id"))
        except (TypeError, ValueError):
            continue
        if cid not in candidates_by_id or cid in seen_ids or cid in seen_rej:
            continue
        seen_rej.add(cid)
        rejected_clean.append({
            "candidate_id": cid,
            "reason": re.sub(r"[\r\n]+", " ", str(rej.get("reason") or "")).strip(),
        })

    return {
        "title_main": re.sub(r"[\r\n]+", " ", str(raw_curation.get("title_main") or "旅遊微電影初稿")).strip(),
        "title_sub": re.sub(r"[\r\n]+", " ", str(raw_curation.get("title_sub") or "TRAVEL CINEMA DRAFT")).strip(),
        "outro_text": re.sub(r"[\r\n]+", " ", str(raw_curation.get("outro_text") or "REELCRAFT  ·  2026")).strip(),
        "format_mode": format_mode,
        "estimated_duration": total_est_dur,
        "total_clips": total_count,
        "slots": normalized_slots,
        "rejected_notable": rejected_clean,
    }


def render_draft_project_py(
    theme_id: str,
    source_dir: Path,
    format_mode: str,
    normalized_curation: dict,
    candidates_by_id: Dict[int, dict],
) -> str:
    """將經驗證與時間軸護欄處理後的槽位策展結果，轉譯為可直接執行 --preview 的 _draft.py 原始碼。"""
    safe_id = sanitize_theme_id(theme_id)
    title_main = normalized_curation["title_main"]
    title_sub = normalized_curation["title_sub"]
    outro_text = normalized_curation["outro_text"]
    est_dur = normalized_curation["estimated_duration"]
    total_clips = normalized_curation["total_clips"]

    lines = [
        "#!/usr/bin/env python3",
        '"""',
        f"自動策展主題草稿檔：{title_main} (projects/{safe_id}_draft.py)",
        f"畫幅模式：{format_mode} | 預計片長：約 {est_dur:.1f} 秒（共 {total_clips} 鏡）",
        "快速預覽指令：",
        f"  .venv/bin/python projects/{safe_id}_draft.py --edition short --preview --no-music",
        '"""',
        "",
        "import os",
        "import sys",
        "from pathlib import Path",
        "",
        "for _p in (Path(__file__).resolve().parent.parent, Path.cwd()):",
        "    if (_p / 'reelcraft').is_dir() and str(_p) not in sys.path:",
        "        sys.path.insert(0, str(_p))",
        "from reelcraft import EditionSpec, ThemeProject, clip, run_theme_cli",
        "",
        f"DEFAULT_SOURCE = Path(os.environ.get('VIDEO_SOURCE_DIR', {repr(str(source_dir))}))",
        "",
        "SHORT_CLIPS = [",
    ]

    for s_idx, slot in enumerate(normalized_curation["slots"], start=1):
        lines.append(f"    # ===== Slot {s_idx}: {slot['slot_name']} ({slot['rationale']}) =====")
        for pick in slot["picks"]:
            cand = candidates_by_id[pick["candidate_id"]]
            badge = LANE_BADGE_MAP.get(cand["lane"], "DEF")
            note = pick["role_note"]
            lines.append(
                f"    # [#{cand['candidate_id']:02d}] [{badge}] {note} "
                f"({pick['timeline_start']:.1f}s - {pick['timeline_end']:.1f}s)"
            )
            args = [
                repr(cand["filename"]),
                f"{cand['start']:.2f}",
                f"{cand['duration']:.2f}",
            ]
            if cand["is_hdr"]:
                args.append("hdr=True")
            if pick["trans"] != "none":
                args.append(f"trans={repr(pick['trans'])}")
            if pick.get("trans_dur") is not None:
                args.append(f"trans_dur={pick['trans_dur']:.2f}")
            if pick["recommend_zoom"]:
                args.append("zoom=True")
            if pick["mute"]:
                args.append("mute=True")
            elif pick["ambient"] is not None:
                args.append(f"ambient={pick['ambient']:.2f}")
            if pick["caption"] is not None:
                cap_txt, cap_d = pick["caption"]
                args.append(f"caption=({repr(cap_txt)}, {cap_d:.1f})")
            lines.append(f"    clip({', '.join(args)}),")

    lines += [
        "]",
        "",
        "PROJECT = ThemeProject(",
        f"    theme_id={repr(safe_id)},",
        "    source_dir=DEFAULT_SOURCE,",
        "    music_dir=None,",
        '    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),',
        f"    format_mode={repr(format_mode)},",
        f"    title_main={repr(title_main)},",
        f"    title_sub={repr(title_sub)},",
        f"    outro_text={repr(outro_text)},",
        "    editions={",
        '        "short": EditionSpec(',
        f"            name={repr(f'{title_main} (VLM 槽位初稿 {est_dur:.0f}s)')},",
        f"            output_stem={repr(f'{safe_id}_draft')},",
        "            clips=SHORT_CLIPS,",
        '            ambient_volume="0.10",',
        "        ),",
        "    },",
        ")",
        "",
        'if __name__ == "__main__":',
        "    run_theme_cli(PROJECT)",
        "",
    ]
    return "\n".join(lines)


def resolve_contact_sheet_entries(
    analysis_data: dict,
    contact_sheet_dir: Path,
    candidates_by_id: Dict[int, dict],
) -> List[dict]:
    """依 Stage 1A JSON 的 contact_sheets 清單精準載入聯絡表檔案，避免誤讀殘留舊圖。"""
    manifest = analysis_data.get("contact_sheets") or []
    entries: List[dict] = []
    if manifest:
        for item in manifest:
            sheet_file = item.get("sheet_file")
            if not sheet_file:
                continue
            sp = contact_sheet_dir / sheet_file
            if not sp.exists():
                raise FileNotFoundError(f"找不到聯絡表圖片：{sp}")
            cids = [int(c) for c in item.get("candidate_ids", []) if int(c) in candidates_by_id]
            entries.append({"sheet_path": sp, "candidate_ids": cids})
        return entries

    # 向下相容舊版 JSON（無 contact_sheets 清單）
    sheets = sorted(contact_sheet_dir.glob("contact_sheet_*.jpg"))
    if not sheets:
        raise FileNotFoundError(f"在 {contact_sheet_dir} 找不到任何 contact_sheet_*.jpg")
    all_ids = sorted(candidates_by_id.keys())
    per = max(1, math.ceil(len(all_ids) / len(sheets)))
    for i, sp in enumerate(sheets):
        sub_ids = all_ids[i * per: (i + 1) * per]
        if sub_ids:
            entries.append({"sheet_path": sp, "candidate_ids": sub_ids})
    return entries


def encode_sheet_jpeg_b64(sheet_path: Path, max_side: int = MAX_IMAGE_SIDE_PX, quality: int = JPEG_QUALITY) -> str:
    """於記憶體內將聯絡表縮放至長邊 <= max_side 並以指定品質編碼為 base64 JPEG。"""
    with Image.open(sheet_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        if max(w, h) > max_side:
            scale = max_side / float(max(w, h))
            rgb = rgb.resize((max(2, int(round(w * scale))), max(2, int(round(h * scale)))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=quality, optimize=True)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def format_candidates_table(candidate_ids: List[int], candidates_by_id: Dict[int, dict]) -> str:
    rows = ["#ID | Lane | File | Time | Start-End (Dur) | Stab | Vis | Aud"]
    for cid in candidate_ids:
        c = candidates_by_id[cid]
        badge = LANE_BADGE_MAP.get(c["lane"], "DEF")
        rows.append(
            f"#{cid:02d} | {badge} | {c['filename']} | {c['creation_time_iso']} | "
            f"{c['start']:.1f}-{c['end']:.1f}s ({c['duration']:.1f}s) | "
            f"{c['stability_score']:.0f} | {c['visual_score']:.0f} | {c['audio_score']:.0f}"
        )
    return "\n".join(rows)


def call_gemini_json(
    parts: List[dict],
    api_key: str,
    model: Optional[str] = DEFAULT_VLM_MODEL,
    timeout_sec: int = 90,
    max_retries: int = 3,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> dict:
    """使用標準庫 urllib.request 與 HTTP Header x-goog-api-key 呼叫 Gemini API 並解析 JSON（含預設模型 404/503 自動備援）。"""
    model = (model or "").strip() or DEFAULT_VLM_MODEL
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.25,
            "responseMimeType": "application/json",
        },
    }
    data = json.dumps(body).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    model_candidates = [model]
    if model == DEFAULT_VLM_MODEL:
        for fb in FALLBACK_VLM_MODELS:
            if fb not in model_candidates:
                model_candidates.append(fb)

    last_err: Optional[Exception] = None
    for m_idx, cur_model in enumerate(model_candidates):
        url = f"{GEMINI_API_BASE}/{cur_model}:generateContent"
        for attempt in range(max_retries):
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                    resp_json = json.loads(resp.read().decode("utf-8"))
                cands = resp_json.get("candidates") or []
                if not cands:
                    raise RuntimeError(f"Gemini 回傳空候選清單：{resp_json}")
                text_parts = [
                    p.get("text", "") for p in (cands[0].get("content", {}).get("parts") or [])
                    if isinstance(p, dict) and "text" in p
                ]
                raw_text = strip_json_fences("\n".join(text_parts))
                parsed = json.loads(raw_text)
                if not isinstance(parsed, dict):
                    raise RuntimeError(f"Gemini 回傳非 JSON 物件（收到 {type(parsed).__name__}）")
                return parsed
            except urllib.error.HTTPError as e:
                detail = ""
                try:
                    detail = e.read().decode("utf-8", errors="ignore").strip()[:240]
                except Exception:
                    pass
                last_err = RuntimeError(f"Gemini API HTTP 錯誤 ({e.code}, model={cur_model})：{e.reason} {detail}".strip())
                if e.code == 404 and m_idx < len(model_candidates) - 1:
                    break  # 立即切換下一個備援模型
                if e.code in (429, 500, 502, 503, 504):
                    if attempt < max_retries - 1:
                        sleep_fn(1.5 * (2 ** attempt))
                        continue
                    if m_idx < len(model_candidates) - 1:
                        break
                raise last_err from None
            except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as e:
                last_err = e
                if attempt < max_retries - 1:
                    sleep_fn(1.5 * (2 ** attempt))
                    continue
                if m_idx < len(model_candidates) - 1:
                    break
                raise RuntimeError(f"Gemini API 呼叫或 JSON 解析失敗：{e}") from None

    raise RuntimeError(f"Gemini API 重試失敗：{last_err}")


def build_single_pass_prompt(theme: str, format_mode: str, target_duration: float, table_text: str) -> str:
    return (
        "你是一位擅長旅遊與人文紀實微電影的資深剪輯導演。\n"
        f"【影片主題】{theme}\n"
        f"【輸出畫幅】{format_mode}（目標總片長約 {target_duration:.0f} 秒，此為軟目標，若實際好素材總長不足絕不重複選取同一 candidate_id）\n\n"
        "【工作原則】\n"
        "1. 必須「先看圖盤點實際素材」，再依主題動態歸納 4~6 個確保有片可填的敘事槽位（slots），嚴禁幻想沒拍到的鏡頭。\n"
        "2. 特別注意救回 [ACT]（穩鏡局部手作／人物互動）與低飽和霧雨／雪景 [STAB] 精彩鏡頭；同時明確剔除舉手機／器材穿幫、無意義地面、路人遮擋與高度重複的交通過場（列於 rejected_notable）。\n"
        "3. candidate_id 不可重複；recommend_ambient 僅在需凸顯現場 ASMR 原音（手作、水流、鐘聲、互動）時填 0.25~0.50，否則填 null。\n"
        "4. caption 格式為「繁體中文地標或情境  |  ENGLISH SUBTITLE」，僅為章節開頭或關鍵場景填寫，其餘填 null。\n\n"
        "【候選片段時間軸摘要表】\n"
        f"{table_text}\n\n"
        "請嚴格回傳 JSON，格式：\n"
        '{"title_main":"...","title_sub":"...","outro_text":"...","slots":[{"slot_id":"...","slot_name":"...","slot_transition":"fade|fadeblack","rationale":"...","picks":[{"candidate_id":1,"role_note":"...","recommend_zoom":true,"recommend_ambient":null,"caption":null}]}],"rejected_notable":[{"candidate_id":2,"reason":"..."}]}'
    )


def build_pass1_batch_prompt(theme: str, table_text: str) -> str:
    return (
        "你是一位旅遊紀實微電影的初篩導演，正在逐批檢視三聯格聯絡表。\n"
        f"【影片主題】{theme}\n"
        "請檢視本批圖片中的每個 #ID：\n"
        "- 保留符合主題、構圖良好、具氛圍空景或手作／人文互動價值的候選於 kept_candidates，並用一句話描述畫面內容 (visual_summary)。\n"
        "- 剔除舉手機穿幫、嚴重路人擋鏡、無意義地面或明顯冗餘過場於 rejected_candidates。\n\n"
        "【本批候選時間軸摘要表】\n"
        f"{table_text}\n\n"
        "請嚴格回傳 JSON，格式：\n"
        '{"kept_candidates":[{"candidate_id":5,"visual_summary":"...","suggested_role":"opening|transit|main_scenic|craft_action|human_moment|closing","recommend_zoom":true,"recommend_ambient":null,"caption_hint":null}],"rejected_candidates":[{"candidate_id":1,"reason":"..."}]}'
    )


def build_pass2_synthesis_prompt(
    theme: str,
    format_mode: str,
    target_duration: float,
    kept_summary_json: str,
    rejected_summary_json: str,
) -> str:
    return (
        "你是一位旅遊與人文紀實微電影導演。以下為第一階段已看圖篩選出的全片候選素材視覺摘要。\n"
        f"【影片主題】{theme}\n"
        f"【輸出畫幅】{format_mode}（目標總片長約 {target_duration:.0f} 秒，軟目標，不可重複選取同一 candidate_id）\n\n"
        "請僅根據下列實際存在的 kept_candidates，動態歸納 4~6 個具起承轉合的敘事槽位（slots），挑選最精彩的片段配對排序，並將最具代表性的剔除項目彙整於 rejected_notable。\n\n"
        f"【通過初篩之候選摘要】\n{kept_summary_json}\n\n"
        f"【已剔除之候選摘要】\n{rejected_summary_json}\n\n"
        "請嚴格回傳 JSON，格式：\n"
        '{"title_main":"...","title_sub":"...","outro_text":"...","slots":[{"slot_id":"...","slot_name":"...","slot_transition":"fade|fadeblack","rationale":"...","picks":[{"candidate_id":5,"role_note":"...","recommend_zoom":true,"recommend_ambient":null,"caption":null}]}],"rejected_notable":[{"candidate_id":1,"reason":"..."}]}'
    )


def curate_slots_with_gemini(
    analysis_data: dict,
    contact_sheet_dir: Path,
    theme: str,
    format_mode: str,
    target_duration: float,
    api_key: Optional[str] = None,
    model: Optional[str] = DEFAULT_VLM_MODEL,
    allow_vlm_reorder: bool = False,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Tuple[dict, Dict[int, dict]]:
    """執行單批 (<=4 張) 或兩階段 (>4 張) Gemini Vision 槽位策展並回傳正規化結果。"""
    model = (model or "").strip() or DEFAULT_VLM_MODEL
    key = resolve_gemini_api_key(api_key)
    if not key:
        raise RuntimeError(
            "找不到有效的 GEMINI_API_KEY。請在專案根目錄 `.env` 檔案填入 `GEMINI_API_KEY=\"...\"`（或設定環境變數），"
            "或改用 `--recall-pool` 僅執行本地離線高召回初篩。"
        )

    candidates_by_id = load_candidate_inventory(analysis_data)
    if not candidates_by_id:
        raise RuntimeError("分析 JSON 內沒有任何候選片段可供策展。")

    sheet_entries = resolve_contact_sheet_entries(analysis_data, contact_sheet_dir, candidates_by_id)

    if len(sheet_entries) <= MAX_SHEETS_PER_BATCH:
        all_ids = [cid for e in sheet_entries for cid in e["candidate_ids"]]
        table_text = format_candidates_table(all_ids, candidates_by_id)
        parts: List[dict] = [{"text": build_single_pass_prompt(theme, format_mode, target_duration, table_text)}]
        for entry in sheet_entries:
            b64 = encode_sheet_jpeg_b64(entry["sheet_path"])
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})
        raw_curation = call_gemini_json(parts, api_key=key, model=model, sleep_fn=sleep_fn)
    else:
        # Pass 1: 逐批視覺篩選與摘要（每批 <= 4 張）
        all_kept: List[dict] = []
        all_rejected: List[dict] = []
        for b_idx in range(0, len(sheet_entries), MAX_SHEETS_PER_BATCH):
            batch = sheet_entries[b_idx: b_idx + MAX_SHEETS_PER_BATCH]
            batch_ids = [cid for e in batch for cid in e["candidate_ids"]]
            table_text = format_candidates_table(batch_ids, candidates_by_id)
            parts = [{"text": build_pass1_batch_prompt(theme, table_text)}]
            for entry in batch:
                b64 = encode_sheet_jpeg_b64(entry["sheet_path"])
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})
            batch_resp = call_gemini_json(parts, api_key=key, model=model, sleep_fn=sleep_fn)
            for item in batch_resp.get("kept_candidates", []) or []:
                if isinstance(item, dict) and item.get("candidate_id") in candidates_by_id:
                    cid = int(item["candidate_id"])
                    enriched = dict(item)
                    enriched["duration"] = candidates_by_id[cid]["duration"]
                    enriched["creation_time_iso"] = candidates_by_id[cid]["creation_time_iso"]
                    enriched["lane"] = candidates_by_id[cid]["lane"]
                    all_kept.append(enriched)
            for rej in batch_resp.get("rejected_candidates", []) or []:
                if isinstance(rej, dict) and rej.get("candidate_id") in candidates_by_id:
                    all_rejected.append(rej)

        # Pass 2: 純文字全局看菜開槽位彙整
        pass2_prompt = build_pass2_synthesis_prompt(
            theme=theme,
            format_mode=format_mode,
            target_duration=target_duration,
            kept_summary_json=json.dumps(all_kept, ensure_ascii=False, indent=2),
            rejected_summary_json=json.dumps(all_rejected[:30], ensure_ascii=False, indent=2),
        )
        raw_curation = call_gemini_json([{"text": pass2_prompt}], api_key=key, model=model, sleep_fn=sleep_fn)

    normalized = validate_and_normalize_curation(
        raw_curation,
        candidates_by_id,
        format_mode=format_mode,
        allow_vlm_reorder=allow_vlm_reorder,
    )
    return normalized, candidates_by_id


def guard_output_project_path(out_project: Path, overwrite: bool = False):
    """防止意外覆寫使用者已手動精修的非 _draft.py 正式主題檔。"""
    if out_project.exists() and not out_project.name.endswith("_draft.py") and not overwrite:
        raise FileExistsError(
            f"拒絕覆寫已存在的正式主題檔：{out_project}（預設僅允許寫入 *_draft.py，或明確加上 --overwrite）"
        )


def run_curation_pipeline(
    json_path: Path,
    contact_sheet_dir: Path,
    theme: str,
    theme_id: Optional[str] = None,
    format_mode: str = "auto",
    target_duration: Optional[float] = None,
    vlm_model: Optional[str] = DEFAULT_VLM_MODEL,
    allow_vlm_reorder: bool = False,
    out_json: Optional[Path] = None,
    out_project: Optional[Path] = None,
    overwrite: bool = False,
    api_key: Optional[str] = None,
) -> Tuple[Path, Path, dict]:
    """完整執行 Stage 1B：讀取分析 JSON -> Gemini 槽位策展 -> 輸出 curated JSON 與 _draft.py。"""
    eff_vlm_model = (vlm_model or "").strip() or DEFAULT_VLM_MODEL
    if not json_path.exists():
        raise FileNotFoundError(f"找不到 Stage 1A 分析檔案：{json_path}")
    analysis_data = json.loads(json_path.read_text(encoding="utf-8"))
    source_dir = Path(analysis_data.get("source_dir", "."))
    eff_format = resolve_format_mode(analysis_data.get("videos", []), requested=format_mode)
    eff_target_dur = float(target_duration) if target_duration is not None else default_target_duration(eff_format)
    safe_id = sanitize_theme_id(theme_id or source_dir.name or theme)

    final_out_json = out_json or Path(f"tmp/curated_{safe_id}.json")
    final_out_project = out_project or (REPO_ROOT / "projects" / f"{safe_id}_draft.py")
    guard_output_project_path(final_out_project, overwrite=overwrite)

    normalized, candidates_by_id = curate_slots_with_gemini(
        analysis_data=analysis_data,
        contact_sheet_dir=contact_sheet_dir,
        theme=theme,
        format_mode=eff_format,
        target_duration=eff_target_dur,
        api_key=api_key,
        model=eff_vlm_model,
        allow_vlm_reorder=allow_vlm_reorder,
    )

    final_out_json.parent.mkdir(parents=True, exist_ok=True)
    final_out_json.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")

    draft_src = render_draft_project_py(
        theme_id=safe_id,
        source_dir=source_dir,
        format_mode=eff_format,
        normalized_curation=normalized,
        candidates_by_id=candidates_by_id,
    )
    final_out_project.parent.mkdir(parents=True, exist_ok=True)
    final_out_project.write_text(draft_src, encoding="utf-8")

    print(f"[完成] 槽位策展紀錄已輸出：{final_out_json}")
    print(f"[完成] 主題分鏡草稿檔已生成：{final_out_project}（共 {len(normalized['slots'])} 槽位 / {normalized['total_clips']} 鏡 / 約 {normalized['estimated_duration']:.1f}s）")
    print(f"[預覽] .venv/bin/python {final_out_project} --edition short --preview --no-music")
    return final_out_json, final_out_project, normalized


def main(argv: Optional[List[str]] = None):
    parser = argparse.ArgumentParser(description="主題驅動 VLM 槽位策展與草稿主題檔生成器")
    parser.add_argument("--json", type=Path, required=True, help="Stage 1A 高召回分析 JSON 路徑")
    parser.add_argument("--contact-sheet", type=Path, required=True, help="Stage 1A 聯絡表圖片資料夾路徑")
    parser.add_argument("--theme", type=str, required=True, help="一兩句自然語言影片主題描述")
    parser.add_argument("--theme-id", type=str, default=None, help="主題識別碼（預設自動由資料夾名正規化）")
    parser.add_argument("--format", choices=["auto", "landscape", "reel"], default="auto", help="畫幅模式（預設 auto 依素材自動判定）")
    parser.add_argument("--target-duration", type=float, default=None, help="目標軟片長秒數（預設橫式 70s、直式 32s）")
    parser.add_argument("--vlm-model", type=str, default=DEFAULT_VLM_MODEL, help=f"Gemini 模型名稱（預設 {DEFAULT_VLM_MODEL}）")
    parser.add_argument("--allow-vlm-reorder", action="store_true", help="允許同槽位內依 VLM 敘事順序重排（預設按拍攝時間升冪）")
    parser.add_argument("--out-json", type=Path, default=None, help="策展結果 JSON 輸出路徑")
    parser.add_argument("--out-project", type=Path, default=None, help="草稿專案檔輸出路徑（預設 projects/<theme_id>_draft.py）")
    parser.add_argument("--overwrite", action="store_true", help="允許覆寫非 _draft.py 之已存在專案檔")
    args = parser.parse_args(argv)

    try:
        run_curation_pipeline(
            json_path=args.json.expanduser(),
            contact_sheet_dir=args.contact_sheet.expanduser(),
            theme=args.theme,
            theme_id=args.theme_id,
            format_mode=args.format,
            target_duration=args.target_duration,
            vlm_model=args.vlm_model,
            allow_vlm_reorder=args.allow_vlm_reorder,
            out_json=args.out_json.expanduser() if args.out_json else None,
            out_project=args.out_project.expanduser() if args.out_project else None,
            overwrite=args.overwrite,
        )
    except Exception as exc:
        print(f"[錯誤] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
