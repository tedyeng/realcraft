"""WCAG 2.1 pixel-level contrast & background uniformity auditor for ReelCraft overlays and parallax UI."""

from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image


def srgb_to_linear(channel: np.ndarray) -> np.ndarray:
    """Convert normalized sRGB channel values [0, 1] to linear-light RGB."""
    c = np.clip(np.asarray(channel, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def relative_luminance(rgb: np.ndarray) -> np.ndarray:
    """Compute WCAG 2.1 relative luminance from 0..255 sRGB array (shape `(..., 3)`)."""
    arr = np.asarray(rgb, dtype=np.float64)
    if arr.shape[-1] != 3:
        raise ValueError(f"Expected last dimension of rgb to be 3, got shape {arr.shape}")
    lin = srgb_to_linear(arr / 255.0)
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def contrast_ratio(l1: Union[float, np.ndarray], l2: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
    """Compute WCAG 2.1 contrast ratio `(max(L1, L2) + 0.05) / (min(L1, L2) + 0.05)`."""
    hi = np.maximum(l1, l2) + 0.05
    lo = np.minimum(l1, l2) + 0.05
    res = hi / lo
    if np.ndim(l1) == 0 and np.ndim(l2) == 0:
        return float(res)
    return res


def audit_region_contrast(
    image_rgb: np.ndarray,
    box: Tuple[int, int, int, int],
    text_rgb: Tuple[int, int, int],
    *,
    large_text: bool = False,
    min_median: Optional[float] = None,
    min_cell_min: Optional[float] = None,
    min_p15: Optional[float] = None,
    min_last_line: Optional[float] = None,
    max_bg_std: Optional[float] = None,
) -> Dict[str, object]:
    """Audit text contrast and background uniformity across a pixel bounding box.

    Checks median contrast, worst cell across a 3x2 grid (`cell_min`), 15th percentile
    (`p15`), bottom 22% line (`last_line`), and background relative luminance std (`bg_std`).
    """
    arr = np.asarray(image_rgb)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError(f"image_rgb must have shape (H, W, 3+), got {arr.shape}")

    img_h, img_w = arr.shape[:2]
    x0, y0, x1, y1 = [int(v) for v in box]
    cx0 = max(0, min(img_w, x0))
    cy0 = max(0, min(img_h, y0))
    cx1 = max(0, min(img_w, x1))
    cy1 = max(0, min(img_h, y1))
    if cx1 <= cx0 or cy1 <= cy0:
        raise ValueError(f"Empty or out-of-bounds contrast box {box} for image {img_w}x{img_h}")

    patch_rgb = arr[cy0:cy1, cx0:cx1, :3]
    l_bg = relative_luminance(patch_rgb)
    l_fg = float(relative_luminance(np.array(text_rgb[:3], dtype=np.float64)))
    ratios = np.asarray(contrast_ratio(l_bg, l_fg), dtype=np.float64)

    median_cr = float(np.median(ratios))
    p15_cr = float(np.percentile(ratios, 15))

    bh, bw = ratios.shape
    n_cols = min(3, bw)
    n_rows = min(2, bh)
    col_edges = np.linspace(0, bw, n_cols + 1, dtype=int)
    row_edges = np.linspace(0, bh, n_rows + 1, dtype=int)
    cell_medians: List[float] = []
    for ri in range(n_rows):
        for ci in range(n_cols):
            cell = ratios[row_edges[ri]:row_edges[ri + 1], col_edges[ci]:col_edges[ci + 1]]
            if cell.size > 0:
                cell_medians.append(float(np.median(cell)))
    cell_min_cr = min(cell_medians) if cell_medians else median_cr

    last_h = max(1, int(round(bh * 0.22)))
    last_line_cr = float(np.median(ratios[bh - last_h :, :]))
    bg_std = float(np.std(l_bg))

    t_median = (3.0 if large_text else 4.5) if min_median is None else float(min_median)
    t_cell_min = (2.8 if large_text else 4.0) if min_cell_min is None else float(min_cell_min)
    t_p15 = (2.6 if large_text else 3.8) if min_p15 is None else float(min_p15)
    t_last_line = (2.8 if large_text else 4.0) if min_last_line is None else float(min_last_line)
    t_bg_std = (0.24 if large_text else 0.20) if max_bg_std is None else float(max_bg_std)

    reasons: List[str] = []
    if median_cr < t_median:
        reasons.append(f"median {median_cr:.2f} < {t_median:.2f}")
    if cell_min_cr < t_cell_min:
        reasons.append(f"cell_min {cell_min_cr:.2f} < {t_cell_min:.2f}")
    if p15_cr < t_p15:
        reasons.append(f"p15 {p15_cr:.2f} < {t_p15:.2f}")
    if last_line_cr < t_last_line:
        reasons.append(f"last_line {last_line_cr:.2f} < {t_last_line:.2f}")
    if bg_std > t_bg_std:
        reasons.append(f"bg_std {bg_std:.3f} > {t_bg_std:.3f}")

    return {
        "passed": len(reasons) == 0,
        "median": round(median_cr, 3),
        "cell_min": round(cell_min_cr, 3),
        "p15": round(p15_cr, 3),
        "last_line": round(last_line_cr, 3),
        "bg_std": round(bg_std, 4),
        "box": (cx0, cy0, cx1, cy1),
        "reasons": reasons,
    }


def audit_image_boxes(image_path: Path, boxes: List[dict]) -> List[dict]:
    """Load an image file and audit a list of region specifications."""
    with Image.open(image_path) as im:
        rgb = np.asarray(im.convert("RGB"))

    results: List[dict] = []
    for item in boxes:
        res = audit_region_contrast(
            rgb,
            box=tuple(item["box"]),
            text_rgb=tuple(item["text_rgb"]),
            large_text=bool(item.get("large_text", False)),
            min_median=item.get("min_median"),
            min_cell_min=item.get("min_cell_min"),
            min_p15=item.get("min_p15"),
            min_last_line=item.get("min_last_line"),
            max_bg_std=item.get("max_bg_std"),
        )
        results.append({"label": item.get("label", "region"), **res})
    return results
