#!/usr/bin/env python3
"""
Garmin GPX 電影感 4K 60fps 軌跡地圖動畫生成器 (gpx_map_outro.py)

功能：
  1. 解析 Garmin GPX 軌跡點（lat / lon / ele / time / hr / cad），以 Haversine 計算總距離、耗時、配速、
     爬升與平均心率，並依 GpxOutroConfig.tz_offset_hours 轉換為當地時區。
  2. 過濾停等點並平滑化後，依累計距離均勻重採樣為 270 個等距點（對應 60fps × 4.5s 等速流暢繪製）。
  3. 自動下載 Esri World Dark Gray Base / CartoDB 圖磚拼貼裁切為 3840x2160 (4K)，套用深藍灰紀錄片調色、
     暗角（Vignette）與電影上下黑邊（預設 120px = 2.0:1）。
  4. 透過 GpxOutroConfig 資料驅動（支援內建 preset 或外部 --config route.json 任意新路線），渲染 7.5 秒
     60fps 發光軌跡動畫與完跑數據卡。

執行方式：
  .venv/bin/python gpx_map_outro.py --gpx /path/to/activity.gpx --preset imperial_palace --output ~/Movies/map_outro.mp4
  .venv/bin/python gpx_map_outro.py --gpx /path/to/activity.gpx --config /path/to/route.json --output ~/Movies/custom_outro.mp4
"""

import argparse
import concurrent.futures
import io
import json
import math
import os
import shutil
import subprocess
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from reelcraft.models import video_encoder_args
from reelcraft.overlays import load_truetype_font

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
FONT_SONGTI_TC = "/System/Library/Fonts/Supplemental/Songti.ttc"
FONT_SANS_CJK = "/System/Library/Fonts/Hiragino Sans GB.ttc"
FONT_HELV = "/System/Library/Fonts/HelveticaNeue.ttc"


def _font_supports_text(font: ImageFont.FreeTypeFont, text: str) -> bool:
    """檢查字型是否包含字串中所有非空白字元（避免日文字型缺繁中罕用字產生方框）。"""
    ref = Image.new("L", (48, 48), 0)
    ImageDraw.Draw(ref).text((2, 2), "\uffff", font=font, fill=255)
    ref_data = list(ref.get_flattened_data()) if hasattr(ref, "get_flattened_data") else list(ref.getdata())
    for ch in text:
        if ch.isspace():
            continue
        im = Image.new("L", (48, 48), 0)
        ImageDraw.Draw(im).text((2, 2), ch, font=font, fill=255)
        data = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
        if data == ref_data or sum(data) == 0:
            return False
    return True


def _load_font(font_path: str, size: int, index: int = 0, text: str = ""):
    return load_truetype_font(font_path, size, index=index, text=text)


def _load_title_font(text: str, size: int):
    """優先載入ヒラギノ明朝；若缺字（如台灣地名「唭」）則自動改用宋體 TC Bold 或 Hiragino Sans GB，並支援 Linux 回退。"""
    candidates = [
        (FONT_MINCHO, 1),
        (FONT_SONGTI_TC, 2),
        (FONT_SANS_CJK, 0),
    ]
    for path, idx in candidates:
        if not Path(path).exists():
            continue
        try:
            f = ImageFont.truetype(path, size, index=idx)
            if _font_supports_text(f, text):
                return f
        except Exception:
            continue
    return _load_font(FONT_MINCHO, size, index=1, text=text)

DEFAULT_OUT = Path.home() / "Movies" / "gpx_map_outro.mp4"
TILE_CACHE_DIR = Path(__file__).resolve().parent / ".clip_cache" / "map_tiles"


@dataclass
class GpxLandmark:
    lat: float
    lon: float
    label: str
    ox: int = 0
    oy: int = 0
    align: str = "left"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GpxLandmark":
        return cls(
            lat=float(data["lat"]),
            lon=float(data["lon"]),
            label=str(data["label"]),
            ox=int(data.get("ox", 0)),
            oy=int(data.get("oy", 0)),
            align=str(data.get("align", "left")),
        )


