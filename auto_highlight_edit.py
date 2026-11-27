#!/usr/bin/env python3
"""
通用兩階段旅遊影片智慧挑片與自動剪輯工具 (auto_highlight_edit.py)
支援功能：
  - Phase 1 (--phase 1):
      唯讀掃描指定資料夾內所有 .mp4 / .mov 素材，依 metadata UTC creation_time 排序，
      使用 Apple Silicon VideoToolbox 硬體加速降採樣至 480p 計算雙指標（光流穩定度 60% + 清晰度/飽和度 40%），
      支援單支影片精華挑選與長片多段深度挖掘 (--multi-pool)，並可自動輸出縮圖聯絡表 (--contact-sheet) 供視覺排雷。
  - Phase 2 (--phase 2):
      依據階段一 JSON 清單自動統一色彩空間 (iPhone HLG HDR -> Rec.709)、4K 60fps/30fps、轉場與音訊跨淡，
      支援標準模式與電影感模式 (--cinematic: 2.39:1 遮幅 + 電影調色 + 35mm 顆粒 + 自訂雙語片頭標題)。
"""

import argparse
import concurrent.futures
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

FFMPEG_BIN = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE_BIN = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

ANALYSIS_FPS = 4.0
ANALYSIS_HEIGHT = 480
WINDOW_SEC = 3.5
STEP_SEC = 0.5
SHORT_CLIP_THRESHOLD = 4.0
LONG_CLIP_THRESHOLD = 20.0
MIN_GAP_BETWEEN_SEGMENTS = 2.0
SECOND_SEG_MIN_RATIO = 0.78
SECOND_SEG_MIN_SCORE = 55.0

WEIGHT_STABILITY = 0.60
WEIGHT_VISUAL = 0.40

TARGET_WIDTH = 3840
TARGET_HEIGHT = 2160
XFADE_DURATION = 0.6
FADE_IN_SEC = 1.5
FADE_OUT_SEC = 2.0
VIDEO_BITRATE = "45M"


@dataclass
class SegmentPick:
    start: float
    end: float
    duration: float
    stability_score: float
    visual_score: float
    sharpness_score: float
    color_score: float
    composite_score: float


@dataclass
class VideoAnalysis:
    filename: str
    filepath: str
    creation_time_raw: str
    creation_time_iso: str
    creation_epoch: float
    duration: float
    width: int
    height: int
    rotation: int
    fps: float
    codec: str
    pix_fmt: str
    color_space: str
    color_transfer: str
    color_primaries: str
    is_hdr: bool
    hdr_label: str
    has_audio: bool
    segments: List[SegmentPick]


def fmt_time(sec: float) -> str:
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:04.1f}"


def parse_fraction(frac_str: str) -> float:
    if not frac_str or frac_str == "0/0":
        return 30.0
    if "/" in frac_str:
        num, den = frac_str.split("/", 1)
        den_f = float(den)
        return float(num) / den_f if den_f != 0 else 30.0
    return float(frac_str)


def parse_creation_time(raw: Optional[str], fallback_path: Path, tz_offset_hours: int = 9) -> Tuple[str, str, float]:
    target_tz = timezone(timedelta(hours=tz_offset_hours))
    if raw:
        s = raw.strip()
        try:
            dt = datetime.fromisoformat(s[:-1] + "+00:00") if s.endswith("Z") else datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return raw, dt.astimezone(target_tz).strftime("%Y-%m-%d %H:%M:%S"), dt.timestamp()
        except ValueError:
            pass
    mtime = fallback_path.stat().st_mtime
    dt = datetime.fromtimestamp(mtime, tz=target_tz)
    return "(mtime)", dt.strftime("%Y-%m-%d %H:%M:%S"), mtime


