#!/usr/bin/env python3
"""
通用電影感多版本算圖與 YouTube 縮圖引擎 (cinematic_render_engine.py)
與具體影片主題完全解耦。任何旅遊或影片主題只需在 projects/<theme_name>.py 定義好：
  - 主題設定 (ThemeConfig): 素材目錄、配樂目錄、片頭主副標、片尾落款
  - 各版本分鏡清單 (editions: short / A / B / C)
  - YouTube 縮圖定義 (thumbnails)
即可呼叫本引擎一鍵產出 4K 旗艦版、720p 分享版與 1920x1080 滿版 YouTube 縮圖。
"""

import argparse
import concurrent.futures
import hashlib
import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FFMPEG_BIN = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE_BIN = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

TARGET_WIDTH = 3840
TARGET_HEIGHT = 2160
TARGET_FPS = 60
BAR_H = 276
SCENE_XFADE_SEC = 0.5
FADE_IN_SEC = 1.5
FADE_OUT_SEC = 2.8

FONT_MINCHO = "/System/Library/Fonts/ヒラギノ明朝 ProN.ttc"
FONT_SANS_CJK = "/System/Library/Fonts/Hiragino Sans GB.ttc"
FONT_HELV = "/System/Library/Fonts/HelveticaNeue.ttc"


def clip(
    file: str,
    start: float,
    dur: float,
    hdr: bool = False,
    trans: str = "none",
    trans_dur: Optional[float] = None,
    zoom: bool = False,
    base_scale: float = 1.0,
    crop_down: bool = False,
    crop_up: bool = False,
    crop_left: bool = False,
    crop_right: bool = False,
    exposure: Optional[str] = None,
    caption: Optional[Tuple[str, float]] = None,
) -> dict:
    """定義單一分鏡片段的通用輔助函式。"""
    return {
        "file": file,
        "start": start,
        "dur": dur,
        "hdr": hdr,
        "trans": trans,
        "trans_dur": trans_dur,
        "zoom": zoom,
        "base_scale": base_scale,
        "crop_down": crop_down,
        "crop_up": crop_up,
        "crop_left": crop_left,
        "crop_right": crop_right,
        "exposure": exposure,
        "caption": caption,
    }


@dataclass
class EditionSpec:
    name: str
    output_stem: str
    clips: List[dict]
    bgm_tracks: List[str] = field(default_factory=list)
    bgm_mode: str = "chain"  # "single", "chain", "two_chapter"
    bgm_start: float = 0.0
    ambient_volume: str = "0.08"
    chapter2_keyword: str = "第二章"


@dataclass
class ThumbnailSpec:
    output_filename: str
    src_file: str
    timestamp: float
    hdr: bool
    badge: str
    main_title: str
    sub_title: str
    en_footer: str
    accent_rgba: Tuple[int, int, int, int] = (145, 220, 255, 255)
    use_mincho: bool = True
    crop_sky: bool = False
    inpaint_spots: List[Tuple[int, int, int]] = field(default_factory=list)
    width: Optional[int] = None
    height: Optional[int] = None


@dataclass
class ThemeProject:
    theme_id: str
    source_dir: Path
    title_main: str
    title_sub: str
    outro_text: str
    editions: Dict[str, EditionSpec]
    music_dir: Optional[Path] = field(default_factory=lambda: Path.home() / "Music" / "audiojungle")
    output_dir: Path = field(default_factory=lambda: Path.home() / "Movies")
    thumbnails: List[ThumbnailSpec] = field(default_factory=list)
    color_grade: str = "eq=contrast=1.07:saturation=1.08,colorbalance=rs=-0.02:bs=0.03:rh=0.03:bh=-0.02"
    thumb_color_grade: str = "eq=contrast=1.10:saturation=1.16,colorbalance=rs=-0.01:bs=0.02:rh=0.03:bh=-0.02"
    format_mode: str = "landscape"  # "landscape" (16:9 3840x2160) 或 "reel" (9:16 2160x3840)
    target_width: Optional[int] = None
    target_height: Optional[int] = None
    target_fps: int = TARGET_FPS
    bar_h: Optional[int] = None
    intro_dim_alpha: Optional[float] = None
    scene_xfade_sec: Optional[float] = None
    fade_in_sec: Optional[float] = None
    fade_out_sec: Optional[float] = None
    title_start_sec: Optional[float] = None
    title_fade_in_sec: Optional[float] = None
    title_fade_out_start: Optional[float] = None
    title_fade_out_sec: Optional[float] = None
    outro_dur_sec: Optional[float] = None
    outro_fade_in_sec: Optional[float] = None
    outro_fade_out_sec: Optional[float] = None
    caption_x_ratio: float = 0.05  # 1080p 寬度對應 x=54px
    caption_y_ratio: float = 0.655
    caption_font_scale: float = 1.0
    grain_strength: int = 3

    def __post_init__(self):
        is_reel = self.format_mode == "reel"
        if self.target_width is None:
            self.target_width = 2160 if is_reel else TARGET_WIDTH
        if self.target_height is None:
            self.target_height = 3840 if is_reel else TARGET_HEIGHT
        if self.bar_h is None:
            self.bar_h = 0 if is_reel else BAR_H
        if self.intro_dim_alpha is None:
            self.intro_dim_alpha = 0.25 if is_reel else 0.25
        if self.scene_xfade_sec is None:
            self.scene_xfade_sec = 0.30 if is_reel else SCENE_XFADE_SEC
        if self.fade_in_sec is None:
            self.fade_in_sec = 0.35 if is_reel else FADE_IN_SEC
        if self.fade_out_sec is None:
            self.fade_out_sec = 2.20 if is_reel else FADE_OUT_SEC
        if self.title_start_sec is None:
            self.title_start_sec = 0.15 if is_reel else 0.60
        if self.title_fade_in_sec is None:
            self.title_fade_in_sec = 0.35 if is_reel else 1.00
        if self.title_fade_out_start is None:
            self.title_fade_out_start = 2.60 if is_reel else 4.50
        if self.title_fade_out_sec is None:
            self.title_fade_out_sec = 0.45 if is_reel else 1.00
        if self.outro_dur_sec is None:
            self.outro_dur_sec = 2.60 if is_reel else 2.80
        if self.outro_fade_in_sec is None:
            self.outro_fade_in_sec = 0.40 if is_reel else 0.70
        if self.outro_fade_out_sec is None:
            self.outro_fade_out_sec = 0.50 if is_reel else 1.00

    @property
    def is_vertical(self) -> bool:
        return self.target_height > self.target_width


