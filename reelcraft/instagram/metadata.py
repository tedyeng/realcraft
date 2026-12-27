"""Instagram Reels metadata validation, companion video resolution, `thumb_offset`, and cover strip generator."""

import hashlib
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from reelcraft.models import (
    FADE_IN_SEC,
    FADE_OUT_SEC,
    FFMPEG_BIN,
    FONT_HELV,
    REPO_ROOT,
    ThemeProject,
    use_software_encode,
)
from reelcraft.publish_common import probe_video_details

DEFAULT_THUMB_OFFSET_MS = 3000
MAX_CAPTION_LEN = 2200
MAX_HASHTAGS = 30
MIN_DURATION_SEC = 3.0
MAX_DURATION_SEC = 900.0

IG_WARN_MAX_WIDTH = 1920
IG_WARN_MAX_BITRATE = 25_000_000
IG_WARN_MAX_BYTES = 300 * 1024 * 1024

DEFAULT_OPTIMIZED_CACHE_DIR = Path.home() / ".cache" / "reelcraft" / "instagram" / "optimized"

IG_AUTO_OPTIMIZE_MAX_BYTES = 28 * 1024 * 1024
IG_AUTO_OPTIMIZE_MAX_BITRATE = 12_000_000

IG_1080P60_MAX_DURATION_SEC = 42.0
IG_1080P30_MAX_DURATION_SEC = 48.0
IG_TARGET_BYTES_1080P60 = 24 * 1024 * 1024
IG_TARGET_BYTES_1080P30 = 18 * 1024 * 1024
IG_TARGET_BYTES_720P30 = 15 * 1024 * 1024

SUPPORTED_VIDEO_CODECS = ("h264", "hevc")
SUPPORTED_AUDIO_CODECS = ("aac",)

_HASHTAG_RE = re.compile(r"(?<!\w)#[^\s#]+")


def resolve_ig_video_path(
    project: ThemeProject,
    ed_key: str,
    *,
    video_path: Optional[Path] = None,
    prefer_4k: bool = False,
) -> Tuple[Path, Optional[str]]:
    """Resolve the video path for an Instagram Reel upload.

    Defaults to the native `_1080p.mp4` companion file produced by `renderer.py`
    (verified against Meta's rupload API). Falls back to `_4K.mp4` with a warning
    if `_1080p.mp4` is missing. Set `prefer_4k=True` to explicitly select `_4K.mp4`.
    """
    if video_path is not None:
        return Path(video_path).expanduser(), None

    ed = project.editions[ed_key]
    p_1080 = project.output_dir / f"{ed.output_stem}_1080p.mp4"
    p_4k = project.output_dir / f"{ed.output_stem}_4K.mp4"

    if prefer_4k:
        return p_4k, None
    if p_1080.is_file():
        return p_1080, None
    if p_4k.is_file():
        warn = (
            f"找不到建議的 1080p 直傳版 ({p_1080.name})，暫時回退使用 4K 檔 ({p_4k.name})；"
            "Meta 實測會拒收 4K HEVC，建議重新算圖產出 `_1080p.mp4`。"
        )
        return p_4k, warn
    return p_1080, None


def parse_thumb_offset_ms(raw: Optional[object], duration_sec: float) -> int:
    """Parse `--thumb-offset` (`4.5s`, `4500ms`, or `4500`) into integer milliseconds within video duration."""
    duration_ms = int(round(float(duration_sec) * 1000.0))
    if duration_ms <= 0:
        raise ValueError(f"影片長度無效：{duration_sec}")

    if raw is None or not str(raw).strip():
        safe_default = int(round(max(DEFAULT_THUMB_OFFSET_MS, (FADE_IN_SEC + 0.5) * 1000.0)))
        return min(safe_default, max(0, duration_ms - 500))

    text = str(raw).strip().lower()
    try:
        if text.endswith("ms"):
            ms = int(round(float(text[:-2].strip())))
        elif text.endswith("s"):
            ms = int(round(float(text[:-1].strip()) * 1000.0))
        else:
            ms = int(text)
    except ValueError as exc:
        raise ValueError(f"thumb_offset 格式無效（請使用如 4.5s、4500ms 或 4500，收到：{raw!r}）。") from exc

    if ms < 0 or ms >= duration_ms:
        raise ValueError(f"thumb_offset 必須介於 0 與 {duration_ms - 1} ms 之間（收到：{raw!r}）。")
    return ms


