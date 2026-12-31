"""Core data models, constants, and clip helpers for ReelCraft."""

import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

REPO_ROOT = Path(__file__).resolve().parent.parent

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

CACHE_SCHEMA_VERSION = 1


def use_software_encode() -> bool:
    """判斷是否改用軟體編碼器（REELCRAFT_SOFTWARE_ENCODE=1 或非 macOS 平台）。"""
    env_val = os.environ.get("REELCRAFT_SOFTWARE_ENCODE", "").strip().lower()
    if env_val in ("1", "true", "yes", "on"):
        return True
    if env_val in ("0", "false", "no", "off"):
        return False
    return sys.platform != "darwin"


def _double_bitrate(bitrate: str) -> str:
    """回傳 2× 目標碼率字串供 libx264 VBV `-bufsize` 使用（例如 `45M` -> `90M`）。"""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([kKmMgG]?)\s*", str(bitrate))
    if not m:
        return str(bitrate)
    val = float(m.group(1)) * 2.0
    unit = m.group(2)
    num_str = str(int(val)) if val.is_integer() else f"{val:g}"
    return f"{num_str}{unit}"


def video_encoder_args(
    *,
    bitrate: str = "45M",
    preview: bool = False,
    software: Optional[bool] = None,
) -> List[str]:
    """回傳 FFmpeg 視訊編碼參數（macOS 預設 VideoToolbox；Linux 或軟體模式自動使用 libx264）。"""
    use_sw = use_software_encode() if software is None else bool(software)
    if use_sw:
        return [
            "-c:v", "libx264",
            "-preset", "veryfast" if preview else "medium",
            "-crf", "23" if preview else "18",
            "-maxrate", bitrate,
            "-bufsize", _double_bitrate(bitrate),
        ]
    if preview:
        return ["-c:v", "h264_videotoolbox", "-b:v", bitrate, "-profile:v", "high"]
    return ["-c:v", "hevc_videotoolbox", "-b:v", bitrate, "-tag:v", "hvc1"]


def beats(n_beats: float, bpm: float = 110.0, xfade_compensate: float = 0.0) -> float:
    """將音樂拍數 (beats) 依指定 BPM 自動換算為精準秒數（可選擇性加上轉場補償秒數）。"""
    return round(float(n_beats) * (60.0 / float(bpm)) + float(xfade_compensate), 2)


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
    pan_x: Optional[float] = None,
    pan_y: Optional[float] = None,
    exposure: Optional[str] = None,
    caption: Optional[Tuple[str, float]] = None,
    beat_anchor: Optional[float] = None,
    ambient: Optional[float] = None,
    mute: bool = False,
    duck_bgm: Optional[Union[bool, float]] = None,
    lut: Optional[str] = None,
    stabilize: bool = False,
    speed: float = 1.0,
    motion: Optional[str] = None,
    motion_ease: str = "smoothstep",
    motion_amount: Optional[float] = None,
    person_safe: bool = False,
    safe_boxes: Optional[List[Tuple[float, float, float, float]]] = None,
    diptych_mate: Optional[str] = None,
    card_theme: Optional[str] = None,
    deinterlace: str = "auto",
) -> dict:
    """定義單一分鏡片段的通用輔助函式（支援 beat_anchor 自動對拍、ambient/mute 分鏡原音、pan_x/pan_y 連續構圖、speed 變速、.cube lut、自適應人物零裁切運鏡與自動去交錯）。"""
    item = {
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
        "pan_x": pan_x,
        "pan_y": pan_y,
        "exposure": exposure,
        "caption": caption,
        "beat_anchor": beat_anchor,
        "ambient": ambient,
        "mute": mute,
        "duck_bgm": duck_bgm,
        "lut": lut,
        "stabilize": stabilize,
        "speed": speed,
    }
    if motion is not None:
        item["motion"] = motion
    if motion_ease != "smoothstep":
        item["motion_ease"] = motion_ease
    if motion_amount is not None:
        item["motion_amount"] = motion_amount
    if person_safe:
        item["person_safe"] = True
    if safe_boxes is not None:
        item["safe_boxes"] = safe_boxes
    if diptych_mate is not None:
        item["diptych_mate"] = diptych_mate
    if card_theme is not None:
        item["card_theme"] = card_theme
    if deinterlace != "auto":
        item["deinterlace"] = deinterlace
    return item


@dataclass
class YouTubePublishSpec:
    title: Optional[str] = None
    description: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    category_id: str = "19"  # Travel & Events
    default_language: str = "zh-Hant"
    privacy_status: str = "private"
    made_for_kids: bool = False
    playlist: Optional[str] = None
    thumbnail_filename: Optional[str] = None
    recording_date: Optional[str] = None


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
    bgm_loudnorm: bool = False
    bgm_duck_ratio: float = 0.68
    audio_ramp_sec: float = 0.0
    bgm_fade_out_sec: Optional[float] = None
    bgm_fade_out_curve: str = "tri"
    subtitles: List[Tuple[str, float, float]] = field(default_factory=list)
    custom_outro_video: Optional[Path] = None
    custom_outro_trans: str = "fadeblack"
    custom_outro_trans_dur: float = 0.60
    custom_intro_video: Optional[Path] = None
    custom_intro_trans: str = "fadeblack"
    custom_intro_trans_dur: float = 0.60
    custom_intro_skip_title: bool = True
    youtube: Optional[YouTubePublishSpec] = None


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
    edition: Optional[str] = None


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
    intro_dim_fade_out_start: Optional[float] = None
    intro_dim_fade_out_sec: Optional[float] = None
    scene_xfade_sec: Optional[float] = None
    fade_in_sec: Optional[float] = None
    fade_out_sec: Optional[float] = None
    title_start_sec: Optional[float] = None
    title_fade_in_sec: Optional[float] = None
    title_fade_out_start: Optional[float] = None
    title_fade_out_sec: Optional[float] = None
    title_y_ratio: Optional[float] = None
    outro_dur_sec: Optional[float] = None
    outro_black_hold_sec: float = 0.0
    outro_fade_in_sec: Optional[float] = None
    outro_fade_out_sec: Optional[float] = None
    outro_font_scale: float = 1.0
    caption_x_ratio: float = 0.05  # 1080p 寬度對應 x=54px
    caption_y_ratio: float = 0.655
    caption_font_scale: float = 1.0
    caption_bg_alpha: int = 178
    grain_strength: int = 3
    auto_contrast: bool = True
    title_style: str = "classic_center"  # classic_center | outdoor_hud | kinetic_watermark | magazine_editorial | vertical_stamp
    title_badge: Optional[str] = None
    title_stats: List[Tuple[str, str]] = field(default_factory=list)
    title_watermark: Optional[str] = None
    title_seal: str = "旅"
    title_accent_rgba: Tuple[int, int, int, int] = (255, 105, 97, 255)
    title_scrim_alpha: float = 0.0
    lut: Optional[str] = None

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
