#!/usr/bin/env python3
"""
4K 60fps 冰島環島軌跡地圖動畫生成器 (tools/render_iceland_ring_road_map.py)
依實際素材驗證後之 OSRM Route 1 真實環島道路座標，繪製深色北歐地形底圖、
極光翠綠發光動態路線、逐站浮現中英雙語地標、即時里程數與環島總結數據卡。
"""

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from reelcraft.gpx import (  # noqa: E402
    TILE_CACHE_DIR,
    alpha_blend_rgba,
    draw_tracked_text,
    fetch_tile,
    haversine_m,
    latlon_to_world_px,
    measure_tracked_text_simple,
)
from reelcraft.models import (  # noqa: E402
    FFMPEG_BIN,
    FONT_HELV,
    FONT_MINCHO,
    FONT_SANS_CJK,
    video_encoder_args,
)
from reelcraft.overlays import load_truetype_font  # noqa: E402

WIDTH = 3840
HEIGHT = 2160
FPS = 60
DRAW_SEC = 7.5
HOLD_SEC = 6.5
TOTAL_SEC = DRAW_SEC + HOLD_SEC  # 14.0s
FADE_IN_SEC = 0.6
FADE_OUT_SEC = 1.6
DRAW_FRAMES = int(round(DRAW_SEC * FPS))
TOTAL_FRAMES = int(round(TOTAL_SEC * FPS))

ROUTE_JSON = REPO_ROOT / "tmp" / "iceland_2014_verified_route.json"
OUT_MP4 = Path.home() / "Movies" / "iceland_ring_road_2014_map_outro.mp4"
PREVIEW_PNG = REPO_ROOT / "tmp" / "iceland_map_outro_preview.png"

# Aurora Emerald palette
ACCENT_RGB = (72, 232, 168)
ACCENT_SOFT = (168, 248, 214)
GLOW_OUTER_BGR = (145.0, 224.0, 62.0)
GLOW_INNER_BGR = (192.0, 248.0, 128.0)
GLOW_CORE_BGR = (238.0, 255.0, 224.0)
PREVIEW_LINE_BGR = (210.0, 238.0, 225.0)

# Curated bilingual landmarks placed neatly around Iceland with zero overlap
LANDMARKS = [
    # (zh_name, en_name, lat, lon, ox, oy, align, trigger_hint_frac)
    ("雷克雅維克", "REYKJAVÍK", 64.1466, -21.9266, -38, -50, "right", 0.00),
    ("藍湖", "BLUE LAGOON", 63.8804, -22.4495, -34, 24, "right", 0.14),
    ("黃金圈", "GOLDEN CIRCLE", 64.3271, -20.1199, 26, -48, "left", 0.08),
    ("索斯莫克", "ÞÓRSMÖRK", 63.6806, -19.5126, 26, -50, "left", 0.24),
    ("維克黑沙灘", "VÍK · REYNISFJARA", 63.4186, -19.0060, 0, 30, "center", 0.30),
    ("瓦特納冰川", "SKAFTAFELL", 64.0158, -16.9667, -28, -54, "right", 0.39),
    ("傑古沙龍冰河湖", "JÖKULSÁRLÓN", 64.0784, -16.2306, 30, 18, "left", 0.43),
    ("塞濟斯菲厄澤", "SEYÐISFJÖRÐUR", 65.2598, -14.0101, 28, -22, "left", 0.56),
    ("黛提瀑布", "DETTIFOSS", 65.8147, -16.3846, 26, -46, "left", 0.67),
    ("米湖地熱區", "LAKE MÝVATN", 65.6039, -16.9126, 0, 36, "center", 0.64),
    ("阿克雷里 · 眾神瀑布", "AKUREYRI · GOÐAFOSS", 65.6835, -18.0878, -42, -68, "right", 0.74),
]


