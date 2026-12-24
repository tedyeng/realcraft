"""Shared media constants, frame sampling, and sharpness metrics for ReelCraft."""

import subprocess
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from reelcraft.models import FFMPEG_BIN

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".flac"}


def top_quartile_sharpness(gray_img: np.ndarray) -> float:
    """計算 4x4 網格前 25% 最高 Laplacian 變異數均值，對淺景深特寫（如甜點／人像）更準確。"""
    if gray_img is None or gray_img.size == 0:
        return 0.0
    h, w = gray_img.shape[:2]
    gh, gw = max(1, h // 4), max(1, w // 4)
    vals = []
    for r in range(4):
        for c in range(4):
            patch = gray_img[r * gh : (r + 1) * gh, c * gw : (c + 1) * gw]
            if patch.size > 0:
                vals.append(float(cv2.Laplacian(patch, cv2.CV_64F).var()))
    if not vals:
        return 0.0
    vals.sort(reverse=True)
    top_n = max(1, len(vals) // 4)
    return float(np.mean(vals[:top_n]))


def sample_gray_frame(video_path: Path, timestamp: float, scale_w: int = 360) -> Optional[np.ndarray]:
    """於指定秒數快速抽取單張灰階小圖供清晰度或相似度檢測。"""
    cmd = [
        FFMPEG_BIN, "-v", "error", "-ss", f"{max(0.0, timestamp):.3f}",
        "-i", str(video_path), "-vframes", "1",
        "-vf", f"scale={scale_w}:-2,format=gray",
        "-f", "image2pipe", "-vcodec", "png", "-",
    ]
    raw = subprocess.run(cmd, capture_output=True)
    if raw.returncode != 0 or not raw.stdout:
        return None
    arr = np.frombuffer(raw.stdout, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
