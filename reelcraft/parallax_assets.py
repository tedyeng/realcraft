"""Reusable RAW photo development, chroma-key extraction, and wipe synthesis for 2.5D parallax layers."""

import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageEnhance

RAW_SUFFIXES = {".arw", ".dng", ".cr2", ".cr3", ".nef", ".raf", ".orf", ".rw2"}


def _save_image_by_suffix(im: Image.Image, out_path: Path, quality: int = 86) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = out_path.suffix.lower()
    if suffix == ".webp":
        im.save(out_path, format="WEBP", quality=quality, method=6)
    elif suffix in (".jpg", ".jpeg"):
        im.convert("RGB").save(out_path, format="JPEG", quality=quality, optimize=True)
    else:
        im.save(out_path, format="PNG")
    return out_path


def _resize_rgba_premultiplied(
    rgba: np.ndarray,
    target_w: int,
    target_h: int,
    bleed_rgb: Tuple[int, int, int],
) -> np.ndarray:
    h, w = rgba.shape[:2]
    if w == target_w and h == target_h:
        return rgba
    arr = rgba.astype(np.float32)
    alpha = arr[..., 3:4] / 255.0
    premul = np.concatenate([arr[..., :3] * alpha, arr[..., 3:4]], axis=-1)
    resized = cv2.resize(premul, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
    ra = resized[..., 3:4] / 255.0
    unpremul = np.where(
        ra > 0.01,
        resized[..., :3] / np.maximum(ra, 0.01),
        np.array(bleed_rgb, dtype=np.float32),
    )
    out = np.concatenate([np.clip(unpremul, 0.0, 255.0), np.clip(resized[..., 3:4], 0.0, 255.0)], axis=-1)
    return np.clip(out + 0.5, 0.0, 255.0).astype(np.uint8)


def develop_raw_plate(
    src_path: Path,
    out_path: Path,
    *,
    width: int = 3840,
    height: int = 2160,
    crop_y_ratio: float = 0.5,
    contrast: float = 1.06,
    saturation: float = 1.08,
    quality: int = 86,
) -> Path:
    """Develop a camera RAW (.ARW/.DNG/etc.) or raster photo into a tone-graded 16:9 parallax plate."""
    src_path = Path(src_path)
    if not src_path.exists():
        raise FileNotFoundError(f"找不到來源影像：{src_path}")

    crop_y_ratio = max(0.0, min(1.0, float(crop_y_ratio)))
    tmp_dir: Optional[tempfile.TemporaryDirectory] = None
    load_path = src_path

    try:
        if src_path.suffix.lower() in RAW_SUFFIXES:
            tmp_dir = tempfile.TemporaryDirectory(prefix="reelcraft_raw_")
            tmp_png = Path(tmp_dir.name) / f"{src_path.stem}.png"
            subprocess.run(
                ["sips", "-s", "format", "png", str(src_path), "--out", str(tmp_png)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            load_path = tmp_png

        with Image.open(load_path) as raw_im:
            im = raw_im.convert("RGB")
            sw, sh = im.size
            target_aspect = float(width) / float(height)
            src_aspect = float(sw) / float(sh)

            if src_aspect > target_aspect + 1e-4:
                new_w = int(round(sh * target_aspect))
                x0 = max(0, (sw - new_w) // 2)
                im = im.crop((x0, 0, x0 + new_w, sh))
            elif src_aspect < target_aspect - 1e-4:
                new_h = int(round(sw / target_aspect))
                max_y0 = max(0, sh - new_h)
                y0 = int(round(max_y0 * crop_y_ratio))
                im = im.crop((0, y0, sw, y0 + new_h))

            if contrast != 1.0:
                im = ImageEnhance.Contrast(im).enhance(contrast)
            if saturation != 1.0:
                im = ImageEnhance.Color(im).enhance(saturation)

            im = im.resize((width, height), Image.Resampling.LANCZOS)
            return _save_image_by_suffix(im, Path(out_path), quality=quality)
    finally:
        if tmp_dir is not None:
            tmp_dir.cleanup()


def chroma_key_magenta_to_rgba(
    rgb: np.ndarray,
    *,
    bleed_rgb: Tuple[int, int, int] = (14, 18, 16),
    low_excess: float = 4.0,
    high_excess: float = 170.0,
    erode_rim_px: int = 1,
    min_speck_area: Optional[int] = None,
) -> np.ndarray:
    """Convert an RGB image on a #FF00FF magenta backdrop into a clean despill-corrected RGBA array."""
    arr = np.asarray(rgb, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError(f"Expected RGB shape (H, W, 3+), got {arr.shape}")
    arr = arr[..., :3]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    h, w = r.shape

    x_left = min(2, w - 1)
    x_right = max(0, w - 3)
    y_top = min(2, h - 1)
    y_quarter = min(h // 4, h - 1)
    samples = np.array([
        arr[y_top, x_left],
        arr[y_top, w // 2],
        arr[y_top, x_right],
        arr[y_quarter, x_left],
        arr[y_quarter, x_right],
    ])
    m_s = np.minimum(samples[:, 0], samples[:, 2]) - samples[:, 1]
    valid = samples[m_s > 200]
    key = np.median(valid, axis=0) if len(valid) > 0 else np.array([255.0, 0.0, 255.0], dtype=np.float32)
    kr, kg, kb = float(key[0]), float(key[1]), float(key[2])
    key_scale = max(min(kr, kb) - kg, 235.0)

    m_excess = np.minimum(r, b) - g
    alpha = np.clip((high_excess - m_excess) / (high_excess - low_excess), 0.0, 1.0)
    alpha = np.where((alpha > 0.0) & (alpha < 1.0), np.power(alpha, 1.2), alpha)
    dist_key = np.sqrt((r - kr) ** 2 + (g - kg) ** 2 + (b - kb) ** 2)
    alpha = np.where((dist_key < 42.0) | (m_excess >= high_excess), 0.0, alpha)

    # Exact magenta despill + bounded unpremultiply to eliminate rose/pink rim and green spikes
    spill = np.maximum(0.0, m_excess)
    rc = r - spill
    gc = g
    bc = b - spill

    true_a = np.clip(1.0 - spill / key_scale, 0.24, 1.0)
    unmix = m_excess > 3.0
    fr = np.where(unmix, np.clip(rc / true_a, 0.0, 255.0), r)
    fg = np.where(unmix, np.clip(gc / true_a, 0.0, 255.0), g)
    fb = np.where(unmix, np.clip(bc / true_a, 0.0, 255.0), b)

    warm_edge = unmix & (fr > fg + 4.0)
    fb = np.where(warm_edge, np.clip(fb - (fr - fg) * 0.68, 0.0, 255.0), fb)

    if erode_rim_px > 0:
        fg_bin = (alpha > 0.04).astype(np.uint8)
        eroded = cv2.erode(fg_bin, np.ones((3, 3), np.uint8), iterations=int(erode_rim_px))
        rim = (fg_bin == 1) & (eroded == 0) & (m_excess > 10.0)
        fr = np.where(rim, fr * 0.88, fr)
        fg = np.where(rim, fg * 0.88, fg)
        fb = np.where(rim, fb * 0.82, fb)

    br, bg, bb = bleed_rgb
    zero = alpha <= 0.04
    alpha = np.where(zero, 0.0, alpha)
    fr = np.where(zero, float(br), fr)
    fg = np.where(zero, float(bg), fg)
    fb = np.where(zero, float(bb), fb)

    speck_thresh = max(16, (h * w) // 40000) if min_speck_area is None else int(min_speck_area)
    if speck_thresh > 0:
        bin_mask = (alpha > 0.04).astype(np.uint8)
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(bin_mask, connectivity=8)
        keep = np.zeros_like(bin_mask, dtype=bool)
        for lbl in range(1, num_labels):
            if stats[lbl, cv2.CC_STAT_AREA] >= speck_thresh:
                keep |= (labels == lbl)
        alpha = np.where(keep, alpha, 0.0)
        fr = np.where(keep, fr, float(br))
        fg = np.where(keep, fg, float(bg))
        fb = np.where(keep, fb, float(bb))

    rgba = np.stack([fr, fg, fb, alpha * 255.0], axis=-1)
    return np.clip(rgba + 0.5, 0.0, 255.0).astype(np.uint8)


def key_blue_sky_to_rgba(
    rgb: np.ndarray,
    *,
    sky_rgb: Optional[Tuple[float, float, float]] = None,
    bleed_rgb: Tuple[int, int, int] = (20, 18, 10),
    min_speck_area: int = 400,
) -> np.ndarray:
    """Extract sunlit autumn foliage cutouts photographed against a clear cobalt-blue sky."""
    arr = np.asarray(rgb, dtype=np.float32)[..., :3]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    b_excess = b - np.maximum(r, g)

    if sky_rgb is None:
        sky_pixels = arr[b_excess > 25.0]
        if len(sky_pixels) > 64:
            sampled = np.median(sky_pixels, axis=0)
            sr, sg, sb = float(sampled[0]), float(sampled[1]), float(sampled[2])
        else:
            sr, sg, sb = 78.0, 126.0, 178.0
    else:
        sr, sg, sb = float(sky_rgb[0]), float(sky_rgb[1]), float(sky_rgb[2])

    sky_dist = np.sqrt((r - sr) ** 2 + (g - sg) ** 2 + (b - sb) ** 2)
    sky_like = (b_excess >= 10.0) & (b > 95.0)
    alpha = np.where(sky_like, 0.0, 1.0)
    ramp = np.clip((10.0 - b_excess) / 18.0, 0.0, 1.0)
    alpha = np.where((b_excess > -8.0) & (b_excess < 10.0) & (b > 80.0), ramp, alpha)
    alpha = np.where(sky_dist < 44.0, 0.0, alpha)

    edge = (alpha > 0.0) & (alpha < 0.99)
    fb = np.where(edge & (r >= g * 0.9), np.minimum(b, g * 0.80), b)

    fg_bin = (alpha > 0.05).astype(np.uint8)
    eroded = cv2.erode(fg_bin, np.ones((5, 5), np.uint8), iterations=1)
    rim = (fg_bin == 1) & (eroded == 0)
    fr = np.where(rim, r * 0.92, r)
    fg = np.where(rim, g * 0.90, g)
    fb = np.where(rim, np.minimum(fb, fg * 0.72), fb)

    br, bg, bb = bleed_rgb
    zero = alpha <= 0.04
    alpha = np.where(zero, 0.0, alpha)
    fr = np.where(zero, float(br), fr)
    fg = np.where(zero, float(bg), fg)
    fb = np.where(zero, float(bb), fb)

    if min_speck_area > 0:
        bin_mask = (alpha > 0.04).astype(np.uint8)
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(bin_mask, connectivity=8)
        keep = np.zeros_like(bin_mask, dtype=bool)
        for lbl in range(1, num_labels):
            if stats[lbl, cv2.CC_STAT_AREA] >= min_speck_area:
                keep |= (labels == lbl)
        alpha = np.where(keep, alpha, 0.0)
        fr = np.where(keep, fr, float(br))
        fg = np.where(keep, fg, float(bg))
        fb = np.where(keep, fb, float(bb))

    rgba = np.stack([fr, fg, fb, alpha * 255.0], axis=-1)
    return np.clip(rgba + 0.5, 0.0, 255.0).astype(np.uint8)


def chroma_key_green_to_rgba(
    rgb: np.ndarray,
    *,
    bleed_rgb: Tuple[int, int, int] = (232, 212, 220),
    low_excess: float = 4.0,
    high_excess: float = 165.0,
    erode_rim_px: int = 1,
    min_speck_area: Optional[int] = None,
) -> np.ndarray:
    """Convert an RGB image on a #00FF00 chroma-green backdrop into a clean despill-corrected RGBA array.

    Ideal for pink/white cherry blossoms, drifting petals, and warm lanterns where magenta keying
    would otherwise despill sakura pinks toward grey-green.
    """
    arr = np.asarray(rgb, dtype=np.float32)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError(f"Expected RGB shape (H, W, 3+), got {arr.shape}")
    arr = arr[..., :3]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    h, w = r.shape

    x_left = min(2, w - 1)
    x_right = max(0, w - 3)
    y_top = min(2, h - 1)
    y_quarter = min(h // 4, h - 1)
    samples = np.array([
        arr[y_top, x_left],
        arr[y_top, w // 2],
        arr[y_top, x_right],
        arr[y_quarter, x_left],
        arr[y_quarter, x_right],
    ])
    g_s = samples[:, 1] - np.maximum(samples[:, 0], samples[:, 2])
    valid = samples[g_s > 160]
    key = np.median(valid, axis=0) if len(valid) > 0 else np.array([0.0, 255.0, 0.0], dtype=np.float32)
    kr, kg, kb = float(key[0]), float(key[1]), float(key[2])
    key_scale = max(kg - max(kr, kb), 200.0)

    g_excess = g - np.maximum(r, b)
    alpha = np.clip((high_excess - g_excess) / (high_excess - low_excess), 0.0, 1.0)
    alpha = np.where((alpha > 0.0) & (alpha < 1.0), np.power(alpha, 1.15), alpha)
    dist_key = np.sqrt((r - kr) ** 2 + (g - kg) ** 2 + (b - kb) ** 2)
    alpha = np.where((dist_key < 48.0) | (g_excess >= high_excess), 0.0, alpha)

    # Exact green despill + bounded unpremultiply to remove green halo around white/pink petals
    spill = np.maximum(0.0, g_excess)
    rc = r
    gc = g - spill
    bc = b

    true_a = np.clip(1.0 - spill / key_scale, 0.28, 1.0)
    unmix = g_excess > 3.0
    fr = np.where(unmix, np.clip(rc / true_a, 0.0, 255.0), r)
    fg = np.where(unmix, np.clip(gc / true_a, 0.0, 255.0), g)
    fb = np.where(unmix, np.clip(bc / true_a, 0.0, 255.0), b)

    if erode_rim_px > 0:
        fg_bin = (alpha > 0.04).astype(np.uint8)
        eroded = cv2.erode(fg_bin, np.ones((3, 3), np.uint8), iterations=int(erode_rim_px))
        rim = (fg_bin == 1) & (eroded == 0) & (g_excess > 8.0)
        fg = np.where(rim, np.minimum(fg, np.maximum(fr, fb) * 0.94), fg)

    br, bg, bb = bleed_rgb
    zero = alpha <= 0.04
    alpha = np.where(zero, 0.0, alpha)
    fr = np.where(zero, float(br), fr)
    fg = np.where(zero, float(bg), fg)
    fb = np.where(zero, float(bb), fb)

    speck_thresh = max(16, (h * w) // 40000) if min_speck_area is None else int(min_speck_area)
    if speck_thresh > 0:
        bin_mask = (alpha > 0.04).astype(np.uint8)
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(bin_mask, connectivity=8)
        keep = np.zeros_like(bin_mask, dtype=bool)
        for lbl in range(1, num_labels):
            if stats[lbl, cv2.CC_STAT_AREA] >= speck_thresh:
                keep |= (labels == lbl)
        alpha = np.where(keep, alpha, 0.0)
        fr = np.where(keep, fr, float(br))
        fg = np.where(keep, fg, float(bg))
        fb = np.where(keep, fb, float(bb))

    rgba = np.stack([fr, fg, fb, alpha * 255.0], axis=-1)
    return np.clip(rgba + 0.5, 0.0, 255.0).astype(np.uint8)


def chroma_key_file(
    src_path: Path,
    out_path: Path,
    *,
    mode: str = "magenta",
    width: int = 3840,
    height: int = 2160,
    bleed_rgb: Optional[Tuple[int, int, int]] = None,
    low_excess: float = 4.0,
    high_excess: float = 170.0,
    erode_rim_px: int = 1,
    quality: int = 86,
) -> Path:
    """Chroma-key an input image file (`magenta`, `green`, or `bluesky`) and save a sized RGBA layer."""
    src_path = Path(src_path)
    if not src_path.exists():
        raise FileNotFoundError(f"找不到來源圖層：{src_path}")

    with Image.open(src_path) as im:
        rgb = np.asarray(im.convert("RGB"))

    if mode == "magenta":
        eff_bleed = bleed_rgb or (14, 18, 16)
        rgba = chroma_key_magenta_to_rgba(
            rgb,
            bleed_rgb=eff_bleed,
            low_excess=low_excess,
            high_excess=high_excess,
            erode_rim_px=erode_rim_px,
        )
    elif mode == "green":
        eff_bleed = bleed_rgb or (232, 212, 220)
        rgba = chroma_key_green_to_rgba(
            rgb,
            bleed_rgb=eff_bleed,
            low_excess=low_excess,
            high_excess=min(high_excess, 165.0),
            erode_rim_px=erode_rim_px,
        )
    elif mode == "bluesky":
        eff_bleed = bleed_rgb or (20, 18, 10)
        rgba = key_blue_sky_to_rgba(rgb, bleed_rgb=eff_bleed)
    else:
        raise ValueError(f"不支援的去背模式：{mode}（僅支援 magenta / green / bluesky）")

    rgba = _resize_rgba_premultiplied(rgba, width, height, eff_bleed)
    return _save_image_by_suffix(Image.fromarray(rgba, mode="RGBA"), Path(out_path), quality=quality)


def build_horizontal_wipe_from_vertical(
    vertical_rgba: np.ndarray,
    *,
    width: int = 3840,
    height: int = 2160,
    band_height: int = 820,
    blend_px: int = 620,
) -> np.ndarray:
    """Synthesize a seamless full-width horizontal transition wipe from a vertical RGBA beam/post.

    Avoids symmetrical center mirroring and wrap-around border seams by stretching the
    rotated timber texture ~1.42x and cosine-crossfading a same-orientation shifted slice.
    """
    src = np.asarray(vertical_rgba, dtype=np.uint8)
    if src.ndim != 3 or src.shape[2] != 4:
        raise ValueError(f"Expected RGBA array of shape (H, W, 4), got {src.shape}")

    rot = np.rot90(src, k=1)  # vertical pillar -> horizontal strip
    rh, rw = rot.shape[:2]
    row_cov = np.mean(rot[..., 3] > 20, axis=1)
    active_rows = np.where(row_cov > 0.15)[0]
    if len(active_rows) > 0:
        y0 = max(0, int(active_rows[0]) - 20)
        y1 = min(rh, int(active_rows[-1]) + 21)
        band = rot[y0:y1]
    else:
        band = rot

    bh = min(height, max(8, int(band_height)))
    stretch_w = max(width + 16, int(round(width * 1.42)))

    # Premultiplied Lanczos resize to target horizontal beam height and stretched width
    band_f = band.astype(np.float32)
    alpha_f = band_f[..., 3:4] / 255.0
    premul = np.concatenate([band_f[..., :3] * alpha_f, band_f[..., 3:4]], axis=-1)
    stretched_pm = cv2.resize(premul, (stretch_w, bh), interpolation=cv2.INTER_LANCZOS4)
    ra = stretched_pm[..., 3:4] / 255.0
    stretched = np.concatenate(
        [
            np.where(ra > 0.01, np.clip(stretched_pm[..., :3] / np.maximum(ra, 0.01), 0.0, 255.0), 0.0),
            np.clip(stretched_pm[..., 3:4], 0.0, 255.0),
        ],
        axis=-1,
    )

    # Cosine crossfade across center overlap from same-orientation shifted slices (no mirroring)
    eff_blend = min(max(4, int(blend_px)), max(4, width // 4), stretch_w - width)
    left_crop = stretched[:, :width].copy()
    right_crop = stretched[:, stretch_w - width :].copy()

    cx0 = (width - eff_blend) // 2
    cx1 = cx0 + eff_blend
    t = np.linspace(0.0, np.pi, eff_blend, dtype=np.float32)
    w_right = (0.5 * (1.0 - np.cos(t)))[None, :, None]
    w_left = 1.0 - w_right

    blended = left_crop.copy()
    blended[:, cx0:] = right_crop[:, cx0:]
    blended[:, cx0:cx1] = left_crop[:, cx0:cx1] * w_left + right_crop[:, cx0:cx1] * w_right

    canvas = np.zeros((height, width, 4), dtype=np.uint8)
    cy = (height - bh) // 2
    canvas[cy : cy + bh, :] = np.clip(blended + 0.5, 0.0, 255.0).astype(np.uint8)
    return canvas


def generate_mobile_layer_variant(
    src_path: Path,
    dst_path: Path,
    *,
    width: int = 1600,
    height: int = 900,
    quality: int = 82,
) -> Path:
    """Downscale a 4K parallax layer WebP/PNG to a mobile-friendly 1600x900 variant."""
    src_path = Path(src_path)
    dst_path = Path(dst_path)
    if not src_path.is_file():
        raise FileNotFoundError(f"找不到來源圖層：{src_path}")

    with Image.open(src_path) as im:
        has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
        if has_alpha:
            rgba = np.asarray(im.convert("RGBA"))
            resized_rgba = _resize_rgba_premultiplied(rgba, width, height, bleed_rgb=(14, 18, 16))
            out_im = Image.fromarray(resized_rgba, mode="RGBA")
        else:
            rgb_im = im.convert("RGB")
            out_im = rgb_im.resize((width, height), Image.Resampling.LANCZOS)

    return _save_image_by_suffix(out_im, dst_path, quality=quality)
