#!/usr/bin/env python3
"""
Gemini 多模態成片自動審片與本地防幻覺核實工具 (video_critic.py)
標準閉環工作流（Preview -> Critic -> Verify -> 4K）：
  1. 以零第三方依賴 `urllib.request` + `x-goog-api-key` Header 將輕量預覽片（`_PREVIEW.mp4` / `_720p.mp4` / `_1080p.mp4`）
     透過 Gemini Files API Resumable Upload 暫存上傳，並在審片結束後於 `finally` 自動刪除雲端暫存檔。
  2. 以導演級結構化 Prompt 同時審視「動態畫面＋混音音軌」六大維度：
     - 配樂曲風與畫面情緒契合度、尾音和弦收束、底層環境音平衡
     - 人聲對白清晰度與句尾「斷句」／塑膠盒雜音
     - 跨主題疊化殘影（半透明人臉浮在樹枝／河面）與固定秒數輪播感
     - 局部拉焦失焦（如開頭 0.7s 模糊）、施工帳篷／車輛雜景、天色／雙機位色差
     - 片頭白字壓亮景可讀性、段落字卡位置一致性與平台介面安全區
  3. 針對模型指出的每個時間點，自動執行本地抽幀／音訊核實 (verify_critic_issues) 過濾座標或遮罩幻覺：
     - 字卡／標題類：核對引擎實際 `caption_y_ratio` 安全區並量測該秒數局部亮度
     - 失焦類：以 0.3s 步進掃描前後區間 Laplacian 清晰度，精準定位實際失焦起訖秒數
     - 斷句／音量類：量測該時間點前後 0.2s 音訊電平曲線
  4. 輸出結構化 `tmp/review_<stem>.json` 與易讀報告 `tmp/review_<stem>.md`。
"""

import argparse
import json
import math
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import numpy as np

from reelcraft.curator import DEFAULT_VLM_MODEL, call_gemini_json, resolve_gemini_api_key
from reelcraft.media import sample_gray_frame, top_quartile_sharpness
from reelcraft.models import FFMPEG_BIN

GEMINI_UPLOAD_URL = "https://generativelanguage.googleapis.com/upload/v1beta/files"
GEMINI_FILES_BASE = "https://generativelanguage.googleapis.com/v1beta"
MAX_UPLOAD_MB = 190.0


def select_reviewable_video_path(candidate_path: Path) -> Path:
    """優先選用輕量 _PREVIEW / _720p / _1080p 檔案供雲端審片，避免直接上傳數百 MB 的 _4K 母帶。"""
    if candidate_path.exists() and not candidate_path.name.endswith("_4K.mp4"):
        return candidate_path

    stem_base = candidate_path.name
    if stem_base.endswith("_4K.mp4"):
        prefix = stem_base[: -len("_4K.mp4")]
        for suffix in ("_PREVIEW.mp4", "_720p.mp4", "_1080p.mp4"):
            alt = candidate_path.parent / f"{prefix}{suffix}"
            if alt.exists():
                return alt

    if not candidate_path.exists():
        raise FileNotFoundError(f"找不到待審片影片檔案：{candidate_path}")

    size_mb = candidate_path.stat().st_size / (1024.0 * 1024.0)
    if size_mb > MAX_UPLOAD_MB:
        raise ValueError(
            f"影片檔案過大 ({size_mb:.1f} MB > {MAX_UPLOAD_MB:.0f} MB)：{candidate_path}。"
            "請先以 `--preview` 產出輕量預覽版，或指定 `_720p.mp4` / `_1080p.mp4` 分享版進行審片。"
        )
    return candidate_path