def probe_stream_info(path: Path) -> Tuple[float, bool]:
    cmd = [
        FFPROBE_BIN, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    info = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    v_st = next(s for s in info["streams"] if s.get("codec_type") == "video")
    has_audio = any(s.get("codec_type") == "audio" for s in info["streams"])
    return float(v_st.get("duration") or info["format"].get("duration")), has_audio


def measure_tracked_text(draw_obj, text: str, font, tracking: int) -> float:
    if not text:
        return 0.0
    char_widths = [draw_obj.textlength(ch, font=font) for ch in text]
    return sum(char_widths) + tracking * max(0, len(char_widths) - 1)


def fit_font_size(font_path: str, index: int, text: str, initial_size: int, tracking: int, max_width: float, min_size: int = 24):
    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
    size = initial_size
    while size > min_size:
        font = ImageFont.truetype(font_path, size, index=index)
        if measure_tracked_text(probe, text, font, tracking) <= max_width:
            return font
        size -= 4
    return ImageFont.truetype(font_path, min_size, index=index)


def draw_tracked_text(draw_obj, text: str, font, tracking: int, x_pos: float, y_pos: float, fill, align: str = "center"):
    char_widths = [(ch, draw_obj.textlength(ch, font=font)) for ch in text]
    total_w = sum(w for _, w in char_widths) + tracking * max(0, len(char_widths) - 1)
    x = x_pos - total_w / 2.0 if align == "center" else x_pos
    for ch, adv in char_widths:
        draw_obj.text((x, y_pos), ch, font=font, fill=fill)
        x += adv + tracking


def create_main_title_png(out_png: Path, line1: str, line2: str, width: int = TARGET_WIDTH, height: int = TARGET_HEIGHT):
    is_vertical = height > width
    cx = width // 2

    if is_vertical:
        track1 = max(10, int(round(width * 0.0095)))
        track2 = max(4, int(round(width * 0.0042)))
        # 放大 15%+ 提升手機直立觀看辨識度
        font_main = fit_font_size(FONT_MINCHO, 0, line1, int(round(width * 0.072)), track1, width * 0.88, min_size=56)
        font_sub = fit_font_size(FONT_HELV, 1, line2, int(round(width * 0.025)), track2, width * 0.88, min_size=28)
        y_center = int(round(height * 0.42))
        y1 = y_center - int(round(font_main.size * 0.92))
        divider_y = y1 + int(round(font_main.size * 1.32))
        y2 = divider_y + int(round(font_sub.size * 0.68))
        div_half_w = int(round(width * 0.085))
        shadow_blur = 12
        sh_off_main, sh_off_sub = 6, 4
    else:
        track1, track2 = 28, 12
        font_main = ImageFont.truetype(FONT_MINCHO, 124, index=0)
        font_sub = ImageFont.truetype(FONT_HELV, 48, index=1)
        y1 = height // 2 - 110
        y2 = height // 2 + 58
        divider_y = None
        div_half_w = 0
        shadow_blur = 7
        sh_off_main, sh_off_sub = 4, 3

    soft_shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(soft_shadow)
    draw_tracked_text(sd, line1, font_main, track1, cx + sh_off_main, y1 + sh_off_main, (0, 0, 0, 245), align="center")
    draw_tracked_text(sd, line2, font_sub, track2, cx + sh_off_sub, y2 + sh_off_sub, (0, 0, 0, 245), align="center")
    # 額外疊一層正下方柔和濃影，讓亮色石磚／葉縫背景下字體依然銳利立體
    draw_tracked_text(sd, line1, font_main, track1, cx, y1 + 4, (0, 0, 0, 235), align="center")
    draw_tracked_text(sd, line2, font_sub, track2, cx, y2 + 3, (0, 0, 0, 235), align="center")
    if is_vertical and divider_y is not None:
        sd.rectangle([cx - div_half_w, divider_y + 3, cx + div_half_w, divider_y + 7], fill=(0, 0, 0, 220))
    soft_shadow = soft_shadow.filter(ImageFilter.GaussianBlur(radius=shadow_blur if is_vertical else 10))

    crisp_shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    cd = ImageDraw.Draw(crisp_shadow)
    draw_tracked_text(cd, line1, font_main, track1, cx + (4 if is_vertical else 3), y1 + (4 if is_vertical else 3), (0, 0, 0, 245 if is_vertical else 235), align="center")
    draw_tracked_text(cd, line2, font_sub, track2, cx + 3, y2 + 3, (0, 0, 0, 240 if is_vertical else 235), align="center")

    text_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)
    draw_tracked_text(td, line1, font_main, track1, cx, y1, (255, 255, 255, 255), align="center")
    if divider_y is not None:
        td.rectangle([cx - div_half_w, divider_y, cx + div_half_w, divider_y + 4], fill=(255, 255, 255, 220))
    draw_tracked_text(td, line2, font_sub, track2, cx, y2, (248, 248, 248, 250), align="center")

    comp = Image.alpha_composite(soft_shadow, crisp_shadow)
    comp = Image.alpha_composite(soft_shadow, comp)
    Image.alpha_composite(comp, text_layer).save(out_png, "PNG")