def count_hashtags(caption: str) -> int:
    """Count Instagram hashtags in a caption."""
    return len(_HASHTAG_RE.findall(caption or ""))


def validate_ig_upload_request(meta: dict, *, allow_preview: bool = False) -> Dict[str, object]:
    """Inspect video and caption against Instagram Reels requirements.

    Returns `{"ok": bool, "errors": [...], "warnings": [...], "probe": dict|None, "thumb_offset_ms": int|None}`.
    """
    errors: List[str] = []
    warnings: List[str] = []
    probe: Optional[Dict[str, object]] = None
    thumb_offset_ms: Optional[int] = None

    fallback_warn = meta.get("video_resolution_warning")
    if fallback_warn:
        warnings.append(str(fallback_warn))

    raw_video_path = meta.get("video_path")
    video_path = Path(raw_video_path).expanduser() if raw_video_path is not None else None
    if video_path is None or not video_path.is_file():
        errors.append(f"找不到要上傳的影片檔案：{video_path}")
    else:
        is_preview_file = "_PREVIEW" in video_path.stem.upper() or bool(meta.get("is_preview"))
        if is_preview_file and not allow_preview:
            errors.append(
                f"偵測到預覽版檔案（{video_path.name}）；預設阻擋上傳至 Instagram，如確定要上傳請明確加上 `--allow-preview`。"
            )
        try:
            probe = probe_video_details(video_path)
        except Exception as exc:
            errors.append(f"影片探測失敗：{exc}")

    if probe is not None:
        width = int(probe.get("width") or 0)
        height = int(probe.get("height") or 0)
        duration = float(probe.get("duration") or 0.0)
        video_codec = probe.get("video_codec")
        audio_codec = probe.get("audio_codec")
        pix_fmt = probe.get("pix_fmt")
        bit_rate = probe.get("bit_rate")
        file_size = probe.get("file_size")
        has_faststart = probe.get("has_faststart")

        if width <= 0 or height <= 0:
            errors.append(f"影片解析度無效：{width}x{height}")
        elif width >= height:
            errors.append(
                f"Instagram Reels 僅支援直式影片（9:16），目前為 {width}x{height}；若為橫式影片請改用 `--platform yt`。"
            )

        if duration < MIN_DURATION_SEC:
            errors.append(f"影片長度過短（{duration:.2f}s），Instagram Reels 最少需要 {MIN_DURATION_SEC:.0f}s。")
        elif duration > MAX_DURATION_SEC:
            errors.append(f"影片長度過長（{duration:.1f}s），Instagram Reels 上限為 {MAX_DURATION_SEC:.0f}s。")

        try:
            raw_offset = meta.get("thumb_offset_ms") if meta.get("thumb_offset_ms") is not None else meta.get("thumb_offset")
            thumb_offset_ms = parse_thumb_offset_ms(raw_offset, duration)
        except ValueError as exc:
            errors.append(str(exc))

        if width > IG_WARN_MAX_WIDTH:
            warnings.append(
                f"影片水平寬度為 {width}px，超過 Meta 文件上限 {IG_WARN_MAX_WIDTH}px；"
                "實測 4K HEVC 會遭拒收，建議改用 `_1080p.mp4` 伴隨檔。"
            )
        if isinstance(bit_rate, int) and bit_rate > IG_WARN_MAX_BITRATE:
            warnings.append(
                f"視訊碼率約 {bit_rate / 1_000_000:.1f} Mbps，超過 Meta 建議上限 {IG_WARN_MAX_BITRATE // 1_000_000} Mbps。"
            )
        if isinstance(file_size, int) and file_size > IG_WARN_MAX_BYTES:
            warnings.append(
                f"檔案大小約 {file_size / (1024 * 1024):.1f} MB，超過標準上限 {IG_WARN_MAX_BYTES // (1024 * 1024)} MB。"
            )
        if has_faststart is False:
            warnings.append(
                "偵測到 MP4 `moov` atom 位於 `mdat` 之後（非 faststart），上傳 `rupload` 容易觸發 ProcessingFailedError。"
            )
        if video_codec and str(video_codec).lower() not in SUPPORTED_VIDEO_CODECS:
            warnings.append(f"視訊編碼 `{video_codec}` 非建議格式（建議 h264 或 hevc）。")
        if pix_fmt and str(pix_fmt).lower() != "yuv420p":
            warnings.append(f"像素格式 `{pix_fmt}` 非 `yuv420p`，可能影響轉檔相容性。")
        if audio_codec and str(audio_codec).lower() not in SUPPORTED_AUDIO_CODECS:
            warnings.append(f"音訊編碼 `{audio_codec}` 非建議格式（建議 aac）。")

    caption = str(meta.get("caption") or "")
    if len(caption) > MAX_CAPTION_LEN:
        errors.append(f"Instagram 文案長度 {len(caption)} 字元，超過上限 {MAX_CAPTION_LEN} 字元。")
    n_tags = count_hashtags(caption)
    if n_tags > MAX_HASHTAGS:
        warnings.append(f"Instagram Hashtag 數量 {n_tags} 個，超過建議上限 {MAX_HASHTAGS} 個。")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "probe": probe,
        "thumb_offset_ms": thumb_offset_ms,
    }


