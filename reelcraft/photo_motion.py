"""Person-safe multi-vector still-image motion, Living Floating Card/Diptych renderer, and dual-engine detector."""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from reelcraft.media import IMAGE_SUFFIXES
from reelcraft.models import FFMPEG_BIN, REPO_ROOT

Window = Tuple[float, float, float, float]  # (x0, y0, x1, y1) in source pixel space
NormBox = Tuple[float, float, float, float]  # (x0, y0, x1, y1) normalized [0, 1], top-left origin

DEFAULT_CACHE_PATH = REPO_ROOT / "tmp" / "person_boxes_cache.json"
DEFAULT_LOCK_PATH = REPO_ROOT / "tmp" / "person_boxes_cache.lock"

MIN_VISION_CONFIDENCE = 0.45
MIN_BOX_SIZE_RATIO = 0.02  # Drop detections where BOTH bw < 2% and bh < 2%

TIER1_MOTIONS = ("push_in", "pull_out", "pan_lr", "pan_rl", "tilt_up", "tilt_down", "drift_diag")
ALL_MOTIONS = TIER1_MOTIONS + ("floating_card", "auto")

# Anatomical padding ratios relative to each detected box's OWN (bw, bh)
BODY_PAD_TOP = 0.10
BODY_PAD_BOTTOM = 0.05
BODY_PAD_SIDE = 0.06

# Face-only padding ratios when no overlapping body box exists (protects shoulders/neck/headwear)
FACE_ONLY_PAD_TOP = 0.25
FACE_ONLY_PAD_BOTTOM = 0.35
FACE_ONLY_PAD_SIDE = 0.18

# Tier 1 -> Tier 2 fallback thresholds relative to max full-bleed window
MAX_SAFE_WIDTH_RATIO = 0.94
MAX_SAFE_HEIGHT_RATIO = 0.92

CARD_THEMES: Dict[str, dict] = {
    "alpine_slate": {
        "tint": (22, 27, 34),
        "dark": (10, 13, 18),
        "sat_blend": 0.66,
        "dim": 0.46,
        "border": (244, 246, 248),
        "shadow_alpha": 135,
    },
    "warm_slate": {
        "tint": (26, 22, 20),
        "dark": (14, 12, 11),
        "sat_blend": 0.72,
        "dim": 0.46,
        "border": (246, 243, 236),
        "shadow_alpha": 130,
    },
    "snow_mist": {
        "tint": (30, 36, 44),
        "dark": (16, 20, 26),
        "sat_blend": 0.62,
        "dim": 0.50,
        "border": (248, 250, 252),
        "shadow_alpha": 120,
    },
}

_PROCESS_CACHE_LOCK = threading.Lock()


@dataclass(frozen=True)
class SafeBox:
    """歸一化保護框 (0..1)，原點位於 EXIF 校正後圖片左上角。"""

    x0: float
    y0: float
    x1: float
    y1: float

    def validated(self) -> "SafeBox":
        for name, val in (("x0", self.x0), ("y0", self.y0), ("x1", self.x1), ("y1", self.y1)):
            if not (0.0 <= float(val) <= 1.0):
                raise ValueError(f"safe_boxes 座標 {name}={val} 超出合法範圍 [0.0, 1.0]")
        if self.x0 >= self.x1 or self.y0 >= self.y1:
            raise ValueError(f"safe_boxes 座標無效 ({self.x0}, {self.y0}, {self.x1}, {self.y1})，必須滿足 x0 < x1 且 y0 < y1")
        return SafeBox(float(self.x0), float(self.y0), float(self.x1), float(self.y1))

    def clamped(self) -> "SafeBox":
        return SafeBox(
            max(0.0, min(1.0, float(self.x0))),
            max(0.0, min(1.0, float(self.y0))),
            max(0.0, min(1.0, float(self.x1))),
            max(0.0, min(1.0, float(self.y1))),
        )

    @property
    def width(self) -> float:
        return max(0.0, self.x1 - self.x0)

    @property
    def height(self) -> float:
        return max(0.0, self.y1 - self.y0)

    def as_tuple(self) -> NormBox:
        return (round(self.x0, 4), round(self.y0, 4), round(self.x1, 4), round(self.y1, 4))

    def overlaps(self, other: "SafeBox") -> bool:
        return not (self.x1 <= other.x0 or other.x1 <= self.x0 or self.y1 <= other.y0 or other.y1 <= self.y0)

    def to_px(self, src_w: int, src_h: int) -> Window:
        return (self.x0 * src_w, self.y0 * src_h, self.x1 * src_w, self.y1 * src_h)


@dataclass(frozen=True)
class DetectionBox:
    """單一偵測框（含類別與信心度）。"""

    box: SafeBox
    kind: str = "body"  # "body" | "face"
    confidence: float = 1.0


@dataclass(frozen=True)
class MotionPlan:
    """解析完成之單鏡運鏡與零裁切分流計畫。"""

    tier: str  # "tier1" | "tier2_card" | "tier2_diptych"
    motion: str  # concrete motion name
    ease: str
    amount: float
    src_w: int
    src_h: int
    target_w: int
    target_h: int
    w0: Window
    w1: Window
    safe_union_norm: Optional[NormBox]
    safe_union_px: Optional[Window]
    vision_engine: str
    card_theme: str = "alpine_slate"
    diptych_mate: Optional[str] = None
    reason: str = ""


def smoothstep(p: float) -> float:
    """標準三次 Hermite 緩動曲線，消除 Ken Burns 起停頓挫感。"""
    t = max(0.0, min(1.0, float(p)))
    return t * t * (3.0 - 2.0 * t)


def linear(p: float) -> float:
    return max(0.0, min(1.0, float(p)))


def eval_ease(p: float, ease: str = "smoothstep") -> float:
    if ease == "linear":
        return linear(p)
    return smoothstep(p)


def interpolate_window_bounds(w0: Window, w1: Window, tau: float) -> Window:
    """直接對原圖像素視窗邊界做線性插值（嚴禁插值縮放率 s），維持凸集合零裁切不變量。"""
    t = max(0.0, min(1.0, float(tau)))
    return (
        w0[0] + (w1[0] - w0[0]) * t,
        w0[1] + (w1[1] - w0[1]) * t,
        w0[2] + (w1[2] - w0[2]) * t,
        w0[3] + (w1[3] - w0[3]) * t,
    )