def create_lower_left_caption_png(
    out_png: Path,
    text: str,
    bar_h: int = BAR_H,
    width: int = TARGET_WIDTH,
    height: int = TARGET_HEIGHT,
    x_ratio: float = 0.05,
    y_ratio: float = 0.655,
    font_scale: float = 1.0,
):
    is_vertical = height > width

    if bar_h > 0 and not is_vertical:
        font_px = int(round(38 * font_scale))
        font = ImageFont.truetype(FONT_SANS_CJK, font_px, index=0)
        x_left = 150
        tracking = int(round(7 * font_scale))
        fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fg)
        bbox = fd.textbbox((0, 0), text, font=font)
        glyph_h = bbox[3] - bbox[1]
        bar_center_y = height - (bar_h / 2.0)
        y_pos = int(round(bar_center_y - (glyph_h / 2.0) - bbox[1]))
        accent_half_h = max(18, int(round(font_px * 0.50)))
        accent_w = max(4, int(round(4 * font_scale)))
        fd.rectangle(
            [x_left - 24 - accent_w, int(round(bar_center_y - accent_half_h)),
             x_left - 24, int(round(bar_center_y + accent_half_h))],
            fill=(255, 255, 255, 220),
        )
        draw_tracked_text(fd, text, font, tracking, x_left, y_pos, (255, 255, 255, 245), align="left")
        fg.save(out_png, "PNG")
        return

    # 全滿版（特別是 9:16 Reels / Shorts）：固定左邊距 x=54 (@1080p) 與固定膠囊 Y 高度，長字串自動微縮 10% 防貼邊
    if is_vertical:
        base_font_px = int(round(width * 0.024))
        is_long = len(text) >= 28
        init_font_px = int(round(base_font_px * 0.90)) if is_long else base_font_px
        tracking = max(3, int(round(width * (0.0022 if is_long else 0.0028))))
        x_box = int(round(width * x_ratio))
        max_text_w = width * 0.64
        font = fit_font_size(FONT_SANS_CJK, 0, text, init_font_px, tracking, max_text_w, min_size=26)
        pad_x = int(round(width * 0.022))
        base_pad_y = int(round(base_font_px * 0.44))
        bar_w = max(6, int(round(width * 0.0032)))
        radius = int(round(base_font_px * 0.36))
        # 固定膠囊上下邊界（所有小標維持 100% 相同 Y 高度與外框高度，字級微縮時自動垂直置中）
        box_y1 = int(round(height * y_ratio)) - base_pad_y
        box_h = int(round(base_font_px * 1.12)) + base_pad_y * 2
        box_y2 = box_y1 + box_h
        y_pos = box_y1 + int(round((box_h - font.size * 1.10) / 2.0))
        bar_y1 = box_y1 + int(round(base_pad_y * 0.95))
        bar_y2 = box_y2 - int(round(base_pad_y * 0.95))
    else:
        tracking = 6
        x_box = 136
        font = fit_font_size(FONT_SANS_CJK, 0, text, 40, tracking, width * 0.70, min_size=28)
        y_pos = height - 180
        pad_x, pad_y = 32, 18
        bar_w = 5
        radius = 14
        box_y1 = y_pos - pad_y
        box_y2 = int(round(y_pos + font.size * 1.12 + pad_y))
        bar_y1 = y_pos + 4
        bar_y2 = int(round(y_pos + font.size * 1.02))

    base = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    bd = ImageDraw.Draw(base)
    tw = measure_tracked_text(bd, text, font, tracking)
    text_x = x_box + pad_x + bar_w + int(round(pad_x * 0.55))
    box_x1 = x_box
    box_x2 = int(round(text_x + tw + pad_x))

    bd.rounded_rectangle(
        [box_x1, box_y1, box_x2, box_y2],
        radius=radius,
        fill=(10, 12, 16, 178),
        outline=(255, 255, 255, 52),
        width=2,
    )
    bd.rectangle(
        [x_box + pad_x, bar_y1, x_box + pad_x + bar_w, bar_y2],
        fill=(255, 224, 170, 240),
    )

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    draw_tracked_text(sd, text, font, tracking, text_x + 2, y_pos + 2, (0, 0, 0, 210), align="left")
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=3))

    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    draw_tracked_text(fd, text, font, tracking, text_x, y_pos, (255, 255, 255, 252), align="left")

    Image.alpha_composite(Image.alpha_composite(base, shadow), fg).save(out_png, "PNG")


def create_outro_png(out_png: Path, text: str, width: int = TARGET_WIDTH, height: int = TARGET_HEIGHT):
    is_vertical = height > width
    if is_vertical:
        tracking = max(6, int(round(width * 0.0048)))
        font = fit_font_size(FONT_HELV, 1, text, int(round(width * 0.025)), tracking, width * 0.86, min_size=26)
        y_pos = int(round(height * 0.46))
    else:
        tracking = 12
        font = ImageFont.truetype(FONT_HELV, 36, index=1)
        y_pos = height // 2 - 20
    cx = width // 2

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    draw_tracked_text(sd, text, font, tracking, cx + 3, y_pos + 3, (0, 0, 0, 235), align="center")
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=6 if is_vertical else 4))

    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    draw_tracked_text(fd, text, font, tracking, cx, y_pos, (255, 255, 255, 252), align="center")
    Image.alpha_composite(shadow, fg).save(out_png, "PNG")