def upload_video_to_gemini_files(
    video_path: Path,
    api_key: str,
    timeout_sec: int = 120,
) -> Tuple[str, str]:
    """透過 Gemini Files Resumable Upload 協定上傳 MP4，回傳 (file_name, file_uri)。"""
    file_bytes = video_path.read_bytes()
    num_bytes = len(file_bytes)
    init_headers = {
        "x-goog-api-key": api_key,
        "X-Goog-Upload-Protocol": "resumable",
        "X-Goog-Upload-Command": "start",
        "X-Goog-Upload-Header-Content-Length": str(num_bytes),
        "X-Goog-Upload-Header-Content-Type": "video/mp4",
        "Content-Type": "application/json",
    }
    init_body = json.dumps({"file": {"display_name": video_path.name}}).encode("utf-8")
    init_req = urllib.request.Request(GEMINI_UPLOAD_URL, data=init_body, headers=init_headers, method="POST")
    with urllib.request.urlopen(init_req, timeout=timeout_sec) as resp:
        upload_url = resp.headers.get("X-Goog-Upload-URL") or resp.headers.get("x-goog-upload-url")
    if not upload_url:
        raise RuntimeError("Gemini Files API 未回傳 X-Goog-Upload-URL。")

    up_headers = {
        "Content-Length": str(num_bytes),
        "X-Goog-Upload-Offset": "0",
        "X-Goog-Upload-Command": "upload, finalize",
    }
    up_req = urllib.request.Request(upload_url, data=file_bytes, headers=up_headers, method="POST")
    with urllib.request.urlopen(up_req, timeout=timeout_sec) as resp:
        meta = json.loads(resp.read().decode("utf-8"))

    file_obj = meta.get("file", meta)
    file_name = file_obj.get("name", "")
    file_uri = file_obj.get("uri", "")
    if not file_name or not file_uri:
        raise RuntimeError(f"Gemini Files API 回傳格式異常：{meta}")
    return file_name, file_uri