@dataclass
class GpxOutroConfig:
    preset_id: str
    eyebrow: str
    title: str
    subtitle: str
    start_badge: str
    start_name: str
    start_align: Literal["left", "right"] = "right"
    finish_badge: str = ""
    finish_name: str = ""
    finish_align: Literal["left", "right"] = "left"
    accent_rgb: Tuple[int, int, int] = (255, 159, 28)
    accent_soft_rgb: Tuple[int, int, int] = (255, 212, 130)
    glow_outer_bgr: Tuple[float, float, float] = (28.0, 159.0, 255.0)
    glow_inner_bgr: Tuple[float, float, float] = (78.0, 188.0, 255.0)
    glow_core_bgr: Tuple[float, float, float] = (176.0, 243.0, 255.0)
    preview_line_bgr: Tuple[float, float, float] = (245.0, 232.0, 220.0)
    badge_text: str = "ROUTE COMPLETED"
    outro_text: str = ""
    zoom: int = 16
    tz_offset_hours: int = 9
    tz_label: str = "JST"
    default_date_label: str = ""
    bar_h: int = BAR_H
    metrics_mode: Literal["run", "hike", "walk"] = "run"
    route_card_value: str = "HEART"
    route_card_unit: str = "LOOP"
    badge_width: Optional[int] = None
    hold_sec: float = HOLD_SEC
    map_style: str = "esri_dark_gray"
    max_peak_override: str = ""
    landmarks: List[GpxLandmark] = field(default_factory=list)

    def __post_init__(self):
        if self.metrics_mode not in ("run", "hike", "walk"):
            raise ValueError(f"不支援的 metrics_mode：{self.metrics_mode!r}（僅支援 'run'、'hike' 或 'walk'）")
        if self.start_align not in ("left", "right"):
            raise ValueError(f"不支援的 start_align：{self.start_align!r}（僅支援 'left' 或 'right'）")
        if self.finish_align not in ("left", "right"):
            raise ValueError(f"不支援的 finish_align：{self.finish_align!r}（僅支援 'left' 或 'right'）")
        self.accent_rgb = tuple(int(v) for v in self.accent_rgb)  # type: ignore[assignment]
        self.accent_soft_rgb = tuple(int(v) for v in self.accent_soft_rgb)  # type: ignore[assignment]
        self.glow_outer_bgr = tuple(float(v) for v in self.glow_outer_bgr)  # type: ignore[assignment]
        self.glow_inner_bgr = tuple(float(v) for v in self.glow_inner_bgr)  # type: ignore[assignment]
        self.glow_core_bgr = tuple(float(v) for v in self.glow_core_bgr)  # type: ignore[assignment]
        self.preview_line_bgr = tuple(float(v) for v in self.preview_line_bgr)  # type: ignore[assignment]

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GpxOutroConfig":
        landmarks = [
            lm if isinstance(lm, GpxLandmark) else GpxLandmark.from_dict(lm)
            for lm in data.get("landmarks", [])
        ]
        return cls(
            preset_id=str(data.get("preset_id", "custom")),
            eyebrow=str(data["eyebrow"]),
            title=str(data["title"]),
            subtitle=str(data.get("subtitle", "")),
            start_badge=str(data.get("start_badge", "START")),
            start_name=str(data.get("start_name", "")),
            start_align=data.get("start_align", "right"),
            finish_badge=str(data.get("finish_badge", "")),
            finish_name=str(data.get("finish_name", "")),
            finish_align=data.get("finish_align", "left"),
            accent_rgb=tuple(data.get("accent_rgb", (255, 159, 28))),  # type: ignore[arg-type]
            accent_soft_rgb=tuple(data.get("accent_soft_rgb", (255, 212, 130))),  # type: ignore[arg-type]
            glow_outer_bgr=tuple(data.get("glow_outer_bgr", (28.0, 159.0, 255.0))),  # type: ignore[arg-type]
            glow_inner_bgr=tuple(data.get("glow_inner_bgr", (78.0, 188.0, 255.0))),  # type: ignore[arg-type]
            glow_core_bgr=tuple(data.get("glow_core_bgr", (176.0, 243.0, 255.0))),  # type: ignore[arg-type]
            preview_line_bgr=tuple(data.get("preview_line_bgr", (245.0, 232.0, 220.0))),  # type: ignore[arg-type]
            badge_text=str(data.get("badge_text", "ROUTE COMPLETED")),
            outro_text=str(data.get("outro_text", "")),
            zoom=int(data.get("zoom", 16)),
            tz_offset_hours=int(data.get("tz_offset_hours", 9)),
            tz_label=str(data.get("tz_label", f"UTC{int(data.get('tz_offset_hours', 9)):+d}")),
            default_date_label=str(data.get("default_date_label", "")),
            bar_h=int(data.get("bar_h", BAR_H)),
            metrics_mode=data.get("metrics_mode", "run"),
            route_card_value=str(data.get("route_card_value", "HEART")),
            route_card_unit=str(data.get("route_card_unit", "LOOP")),
            badge_width=int(data["badge_width"]) if data.get("badge_width") is not None else None,
            hold_sec=float(data.get("hold_sec", HOLD_SEC)),
            map_style=str(data.get("map_style", "esri_dark_gray")),
            max_peak_override=str(data.get("max_peak_override", "")),
            landmarks=landmarks,
        )

    @classmethod
    def from_json(cls, json_path: Path) -> "GpxOutroConfig":
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        return cls.from_dict(payload)


BUILTIN_PRESETS: Dict[str, GpxOutroConfig] = {
    "imperial_palace": GpxOutroConfig(
        preset_id="imperial_palace",
        eyebrow="TOKYO IMPERIAL PALACE",
        title="東京皇居 · 5K 軌跡",
        subtitle="COUNTER-CLOCKWISE LOOP  |  ZERO TRAFFIC LIGHTS",
        start_badge="START",
        start_name="半藏門",
        start_align="right",
        accent_rgb=(255, 159, 28),
        accent_soft_rgb=(255, 212, 130),
        glow_outer_bgr=(28.0, 159.0, 255.0),
        glow_inner_bgr=(78.0, 188.0, 255.0),
        glow_core_bgr=(176.0, 243.0, 255.0),
        preview_line_bgr=(245.0, 232.0, 220.0),
        badge_text="5K LOOP COMPLETED",
        outro_text="IMPERIAL PALACE 5K, TOKYO  ·  NOVEMBER 2026",
        zoom=16,
        tz_offset_hours=9,
        tz_label="JST",
        default_date_label="",
        bar_h=BAR_H,
        metrics_mode="run",
        badge_width=420,
        landmarks=[
            GpxLandmark(35.6773, 139.7510, "櫻田門", 0, 58, "center"),
            GpxLandmark(35.6820, 139.7618, "皇居外苑 · 丸之內", 48, -14, "left"),
            GpxLandmark(35.6905, 139.7565, "竹橋", 36, -64, "left"),
            GpxLandmark(35.6895, 139.7460, "千鳥ヶ淵", -42, -38, "right"),
        ],
    ),
    "neihu_heart": GpxOutroConfig(
        preset_id="neihu_heart",
        eyebrow="NEIHU HEART LOOP",
        title="內湖大愛心 · 軌跡",
        subtitle="LIYUSHAN  ·  DALUNTOU  ·  SCISSORS ROCK",
        start_badge="START / FINISH",
        start_name="捷運內湖站",
        start_align="left",
        accent_rgb=(255, 102, 112),
        accent_soft_rgb=(255, 175, 180),
        glow_outer_bgr=(102.0, 82.0, 255.0),
        glow_inner_bgr=(150.0, 140.0, 255.0),
        glow_core_bgr=(225.0, 234.0, 255.0),
        preview_line_bgr=(232.0, 222.0, 248.0),
        badge_text="15K HEART LOOP COMPLETED",
        outro_text="NEIHU HEART LOOP, TAIPEI  ·  JULY 2026",
        zoom=15,
        tz_offset_hours=8,
        tz_label="CST",
        default_date_label="2026.07.18  ·  TAIPEI",
        bar_h=BAR_H,
        metrics_mode="hike",
        route_card_value="HEART",
        route_card_unit="LOOP",
        badge_width=590,
        landmarks=[
            GpxLandmark(25.0933, 121.5965, "鯉魚山", 38, -12, "left"),
            GpxLandmark(25.0961, 121.5968, "圓覺瀑布", 40, -32, "left"),
            GpxLandmark(25.1112, 121.5835, "大崙頭山 476m", 0, -56, "center"),
            GpxLandmark(25.1072, 121.5718, "大崙尾山 451m", -38, -42, "right"),
            GpxLandmark(25.0919, 121.5683, "金面山 · 剪刀石", -42, -10, "right"),
        ],
    ),
}


@dataclass
class RunSummary:
    dist_km: float
    elapsed_sec: float
    moving_sec: float
    pace_sec_per_km: float
    avg_hr: float
    elev_gain_m: float
    max_ele_m: float
    start_local: datetime
    points_resampled: np.ndarray  # shape (N, 2) -> (lat, lon)
    cum_dist_km: np.ndarray       # shape (N,) -> 0.0 .. dist_km

    @property
    def start_jst(self) -> datetime:
        """向下相容屬性名稱（實際為依據 config.tz_offset_hours 轉換之當地開始時間）。"""
        return self.start_local


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def _xml_local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