def probe_video(filepath: Path) -> dict:
    cmd = [
        FFPROBE_BIN, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(filepath),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def extract_metadata(filepath: Path, tz_offset_hours: int = 9) -> dict:
    info = probe_video(filepath)
    streams = info.get("streams", [])
    fmt = info.get("format", {})
    fmt_tags = fmt.get("tags", {}) or {}

    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if v_stream is None:
        raise RuntimeError(f"找不到視訊軌: {filepath.name}")

    v_tags = v_stream.get("tags", {}) or {}
    raw_ct = fmt_tags.get("creation_time") or v_tags.get("creation_time")
    ct_raw, ct_iso, ct_epoch = parse_creation_time(raw_ct, filepath, tz_offset_hours)

    width = int(v_stream.get("width", 0))
    height = int(v_stream.get("height", 0))

    rotation = 0
    if "rotate" in v_tags:
        try:
            rotation = int(v_tags["rotate"])
        except ValueError:
            rotation = 0
    else:
        for sd in v_stream.get("side_data_list", []) or []:
            if "rotation" in sd:
                try:
                    rotation = int(round(float(sd["rotation"])))
                except (ValueError, TypeError):
                    pass

    display_w, display_h = (height, width) if abs(rotation) in (90, 270) else (width, height)
    duration = float(fmt.get("duration") or v_stream.get("duration") or 0.0)
    fps = parse_fraction(v_stream.get("r_frame_rate") or v_stream.get("avg_frame_rate") or "30/1")
    if fps > 240:
        fps = parse_fraction(v_stream.get("avg_frame_rate") or "30/1")

    color_space = v_stream.get("color_space") or "unknown"
    color_transfer = v_stream.get("color_transfer") or "unknown"
    color_primaries = v_stream.get("color_primaries") or "unknown"
    pix_fmt = v_stream.get("pix_fmt") or "unknown"
    codec = v_stream.get("codec_name") or "unknown"

    is_hlg = color_transfer == "arib-std-b67"
    is_pq = color_transfer == "smpte2084"
    is_bt2020 = "bt2020" in color_space or "bt2020" in color_primaries
    is_hdr = is_hlg or is_pq or is_bt2020

    if is_hlg:
        hdr_label = "BT.2020 HLG (HDR)"
    elif is_pq:
        hdr_label = "BT.2020 PQ (HDR10)"
    elif is_bt2020:
        hdr_label = f"BT.2020 ({color_transfer})"
    else:
        hdr_label = "Rec.709 (SDR)" if "bt709" in color_space else f"{color_space} (SDR)"

    return {
        "filename": filepath.name,
        "filepath": str(filepath),
        "creation_time_raw": ct_raw,
        "creation_time_iso": ct_iso,
        "creation_epoch": ct_epoch,
        "duration": duration,
        "width": display_w,
        "height": display_h,
        "rotation": rotation,
        "fps": round(fps, 2),
        "codec": codec,
        "pix_fmt": pix_fmt,
        "color_space": color_space,
        "color_transfer": color_transfer,
        "color_primaries": color_primaries,
        "is_hdr": is_hdr,
        "hdr_label": hdr_label,
        "has_audio": a_stream is not None,
    }


def decode_and_score_frames(filepath: Path, display_w: int, display_h: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    if display_h >= display_w:
        out_w = ANALYSIS_HEIGHT
        out_h = int(round(display_h * (ANALYSIS_HEIGHT / display_w) / 2.0)) * 2
    else:
        out_h = ANALYSIS_HEIGHT
        out_w = int(round(display_w * (ANALYSIS_HEIGHT / display_h) / 2.0)) * 2

    out_w, out_h = max(2, out_w), max(2, out_h)
    cmd = [
        FFMPEG_BIN, "-v", "error", "-hwaccel", "videotoolbox",
        "-i", str(filepath),
        "-vf", f"fps={ANALYSIS_FPS},scale={out_w}:{out_h}:flags=fast_bilinear",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
    ]

    frame_bytes = out_w * out_h * 3
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    flow_w = 160
    flow_h = max(2, int(round(out_h * (flow_w / out_w) / 2.0)) * 2)

    sharpness_list, color_list, motion_mag_list, jerk_list = [], [], [], []
    prev_small_gray = None
    prev_mean_flow = None

    try:
        while True:
            raw = proc.stdout.read(frame_bytes)
            if len(raw) < frame_bytes:
                break
            frame = np.frombuffer(raw, dtype=np.uint8).reshape((out_h, out_w, 3))
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            sharpness_list.append(min(100.0, (math.log1p(lap_var) / math.log1p(1200.0)) * 100.0))

            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            sat_mean = float(hsv[:, :, 1].mean())
            color_list.append(min(100.0, (sat_mean / 145.0) * 100.0))

            small_gray = cv2.resize(gray, (flow_w, flow_h), interpolation=cv2.INTER_AREA)
            if prev_small_gray is not None:
                flow = cv2.calcOpticalFlowFarneback(
                    prev_small_gray, small_gray, None,
                    pyr_scale=0.5, levels=3, winsize=13, iterations=2, poly_n=5, poly_sigma=1.1, flags=0,
                )
                mag = np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2)
                mean_mag = float(np.median(mag)) / flow_w
                mean_vec = np.array([float(np.median(flow[..., 0])), float(np.median(flow[..., 1]))]) / flow_w
                jerk = float(np.linalg.norm(mean_vec - prev_mean_flow)) if prev_mean_flow is not None else 0.0
                prev_mean_flow = mean_vec
                motion_mag_list.append(mean_mag)
                jerk_list.append(jerk)
            else:
                motion_mag_list.append(0.0)
                jerk_list.append(0.0)
            prev_small_gray = small_gray
    finally:
        proc.stdout.close()
        proc.stderr.close()
        proc.wait()

    n = len(sharpness_list)
    if n == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])
    if n > 1:
        motion_mag_list[0] = motion_mag_list[1]
        jerk_list[0] = jerk_list[1]

    mags = np.array(motion_mag_list, dtype=np.float64)
    jerks = np.array(jerk_list, dtype=np.float64)
    shake = 0.55 * mags + 0.45 * (jerks * 1.8)
    stability = 100.0 * np.exp(-26.0 * shake)
    sharpness = np.array(sharpness_list, dtype=np.float64)
    color = np.array(color_list, dtype=np.float64)
    visual = 0.50 * sharpness + 0.50 * color
    return stability, visual, sharpness, color


