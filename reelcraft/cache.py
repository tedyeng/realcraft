"""FFmpeg stream probing, luma measurement, .cube LUT resolution, and clip caching."""

import contextlib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageOps

from reelcraft.media import IMAGE_SUFFIXES
from reelcraft.models import (
    CACHE_SCHEMA_VERSION,
    FFMPEG_BIN,
    FFPROBE_BIN,
    REPO_ROOT,
    TARGET_FPS,
    TARGET_HEIGHT,
    TARGET_WIDTH,
    video_encoder_args,
)
from reelcraft.photo_motion import (
    is_photo_motion_active,
    prepare_edition_photo_clips,
    stream_photo_motion_clip,
)

INTERLACED_FIELD_ORDERS = {"tt", "bb", "tb", "bt"}
BWDIF_FILTER = "bwdif=mode=send_field:parity=auto:deint=all"
_INTERLACE_CACHE_GUARD = threading.Lock()
_INTERLACE_MODE_CACHE: Dict[Tuple[str, int, int], str] = {}


@dataclass
class _CacheKeyLockEntry:
    lock: threading.Lock = field(default_factory=threading.Lock)
    waiters: int = 0


_CACHE_LOCKS_GUARD = threading.Lock()
_CACHE_KEY_LOCKS: Dict[str, _CacheKeyLockEntry] = {}


@contextlib.contextmanager
def _acquire_cache_key_lock(cache_key: str):
    """以引用計數管理每支快取檔專屬鎖，確保鎖釋放且無等待者後自動回收避免記憶體累積。"""
    with _CACHE_LOCKS_GUARD:
        entry = _CACHE_KEY_LOCKS.get(cache_key)
        if entry is None:
            entry = _CacheKeyLockEntry()
            _CACHE_KEY_LOCKS[cache_key] = entry
        entry.waiters += 1
        lock = entry.lock
    try:
        with lock:
            yield
    finally:
        with _CACHE_LOCKS_GUARD:
            entry.waiters -= 1
            if entry.waiters <= 0 and _CACHE_KEY_LOCKS.get(cache_key) is entry:
                del _CACHE_KEY_LOCKS[cache_key]


def _cache_video_bitrate(target_w: int, target_h: int) -> str:
    """依目標輸出解析度決定中繼片段快取碼率，避免 720p 預覽模式仍以 65M 編碼。"""
    pixels = int(target_w) * int(target_h)
    if pixels <= 1280 * 720:
        return "8M"
    if pixels <= 1920 * 1080:
        return "20M"
    return "65M"