MAX_MAP_TILES = 256


def parse_and_resample_gpx(
    gpx_path: Path,
    n_samples: int = DRAW_FRAMES,
    tz_offset_hours: int = 9,
) -> RunSummary:
    tree = ET.parse(gpx_path)
    root = tree.getroot()

    raw_pts = []
    for tp in root.iter():
        if _xml_local_name(tp.tag) != "trkpt":
            continue
        if "lat" not in tp.attrib or "lon" not in tp.attrib:
            continue
        lat = float(tp.attrib["lat"])
        lon = float(tp.attrib["lon"])
        ele_val = 0.0
        time_val = None
        hr_val = None
        cad_val = None
        for child in tp.iter():
            if child is tp:
                continue
            lname = _xml_local_name(child.tag)
            txt = (child.text or "").strip()
            if not txt:
                continue
            if lname == "ele" and ele_val == 0.0:
                ele_val = float(txt)
            elif lname == "time" and time_val is None:
                time_val = datetime.fromisoformat(txt.replace("Z", "+00:00"))
            elif lname == "hr" and hr_val is None:
                hr_val = int(float(txt))
            elif lname == "cad" and cad_val is None:
                cad_val = int(float(txt))
        raw_pts.append({
            "lat": lat,
            "lon": lon,
            "ele": ele_val,
            "time": time_val,
            "hr": hr_val,
            "cad": cad_val,
        })

    if len(raw_pts) < 10:
        raise RuntimeError(f"GPX 軌跡點過少：{len(raw_pts)}")

    # 計算完整 Haversine 總距離與統計數據
    total_dist_m = 0.0
    moving_sec = 0.0
    for i in range(1, len(raw_pts)):
        d = haversine_m(raw_pts[i - 1]["lat"], raw_pts[i - 1]["lon"], raw_pts[i]["lat"], raw_pts[i]["lon"])
        total_dist_m += d
        if raw_pts[i]["time"] is not None and raw_pts[i - 1]["time"] is not None:
            dt = (raw_pts[i]["time"] - raw_pts[i - 1]["time"]).total_seconds()
            if raw_pts[i]["cad"] is None or raw_pts[i]["cad"] > 0:
                moving_sec += dt

    elapsed_sec = (
        (raw_pts[-1]["time"] - raw_pts[0]["time"]).total_seconds()
        if (raw_pts[0]["time"] and raw_pts[-1]["time"])
        else 0.0
    )
    hrs = [p["hr"] for p in raw_pts if p["hr"] is not None]
    avg_hr = float(np.mean(hrs)) if hrs else 0.0
    eles_raw = [p["ele"] for p in raw_pts]
    max_ele_m = float(max(eles_raw)) if eles_raw else 0.0
    elev_gain_m = 0.0
    if len(eles_raw) > 7:
        eles_sm = np.convolve(eles_raw, np.ones(7) / 7.0, mode="valid")
        for i in range(1, len(eles_sm)):
            de = float(eles_sm[i] - eles_sm[i - 1])
            if de > 0.15:
                elev_gain_m += de
    dist_km = total_dist_m / 1000.0
    pace_sec_per_km = elapsed_sec / max(0.01, dist_km)
    local_tz = timezone(timedelta(hours=tz_offset_hours))
    start_local = raw_pts[0]["time"].astimezone(local_tz) if raw_pts[0]["time"] else datetime.now(local_tz)

    # 過濾掉停等點（cad == 0 或移動距離 < 0.5m）以消除停頓與原地漂移
    filtered = [(raw_pts[0]["lat"], raw_pts[0]["lon"])]
    for p in raw_pts[1:]:
        if p["cad"] is not None and p["cad"] == 0:
            continue
        prev_lat, prev_lon = filtered[-1]
        if haversine_m(prev_lat, prev_lon, p["lat"], p["lon"]) >= 0.5:
            filtered.append((p["lat"], p["lon"]))

    # 防呆：若全段步頻為 0（如健行／感測器異常）導致過濾後點數不足，退回僅依距離過濾
    if len(filtered) < 2:
        filtered = [(raw_pts[0]["lat"], raw_pts[0]["lon"])]
        for p in raw_pts[1:]:
            prev_lat, prev_lon = filtered[-1]
            if haversine_m(prev_lat, prev_lon, p["lat"], p["lon"]) >= 0.5:
                filtered.append((p["lat"], p["lon"]))
    if len(filtered) < 2:
        raise RuntimeError("GPX 有效位移軌跡點不足（可能所有座標重疊於同一點），無法繪製路線。")

    # 若終點離起點極近（< 30m），順暢閉合回起點讓環線圓滿閉合
    if haversine_m(filtered[-1][0], filtered[-1][1], filtered[0][0], filtered[0][1]) < 30.0:
        filtered.append(filtered[0])

    coords = np.array(filtered, dtype=np.float64)

    # 輕度高斯平滑過濾 GPS 折線毛邊（保留首尾精準錨定起點）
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

    if cum_m[-1] <= 1e-6:
        raise RuntimeError("GPX 軌跡累計位移過小，無法進行等距重採樣。")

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
        elev_gain_m=elev_gain_m,
        max_ele_m=max_ele_m,
        start_local=start_local,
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
        try:
            with Image.open(cache_file) as cached_im:
                return tx, ty, cached_im.convert("RGB")
        except Exception:
            cache_file.unlink(missing_ok=True)

    if style == "esri_dark_gray":
        # Esri World Dark Gray Base（免 API Key、無雜亂標籤、高解析度護城河與街道輪廓）
        url = f"https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{ty}/{tx}"
    elif style == "esri_hillshade":
        url = f"https://server.arcgisonline.com/ArcGIS/rest/services/Elevation/World_Hillshade/MapServer/tile/{z}/{ty}/{tx}"
    elif style == "esri_topo":
        url = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{ty}/{tx}"
    else:
        sub = ["a", "b", "c", "d"][(tx + ty) % 4]
        url = f"https://{sub}.basemaps.cartocdn.com/{style}/{z}/{tx}/{ty}.png"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        },
    )
    data = b""
    last_exc: Optional[Exception] = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
            break
        except Exception as exc:
            last_exc = exc
            if attempt < 2:
                time.sleep(0.5 * (2 ** attempt))
    else:
        raise RuntimeError(f"下載地圖圖磚失敗 ({url})：{last_exc}") from last_exc

    tile_im = Image.open(io.BytesIO(data)).convert("RGB")
    tmp_file = TILE_CACHE_DIR / f".{style}_z{z}_{tx}_{ty}_{os.getpid()}_{threading.get_ident()}.tmp"
    try:
        tmp_file.write_bytes(data)
        os.replace(tmp_file, cache_file)
    finally:
        if tmp_file.exists():
            tmp_file.unlink(missing_ok=True)
    return tx, ty, tile_im


