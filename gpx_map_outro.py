#!/usr/bin/env python3
"""
Garmin GPX 電影感 4K 60fps 跑步軌跡地圖動畫生成器 (gpx_map_outro.py)

功能：
  1. 解析 Garmin GPX 軌跡點（lat / lon / ele / time / hr / cad），以 Haversine 計算總距離、耗時、配速與平均心率，
     並正確轉換 UTC 時間為日本時間 JST (UTC+09:00)。
  2. 過濾停等點並平滑化後，依累計距離均勻重採樣為 270 個等距點（對應 60fps × 4.5s 等速流暢繪製）。
  3. 自動下載 CartoDB Dark Matter Retina (@2x) 高解析度深色圖磚（Zoom 16），拼接裁切為 3840x2160 (4K)
     並套用深藍灰紀錄片調色、暗角（Vignette）與 2.0:1 電影上下黑邊（各 120px）。
  4. 渲染 7.5 秒 60fps 發光軌跡動畫（0–4.5s 雙層外發光金橘軌跡＋呼吸白光領航點＋即時里程跳動；
     4.5–7.5s 閉合閃爍＋完整完跑數據卡與 NOVEMBER 2026 片尾落款；最後 1.5s 平滑黑場淡出），
     透過 Apple Silicon hevc_videotoolbox 輸出獨立 4K 檔案 imperial_palace_map_outro.mp4。

執行方式：
  .venv/bin/python gpx_map_outro.py
"""

import argparse
import concurrent.futures
import io
import math
import shutil
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FFMPEG_BIN = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"

WIDTH = 3840
HEIGHT = 2160
FPS = 60
BAR_H = 120  # 2.0:1 電影上下黑邊，與主片完全一致

DRAW_SEC = 4.5
HOLD_SEC = 3.0
TOTAL_SEC = DRAW_SEC + HOLD_SEC  # 7.5s
FADE_OUT_SEC = 1.5

DRAW_FRAMES = int(round(DRAW_SEC * FPS))    # 270 frames
TOTAL_FRAMES = int(round(TOTAL_SEC * FPS))  # 450 frames

FONT_MINCHO = "/System/Library/Fonts/ヒラギノ明朝 ProN.ttc"
FONT_SANS_CJK = "/System/Library/Fonts/Hiragino Sans GB.ttc"
FONT_HELV = "/System/Library/Fonts/HelveticaNeue.ttc"

DEFAULT_GPX = Path("/Users/tedyeng/Downloads/activity_24934274845.gpx")
DEFAULT_OUT = Path.home() / "Movies" / "imperial_palace_map_outro.mp4"
TILE_CACHE_DIR = Path(__file__).resolve().parent / ".clip_cache" / "map_tiles"