def wait_for_gemini_file_active(
    file_name: str,
    api_key: str,
    poll_interval: float = 2.0,
    max_wait_sec: float = 120.0,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> dict:
    """輪詢 Gemini Files API 直到影片轉檔狀態變為 ACTIVE。"""
    url = f"{GEMINI_FILES_BASE}/{file_name}"
    headers = {"x-goog-api-key": api_key}
    elapsed = 0.0
    while elapsed <= max_wait_sec:
        req = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        file_obj = info.get("file", info)
        state = str(file_obj.get("state", "")).upper()
        if state == "ACTIVE":
            return file_obj
        if state == "FAILED":
            raise RuntimeError(f"Gemini 雲端處理影片失敗：{file_obj}")
        sleep_fn(poll_interval)
        elapsed += poll_interval
    raise TimeoutError(f"等待 Gemini 影片處理逾時 (>{max_wait_sec:.0f}s)：{file_name}")


def delete_gemini_file(file_name: str, api_key: str):
    """審片完成後自動刪除雲端暫存影片，確保個人旅遊影像不殘留於雲端。"""
    if not file_name:
        return
    url = f"{GEMINI_FILES_BASE}/{file_name}"
    req = urllib.request.Request(url, headers={"x-goog-api-key": api_key}, method="DELETE")
    try:
        with urllib.request.urlopen(req, timeout=20):
            pass
    except Exception as exc:
        print(f"[警告] 刪除 Gemini 雲端暫存影片失敗 ({file_name})：{exc}", file=sys.stderr)


def build_video_critic_prompt(
    title: str,
    format_mode: str,
    timeline_markdown: str = "",
) -> str:
    """建立導演級成片多模態審片 Prompt（涵蓋音樂契合、斷句、疊影、失焦雜物、字卡與雙機位色差）。"""
    timeline_block = f"\n【目前分鏡時間軸參考】\n{timeline_markdown.strip()}\n" if timeline_markdown.strip() else ""
    return (
        "你是一位嚴謹但具建設性的旅遊紀錄片與短影音後期總監。請同時仔細「觀看畫面」並「聆聽音軌（配樂與現場人聲／環境音）」，對這支成片進行精準 Review。\n"
        f"【影片標題】{title}\n"
        f"【畫幅規格】{format_mode}（landscape 為橫式寬銀幕紀錄片；reel 為 9:16 直式短影音）\n"
        f"{timeline_block}\n"
        "請針對以下 6 大常見後期盲點逐一檢查，並給出精確到秒的時間點（timestamp_sec）：\n"
        "1. music_fit（配樂與環境音）：曲風與節奏能量是否契合畫面氣質（例如靜謐古街卻配了強重拍 EDM／企業廣告樂）？片尾收尾是否自然落在柔和尾音而非高潮硬切？底層環境音是否自然？\n"
        "2. audio_cut（人聲斷句與雜音）：若有保留現場說話，是否有話講到一半被切斷（「斷句」）、音量過小聽不清、或開塑膠盒等突兀雜音？\n"
        "3. transition_pacing（轉場殘影與節奏）：跨場景或「人臉特寫 ↔ 風景」是否誤用慢速疊化造成半透明人臉浮在樹枝／河面上的雜亂感？是否每顆鏡頭都固定 3 秒像簡報輪播？是否混入單顆突兀的異質室內鏡頭？\n"
        "4. focus_clutter（失焦與雜物穿幫）：是否有某幾秒拉焦模糊失焦、工程帳篷／廂型車／告示牌破壞畫面、手部拿器材穿幫、或陰晴天色斷層？\n"
        "5. overlay_legibility（字卡與壓暗遮罩）：片頭白色主標是否壓在過亮的白色櫻花／天空上導致糊掉？遮罩淡出是否閃爍？左下角地標小標是否清晰且避開平台底部介面區？\n"
        "6. color_continuity（雙機位色調一致性）：超廣角與長焦鏡頭之間是否有明顯冷暖、對比或霧感落差？\n\n"
        "請嚴格回傳 JSON，格式如下：\n"
        "{\n"
        '  "overall_score": 8.5,\n'
        '  "ready_for_4k": false,\n'
        '  "summary": "一句話總評",\n'
        '  "strengths": ["亮點1", "亮點2"],\n'
        '  "issues": [\n'
        "    {\n"
        '      "timestamp_sec": 13.0,\n'
        '      "end_sec": 14.5,\n'
        '      "category": "music_fit|audio_cut|transition_pacing|focus_clutter|overlay_legibility|color_continuity",\n'
        '      "severity": "high|medium|low",\n'
        '      "description": "具體問題描述",\n'
        '      "suggested_fix": "具體可執行的剪輯修改建議"\n'
        "    }\n"
        "  ]\n"
        "}"
    )


def verify_focus_window(video_path: Path, center_ts: float) -> Optional[str]:
    """於模型回報失焦秒數前後 [-1.2s, +1.8s] 每 0.35s 抽幀計算清晰度，精準定位是「全段模糊」還是「僅開頭/結尾不到 1 秒拉焦」。"""
    pts = [round(max(0.0, center_ts + dt), 2) for dt in (-1.05, -0.70, -0.35, 0.0, 0.35, 0.70, 1.05, 1.40)]
    seen = []
    for t in pts:
        if not seen or t > seen[-1]:
            seen.append(t)

    scores: List[Tuple[float, float]] = []
    for t in seen:
        g = sample_gray_frame(video_path, t)
        if g is not None:
            scores.append((t, top_quartile_sharpness(g)))
    if len(scores) < 3:
        return None

    max_s = max(s for _, s in scores)
    min_s = min(s for _, s in scores)
    if max_s < 15.0:
        return f"實測清晰度全區偏低 ({min_s:.0f}~{max_s:.0f})"

    blurry_ts = [f"{t:.2f}s({s:.0f})" for t, s in scores if s < max_s * 0.52]
    sharp_ts = [f"{t:.2f}s({s:.0f})" for t, s in scores if s >= max_s * 0.65]
    if blurry_ts and sharp_ts:
        return f"抽幀核實：局部拉焦失焦位於 {', '.join(blurry_ts)}；清晰區段位於 {', '.join(sharp_ts[:4])}（可僅裁切失焦秒數，不必整段刪除）"
    return f"抽幀核實：區間清晰度範圍 {min_s:.0f}~{max_s:.0f}（未見顯著局部崩跌，請人工複核構圖）"


def verify_audio_window(video_path: Path, center_ts: float) -> Optional[str]:
    """量測斷句或音量問題時間點前後 [-1.2s, +0.6s] 每 0.2s 的音訊電平曲線。"""
    st = max(0.0, center_ts - 1.2)
    cmd = [
        FFMPEG_BIN, "-v", "error", "-ss", f"{st:.3f}", "-t", "1.80",
        "-i", str(video_path), "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "-",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0 or not res.stdout:
        return None
    x = np.frombuffer(res.stdout, dtype=np.float32)
    step = 1600  # 0.2s
    n = x.size // step
    if n < 2:
        return None
    curve = []
    for i in range(n):
        seg = x[i * step: (i + 1) * step]
        db = 20.0 * math.log10(math.sqrt(float(np.mean(seg * seg)) + 1e-12))
        curve.append(f"{st + i * 0.2:.1f}s:{db:.0f}dB")
    return "音訊電平核實：" + " ".join(curve)


def verify_overlay_issue(video_path: Path, center_ts: float, project=None) -> str:
    """核實字卡高度與畫面局部對比度，防止多模態模型誤判像素座標（例如誤以為固定高度字卡掉到底部 15%）。"""
    notes = []
    if project is not None:
        if project.is_vertical:
            bottom_pct = round((1.0 - float(project.caption_y_ratio)) * 100.0, 1)
            notes.append(
                f"引擎設定核實：所有直式小標皆鎖定統一高度 caption_y_ratio={project.caption_y_ratio:.3f}（距底部 {bottom_pct}%，高於 Reels/Shorts 底部文案遮擋區），若模型稱單張字卡位置跑掉屬視覺錯覺可忽略"
            )
        elif project.bar_h and project.bar_h > 0:
            notes.append(f"引擎設定核實：橫式小標固定繪製於底部遮幅黑邊內 (bar_h={project.bar_h}px)")
        else:
            notes.append("引擎設定核實：橫式滿版小標以半透明膠囊繪製於左下安全區 (bar_h=0)")

    g = sample_gray_frame(video_path, center_ts)
    if g is not None:
        h, w = g.shape[:2]
        roi = g[int(h * 0.32): int(h * 0.62), int(w * 0.15): int(w * 0.85)]
        if roi.size > 0:
            notes.append(f"中央標題區實測亮度：mean={float(np.mean(roi)):.0f}, P85={float(np.percentile(roi, 85)):.0f}")
    return "；".join(notes) if notes else "請人工檢視該秒數字卡顯示"


def verify_critic_issues(video_path: Path, raw_review: dict, project=None) -> dict:
    """對 Gemini 回傳的所有 issues 執行本地確定性抽幀／音訊核實，附加 local_verification 欄位。"""
    cleaned_issues = []
    for item in raw_review.get("issues", []) or []:
        if not isinstance(item, dict):
            continue
        try:
            ts = max(0.0, float(item.get("timestamp_sec", 0.0)))
        except (TypeError, ValueError):
            ts = 0.0
        end_raw = item.get("end_sec")
        try:
            end_ts = max(ts, float(end_raw)) if end_raw is not None else None
        except (TypeError, ValueError):
            end_ts = None

        cat = str(item.get("category") or "general").strip()
        desc = str(item.get("description") or "").strip()
        verification = None

        if video_path.exists():
            if cat == "overlay_legibility":
                verification = verify_overlay_issue(video_path, ts, project=project)
            elif cat == "focus_clutter" or "失焦" in desc or "模糊" in desc or "focus" in desc.lower():
                verification = verify_focus_window(video_path, ts)
            elif cat == "audio_cut":
                verification = verify_audio_window(video_path, ts)

        enriched = {
            "timestamp_sec": round(ts, 2),
            "end_sec": round(end_ts, 2) if end_ts is not None else None,
            "category": cat,
            "severity": str(item.get("severity") or "medium").lower(),
            "description": desc,
            "suggested_fix": str(item.get("suggested_fix") or "").strip(),
            "local_verification": verification,
        }
        cleaned_issues.append(enriched)

    try:
        score = round(float(raw_review.get("overall_score", 0.0)), 1)
    except (TypeError, ValueError):
        score = 0.0

    return {
        "overall_score": score,
        "ready_for_4k": bool(raw_review.get("ready_for_4k", False)),
        "summary": str(raw_review.get("summary") or "").strip(),
        "strengths": [str(s).strip() for s in (raw_review.get("strengths") or []) if str(s).strip()],
        "issues": cleaned_issues,
    }


def format_review_markdown(video_path: Path, verified_review: dict) -> str:
    """將審片與本地核實結果格式化為結構化 Markdown 報告。"""
    status = "✅ 可直接算圖 4K 旗艦版" if verified_review["ready_for_4k"] else "🔧 建議微調後再出 4K 旗艦版"
    lines = [
        f"# Gemini 成片自動審片報告 — `{video_path.name}`",
        "",
        f"- **綜合評分**：`{verified_review['overall_score']} / 10`（{status}）",
        f"- **總評**：{verified_review['summary']}",
        "",
    ]
    if verified_review["strengths"]:
        lines.append("## ✨ 做得很好的亮點")
        for s in verified_review["strengths"]:
            lines.append(f"- {s}")
        lines.append("")

    lines.append("## 🔍 建議修正細節（含本地防幻覺抽幀／音訊核實）")
    if not verified_review["issues"]:
        lines.append("- 未發現明顯剪輯、聲音或字卡瑕疵。")
    else:
        for idx, iss in enumerate(verified_review["issues"], start=1):
            mm = int(iss["timestamp_sec"]) // 60
            ss = iss["timestamp_sec"] % 60
            ts_label = f"{mm:02d}:{ss:04.1f}"
            if iss["end_sec"] is not None:
                em = int(iss["end_sec"]) // 60
                es = iss["end_sec"] % 60
                ts_label += f" – {em:02d}:{es:04.1f}"
            lines.append(f"### {idx}. [{iss['severity'].upper()}] `{ts_label}` ({iss['category']})")
            lines.append(f"- **觀察問題**：{iss['description']}")
            lines.append(f"- **修改建議**：{iss['suggested_fix']}")
            if iss.get("local_verification"):
                lines.append(f"- **🔬 本地核實**：{iss['local_verification']}")
            lines.append("")
    return "\n".join(lines)


def review_rendered_video(
    video_path: Path,
    title: str = "旅遊微電影預覽",
    format_mode: str = "landscape",
    timeline_md_path: Optional[Path] = None,
    project=None,
    out_dir: Path = Path("tmp"),
    model: str = DEFAULT_VLM_MODEL,
    api_key: Optional[str] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Tuple[Path, Path, dict]:
    """完整執行：選取輕量影片 -> 上傳 Gemini Files API -> 結構化審片 -> 本地抽幀核實 -> 自動刪雲端檔 -> 輸出報告。"""
    key = resolve_gemini_api_key(api_key)
    if not key:
        raise RuntimeError("找不到有效的 GEMINI_API_KEY。請在專案根目錄 `.env` 填入 `GEMINI_API_KEY=\"...\"` 後再執行 `--review`。")

    target_video = select_reviewable_video_path(video_path)
    timeline_text = ""
    if timeline_md_path and timeline_md_path.exists():
        timeline_text = timeline_md_path.read_text(encoding="utf-8")

    size_mb = target_video.stat().st_size / (1024.0 * 1024.0)
    print(f"\n[AI 導演審片] 正在上傳輕量成片 `{target_video.name}` ({size_mb:.1f} MB) 至 Gemini ({model})...", flush=True)

    file_name = ""
    try:
        file_name, file_uri = upload_video_to_gemini_files(target_video, api_key=key)
        wait_for_gemini_file_active(file_name, api_key=key, sleep_fn=sleep_fn)
        prompt = build_video_critic_prompt(title=title, format_mode=format_mode, timeline_markdown=timeline_text)
        parts = [
            {"file_data": {"mime_type": "video/mp4", "file_uri": file_uri}},
            {"text": prompt},
        ]
        raw_review = call_gemini_json(parts, api_key=key, model=model, timeout_sec=150, sleep_fn=sleep_fn)
    finally:
        if file_name:
            delete_gemini_file(file_name, api_key=key)

    verified = verify_critic_issues(target_video, raw_review, project=project)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = target_video.stem
    out_json = out_dir / f"review_{stem}.json"
    out_md = out_dir / f"review_{stem}.md"
    out_json.write_text(json.dumps(verified, ensure_ascii=False, indent=2), encoding="utf-8")
    md_report = format_review_markdown(target_video, verified)
    out_md.write_text(md_report, encoding="utf-8")

    print(f"[AI 導演審片完成] 評分：{verified['overall_score']}/10 | 報告已輸出：{out_md}")
    for idx, iss in enumerate(verified["issues"], start=1):
        print(f"  {idx}. [{iss['severity'].upper()}] {iss['timestamp_sec']:.1f}s ({iss['category']}): {iss['description']}")
        if iss.get("local_verification"):
            print(f"     ↳ 🔬 {iss['local_verification']}")
    return out_json, out_md, verified


def main(argv: Optional[List[str]] = None):
    parser = argparse.ArgumentParser(description="Gemini 多模態成片自動審片與防幻覺核實工具")
    parser.add_argument("--video", type=Path, required=True, help="待審片之 MP4 路徑（建議傳入 _PREVIEW.mp4 / _720p.mp4 / _1080p.mp4）")
    parser.add_argument("--title", type=str, default="旅遊微電影", help="影片標題或主題簡述")
    parser.add_argument("--format", choices=["landscape", "reel"], default="landscape", help="畫幅模式")
    parser.add_argument("--timeline", type=Path, default=None, help="可選的 docs/themes/<id>_timeline.md 分鏡時間軸檔案")
    parser.add_argument("--out-dir", type=Path, default=Path("tmp"), help="審片報告輸出目錄（預設 tmp/）")
    parser.add_argument("--model", type=str, default=DEFAULT_VLM_MODEL, help=f"Gemini 模型名稱（預設 {DEFAULT_VLM_MODEL}）")
    args = parser.parse_args(argv)

    try:
        review_rendered_video(
            video_path=args.video.expanduser(),
            title=args.title,
            format_mode=args.format,
            timeline_md_path=args.timeline.expanduser() if args.timeline else None,
            out_dir=args.out_dir.expanduser(),
            model=args.model,
        )
    except Exception as exc:
        print(f"[錯誤] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
