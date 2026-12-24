"""Vectorized thumbnail gradient overlays and thumbnail rendering for ReelCraft."""

import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from reelcraft.contrast import audit_region_contrast
from reelcraft.models import (
    FFMPEG_BIN,
    FONT_HELV,
    FONT_MINCHO,
    FONT_SANS_CJK,
    ThemeProject,
)
from reelcraft.overlays import draw_tracked_text, fit_font_size, load_truetype_font, measure_tracked_text


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}


def build_thumbnail_gradient_overlay(width: int, height: int, is_vertical: bool) -> Image.Image:
    """以 NumPy 向量化運算產生縮圖暗角漸層 RGBA 遮罩（誤差 <= 1 且較純 Python 迴圈快數十倍）。"""
    if width <= 0 or height <= 0:
        raise ValueError(f"縮圖寬高必須為正整數，收到：{width}x{height}")

    arr = np.empty((height, width, 4), dtype=np.uint8)
    ny = np.arange(height, dtype=np.float32) / np.float32(height)

    if is_vertical:
        a_bot = np.maximum(0.0, (ny - 0.54) / 0.46) ** 1.25 * 225.0
        a_top = np.maximum(0.0, (0.24 - ny) / 0.24) ** 1.6 * 110.0
        alpha_1d = np.minimum(228.0, np.maximum(a_bot, a_top)).astype(np.uint8)
        mask_1d = (alpha_1d > 0).view(np.uint8)[:, None]
        arr[:, :, 0] = mask_1d * np.uint8(10)
        arr[:, :, 1] = mask_1d * np.uint8(12)
        arr[:, :, 2] = mask_1d * np.uint8(16)
        arr[:, :, 3] = alpha_1d[:, None]
    else:
        nx = np.arange(width, dtype=np.float32) / np.float32(width)
        a_bot_1d = np.maximum(0.0, (ny - 0.42) / 0.58) ** 1.35 * 195.0
        a_left_1d = (np.maximum(0.0, (0.62 - nx) / 0.62) ** 1.6 * 125.0) * 0.85
        a_top_1d = (np.maximum(0.0, (0.20 - ny) / 0.20) ** 1.5 * 70.0) * 0.5
        alpha = np.minimum(215.0, np.maximum(a_bot_1d[:, None], a_left_1d[None, :]) + a_top_1d[:, None]).astype(np.uint8)
        mask = (alpha > 0).view(np.uint8)
        np.multiply(mask, np.uint8(8), out=arr[:, :, 0])
        np.multiply(mask, np.uint8(12), out=arr[:, :, 1])
        np.multiply(mask, np.uint8(18), out=arr[:, :, 2])
        arr[:, :, 3] = alpha

    return Image.fromarray(arr)