@dataclass
class RunSummary:
    dist_km: float
    elapsed_sec: float
    moving_sec: float
    pace_sec_per_km: float
    avg_hr: float
    start_jst: datetime
    points_resampled: np.ndarray  # shape (N, 2) -> (lat, lon)
    cum_dist_km: np.ndarray       # shape (N,) -> 0.0 .. dist_km


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def parse_and_resample_gpx(gpx_path: Path, n_samples: int = DRAW_FRAMES) -> RunSummary:
    tree = ET.parse(gpx_path)
    root = tree.getroot()
    ns = {
        "gpx": "http://www.topografix.com/GPX/1/1",
        "tpx": "http://www.garmin.com/xmlschemas/TrackPointExtension/v1",
    }

    raw_pts = []
    for tp in root.findall(".//gpx:trkpt", ns):
        lat = float(tp.attrib["lat"])
        lon = float(tp.attrib["lon"])
        ele_el = tp.find("gpx:ele", ns)
        time_el = tp.find("gpx:time", ns)
        hr_el = tp.find(".//tpx:hr", ns)
        cad_el = tp.find(".//tpx:cad", ns)
        t = datetime.fromisoformat(time_el.text.replace("Z", "+00:00")) if time_el is not None else None
        raw_pts.append({
            "lat": lat,
            "lon": lon,
            "ele": float(ele_el.text) if ele_el is not None else 0.0,
            "time": t,
            "hr": int(hr_el.text) if hr_el is not None else None,
            "cad": int(cad_el.text) if cad_el is not None else None,
        })

    if len(raw_pts) < 10:
        raise RuntimeError(f"GPX 軌跡點過少：{len(raw_pts)}")

    # 計算完整 Haversine 總距離與統計數據
    total_dist_m = 0.0
    moving_sec = 0.0
    for i in range(1, len(raw_pts)):
        d = haversine_m(raw_pts[i - 1]["lat"], raw_pts[i - 1]["lon"], raw_pts[i]["lat"], raw_pts[i]["lon"])
        total_dist_m += d
        dt = (raw_pts[i]["time"] - raw_pts[i - 1]["time"]).total_seconds()
        if raw_pts[i]["cad"] is None or raw_pts[i]["cad"] > 0:
            moving_sec += dt

    elapsed_sec = (raw_pts[-1]["time"] - raw_pts[0]["time"]).total_seconds()
    hrs = [p["hr"] for p in raw_pts if p["hr"] is not None]
    avg_hr = float(np.mean(hrs)) if hrs else 0.0
    dist_km = total_dist_m / 1000.0
    pace_sec_per_km = elapsed_sec / max(0.01, dist_km)
    jst = timezone(timedelta(hours=9))
    start_jst = raw_pts[0]["time"].astimezone(jst)

    # 過濾掉停等點（cad == 0 或移動距離 < 0.5m）以消除停頓與原地漂移
    filtered = [(raw_pts[0]["lat"], raw_pts[0]["lon"])]
    for p in raw_pts[1:]:
        if p["cad"] is not None and p["cad"] == 0:
            continue
        prev_lat, prev_lon = filtered[-1]
        if haversine_m(prev_lat, prev_lon, p["lat"], p["lon"]) >= 0.5:
            filtered.append((p["lat"], p["lon"]))

    # 若終點離起點極近（< 30m），順暢閉合回起點讓環線圓滿閉合
    if haversine_m(filtered[-1][0], filtered[-1][1], filtered[0][0], filtered[0][1]) < 30.0:
        filtered.append(filtered[0])

    coords = np.array(filtered, dtype=np.float64)

    # 輕度高斯平滑過濾 GPS 折線毛邊（保留首尾精準錨定半藏門）
    k_radius = 4
    kx = np.arange(-k_radius, k_radius + 1, dtype=np.float64)
    kernel = np.exp(-0.5 * (kx / 1.6) ** 2)
    kernel /= kernel.sum()
    padded = np.pad(coords, ((k_radius, k_radius), (0, 0)), mode="edge")
    smooth_lat = np.convolve(padded[:, 0], kernel, mode="valid")
    smooth_lon = np.convolve(padded[:, 1], kernel, mode="valid")
    smooth = np.stack([smooth_lat, smooth_lon], axis=1)
    smooth[0] = coords[0]
    smooth[-1] = coords[-1]

    # 依累計 Haversine 距離等距重採樣為 n_samples 個點（等速流暢繞圈）
    cum_m = np.zeros(len(smooth), dtype=np.float64)
    for i in range(1, len(smooth)):
        cum_m[i] = cum_m[i - 1] + haversine_m(smooth[i - 1, 0], smooth[i - 1, 1], smooth[i, 0], smooth[i, 1])

    target_m = np.linspace(0.0, cum_m[-1], n_samples)
    res_lat = np.interp(target_m, cum_m, smooth[:, 0])
    res_lon = np.interp(target_m, cum_m, smooth[:, 1])
    resampled = np.stack([res_lat, res_lon], axis=1)
    cum_dist_km = np.linspace(0.0, dist_km, n_samples)

    return RunSummary(
        dist_km=dist_km,
        elapsed_sec=elapsed_sec,
        moving_sec=moving_sec,
        pace_sec_per_km=pace_sec_per_km,
        avg_hr=avg_hr,
        start_jst=start_jst,
        points_resampled=resampled,
        cum_dist_km=cum_dist_km,
    )


def latlon_to_world_px(lat: float, lon: float, zoom: int, tile_size: int = 512) -> Tuple[float, float]:
    n = 2.0 ** zoom
    x = (lon + 180.0) / 360.0 * n * tile_size
    lat_rad = math.radians(lat)
    y = (1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi) / 2.0 * n * tile_size
    return x, y


def fetch_tile(args) -> Tuple[int, int, Image.Image]:
    z, tx, ty, style = args
    TILE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = TILE_CACHE_DIR / f"{style}_z{z}_{tx}_{ty}.png"
    if cache_file.exists() and cache_file.stat().st_size > 200:
        return tx, ty, Image.open(cache_file).convert("RGB")

    if style == "esri_dark_gray":
        # Esri World Dark Gray Base（免 API Key、無雜亂標籤、高解析度護城河與街道輪廓）
        url = f"https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{ty}/{tx}"
    else:
        sub = ["a", "b", "c", "d"][(tx + ty) % 4]
        url = f"https://{sub}.basemaps.cartocdn.com/{style}/{z}/{tx}/{ty}.png"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = resp.read()
    cache_file.write_bytes(data)
    return tx, ty, Image.open(io.BytesIO(data)).convert("RGB")