def get_cached_clip(
    source_dir: Path,
    cache_dir: Path,
    item: dict,
    target_w: int = TARGET_WIDTH,
    target_h: int = TARGET_HEIGHT,
    target_fps: int = TARGET_FPS,
) -> Tuple[Path, float]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    key_str = json.dumps({
        "f": item["file"], "s": item["start"], "d": item["dur"],
        "h": item["hdr"], "z": item["zoom"], "bs": item["base_scale"],
        "cd": item["crop_down"], "cu": item.get("crop_up", False),
        "cl": item.get("crop_left", False), "cr": item.get("crop_right", False),
        "ex": item["exposure"],
        "w": target_w, "ht": target_h, "fps": target_fps,
    }, sort_keys=True)
    h_key = hashlib.md5(key_str.encode("utf-8")).hexdigest()[:16]
    clip_out = cache_dir / f"clip_{h_key}.mov"

    if clip_out.exists() and clip_out.stat().st_size > 10000:
        actual_dur, _ = probe_stream_info(clip_out)
        return clip_out, actual_dur

    src_path = source_dir / item["file"]
    start = item["start"]
    dur = item["dur"]

    vf_parts = []
    if item["hdr"]:
        vf_parts.append("colorspace=all=bt709:iall=bt2020:fast=0,eq=gamma=0.92:saturation=1.10,format=yuv420p")
    else:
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

    if crop_left:
        x_expr = "0"
    elif crop_right:
        x_expr = f"(iw-{target_w})"
    else:
        x_expr = f"(iw-{target_w})/2"

    if crop_up:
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

    vf_str = ",".join(vf_parts)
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