def build_4k_dark_map(
    points_latlon: np.ndarray,
    zoom: int = 16,
    style: str = "esri_dark_gray",
) -> Tuple[np.ndarray, np.ndarray, callable]:
    """
    下載 Esri World Dark Gray Base（預設 Zoom 16）高解析度無標籤深色圖磚並拼貼裁切為 3840x2160 電影深藍灰底圖。
    軌跡環線置中於畫面中右側（cx=2470, cy=1080），左側保留潔淨數據排版區。
    回傳：(base_bgr_4k, points_xy_4k, project_fn)
    """
    tile_sz = 256
    w_pts = np.array([latlon_to_world_px(lat, lon, zoom, tile_sz) for lat, lon in points_latlon], dtype=np.float64)
    min_x, max_x = w_pts[:, 0].min(), w_pts[:, 0].max()
    min_y, max_y = w_pts[:, 1].min(), w_pts[:, 1].max()
    loop_w = max(1e-3, max_x - min_x)
    loop_h = max(1e-3, max_y - min_y)
    loop_cx = (min_x + max_x) / 2.0
    loop_cy = (min_y + max_y) / 2.0

    target_loop_h = 1340.0
    target_loop_w = 1900.0
    scale = min(target_loop_h / loop_h, target_loop_w / loop_w)

    dst_cx = 2470.0
    dst_cy = HEIGHT / 2.0

    wx0 = loop_cx - dst_cx / scale
    wx1 = loop_cx + (WIDTH - dst_cx) / scale
    wy0 = loop_cy - dst_cy / scale
    wy1 = loop_cy + (HEIGHT - dst_cy) / scale

    tx0, tx1 = int(math.floor(wx0 / tile_sz)), int(math.floor(wx1 / tile_sz))
    ty0, ty1 = int(math.floor(wy0 / tile_sz)), int(math.floor(wy1 / tile_sz))
    n_tiles = (tx1 - tx0 + 1) * (ty1 - ty0 + 1)
    if n_tiles > MAX_MAP_TILES:
        raise RuntimeError(
            f"所需地圖圖磚數量過大 ({n_tiles} > {MAX_MAP_TILES}，zoom={zoom})，"
            "請確認 GPX 軌跡範圍正常或調低 config.zoom。"
        )

    def _fetch_cropped_rgb(tile_style: str) -> np.ndarray:
        jobs = [(zoom, tx, ty, tile_style) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
        print(f"[地圖底圖] 下載/載入 {tile_style} Zoom {zoom} 圖磚：共 {len(jobs)} 塊...")
        mosaic = Image.new("RGB", ((tx1 - tx0 + 1) * tile_sz, (ty1 - ty0 + 1) * tile_sz), (24, 30, 42))
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            for tx, ty, tile_im in ex.map(fetch_tile, jobs):
                mosaic.paste(tile_im, ((tx - tx0) * tile_sz, (ty - ty0) * tile_sz))
        crop_box = (
            wx0 - tx0 * tile_sz,
            wy0 - ty0 * tile_sz,
            wx1 - tx0 * tile_sz,
            wy1 - ty0 * tile_sz,
        )
        cropped = mosaic.crop(crop_box).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        return np.array(cropped, dtype=np.float32)

    if style == "alpine_dark_topo":
        hs_rgb = _fetch_cropped_rgb("esri_hillshade")
        tp_rgb = _fetch_cropped_rgb("esri_topo")
        hs_lum = 0.299 * hs_rgb[:, :, 0] + 0.587 * hs_rgb[:, :, 1] + 0.114 * hs_rgb[:, :, 2]
        tp_lum = 0.299 * tp_rgb[:, :, 0] + 0.587 * tp_rgb[:, :, 1] + 0.114 * tp_rgb[:, :, 2]
        hs_norm = np.clip((hs_lum - 115.0) / 115.0, 0.0, 1.0)
        topo_ink = np.clip((228.0 - tp_lum) / 60.0, 0.0, 1.0)
        water_mask = np.clip((tp_rgb[:, :, 2] - tp_rgb[:, :, 0] - 8.0) / 28.0, 0.0, 1.0)
        mapped = 13.0 + 36.0 * hs_norm + 24.0 * topo_ink
        out_rgb = np.empty_like(hs_rgb)
        out_rgb[:, :, 0] = np.clip(mapped * 0.60, 0, 255)
        out_rgb[:, :, 1] = np.clip(mapped * 0.84 + 3.0 + 14.0 * water_mask, 0, 255)
        out_rgb[:, :, 2] = np.clip(mapped * 1.20 + 10.0 + 28.0 * water_mask, 0, 255)
    else:
        rgb = _fetch_cropped_rgb(style)
        lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        mapped = np.clip((lum - 30.0) * 1.15 + 14.0, 6.0, 145.0)
        out_rgb = np.empty_like(rgb)
        out_rgb[:, :, 0] = np.clip(mapped * 0.66, 0, 255)
        out_rgb[:, :, 1] = np.clip(mapped * 0.84 + 3.0, 0, 255)
        out_rgb[:, :, 2] = np.clip(mapped * 1.18 + 10.0, 0, 255)

    xx = np.arange(WIDTH, dtype=np.float32)[None, :]
    yy = np.arange(HEIGHT, dtype=np.float32)[:, None]
    nx = (xx - dst_cx) / (WIDTH * 0.62)
    ny = (yy - dst_cy) / (HEIGHT * 0.68)
    vignette = np.clip(1.0 - 0.36 * (nx ** 2 + ny ** 2), 0.42, 1.0)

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


def resolve_outro_config(preset: str = "imperial_palace", config: Optional[GpxOutroConfig] = None) -> GpxOutroConfig:
    if config is not None:
        return config
    if preset not in BUILTIN_PRESETS:
        raise ValueError(f"未知的 GPX 路線 preset：{preset!r}（可用：{', '.join(BUILTIN_PRESETS.keys())}）")
    return BUILTIN_PRESETS[preset]


def build_static_overlays(
    summary: RunSummary,
    pts_xy: np.ndarray,
    project_fn,
    preset: str = "imperial_palace",
    date_override: str = "",
    config: Optional[GpxOutroConfig] = None,
):
    """
    預先以 Pillow 抗鋸齒繪製所有靜態/淡入圖層（由 GpxOutroConfig 資料驅動）：
      1. base_annot_rgba: 完整微弱路線預覽、起點標記、地標微標、左側靜態標題
      2. stats_panel_rgba: 4.5s 完成後淡入的 2x2 真實 GPX 數據摘要
      3. outro_bar_rgba: 4.5s 後淡入底部黑邊的片尾落款
    """
    cfg = resolve_outro_config(preset=preset, config=config)
    acc_rgb = cfg.accent_rgb
    acc_soft = cfg.accent_soft_rgb
    is_left_start = cfg.start_align == "left"

    # 1. 地圖微標 + 左側固定標題區
    base_annot = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(base_annot)

    sx, sy = float(pts_xy[0, 0]), float(pts_xy[0, 1])
    d.ellipse([sx - 20, sy - 20, sx + 20, sy + 20], outline=(*acc_soft, 165), width=3)
    d.ellipse(
        [sx - 9, sy - 9, sx + 9, sy + 9],
        fill=(255, 238, 235, 248) if cfg.metrics_mode == "hike" else (255, 245, 215, 245),
    )

    f_pin_en = _load_font(FONT_HELV, 28, index=1)
    f_pin_zh = _load_font(FONT_SANS_CJK, 34, index=0)
    if is_left_start:
        d.line([(sx + 26, sy), (sx + 84, sy)], fill=(*acc_soft, 185), width=2)
        draw_tracked_text(d, cfg.start_badge, f_pin_en, 4, sx + 98, sy - 38, (*acc_rgb, 248), align="left")
        draw_tracked_text(d, cfg.start_name, f_pin_zh, 4, sx + 98, sy + 4, (248, 250, 255, 248), align="left")
    else:
        d.line([(sx - 26, sy), (sx - 76, sy)], fill=(*acc_soft, 170), width=2)
        draw_tracked_text(d, cfg.start_badge, f_pin_en, 5, sx - 90, sy - 38, (*acc_rgb, 248), align="right")
        draw_tracked_text(d, cfg.start_name, f_pin_zh, 4, sx - 90, sy + 4, (248, 250, 255, 248), align="right")

    if cfg.finish_badge or cfg.finish_name:
        fx, fy = float(pts_xy[-1, 0]), float(pts_xy[-1, 1])
        d.ellipse([fx - 20, fy - 20, fx + 20, fy + 20], outline=(*acc_soft, 175), width=3)
        d.ellipse([fx - 9, fy - 9, fx + 9, fy + 9], fill=(255, 245, 215, 248))
        if cfg.finish_align == "left":
            d.line([(fx + 26, fy), (fx + 84, fy)], fill=(*acc_soft, 185), width=2)
            if cfg.finish_badge:
                draw_tracked_text(d, cfg.finish_badge, f_pin_en, 4, fx + 98, fy - 38, (*acc_rgb, 248), align="left")
            if cfg.finish_name:
                draw_tracked_text(d, cfg.finish_name, f_pin_zh, 4, fx + 98, fy + 4, (248, 250, 255, 248), align="left")
        else:
            d.line([(fx - 26, fy), (fx - 76, fy)], fill=(*acc_soft, 170), width=2)
            if cfg.finish_badge:
                draw_tracked_text(d, cfg.finish_badge, f_pin_en, 5, fx - 90, fy - 38, (*acc_rgb, 248), align="right")
            if cfg.finish_name:
                draw_tracked_text(d, cfg.finish_name, f_pin_zh, 4, fx - 90, fy + 4, (248, 250, 255, 248), align="right")

    f_lm = _load_font(FONT_SANS_CJK, 30, index=0)
    for lm in cfg.landmarks:
        lx, ly = project_fn(lm.lat, lm.lon)
        d.ellipse([lx - 5, ly - 5, lx + 5, ly + 5], fill=(224, 234, 248, 210))
        draw_tracked_text(d, lm.label, f_lm, 4, lx + lm.ox + 2, ly + lm.oy + 2, (6, 12, 20, 215), align=lm.align)
        draw_tracked_text(d, lm.label, f_lm, 4, lx + lm.ox, ly + lm.oy, (234, 242, 252, 235), align=lm.align)

    # 左側紀錄片標題區（x=210 起算）
    lx0 = 210
    f_eyebrow = _load_font(FONT_HELV, 30, index=1)
    f_title = _load_title_font(cfg.title, 88)
    f_sub = _load_font(FONT_HELV, 28, index=0)

    d.rectangle([lx0, 396, lx0 + 7, 434], fill=(*acc_rgb, 245))
    dt_str = (
        date_override
        or cfg.default_date_label
        or summary.start_local.strftime(f"%Y.%m.%d  ·  %H:%M {cfg.tz_label}")
    )
    eyebrow_text = f"{cfg.eyebrow}  ·  {dt_str}" if dt_str else cfg.eyebrow
    draw_tracked_text(d, eyebrow_text, f_eyebrow, 4, lx0 + 26, 398, (*acc_soft, 238))
    draw_tracked_text(d, cfg.title, f_title, 10, lx0, 466, (255, 255, 255, 250))
    if cfg.subtitle:
        sub_track = 4 if is_left_start else 5
        draw_tracked_text(d, cfg.subtitle, f_sub, sub_track, lx0 + 2, 588, (192, 208, 226, 205))

    # 動態里程上方微標籤 + 分隔線（walk / hike 模式將於結算時動態淡換為 TOTAL DISTANCE）
    f_lbl_sm = _load_font(FONT_HELV, 26, index=1)
    if cfg.metrics_mode not in ("walk", "hike"):
        draw_tracked_text(d, "LIVE DISTANCE", f_lbl_sm, 6, lx0 + 2, 725, (158, 180, 204, 205))
    d.rectangle([lx0, 998, lx0 + 920, 1001], fill=(*acc_rgb, 135))

    # 2. 4.5s 完成後淡入的真實數據摘要面板
    stats_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stats_img)

    elapsed_total = int(round(summary.elapsed_sec))
    elapsed_h, rem_s = divmod(elapsed_total, 3600)
    elapsed_m, elapsed_s = divmod(rem_s, 60)
    pace_m, pace_s = divmod(int(round(summary.pace_sec_per_km)), 60)

    if cfg.metrics_mode == "hike":
        dur_str = f"{elapsed_h}:{elapsed_m:02d}:{elapsed_s:02d}" if elapsed_h > 0 else f"{elapsed_m:02d}:{elapsed_s:02d}"
        peak_str = cfg.max_peak_override.strip() if cfg.max_peak_override.strip() else f"{int(round(summary.max_ele_m)):,}"
        metrics = [
            ("DURATION", dur_str, "", lx0, 1075),
            ("ELEV GAIN", f"+{int(round(summary.elev_gain_m))}", "M", lx0 + 480, 1075),
            ("MAX PEAK", peak_str, "M", lx0, 1340),
            ("ROUTE", cfg.route_card_value, cfg.route_card_unit, lx0 + 480, 1340),
        ]
    elif cfg.metrics_mode == "walk":
        tot_m = elapsed_h * 60 + elapsed_m
        metrics = [
            ("DURATION", f"{tot_m:02d}:{elapsed_s:02d}", "", lx0, 1075),
            ("AVG HR", f"{int(round(summary.avg_hr))}" if summary.avg_hr > 0 else "--", "BPM" if summary.avg_hr > 0 else "", lx0 + 480, 1075),
            ("ROUTE", cfg.route_card_value, cfg.route_card_unit, lx0, 1340),
        ]
    else:
        tot_m = elapsed_h * 60 + elapsed_m
        metrics = [
            ("DISTANCE", f"{summary.dist_km:.2f}", "KM", lx0, 1075),
            ("TIME", f"{tot_m:02d}:{elapsed_s:02d}", "MIN", lx0 + 480, 1075),
            ("AVG PACE", f"{pace_m}'{pace_s:02d}\"", "/KM", lx0, 1340),
            ("AVG HR", f"{int(round(summary.avg_hr))}", "BPM", lx0 + 480, 1340),
        ]

    f_m_lbl = _load_font(FONT_HELV, 26, index=1)
    f_m_val = _load_font(FONT_HELV, 94, index=1)
    f_m_unit = _load_font(FONT_HELV, 32, index=0)

    for lbl, val, unit, mx, my in metrics:
        draw_tracked_text(sd, lbl, f_m_lbl, 6, mx, my, (158, 180, 204, 215))
        vw = draw_tracked_text(sd, val, f_m_val, 3, mx, my + 44, (255, 255, 255, 250))
        draw_tracked_text(sd, unit, f_m_unit, 3, mx + vw + 18, my + 98, (*acc_soft, 230))

    # 完成膠囊小標
    f_badge = _load_font(FONT_HELV, 26, index=1)
    badge_tw = measure_tracked_text_simple(sd, cfg.badge_text, f_badge, 5)
    bw = cfg.badge_width if cfg.badge_width is not None else max(380, int(round(badge_tw + 110)))
    sd.rounded_rectangle([lx0, 1585, lx0 + bw, 1645], radius=30, fill=(*acc_rgb, 38), outline=(*acc_soft, 175), width=2)
    badge_text_col = (255, 228, 225, 248) if cfg.metrics_mode == "hike" else (255, 224, 150, 245)
    draw_tracked_text(sd, cfg.badge_text, f_badge, 5, lx0 + bw // 2, 1599, badge_text_col, align="center")

    # 3. 底部黑邊內片尾落款
    outro_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    od = ImageDraw.Draw(outro_img)
    f_outro = _load_font(FONT_HELV, 34, index=1)
    eff_bar_h = max(60, cfg.bar_h)
    outro_y = HEIGHT - eff_bar_h + (eff_bar_h - 36) // 2 - 2
    outro_txt = cfg.outro_text or f"{cfg.eyebrow}  ·  {dt_str}"
    draw_tracked_text(
        od,
        outro_txt,
        f_outro,
        12,
        WIDTH // 2,
        outro_y,
        (245, 248, 252, 245),
        align="center",
    )

    return np.array(base_annot), np.array(stats_img), np.array(outro_img)


def measure_tracked_text_simple(draw, text: str, font, tracking: int) -> float:
    if not text:
        return 0.0
    widths = [draw.textlength(ch, font=font) for ch in text]
    return sum(widths) + tracking * max(0, len(widths) - 1)


def render_live_counter_patch(
    dist_km: float,
    font_num,
    font_unit,
    is_heart: bool = False,
    config: Optional[GpxOutroConfig] = None,
) -> np.ndarray:
    """在緊密 ROI (960x210) 內繪製抗鋸齒動態里程數，兼顧 4K 銳利度與極速算圖。"""
    pw, ph = 960, 210
    im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    val_str = f"{dist_km:.2f}"
    glow = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)

    if config is not None:
        r, g, b = config.accent_rgb
        sr, sg, sb = config.accent_soft_rgb
        g_col = (r, g, b, 125)
        u_col = (sr, sg, sb, 245)
        val_col = (255, 246, 240, 255)
    elif is_heart:
        g_col = (255, 92, 105, 125)
        u_col = (255, 158, 165, 245)
        val_col = (255, 246, 244, 255)
    else:
        g_col = (255, 159, 28, 120)
        u_col = (255, 178, 66, 240)
        val_col = (255, 246, 220, 255)

    draw_tracked_text(gd, val_str, font_num, 4, 8, 8, g_col)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=10))
    im = Image.alpha_composite(im, glow)
    d = ImageDraw.Draw(im)
    vw = draw_tracked_text(d, val_str, font_num, 4, 8, 8, val_col)
    draw_tracked_text(d, "KM", font_unit, 6, 8 + vw + 26, 108, u_col)
    return np.array(im)