def resample_route(coords_lonlat: List[List[float]], n_samples: int) -> Tuple[np.ndarray, float]:
    latlons = np.array([[c[1], c[0]] for c in coords_lonlat], dtype=np.float64)
    cum = np.zeros(len(latlons), dtype=np.float64)
    for i in range(1, len(latlons)):
        cum[i] = cum[i - 1] + haversine_m(latlons[i - 1, 0], latlons[i - 1, 1], latlons[i, 0], latlons[i, 1])
    total_m = float(cum[-1])
    targets = np.linspace(0.0, total_m, n_samples)
    lats = np.interp(targets, cum, latlons[:, 0])
    lons = np.interp(targets, cum, latlons[:, 1])
    return np.stack([lats, lons], axis=1), total_m / 1000.0


def build_iceland_dark_map(points_latlon: np.ndarray, zoom: int = 7):
    """Fetch Esri World Dark Gray + Hillshade blended 4K Nordic map centered with Iceland on the right."""
    tile_sz = 256
    # Bounding box covering all of Iceland cleanly (63.1..66.65 N, -24.6..-13.2 E)
    lat_min, lat_max = 63.10, 66.65
    lon_min, lon_max = -24.60, -13.20
    wx_min, wy_min = latlon_to_world_px(lat_max, lon_min, zoom, tile_sz)
    wx_max, wy_max = latlon_to_world_px(lat_min, lon_max, zoom, tile_sz)
    span_x = max(1.0, wx_max - wx_min)
    span_y = max(1.0, wy_max - wy_min)

    # Fit Iceland comfortably into right 63% of 4K canvas (x: 1320..3660, y: 180..1980)
    avail_w = 2260.0
    avail_h = 1720.0
    scale = min(avail_w / span_x, avail_h / span_y)

    route_cx = (wx_min + wx_max) * 0.5
    route_cy = (wy_min + wy_max) * 0.5
    dst_cx = 2510.0
    dst_cy = 1090.0

    wx0 = route_cx - dst_cx / scale
    wy0 = route_cy - dst_cy / scale
    wx1 = wx0 + WIDTH / scale
    wy1 = wy0 + HEIGHT / scale

    tx0 = int(math.floor(wx0 / tile_sz)) - 1
    tx1 = int(math.floor(wx1 / tile_sz)) + 1
    ty0 = int(math.floor(wy0 / tile_sz)) - 1
    ty1 = int(math.floor(wy1 / tile_sz)) + 1

    TILE_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def fetch_cropped(style: str) -> np.ndarray:
        mw = (tx1 - tx0 + 1) * tile_sz
        mh = (ty1 - ty0 + 1) * tile_sz
        mosaic = Image.new("RGB", (mw, mh), (12, 18, 26))
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                _, _, tile = fetch_tile((zoom, tx, ty, style))
                mosaic.paste(tile, ((tx - tx0) * tile_sz, (ty - ty0) * tile_sz))
        crop_box = (
            wx0 - tx0 * tile_sz,
            wy0 - ty0 * tile_sz,
            wx1 - tx0 * tile_sz,
            wy1 - ty0 * tile_sz,
        )
        cropped = mosaic.crop(crop_box).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        return np.array(cropped, dtype=np.float32)

    hs = fetch_cropped("esri_hillshade")
    tp = fetch_cropped("esri_topo")

    # Nordic dark slate ocean + illuminated volcanic relief landmass
    hs_lum = 0.299 * hs[:, :, 0] + 0.587 * hs[:, :, 1] + 0.114 * hs[:, :, 2]
    tp_lum = 0.299 * tp[:, :, 0] + 0.587 * tp[:, :, 1] + 0.114 * tp[:, :, 2]
    water_mask = np.clip((tp[:, :, 2] - tp[:, :, 0] - 6.0) / 24.0, 0.0, 1.0)
    hs_norm = np.clip((hs_lum - 110.0) / 120.0, 0.0, 1.0)
    topo_ink = np.clip((232.0 - tp_lum) / 65.0, 0.0, 1.0)

    land_val = 20.0 + 48.0 * hs_norm + 26.0 * topo_ink
    ocean_val = 11.0 + 8.0 * hs_norm

    out_rgb = np.empty_like(hs)
    land_r = land_val * 0.62
    land_g = land_val * 0.88 + 4.0
    land_b = land_val * 1.15 + 10.0

    oc_r = ocean_val * 0.50
    oc_g = ocean_val * 0.82 + 4.0
    oc_b = ocean_val * 1.38 + 14.0

    w = water_mask
    out_rgb[:, :, 0] = np.clip(land_r * (1.0 - w) + oc_r * w, 0, 255)
    out_rgb[:, :, 1] = np.clip(land_g * (1.0 - w) + oc_g * w, 0, 255)
    out_rgb[:, :, 2] = np.clip(land_b * (1.0 - w) + oc_b * w, 0, 255)

    # Soft vignette + left text panel darkening
    xx = np.arange(WIDTH, dtype=np.float32)[None, :]
    yy = np.arange(HEIGHT, dtype=np.float32)[:, None]
    nx = (xx - dst_cx) / (WIDTH * 0.68)
    ny = (yy - dst_cy) / (HEIGHT * 0.72)
    vignette = np.clip(1.0 - 0.34 * (nx ** 2 + ny ** 2), 0.44, 1.0)
    left_grad = np.clip((xx - 140.0) / 1380.0, 0.0, 1.0)
    left_mask = 0.22 + 0.78 * (left_grad ** 1.30)

    out_rgb = np.clip(out_rgb * (vignette * left_mask)[:, :, None], 0, 255).astype(np.uint8)
    bgr = cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR)

    def project(lat: float, lon: float) -> Tuple[float, float]:
        wx, wy = latlon_to_world_px(lat, lon, zoom, tile_sz)
        return (wx - wx0) * scale, (wy - wy0) * scale

    pts_xy = np.array([project(float(lat), float(lon)) for lat, lon in points_latlon], dtype=np.float32)
    return bgr, pts_xy, project