def window_contains(win: Window, box: Window, tol: float = 1e-3) -> bool:
    """驗證裁剪視窗 (wx0, wy0, wx1, wy1) 是否 100% 包覆保護框 (bx0, by0, bx1, by1)。"""
    wx0, wy0, wx1, wy1 = win
    bx0, by0, bx1, by1 = box
    return wx0 <= bx0 + tol and wy0 <= by0 + tol and wx1 >= bx1 - tol and wy1 >= by1 - tol


def is_photo_motion_active(item: dict) -> bool:
    return bool(
        item.get("motion") is not None
        or item.get("person_safe", False)
        or item.get("safe_boxes")
        or item.get("diptych_mate")
    )


def _normalize_manual_safe_boxes(raw_boxes: Optional[Sequence[Tuple[float, float, float, float]]]) -> List[SafeBox]:
    if not raw_boxes:
        return []
    out: List[SafeBox] = []
    for entry in raw_boxes:
        if len(entry) != 4:
            raise ValueError(f"safe_boxes 每項必須包含 4 個數值 (x0, y0, x1, y1)，收到：{entry!r}")
        out.append(SafeBox(float(entry[0]), float(entry[1]), float(entry[2]), float(entry[3])).validated())
    return out


def filter_detections(
    detections: Sequence[DetectionBox],
    min_confidence: float = MIN_VISION_CONFIDENCE,
    min_size_ratio: float = MIN_BOX_SIZE_RATIO,
) -> List[DetectionBox]:
    """濾除低信心度偵測框與遠景微小雜點（寬與高同時小於畫面 2%）。"""
    kept: List[DetectionBox] = []
    for det in detections:
        if det.confidence < min_confidence:
            continue
        bx = det.box.clamped()
        if bx.width <= 0.0 or bx.height <= 0.0:
            continue
        if bx.width < min_size_ratio and bx.height < min_size_ratio:
            continue
        kept.append(DetectionBox(box=bx, kind=det.kind, confidence=det.confidence))
    return kept


def pad_detection_box(det: DetectionBox, has_overlapping_body: bool = False) -> SafeBox:
    """依各偵測框自身寬高套用解剖學留白（純人臉框套用較大肩頸／頭頂保護）。"""
    b = det.box.clamped()
    bw, bh = b.width, b.height
    if det.kind == "face" and not has_overlapping_body:
        return SafeBox(
            b.x0 - bw * FACE_ONLY_PAD_SIDE,
            b.y0 - bh * FACE_ONLY_PAD_TOP,
            b.x1 + bw * FACE_ONLY_PAD_SIDE,
            b.y1 + bh * FACE_ONLY_PAD_BOTTOM,
        ).clamped()
    return SafeBox(
        b.x0 - bw * BODY_PAD_SIDE,
        b.y0 - bh * BODY_PAD_TOP,
        b.x1 + bw * BODY_PAD_SIDE,
        b.y1 + bh * BODY_PAD_BOTTOM,
    ).clamped()


def build_safe_union_box(
    detections: Sequence[DetectionBox],
    manual_safe_boxes: Optional[Sequence[Tuple[float, float, float, float]]] = None,
    min_confidence: float = MIN_VISION_CONFIDENCE,
    min_size_ratio: float = MIN_BOX_SIZE_RATIO,
) -> Optional[SafeBox]:
    """合併過濾後的自動偵測框（含 Box 相對留白）與手動 safe_boxes 為單一聯集保護框。"""
    manual = _normalize_manual_safe_boxes(manual_safe_boxes)
    filtered = filter_detections(detections, min_confidence=min_confidence, min_size_ratio=min_size_ratio)
    body_boxes = [d.box for d in filtered if d.kind == "body"]

    padded_all: List[SafeBox] = list(manual)
    for det in filtered:
        has_body = det.kind == "body" or any(det.box.overlaps(bb) for bb in body_boxes)
        padded_all.append(pad_detection_box(det, has_overlapping_body=has_body))

    if not padded_all:
        return None

    return SafeBox(
        min(b.x0 for b in padded_all),
        min(b.y0 for b in padded_all),
        max(b.x1 for b in padded_all),
        max(b.y1 for b in padded_all),
    ).clamped()


def _fit_window_containing_safe(
    win_w: float,
    win_h: float,
    cx: float,
    cy: float,
    safe_px: Optional[Window],
    src_w: int,
    src_h: int,
) -> Window:
    """在原圖範圍與 safe_px 包覆約束下，把指定寬高視窗夾限至合法位置。"""
    max_x0 = float(src_w) - win_w
    max_y0 = float(src_h) - win_h
    lo_x0, hi_x0 = 0.0, max(0.0, max_x0)
    lo_y0, hi_y0 = 0.0, max(0.0, max_y0)

    if safe_px is not None:
        bx0, by0, bx1, by1 = safe_px
        lo_x0 = max(lo_x0, bx1 - win_w)
        hi_x0 = min(hi_x0, bx0)
        lo_y0 = max(lo_y0, by1 - win_h)
        hi_y0 = min(hi_y0, by0)

    if lo_x0 > hi_x0:
        x0 = (lo_x0 + hi_x0) * 0.5
        x0 = max(0.0, min(max(0.0, max_x0), x0))
    else:
        x0 = max(lo_x0, min(hi_x0, cx - win_w * 0.5))

    if lo_y0 > hi_y0:
        y0 = (lo_y0 + hi_y0) * 0.5
        y0 = max(0.0, min(max(0.0, max_y0), y0))
    else:
        y0 = max(lo_y0, min(hi_y0, cy - win_h * 0.5))

    return (x0, y0, x0 + win_w, y0 + win_h)


def _max_full_bleed_dims(src_w: int, src_h: int, target_w: int, target_h: int) -> Tuple[float, float]:
    r = float(target_w) / float(target_h)
    w_max = min(float(src_w), float(src_h) * r)
    h_max = w_max / r
    return w_max, h_max


def choose_auto_motion(
    src_w: int,
    src_h: int,
    target_w: int,
    target_h: int,
    safe_box: Optional[SafeBox],
    clip_index: int = 0,
    prev_motion: Optional[str] = None,
) -> str:
    """依長寬比餘裕與前一鏡方向決定不重複的具體 Tier 1 運鏡向量。"""
    target_ar = float(target_w) / float(target_h)
    src_ar = float(src_w) / float(src_h)
    w_max, h_max = _max_full_bleed_dims(src_w, src_h, target_w, target_h)

    if safe_box is not None:
        safe_w = safe_box.width * src_w
        safe_h = safe_box.height * src_h
        avail_x = max(0.0, src_w - safe_w)
        avail_y = max(0.0, src_h - safe_h)
    else:
        avail_x = max(0.0, src_w - w_max * 0.90)
        avail_y = max(0.0, src_h - h_max * 0.90)

    candidates: List[str] = []
    # 4:3 photos inherently have ~25% extra vertical headroom -> prefer tilt reveals
    if src_ar < target_ar * 0.92 and avail_y >= src_h * 0.14:
        candidates.extend(["tilt_up", "tilt_down"])
    if avail_x >= src_w * 0.06:
        candidates.extend(["pan_lr", "pan_rl"])
    candidates.extend(["push_in", "pull_out", "drift_diag"])

    # Deduplicate preserving order and pick rotating avoiding prev_motion
    uniq: List[str] = []
    for m in candidates:
        if m not in uniq:
            uniq.append(m)

    start_idx = clip_index % len(uniq)
    for offset in range(len(uniq)):
        cand = uniq[(start_idx + offset) % len(uniq)]
        if cand != prev_motion:
            return cand
    return uniq[0]