def compute_cover_strip_timestamps(duration_sec: float, count: int = 6) -> List[float]:
    """Compute evenly spaced candidate cover timestamps avoiding head fade-in and tail fade-out."""
    dur = float(duration_sec)
    if dur <= 0.4:
        return [round(max(0.0, dur * 0.5), 2)]

    start = max(FADE_IN_SEC + 0.3, 0.5)
    if start >= dur - 0.3:
        start = max(0.1, dur * 0.2)

    if dur > 8.0:
        end = max(start + 0.5, dur - FADE_OUT_SEC - 0.3)
    else:
        end = max(start, dur - 0.5)
    end = min(end, max(start, dur - 0.1))

    eff_count = max(1, min(int(count), int(math.floor(dur)) or 1))
    if eff_count == 1 or end <= start:
        return [round(start, 2)]

    step = (end - start) / float(eff_count - 1)
    result: List[float] = []
    for i in range(eff_count):
        ts = round(start + step * i, 2)
        if not result or ts > result[-1]:
            result.append(ts)
    return result


def _extract_frame_jpg(video_path: Path, timestamp_sec: float, out_path: Path) -> None:
    """Extract a single frame JPEG at `timestamp_sec` via ffmpeg."""
    subprocess.run(
        [
            FFMPEG_BIN, "-y", "-v", "error",
            "-ss", f"{timestamp_sec:.2f}",
            "-i", str(video_path),
            "-vframes", "1", "-q:v", "3",
            str(out_path),
        ],
        check=True,
    )


def _draw_dashed_hline(draw: ImageDraw.ImageDraw, x0: int, x1: int, y: int, color: Tuple[int, int, int], dash: int = 8) -> None:
    x = x0
    while x < x1:
        draw.line([(x, y), (min(x + dash, x1), y)], fill=color, width=1)
        x += dash * 2