def render_map_outro_video(
    gpx_path: Path,
    out_mp4: Path,
    preview_dir: Optional[Path] = None,
    preset: str = "imperial_palace",
    date_override: str = "",
    config: Optional[GpxOutroConfig] = None,
):
    cfg = resolve_outro_config(preset=preset, config=config)
    print(f"[GPX 解析] 讀取：{gpx_path} (preset={cfg.preset_id}, UTC{cfg.tz_offset_hours:+d})")
    summary = parse_and_resample_gpx(
        gpx_path,
        n_samples=DRAW_FRAMES,
        tz_offset_hours=cfg.tz_offset_hours,
    )
    elapsed_m, elapsed_s = divmod(int(round(summary.elapsed_sec)), 60)
    print(
        f"  -> 距離 {summary.dist_km:.2f} km | 爬升 +{summary.elev_gain_m:.0f} m (最高 {summary.max_ele_m:.0f} m) | "
        f"耗時 {elapsed_m:02d}:{elapsed_s:02d}"
    )

    base_bgr, pts_xy, project_fn = build_4k_dark_map(summary.points_resampled, zoom=cfg.zoom, style=cfg.map_style)

    is_loop = bool(
        haversine_m(
            float(summary.points_resampled[0, 0]),
            float(summary.points_resampled[0, 1]),
            float(summary.points_resampled[-1, 0]),
            float(summary.points_resampled[-1, 1]),
        ) < 50.0
    )

    # 疊加極淡 20% 不透明度完整路線預覽（抗鋸齒）
    preview_mask = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    pts_int = np.round(pts_xy).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(preview_mask, [pts_int], isClosed=is_loop, color=255, thickness=4, lineType=cv2.LINE_AA)
    pv_a = (preview_mask.astype(np.float32) / 255.0) * 0.22
    pv_color = np.array(cfg.preview_line_bgr, dtype=np.float32)
    base_bgr = np.clip(base_bgr.astype(np.float32) * (1.0 - pv_a[:, :, None]) + pv_color * pv_a[:, :, None], 0, 255).astype(np.uint8)

    # 疊加靜態地標與左側標題
    base_annot_rgba, stats_rgba, outro_rgba = build_static_overlays(
        summary, pts_xy, project_fn, preset=cfg.preset_id, date_override=date_override, config=cfg
    )
    base_bgr = alpha_blend_rgba(base_bgr, base_annot_rgba, 1.0)

    # 鎖定電影上下純黑遮幅
    bar_h = max(0, cfg.bar_h)
    if bar_h > 0:
        base_bgr[:bar_h, :] = 0
        base_bgr[HEIGHT - bar_h :, :] = 0

    # 預建發光軌跡半解析度畫布（1920x1080）加速高斯外發光並保持 4K 絲滑邊緣
    gw, gh = WIDTH // 2, HEIGHT // 2
    pts_half = np.round(pts_xy * 0.5).astype(np.int32).reshape(-1, 1, 2)

    full_outer = np.zeros((gh, gw), dtype=np.uint8)
    full_inner = np.zeros((gh, gw), dtype=np.uint8)
    cv2.polylines(full_outer, [pts_half], isClosed=is_loop, color=255, thickness=10, lineType=cv2.LINE_AA)
    cv2.polylines(full_inner, [pts_half], isClosed=is_loop, color=255, thickness=5, lineType=cv2.LINE_AA)
    full_outer_blur = cv2.GaussianBlur(full_outer.astype(np.float32) / 255.0, (0, 0), sigmaX=15.0)
    full_inner_blur = cv2.GaussianBlur(full_inner.astype(np.float32) / 255.0, (0, 0), sigmaX=4.5)
    full_outer_4k = cv2.resize(full_outer_blur, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)
    full_inner_4k = cv2.resize(full_inner_blur, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)
    full_core_4k = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    cv2.polylines(full_core_4k, [pts_int], isClosed=is_loop, color=255, thickness=5, lineType=cv2.LINE_AA)
    full_core_f = full_core_4k.astype(np.float32) / 255.0

    font_live_num = _load_font(FONT_HELV, 168, index=1)
    font_live_unit = _load_font(FONT_HELV, 48, index=1)
    final_counter_patch = render_live_counter_patch(summary.dist_km, font_live_num, font_live_unit, config=cfg)

    col_outer = np.array(cfg.glow_outer_bgr, dtype=np.float32)
    col_inner = np.array(cfg.glow_inner_bgr, dtype=np.float32)
    col_core = np.array(cfg.glow_core_bgr, dtype=np.float32)
    col_white = np.array([255.0, 255.0, 255.0], dtype=np.float32)

    hold_sec = max(FADE_OUT_SEC + 0.5, float(cfg.hold_sec))
    total_sec = DRAW_SEC + hold_sec
    total_frames = int(round(total_sec * FPS))

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG_BIN, "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-",
        "-f", "lavfi", "-t", f"{total_sec:.3f}",
        "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-map", "0:v:0", "-map", "1:a:0",
        *video_encoder_args(bitrate="45M", preview=False),
        "-pix_fmt", "yuv420p", "-video_track_timescale", "60000",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart", "-shortest",
        str(out_mp4),
    ]

    print(f"[4K 算圖] 啟動 60fps 管線渲染（{total_frames} 幀 = {total_sec:.1f}s）-> {out_mp4}")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    stats_ys, stats_xs = np.where(stats_rgba[:, :, 3] > 0)
    has_stats_roi = stats_ys.size > 0
    if has_stats_roi:
        sy0, sy1, sx0, sx1 = int(stats_ys.min()), int(stats_ys.max()) + 1, int(stats_xs.min()), int(stats_xs.max()) + 1
        stats_roi = stats_rgba[sy0:sy1, sx0:sx1]

    outro_ys, outro_xs = np.where(outro_rgba[:, :, 3] > 0)
    has_outro_roi = outro_ys.size > 0
    if has_outro_roi:
        oy0, oy1, ox0, ox1 = int(outro_ys.min()), int(outro_ys.max()) + 1, int(outro_xs.min()), int(outro_xs.max()) + 1
        outro_roi = outro_rgba[oy0:oy1, ox0:ox1]

    # walk / hike 模式：預渲染 LIVE DISTANCE 與 TOTAL DISTANCE 標籤小圖層，於結算時平滑切換
    live_lbl_roi = total_lbl_roi = None
    lx_lbl, ly_lbl, lw_lbl, lh_lbl = 210, 720, 420, 44
    if cfg.metrics_mode in ("walk", "hike"):
        f_lbl_dyn = _load_font(FONT_HELV, 26, index=1)
        im_live = Image.new("RGBA", (lw_lbl, lh_lbl), (0, 0, 0, 0))
        draw_tracked_text(ImageDraw.Draw(im_live), "LIVE DISTANCE", f_lbl_dyn, 6, 2, 5, (158, 180, 204, 205))
        live_lbl_roi = np.array(im_live)
        im_tot = Image.new("RGBA", (lw_lbl, lh_lbl), (0, 0, 0, 0))
        draw_tracked_text(ImageDraw.Draw(im_tot), "TOTAL DISTANCE", f_lbl_dyn, 6, 2, 5, (*cfg.accent_soft_rgb, 235))
        total_lbl_roi = np.array(im_tot)

    cx0, cy0 = 202, 768
    preview_frames = {90: "map_t1_5s.jpg", 210: "map_t3_5s.jpg", 279: "map_t4_65s_flash.jpg", 340: "map_t5_65s_stats.jpg"}
    if preview_dir:
        preview_dir.mkdir(parents=True, exist_ok=True)

    inc_outer = np.zeros((gh, gw), dtype=np.uint8)
    inc_inner = np.zeros((gh, gw), dtype=np.uint8)
    inc_core = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)

    pad_px = 140
    rx0 = max(0, int(pts_xy[:, 0].min()) - pad_px)
    ry0 = max(bar_h, int(pts_xy[:, 1].min()) - pad_px)
    rx1 = min(WIDTH, int(pts_xy[:, 0].max()) + pad_px)
    ry1 = min(HEIGHT - bar_h, int(pts_xy[:, 1].max()) + pad_px)
    hrx0, hry0, hrx1, hry1 = rx0 // 2, ry0 // 2, (rx1 + 1) // 2, (ry1 + 1) // 2
    rw, rh = rx1 - rx0, ry1 - ry0

    render_exc: Optional[BaseException] = None
    try:
        for f_idx in range(total_frames):
            t = f_idx / float(FPS)
            frame = base_bgr.copy()

            if f_idx < DRAW_FRAMES:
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

                hx, hy = int(round(pts_xy[f_idx, 0])), int(round(pts_xy[f_idx, 1]))
                pulse = 1.0 + 0.25 * math.sin(t * 2.0 * math.pi * 2.4)
                dr = 64
                dx0, dy0 = max(0, hx - dr), max(bar_h, hy - dr)
                dx1, dy1 = min(WIDTH, hx + dr), min(HEIGHT - bar_h, hy + dr)
                if dx1 > dx0 and dy1 > dy0:
                    yy_d, xx_d = np.mgrid[dy0:dy1, dx0:dx1].astype(np.float32)
                    dist2 = (xx_d - hx) ** 2 + (yy_d - hy) ** 2
                    halo = np.exp(-dist2 / (2.0 * (22.0 * pulse) ** 2))
                    core_dot = np.exp(-dist2 / (2.0 * 7.5 ** 2))
                    dp = frame[dy0:dy1, dx0:dx1].astype(np.float32)
                    dp += halo[:, :, None] * col_outer * 1.35
                    dp = dp * (1.0 - core_dot[:, :, None]) + col_white * core_dot[:, :, None]
                    frame[dy0:dy1, dx0:dx1] = np.clip(dp, 0, 255).astype(np.uint8)

                cur_km = float(summary.cum_dist_km[f_idx])
                cnt_patch = render_live_counter_patch(cur_km, font_live_num, font_live_unit, config=cfg)
                ph, pw = cnt_patch.shape[:2]
                frame[cy0 : cy0 + ph, cx0 : cx0 + pw] = alpha_blend_rgba(frame[cy0 : cy0 + ph, cx0 : cx0 + pw], cnt_patch, 1.0)
                if live_lbl_roi is not None:
                    frame[ly_lbl : ly_lbl + lh_lbl, lx_lbl : lx_lbl + lw_lbl] = alpha_blend_rgba(
                        frame[ly_lbl : ly_lbl + lh_lbl, lx_lbl : lx_lbl + lw_lbl], live_lbl_roi, 1.0
                    )
            else:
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

                ph, pw = final_counter_patch.shape[:2]
                frame[cy0 : cy0 + ph, cx0 : cx0 + pw] = alpha_blend_rgba(frame[cy0 : cy0 + ph, cx0 : cx0 + pw], final_counter_patch, 1.0)

                if live_lbl_roi is not None and total_lbl_roi is not None:
                    sw_a = min(1.0, max(0.0, dt_hold / 0.50))
                    sw_a = sw_a * sw_a * (3.0 - 2.0 * sw_a)
                    roi_bg = frame[ly_lbl : ly_lbl + lh_lbl, lx_lbl : lx_lbl + lw_lbl]
                    if sw_a < 0.999:
                        roi_bg = alpha_blend_rgba(roi_bg, live_lbl_roi, 1.0 - sw_a)
                    if sw_a > 0.001:
                        roi_bg = alpha_blend_rgba(roi_bg, total_lbl_roi, sw_a)
                    frame[ly_lbl : ly_lbl + lh_lbl, lx_lbl : lx_lbl + lw_lbl] = roi_bg

                if has_stats_roi:
                    stats_a = min(1.0, max(0.0, dt_hold / 0.75))
                    stats_a = stats_a * stats_a * (3.0 - 2.0 * stats_a)
                    frame[sy0:sy1, sx0:sx1] = alpha_blend_rgba(frame[sy0:sy1, sx0:sx1], stats_roi, stats_a)

            if bar_h > 0:
                frame[:bar_h, :] = 0
                frame[HEIGHT - bar_h :, :] = 0

            if has_outro_roi:
                outro_a = min(1.0, max(0.0, (t - 0.30) / 0.60))
                outro_a = outro_a * outro_a * (3.0 - 2.0 * outro_a)
                frame[oy0:oy1, ox0:ox1] = alpha_blend_rgba(frame[oy0:oy1, ox0:ox1], outro_roi, outro_a)

            if t >= total_sec - FADE_OUT_SEC:
                fade_ratio = max(0.0, (total_sec - t) / FADE_OUT_SEC)
                fade_ratio = fade_ratio * fade_ratio * (3.0 - 2.0 * fade_ratio)
                frame = cv2.convertScaleAbs(frame, alpha=fade_ratio)

            if preview_dir and f_idx in preview_frames:
                pv_path = preview_dir / preview_frames[f_idx]
                small = cv2.resize(frame, (1280, 720), interpolation=cv2.INTER_AREA)
                cv2.imwrite(str(pv_path), small, [int(cv2.IMWRITE_JPEG_QUALITY), 92])

            proc.stdin.write(memoryview(np.ascontiguousarray(frame)))
            if (f_idx + 1) % 90 == 0 or f_idx == total_frames - 1:
                print(f"  進度：{f_idx + 1:3d}/{total_frames} 幀 ({(f_idx + 1) / total_frames * 100:5.1f}%)", flush=True)
    except BaseException as exc:
        render_exc = exc
        raise
    finally:
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except Exception:
                pass
        ret = proc.wait()
        if render_exc is None and ret != 0:
            raise RuntimeError(f"FFmpeg 編碼失敗，exit code={ret}")

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"[完成] 4K 60fps 跑步軌跡地圖動畫已輸出：{out_mp4} ({size_mb:.1f} MB)")
    return summary