def build_4k_dark_map(
    points_latlon: np.ndarray,
    zoom: int = 16,
    style: str = "esri_dark_gray",
) -> Tuple[np.ndarray, np.ndarray, callable]:
    """
    下載 Esri World Dark Gray Base（Zoom 16）高解析度無標籤深色圖磚並拼貼裁切為 3840x2160 電影深藍灰底圖。
    皇居環線優雅置中於畫面中右側（cx=2470, cy=1080），左側保留潔淨數據排版區。
    回傳：(base_bgr_4k, points_xy_4k, project_fn)
    """
    tile_sz = 256
    w_pts = np.array([latlon_to_world_px(lat, lon, zoom, tile_sz) for lat, lon in points_latlon], dtype=np.float64)
    min_x, max_x = w_pts[:, 0].min(), w_pts[:, 0].max()
    min_y, max_y = w_pts[:, 1].min(), w_pts[:, 1].max()
    loop_w = max_x - min_x
    loop_h = max_y - min_y
    loop_cx = (min_x + max_x) / 2.0
    loop_cy = (min_y + max_y) / 2.0

    # 讓皇居環線高度佔安全可視區 (1920px) 約 70%（~1340px），寬度自然留白，視覺氣勢十足
    target_loop_h = 1340.0
    target_loop_w = 1900.0
    scale = min(target_loop_h / loop_h, target_loop_w / loop_w)

    # 將皇居環線中心鎖定於畫面中右側 (cx=2470, cy=1080)
    dst_cx = 2470.0
    dst_cy = HEIGHT / 2.0

    # 反推 3840x2160 畫布在世界像素空間中的範圍
    wx0 = loop_cx - dst_cx / scale
    wx1 = loop_cx + (WIDTH - dst_cx) / scale
    wy0 = loop_cy - dst_cy / scale
    wy1 = loop_cy + (HEIGHT - dst_cy) / scale

    tx0, tx1 = int(math.floor(wx0 / tile_sz)), int(math.floor(wx1 / tile_sz))
    ty0, ty1 = int(math.floor(wy0 / tile_sz)), int(math.floor(wy1 / tile_sz))

    jobs = [(zoom, tx, ty, style) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    print(f"[地圖底圖] 下載/載入 {style} Zoom {zoom} 圖磚：共 {len(jobs)} 塊...")

    mosaic = Image.new("RGB", ((tx1 - tx0 + 1) * tile_sz, (ty1 - ty0 + 1) * tile_sz), (24, 30, 42))
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for tx, ty, tile_im in ex.map(fetch_tile, jobs):
            mosaic.paste(tile_im, ((tx - tx0) * tile_sz, (ty - ty0) * tile_sz))

    # 精準裁切並縮放至 3840x2160
    crop_box = (
        wx0 - tx0 * tile_sz,
        wy0 - ty0 * tile_sz,
        wx1 - tx0 * tile_sz,
        wy1 - ty0 * tile_sz,
    )
    cropped = mosaic.crop(crop_box).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    rgb = np.array(cropped, dtype=np.float32)

    # 深藍灰紀錄片調色（針對 Esri Dark Gray 精準調校）：
    # 護城河深邃午夜藍黑、皇居與街區呈現沉穩深藍灰、主要道路與橋樑清透銀藍對比
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    # 拉開護城河 (~36) 與街區 (~70) 與道路 (~110) 的電影層次
    mapped = np.clip((lum - 30.0) * 1.15 + 14.0, 6.0, 145.0)
    out_rgb = np.empty_like(rgb)
    out_rgb[:, :, 0] = np.clip(mapped * 0.66, 0, 255)          # R 低飽和冷調
    out_rgb[:, :, 1] = np.clip(mapped * 0.84 + 3.0, 0, 255)    # G 中性偏冷
    out_rgb[:, :, 2] = np.clip(mapped * 1.18 + 10.0, 0, 255)   # B 沉穩深藍灰紀錄片感

    # 電影暗角（Vignette）＋ 左側文字區柔和漸層壓暗（無硬框，文字自然浮現）
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    nx = (xx - dst_cx) / (WIDTH * 0.62)
    ny = (yy - dst_cy) / (HEIGHT * 0.68)
    vignette = np.clip(1.0 - 0.36 * (nx ** 2 + ny ** 2), 0.42, 1.0)

    # 左側漸層壓暗（x=0..1580 平滑過渡到 1.0）
    left_grad = np.clip((xx - 160.0) / 1450.0, 0.0, 1.0)
    left_mask = 0.24 + 0.76 * (left_grad ** 1.25)

    combined_mask = (vignette * left_mask)[:, :, None]
    out_rgb = np.clip(out_rgb * combined_mask, 0, 255).astype(np.uint8)
    bgr = cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR)

    def project(lat: float, lon: float) -> Tuple[float, float]:
        wx, wy = latlon_to_world_px(lat, lon, zoom, tile_sz)
        return (wx - wx0) * scale, (wy - wy0) * scale

    pts_xy = np.array([project(lat, lon) for lat, lon in points_latlon], dtype=np.float32)
    return bgr, pts_xy, project