def generate_cover_strip(
    video_path: Path,
    duration_sec: float,
    *,
    output_path: Optional[Path] = None,
    count: int = 6,
    tile_width: int = 270,
) -> Path:
    """Generate a labeled horizontal contact strip JPG of candidate `thumb_offset` frames."""
    src = Path(video_path).expanduser()
    out = Path(output_path).expanduser() if output_path else (REPO_ROOT / "tmp" / f"ig_cover_strip_{src.stem}.jpg")
    out.parent.mkdir(parents=True, exist_ok=True)

    timestamps = compute_cover_strip_timestamps(duration_sec, count=count)
    label_h = 36
    gap = 8
    pad = 12

    try:
        font = ImageFont.truetype(FONT_HELV, 16)
    except OSError:
        font = ImageFont.load_default()

    tiles: List[Tuple[float, Image.Image]] = []
    tile_height = int(round(tile_width * 16 / 9))

    with tempfile.TemporaryDirectory(prefix="ig_cover_strip_") as tmp_dir:
        tmp = Path(tmp_dir)
        for idx, ts in enumerate(timestamps):
            frame_path = tmp / f"frame_{idx:02d}.jpg"
            _extract_frame_jpg(src, ts, frame_path)
            with Image.open(frame_path) as raw_im:
                im = raw_im.convert("RGB")
                w, h = im.size
                tile_h = max(1, int(round(tile_width * (h / float(w))))) if w > 0 else tile_height
                tile_height = tile_h
                resized = im.resize((tile_width, tile_h), Image.Resampling.LANCZOS)

            draw = ImageDraw.Draw(resized)
            # Subtle 4:5 (amber) and 1:1 (cyan) center safe-zone guides matching IG profile grid crops
            for ratio, color in ((4 / 5, (255, 210, 90)), (1.0, (120, 220, 255))):
                crop_h = int(round(tile_width / ratio))
                if crop_h < tile_height:
                    y_top = (tile_height - crop_h) // 2
                    y_bot = y_top + crop_h
                    _draw_dashed_hline(draw, 0, tile_width, y_top, color)
                    _draw_dashed_hline(draw, 0, tile_width, y_bot, color)

            tiles.append((ts, resized))

    sheet_w = pad * 2 + len(tiles) * tile_width + max(0, len(tiles) - 1) * gap
    sheet_h = pad * 2 + tile_height + label_h
    canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)

    for idx, (ts, tile) in enumerate(tiles):
        x = pad + idx * (tile_width + gap)
        canvas.paste(tile, (x, pad))
        ms = int(round(ts * 1000.0))
        label = f"{ts:.1f}s ({ms}ms)"
        draw.text((x + 6, pad + tile_height + 9), label, fill=(235, 238, 245), font=font)

    canvas.save(out, format="JPEG", quality=88)
    return out


def select_ig_transcode_profile(duration_sec: float) -> Dict[str, object]:
    """Select the live-verified 3-tier `rupload` encoding profile based on Reel duration."""
    dur = float(duration_sec or 0.0)
    if dur <= IG_1080P60_MAX_DURATION_SEC:
        return {
            "label": "1080p60",
            "width": 1080,
            "height": 1920,
            "fps": None,
            "level": "4.2",
            "target_bytes": IG_TARGET_BYTES_1080P60,
            "min_kbps": 3200,
            "max_kbps": 8000,
        }
    if dur <= IG_1080P30_MAX_DURATION_SEC:
        return {
            "label": "1080p30",
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "level": "4.1",
            "target_bytes": IG_TARGET_BYTES_1080P30,
            "min_kbps": 2200,
            "max_kbps": 4500,
        }
    return {
        "label": "720p30",
        "width": 720,
        "height": 1280,
        "fps": 30,
        "level": "3.1",
        "target_bytes": IG_TARGET_BYTES_720P30,
        "min_kbps": 1500,
        "max_kbps": 2800,
    }


def needs_ig_upload_optimization(probe: dict) -> Tuple[bool, List[str]]:
    """Return `(should_optimize, reasons)` to avoid Meta `rupload` 30–35s timeout walls."""
    reasons: List[str] = []
    width = int(probe.get("width") or 0)
    duration = float(probe.get("duration") or 0.0)
    fps = probe.get("fps")
    file_size = probe.get("file_size")
    bit_rate = probe.get("bit_rate")
    has_faststart = probe.get("has_faststart")
    video_codec = str(probe.get("video_codec") or "").lower()

    if width > IG_WARN_MAX_WIDTH:
        reasons.append(f"寬度 {width}px > {IG_WARN_MAX_WIDTH}px")
    if isinstance(file_size, int) and file_size > IG_AUTO_OPTIMIZE_MAX_BYTES:
        reasons.append(f"檔案 {file_size / (1024 * 1024):.1f} MB > {IG_AUTO_OPTIMIZE_MAX_BYTES // (1024 * 1024)} MB")
    if isinstance(bit_rate, int) and bit_rate > IG_AUTO_OPTIMIZE_MAX_BITRATE:
        reasons.append(f"碼率 {bit_rate / 1_000_000:.1f} Mbps > {IG_AUTO_OPTIMIZE_MAX_BITRATE // 1_000_000} Mbps")
    if duration > IG_1080P60_MAX_DURATION_SEC and isinstance(fps, (int, float)) and fps > 31.0:
        reasons.append(f"片長 {duration:.1f}s > 42s 且 {fps:.0f}fps（需降 30fps）")
    if duration > IG_1080P30_MAX_DURATION_SEC and width > 720:
        reasons.append(f"片長 {duration:.1f}s > 48s 且寬度 {width}px（需降 720p30）")
    if has_faststart is False:
        reasons.append("非 faststart (moov 在 mdat 後)")
    if video_codec and video_codec != "h264":
        reasons.append(f"編碼 {video_codec} != h264")
    return bool(reasons), reasons