def make_landmark_layer(lm, project_fn, f_zh, f_en) -> Tuple[int, int, np.ndarray]:
    """Return tight bounding-box (x0, y0, rgba_crop) for 20x faster 4K compositing."""
    zh, en, lat, lon, ox, oy, align, _ = lm
    lx, ly = project_fn(lat, lon)
    im = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Glowing emerald pin
    d.ellipse([lx - 13, ly - 13, lx + 13, ly + 13], fill=(*ACCENT_RGB, 65), outline=(*ACCENT_SOFT, 210), width=2)
    d.ellipse([lx - 5, ly - 5, lx + 5, ly + 5], fill=(242, 255, 248, 255))

    # Shadow + crisp bilingual text
    tx, ty = lx + ox, ly + oy
    draw_tracked_text(d, zh, f_zh, 2, tx + 2, ty + 2, (4, 10, 16, 230), align=align)
    draw_tracked_text(d, zh, f_zh, 2, tx, ty, (244, 250, 255, 248), align=align)
    draw_tracked_text(d, en, f_en, 3, tx + 2, ty + 34, (4, 10, 16, 220), align=align)
    draw_tracked_text(d, en, f_en, 3, tx, ty + 32, (*ACCENT_SOFT, 215), align=align)
    bbox = im.getbbox()
    if not bbox:
        return 0, 0, np.zeros((1, 1, 4), dtype=np.uint8)
    x0, y0, x1, y1 = bbox
    return x0, y0, np.array(im.crop((x0, y0, x1, y1)))


def blend_roi(frame_bgr: np.ndarray, x0: int, y0: int, patch_rgba: np.ndarray, alpha_mul: float = 1.0) -> None:
    if alpha_mul <= 1e-4:
        return
    ph, pw = patch_rgba.shape[:2]
    roi = frame_bgr[y0:y0 + ph, x0:x0 + pw]
    frame_bgr[y0:y0 + ph, x0:x0 + pw] = alpha_blend_rgba(roi, patch_rgba, alpha_mul)