def _capped_corridor_span(
    lo: float,
    hi: float,
    center_anchor: float,
    max_travel: float,
) -> Tuple[float, float]:
    """在安全走廊 [lo, hi] 內限制最大位移量並對齊主體錨點，確保 [a, b] ⊆ [lo, hi] 零裁切。"""
    if lo >= hi:
        mid = lo if lo == hi else (lo + hi) * 0.5
        return mid, mid
    span = min(hi - lo, max(0.0, max_travel))
    c = max(lo + span * 0.5, min(hi - span * 0.5, center_anchor))
    return c - span * 0.5, c + span * 0.5


def solve_safe_corridor_windows(
    src_w: int,
    src_h: int,
    target_w: int,
    target_h: int,
    safe_box: Optional[SafeBox] = None,
    motion: str = "auto",
    motion_ease: str = "smoothstep",
    motion_amount: Optional[float] = None,
    person_safe: bool = False,
    diptych_mate: Optional[str] = None,
    card_theme: Optional[str] = None,
    vision_engine: str = "manual_only",
    clip_index: int = 0,
    prev_motion: Optional[str] = None,
) -> MotionPlan:
    """求解 Tier 1 凸集合安全走廊視窗，或自動分流至 Tier 2 Living Floating Card / Diptych。"""
    eff_theme = card_theme if card_theme in CARD_THEMES else "alpine_slate"
    eff_ease = motion_ease if motion_ease in ("smoothstep", "linear") else "smoothstep"
    w_max, h_max = _max_full_bleed_dims(src_w, src_h, target_w, target_h)
    r = float(target_w) / float(target_h)

    safe_norm = safe_box.as_tuple() if safe_box is not None else None
    safe_px = safe_box.to_px(src_w, src_h) if safe_box is not None else None
    full_win = _fit_window_containing_safe(w_max, h_max, src_w * 0.5, src_h * 0.5, safe_px, src_w, src_h)

    # Check Tier 2 routing rules
    tier2_reason = ""
    if diptych_mate:
        tier2_reason = "diptych_mate"
    elif motion == "floating_card":
        tier2_reason = "explicit_floating_card"
    elif person_safe and src_w < src_h:
        tier2_reason = "portrait_person_safe"
    elif safe_px is not None:
        bw_px = safe_px[2] - safe_px[0]
        bh_px = safe_px[3] - safe_px[1]
        if bw_px > MAX_SAFE_WIDTH_RATIO * w_max:
            tier2_reason = f"safe_width_exceeds_{MAX_SAFE_WIDTH_RATIO:.2f}"
        elif bh_px > MAX_SAFE_HEIGHT_RATIO * h_max:
            tier2_reason = f"safe_height_exceeds_{MAX_SAFE_HEIGHT_RATIO:.2f}"

    if tier2_reason:
        tier = "tier2_diptych" if diptych_mate else "tier2_card"
        eff_amt = float(motion_amount) if motion_amount is not None else 0.018
        eff_amt = max(0.0, min(0.04, eff_amt))
        return MotionPlan(
            tier=tier,
            motion="diptych_card" if diptych_mate else "floating_card",
            ease=eff_ease,
            amount=round(eff_amt, 4),
            src_w=src_w,
            src_h=src_h,
            target_w=target_w,
            target_h=target_h,
            w0=(0.0, 0.0, float(src_w), float(src_h)),
            w1=(0.0, 0.0, float(src_w), float(src_h)),
            safe_union_norm=safe_norm,
            safe_union_px=safe_px,
            vision_engine=vision_engine,
            card_theme=eff_theme,
            diptych_mate=diptych_mate,
            reason=tier2_reason,
        )

    eff_motion = motion
    if eff_motion in (None, "auto"):
        eff_motion = choose_auto_motion(src_w, src_h, target_w, target_h, safe_box, clip_index=clip_index, prev_motion=prev_motion)
    elif eff_motion not in TIER1_MOTIONS:
        eff_motion = "push_in"

    eff_amt = float(motion_amount) if motion_amount is not None else 0.045
    eff_amt = max(0.0, min(0.14, eff_amt))

    # Minimum valid window scale preserving safe_px + aspect ratio r
    if safe_px is not None:
        bx0, by0, bx1, by1 = safe_px
        safe_cx = (bx0 + bx1) * 0.5
        safe_cy = (by0 + by1) * 0.5
        min_w_needed = max(bx1 - bx0, (by1 - by0) * r)
    else:
        safe_cx = src_w * 0.5
        safe_cy = src_h * 0.5
        min_w_needed = w_max * 0.50

    min_w_allowed = min(w_max, max(min_w_needed, w_max * 0.72))
    zoom_w = max(min_w_allowed, w_max / (1.0 + eff_amt))
    zoom_h = zoom_w / r

    if eff_motion == "push_in":
        w0 = full_win
        w1 = _fit_window_containing_safe(zoom_w, zoom_h, safe_cx, safe_cy, safe_px, src_w, src_h)
    elif eff_motion == "pull_out":
        w0 = _fit_window_containing_safe(zoom_w, zoom_h, safe_cx, safe_cy, safe_px, src_w, src_h)
        w1 = full_win
    elif eff_motion in ("pan_lr", "pan_rl"):
        # Slightly zoom in so horizontal travel room exists even on exact 16:9 photos
        pan_w = max(min_w_allowed, w_max / (1.0 + max(eff_amt, 0.05)))
        pan_h = pan_w / r
        lo_x0 = 0.0 if safe_px is None else max(0.0, safe_px[2] - pan_w)
        hi_x0 = max(0.0, src_w - pan_w) if safe_px is None else min(src_w - pan_w, safe_px[0])
        if lo_x0 > hi_x0:
            x_left = x_right = max(0.0, min(src_w - pan_w, (lo_x0 + hi_x0) * 0.5))
        else:
            x_left, x_right = _capped_corridor_span(lo_x0, hi_x0, safe_cx - pan_w * 0.5, eff_amt * src_w)
        cy = safe_cy
        wa = _fit_window_containing_safe(pan_w, pan_h, x_left + pan_w * 0.5, cy, safe_px, src_w, src_h)
        wb = _fit_window_containing_safe(pan_w, pan_h, x_right + pan_w * 0.5, cy, safe_px, src_w, src_h)
        w0, w1 = (wa, wb) if eff_motion == "pan_lr" else (wb, wa)
    elif eff_motion in ("tilt_up", "tilt_down"):
        # Leverage vertical headroom on 4:3 / 3:2 photos (or slight zoom on 16:9)
        tilt_w = w_max if (src_h - h_max) >= src_h * 0.05 else max(min_w_allowed, w_max / (1.0 + max(eff_amt, 0.045)))
        tilt_h = tilt_w / r
        lo_y0 = 0.0 if safe_px is None else max(0.0, safe_px[3] - tilt_h)
        hi_y0 = max(0.0, src_h - tilt_h) if safe_px is None else min(src_h - tilt_h, safe_px[1])
        if lo_y0 > hi_y0:
            y_top = y_bot = max(0.0, min(src_h - tilt_h, (lo_y0 + hi_y0) * 0.5))
        else:
            y_top, y_bot = _capped_corridor_span(lo_y0, hi_y0, safe_cy - tilt_h * 0.5, eff_amt * src_h)
        cx = safe_cx
        wa = _fit_window_containing_safe(tilt_w, tilt_h, cx, y_bot + tilt_h * 0.5, safe_px, src_w, src_h)
        wb = _fit_window_containing_safe(tilt_w, tilt_h, cx, y_top + tilt_h * 0.5, safe_px, src_w, src_h)
        w0, w1 = (wa, wb) if eff_motion == "tilt_up" else (wb, wa)
    else:  # drift_diag
        dw = max(min_w_allowed, w_max / (1.0 + max(eff_amt, 0.05)))
        dh = dw / r
        lo_x0 = 0.0 if safe_px is None else max(0.0, safe_px[2] - dw)
        hi_x0 = max(0.0, src_w - dw) if safe_px is None else min(src_w - dw, safe_px[0])
        lo_y0 = 0.0 if safe_px is None else max(0.0, safe_px[3] - dh)
        hi_y0 = max(0.0, src_h - dh) if safe_px is None else min(src_h - dh, safe_px[1])
        if lo_x0 > hi_x0:
            x_left = x_right = max(0.0, min(src_w - dw, (lo_x0 + hi_x0) * 0.5))
        else:
            x_left, x_right = _capped_corridor_span(lo_x0, hi_x0, safe_cx - dw * 0.5, eff_amt * 0.75 * src_w)
        if lo_y0 > hi_y0:
            y_top = y_bot = max(0.0, min(src_h - dh, (lo_y0 + hi_y0) * 0.5))
        else:
            y_top, y_bot = _capped_corridor_span(lo_y0, hi_y0, safe_cy - dh * 0.5, eff_amt * 0.75 * src_h)
        if clip_index % 2 == 0:
            w0 = (x_left, y_bot, x_left + dw, y_bot + dh)
            w1 = (x_right, y_top, x_right + dw, y_top + dh)
        else:
            w0 = (x_right, y_bot, x_right + dw, y_bot + dh)
            w1 = (x_left, y_top, x_left + dw, y_top + dh)

    # Final safety guard clamping strictly inside image bounds
    if safe_px is not None:
        w0 = _fit_window_containing_safe(w0[2] - w0[0], w0[3] - w0[1], (w0[0] + w0[2]) * 0.5, (w0[1] + w0[3]) * 0.5, safe_px, src_w, src_h)
        w1 = _fit_window_containing_safe(w1[2] - w1[0], w1[3] - w1[1], (w1[0] + w1[2]) * 0.5, (w1[1] + w1[3]) * 0.5, safe_px, src_w, src_h)

    return MotionPlan(
        tier="tier1",
        motion=eff_motion,
        ease=eff_ease,
        amount=round(eff_amt, 4),
        src_w=src_w,
        src_h=src_h,
        target_w=target_w,
        target_h=target_h,
        w0=w0,
        w1=w1,
        safe_union_norm=safe_norm,
        safe_union_px=safe_px,
        vision_engine=vision_engine,
        card_theme=eff_theme,
        diptych_mate=None,
        reason="full_bleed_safe_corridor",
    )


