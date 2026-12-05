"""ReelCraft modular video curation and 4K rendering engine."""

__version__ = "2.3.0"

from reelcraft.audio import (
    build_dynamic_audio_filters,
    build_music_bed,
    detect_bgm_beats,
)
from reelcraft.cache import (
    build_clip_cache_key,
    build_clip_vf,
    escape_ffmpeg_filter_path,
    get_cached_clip,
    measure_region_luma,
    probe_stream_info,
    resolve_lut_path,
)
from reelcraft.cli import main, run_theme_cli
from reelcraft.models import (
    BAR_H,
    CACHE_SCHEMA_VERSION,
    FADE_IN_SEC,
    FADE_OUT_SEC,
    FFMPEG_BIN,
    FFPROBE_BIN,
    FONT_HELV,
    FONT_MINCHO,
    FONT_SANS_CJK,
    REPO_ROOT,
    SCENE_XFADE_SEC,
    TARGET_FPS,
    TARGET_HEIGHT,
    TARGET_WIDTH,
    EditionSpec,
    ThemeProject,
    ThumbnailSpec,
    beats,
    clip,
)
from reelcraft.overlays import (
    create_lower_left_caption_png,
    create_main_title_png,
    create_outro_png,
    draw_tracked_text,
    fit_font_size,
    measure_tracked_text,
    save_tight_overlay_png,
)
from reelcraft.renderer import render_edition
from reelcraft.thumbnails import build_thumbnail_gradient_overlay, render_thumbnails
from reelcraft.timeline import (
    compute_timeline_plan,
    format_youtube_chapters,
    sync_theme_timeline_doc,
)

__all__ = [
    "__version__",
    "BAR_H",
    "CACHE_SCHEMA_VERSION",
    "EditionSpec",
    "FADE_IN_SEC",
    "FADE_OUT_SEC",
    "FFMPEG_BIN",
    "FFPROBE_BIN",
    "FONT_HELV",
    "FONT_MINCHO",
    "FONT_SANS_CJK",
    "REPO_ROOT",
    "SCENE_XFADE_SEC",
    "TARGET_FPS",
    "TARGET_HEIGHT",
    "TARGET_WIDTH",
    "ThemeProject",
    "ThumbnailSpec",
    "beats",
    "build_clip_cache_key",
    "build_clip_vf",
    "build_dynamic_audio_filters",
    "build_music_bed",
    "build_thumbnail_gradient_overlay",
    "clip",
    "compute_timeline_plan",
    "create_lower_left_caption_png",
    "create_main_title_png",
    "create_outro_png",
    "detect_bgm_beats",
    "draw_tracked_text",
    "escape_ffmpeg_filter_path",
    "fit_font_size",
    "format_youtube_chapters",
    "get_cached_clip",
    "main",
    "measure_region_luma",
    "measure_tracked_text",
    "probe_stream_info",
    "render_edition",
    "render_thumbnails",
    "resolve_lut_path",
    "run_theme_cli",
    "save_tight_overlay_png",
    "sync_theme_timeline_doc",
]