def probe_stream_info(path: Path) -> Tuple[float, bool]:
    cmd = [
        FFPROBE_BIN, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    info = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    streams = info.get("streams") or []
    v_st = next((s for s in streams if s.get("codec_type") == "video"), None)
    if v_st is None:
        raise RuntimeError(f"找不到視訊串流：{path}")
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    raw_dur = v_st.get("duration") or (info.get("format") or {}).get("duration")
    if raw_dur is None:
        raise RuntimeError(f"無法讀取影片長度：{path}")
    return float(raw_dur), has_audio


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


def probe_interlace_mode(path: Path) -> str:
    """以 ffprobe 探測視訊串流 field_order，並依 (resolved_path, mtime_ns, size) 記憶體快取結果。"""
    resolved = path.resolve()
    try:
        st = resolved.stat()
        cache_key = (str(resolved), int(st.st_mtime_ns), int(st.st_size))
    except OSError:
        cache_key = (str(resolved), 0, 0)

    with _INTERLACE_CACHE_GUARD:
        cached = _INTERLACE_MODE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    cmd = [
        FFPROBE_BIN, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=field_order",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(resolved),
    ]
    try:
        raw = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip().lower()
        mode = raw.splitlines()[0].strip() if raw else "unknown"
    except Exception:
        mode = "unknown"

    if cache_key[1] != 0 or cache_key[2] != 0:
        with _INTERLACE_CACHE_GUARD:
            _INTERLACE_MODE_CACHE[cache_key] = mode
    return mode


def should_deinterlace(path: Path, deinterlace: str = "auto") -> bool:
    """判定指定視訊是否需要前置 bwdif 去交錯。"""
    policy = str(deinterlace or "auto").strip().lower()
    if policy == "never":
        return False
    if policy == "always":
        return True
    return probe_interlace_mode(path) in INTERLACED_FIELD_ORDERS


def build_video_seek_args(src_path: Path, start: float, src_dur: float, need_deinterlace: bool = False) -> List[str]:
    """建構視訊定位參數；.MTS/.m2ts 或啟用 bwdif 且 start>0 時改採 0.5s 兩段式混合定位防首幀殘格。"""
    eff_start = max(0.0, float(start))
    is_ts = src_path.suffix.lower() in {".mts", ".m2ts"}
    if eff_start > 0.0 and (is_ts or need_deinterlace):
        pre_ss = max(0.0, eff_start - 0.5)
        post_ss = eff_start - pre_ss
        return ["-ss", f"{pre_ss:.3f}", "-i", str(src_path), "-ss", f"{post_ss:.3f}", "-t", f"{src_dur:.3f}"]
    return ["-ss", f"{eff_start:.3f}", "-t", f"{src_dur:.3f}", "-i", str(src_path)]


def build_clip_cache_key(
    item: dict,
    target_w: int = TARGET_WIDTH,
    target_h: int = TARGET_HEIGHT,
    target_fps: int = TARGET_FPS,
    lut_path: Optional[Path] = None,
    need_deinterlace: bool = False,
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
    if Path(item["file"]).suffix.lower() in IMAGE_SUFFIXES:
        key_dict["still_mode"] = "subpixel_v2"
    if bool(item.get("stabilize", False)):
        key_dict["stab"] = True
    if abs(float(item.get("speed", 1.0)) - 1.0) > 1e-4:
        key_dict["spd"] = round(float(item["speed"]), 4)
    if need_deinterlace:
        key_dict["deint"] = True
    if is_photo_motion_active(item):
        plan = item.get("_resolved_plan")
        resolved_motion = item.get("_resolved_motion") or (plan.motion if plan is not None else item.get("motion"))
        resolved_amt = item.get("_resolved_motion_amount")
        if resolved_amt is None and plan is not None:
            resolved_amt = plan.amount
        if resolved_amt is None:
            resolved_amt = item.get("motion_amount")
        resolved_union = item.get("_resolved_safe_union")
        if resolved_union is None and plan is not None:
            resolved_union = plan.safe_union_norm
        vision_engine = item.get("_vision_engine") or (plan.vision_engine if plan is not None else "manual_only")
        raw_boxes = item.get("safe_boxes")
        norm_boxes = (
            [[round(float(v), 4) for v in b] for b in raw_boxes]
            if raw_boxes
            else None
        )
        mate_raw = item.get("_resolved_diptych_mate") or item.get("diptych_mate")
        mate_fp = None
        if mate_raw:
            mp = Path(str(mate_raw))
            try:
                mst = mp.stat()
                mate_fp = [str(mp.resolve()), int(mst.st_size), int(mst.st_mtime_ns)]
            except OSError:
                mate_fp = [str(mp), 0, 0]
        key_dict["pm"] = {
            "m": resolved_motion,
            "e": str(item.get("motion_ease") or "smoothstep"),
            "a": round(float(resolved_amt), 4) if resolved_amt is not None else None,
            "ps": bool(item.get("person_safe", False)),
            "sb": norm_boxes,
            "su": [round(float(v), 4) for v in resolved_union] if resolved_union is not None else None,
            "eng": vision_engine,
            "ct": item.get("card_theme") or (plan.card_theme if plan is not None else "alpine_slate"),
            "dm": mate_fp,
        }
    key_str = json.dumps(key_dict, sort_keys=True)
    h_key = hashlib.md5(key_str.encode("utf-8")).hexdigest()[:16]
    return key_dict, h_key


def build_clip_vf(
    item: dict,
    target_w: int = TARGET_WIDTH,
    target_h: int = TARGET_HEIGHT,
    target_fps: int = TARGET_FPS,
    lut_path: Optional[Path] = None,
    need_deinterlace: bool = False,
) -> str:
    """組裝單一分鏡之 FFmpeg 視訊預處理濾鏡鏈（含選用 bwdif 去交錯、HDR 轉換、選用 lut3d、曝光微調、縮放裁切與推鏡）。"""
    dur = float(item["dur"])
    vf_parts = []
    if need_deinterlace:
        vf_parts.append(BWDIF_FILTER)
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

    speed = float(item.get("speed", 1.0))
    if abs(speed - 1.0) > 1e-4:
        vf_parts.append(f"setpts=PTS/{speed:.4f}")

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


def _render_still_image_clip(
    src_path: Path,
    clip_out: Path,
    item: dict,
    target_w: int,
    target_h: int,
    target_fps: int,
    lut_path: Optional[Path],
) -> None:
    """使用浮點子像素仿射變換 (cv2.warpAffine) 算圖靜態照片 Ken Burns，完全消除整數像素階梯抖動。"""
    import cv2

    dur = float(item["dur"])
    base_s = float(item.get("base_scale", 1.0))
    crop_down = bool(item.get("crop_down", False))
    crop_up = bool(item.get("crop_up", False))
    crop_left = bool(item.get("crop_left", False))
    crop_right = bool(item.get("crop_right", False))
    pan_x = item.get("pan_x")
    pan_y = item.get("pan_y")

    if pan_x is not None:
        rx = max(0.0, min(1.0, (float(pan_x) + 1.0) / 2.0))
    elif crop_left:
        rx = 0.0
    elif crop_right:
        rx = 1.0
    else:
        rx = 0.5

    if pan_y is not None:
        ry = max(0.0, min(1.0, (float(pan_y) + 1.0) / 2.0))
    elif crop_up:
        ry = 0.0
    elif crop_down:
        ry = 1.0
    else:
        ry = 0.5

    with Image.open(src_path) as raw_im:
        img_rgb = np.asarray(ImageOps.exif_transpose(raw_im).convert("RGB"))

    src_h, src_w = img_rgb.shape[:2]
    # 若原圖大於輸出解析度 2.5 倍以上，預先以 INTER_AREA 降采樣保留 >2 倍超採樣餘裕，避免摩爾紋並加速運算
    max_ratio = max(src_w / float(target_w), src_h / float(target_h))
    if max_ratio > 2.5:
        scale_pre = 2.5 / max_ratio
        pre_w = max(target_w, int(round(src_w * scale_pre)))
        pre_h = max(target_h, int(round(src_h * scale_pre)))
        img_rgb = cv2.resize(img_rgb, (pre_w, pre_h), interpolation=cv2.INTER_AREA)
        src_h, src_w = img_rgb.shape[:2]

    cover_s = max(target_w / float(src_w), target_h / float(src_h))
    n_frames = max(1, int(round(dur * target_fps)))
    do_zoom = bool(item.get("zoom", False))

    vf_parts = []
    if lut_path is not None:
        vf_parts.append(f"lut3d=file='{escape_ffmpeg_filter_path(lut_path.resolve())}'")
    if item.get("exposure"):
        vf_parts.append(item["exposure"])
    vf_parts.append("setsar=1,format=yuv420p")
    vf_str = ",".join(vf_parts)

    cache_bv = _cache_video_bitrate(target_w, target_h)
    cmd = [
        FFMPEG_BIN, "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{target_w}x{target_h}", "-r", str(target_fps), "-i", "pipe:0",
        "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-map", "0:v:0", "-map", "1:a:0", "-vf", vf_str,
        *video_encoder_args(bitrate=cache_bv, preview=False),
        "-pix_fmt", "yuv420p", "-video_track_timescale", "60000",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "pcm_s16le", "-shortest", str(clip_out),
    ]
    with tempfile.TemporaryFile() as err_file:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err_file)
        assert proc.stdin is not None
        broken_pipe = False
        try:
            if not do_zoom:
                s = cover_s * base_s
                win_w = target_w / s
                win_h = target_h / s
                ox = (src_w - win_w) * rx
                oy = (src_h - win_h) * ry
                mat = np.array([[s, 0.0, -ox * s], [0.0, s, -oy * s]], dtype=np.float64)
                static_frame = np.ascontiguousarray(
                    cv2.warpAffine(
                        img_rgb, mat, (target_w, target_h),
                        flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE,
                    )
                )
                frame_view = memoryview(static_frame)
                for _ in range(n_frames):
                    proc.stdin.write(frame_view)
            else:
                denom = max(1, n_frames - 1)
                for i in range(n_frames):
                    prog = i / float(denom)
                    s = cover_s * (base_s + 0.035 * prog)
                    win_w = target_w / s
                    win_h = target_h / s
                    ox = (src_w - win_w) * rx
                    oy = (src_h - win_h) * ry
                    mat = np.array([[s, 0.0, -ox * s], [0.0, s, -oy * s]], dtype=np.float64)
                    frame = np.ascontiguousarray(
                        cv2.warpAffine(
                            img_rgb, mat, (target_w, target_h),
                            flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE,
                        )
                    )
                    proc.stdin.write(memoryview(frame))
        except BrokenPipeError:
            broken_pipe = True
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass
        rc = proc.wait()
        err_file.seek(0)
        stderr_bytes = err_file.read()
    if rc != 0 or broken_pipe:
        err_msg = stderr_bytes.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"靜態照片子像素 Ken Burns 算圖失敗 ({src_path.name}, rc={rc}): {err_msg}")