def render_counter_patch(dist_km: float, f_num, f_unit) -> np.ndarray:
    pw, ph = 980, 210
    im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    val_str = f"{int(round(dist_km)):,}"
    glow = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    draw_tracked_text(gd, val_str, f_num, 4, 8, 8, (*ACCENT_RGB, 125))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=10))
    im = Image.alpha_composite(im, glow)
    d = ImageDraw.Draw(im)
    vw = draw_tracked_text(d, val_str, f_num, 4, 8, 8, (242, 255, 248, 255))
    draw_tracked_text(d, "KM", f_unit, 6, 8 + vw + 26, 106, (*ACCENT_SOFT, 245))
    return np.array(im)


def main():
    data = json.loads(ROUTE_JSON.read_text(encoding="utf-8"))
    pts_latlon, dist_km = resample_route(data["coordinates"], DRAW_FRAMES)
    print(f"[Iceland Map] Resampled {len(pts_latlon)} pts, total = {dist_km:.1f} km")

    base_bgr, pts_xy, project_fn = build_iceland_dark_map(pts_latlon, zoom=7)

    # Faint full route preview
    preview_mask = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    pts_int = np.round(pts_xy).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(preview_mask, [pts_int], isClosed=False, color=255, thickness=4, lineType=cv2.LINE_AA)
    pv_a = (preview_mask.astype(np.float32) / 255.0) * 0.24
    pv_col = np.array(PREVIEW_LINE_BGR, dtype=np.float32)
    base_bgr = np.clip(base_bgr.astype(np.float32) * (1.0 - pv_a[:, :, None]) + pv_col * pv_a[:, :, None], 0, 255).astype(np.uint8)

    # Left panel static header
    lx0 = 190
    header_im = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    hd = ImageDraw.Draw(header_im)
    f_eye = load_truetype_font(FONT_HELV, 28, index=1)
    f_title = load_truetype_font(FONT_MINCHO, 84, index=1, text="冰島・環島極光軌跡")
    f_sub = load_truetype_font(FONT_HELV, 26, index=0)
    f_lbl_sm = load_truetype_font(FONT_HELV, 25, index=1)

    hd.rectangle([lx0, 340, lx0 + 7, 378], fill=(*ACCENT_RGB, 245))
    draw_tracked_text(hd, "ICELAND RING ROAD  ·  OCT 04–17, 2014", f_eye, 4, lx0 + 26, 343, (*ACCENT_SOFT, 240))
    draw_tracked_text(hd, "冰島・環島極光軌跡", f_title, 10, lx0, 412, (255, 255, 255, 252))
    draw_tracked_text(hd, "ROUTE 1  ·  REYKJAVÍK · SOUTH COAST · EASTFJORDS · NORTH", f_sub, 3, lx0 + 2, 534, (192, 212, 224, 215))
    draw_tracked_text(hd, "RING ROAD DISTANCE", f_lbl_sm, 6, lx0 + 2, 675, (158, 186, 198, 215))
    hd.rectangle([lx0, 955, lx0 + 920, 958], fill=(*ACCENT_RGB, 145))

    # Footer
    f_outro = load_truetype_font(FONT_HELV, 30, index=1)
    draw_tracked_text(hd, "ICELAND RING ROAD & AURORA  ·  OCTOBER 2014", f_outro, 10, WIDTH // 2, HEIGHT - 96, (230, 242, 248, 215), align="center")
    header_rgba = np.array(header_im)
    base_bgr = alpha_blend_rgba(base_bgr, header_rgba, 1.0)

    # Stats panel (fades in after route finishes drawing)
    stats_im = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stats_im)
    f_m_lbl = load_truetype_font(FONT_HELV, 25, index=1)
    f_m_val = load_truetype_font(FONT_HELV, 84, index=1)
    f_m_unit = load_truetype_font(FONT_HELV, 30, index=0)
    metrics = [
        ("DURATION", "14", "DAYS", lx0, 1025),
        ("HIGHWAY", "ROUTE 1", "LOOP", lx0 + 460, 1025),
        ("AURORA", "3", "NIGHTS", lx0, 1280),
        ("STOPS", "18+", "SITES", lx0 + 460, 1280),
    ]
    for lbl, val, unit, mx, my in metrics:
        draw_tracked_text(sd, lbl, f_m_lbl, 6, mx, my, (158, 186, 198, 220))
        vw = draw_tracked_text(sd, val, f_m_val, 3, mx, my + 42, (255, 255, 255, 250))
        draw_tracked_text(sd, unit, f_m_unit, 3, mx + vw + 16, my + 90, (*ACCENT_SOFT, 232))

    f_badge = load_truetype_font(FONT_HELV, 25, index=1)
    badge_txt = "ICELAND RING ROAD COMPLETED"
    btw = measure_tracked_text_simple(sd, badge_txt, f_badge, 5)
    bw = int(round(btw + 100))
    sd.rounded_rectangle([lx0, 1520, lx0 + bw, 1580], radius=30, fill=(*ACCENT_RGB, 42), outline=(*ACCENT_SOFT, 185), width=2)
    draw_tracked_text(sd, badge_txt, f_badge, 5, lx0 + bw // 2, 1534, (226, 255, 240, 248), align="center")
    sbbox = stats_im.getbbox()
    stats_x0, stats_y0, stats_x1, stats_y1 = sbbox
    stats_rgba = np.array(stats_im.crop(sbbox))

    # Pre-render each bilingual landmark layer with its exact arrival frame index
    f_lm_zh = load_truetype_font(FONT_SANS_CJK, 28, index=0)
    f_lm_en = load_truetype_font(FONT_HELV, 19, index=1)
    lm_layers = []
    for lm in LANDMARKS:
        _, _, lat, lon, _, _, _, hint_frac = lm
        # Find nearest route point to determine trigger frame (respecting chronological hint for Reykjavik)
        if hint_frac == 0.0:
            trig_f = 0
        else:
            dists = np.hypot(pts_latlon[:, 0] - lat, (pts_latlon[:, 1] - lon) * math.cos(math.radians(lat)))
            # Search within +/- 0.25 of hint_frac
            lo = max(0, int((hint_frac - 0.18) * DRAW_FRAMES))
            hi = min(DRAW_FRAMES - 1, int((hint_frac + 0.18) * DRAW_FRAMES))
            trig_f = lo + int(np.argmin(dists[lo:hi + 1]))
        lm_layers.append((trig_f, make_landmark_layer(lm, project_fn, f_lm_zh, f_lm_en)))

    f_num = load_truetype_font(FONT_HELV, 144, index=1)
    f_unit = load_truetype_font(FONT_HELV, 42, index=1)
    counter_x, counter_y = lx0 - 6, 725

    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
    enc = video_encoder_args(bitrate="32M", preview=False)
    cmd = [
        FFMPEG_BIN, "-y", "-nostdin",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-",
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-t", f"{TOTAL_SEC:.3f}",
        *enc,
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(OUT_MP4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    glow_outer_c = np.array(GLOW_OUTER_BGR, dtype=np.float32)
    glow_inner_c = np.array(GLOW_INNER_BGR, dtype=np.float32)
    glow_core_c = np.array(GLOW_CORE_BGR, dtype=np.float32)

    # Incremental trail mask for speed
    trail_mask = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    last_counter_km = -1
    counter_patch = None
    cached_full_trail_u8 = None

    for fi in range(TOTAL_FRAMES):
        if fi < DRAW_FRAMES:
            cur_idx = fi
            if fi > 0:
                p0 = (int(round(pts_xy[fi - 1, 0])), int(round(pts_xy[fi - 1, 1])))
                p1 = (int(round(pts_xy[fi, 0])), int(round(pts_xy[fi, 1])))
                cv2.line(trail_mask, p0, p1, 255, thickness=8, lineType=cv2.LINE_AA)
            cur_dist = dist_km * (fi / float(DRAW_FRAMES - 1))
            head_x, head_y = float(pts_xy[cur_idx, 0]), float(pts_xy[cur_idx, 1])

            small = cv2.resize(trail_mask, (WIDTH // 4, HEIGHT // 4), interpolation=cv2.INTER_AREA)
            g_out_s = cv2.GaussianBlur(small, (0, 0), sigmaX=7.5)
            g_in_s = cv2.GaussianBlur(small, (0, 0), sigmaX=2.8)
            g_out = cv2.resize(g_out_s, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
            g_in = cv2.resize(g_in_s, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
            g_core = (trail_mask.astype(np.float32) / 255.0)

            frame = base_bgr.astype(np.float32)
            frame += g_out[:, :, None] * glow_outer_c * 0.72
            frame += g_in[:, :, None] * glow_inner_c * 0.65
            frame = frame * (1.0 - g_core[:, :, None] * 0.88) + glow_core_c * (g_core[:, :, None] * 0.88)
            frame_u8 = np.clip(frame, 0, 255).astype(np.uint8)
            if fi == DRAW_FRAMES - 1:
                cached_full_trail_u8 = frame_u8.copy()
        else:
            cur_dist = dist_km
            head_x, head_y = float(pts_xy[-1, 0]), float(pts_xy[-1, 1])
            frame_u8 = cached_full_trail_u8.copy()

        # Pulsing head orb while drawing
        if fi < DRAW_FRAMES + 30:
            pulse = 1.0 + 0.16 * math.sin(fi * 0.25)
            orb_fade = 1.0 if fi < DRAW_FRAMES else max(0.0, 1.0 - (fi - DRAW_FRAMES) / 30.0)
            hx, hy = int(round(head_x)), int(round(head_y))
            ov = frame_u8.copy()
            cv2.circle(ov, (hx, hy), int(round(26 * pulse)), (145, 232, 72), -1, cv2.LINE_AA)
            cv2.circle(ov, (hx, hy), int(round(13 * pulse)), (215, 255, 235), -1, cv2.LINE_AA)
            cv2.circle(ov, (hx, hy), 7, (255, 255, 255), -1, cv2.LINE_AA)
            frame_u8 = cv2.addWeighted(ov, 0.85 * orb_fade, frame_u8, 1.0 - 0.85 * orb_fade, 0)

        # Progressive landmark overlays (tight ROI blending!)
        for trig_f, (lx0_lm, ly0_lm, lm_rgba) in lm_layers:
            if fi >= trig_f:
                a = min(1.0, (fi - trig_f) / 18.0)
                blend_roi(frame_u8, lx0_lm, ly0_lm, lm_rgba, a)

        # Live distance counter patch
        km_int = int(round(cur_dist))
        if km_int != last_counter_km:
            counter_patch = render_counter_patch(cur_dist, f_num, f_unit)
            last_counter_km = km_int
        blend_roi(frame_u8, counter_x, counter_y, counter_patch, 1.0)

        # Stats panel fade-in after draw completes (tight ROI!)
        if fi >= DRAW_FRAMES - 15:
            sa = min(1.0, (fi - (DRAW_FRAMES - 15)) / 36.0)
            blend_roi(frame_u8, stats_x0, stats_y0, stats_rgba, sa)

        # Fade in & fade out
        t_sec = fi / float(FPS)
        mult = 1.0
        if t_sec < FADE_IN_SEC:
            mult = min(mult, t_sec / FADE_IN_SEC)
        if t_sec > TOTAL_SEC - FADE_OUT_SEC:
            mult = min(mult, max(0.0, (TOTAL_SEC - t_sec) / FADE_OUT_SEC))
        if mult < 0.999:
            frame_u8 = np.clip(frame_u8.astype(np.float32) * mult, 0, 255).astype(np.uint8)

        if fi == DRAW_FRAMES + 45:
            cv2.imwrite(str(PREVIEW_PNG), cv2.resize(frame_u8, (1920, 1080), interpolation=cv2.INTER_AREA))

        proc.stdin.write(frame_u8.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg exited with code {rc}")
    print(f"[DONE] Saved 4K 60fps Iceland Ring Road Map Outro -> {OUT_MP4}")
    print(f"[PREVIEW] Saved preview frame -> {PREVIEW_PNG}")


if __name__ == "__main__":
    main()