def draw_tracked_text(draw, text: str, font, tracking: int, x: float, y: float, fill, align: str = "left"):
    widths = [draw.textlength(ch, font=font) for ch in text]
    total_w = sum(widths) + tracking * max(0, len(widths) - 1)
    cur_x = x - total_w / 2.0 if align == "center" else (x - total_w if align == "right" else x)
    for ch, w in zip(text, widths):
        draw.text((cur_x, y), ch, font=font, fill=fill)
        cur_x += w + tracking
    return total_w


def alpha_blend_rgba(base_bgr: np.ndarray, overlay_rgba: np.ndarray, alpha_mul: float = 1.0) -> np.ndarray:
    if alpha_mul <= 1e-4:
        return base_bgr
    a = (overlay_rgba[:, :, 3].astype(np.float32) / 255.0) * alpha_mul
    ov_bgr = overlay_rgba[:, :, [2, 1, 0]].astype(np.float32)
    out = base_bgr.astype(np.float32) * (1.0 - a[:, :, None]) + ov_bgr * a[:, :, None]
    return np.clip(out, 0, 255).astype(np.uint8)


def build_static_overlays(summary: RunSummary, pts_xy: np.ndarray, project_fn):
    """
    預先以 Pillow 抗鋸齒繪製所有靜態/淡入圖層：
      1. base_annot_rgba: 完整微弱路線預覽 (20%)、START · 半藏門起點標記、地標微標、左側靜態標題
      2. stats_panel_rgba: 4.5s 完跑後淡入的 2x2 真實 Garmin 數據摘要（DISTANCE / TIME / AVG PACE / AVG HR）
      3. outro_bar_rgba: 4.5s 後淡入底部黑邊的 IMPERIAL PALACE 5K, TOKYO · NOVEMBER 2026 落款
    """
    # 1. 地圖微標 + 左側固定標題區
    base_annot = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(base_annot)

    # 起點標記：半藏門（位於環線最西側，標籤朝左上方延伸避免壓到路線）
    sx, sy = float(pts_xy[0, 0]), float(pts_xy[0, 1])
    d.ellipse([sx - 20, sy - 20, sx + 20, sy + 20], outline=(255, 214, 130, 145), width=3)
    d.ellipse([sx - 9, sy - 9, sx + 9, sy + 9], fill=(255, 245, 215, 245))

    f_pin_en = ImageFont.truetype(FONT_HELV, 26, index=1)
    f_pin_zh = ImageFont.truetype(FONT_SANS_CJK, 28, index=0)
    # 細引導線往左延伸
    d.line([(sx - 26, sy), (sx - 76, sy)], fill=(255, 214, 130, 170), width=2)
    draw_tracked_text(d, "START", f_pin_en, 5, sx - 90, sy - 38, (255, 195, 92, 240), align="right")
    draw_tracked_text(d, "半藏門", f_pin_zh, 4, sx - 90, sy + 6, (240, 244, 250, 235), align="right")

    # 4 處極簡地標微標（避開發光光暈，低調 65% 透明度，讓觀眾認出剛才跑過的名景點）
    landmarks = [
        (35.6773, 139.7510, "櫻田門", 0, 58, "center"),
        (35.6820, 139.7618, "皇居外苑 · 丸之內", 48, -14, "left"),
        (35.6905, 139.7565, "竹橋", 36, -64, "left"),
        (35.6895, 139.7460, "千鳥ヶ淵", -42, -38, "right"),
    ]
    f_lm = ImageFont.truetype(FONT_SANS_CJK, 26, index=0)
    for lat, lon, label, ox, oy, al in landmarks:
        lx, ly = project_fn(lat, lon)
        d.ellipse([lx - 5, ly - 5, lx + 5, ly + 5], fill=(200, 218, 238, 150))
        draw_tracked_text(d, label, f_lm, 4, lx + ox, ly + oy, (205, 220, 238, 160), align=al)

    # 左側紀錄片標題區（x=210 起算）
    lx0 = 210
    jst_date_str = summary.start_jst.strftime("%Y.%m.%d  ·  %H:%M JST")
    f_eyebrow = ImageFont.truetype(FONT_HELV, 30, index=1)
    f_title = ImageFont.truetype(FONT_MINCHO, 88, index=1)
    f_sub = ImageFont.truetype(FONT_HELV, 28, index=0)

    # 金橘裝飾小豎條 + 日期眉標
    d.rectangle([lx0, 396, lx0 + 7, 434], fill=(255, 159, 28, 240))
    draw_tracked_text(d, f"TOKYO IMPERIAL PALACE  ·  {jst_date_str}", f_eyebrow, 4, lx0 + 26, 398, (255, 212, 130, 230))
    draw_tracked_text(d, "東京皇居 · 5K 軌跡", f_title, 10, lx0, 466, (255, 255, 255, 250))
    draw_tracked_text(d, "COUNTER-CLOCKWISE LOOP  |  ZERO TRAFFIC LIGHTS", f_sub, 5, lx0 + 2, 588, (186, 204, 224, 200))

    # 動態里程上方微標籤 + 分隔線
    f_lbl_sm = ImageFont.truetype(FONT_HELV, 26, index=1)
    draw_tracked_text(d, "LIVE DISTANCE", f_lbl_sm, 6, lx0 + 2, 725, (150, 174, 198, 200))
    d.rectangle([lx0, 998, lx0 + 920, 1001], fill=(255, 159, 28, 125))

    # 2. 4.5s 完跑後淡入的 2x2 真實完跑摘要面板
    stats_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stats_img)

    elapsed_m, elapsed_s = divmod(int(round(summary.elapsed_sec)), 60)
    pace_m, pace_s = divmod(int(round(summary.pace_sec_per_km)), 60)

    metrics = [
        ("DISTANCE", f"{summary.dist_km:.2f}", "KM", lx0, 1075),
        ("TIME", f"{elapsed_m:02d}:{elapsed_s:02d}", "MIN", lx0 + 480, 1075),
        ("AVG PACE", f"{pace_m}'{pace_s:02d}\"", "/KM", lx0, 1340),
        ("AVG HR", f"{int(round(summary.avg_hr))}", "BPM", lx0 + 480, 1340),
    ]
    f_m_lbl = ImageFont.truetype(FONT_HELV, 26, index=1)
    f_m_val = ImageFont.truetype(FONT_HELV, 94, index=1)
    f_m_unit = ImageFont.truetype(FONT_HELV, 32, index=0)

    for lbl, val, unit, mx, my in metrics:
        draw_tracked_text(sd, lbl, f_m_lbl, 6, mx, my, (158, 180, 204, 215))
        vw = draw_tracked_text(sd, val, f_m_val, 3, mx, my + 44, (255, 255, 255, 250))
        draw_tracked_text(sd, unit, f_m_unit, 3, mx + vw + 18, my + 98, (255, 190, 96, 225))

    # 完跑膠囊小標
    f_badge = ImageFont.truetype(FONT_HELV, 26, index=1)
    sd.rounded_rectangle([lx0, 1585, lx0 + 420, 1645], radius=30, fill=(255, 159, 28, 36), outline=(255, 178, 66, 170), width=2)
    draw_tracked_text(sd, "5K LOOP COMPLETED", f_badge, 6, lx0 + 210, 1599, (255, 224, 150, 245), align="center")

    # 3. 底部黑邊內片尾落款（與主片同風格，確保年份為 NOVEMBER 2026！）
    outro_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    od = ImageDraw.Draw(outro_img)
    f_outro = ImageFont.truetype(FONT_HELV, 34, index=1)
    outro_y = HEIGHT - BAR_H + (BAR_H - 36) // 2 - 2
    draw_tracked_text(
        od,
        "IMPERIAL PALACE 5K, TOKYO  ·  NOVEMBER 2026",
        f_outro,
        12,
        WIDTH // 2,
        outro_y,
        (245, 248, 252, 245),
        align="center",
    )

    return np.array(base_annot), np.array(stats_img), np.array(outro_img)