def main(argv: Optional[List[str]] = None):
    ap = argparse.ArgumentParser(description="Garmin GPX 電影感 4K 60fps 軌跡地圖動畫")
    ap.add_argument("--gpx", type=Path, required=True, help="Garmin GPX 檔案路徑（必填）")
    ap.add_argument("--output", type=Path, default=DEFAULT_OUT, help="獨立 4K 地圖動畫輸出路徑")
    ap.add_argument("--preview-dir", type=Path, default=None, help="選填：輸出關鍵幀預覽圖目錄")
    ap.add_argument("--preset", choices=list(BUILTIN_PRESETS.keys()), default="imperial_palace", help="內建路線主題預設")
    ap.add_argument("--config", type=Path, default=None, help="選填：外部路線設定 JSON 檔路徑（覆寫 --preset）")
    ap.add_argument("--date-label", type=str, default="", help="選填：自訂日期眉標字串")
    args = ap.parse_args(argv)

    cfg = GpxOutroConfig.from_json(args.config.expanduser()) if args.config else None
    render_map_outro_video(
        args.gpx.expanduser(),
        args.output.expanduser(),
        args.preview_dir.expanduser() if args.preview_dir else None,
        preset=args.preset,
        date_override=args.date_label,
        config=cfg,
    )


if __name__ == "__main__":
    main()
