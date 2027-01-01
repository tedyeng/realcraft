#!/usr/bin/env python3
"""
冰島縮時攝影虛擬腳架鎖定＋去閃爍處理 (tools/stabilize_iceland_timelapses.py)
使用 OpenCV ECC 子像素歐幾里得對齊（平移＋微旋轉校正），針對靜止建築／雕塑／山脊 ROI 鎖定畫面，
徹底消除海邊強風造成之腳架晃動，並套用 FFmpeg deflicker 去閃爍與輕微銳化。
"""

import math
import subprocess
from pathlib import Path

import cv2
import numpy as np

OUT_DIR = Path("tmp/stabilized_timelapses_iceland_aurora_2014")
OUT_DIR.mkdir(parents=True, exist_ok=True)

VIDEO_DIR = Path("/Volumes/video/Life/2014/冰島極光之旅")
TL_DIR = Path("/Volumes/video/Timelapse/2014")


def find_video(prefix: str) -> Path:
    for p in VIDEO_DIR.iterdir():
        if p.name.startswith(prefix):
            return p
    raise FileNotFoundError(prefix)


def build_mask_u8(h: int, w: int, rects):
    m = np.zeros((h, w), dtype=np.uint8)
    for x0, y0, x1, y1 in rects:
        m[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = 255
    return m


def sobel_norm(bgr: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)
    mx = float(np.percentile(mag, 99.5)) or 1.0
    return np.clip(mag / mx, 0.0, 1.0).astype(np.float32)


def measure_jitter(frames, mask_u8):
    h, w = frames[0].shape[:2]
    m_f = (mask_u8.astype(np.float32) / 255.0)
    hann = cv2.createHanningWindow((w, h), cv2.CV_32F)
    feats = [(sobel_norm(f) * m_f) * hann for f in frames]
    steps = []
    for i in range(1, len(feats)):
        (dx, dy), resp = cv2.phaseCorrelate(feats[i - 1], feats[i])
        if resp >= 0.06:
            steps.append(math.hypot(dx, dy))
    rms = math.sqrt(sum(s * s for s in steps) / max(len(steps), 1))
    mx = max(steps) if steps else 0.0
    return rms, mx


def stabilize_clip(src: Path, out_name: str, start_s: float, end_s: float, rects, deflicker_sz: int = 5):
    cap = cv2.VideoCapture(str(src))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    s_f = max(0, int(round(start_s * fps)))
    e_f = min(total, int(round(end_s * fps)))
    cap.set(cv2.CAP_PROP_POS_FRAMES, s_f)
    frames = []
    for _ in range(max(0, e_f - s_f)):
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
    cap.release()

    h, w = frames[0].shape[:2]
    out_w = w if w % 2 == 0 else w - 1
    out_h = h if h % 2 == 0 else h - 1
    mask_u8 = build_mask_u8(h, w, rects)

    b_rms, b_max = measure_jitter(frames, mask_u8)
    print(f"\n=== {out_name} ({src.name} {start_s:.1f}-{end_s:.1f}s, {len(frames)} frames) ===")
    print(f"  BEFORE jitter: RMS={b_rms:.3f}px, MAX={b_max:.3f}px")

    # ECC Euclidean lock to middle reference frame (using Sobel edge map for exposure invariance!)
    ref_idx = len(frames) // 2
    ref_edge = sobel_norm(frames[ref_idx])
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-4)

    warps = []
    prev_warp = np.eye(2, 3, dtype=np.float32)
    max_shift = 0.0
    fallback_cnt = 0

    # First pass forward from ref_idx, then backward from ref_idx so warm-start works even on drift
    warp_list = [None] * len(frames)
    warp_list[ref_idx] = np.eye(2, 3, dtype=np.float32)

    for order in (range(ref_idx + 1, len(frames)), range(ref_idx - 1, -1, -1)):
        prev_w = np.eye(2, 3, dtype=np.float32)
        for i in order:
            edge = sobel_norm(frames[i])
            wmat = prev_w.copy()
            try:
                cc, wmat = cv2.findTransformECC(
                    ref_edge, edge, wmat, cv2.MOTION_EUCLIDEAN, criteria, mask_u8, 3
                )
                tx, ty = float(wmat[0, 2]), float(wmat[1, 2])
                ang = abs(math.degrees(math.atan2(float(wmat[1, 0]), float(wmat[0, 0]))))
                if cc < 0.35 or abs(tx) > 48 or abs(ty) > 48 or ang > 3.5:
                    raise RuntimeError("outlier")
                prev_w = wmat
            except Exception:
                fallback_cnt += 1
                wmat = prev_w.copy()
            warp_list[i] = wmat
            max_shift = max(max_shift, abs(float(wmat[0, 2])), abs(float(wmat[1, 2])))

    # Compute safe symmetric crop margin (capped at 7%)
    m_x = min(int(math.ceil(max_shift)) + 8, int(w * 0.07))
    m_y = max(4, int(round(m_x * (h / w))))
    cx0, cx1 = m_x, w - m_x
    cy0, cy1 = m_y, h - m_y
    if (cx1 - cx0) % 2 == 1:
        cx1 -= 1
    if (cy1 - cy0) % 2 == 1:
        cy1 -= 1
    print(f"  ECC max shift={max_shift:.2f}px (fallbacks={fallback_cnt}), crop={m_x}x{m_y}px ({200*m_x/w:.1f}%)")

    stab_frames = []
    for fr, wmat in zip(frames, warp_list):
        warped = cv2.warpAffine(
            fr, wmat, (w, h),
            flags=cv2.INTER_CUBIC + cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_REPLICATE,
        )
        cropped = warped[cy0:cy1, cx0:cx1]
        resized = cv2.resize(cropped, (out_w, out_h), interpolation=cv2.INTER_CUBIC)
        stab_frames.append(resized)

    out_path = OUT_DIR / out_name
    vf = f"deflicker=mode=pm:size={deflicker_sz},unsharp=5:5:0.45:3:3:0.20"
    cmd = [
        "ffmpeg", "-y", "-nostdin", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{out_w}x{out_h}", "-pix_fmt", "bgr24", "-r", f"{fps:.6f}",
        "-i", "-",
        "-vf", vf,
        "-c:v", "libx264", "-crf", "14", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for sf in stab_frames:
        proc.stdin.write(sf.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg failed rc={rc}")

    # Measure AFTER jitter
    cap2 = cv2.VideoCapture(str(out_path))
    after = []
    while True:
        ok, fr2 = cap2.read()
        if not ok:
            break
        after.append(fr2)
    cap2.release()
    a_rms, a_max = measure_jitter(after, build_mask_u8(out_h, out_w, rects))
    print(f"  AFTER  jitter: RMS={a_rms:.3f}px, MAX={a_max:.3f}px -> saved {out_path}")


def main():
    # 1. Sun Voyager Sunrise Timelapse (Opening Hero: 8.5..18.3s -> covers 9.2..17.3s cleanly)
    stabilize_clip(
        TL_DIR / "SunVoyagerTimelapseSunrise.mov",
        "sun_voyager_sunrise_stable.mov",
        8.0, 18.3,
        rects=[
            (0.28, 0.44, 0.78, 0.94),  # Sun Voyager steel sculpture & granite pedestal
            (0.78, 0.58, 0.99, 0.75),  # Reykjavik building & coastline
        ],
        deflicker_sz=5,
    )
    # 2. Volcano Huts Aurora Timelapse (check & stabilize static wooden cabin + mountain ridge!)
    stabilize_clip(
        VIDEO_DIR / "NorthernLightVolcanoHuts.mov",
        "volcano_huts_aurora_stable.mov",
        6.0, 22.0,
        rects=[(0.02, 0.62, 0.98, 0.98)],  # foreground huts + mountain silhouette
        deflicker_sz=5,
    )
    # 3. Seydisfjordur Aurora Timelapse (check & stabilize village lights + mountain ridge!)
    stabilize_clip(
        find_video("NorthernLightSeydis"),
        "seydisfjordur_aurora_stable.mov",
        6.0, 24.0,
        rects=[(0.02, 0.72, 0.98, 0.98)],  # village buildings, lights & dark mountain base
        deflicker_sz=5,
    )


if __name__ == "__main__":
    main()