def select_highlights(
    duration: float,
    stability: np.ndarray,
    visual: np.ndarray,
    sharpness: np.ndarray,
    color: np.ndarray,
    multi_pool: bool = False,
    window_sec: float = WINDOW_SEC,
) -> List[SegmentPick]:
    n = len(stability)
    if n == 0 or duration <= 0.1:
        return []

    def score_interval(start_s: float, end_s: float) -> SegmentPick:
        i0 = max(0, int(round(start_s * ANALYSIS_FPS)))
        i1 = min(n, max(i0 + 1, int(round(end_s * ANALYSIS_FPS))))
        stab_slice = stability[i0:i1]
        vis_slice = visual[i0:i1]
        sharp_slice = sharpness[i0:i1]
        col_slice = color[i0:i1]
        edge_k = max(1, len(stab_slice) // 5)
        head_min = float(np.min(stab_slice[:edge_k]))
        tail_min = float(np.min(stab_slice[-edge_k:]))
        end_guard = 0.50 * head_min + 0.50 * tail_min
        win_stab = (
            0.62 * float(np.mean(stab_slice))
            + 0.23 * float(np.percentile(stab_slice, 15))
            + 0.15 * end_guard
        )
        win_vis = float(np.mean(vis_slice))
        comp = WEIGHT_STABILITY * win_stab + WEIGHT_VISUAL * win_vis
        return SegmentPick(
            start=round(start_s, 2), end=round(end_s, 2), duration=round(end_s - start_s, 2),
            stability_score=round(win_stab, 1), visual_score=round(win_vis, 1),
            sharpness_score=round(float(np.mean(sharp_slice)), 1),
            color_score=round(float(np.mean(col_slice)), 1),
            composite_score=round(comp, 1),
        )

    short_thresh = min(SHORT_CLIP_THRESHOLD, window_sec + 0.5)
    if duration < short_thresh:
        return [score_interval(duration * 0.10, duration * 0.90)]

    win_sec = 4.5 if multi_pool and duration >= 15.0 else window_sec
    max_start = max(0.0, duration - win_sec)
    candidates: List[SegmentPick] = []
    t = 0.0
    while t <= max_start + 1e-6:
        end_t = min(duration, t + win_sec)
        if end_t - t >= win_sec - 0.1:
            candidates.append(score_interval(t, end_t))
        t = round(t + STEP_SEC, 2)

    if not candidates:
        return [score_interval(0.0, min(duration, win_sec))]

    candidates_sorted = sorted(candidates, key=lambda c: c.composite_score, reverse=True)
    best = candidates_sorted[0]
    picked = [best]

    if multi_pool:
        if duration < 15:
            max_k, min_gap = 1, 4.0
        elif duration < 40:
            max_k, min_gap = 2, 6.0
        elif duration < 150:
            max_k, min_gap = 5, 12.0
        elif duration < 360:
            max_k, min_gap = 8, 18.0
        else:
            max_k, min_gap = 12, 22.0

        for cand in candidates_sorted[1:]:
            if len(picked) >= max_k:
                break
            if all(cand.end + min_gap <= p.start or cand.start >= p.end + min_gap for p in picked):
                if cand.composite_score >= SECOND_SEG_MIN_SCORE:
                    picked.append(cand)
    elif duration > LONG_CLIP_THRESHOLD:
        for cand in candidates_sorted[1:]:
            if cand.end + MIN_GAP_BETWEEN_SEGMENTS <= best.start or cand.start >= best.end + MIN_GAP_BETWEEN_SEGMENTS:
                if cand.composite_score >= best.composite_score * SECOND_SEG_MIN_RATIO and cand.composite_score >= SECOND_SEG_MIN_SCORE:
                    picked.append(cand)
                break

    picked.sort(key=lambda s: s.start)
    return picked


def analyze_single_video(args_tuple) -> VideoAnalysis:
    filepath, tz_offset, multi_pool, window_sec = args_tuple
    meta = extract_metadata(filepath, tz_offset)
    stability, visual, sharpness, color = decode_and_score_frames(filepath, meta["width"], meta["height"])
    segments = select_highlights(meta["duration"], stability, visual, sharpness, color, multi_pool=multi_pool, window_sec=window_sec)
    return VideoAnalysis(**meta, segments=segments)


def generate_contact_sheets(
    results: List[VideoAnalysis],
    out_dir: Path,
    cols: Optional[int] = None,
    per_sheet: Optional[int] = None,
    mode: str = "filmstrip",
):
    """將所有入選片段擷取首/中/尾三聯格（filmstrip）或單張中間幀（single），自動依橫／直向比例與 HDR 色彩校正產出縮圖聯絡表，供視覺排雷檢查。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    items = []
    idx = 0
    for r in results:
        for seg in r.segments:
            idx += 1
            items.append((idx, r, seg))

    if not items:
        return

    vert_count = sum(1 for r in results if r.height > r.width)
    is_vertical = vert_count >= (len(results) / 2.0)
    use_filmstrip = mode != "single"

    if use_filmstrip:
        sub_w, sub_h = (160, 284) if is_vertical else (240, 135)
        header_h = 28
        tile_w = sub_w * 3 + 4
        tile_h = sub_h + header_h
        cols = cols or (3 if is_vertical else 2)
        per_sheet = per_sheet or (15 if is_vertical else 16)
    else:
        sub_w, sub_h = (240, 426) if is_vertical else (320, 180)
        tile_w, tile_h = sub_w, sub_h
        cols = cols or (5 if is_vertical else 4)
        per_sheet = per_sheet or (15 if is_vertical else 24)

    def grab_frame(filepath: str, is_hdr: bool, ts: float, tmp_jpg: Path) -> np.ndarray:
        vf_parts = []
        if is_hdr:
            vf_parts.append("colorspace=all=bt709:iall=bt2020:fast=0,eq=gamma=0.92:saturation=1.10,format=rgb24")
        vf_parts.append(
            f"scale={sub_w}:{sub_h}:force_original_aspect_ratio=decrease,"
            f"pad={sub_w}:{sub_h}:(ow-iw)/2:(oh-ih)/2:black"
        )
        subprocess.run([
            FFMPEG_BIN, "-v", "error", "-y", "-ss", f"{max(0.0, ts):.2f}",
            "-i", filepath, "-vframes", "1", "-vf", ",".join(vf_parts), str(tmp_jpg)
        ], check=True)
        im = cv2.imread(str(tmp_jpg))
        tmp_jpg.unlink(missing_ok=True)
        if im is None or im.shape[:2] != (sub_h, sub_w):
            im = np.zeros((sub_h, sub_w, 3), dtype=np.uint8)
        return im

    def grab_tile(item):
        i, r, seg = item
        mid = (seg.start + seg.end) / 2.0
        if not use_filmstrip:
            tmp_jpg = out_dir / f"_tile_{i:03d}.jpg"
            img = grab_frame(r.filepath, r.is_hdr, mid, tmp_jpg)
            cv2.rectangle(img, (0, 0), (tile_w, 28), (0, 0, 0), -1)
            label = f"#{i:02d} {r.filename[:12]} {seg.start:.1f}-{seg.end:.1f}s ({seg.composite_score:.0f})"
            font_scale = 0.36 if is_vertical else 0.42
            cv2.putText(img, label, (4, 19), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), 1, cv2.LINE_AA)
            return i, img

        pad_t = min(0.35, seg.duration * 0.15)
        t_in = seg.start + pad_t
        t_mid = mid
        t_out = max(seg.start, seg.end - pad_t)
        stamps = [("IN", t_in), ("MID", t_mid), ("OUT", t_out)]

        sub_imgs = []
        for s_idx, (tag, ts) in enumerate(stamps):
            tmp_jpg = out_dir / f"_tile_{i:03d}_{s_idx}.jpg"
            f_im = grab_frame(r.filepath, r.is_hdr, ts, tmp_jpg)
            cv2.rectangle(f_im, (0, sub_h - 20), (88, sub_h), (12, 14, 18), -1)
            cv2.putText(
                f_im, f"{tag} {ts:.1f}s", (4, sub_h - 6),
                cv2.FONT_HERSHEY_SIMPLEX, 0.34, (220, 235, 255), 1, cv2.LINE_AA,
            )
            sub_imgs.append(f_im)

        sep = np.full((sub_h, 2, 3), 24, dtype=np.uint8)
        strip = np.hstack([sub_imgs[0], sep, sub_imgs[1], sep, sub_imgs[2]])
        header = np.full((header_h, tile_w, 3), 16, dtype=np.uint8)
        cv2.line(header, (0, header_h - 1), (tile_w, header_h - 1), (65, 75, 90), 1)
        label = (
            f"#{i:02d} {r.filename[:16]}  {seg.start:.1f}-{seg.end:.1f}s ({seg.duration:.1f}s) | "
            f"Stab:{seg.stability_score:.0f} Vis:{seg.visual_score:.0f} Score:{seg.composite_score:.1f}"
        )
        font_scale = 0.36 if is_vertical else 0.43
        cv2.putText(header, label, (6, 19), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), 1, cv2.LINE_AA)
        card = np.vstack([header, strip])
        cv2.rectangle(card, (0, 0), (tile_w - 1, tile_h - 1), (45, 50, 60), 1)
        return i, card

    tiles_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for i, img in ex.map(grab_tile, items):
            tiles_map[i] = img

    tiles = [tiles_map[i] for i in range(1, len(items) + 1)]
    sheet_paths = []
    for s_idx in range(0, len(tiles), per_sheet):
        sub = tiles[s_idx:s_idx + per_sheet]
        rows = []
        for r_idx in range(0, len(sub), cols):
            row = sub[r_idx:r_idx + cols]
            while len(row) < cols:
                row.append(np.zeros_like(sub[0]))
            rows.append(np.hstack(row))
        sp = out_dir / f"contact_sheet_{s_idx // per_sheet + 1:02d}.jpg"
        cv2.imwrite(str(sp), np.vstack(rows))
        sheet_paths.append(sp)
    orient_label = "9:16 直式" if is_vertical else "16:9 橫式"
    mode_label = "首/中/尾三聯格 (Filmstrip)" if use_filmstrip else "單張中間幀 (Single)"
    print(f"已產出 {len(sheet_paths)} 張 {orient_label}【{mode_label}】縮圖聯絡表（每格 {tile_w}x{tile_h}）於：{out_dir}")


def run_phase1(
    source_dir: Path,
    json_path: Path,
    tz_offset: int = 9,
    multi_pool: bool = False,
    contact_sheet_dir: Optional[Path] = None,
    window_sec: float = WINDOW_SEC,
    contact_mode: str = "filmstrip",
):
    if not source_dir.exists():
        print(f"[錯誤] 找不到素材資料夾：{source_dir}", file=sys.stderr)
        sys.exit(1)

    video_files = [
        p for p in source_dir.iterdir()
        if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in (".mp4", ".mov")
    ]
    if not video_files:
        print(f"[錯誤] 資料夾內找不到 .mp4 或 .mov 檔案：{source_dir}", file=sys.stderr)
        sys.exit(1)

    print(f"找到 {len(video_files)} 支影片，開始進行 480p 降採樣與雙指標智慧高光分析（視窗 {window_sec:.1f}s，Apple Silicon 硬體加速解碼）...")

    results: List[VideoAnalysis] = []
    max_workers = min(4, os.cpu_count() or 4)
    tasks = [(vf, tz_offset, multi_pool, window_sec) for vf in video_files]
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as executor:
        future_map = {executor.submit(analyze_single_video, t): t[0] for t in tasks}
        done_count = 0
        for fut in concurrent.futures.as_completed(future_map):
            vf = future_map[fut]
            done_count += 1
            res = fut.result()
            results.append(res)
            print(f"  [{done_count:02d}/{len(video_files):02d}] 完成分析: {vf.name} ({res.duration:.1f}s -> 選出 {len(res.segments)} 段)", flush=True)

    results.sort(key=lambda r: (r.creation_epoch, r.filename))

    all_segments = [(r, seg) for r in results for seg in r.segments]
    total_clips = len(all_segments)
    raw_sum = sum(seg.duration for _, seg in all_segments)
    final_est = max(0.0, raw_sum - max(0, total_clips - 1) * XFADE_DURATION)

    fps_60_count = sum(1 for r in results if r.fps >= 45.0)
    fps_30_count = len(results) - fps_60_count
    target_fps = 60 if fps_60_count >= fps_30_count else 30

    payload = {
        "source_dir": str(source_dir),
        "target_fps": target_fps,
        "xfade_duration": XFADE_DURATION,
        "estimated_final_duration": round(final_est, 2),
        "total_source_videos": len(results),
        "total_selected_segments": total_clips,
        "videos": [asdict(r) for r in results],
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n" + "=" * 138)
    print(f"  階段一智慧高光分析確認清單（依 UTC creation_time 排序，顯示時區 UTC+{tz_offset}）")
    print("=" * 138)
    header = (
        f"{'#':>2} | {'檔名':<28} | {'拍攝時間':<19} | {'原長':>6} | "
        f"{'解析度/FPS':<15} | {'色彩空間':<18} | {'精華起訖時間':<17} | {'穩定':>5} | {'清/彩':>5} | {'綜合':>5}"
    )
    print(header)
    print("-" * 138)

    idx = 0
    for r in results:
        res_fps = f"{r.width}x{r.height}@{int(round(r.fps))}"
        for seg_i, seg in enumerate(r.segments):
            idx += 1
            time_range = f"{fmt_time(seg.start)} - {fmt_time(seg.end)}"
            fname_disp = r.filename if seg_i == 0 else f"  ↳ (第{seg_i+1}段)"
            ct_disp = r.creation_time_iso if seg_i == 0 else ""
            dur_disp = f"{r.duration:5.1f}s" if seg_i == 0 else ""
            rf_disp = res_fps if seg_i == 0 else ""
            cs_disp = r.hdr_label if seg_i == 0 else ""
            print(
                f"{idx:>2} | {fname_disp:<28} | {ct_disp:<19} | {dur_disp:>6} | "
                f"{rf_disp:<15} | {cs_disp:<18} | {time_range:<17} | "
                f"{seg.stability_score:5.1f} | {seg.visual_score:5.1f} | {seg.composite_score:5.1f}"
            )

    print("-" * 138)
    print(f"原始素材數：{len(results)} 支（60fps: {fps_60_count} 支, 30fps: {fps_30_count} 支 -> 建議統一輸出幀率：{target_fps}fps）")
    print(f"選中精華片段數：{total_clips} 段（原始總長 {raw_sum:.1f} 秒，扣除 {max(0, total_clips - 1)} 次 {XFADE_DURATION} 秒轉場重疊）")
    print(f"預計最終成片長度：{fmt_time(final_est)}（約 {final_est:.1f} 秒）")
    print(f"分析結果已儲存至：{json_path}")
    print("=" * 138)

    if contact_sheet_dir is not None:
        generate_contact_sheets(results, contact_sheet_dir, mode=contact_mode)


def create_cinematic_title_png(out_png: Path, line1: str, line2: str, width: int = 3840, height: int = 2160):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    font_candidates = [
        "/System/Library/Fonts/ヒラギノ明朝 ProN.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
    ]
    font_path = next((p for p in font_candidates if Path(p).exists()), None)
    if not font_path:
        raise RuntimeError("找不到 macOS 內建中/日文字型")

    helv_path = "/System/Library/Fonts/HelveticaNeue.ttc"
    font_main = ImageFont.truetype(font_path, 120, index=0)
    font_sub = ImageFont.truetype(helv_path, 46, index=1) if Path(helv_path).exists() else ImageFont.truetype(font_path, 46, index=0)

    track1, track2 = 26, 12

    def draw_tracked_text(draw_obj, text: str, font, tracking: int, center_x: int, y: int, fill):
        char_widths = [(ch, draw_obj.textlength(ch, font=font)) for ch in text]
        total_w = sum(w for _, w in char_widths) + tracking * max(0, len(char_widths) - 1)
        x = center_x - total_w / 2.0
        for ch, adv in char_widths:
            draw_obj.text((x, y), ch, font=font, fill=fill)
            x += adv + tracking

    shadow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_layer)
    cx = width // 2
    y1, y2 = height // 2 - 104, height // 2 + 54

    draw_tracked_text(s_draw, line1, font_main, track1, cx + 4, y1 + 4, (0, 0, 0, 225))
    draw_tracked_text(s_draw, line2, font_sub, track2, cx + 3, y2 + 3, (0, 0, 0, 225))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=8))

    text_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    t_draw = ImageDraw.Draw(text_layer)
    draw_tracked_text(t_draw, line1, font_main, track1, cx, y1, (255, 255, 255, 252))
    draw_tracked_text(t_draw, line2, font_sub, track2, cx, y2, (245, 245, 245, 242))

    Image.alpha_composite(shadow_layer, text_layer).save(out_png, "PNG")


def run_phase2(
    json_path: Path,
    output_path: Path,
    cinematic: bool = False,
    title_main: str = "",
    title_sub: str = "",
    music_track: Optional[Path] = None,
    ambient_volume: str = "0.08",
    format_mode: str = "landscape",
):
    if not json_path.exists():
        print(f"[錯誤] 找不到階段一分析檔案：{json_path}，請先執行 --phase 1", file=sys.stderr)
        sys.exit(1)

    data = json.loads(json_path.read_text(encoding="utf-8"))
    target_fps = data["target_fps"]
    is_reel = format_mode == "reel"
    target_w, target_h = (2160, 3840) if is_reel else (TARGET_WIDTH, TARGET_HEIGHT)
    xfade_dur = 0.30 if is_reel else XFADE_DURATION
    fade_in_sec = 0.35 if is_reel else FADE_IN_SEC
    fade_out_sec = 1.80 if is_reel else FADE_OUT_SEC

    clips = [(v, seg) for v in data["videos"] for seg in v["segments"]]
    if not clips:
        print("[錯誤] 沒有任何選中的片段可供剪輯。", file=sys.stderr)
        sys.exit(1)

    work_dir = Path(tempfile.mkdtemp(prefix="video_edit_clips_"))
    intermediate_files: List[Tuple[Path, float]] = []

    try:
        def preprocess_clip(args_tuple):
            idx, v, seg = args_tuple
            clip_out = work_dir / f"clip_{idx:03d}.mov"
            dur = float(seg["duration"])
            start = float(seg["start"])

            vf_parts = []
            if v["is_hdr"]:
                vf_parts.append("colorspace=all=bt709:iall=bt2020:fast=0,eq=gamma=0.92:saturation=1.10,format=yuv420p")
            else:
                vf_parts.append("format=yuv420p")

            vf_parts.append(
                f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{target_h},setsar=1,fps={target_fps}"
            )
            vf_str = ",".join(vf_parts)

            cmd = [FFMPEG_BIN, "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", v["filepath"]]
            if v["has_audio"]:
                cmd += [
                    "-map", "0:v:0", "-map", "0:a:0",
                    "-vf", vf_str,
                    "-af", f"aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{dur:.3f}",
                ]
            else:
                cmd += [
                    "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                    "-map", "0:v:0", "-map", "1:a:0", "-vf", vf_str,
                ]

            cmd += [
                "-c:v", "hevc_videotoolbox", "-b:v", "65M", "-tag:v", "hvc1",
                "-pix_fmt", "yuv420p", "-video_track_timescale", "60000",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                "-c:a", "pcm_s16le", "-shortest", str(clip_out),
            ]
            subprocess.run(cmd, check=True)
            actual_info = probe_video(clip_out)
            v_st = next(s for s in actual_info["streams"] if s.get("codec_type") == "video")
            actual_dur = float(v_st.get("duration") or actual_info["format"].get("duration") or dur)
            print(f"  [{idx:02d}/{len(clips):02d}] 完成預處理 {v['filename']} ({fmt_time(start)} - {fmt_time(seg['end'])})", flush=True)
            return idx, clip_out, actual_dur

        tasks = [(idx, v, seg) for idx, (v, seg) in enumerate(clips, start=1)]
        results_map = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            for idx, clip_out, actual_dur in executor.map(preprocess_clip, tasks):
                results_map[idx] = (clip_out, actual_dur)

        for idx in range(1, len(clips) + 1):
            intermediate_files.append(results_map[idx])

        inputs = []
        for p, _ in intermediate_files:
            inputs += ["-i", str(p)]

        title_input_idx = None
        if cinematic and (title_main or title_sub):
            title_png = work_dir / "cinematic_title.png"
            create_cinematic_title_png(title_png, title_main, title_sub, target_w, target_h)
            title_input_idx = len(intermediate_files)
            inputs += ["-framerate", str(target_fps), "-loop", "1", "-t", "6.0", "-i", str(title_png)]

        filter_lines = []
        n = len(intermediate_files)
        if n == 1:
            total_dur = intermediate_files[0][1]
            fade_out_st = max(0.0, total_dur - fade_out_sec)
            v_src_label = "[0:v]"
            filter_lines.append(f"[0:a]afade=t=in:st=0:d={fade_in_sec},afade=t=out:st={fade_out_st:.3f}:d={fade_out_sec}[aout]")
        else:
            offset = intermediate_files[0][1] - xfade_dur
            prev_v = "[0:v]"
            for i in range(1, n):
                out_v = f"[v{i}]" if i < n - 1 else "[v_xfade]"
                filter_lines.append(f"{prev_v}[{i}:v]xfade=transition=fade:duration={xfade_dur}:offset={offset:.3f}{out_v}")
                prev_v = out_v
                if i < n - 1:
                    offset += intermediate_files[i][1] - xfade_dur

            total_dur = offset + intermediate_files[-1][1]
            fade_out_st = max(0.0, total_dur - fade_out_sec)
            v_src_label = "[v_xfade]"

            prev_a = "[0:a]"
            for i in range(1, n):
                out_a = f"[a{i}]" if i < n - 1 else "[a_xfade]"
                filter_lines.append(f"{prev_a}[{i}:a]acrossfade=d={xfade_dur}:c1=tri:c2=tri{out_a}")
                prev_a = out_a
            filter_lines.append(f"[a_xfade]afade=t=in:st=0:d={fade_in_sec},afade=t=out:st={fade_out_st:.3f}:d={fade_out_sec}[aout]")

        if cinematic:
            bar_h = 0 if is_reel else 276
            out_lbl = "[v_graded]" if title_input_idx is not None else "[vout]"
            vf_grade = [
                f"{v_src_label}eq=contrast=1.07:saturation=1.08",
                "colorbalance=rs=-0.02:bs=0.03:rh=0.03:bh=-0.02",
                "noise=alls=3:allf=t+u",
            ]
            if bar_h > 0:
                bottom_y = target_h - bar_h
                vf_grade.append(f"drawbox=x=0:y=0:w={target_w}:h={bar_h}:color=black:t=fill")
                vf_grade.append(f"drawbox=x=0:y={bottom_y}:w={target_w}:h={bar_h}:color=black:t=fill")
            vf_grade.append(f"fade=t=in:st=0:d={fade_in_sec},fade=t=out:st={fade_out_st:.3f}:d={fade_out_sec}{out_lbl}")
            filter_lines.append(",".join(vf_grade))
            if title_input_idx is not None:
                t_in_st = 0.25 if is_reel else 0.6
                t_in_d = 0.45 if is_reel else 1.0
                t_out_st = 2.25 if is_reel else 4.5
                t_out_d = 0.55 if is_reel else 1.0
                filter_lines.append(f"[{title_input_idx}:v]format=rgba,fade=t=in:st={t_in_st}:d={t_in_d}:alpha=1,fade=t=out:st={t_out_st}:d={t_out_d}:alpha=1[t_anim]")
                filter_lines.append("[v_graded][t_anim]overlay=0:0:shortest=0:eof_action=pass,format=yuv420p[vout]")
        else:
            filter_lines.append(f"{v_src_label}fade=t=in:st=0:d={fade_in_sec},fade=t=out:st={fade_out_st:.3f}:d={fade_out_sec}[vout]")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        use_bgm = music_track is not None and music_track.exists()
        target_video_out = (work_dir / "raw_4k.mp4") if use_bgm else output_path

        final_cmd = [
            FFMPEG_BIN, "-y", *inputs,
            "-filter_complex", ";".join(filter_lines),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "hevc_videotoolbox", "-b:v", VIDEO_BITRATE, "-tag:v", "hvc1",
            "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart",
            str(target_video_out),
        ]
        subprocess.run(final_cmd, check=True)

        if use_bgm:
            bgm_fade_st = max(0.0, total_dur - 3.0)
            subprocess.run([
                FFMPEG_BIN, "-y", "-v", "error",
                "-i", str(target_video_out), "-i", str(music_track),
                "-filter_complex",
                f"[0:a]highpass=f=150,volume={ambient_volume}[amb];"
                f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{total_dur:.3f},volume=-2.5dB,"
                f"afade=t=in:st=0:d=1.0,afade=t=out:st={bgm_fade_st:.3f}:d=3.0[mus];"
                "[amb][mus]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]",
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
                "-movflags", "+faststart", str(output_path),
            ], check=True)
        else:
            print("[資訊] 未指定背景音樂（或已停用配樂），保留 100% 原始現場環境音輸出。")

        print(f"\n[完成] 最終 4K 成片已輸出至：{output_path}")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="通用兩階段旅遊影片智慧挑片與自動剪輯工具")
    parser.add_argument("--phase", type=int, choices=[1, 2], required=True, help="執行階段 (1: 智慧分析, 2: 剪輯輸出)")
    parser.add_argument("--source", type=Path, help="原始素材資料夾 (--phase 1 必填)")
    parser.add_argument("--json", type=Path, default=Path("phase1_analysis.json"), help="階段一分析結果 JSON 路徑")
    parser.add_argument("--output", type=Path, default=Path.home() / "Movies" / "highlight_output_4K.mp4", help="階段二最終輸出檔案路徑 (預設 ~/Movies/highlight_output_4K.mp4)")
    parser.add_argument("--output-dir", type=Path, default=None, help="指定輸出資料夾 (預設 ~/Movies/)，會覆寫 --output 的目錄")
    parser.add_argument("--music-dir", type=Path, default=Path.home() / "Music" / "audiojungle", help="配樂素材根目錄 (預設 ~/Music/audiojungle)")
    parser.add_argument("--music", type=str, default=None, help="指定背景音樂檔案（可為相對 --music-dir 的路徑或絕對路徑；若未提供則不使用背景音樂）")
    parser.add_argument("--no-music", action="store_true", help="強制不使用背景音樂，100%% 保留原始環境音")
    parser.add_argument("--tz-offset", type=int, default=9, help="顯示拍攝時間之時區偏移 (預設 UTC+9 日本時間)")
    parser.add_argument("--multi-pool", action="store_true", help="針對長片挖掘多段候選高光")
    parser.add_argument("--window-sec", type=float, default=WINDOW_SEC, help="階段一高光挑片視窗秒數（預設 3.5s，Reels 建議 2.5s）")
    parser.add_argument("--contact-sheet", type=Path, default=None, help="自動輸出縮圖聯絡表至指定資料夾供視覺排雷（自動偵測橫／直向）")
    parser.add_argument("--contact-mode", choices=["filmstrip", "single"], default="filmstrip", help="縮圖聯絡表模式：filmstrip 為首/中/尾三聯格膠卷（預設），single 為單張中間幀")
    parser.add_argument("--format", choices=["landscape", "reel"], default="landscape", help="階段二輸出畫幅（landscape: 16:9 3840x2160, reel: 9:16 2160x3840）")
    parser.add_argument("--cinematic", action="store_true", help="啟用電影感版本 (電影調色 + 底片顆粒 + 片頭標題；橫式含 2.39:1 遮幅，直式全滿版)")
    parser.add_argument("--title-main", type=str, default="", help="電影版片頭主標題")
    parser.add_argument("--title-sub", type=str, default="", help="電影版片頭副標題")
    args = parser.parse_args()

    if args.phase == 1:
        if not args.source:
            parser.error("--phase 1 必須指定 --source <素材資料夾路徑>")
        run_phase1(
            args.source.expanduser(),
            args.json.expanduser(),
            args.tz_offset,
            args.multi_pool,
            args.contact_sheet,
            window_sec=args.window_sec,
            contact_mode=args.contact_mode,
        )
    elif args.phase == 2:
        out_path = args.output.expanduser()
        if args.output_dir is not None:
            out_path = args.output_dir.expanduser() / out_path.name
        music_track = None
        if not args.no_music and args.music:
            cand = Path(args.music).expanduser()
            if not cand.is_absolute():
                cand = args.music_dir.expanduser() / cand
            music_track = cand
        run_phase2(args.json.expanduser(), out_path, args.cinematic, args.title_main, args.title_sub, music_track=music_track, format_mode=args.format)


if __name__ == "__main__":
    main()
