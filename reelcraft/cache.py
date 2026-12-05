"""FFmpeg stream probing, luma measurement, .cube LUT resolution, and clip caching."""

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

from reelcraft.models import (
    CACHE_SCHEMA_VERSION,
    FFMPEG_BIN,
    FFPROBE_BIN,
    REPO_ROOT,
    TARGET_FPS,
    TARGET_HEIGHT,
    TARGET_WIDTH,
)


def probe_stream_info(path: Path) -> Tuple[float, bool]:
    cmd = [
        FFPROBE_BIN, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    info = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    v_st = next(s for s in info["streams"] if s.get("codec_type") == "video")
    has_audio = any(s.get("codec_type") == "audio" for s in info["streams"])
    return float(v_st.get("duration") or info["format"].get("duration")), has_audio


def measure_region_luma(
    video_path: Path,
    timestamp: float,
    box_ratios: Tuple[float, float, float, float] = (0.18, 0.34, 0.82, 0.62),
) -> Tuple[float, float]:
    """快速抽樣指定時間點與文字落點區域之平均亮度 (Y_mean) 與第 85 百分位高亮值 (Y_p85)。"""
    try:
        pw, ph = 320, 180
        cmd = [
            FFMPEG_BIN, "-v", "error", "-ss", f"{max(0.0, timestamp):.2f}",
            "-i", str(video_path), "-vframes", "1",
            "-vf", f"scale={pw}:{ph}:flags=fast_bilinear",
            "-f", "rawvideo", "-pix_fmt", "gray", "-",
        ]
        raw = subprocess.run(cmd, capture_output=True, check=True).stdout
        if len(raw) < pw * ph:
            return 100.0, 130.0
        gray = np.frombuffer(raw[: pw * ph], dtype=np.uint8).reshape((ph, pw))
        x0 = max(0, min(pw - 1, int(round(pw * box_ratios[0]))))
        y0 = max(0, min(ph - 1, int(round(ph * box_ratios[1]))))
        x1 = max(x0 + 1, min(pw, int(round(pw * box_ratios[2]))))
        y1 = max(y0 + 1, min(ph, int(round(ph * box_ratios[3]))))
        roi = gray[y0:y1, x0:x1]
        return float(np.mean(roi)), float(np.percentile(roi, 85))
    except Exception:
        return 100.0, 130.0


def resolve_lut_path(lut: Optional[str]) -> Optional[Path]:
    """解析 .cube LUT 檔案路徑（支援絕對路徑、相對於專案根目錄或 luts/ 目錄）；找不到時立即報錯。"""
    if lut is None:
        return None
    raw = str(lut).strip()
    if not raw:
        return None

    cand = Path(raw).expanduser()
    candidates = [cand] if cand.is_absolute() else [cand, REPO_ROOT / "luts" / cand, REPO_ROOT / cand]
    for p in candidates:
        if p.is_file():
            return p.resolve()

    searched = ", ".join(str(p) for p in candidates)
    raise FileNotFoundError(f"找不到指定的 LUT 檔案 '{lut}'（已搜尋：{searched}）")


def escape_ffmpeg_filter_path(path: Path) -> str:
    """跳脫 FFmpeg filter option 單引號字串內的特殊字元（供 lut3d=file='...' 使用）。"""
    s = str(path)
    return (
        s.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace(",", "\\,")
        .replace("[", "\\[")
        .replace("]", "\\]")
    )


def build_clip_cache_key(
    item: dict,
    target_w: int = TARGET_WIDTH,
    target_h: int = TARGET_HEIGHT,
    target_fps: int = TARGET_FPS,
    lut_path: Optional[Path] = None,
) -> Tuple[dict, str]:
    """建立含版本號與完整濾鏡參數之片段快取鍵字典與 16 碼 MD5 雜湊。"""
    key_dict = {
        "v": CACHE_SCHEMA_VERSION,
        "f": item["file"], "s": item["start"], "d": item["dur"],
        "h": item["hdr"], "z": item["zoom"], "bs": item["base_scale"],
        "cd": item["crop_down"], "cu": item.get("crop_up", False),
        "cl": item.get("crop_left", False), "cr": item.get("crop_right", False),
        "ex": item["exposure"],
        "w": target_w, "ht": target_h, "fps": target_fps,
    }
    if item.get("pan_x") is not None:
        key_dict["px"] = round(float(item["pan_x"]), 4)
    if item.get("pan_y") is not None:
        key_dict["py"] = round(float(item["pan_y"]), 4)
    if lut_path is not None:
        key_dict["lut"] = str(lut_path.resolve())
    key_str = json.dumps(key_dict, sort_keys=True)
    h_key = hashlib.md5(key_str.encode("utf-8")).hexdigest()[:16]
    return key_dict, h_key


def build_clip_vf(
    item: dict,
    target_w: int = TARGET_WIDTH,
    target_h: int = TARGET_HEIGHT,
    target_fps: int = TARGET_FPS,
    lut_path: Optional[Path] = None,
) -> str:
    """組裝單一分鏡之 FFmpeg 視訊預處理濾鏡鏈（含 HDR 轉換、選用 lut3d、曝光微調、縮放裁切與推鏡）。"""
    dur = float(item["dur"])
    vf_parts = []
    if item["hdr"]:
        vf_parts.append("colorspace=all=bt709:iall=bt2020:fast=0,eq=gamma=0.92:saturation=1.10")
        if lut_path is not None:
            vf_parts.append(f"lut3d=file='{escape_ffmpeg_filter_path(lut_path.resolve())}'")
        vf_parts.append("format=yuv420p")
    else:
        if lut_path is not None:
            vf_parts.append(f"lut3d=file='{escape_ffmpeg_filter_path(lut_path.resolve())}'")
        vf_parts.append("format=yuv420p")

    if item.get("exposure"):
        vf_parts.append(item["exposure"])

    vf_parts.append(
        f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
        f"crop={target_w}:{target_h},setsar=1,fps={target_fps}"
    )

    base_s = float(item.get("base_scale", 1.0))
    crop_down = bool(item.get("crop_down", False))
    crop_up = bool(item.get("crop_up", False))
    crop_left = bool(item.get("crop_left", False))
    crop_right = bool(item.get("crop_right", False))
    pan_x = item.get("pan_x")
    pan_y = item.get("pan_y")

    if pan_x is not None:
        rx = max(0.0, min(1.0, (float(pan_x) + 1.0) / 2.0))
        x_expr = f"(iw-{target_w})*{rx:.4f}"
    elif crop_left:
        x_expr = "0"
    elif crop_right:
        x_expr = f"(iw-{target_w})"
    else:
        x_expr = f"(iw-{target_w})/2"

    if pan_y is not None:
        ry = max(0.0, min(1.0, (float(pan_y) + 1.0) / 2.0))
        y_expr = f"(ih-{target_h})*{ry:.4f}"
    elif crop_up:
        y_expr = "0"
    elif crop_down:
        y_expr = f"(ih-{target_h})"
    else:
        y_expr = f"(ih-{target_h})/2"

    if item["zoom"]:
        vf_parts.append(
            f"scale=w='trunc({target_w}*({base_s:.2f}+0.03*t/{dur:.3f})/2)*2':"
            f"h='trunc({target_h}*({base_s:.2f}+0.03*t/{dur:.3f})/2)*2':eval=frame:flags=bicubic,"
            f"crop={target_w}:{target_h}:{x_expr}:{y_expr},setsar=1"
        )
    elif base_s > 1.0:
        sw = int(round(target_w * base_s / 2.0)) * 2
        sh = int(round(target_h * base_s / 2.0)) * 2
        vf_parts.append(
            f"scale={sw}:{sh}:flags=lanczos,"
            f"crop={target_w}:{target_h}:{x_expr}:{y_expr},setsar=1"
        )

    return ",".join(vf_parts)


def get_cached_clip(
    source_dir: Path,
    cache_dir: Path,
    item: dict,
    target_w: int = TARGET_WIDTH,
    target_h: int = TARGET_HEIGHT,
    target_fps: int = TARGET_FPS,
    default_lut: Optional[str] = None,
) -> Tuple[Path, float]:
    eff_lut = item.get("lut") if item.get("lut") is not None else default_lut
    lut_path = resolve_lut_path(eff_lut)

    cache_dir.mkdir(parents=True, exist_ok=True)
    _, h_key = build_clip_cache_key(item, target_w=target_w, target_h=target_h, target_fps=target_fps, lut_path=lut_path)
    clip_out = cache_dir / f"clip_{h_key}.mov"

    if clip_out.exists() and clip_out.stat().st_size > 10000:
        actual_dur, _ = probe_stream_info(clip_out)
        return clip_out, actual_dur

    src_path = source_dir / item["file"]
    start = item["start"]
    dur = item["dur"]

    vf_str = build_clip_vf(item, target_w=target_w, target_h=target_h, target_fps=target_fps, lut_path=lut_path)
    af_str = (
        f"aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{dur:.3f},"
        f"afade=t=in:st=0:d=0.025,afade=t=out:st={max(0.0, dur - 0.025):.3f}:d=0.025"
    )

    _, src_has_audio = probe_stream_info(src_path)
    cmd = [FFMPEG_BIN, "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src_path)]
    if src_has_audio:
        cmd += ["-map", "0:v:0", "-map", "0:a:0", "-vf", vf_str, "-af", af_str]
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
    actual_dur, _ = probe_stream_info(clip_out)
    return clip_out, actual_dur