def build_music_bed(
    music_dir: Path,
    ed: EditionSpec,
    total_dur: float,
    out_wav: Path,
    chapter2_start: float = 132.0,
    fade_in_sec: float = 1.0,
    fade_out_sec: float = 3.0,
):
    track_paths = [music_dir / rel for rel in ed.bgm_tracks]
    fade_st = max(0.0, total_dur - fade_out_sec)

    if ed.bgm_mode == "single" or len(track_paths) == 1:
        ss_args = ["-ss", f"{ed.bgm_start:.3f}"] if ed.bgm_start > 0 else []
        fc = (
            f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,"
            f"atrim=0:{total_dur:.3f},volume=-2.5dB,"
            f"afade=t=in:st=0:d={fade_in_sec:.2f},afade=t=out:st={fade_st:.3f}:d={fade_out_sec:.2f}[aout]"
        )
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *ss_args, "-i", str(track_paths[0]), "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)

    elif ed.bgm_mode == "two_chapter" and len(track_paths) >= 2:
        p1_dur = min(131.0, chapter2_start - 1.5)
        p1_fade = max(0.0, p1_dur - 2.5)
        gap_dur = 5.0
        rem_dur = max(10.0, total_dur - p1_dur - gap_dur)
        inputs = []
        for tp in track_paths:
            inputs += ["-i", str(tp)]

        if len(track_paths) == 2:
            m2_chain = f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{rem_dur:.3f},afade=t=in:st=0:d=1.5[m2];"
        else:
            m2_chain = (
                "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[m2a];"
                "[2:a]aformat=sample_rates=48000:channel_layouts=stereo[m2b];"
                f"[m2a][m2b]acrossfade=d=3.0:c1=tri:c2=tri,apad,atrim=0:{rem_dur:.3f},afade=t=in:st=0:d=1.5[m2];"
            )
        fc = (
            f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{p1_dur:.3f},"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={p1_fade:.3f}:d=2.5[m1];"
            f"aevalsrc=0:c=stereo:s=48000:d={gap_dur:.3f}[sil];"
            + m2_chain +
            "[m1][sil][m2]concat=n=3:v=0:a=1,apad,"
            f"atrim=0:{total_dur:.3f},volume=-2.5dB,"
            f"afade=t=out:st={fade_st:.3f}:d=3.2[aout]"
        )
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)

    else:
        inputs = []
        norm_lines = []
        for i, tp in enumerate(track_paths):
            if i == 0 and ed.bgm_start > 0:
                inputs += ["-ss", f"{ed.bgm_start:.3f}", "-i", str(tp)]
            else:
                inputs += ["-i", str(tp)]
            norm_lines.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo[a{i}]")
        prev = "[a0]"
        xf_lines = []
        for i in range(1, len(track_paths)):
            out_lbl = f"[ax{i}]" if i < len(track_paths) - 1 else "[achain]"
            xf_lines.append(f"{prev}[a{i}]acrossfade=d=2.5:c1=tri:c2=tri{out_lbl}")
            prev = out_lbl
        tail = (
            f"{prev}apad,atrim=0:{total_dur:.3f},volume=-2.5dB,"
            f"afade=t=in:st=0:d={fade_in_sec:.2f},afade=t=out:st={fade_st:.3f}:d={fade_out_sec:.2f}[aout]"
        )
        fc = ";".join(norm_lines + xf_lines + [tail])
        subprocess.run([FFMPEG_BIN, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", str(out_wav)], check=True)


def render_edition(project: ThemeProject, ed_key: str, keep_cache: bool = True):
    ed = project.editions[ed_key]
    project.output_dir.mkdir(parents=True, exist_ok=True)
    target_w = project.target_width
    target_h = project.target_height
    target_fps = project.target_fps
    is_vertical = project.is_vertical
    scene_xfade_sec = project.scene_xfade_sec
    fade_in_sec = project.fade_in_sec
    fade_out_sec = project.fade_out_sec
    bar_h = project.bar_h

    out_4k = project.output_dir / f"{ed.output_stem}_4K.mp4"
    out_share = project.output_dir / (f"{ed.output_stem}_1080p.mp4" if is_vertical else f"{ed.output_stem}_720p.mp4")
    cache_dir = Path(__file__).resolve().parent / ".clip_cache" / project.theme_id

    print(f"\n================================================================================")
    print(f"開始執行【{ed.name}】（{target_w}x{target_h} @ {target_fps}fps）：共 {len(ed.clips)} 段分鏡...")
    print(f"================================================================================")

    tasks = [(i, item) for i, item in enumerate(ed.clips, start=1)]
    pre_map = {}

    def worker(args_tuple):
        idx, item = args_tuple
        cp, adur = get_cached_clip(project.source_dir, cache_dir, item, target_w, target_h, target_fps)
        print(f"  [{ed_key} {idx:02d}/{len(ed.clips):02d}] 就緒: {item['file']} ({item['start']:.1f}-{item['start']+item['dur']:.1f}s -> {adur:.2f}s)", flush=True)
        return idx, cp, adur, item

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        for idx, cp, adur, item in ex.map(worker, tasks):
            pre_map[idx] = (cp, adur, item)

    ordered = [pre_map[i] for i in range(1, len(ed.clips) + 1)]

    blocks: List[dict] = []
    cur_clips = []
    cur_trans = "none"
    cur_trans_dur = scene_xfade_sec
    for cp, adur, item in ordered:
        if not cur_clips:
            cur_clips = [(cp, adur, item)]
            cur_trans = "none"
            cur_trans_dur = scene_xfade_sec
        elif item["trans"] == "none":
            cur_clips.append((cp, adur, item))
        else:
            blocks.append({"trans": cur_trans, "trans_dur": cur_trans_dur, "clips": cur_clips})
            cur_clips = [(cp, adur, item)]
            cur_trans = item["trans"]
            cur_trans_dur = float(item["trans_dur"]) if item.get("trans_dur") is not None else scene_xfade_sec
    if cur_clips:
        blocks.append({"trans": cur_trans, "trans_dur": cur_trans_dur, "clips": cur_clips})

    work_dir = Path(tempfile.mkdtemp(prefix=f"cine_{project.theme_id}_{ed_key}_"))
    try:
        block_files: List[Tuple[Path, float, str, float]] = []
        caption_events: List[Tuple[str, float, float]] = []
        timeline_cursor = 0.0
        chapter2_start = 132.0

        for b_idx, blk in enumerate(blocks):
            if b_idx > 0:
                timeline_cursor -= blk["trans_dur"]
            for _, c_dur, c_item in blk["clips"]:
                if c_item["caption"]:
                    cap_text, cap_dur = c_item["caption"]
                    caption_events.append((cap_text, timeline_cursor + 0.25, cap_dur))
                    if ed.chapter2_keyword and ed.chapter2_keyword in cap_text:
                        chapter2_start = timeline_cursor
                timeline_cursor += c_dur

            if len(blk["clips"]) == 1:
                b_file, b_dur = blk["clips"][0][0], blk["clips"][0][1]
            else:
                b_file = work_dir / f"block_{b_idx:02d}.mov"
                concat_txt = work_dir / f"concat_{b_idx:02d}.txt"
                concat_txt.write_text("\n".join(f"file '{p}'" for p, _, _ in blk["clips"]), encoding="utf-8")
                subprocess.run([FFMPEG_BIN, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(b_file)], check=True)
                b_dur, _ = probe_stream_info(b_file)

            block_files.append((b_file, b_dur, blk["trans"], blk["trans_dur"]))

        total_dur = block_files[0][1] + sum(d - td for _, d, _, td in block_files[1:])
        print(f"【{ed.name}】已合併為 {len(block_files)} 個場景區塊，精準總片長：{int(total_dur//60):02d}:{total_dur%60:04.1f} ({total_dur:.2f}s)")
        for cap_text, cap_st, cap_dur in caption_events:
            print(f"  [小標] {int(cap_st//60):02d}:{cap_st%60:04.1f} ({cap_dur:.1f}s) -> {cap_text}")

        title_png = work_dir / "main_title.png"
        create_main_title_png(title_png, project.title_main, project.title_sub, width=target_w, height=target_h)
        title_end = project.title_fade_out_start + project.title_fade_out_sec
        title_loop_dur = title_end + 0.5
        dim_dur = title_end + 0.3

        cap_pngs = []
        for c_i, (cap_text, cap_st, cap_dur) in enumerate(caption_events):
            cp = work_dir / f"cap_{c_i:02d}.png"
            create_lower_left_caption_png(
                cp, cap_text, bar_h=bar_h, width=target_w, height=target_h,
                x_ratio=project.caption_x_ratio, y_ratio=project.caption_y_ratio,
                font_scale=project.caption_font_scale,
            )
            cap_pngs.append((cp, cap_st, cap_dur))

        outro_png = work_dir / "outro.png"
        create_outro_png(outro_png, project.outro_text, width=target_w, height=target_h)
        outro_dur = project.outro_dur_sec
        outro_st = max(0.0, total_dur - outro_dur)

        inputs = []
        in_i = 0
        for b_file, _, _, _ in block_files:
            inputs += ["-i", str(b_file)]
            in_i += 1

        title_in = in_i
        inputs += ["-framerate", str(target_fps), "-loop", "1", "-t", f"{title_loop_dur:.2f}", "-i", str(title_png)]
        in_i += 1

        cap_inputs = []
        for cp, cap_st, cap_dur in cap_pngs:
            inputs += ["-framerate", str(target_fps), "-loop", "1", "-t", f"{cap_dur + 0.5:.2f}", "-i", str(cp)]
            cap_inputs.append((in_i, cap_st, cap_dur))
            in_i += 1

        outro_in = in_i
        inputs += ["-framerate", str(target_fps), "-loop", "1", "-t", f"{outro_dur + 0.5:.2f}", "-i", str(outro_png)]
        in_i += 1

        filter_lines = []
        nb = len(block_files)
        for bi in range(nb):
            filter_lines.append(f"[{bi}:v]settb=1/60000,fps={target_fps}[bv{bi}]")

        if nb == 1:
            v_merged, a_merged = "[bv0]", "[0:a]"
        else:
            offset = block_files[0][1] - block_files[1][3]
            prev_v = "[bv0]"
            for bi in range(1, nb):
                tr = block_files[bi][2]
                td = block_files[bi][3]
                out_v = f"[xv{bi}]" if bi < nb - 1 else "[v_merged]"
                filter_lines.append(f"{prev_v}[bv{bi}]xfade=transition={tr}:duration={td:.2f}:offset={offset:.3f}{out_v}")
                prev_v = out_v
                if bi < nb - 1:
                    offset += block_files[bi][1] - block_files[bi + 1][3]

            prev_a = "[0:a]"
            for bi in range(1, nb):
                td = block_files[bi][3]
                out_a = f"[xa{bi}]" if bi < nb - 1 else "[a_merged]"
                filter_lines.append(f"{prev_a}[{bi}:a]acrossfade=d={td:.2f}:c1=tri:c2=tri{out_a}")
                prev_a = out_a
            v_merged, a_merged = "[v_merged]", "[a_merged]"

        fade_out_st = max(0.0, total_dur - fade_out_sec)
        base_filters = [f"{v_merged}{project.color_grade}"]
        if project.grain_strength > 0:
            base_filters.append(f"noise=alls={project.grain_strength}:allf=t+u")
        if bar_h > 0:
            bottom_y = target_h - bar_h
            base_filters.append(f"drawbox=x=0:y=0:w={target_w}:h={bar_h}:color=black:t=fill")
            base_filters.append(f"drawbox=x=0:y={bottom_y}:w={target_w}:h={bar_h}:color=black:t=fill")
        base_filters.append(f"fade=t=in:st=0:d={fade_in_sec:.2f},fade=t=out:st={fade_out_st:.3f}:d={fade_out_sec:.2f}[v_base]")
        filter_lines.append(",".join(base_filters))

        filter_lines.append(
            f"color=c=black@{project.intro_dim_alpha:.2f}:s={target_w}x{target_h}:r={target_fps}:d={dim_dur:.2f},"
            f"format=rgba,fade=t=out:st={project.title_fade_out_start:.2f}:d={project.title_fade_out_sec:.2f}:alpha=1[dim_bg]"
        )
        filter_lines.append("[v_base][dim_bg]overlay=0:0:shortest=0:eof_action=pass[v_dimmed]")
        filter_lines.append(
            f"[{title_in}:v]format=rgba,"
            f"fade=t=in:st={project.title_start_sec:.2f}:d={project.title_fade_in_sec:.2f}:alpha=1,"
            f"fade=t=out:st={project.title_fade_out_start:.2f}:d={project.title_fade_out_sec:.2f}:alpha=1[t_anim]"
        )
        filter_lines.append("[v_dimmed][t_anim]overlay=0:0:shortest=0:eof_action=pass[v_t0]")

        prev_ov = "[v_t0]"
        for c_i, (c_in, cap_st, cap_dur) in enumerate(cap_inputs):
            out_ov = f"[v_c{c_i + 1}]"
            fade_in_cap = 0.30 if is_vertical else 0.45
            fade_out_d = 0.40 if is_vertical else 0.60
            fade_out_cap = max(0.4, cap_dur - fade_out_d)
            filter_lines.append(
                f"[{c_in}:v]format=rgba,fade=t=in:st=0:d={fade_in_cap:.2f}:alpha=1,"
                f"fade=t=out:st={fade_out_cap:.2f}:d={fade_out_d:.2f}:alpha=1,setpts=PTS+{cap_st:.3f}/TB[cap_anim_{c_i}]"
            )
            filter_lines.append(f"{prev_ov}[cap_anim_{c_i}]overlay=0:0:enable='between(t,{cap_st:.3f},{cap_st + cap_dur:.3f})':eof_action=pass{out_ov}")
            prev_ov = out_ov

        outro_fi = project.outro_fade_in_sec
        outro_fo = project.outro_fade_out_sec
        filter_lines.append(
            f"[{outro_in}:v]format=rgba,fade=t=in:st=0:d={outro_fi:.2f}:alpha=1,"
            f"fade=t=out:st={max(0.3, outro_dur - outro_fo):.2f}:d={outro_fo:.2f}:alpha=1,setpts=PTS+{outro_st:.3f}/TB[outro_anim]"
        )
        filter_lines.append(f"{prev_ov}[outro_anim]overlay=0:0:enable='between(t,{outro_st:.3f},{total_dur:.3f})':eof_action=pass,format=yuv420p[vout]")
        filter_lines.append(f"{a_merged}afade=t=in:st=0:d={fade_in_sec:.2f},afade=t=out:st={fade_out_st:.3f}:d={fade_out_sec:.2f}[aout]")

        raw_4k = work_dir / f"raw_4k_{ed_key}.mp4"
        subprocess.run([
            FFMPEG_BIN, "-y", "-v", "error", "-stats",
            *inputs,
            "-filter_complex", ";".join(filter_lines),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "hevc_videotoolbox", "-b:v", "45M", "-tag:v", "hvc1",
            "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(raw_4k),
        ], check=True)

        use_bgm = (
            project.music_dir is not None
            and project.music_dir.exists()
            and len(ed.bgm_tracks) > 0
            and all((project.music_dir / rel).exists() for rel in ed.bgm_tracks)
        )

        if use_bgm:
            music_bed = work_dir / f"music_bed_{ed_key}.wav"
            bgm_fi = 0.25 if is_vertical else 1.0
            bgm_fo = 2.0 if is_vertical else 3.0
            build_music_bed(
                project.music_dir, ed, total_dur, music_bed,
                chapter2_start=chapter2_start, fade_in_sec=bgm_fi, fade_out_sec=bgm_fo,
            )

            subprocess.run([
                FFMPEG_BIN, "-y", "-v", "error",
                "-i", str(raw_4k), "-i", str(music_bed),
                "-filter_complex",
                f"[0:a]highpass=f=150,volume={ed.ambient_volume}[amb];"
                "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[mus];"
                "[amb][mus]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]",
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
                "-movflags", "+faststart", str(out_4k),
            ], check=True)
        else:
            print("[資訊] 未提供背景音樂（或已設定不使用配樂），保留 100% 原始現場環境音輸出。", flush=True)
            shutil.move(str(raw_4k), str(out_4k))

        print(f"[完成] 4K 旗艦版已輸出：{out_4k}", flush=True)

        if is_vertical:
            share_scale = "scale=1080:1920:flags=lanczos"
            share_bv, share_ba, share_label = "18M", "256k", "1080p Reels 直傳版"
        else:
            share_scale = "scale=1280:720:flags=lanczos"
            share_bv, share_ba, share_label = "6M", "192k", "720p 分享版"

        subprocess.run([
            FFMPEG_BIN, "-y", "-v", "error", "-hwaccel", "videotoolbox",
            "-i", str(out_4k), "-vf", share_scale,
            "-c:v", "h264_videotoolbox", "-b:v", share_bv, "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", share_ba, "-ar", "48000",
            "-movflags", "+faststart", str(out_share),
        ], check=True)
        print(f"[完成] {share_label}已輸出：{out_share}", flush=True)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if not keep_cache and cache_dir.exists():
            shutil.rmtree(cache_dir, ignore_errors=True)


def render_thumbnails(project: ThemeProject):
    """根據主題設定自動產出縮圖：橫式模式為 1920x1080 YouTube 縮圖，直式 Reel 模式為 1080x1920 Reels 封面（兼顧個人頁 4:5/1:1 安全區）。"""
    project.output_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f"yt_thumbs_{project.theme_id}_"))

    try:
        for spec in project.thumbnails:
            default_w, default_h = (1080, 1920) if project.is_vertical else (1920, 1080)
            W = spec.width or default_w
            H = spec.height or default_h
            is_vert_thumb = H > W

            out_png = tmp / f"{spec.src_file}_{spec.timestamp}.png"
            vf = []
            if spec.hdr:
                vf.append("colorspace=all=bt709:iall=bt2020:fast=0,eq=gamma=0.92:saturation=1.12,format=rgb24")
            else:
                vf.append("format=rgb24")
            if spec.crop_sky and not is_vert_thumb:
                vf.append("scale=2208:1242:flags=lanczos,crop=1920:1080:(iw-1920)/2:(ih-1080)")
            else:
                vf.append(f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}")
            vf.append(project.thumb_color_grade)

            subprocess.run([
                FFMPEG_BIN, "-y", "-v", "error", "-ss", f"{spec.timestamp:.2f}",
                "-i", str(project.source_dir / spec.src_file), "-vframes", "1",
                "-vf", ",".join(vf), str(out_png)
            ], check=True)

            if spec.inpaint_spots:
                im_cv = cv2.imread(str(out_png))
                mask = np.zeros(im_cv.shape[:2], dtype=np.uint8)
                for sx, sy, sr in spec.inpaint_spots:
                    cv2.circle(mask, (sx, sy), sr, 255, -1)
                im_cv = cv2.inpaint(im_cv, mask, 15, cv2.INPAINT_TELEA)
                cv2.imwrite(str(out_png), im_cv)

            img = Image.open(out_png).convert("RGBA")

            if is_vert_thumb:
                # 直式 1080x1920 Reels 封面：上下柔和漸層＋文字置於 IG 4:5 個人頁安全區 (y: 285~1635) 下緣，保留中央主景完整透氣
                overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                px = overlay.load()
                for y in range(H):
                    ny = y / H
                    a_bot = max(0.0, (ny - 0.54) / 0.46) ** 1.25 * 225
                    a_top = max(0.0, (0.24 - ny) / 0.24) ** 1.6 * 110
                    a = int(min(228, max(a_bot, a_top)))
                    if a > 0:
                        for x in range(W):
                            px[x, y] = (10, 12, 16, a)
                img = Image.alpha_composite(img, overlay)

                cx = W // 2
                # 上方安全區膠囊徽章 (位於 4:5 格線頂緣內 y=320)
                has_cjk = any(ord(c) > 127 for c in spec.badge)
                b_font = ImageFont.truetype(FONT_SANS_CJK if has_cjk else FONT_HELV, 26, index=0 if has_cjk else 1)
                b_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                bd = ImageDraw.Draw(b_layer)
                tw = measure_tracked_text(bd, spec.badge, b_font, 3)
                pad_x, pad_y = 26, 13
                bx1 = int(cx - tw / 2 - pad_x)
                bx2 = int(cx + tw / 2 + pad_x)
                by = 320
                bd.rounded_rectangle([bx1, by, bx2, by + 30 + pad_y * 2], radius=12, fill=(10, 14, 22, 178), outline=spec.accent_rgba, width=3)
                draw_tracked_text(bd, spec.badge, b_font, 3, cx, by + pad_y - 2, (255, 255, 255, 250), align="center")
                img = Image.alpha_composite(img, b_layer)

                # 下安全區主副標區塊 (y=1330~1590，100% 落在 IG 4:5 個人頁格線安全區內且不遮擋主景建築)
                font_main = fit_font_size(FONT_MINCHO if spec.use_mincho else FONT_SANS_CJK, 0, spec.main_title, 108, 12, W * 0.84, min_size=56)
                font_sub = fit_font_size(FONT_SANS_CJK, 0, spec.sub_title, 44, 5, W * 0.84, min_size=28)
                font_en = fit_font_size(FONT_HELV, 1, spec.en_footer, 28, 6, W * 0.84, min_size=20)

                y_main, y_sub, y_en = 1330, 1468, 1554
                sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                sd = ImageDraw.Draw(sh)
                draw_tracked_text(sd, spec.main_title, font_main, 12, cx + 4, y_main + 4, (0, 0, 0, 235), align="center")
                draw_tracked_text(sd, spec.sub_title, font_sub, 5, cx + 3, y_sub + 3, (0, 0, 0, 225), align="center")
                draw_tracked_text(sd, spec.en_footer, font_en, 6, cx + 2, y_en + 2, (0, 0, 0, 215), align="center")
                sh = sh.filter(ImageFilter.GaussianBlur(radius=8))

                fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                fd = ImageDraw.Draw(fg)
                draw_tracked_text(fd, spec.main_title, font_main, 12, cx, y_main, (255, 255, 255, 255), align="center")
                draw_tracked_text(fd, spec.sub_title, font_sub, 5, cx, y_sub, spec.accent_rgba, align="center")
                fd.rectangle([cx - 64, y_en - 18, cx + 64, y_en - 15], fill=(255, 255, 255, 180))
                draw_tracked_text(fd, spec.en_footer, font_en, 6, cx, y_en, (240, 242, 246, 240), align="center")

                out_path = project.output_dir / spec.output_filename
                final = Image.alpha_composite(Image.alpha_composite(img, sh), fg).convert("RGB")
                final.save(out_path, "JPEG", quality=94, optimize=True)
                print(f"[完成] Reels 直式封面已輸出：{out_path} ({out_path.stat().st_size // 1024} KB)")
            else:
                # 橫式 1920x1080 YouTube 縮圖（維持原有規範）
                overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                px = overlay.load()
                for y in range(H):
                    ny = y / H
                    for x in range(W):
                        nx = x / W
                        a_bot = max(0.0, (ny - 0.42) / 0.58) ** 1.35 * 195
                        a_left = max(0.0, (0.62 - nx) / 0.62) ** 1.6 * 125
                        a_top = max(0.0, (0.20 - ny) / 0.20) ** 1.5 * 70
                        a = int(min(215, max(a_bot, a_left * 0.85) + a_top * 0.5))
                        if a > 0:
                            px[x, y] = (8, 12, 18, a)
                img = Image.alpha_composite(img, overlay)

                has_cjk = any(ord(c) > 127 for c in spec.badge)
                b_font = ImageFont.truetype(FONT_SANS_CJK if has_cjk else FONT_HELV, 28, index=0 if has_cjk else 1)
                b_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                bd = ImageDraw.Draw(b_layer)
                tw = sum(bd.textlength(ch, font=b_font) for ch in spec.badge) + 3 * max(0, len(spec.badge) - 1)
                bx, by, pad_x, pad_y = 76, 68, 26, 14
                bd.rounded_rectangle([bx, by, int(bx + tw + pad_x * 2), by + 32 + pad_y * 2], radius=10, fill=(10, 14, 22, 185), outline=spec.accent_rgba, width=3)
                draw_tracked_text(bd, spec.badge, b_font, 3, bx + pad_x, by + pad_y - 1, (255, 255, 255, 250), align="left")
                img = Image.alpha_composite(img, b_layer)

                font_main = ImageFont.truetype(FONT_MINCHO if spec.use_mincho else FONT_SANS_CJK, 114, index=0)
                font_sub = ImageFont.truetype(FONT_SANS_CJK, 50, index=0)
                font_en = ImageFont.truetype(FONT_HELV, 30, index=1)

                x0, y_main, y_sub, y_en = 76, 692, 838, 935
                sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                sd = ImageDraw.Draw(sh)
                draw_tracked_text(sd, spec.main_title, font_main, 8, x0 + 5, y_main + 5, (0, 0, 0, 230), align="left")
                draw_tracked_text(sd, spec.sub_title, font_sub, 4, x0 + 3, y_sub + 3, (0, 0, 0, 220), align="left")
                draw_tracked_text(sd, spec.en_footer, font_en, 6, x0 + 2, y_en + 2, (0, 0, 0, 210), align="left")
                sh = sh.filter(ImageFilter.GaussianBlur(radius=8))

                fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                fd = ImageDraw.Draw(fg)
                fd.rectangle([x0, y_sub + 6, x0 + 10, y_sub + 54], fill=spec.accent_rgba)
                draw_tracked_text(fd, spec.main_title, font_main, 8, x0, y_main, (255, 255, 255, 255), align="left")
                draw_tracked_text(fd, spec.sub_title, font_sub, 4, x0 + 28, y_sub, spec.accent_rgba, align="left")
                draw_tracked_text(fd, spec.en_footer, font_en, 6, x0, y_en, (235, 238, 242, 235), align="left")

                out_path = project.output_dir / spec.output_filename
                final = Image.alpha_composite(Image.alpha_composite(img, sh), fg).convert("RGB")
                final.save(out_path, "JPEG", quality=94, optimize=True)
                print(f"[完成] YouTube 縮圖已輸出：{out_path} ({out_path.stat().st_size // 1024} KB)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_theme_cli(project: ThemeProject):
    parser = argparse.ArgumentParser(description=f"影片主題算圖引擎：{project.title_main}")
    parser.add_argument("--edition", choices=[*project.editions.keys(), "all"], default="short", help="要算圖的版本 (例如 short / A / B / C / all)")
    parser.add_argument("--output-dir", type=Path, default=None, help=f"自訂輸出資料夾路徑 (預設：{project.output_dir})")
    parser.add_argument("--source-dir", type=Path, default=None, help=f"自訂原始素材資料夾路徑 (預設：{project.source_dir})")
    parser.add_argument("--music-dir", type=str, default=None, help=f"自訂配樂庫資料夾路徑，若傳入 'none' 則不使用背景音樂 (預設：{project.music_dir})")
    parser.add_argument("--no-music", action="store_true", help="不使用背景音樂，100%% 保留原始影片環境音")
    parser.add_argument("--thumbnails", action="store_true", help="產出該主題縮圖（橫式 1920x1080 YouTube 縮圖／直式 1080x1920 Reels 封面）")
    parser.add_argument("--only-thumbnails", action="store_true", help="僅產出縮圖／封面，不進行影片算圖")
    parser.add_argument("--clean-cache", action="store_true", help="算圖完成後清除中繼片段快取")
    args = parser.parse_args()

    if args.output_dir is not None:
        project.output_dir = args.output_dir.expanduser()
    if args.source_dir is not None:
        project.source_dir = args.source_dir.expanduser()
    if args.no_music or (args.music_dir is not None and args.music_dir.strip().lower() in ("", "none", "null", "false")):
        project.music_dir = None
    elif args.music_dir is not None:
        project.music_dir = Path(args.music_dir).expanduser()

    if args.only_thumbnails:
        render_thumbnails(project)
        return

    keys = list(project.editions.keys()) if args.edition == "all" else [args.edition]
    for i, k in enumerate(keys):
        keep = True if (i < len(keys) - 1 or not args.clean_cache) else False
        render_edition(project, k, keep_cache=keep)

    if args.thumbnails:
        render_thumbnails(project)