def _stabilize_video_clip(
    raw_clip: Path,
    clip_out: Path,
    target_w: int,
    target_h: int,
    target_fps: int,
) -> None:
    """使用 2-pass OpenCV 光流軌跡高斯平滑防手震（零黑邊 1.07x 裁切補償），並無損保留原音軌。"""
    import cv2

    cap = cv2.VideoCapture(str(raw_clip))
    if not cap.isOpened():
        raise RuntimeError(f"無法開啟防手震暫存影片：{raw_clip}")

    proxy_s = (640.0 / float(target_w)) if target_w > 640 else 1.0
    proxy_w = max(1, int(round(target_w * proxy_s)))
    proxy_h = max(1, int(round(target_h * proxy_s)))

    transforms = [(0.0, 0.0, 0.0)]
    prev_gray = None
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if proxy_s < 1.0:
                gray = cv2.resize(gray, (proxy_w, proxy_h), interpolation=cv2.INTER_AREA)

            if prev_gray is None:
                prev_gray = gray
                continue

            prev_pts = cv2.goodFeaturesToTrack(
                prev_gray, maxCorners=200, qualityLevel=0.01, minDistance=20, blockSize=3,
            )
            dx, dy, da = 0.0, 0.0, 0.0
            if prev_pts is not None and len(prev_pts) >= 12:
                curr_pts, status, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, prev_pts, None)
                if curr_pts is not None and status is not None:
                    mask = status.reshape(-1) == 1
                    p0 = prev_pts[mask]
                    p1 = curr_pts[mask]
                    if len(p0) >= 12:
                        mat, inliers = cv2.estimateAffinePartial2D(
                            p0, p1, method=cv2.RANSAC, ransacReprojThreshold=3.0,
                        )
                        if mat is not None and inliers is not None and int(inliers.sum()) >= 12:
                            dx = float(mat[0, 2]) / proxy_s
                            dy = float(mat[1, 2]) / proxy_s
                            da = float(np.arctan2(mat[1, 0], mat[0, 0]))
            transforms.append((dx, dy, da))
            prev_gray = gray
    finally:
        cap.release()

    n_frames = len(transforms)
    if n_frames <= 1:
        raise RuntimeError(f"防手震偵測幀數不足 ({n_frames})：{raw_clip}")

    tr_arr = np.asarray(transforms, dtype=np.float64)
    traj = np.cumsum(tr_arr, axis=0)
    sigma = max(8.0, float(target_fps) * 0.55)
    radius = int(round(sigma * 2.5))
    k_x = np.arange(-radius, radius + 1, dtype=np.float64)
    kernel = np.exp(-0.5 * (k_x / sigma) ** 2)
    kernel /= kernel.sum()

    smooth_traj = np.zeros_like(traj)
    pad_mode = "reflect" if n_frames > radius else "edge"
    for c in range(3):
        padded = np.pad(traj[:, c], (radius, radius), mode=pad_mode)
        smooth_traj[:, c] = np.convolve(padded, kernel, mode="valid")

    corr = smooth_traj - traj
    max_dx = 0.030 * float(target_w)
    max_dy = 0.030 * float(target_h)
    max_da = 0.015
    corr[:, 0] = np.clip(corr[:, 0], -max_dx, max_dx)
    corr[:, 1] = np.clip(corr[:, 1], -max_dy, max_dy)
    corr[:, 2] = np.clip(corr[:, 2], -max_da, max_da)

    border_zoom = 1.07
    cx, cy = float(target_w) / 2.0, float(target_h) / 2.0

    cache_bv = _cache_video_bitrate(target_w, target_h)
    cmd = [
        FFMPEG_BIN, "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{target_w}x{target_h}", "-r", str(target_fps), "-i", "pipe:0",
        "-i", str(raw_clip),
        "-map", "0:v:0", "-map", "1:a:0",
        *video_encoder_args(bitrate=cache_bv, preview=False),
        "-pix_fmt", "yuv420p", "-video_track_timescale", "60000",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "copy", "-shortest", str(clip_out),
    ]
    cap2 = cv2.VideoCapture(str(raw_clip))
    with tempfile.TemporaryFile() as err_file:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err_file)
        assert proc.stdin is not None
        broken_pipe = False
        try:
            idx = 0
            while True:
                ok, frame = cap2.read()
                if not ok:
                    break
                dx_c, dy_c, da_c = corr[min(idx, n_frames - 1)]
                cos_a = float(np.cos(da_c)) * border_zoom
                sin_a = float(np.sin(da_c)) * border_zoom
                tx = (1.0 - cos_a) * cx + sin_a * cy + float(dx_c)
                ty = -sin_a * cx + (1.0 - cos_a) * cy + float(dy_c)
                warp_m = np.array([[cos_a, -sin_a, tx], [sin_a, cos_a, ty]], dtype=np.float64)
                out_frame = np.ascontiguousarray(
                    cv2.warpAffine(
                        frame, warp_m, (target_w, target_h),
                        flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE,
                    )
                )
                proc.stdin.write(memoryview(out_frame))
                idx += 1
        except BrokenPipeError:
            broken_pipe = True
        finally:
            cap2.release()
            try:
                proc.stdin.close()
            except Exception:
                pass
        rc = proc.wait()
        err_file.seek(0)
        stderr_bytes = err_file.read()
    if rc != 0 or broken_pipe:
        err_msg = stderr_bytes.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"防手震影片算圖失敗 ({raw_clip.name}, rc={rc}): {err_msg}")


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

    src_path = Path(item["file"]) if Path(item["file"]).is_absolute() else (source_dir / item["file"])
    is_image = src_path.suffix.lower() in IMAGE_SUFFIXES

    eff_item = item
    if is_image and is_photo_motion_active(item) and item.get("_resolved_plan") is None:
        if src_path.is_file():
            eff_item = prepare_edition_photo_clips([item], source_dir, target_w=target_w, target_h=target_h)[0]

    need_deinterlace = False
    if not is_image and src_path.is_file():
        need_deinterlace = should_deinterlace(src_path, str(eff_item.get("deinterlace", "auto")))

    cache_dir.mkdir(parents=True, exist_ok=True)
    _, h_key = build_clip_cache_key(
        eff_item,
        target_w=target_w,
        target_h=target_h,
        target_fps=target_fps,
        lut_path=lut_path,
        need_deinterlace=need_deinterlace,
    )
    clip_out = cache_dir / f"clip_{h_key}.mov"
    with _acquire_cache_key_lock(str(clip_out.resolve())):
        if clip_out.exists() and clip_out.stat().st_size > 10000:
            try:
                actual_dur, _ = probe_stream_info(clip_out)
                return clip_out, actual_dur
            except Exception as exc:
                # 損毀或中斷寫入之快取殘檔自動清除重算
                print(
                    f"[警告] 快取片段損毀或無法讀取 ({clip_out.name})，將清除重算：{exc}",
                    file=sys.stderr,
                )
                clip_out.unlink(missing_ok=True)

        if not src_path.is_file():
            raise FileNotFoundError(f"找不到分鏡來源檔案：{src_path}")

        start = eff_item["start"]
        dur = eff_item["dur"]

        speed = float(eff_item.get("speed", 1.0))
        src_dur = (dur * speed) if abs(speed - 1.0) > 1e-4 else dur
        atempo_prefix = f"atempo={max(0.5, min(2.0, speed)):.4f}," if abs(speed - 1.0) > 1e-4 else ""

        vf_str = build_clip_vf(
            eff_item,
            target_w=target_w,
            target_h=target_h,
            target_fps=target_fps,
            lut_path=lut_path,
            need_deinterlace=need_deinterlace,
        )
        af_str = (
            f"{atempo_prefix}aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{dur:.3f},"
            f"afade=t=in:st=0:d=0.025,afade=t=out:st={max(0.0, dur - 0.025):.3f}:d=0.025"
        )

        tmp_tag = f"{os.getpid()}_{threading.get_ident()}"
        tmp_out = cache_dir / f".clip_{h_key}_{tmp_tag}.tmp.mov"
        prestab_out = (cache_dir / f".clip_{h_key}_{tmp_tag}_prestab.mov") if bool(eff_item.get("stabilize", False)) else None

        try:
            if is_image:
                resolved_plan = eff_item.get("_resolved_plan")
                if resolved_plan is not None:
                    stream_photo_motion_clip(
                        src_path=src_path,
                        clip_out=tmp_out,
                        item=eff_item,
                        plan=resolved_plan,
                        target_w=target_w,
                        target_h=target_h,
                        target_fps=target_fps,
                        lut_path=lut_path,
                        escape_filter_path_fn=escape_ffmpeg_filter_path,
                        video_encoder_args_fn=video_encoder_args,
                        cache_bitrate=_cache_video_bitrate(target_w, target_h),
                    )
                else:
                    _render_still_image_clip(
                        src_path=src_path,
                        clip_out=tmp_out,
                        item=eff_item,
                        target_w=target_w,
                        target_h=target_h,
                        target_fps=target_fps,
                        lut_path=lut_path,
                    )
            else:
                _, src_has_audio = probe_stream_info(src_path)
                seek_args = build_video_seek_args(src_path, float(start), float(src_dur), need_deinterlace=need_deinterlace)
                cmd = [FFMPEG_BIN, "-y", "-v", "error", *seek_args]
                if src_has_audio:
                    cmd += ["-map", "0:v:0", "-map", "0:a:0", "-vf", vf_str, "-af", af_str]
                else:
                    cmd += [
                        "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                        "-map", "0:v:0", "-map", "1:a:0", "-vf", vf_str,
                    ]

                render_target = prestab_out if prestab_out is not None else tmp_out
                cache_bv = _cache_video_bitrate(target_w, target_h)
                cmd += [
                    *video_encoder_args(bitrate=cache_bv, preview=False),
                    "-pix_fmt", "yuv420p", "-video_track_timescale", "60000",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "pcm_s16le", "-shortest", str(render_target),
                ]
                subprocess.run(cmd, check=True)
                if prestab_out is not None:
                    _stabilize_video_clip(
                        raw_clip=prestab_out,
                        clip_out=tmp_out,
                        target_w=target_w,
                        target_h=target_h,
                        target_fps=target_fps,
                    )

            actual_dur, _ = probe_stream_info(tmp_out)
            os.replace(tmp_out, clip_out)
            return clip_out, actual_dur
        finally:
            if prestab_out is not None and prestab_out.exists():
                prestab_out.unlink(missing_ok=True)
            if tmp_out.exists():
                tmp_out.unlink(missing_ok=True)