def verify_plan_zero_crop(plan: MotionPlan, samples: Sequence[float] = (0.0, 0.25, 0.5, 0.75, 1.0)) -> bool:
    """驗證 MotionPlan 於取樣時間點是否 100% 包覆 safe_union_px。"""
    if plan.tier != "tier1" or plan.safe_union_px is None:
        return True
    for p in samples:
        tau = eval_ease(p, plan.ease)
        win = interpolate_window_bounds(plan.w0, plan.w1, tau)
        if not window_contains(win, plan.safe_union_px, tol=1.5):
            return False
    return True


def _resolve_vision_engine() -> str:
    forced = os.environ.get("REELCRAFT_VISION_BACKEND", "auto").strip().lower()
    if forced == "opencv":
        return "opencv_fallback"
    if forced == "apple_vision":
        return "apple_vision" if (sys.platform == "darwin" and shutil.which("swift")) else "opencv_fallback"
    if sys.platform == "darwin" and shutil.which("swift"):
        return "apple_vision"
    return "opencv_fallback"


def _file_cache_key(path: Path, engine: str) -> str:
    st = path.stat()
    return f"{path.resolve()}|{st.st_size}|{st.st_mtime_ns}|{engine}"


@contextlib.contextmanager
def _locked_cache_file(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with _PROCESS_CACHE_LOCK:
        with open(lock_path, "a+", encoding="utf-8") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def _read_cache_json(cache_path: Path) -> Dict[str, List[dict]]:
    if not cache_path.is_file():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_cache_json_atomic(cache_path: Path, payload: Dict[str, List[dict]]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".person_boxes_", suffix=".tmp", dir=str(cache_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tf:
            json.dump(payload, tf, ensure_ascii=False, indent=2, sort_keys=True)
            tf.flush()
            os.fsync(tf.fileno())
        os.replace(tmp_name, cache_path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


_SWIFT_VISION_BATCH_SCRIPT = r"""
import Foundation
import Vision
import AppKit

struct DetOut: Codable {
    let kind: String
    let x0: Double
    let y0: Double
    let x1: Double
    let y1: Double
    let confidence: Double
}

let args = Array(CommandLine.arguments.dropFirst())
var output: [String: [DetOut]] = [:]

for path in args {
    var boxes: [DetOut] = []
    let url = URL(fileURLWithPath: path)
    let handler = VNImageRequestHandler(url: url, options: [:])
    let bodyReq = VNDetectHumanRectanglesRequest()
    bodyReq.upperBodyOnly = false
    let faceReq = VNDetectFaceRectanglesRequest()
    do {
        try handler.perform([bodyReq, faceReq])
        if let results = bodyReq.results {
            for obs in results {
                let bb = obs.boundingBox
                let x0 = Double(bb.origin.x)
                let y0 = Double(1.0 - bb.origin.y - bb.size.height)
                let x1 = Double(bb.origin.x + bb.size.width)
                let y1 = Double(1.0 - bb.origin.y)
                boxes.append(DetOut(kind: "body", x0: x0, y0: y0, x1: x1, y1: y1, confidence: Double(obs.confidence)))
            }
        }
        if let results = faceReq.results {
            for obs in results {
                let bb = obs.boundingBox
                let x0 = Double(bb.origin.x)
                let y0 = Double(1.0 - bb.origin.y - bb.size.height)
                let x1 = Double(bb.origin.x + bb.size.width)
                let y1 = Double(1.0 - bb.origin.y)
                boxes.append(DetOut(kind: "face", x0: x0, y0: y0, x1: x1, y1: y1, confidence: Double(obs.confidence)))
            }
        }
    } catch {
        // leave empty for this image
    }
    output[path] = boxes
}

let encoder = JSONEncoder()
if let data = try? encoder.encode(output), let s = String(data: data, encoding: .utf8) {
    print(s)
} else {
    print("{}")
}
"""


def _export_exif_proxy(img_path: Path, tmp_dir: Path, idx: int, max_edge: int = 1280) -> Path:
    """Export EXIF-transposed lightweight JPEG so Vision coordinates match Pillow 1:1."""
    out = tmp_dir / f"vproxy_{idx:04d}.jpg"
    with Image.open(img_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        if max(w, h) > max_edge:
            scale = max_edge / float(max(w, h))
            im = im.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.Resampling.BILINEAR)
        im.save(out, format="JPEG", quality=88)
    return out


def _detect_with_apple_vision_batch(paths: List[Path]) -> Dict[Path, List[DetectionBox]]:
    results: Dict[Path, List[DetectionBox]] = {p: [] for p in paths}
    if not paths:
        return results
    swift_bin = shutil.which("swift")
    if not swift_bin:
        return results

    with tempfile.TemporaryDirectory(prefix="rc_vision_") as td:
        tmp_dir = Path(td)
        script_path = tmp_dir / "detect.swift"
        script_path.write_text(_SWIFT_VISION_BATCH_SCRIPT, encoding="utf-8")

        proxy_to_orig: Dict[str, Path] = {}
        proxy_args: List[str] = []
        for idx, p in enumerate(paths):
            try:
                proxy = _export_exif_proxy(p, tmp_dir, idx)
                proxy_to_orig[str(proxy)] = p
                proxy_args.append(str(proxy))
            except Exception:
                continue

        if not proxy_args:
            return results

        # Batch in chunks of 40 so argv stays compact
        for i in range(0, len(proxy_args), 40):
            chunk = proxy_args[i : i + 40]
            proc = subprocess.run(
                [swift_bin, str(script_path), *chunk],
                capture_output=True,
                text=True,
                timeout=180,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                raise RuntimeError(f"Apple Vision 批次偵測失敗 (rc={proc.returncode}): {proc.stderr.strip()[:400]}")
            raw_map = json.loads(proc.stdout.strip())
            for proxy_str, det_list in raw_map.items():
                orig = proxy_to_orig.get(proxy_str)
                if orig is None:
                    continue
                boxes: List[DetectionBox] = []
                for d in det_list:
                    sb = SafeBox(float(d["x0"]), float(d["y0"]), float(d["x1"]), float(d["y1"])).clamped()
                    if sb.width > 0.0 and sb.height > 0.0:
                        boxes.append(DetectionBox(box=sb, kind=str(d.get("kind", "body")), confidence=float(d.get("confidence", 0.0))))
                results[orig] = boxes
    return results


def _detect_with_opencv_single(path: Path) -> List[DetectionBox]:
    with Image.open(path) as im:
        rgb = np.asarray(ImageOps.exif_transpose(im).convert("RGB"))
    h, w = rgb.shape[:2]
    max_edge = 1024.0
    scale = min(1.0, max_edge / float(max(w, h)))
    sw = max(1, int(round(w * scale)))
    sh = max(1, int(round(h * scale)))
    small = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA) if scale < 1.0 else rgb
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)

    boxes: List[DetectionBox] = []
    # Face cascades (frontal + profile)
    cascade_dir = Path(cv2.data.haarcascades)
    for cname in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
        cpath = cascade_dir / cname
        if not cpath.is_file():
            continue
        clf = cv2.CascadeClassifier(str(cpath))
        rects = clf.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(max(16, int(sw * 0.025)), max(16, int(sh * 0.025))))
        for (x, y, rw, rh) in rects:
            sb = SafeBox(x / sw, y / sh, (x + rw) / sw, (y + rh) / sh).clamped()
            boxes.append(DetectionBox(box=sb, kind="face", confidence=0.80))

    # Full-body HOG descriptor
    try:
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        rects, weights = hog.detectMultiScale(small, winStride=(8, 8), padding=(8, 8), scale=1.06)
        for (x, y, rw, rh), wt in zip(rects, weights):
            conf = float(wt)
            if conf >= 0.45:
                sb = SafeBox(x / sw, y / sh, (x + rw) / sw, (y + rh) / sh).clamped()
                boxes.append(DetectionBox(box=sb, kind="body", confidence=min(1.0, conf)))
    except Exception:
        pass
    return boxes


def detect_person_boxes_batch(
    paths: Sequence[Path],
    cache_path: Optional[Path] = None,
    lock_path: Optional[Path] = None,
    force_engine: Optional[str] = None,
) -> Tuple[Dict[str, List[DetectionBox]], str]:
    """批次偵測靜態照片內人體／人臉框（自動使用 JSON 原子快取與鎖保護）。回傳 (resolved_path_str -> detections, engine)。"""
    eff_cache = Path(cache_path) if cache_path is not None else DEFAULT_CACHE_PATH
    eff_lock = Path(lock_path) if lock_path is not None else (eff_cache.with_suffix(".lock") if cache_path is not None else DEFAULT_LOCK_PATH)
    engine = force_engine or _resolve_vision_engine()

    unique_paths: List[Path] = []
    seen = set()
    for p in paths:
        rp = Path(p).resolve()
        s = str(rp)
        if s not in seen and rp.is_file():
            seen.add(s)
            unique_paths.append(rp)

    if not unique_paths:
        return {}, engine

    out: Dict[str, List[DetectionBox]] = {}
    missing: List[Path] = []
    key_map: Dict[Path, str] = {}

    with _locked_cache_file(eff_lock):
        cache_data = _read_cache_json(eff_cache)
        for rp in unique_paths:
            ck = _file_cache_key(rp, engine)
            key_map[rp] = ck
            if ck in cache_data:
                out[str(rp)] = [
                    DetectionBox(
                        box=SafeBox(float(d["x0"]), float(d["y0"]), float(d["x1"]), float(d["y1"])).clamped(),
                        kind=str(d.get("kind", "body")),
                        confidence=float(d.get("confidence", 1.0)),
                    )
                    for d in cache_data[ck]
                ]
            else:
                missing.append(rp)

    if missing:
        detected: Dict[Path, List[DetectionBox]] = {}
        if engine == "apple_vision":
            try:
                detected = _detect_with_apple_vision_batch(missing)
            except Exception as exc:
                print(f"[警告] Apple Vision 批次偵測失敗，改用 OpenCV 備援：{exc}", file=sys.stderr)
                engine = "opencv_fallback"
                for rp in missing:
                    key_map[rp] = _file_cache_key(rp, engine)
                    detected[rp] = _detect_with_opencv_single(rp)
        else:
            for rp in missing:
                detected[rp] = _detect_with_opencv_single(rp)

        with _locked_cache_file(eff_lock):
            cache_data = _read_cache_json(eff_cache)
            for rp, dets in detected.items():
                ck = key_map[rp]
                cache_data[ck] = [
                    {
                        "kind": d.kind,
                        "x0": round(d.box.x0, 5),
                        "y0": round(d.box.y0, 5),
                        "x1": round(d.box.x1, 5),
                        "y1": round(d.box.y1, 5),
                        "confidence": round(d.confidence, 4),
                    }
                    for d in dets
                ]
                out[str(rp)] = dets
            _write_cache_json_atomic(eff_cache, cache_data)

    return out, engine


def _resolve_media_path(raw: str, source_dir: Path) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (source_dir / raw)


def _read_exif_transposed_size(path: Path) -> Tuple[int, int]:
    """Read EXIF-oriented (width, height) without decoding full pixel raster where possible."""
    with Image.open(path) as im:
        w, h = im.size
        orient = 1
        try:
            exif = im.getexif()
            if exif:
                orient = int(exif.get(274, 1) or 1)
        except Exception:
            orient = 1
    if orient in (5, 6, 7, 8):
        return h, w
    return w, h


def prepare_edition_photo_clips(
    clips: Sequence[dict],
    source_dir: Path,
    target_w: int = 3840,
    target_h: int = 2160,
    cache_path: Optional[Path] = None,
    force_engine: Optional[str] = None,
) -> List[dict]:
    """集中前處理：單次批次人物偵測，並依序解析所有 motion='auto' 為相鄰不重複具體向量（不原地突變 clips）。"""
    detect_targets: List[Path] = []
    for item in clips:
        if not is_photo_motion_active(item):
            continue
        src_path = _resolve_media_path(item["file"], source_dir)
        if src_path.suffix.lower() not in IMAGE_SUFFIXES or not src_path.is_file():
            continue
        # Only run automatic detector when person_safe=True and not a forced diptych
        if item.get("person_safe", False) and not item.get("diptych_mate"):
            detect_targets.append(src_path)

    det_map: Dict[str, List[DetectionBox]] = {}
    batch_engine = "manual_only"
    if detect_targets:
        det_map, batch_engine = detect_person_boxes_batch(
            detect_targets, cache_path=cache_path, force_engine=force_engine
        )

    prepared: List[dict] = []
    prev_motion: Optional[str] = None
    for idx, orig in enumerate(clips):
        item = dict(orig)  # shallow copy — never mutate ed.clips in place
        if not is_photo_motion_active(item):
            prepared.append(item)
            prev_motion = None
            continue

        src_path = _resolve_media_path(item["file"], source_dir)
        if src_path.suffix.lower() not in IMAGE_SUFFIXES or not src_path.is_file():
            prepared.append(item)
            prev_motion = None
            continue

        src_w, src_h = _read_exif_transposed_size(src_path)
        raw_mate = item.get("diptych_mate")
        resolved_mate: Optional[str] = None
        if raw_mate:
            mate_p = _resolve_media_path(str(raw_mate), source_dir)
            resolved_mate = str(mate_p.resolve()) if mate_p.exists() else str(mate_p)

        use_person_safe = bool(item.get("person_safe", False))
        dets = det_map.get(str(src_path.resolve()), []) if (use_person_safe and not resolved_mate) else []
        safe_box = build_safe_union_box(dets, manual_safe_boxes=item.get("safe_boxes"))
        if use_person_safe and not resolved_mate:
            eff_engine = batch_engine
        elif item.get("safe_boxes"):
            eff_engine = "manual_only"
        else:
            eff_engine = "disabled"

        req_motion = item.get("motion") or ("auto" if use_person_safe else ("diptych_card" if resolved_mate else "push_in"))
        plan = solve_safe_corridor_windows(
            src_w=src_w,
            src_h=src_h,
            target_w=target_w,
            target_h=target_h,
            safe_box=safe_box,
            motion=req_motion,
            motion_ease=str(item.get("motion_ease") or "smoothstep"),
            motion_amount=item.get("motion_amount"),
            person_safe=use_person_safe,
            diptych_mate=resolved_mate,
            card_theme=item.get("card_theme"),
            vision_engine=eff_engine,
            clip_index=idx,
            prev_motion=prev_motion,
        )

        item["_resolved_motion"] = plan.motion
        item["_resolved_tier"] = plan.tier
        item["_resolved_motion_amount"] = plan.amount
        item["_resolved_safe_union"] = plan.safe_union_norm
        item["_vision_engine"] = plan.vision_engine
        item["_resolved_diptych_mate"] = resolved_mate
        item["_resolved_plan"] = plan
        prev_motion = plan.motion if plan.tier == "tier1" else None
        prepared.append(item)

    return prepared


def _load_rgb_exif(path: Path) -> np.ndarray:
    with Image.open(path) as raw_im:
        return np.asarray(ImageOps.exif_transpose(raw_im).convert("RGB"))


def _build_slate_backdrop(ref_rgb: np.ndarray, target_w: int, target_h: int, theme_name: str) -> np.ndarray:
    """建立解析度無關之柔焦暗岩／暖棕／雪霧背景（略大於目標畫布供反向微幅漂移）。"""
    cfg = CARD_THEMES.get(theme_name, CARD_THEMES["alpine_slate"])
    scale = target_w / 3840.0
    overscan_w = max(target_w + 4, int(round(target_w * 1.08 / 2.0)) * 2)
    overscan_h = max(target_h + 4, int(round(target_h * 1.08 / 2.0)) * 2)
    ref_pil = Image.fromarray(ref_rgb)
    bg = ImageOps.fit(ref_pil, (overscan_w, overscan_h), method=Image.Resampling.LANCZOS)
    blur_r = max(12, int(round(64 * scale)))
    bg = bg.filter(ImageFilter.GaussianBlur(radius=blur_r))
    tint_im = Image.new("RGB", bg.size, cfg["tint"])
    bg = Image.blend(tint_im, bg, cfg["sat_blend"])
    dark_im = Image.new("RGB", bg.size, cfg["dark"])
    bg = Image.blend(dark_im, bg, cfg["dim"])
    return np.asarray(bg)


def _render_framed_photo_rgba(
    img_rgb: np.ndarray,
    slot_w: int,
    slot_h: int,
    scale_ratio: float,
    theme_name: str,
) -> np.ndarray:
    """將原圖 100% 完整（ImageOps.contain 零裁切）繪入含統一圓角、細邊框與柔和陰影之透明 RGBA 圖層。"""
    cfg = CARD_THEMES.get(theme_name, CARD_THEMES["alpine_slate"])
    border_px = max(2, int(round(6 * scale_ratio)))
    radius = max(5, int(round(18 * scale_ratio)))
    inner_radius = max(3, radius - border_px)
    sh_pad = max(12, int(round(36 * scale_ratio)))
    sh_off_x = max(1, int(round(4 * scale_ratio)))
    sh_off_y = max(3, int(round(10 * scale_ratio)))
    sh_blur = max(6, int(round(22 * scale_ratio)))

    inner_w = max(2, slot_w - 2 * border_px)
    inner_h = max(2, slot_h - 2 * border_px)
    fitted = ImageOps.contain(Image.fromarray(img_rgb), (inner_w, inner_h), method=Image.Resampling.LANCZOS)
    fw, fh = fitted.size

    layer_w = fw + 2 * border_px + 2 * sh_pad
    layer_h = fh + 2 * border_px + 2 * sh_pad
    layer = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))

    sh = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle(
        [
            sh_pad + sh_off_x,
            sh_pad + sh_off_y,
            sh_pad + fw + 2 * border_px - 1 + sh_off_x,
            sh_pad + fh + 2 * border_px - 1 + sh_off_y,
        ],
        radius=radius,
        fill=(0, 0, 0, cfg["shadow_alpha"]),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=sh_blur))
    layer.alpha_composite(sh)

    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle(
        [sh_pad, sh_pad, sh_pad + fw + 2 * border_px - 1, sh_pad + fh + 2 * border_px - 1],
        radius=radius,
        fill=cfg["border"] + (255,),
    )
    photo_mask = Image.new("L", (fw, fh), 0)
    ImageDraw.Draw(photo_mask).rounded_rectangle([0, 0, fw - 1, fh - 1], radius=inner_radius, fill=255)
    layer.paste(fitted.convert("RGBA"), (sh_pad + border_px, sh_pad + border_px), photo_mask)
    return np.asarray(layer)