def build_ig_transcode_command(src_path: Path, probe: dict, out_path: Path) -> List[str]:
    """Build FFmpeg command producing a fast-uploading H.264 `+faststart` copy via the 3-tier ladder."""
    duration = max(1.0, float(probe.get("duration") or 1.0))
    width = int(probe.get("width") or 0)
    height = int(probe.get("height") or 0)
    prof = select_ig_transcode_profile(duration)

    target_w = int(prof["width"])
    target_h = int(prof["height"])
    target_fps = prof["fps"]
    target_bytes = int(prof["target_bytes"])
    min_kbps = int(prof["min_kbps"])
    max_kbps = int(prof["max_kbps"])
    level = str(prof["level"])

    target_kbps = min(max_kbps, max(min_kbps, int((target_bytes * 8) / (duration * 1000.0)) - 160))
    maxrate_kbps = int(round(target_kbps * 1.25))
    bufsize_kbps = target_kbps * 2

    use_sw = use_software_encode()
    cmd: List[str] = [FFMPEG_BIN, "-y", "-v", "error"]
    if not use_sw:
        cmd.extend(["-hwaccel", "videotoolbox"])
    cmd.extend(["-i", str(src_path)])

    vf_filters: List[str] = []
    if width != target_w or height != target_h:
        vf_filters.append(f"scale={target_w}:{target_h}:flags=lanczos")
    if target_fps is not None:
        vf_filters.append(f"fps={target_fps}")
    if vf_filters:
        cmd.extend(["-vf", ",".join(vf_filters)])

    if use_sw:
        cmd.extend([
            "-c:v", "libx264", "-preset", "veryfast",
            "-b:v", f"{target_kbps}k", "-maxrate", f"{maxrate_kbps}k", "-bufsize", f"{bufsize_kbps}k",
        ])
    else:
        cmd.extend([
            "-c:v", "h264_videotoolbox",
            "-b:v", f"{target_kbps}k", "-maxrate", f"{maxrate_kbps}k", "-bufsize", f"{bufsize_kbps}k",
        ])

    cmd.extend([
        "-profile:v", "high", "-level", level, "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
        "-movflags", "+faststart",
        str(out_path),
    ])
    return cmd


def optimized_upload_cache_path(
    src_path: Path,
    file_fingerprint: str,
    profile_label: str,
    cache_dir: Path = DEFAULT_OPTIMIZED_CACHE_DIR,
) -> Path:
    """Return a deterministic cache path for an auto-optimized IG upload MP4."""
    safe_label = re.sub(r"[^a-zA-Z0-9_-]+", "", str(profile_label or "opt")) or "opt"
    raw_key = f"{Path(src_path).resolve()}::{file_fingerprint}::{safe_label}"
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:24]
    return Path(cache_dir).expanduser() / f"opt_{digest}_{safe_label}.mp4"


def transcode_for_ig_upload(src_path: Path, probe: dict, out_path: Path) -> Path:
    """Atomically transcode a Reel into a lightweight H.264 `+faststart` MP4 for IG `rupload`."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out.with_name(f".{out.stem}.tmp{out.suffix}")
    try:
        cmd = build_ig_transcode_command(Path(src_path), probe, tmp_out)
        subprocess.run(cmd, check=True)
        os.replace(tmp_out, out)
    except Exception:
        tmp_out.unlink(missing_ok=True)
        raise
    return out