def render_live_counter_patch(dist_km: float, font_num, font_unit) -> np.ndarray:
    """在緊密 ROI (960x210) 內繪製抗鋸齒動態里程數，兼顧 4K 銳利度與極速算圖。"""
    pw, ph = 960, 210
    im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    val_str = f"{dist_km:.2f}"
    # 柔和金橘光暈底影
    glow = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    draw_tracked_text(gd, val_str, font_num, 4, 8, 8, (255, 159, 28, 120))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=10))
    im = Image.alpha_composite(im, glow)
    d = ImageDraw.Draw(im)
    vw = draw_tracked_text(d, val_str, font_num, 4, 8, 8, (255, 246, 220, 255))
    draw_tracked_text(d, "KM", font_unit, 6, 8 + vw + 26, 108, (255, 178, 66, 240))
    return np.array(im)


def render_map_outro_video(
    gpx_path: Path,
    out_mp4: Path,
    preview_dir: Path = None,
):
    print(f"[GPX 解析] 讀取：{gpx_path}")
    summary = parse_and_resample_gpx(gpx_path, n_samples=DRAW_FRAMES)
    elapsed_m, elapsed_s = divmod(int(round(summary.elapsed_sec)), 60)
    pace_m, pace_s = divmod(int(round(summary.pace_sec_per_km)), 60)
    print(
        f"  -> 距離 {summary.dist_km:.2f} km | 耗時 {elapsed_m:02d}:{elapsed_s:02d} | "
        f"均速 {pace_m}'{pace_s:02d}\"/km | 均心率 {summary.avg_hr:.1f} bpm | "
        f"JST 起跑 {summary.start_jst.strftime('%Y.%m.%d %H:%M')}"
    )

    base_bgr, pts_xy, project_fn = build_4k_dark_map(summary.points_resampled, zoom=16, style="esri_dark_gray")

    # 疊加極淡 20% 不透明度完整路線預覽（抗鋸齒）
    preview_mask = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    pts_int = np.round(pts_xy).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(preview_mask, [pts_int], isClosed=True, color=255, thickness=4, lineType=cv2.LINE_AA)
    pv_a = (preview_mask.astype(np.float32) / 255.0) * 0.22
    pv_color = np.array([245.0, 232.0, 220.0], dtype=np.float32)  # BGR 淡暖灰白
    base_bgr = np.clip(base_bgr.astype(np.float32) * (1.0 - pv_a[:, :, None]) + pv_color * pv_a[:, :, None], 0, 255).astype(np.uint8)

    # 疊加靜態地標與左側標題
    base_annot_rgba, stats_rgba, outro_rgba = build_static_overlays(summary, pts_xy, project_fn)
    base_bgr = alpha_blend_rgba(base_bgr, base_annot_rgba, 1.0)

    # 鎖定 2.0:1 電影上下純黑遮幅
    base_bgr[:BAR_H, :] = 0
    base_bgr[HEIGHT - BAR_H :, :] = 0

    # 預建發光軌跡半解析度畫布（1920x1080）加速高斯外發光並保持 4K 絲滑邊緣
    gw, gh = WIDTH // 2, HEIGHT // 2
    pts_half = np.round(pts_xy * 0.5).astype(np.int32).reshape(-1, 1, 2)

    # 預先算好「完整閉合發光圖層」（用於 4.5s–7.5s 定格閃爍期，無需每幀重繪！）
    full_outer = np.zeros((gh, gw), dtype=np.uint8)
    full_inner = np.zeros((gh, gw), dtype=np.uint8)
    cv2.polylines(full_outer, [pts_half], isClosed=True, color=255, thickness=10, lineType=cv2.LINE_AA)
    cv2.polylines(full_inner, [pts_half], isClosed=True, color=255, thickness=5, lineType=cv2.LINE_AA)
    full_outer_blur = cv2.GaussianBlur(full_outer.astype(np.float32) / 255.0, (0, 0), sigmaX=15.0)
    full_inner_blur = cv2.GaussianBlur(full_inner.astype(np.float32) / 255.0, (0, 0), sigmaX=4.5)
    full_outer_4k = cv2.resize(full_outer_blur, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)
    full_inner_4k = cv2.resize(full_inner_blur, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)
    full_core_4k = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    cv2.polylines(full_core_4k, [pts_int], isClosed=True, color=255, thickness=5, lineType=cv2.LINE_AA)
    full_core_f = full_core_4k.astype(np.float32) / 255.0

    # 預備字型供即時里程跳動使用
    font_live_num = ImageFont.truetype(FONT_HELV, 168, index=1)
    font_live_unit = ImageFont.truetype(FONT_HELV, 48, index=1)
    final_counter_patch = render_live_counter_patch(summary.dist_km, font_live_num, font_live_unit)

    # 色彩常數（BGR）：#FF9F1C 外暈、(255,188,78) 內暈、#FFF3B0 亮核心
    col_outer = np.array([28.0, 159.0, 255.0], dtype=np.float32)
    col_inner = np.array([78.0, 188.0, 255.0], dtype=np.float32)
    col_core = np.array([176.0, 243.0, 255.0], dtype=np.float32)
    col_white = np.array([255.0, 255.0, 255.0], dtype=np.float32)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG_BIN, "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-",
        "-f", "lavfi", "-t", f"{TOTAL_SEC:.3f}",
        "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "hevc_videotoolbox", "-b:v", "45M", "-tag:v", "hvc1",
        "-pix_fmt", "yuv420p", "-video_track_timescale", "60000",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart", "-shortest",
        str(out_mp4),
    ]

    print(f"[4K 算圖] 啟動 60fps 管線渲染（{TOTAL_FRAMES} 幀 = {TOTAL_SEC:.1f}s）-> {out_mp4}")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    # 預先計算 stats / outro 的緊密 ROI 以加速每幀 alpha 合成
    stats_ys, stats_xs = np.where(stats_rgba[:, :, 3] > 0)
    sy0, sy1, sx0, sx1 = int(stats_ys.min()), int(stats_ys.max()) + 1, int(stats_xs.min()), int(stats_xs.max()) + 1
    stats_roi = stats_rgba[sy0:sy1, sx0:sx1]

    outro_ys, outro_xs = np.where(outro_rgba[:, :, 3] > 0)
    oy0, oy1, ox0, ox1 = int(outro_ys.min()), int(outro_ys.max()) + 1, int(outro_xs.min()), int(outro_xs.max()) + 1
    outro_roi = outro_rgba[oy0:oy1, ox0:ox1]

    # 動態里程 ROI 座標
    cx0, cy0 = 202, 768

    # 預定輸出預覽關鍵影格
    preview_frames = {90: "map_t1_5s.jpg", 210: "map_t3_5s.jpg", 279: "map_t4_65s_flash.jpg", 340: "map_t5_65s_stats.jpg"}
    if preview_dir:
        preview_dir.mkdir(parents=True, exist_ok=True)

    # 增量畫布：在 0..269 幀逐步把新線段畫上（O(1) 繪線速度！）
    inc_outer = np.zeros((gh, gw), dtype=np.uint8)
    inc_inner = np.zeros((gh, gw), dtype=np.uint8)
    inc_core = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)

    # 軌跡區域緊密 Bounding Box（用於快速只混合地圖區發光，節省 60% 像素運算）
    pad_px = 140
    rx0 = max(0, int(pts_xy[:, 0].min()) - pad_px)
    ry0 = max(BAR_H, int(pts_xy[:, 1].min()) - pad_px)
    rx1 = min(WIDTH, int(pts_xy[:, 0].max()) + pad_px)
    ry1 = min(HEIGHT - BAR_H, int(pts_xy[:, 1].max()) + pad_px)
    hrx0, hry0, hrx1, hry1 = rx0 // 2, ry0 // 2, (rx1 + 1) // 2, (ry1 + 1) // 2
    rw, rh = rx1 - rx0, ry1 - ry0

    try:
        for f_idx in range(TOTAL_FRAMES):
            t = f_idx / float(FPS)
            frame = base_bgr.copy()

            if f_idx < DRAW_FRAMES:
                # 0.0s – 4.5s：軌跡繪製期
                if f_idx > 0:
                    p0h = tuple(pts_half[f_idx - 1, 0])
                    p1h = tuple(pts_half[f_idx, 0])
                    cv2.line(inc_outer, p0h, p1h, 255, thickness=10, lineType=cv2.LINE_AA)
                    cv2.line(inc_inner, p0h, p1h, 255, thickness=5, lineType=cv2.LINE_AA)
                    p0f = tuple(pts_int[f_idx - 1, 0])
                    p1f = tuple(pts_int[f_idx, 0])
                    cv2.line(inc_core, p0f, p1f, 255, thickness=5, lineType=cv2.LINE_AA)

                o_roi_h = cv2.GaussianBlur(inc_outer[hry0:hry1, hrx0:hrx1].astype(np.float32) / 255.0, (0, 0), sigmaX=14.0)
                i_roi_h = cv2.GaussianBlur(inc_inner[hry0:hry1, hrx0:hrx1].astype(np.float32) / 255.0, (0, 0), sigmaX=4.2)
                o_roi = cv2.resize(o_roi_h, (rw, rh), interpolation=cv2.INTER_LINEAR)
                i_roi = cv2.resize(i_roi_h, (rw, rh), interpolation=cv2.INTER_LINEAR)
                c_roi = inc_core[ry0:ry1, rx0:rx1].astype(np.float32) / 255.0

                patch = frame[ry0:ry1, rx0:rx1].astype(np.float32)
                patch += o_roi[:, :, None] * col_outer * 1.15
                patch += i_roi[:, :, None] * col_inner * 0.95
                patch = patch * (1.0 - c_roi[:, :, None] * 0.88) + col_core * (c_roi[:, :, None] * 0.96)
                frame[ry0:ry1, rx0:rx1] = np.clip(patch, 0, 255).astype(np.uint8)

                # 呼吸白色領航光點（外暈隨正弦波柔和呼吸）
                hx, hy = int(round(pts_xy[f_idx, 0])), int(round(pts_xy[f_idx, 1]))
                pulse = 1.0 + 0.25 * math.sin(t * 2.0 * math.pi * 2.4)
                dr = 64
                dx0, dy0 = max(0, hx - dr), max(BAR_H, hy - dr)
                dx1, dy1 = min(WIDTH, hx + dr), min(HEIGHT - BAR_H, hy + dr)
                if dx1 > dx0 and dy1 > dy0:
                    yy_d, xx_d = np.mgrid[dy0:dy1, dx0:dx1].astype(np.float32)
                    dist2 = (xx_d - hx) ** 2 + (yy_d - hy) ** 2
                    halo = np.exp(-dist2 / (2.0 * (22.0 * pulse) ** 2))
                    core_dot = np.exp(-dist2 / (2.0 * 7.5 ** 2))
                    dp = frame[dy0:dy1, dx0:dx1].astype(np.float32)
                    dp += halo[:, :, None] * col_outer * 1.35
                    dp = dp * (1.0 - core_dot[:, :, None]) + col_white * core_dot[:, :, None]
                    frame[dy0:dy1, dx0:dx1] = np.clip(dp, 0, 255).astype(np.uint8)

                # 即時動態跳動里程數
                cur_km = float(summary.cum_dist_km[f_idx])
                cnt_patch = render_live_counter_patch(cur_km, font_live_num, font_live_unit)
                ph, pw = cnt_patch.shape[:2]
                frame[cy0 : cy0 + ph, cx0 : cx0 + pw] = alpha_blend_rgba(frame[cy0 : cy0 + ph, cx0 : cx0 + pw], cnt_patch, 1.0)
            else:
                # 4.5s – 7.5s：完跑閉合閃爍 ＋ 數據卡與片尾落款淡入
                dt_hold = t - DRAW_SEC
                flash = math.exp(-((dt_hold - 0.16) / 0.26) ** 2)
                outer_gain = 1.15 + 0.95 * flash
                inner_gain = 0.95 + 0.80 * flash

                o_roi = full_outer_4k[ry0:ry1, rx0:rx1]
                i_roi = full_inner_4k[ry0:ry1, rx0:rx1]
                c_roi = full_core_f[ry0:ry1, rx0:rx1]

                patch = frame[ry0:ry1, rx0:rx1].astype(np.float32)
                patch += o_roi[:, :, None] * col_outer * outer_gain
                patch += i_roi[:, :, None] * col_inner * inner_gain
                core_col = col_core * (1.0 - 0.65 * flash) + col_white * (0.65 * flash)
                patch = patch * (1.0 - c_roi[:, :, None] * 0.88) + core_col * (c_roi[:, :, None] * 0.98)
                frame[ry0:ry1, rx0:rx1] = np.clip(patch, 0, 255).astype(np.uint8)

                # 定格最終里程數
                ph, pw = final_counter_patch.shape[:2]
                frame[cy0 : cy0 + ph, cx0 : cx0 + pw] = alpha_blend_rgba(frame[cy0 : cy0 + ph, cx0 : cx0 + pw], final_counter_patch, 1.0)

                # 平滑淡入 2x2 完跑數據摘要 (4.5s -> 5.25s) 與底部 NOVEMBER 2026 落款 (4.65s -> 5.40s)
                stats_a = min(1.0, max(0.0, dt_hold / 0.75))
                stats_a = stats_a * stats_a * (3.0 - 2.0 * stats_a)  # smoothstep
                frame[sy0:sy1, sx0:sx1] = alpha_blend_rgba(frame[sy0:sy1, sx0:sx1], stats_roi, stats_a)

                outro_a = min(1.0, max(0.0, (dt_hold - 0.15) / 0.75))
                outro_a = outro_a * outro_a * (3.0 - 2.0 * outro_a)
                frame[oy0:oy1, ox0:ox1] = alpha_blend_rgba(frame[oy0:oy1, ox0:ox1], outro_roi, outro_a)

            # 確保 2.0:1 頂部純黑邊絕對乾淨（底部黑邊保留落款）
            frame[:BAR_H, :] = 0

            # 最後 1.5s 整幅畫面平滑淡入純黑 (6.0s -> 7.5s)
            if t >= TOTAL_SEC - FADE_OUT_SEC:
                fade_ratio = max(0.0, (TOTAL_SEC - t) / FADE_OUT_SEC)
                fade_ratio = fade_ratio * fade_ratio * (3.0 - 2.0 * fade_ratio)
                frame = np.clip(frame.astype(np.float32) * fade_ratio, 0, 255).astype(np.uint8)

            if preview_dir and f_idx in preview_frames:
                pv_path = preview_dir / preview_frames[f_idx]
                small = cv2.resize(frame, (1280, 720), interpolation=cv2.INTER_AREA)
                cv2.imwrite(str(pv_path), small, [int(cv2.IMWRITE_JPEG_QUALITY), 92])

            proc.stdin.write(frame.tobytes())
            if (f_idx + 1) % 90 == 0 or f_idx == TOTAL_FRAMES - 1:
                print(f"  進度：{f_idx + 1:3d}/{TOTAL_FRAMES} 幀 ({(f_idx + 1) / TOTAL_FRAMES * 100:5.1f}%)", flush=True)
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg 編碼失敗，exit code={ret}")

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"[完成] 4K 60fps 跑步軌跡地圖動畫已輸出：{out_mp4} ({size_mb:.1f} MB)")
    return summary


def main():
    ap = argparse.ArgumentParser(description="Garmin GPX 電影感 4K 60fps 跑步軌跡地圖動畫")
    ap.add_argument("--gpx", type=Path, default=DEFAULT_GPX, help="Garmin GPX 檔案路徑")
    ap.add_argument("--output", type=Path, default=DEFAULT_OUT, help="獨立 4K 地圖動畫輸出路徑")
    ap.add_argument("--preview-dir", type=Path, default=None, help="選填：輸出關鍵幀預覽圖目錄")
    args = ap.parse_args()
    render_map_outro_video(args.gpx, args.output, args.preview_dir)


if __name__ == "__main__":
    main()