def _report_thumbnail_contrast(
    filename: str,
    bg_img: Image.Image,
    checks: list,
) -> None:
    """在縮圖文字合成前對底圖漸層區執行 WCAG 2.1 對比預檢，輸出資訊型報告不中斷算圖。"""
    bg_rgb = np.asarray(bg_img.convert("RGB"))
    for label, box, text_rgb, large_text in checks:
        try:
            res = audit_region_contrast(bg_rgb, box, text_rgb, large_text=large_text)
        except ValueError:
            continue
        status = "PASS" if res["passed"] else "WARN"
        detail = f"median={res['median']:.2f}, p15={res['p15']:.2f}, bg_std={res['bg_std']:.3f}"
        if not res["passed"] and res["reasons"]:
            detail = f"{detail} ({'; '.join(res['reasons'])})"
        print(f"  [對比預檢] {filename} ({label}): {status} | {detail}", flush=True)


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

            src_path = Path(spec.src_file) if Path(spec.src_file).is_absolute() else (project.source_dir / spec.src_file)
            out_png = tmp / f"{src_path.stem}_{spec.timestamp}.png"
            vf = []
            is_image = src_path.suffix.lower() in IMAGE_SUFFIXES
            if spec.hdr and not is_image:
                vf.append("colorspace=all=bt709:iall=bt2020:fast=0,eq=gamma=0.92:saturation=1.12,format=rgb24")
            else:
                vf.append("format=rgb24")
            if spec.crop_sky and not is_vert_thumb:
                vf.append("scale=2208:1242:flags=lanczos,crop=1920:1080:(iw-1920)/2:(ih-1080)")
            else:
                vf.append(f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}")
            vf.append(project.thumb_color_grade)

            if is_image:
                oriented_png = tmp / f"oriented_{src_path.stem}_{spec.timestamp}.png"
                with Image.open(src_path) as raw_im:
                    ImageOps.exif_transpose(raw_im).convert("RGB").save(oriented_png, format="PNG")
                subprocess.run([
                    FFMPEG_BIN, "-y", "-v", "error",
                    "-i", str(oriented_png), "-vframes", "1",
                    "-vf", ",".join(vf), str(out_png),
                ], check=True)
            else:
                subprocess.run([
                    FFMPEG_BIN, "-y", "-v", "error", "-ss", f"{spec.timestamp:.2f}",
                    "-i", str(src_path), "-vframes", "1",
                    "-vf", ",".join(vf), str(out_png),
                ], check=True)

            if spec.inpaint_spots:
                im_cv = cv2.imread(str(out_png))
                mask = np.zeros(im_cv.shape[:2], dtype=np.uint8)
                for sx, sy, sr in spec.inpaint_spots:
                    cv2.circle(mask, (sx, sy), sr, 255, -1)
                im_cv = cv2.inpaint(im_cv, mask, 15, cv2.INPAINT_TELEA)
                cv2.imwrite(str(out_png), im_cv)

            img = Image.open(out_png).convert("RGBA")
            overlay = build_thumbnail_gradient_overlay(W, H, is_vertical=is_vert_thumb)
            img = Image.alpha_composite(img, overlay)

            if is_vert_thumb:
                # 直式 1080x1920 Reels 封面：上下柔和漸層＋文字置於 IG 4:5 個人頁安全區 (y: 285~1635) 下緣，保留中央主景完整透氣
                cx = W // 2
                has_cjk = any(ord(c) > 127 for c in spec.badge)
                b_font = load_truetype_font(FONT_SANS_CJK if has_cjk else FONT_HELV, 26, index=0 if has_cjk else 1, text=spec.badge)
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
                _report_thumbnail_contrast(
                    spec.output_filename,
                    img,
                    [
                        ("主標題", (int(W * 0.12), y_main - 10, int(W * 0.88), y_main + 115), (255, 255, 255), True),
                        ("副標題", (int(W * 0.12), y_sub - 6, int(W * 0.88), y_sub + 58), spec.accent_rgba[:3], False),
                    ],
                )
                final = Image.alpha_composite(Image.alpha_composite(img, sh), fg).convert("RGB")
                final.save(out_path, "JPEG", quality=94, optimize=True)
                print(f"[完成] Reels 直式封面已輸出：{out_path} ({out_path.stat().st_size // 1024} KB)")
            else:
                # 橫式 1920x1080 YouTube 縮圖
                has_cjk = any(ord(c) > 127 for c in spec.badge)
                b_font = load_truetype_font(FONT_SANS_CJK if has_cjk else FONT_HELV, 28, index=0 if has_cjk else 1, text=spec.badge)
                b_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                bd = ImageDraw.Draw(b_layer)
                tw = sum(bd.textlength(ch, font=b_font) for ch in spec.badge) + 3 * max(0, len(spec.badge) - 1)
                bx, by, pad_x, pad_y = 76, 68, 26, 14
                bd.rounded_rectangle([bx, by, int(bx + tw + pad_x * 2), by + 32 + pad_y * 2], radius=10, fill=(10, 14, 22, 185), outline=spec.accent_rgba, width=3)
                draw_tracked_text(bd, spec.badge, b_font, 3, bx + pad_x, by + pad_y - 1, (255, 255, 255, 250), align="left")
                img = Image.alpha_composite(img, b_layer)

                font_main = load_truetype_font(FONT_MINCHO if spec.use_mincho else FONT_SANS_CJK, 114, index=0, text=spec.main_title)
                font_sub = load_truetype_font(FONT_SANS_CJK, 50, index=0, text=spec.sub_title)
                font_en = load_truetype_font(FONT_HELV, 30, index=1, text=spec.en_footer)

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
                _report_thumbnail_contrast(
                    spec.output_filename,
                    img,
                    [
                        ("主標題", (x0, y_main - 8, int(W * 0.72), y_main + 124), (255, 255, 255), True),
                        ("副標題", (x0 + 28, y_sub - 4, int(W * 0.72), y_sub + 62), spec.accent_rgba[:3], False),
                    ],
                )
                final = Image.alpha_composite(Image.alpha_composite(img, sh), fg).convert("RGB")
                final.save(out_path, "JPEG", quality=94, optimize=True)
                print(f"[完成] YouTube 縮圖已輸出：{out_path} ({out_path.stat().st_size // 1024} KB)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