def _composite_rgba_warped(
    dst_rgb: np.ndarray,
    card_rgba: np.ndarray,
    center_x: float,
    center_y: float,
    zoom_scale: float,
) -> np.ndarray:
    """以浮點子像素仿射變換將前景 RGBA 相紙層疊合至底層 RGB 畫布。"""
    th, tw = dst_rgb.shape[:2]
    ch, cw = card_rgba.shape[:2]
    tx = center_x - (cw * 0.5) * zoom_scale
    ty = center_y - (ch * 0.5) * zoom_scale
    mat = np.array([[zoom_scale, 0.0, tx], [0.0, zoom_scale, ty]], dtype=np.float64)
    warped = cv2.warpAffine(
        card_rgba,
        mat,
        (tw, th),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )
    alpha = warped[:, :, 3:4].astype(np.float32) * (1.0 / 255.0)
    fg = warped[:, :, :3].astype(np.float32)
    bg = dst_rgb.astype(np.float32)
    out = bg * (1.0 - alpha) + fg * alpha
    return np.clip(out, 0.0, 255.0).astype(np.uint8)


def render_photo_motion_frame(
    plan: MotionPlan,
    src_rgb: np.ndarray,
    progress: float,
    mate_rgb: Optional[np.ndarray] = None,
    _cached_layers: Optional[dict] = None,
) -> np.ndarray:
    """依進度 progress ∈ [0, 1] 算圖單一幀（支援 Tier 1 視窗邊界插值與 Tier 2 雙層懸浮畫框／雙拼）。"""
    tau = eval_ease(progress, plan.ease)
    tw, th = plan.target_w, plan.target_h

    if plan.tier == "tier1":
        win = interpolate_window_bounds(plan.w0, plan.w1, tau)
        win_w = max(1e-3, win[2] - win[0])
        win_h = max(1e-3, win[3] - win[1])
        sx = float(tw) / win_w
        sy = float(th) / win_h
        mat = np.array([[sx, 0.0, -win[0] * sx], [0.0, sy, -win[1] * sy]], dtype=np.float64)
        return np.ascontiguousarray(
            cv2.warpAffine(src_rgb, mat, (tw, th), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        )

    # Tier 2 Living Floating Card / Narrative Diptych
    layers = _cached_layers if _cached_layers is not None else _prepare_tier2_layers(plan, src_rgb, mate_rgb)
    bg_rgb = layers["bg"]
    bh, bw = bg_rgb.shape[:2]

    # Opposing slow drift on blurred backdrop: scale 1.00 -> 1.04 + subtle horizontal drift
    bg_cover = max(tw / float(bw), th / float(bh))
    bg_scale = bg_cover * (1.00 + 0.04 * tau)
    bg_win_w = tw / bg_scale
    bg_win_h = th / bg_scale
    drift_x = (0.35 + 0.30 * (1.0 - tau))  # gently drifts opposite direction
    ox = (bw - bg_win_w) * drift_x
    oy = (bh - bg_win_h) * 0.5
    bg_mat = np.array([[bg_scale, 0.0, -ox * bg_scale], [0.0, bg_scale, -oy * bg_scale]], dtype=np.float64)
    canvas = np.ascontiguousarray(
        cv2.warpAffine(bg_rgb, bg_mat, (tw, th), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    )

    if plan.tier == "tier2_diptych" and "card_r" in layers:
        s_ratio = tw / 3840.0
        shift_y = 14.0 * s_ratio
        # Slight differential breathing while keeping both cards 100% inside safe canvas margins
        fg_scale = 1.0 + plan.amount * tau
        canvas = _composite_rgba_warped(canvas, layers["card_l"], layers["cx_l"], layers["cy_l"] + shift_y * (0.5 - tau), fg_scale)
        canvas = _composite_rgba_warped(canvas, layers["card_r"], layers["cx_r"], layers["cy_r"] - shift_y * (0.5 - tau), fg_scale)
        return np.ascontiguousarray(canvas)

    fg_scale = 1.0 + plan.amount * tau
    return np.ascontiguousarray(_composite_rgba_warped(canvas, layers["card"], tw * 0.5, th * 0.5, fg_scale))


def _prepare_tier2_layers(plan: MotionPlan, src_rgb: np.ndarray, mate_rgb: Optional[np.ndarray]) -> dict:
    tw, th = plan.target_w, plan.target_h
    scale_ratio = tw / 3840.0
    bg_rgb = _build_slate_backdrop(src_rgb, tw, th, plan.card_theme)

    if plan.tier == "tier2_diptych" and mate_rgb is not None:
        mx = max(12, int(round(200 * scale_ratio)))
        my = max(10, int(round(125 * scale_ratio)))
        gap = max(8, int(round(104 * scale_ratio)))
        slot_w = max(8, (tw - 2 * mx - gap) // 2)
        slot_h = max(8, th - 2 * my)
        card_l = _render_framed_photo_rgba(src_rgb, slot_w, slot_h, scale_ratio, plan.card_theme)
        card_r = _render_framed_photo_rgba(mate_rgb, slot_w, slot_h, scale_ratio, plan.card_theme)
        return {
            "bg": bg_rgb,
            "card_l": card_l,
            "card_r": card_r,
            "cx_l": mx + slot_w * 0.5,
            "cy_l": my + slot_h * 0.5,
            "cx_r": mx + slot_w + gap + slot_w * 0.5,
            "cy_r": my + slot_h * 0.5,
        }

    mx = max(12, int(round(180 * scale_ratio)))
    my = max(10, int(round(115 * scale_ratio)))
    slot_w = max(8, tw - 2 * mx)
    slot_h = max(8, th - 2 * my)
    card = _render_framed_photo_rgba(src_rgb, slot_w, slot_h, scale_ratio, plan.card_theme)
    return {"bg": bg_rgb, "card": card}


def stream_photo_motion_clip(
    src_path: Path,
    clip_out: Path,
    item: dict,
    plan: MotionPlan,
    target_w: int,
    target_h: int,
    target_fps: int,
    lut_path: Optional[Path],
    escape_filter_path_fn,
    video_encoder_args_fn,
    cache_bitrate: str,
) -> None:
    """使用浮點子像素仿射變換將 MotionPlan 逐幀管線寫入 FFmpeg 編碼為快取片段。"""
    dur = float(item["dur"])
    n_frames = max(1, int(round(dur * target_fps)))
    src_rgb = _load_rgb_exif(src_path)

    # Pre-downsample extreme resolutions (>2.5x) for speed while preserving oversampling margin
    if plan.tier == "tier1":
        sh, sw = src_rgb.shape[:2]
        max_ratio = max(sw / float(target_w), sh / float(target_h))
        if max_ratio > 2.5:
            pre_s = 2.5 / max_ratio
            pre_w = max(target_w, int(round(sw * pre_s)))
            pre_h = max(target_h, int(round(sh * pre_s)))
            rx = pre_w / float(sw)
            ry = pre_h / float(sh)
            src_rgb = cv2.resize(src_rgb, (pre_w, pre_h), interpolation=cv2.INTER_AREA)
            plan = MotionPlan(
                **{
                    **plan.__dict__,
                    "src_w": pre_w,
                    "src_h": pre_h,
                    "w0": (plan.w0[0] * rx, plan.w0[1] * ry, plan.w0[2] * rx, plan.w0[3] * ry),
                    "w1": (plan.w1[0] * rx, plan.w1[1] * ry, plan.w1[2] * rx, plan.w1[3] * ry),
                    "safe_union_px": (
                        plan.safe_union_px[0] * rx,
                        plan.safe_union_px[1] * ry,
                        plan.safe_union_px[2] * rx,
                        plan.safe_union_px[3] * ry,
                    )
                    if plan.safe_union_px is not None
                    else None,
                }
            )

    mate_rgb = None
    if plan.tier == "tier2_diptych" and plan.diptych_mate:
        mp = Path(plan.diptych_mate)
        if mp.is_file():
            mate_rgb = _load_rgb_exif(mp)

    cached_layers = _prepare_tier2_layers(plan, src_rgb, mate_rgb) if plan.tier != "tier1" else None

    vf_parts = []
    if lut_path is not None:
        vf_parts.append(f"lut3d=file='{escape_filter_path_fn(lut_path.resolve())}'")
    if item.get("exposure"):
        vf_parts.append(item["exposure"])
    vf_parts.append("setsar=1,format=yuv420p")
    vf_str = ",".join(vf_parts)

    cmd = [
        FFMPEG_BIN, "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{target_w}x{target_h}", "-r", str(target_fps), "-i", "pipe:0",
        "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-map", "0:v:0", "-map", "1:a:0", "-vf", vf_str,
        *video_encoder_args_fn(bitrate=cache_bitrate, preview=False),
        "-pix_fmt", "yuv420p", "-video_track_timescale", "60000",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "pcm_s16le", "-shortest", str(clip_out),
    ]

    with tempfile.TemporaryFile() as err_file:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err_file)
        assert proc.stdin is not None
        broken_pipe = False
        try:
            denom = max(1, n_frames - 1)
            for i in range(n_frames):
                prog = i / float(denom)
                frame = render_photo_motion_frame(plan, src_rgb, prog, mate_rgb=mate_rgb, _cached_layers=cached_layers)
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
        raise RuntimeError(f"照片自適應運鏡算圖失敗 ({src_path.name}, tier={plan.tier}, rc={rc}): {err_msg}")
