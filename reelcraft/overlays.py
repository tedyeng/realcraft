"""Pillow RGBA title, caption, and outro overlay generators for ReelCraft."""

from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from reelcraft.models import (
    BAR_H,
    FONT_HELV,
    FONT_MINCHO,
    FONT_SANS_CJK,
    TARGET_HEIGHT,
    TARGET_WIDTH,
)


_GLYPH_FALLBACK_CACHE: dict = {}
_TOFU_SIG_CACHE: dict = {}
_LATIN_FONT_CACHE: dict = {}


def _get_latin_fallback_font(font):
    """Return HelveticaNeue matching the primary font size for missing Latin diacritics."""
    size = getattr(font, "size", 32)
    key = (FONT_HELV, size)
    cached = _LATIN_FONT_CACHE.get(key)
    if cached is not None:
        return cached
    fb = None
    if Path(FONT_HELV).is_file():
        try:
            fb = ImageFont.truetype(FONT_HELV, max(8, int(size)), index=0)
        except Exception:
            fb = None
    if fb is None:
        for fp, fi in _CROSS_PLATFORM_FONT_FALLBACKS[FONT_HELV]:
            if Path(fp).is_file():
                try:
                    fb = ImageFont.truetype(fp, max(8, int(size)), index=fi)
                    break
                except Exception:
                    continue
    _LATIN_FONT_CACHE[key] = fb
    return fb


def _font_has_glyph(font, ch: str) -> bool:
    """Detect whether a Pillow font renders `ch` with a real glyph (not a tofu box)."""
    if ord(ch) < 128 or ch.isspace():
        return True
    font_key = (getattr(font, "path", id(font)), getattr(font, "index", 0))
    cache_key = (font_key, ch)
    if cache_key in _GLYPH_FALLBACK_CACHE:
        return _GLYPH_FALLBACK_CACHE[cache_key]
    try:
        test_font = ImageFont.truetype(font.path, 48, index=getattr(font, "index", 0)) if hasattr(font, "path") and Path(font.path).is_file() else font
        sig_key = (font_key, getattr(test_font, "size", 48))
        tofu_bytes = _TOFU_SIG_CACHE.get(sig_key)
        if tofu_bytes is None:
            t_img = Image.new("L", (64, 64), 0)
            ImageDraw.Draw(t_img).text((6, 6), "\ue999", font=test_font, fill=255)
            tofu_bytes = t_img.tobytes()
            _TOFU_SIG_CACHE[sig_key] = tofu_bytes
        c_img = Image.new("L", (64, 64), 0)
        ImageDraw.Draw(c_img).text((6, 6), ch, font=test_font, fill=255)
        has_it = c_img.tobytes() != tofu_bytes
    except Exception:
        has_it = True
    _GLYPH_FALLBACK_CACHE[cache_key] = has_it
    return has_it


def _pick_glyph_font(font, ch: str):
    """Use FONT_HELV uniformly for Latin letters & diacritics (A-Z, a-z, Ä, Ö, Þ, Ð, Ý, etc.)
    when rendering with a CJK sans font so uppercase Latin and Icelandic/European diacritics
    share one consistent baseline, x-height, and stroke weight."""
    cp = ord(ch)
    font_path = str(getattr(font, "path", "") or "")
    if font_path == FONT_SANS_CJK and (
        (65 <= cp <= 90) or (97 <= cp <= 122) or (0x00C0 <= cp <= 0x024F)
    ):
        fb = _get_latin_fallback_font(font)
        if fb is not None:
            return fb
    if cp >= 128 and cp < 0x2000 and not _font_has_glyph(font, ch):
        fb = _get_latin_fallback_font(font)
        if fb is not None:
            return fb
    return font


def measure_tracked_text(draw_obj, text: str, font, tracking: int) -> float:
    if not text:
        return 0.0
    char_widths = [draw_obj.textlength(ch, font=_pick_glyph_font(font, ch)) for ch in text]
    return sum(char_widths) + tracking * max(0, len(char_widths) - 1)


_SONGTI_TC_FALLBACK = "/System/Library/Fonts/Supplemental/Songti.ttc"
_SONGTI_TC_INDEX = 7  # Songti TC Regular

_CROSS_PLATFORM_FONT_FALLBACKS = {
    FONT_MINCHO: (
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0),
    ),
    FONT_SANS_CJK: (
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
        ("/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0),
    ),
    FONT_HELV: (
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0),
        ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
    ),
}


def _resolve_font_for_text(font_path: str, index: int, text: str) -> Tuple[str, int]:
    """若日系明朝體缺字（如繁中罕見字「糬」），自動切換至 Songti TC Regular 避免缺字豆腐框。"""
    if font_path != FONT_MINCHO or not text or not Path(_SONGTI_TC_FALLBACK).exists():
        return font_path, index
    try:
        test_font = ImageFont.truetype(font_path, 64, index=index)
        tofu_img = Image.new("L", (80, 80), 0)
        ImageDraw.Draw(tofu_img).text((8, 8), "\ue999", font=test_font, fill=255)
        tofu_bytes = tofu_img.tobytes()
        for ch in set(text):
            if ch.isspace():
                continue
            ch_img = Image.new("L", (80, 80), 0)
            ImageDraw.Draw(ch_img).text((8, 8), ch, font=test_font, fill=255)
            if ch_img.tobytes() == tofu_bytes:
                return _SONGTI_TC_FALLBACK, _SONGTI_TC_INDEX
    except Exception:
        return font_path, index
    return font_path, index


def load_truetype_font(font_path: str, size: int, index: int = 0, text: str = ""):
    """載入 TrueType 字型，支援 macOS 缺字自動回退與 Linux/CI 跨平台字型回退。"""
    eff_size = max(8, int(size))
    res_path, res_idx = _resolve_font_for_text(font_path, index, text)
    if Path(res_path).is_file():
        try:
            return ImageFont.truetype(res_path, eff_size, index=res_idx)
        except Exception:
            pass

    fallback_list = _CROSS_PLATFORM_FONT_FALLBACKS.get(font_path) or _CROSS_PLATFORM_FONT_FALLBACKS[FONT_HELV]
    for fb_path, fb_idx in fallback_list:
        if Path(fb_path).is_file():
            try:
                return ImageFont.truetype(fb_path, eff_size, index=fb_idx)
            except Exception:
                continue

    try:
        return ImageFont.load_default(size=eff_size)
    except TypeError:
        return ImageFont.load_default()


def fit_font_size(font_path: str, index: int, text: str, initial_size: int, tracking: int, max_width: float, min_size: int = 24):
    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
    size = initial_size
    while size > min_size:
        font = load_truetype_font(font_path, size, index=index, text=text)
        if measure_tracked_text(probe, text, font, tracking) <= max_width:
            return font
        size -= 4
    return load_truetype_font(font_path, min_size, index=index, text=text)


def draw_tracked_text(draw_obj, text: str, font, tracking: int, x_pos: float, y_pos: float, fill, align: str = "center"):
    glyphs = [(ch, _pick_glyph_font(font, ch)) for ch in text]
    char_widths = [(ch, gf, draw_obj.textlength(ch, font=gf)) for ch, gf in glyphs]
    total_w = sum(w for _, _, w in char_widths) + tracking * max(0, len(char_widths) - 1)
    if align == "center":
        x = x_pos - total_w / 2.0
    elif align == "right":
        x = x_pos - total_w
    else:
        x = x_pos
    for ch, gf, adv in char_widths:
        draw_obj.text((x, y_pos), ch, font=gf, fill=fill)
        x += adv + tracking


def save_tight_overlay_png(img: Image.Image, out_png: Path, pad: int = 8, tight: bool = True) -> Tuple[int, int]:
    """將透明 RGBA 圖層自動裁切至非透明文字最小偶數邊界框，大幅降低 FFmpeg 4K overlay 合成像素負擔。"""
    if not tight:
        img.save(out_png, "PNG")
        return 0, 0
    bbox = img.getbbox()
    if not bbox:
        img.crop((0, 0, 16, 16)).save(out_png, "PNG")
        return 0, 0
    w, h = img.size
    x0 = max(0, ((bbox[0] - pad) // 2) * 2)
    y0 = max(0, ((bbox[1] - pad) // 2) * 2)
    x1 = min(w, ((bbox[2] + pad + 1) // 2) * 2)
    y1 = min(h, ((bbox[3] + pad + 1) // 2) * 2)
    if x1 <= x0 or y1 <= y0:
        img.save(out_png, "PNG")
        return 0, 0
    img.crop((x0, y0, x1, y1)).save(out_png, "PNG")
    return x0, y0


def create_main_title_png(
    out_png: Path,
    line1: str,
    line2: str,
    width: int = TARGET_WIDTH,
    height: int = TARGET_HEIGHT,
    tight_crop: bool = False,
    style: str = "classic_center",
    badge: Optional[str] = None,
    stats: Optional[List[Tuple[str, str]]] = None,
    watermark: Optional[str] = None,
    seal: str = "旅",
    accent_rgba: Tuple[int, int, int, int] = (255, 105, 97, 255),
    bar_h: int = BAR_H,
    scrim_alpha: float = 0.0,
    y_ratio: Optional[float] = None,
) -> Tuple[int, int]:
    is_vertical = height > width
    cx = width // 2

    if not is_vertical and style != "classic_center":
        s = width / 3840.0
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        acc_r, acc_g, acc_b, acc_a = accent_rgba

        def _shadowed_tracked(base_im: Image.Image, text: str, font, trk: int, x: float, y: float, fill, align: str = "left", blur_px: int = 10):
            sh = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            sd_i = ImageDraw.Draw(sh)
            off = max(2, int(round(5 * s)))
            draw_tracked_text(sd_i, text, font, trk, x + off, y + off, (0, 0, 0, 230), align=align)
            draw_tracked_text(sd_i, text, font, trk, x, y + max(1, int(round(3 * s))), (0, 0, 0, 210), align=align)
            sh = sh.filter(ImageFilter.GaussianBlur(radius=max(2, int(round(blur_px * s)))))
            base_im.alpha_composite(sh)
            td_i = ImageDraw.Draw(base_im)
            draw_tracked_text(td_i, text, font, trk, x, y, fill, align=align)

        if style == "outdoor_hud":
            # 左下不對稱戶外探險數據徽章風（保留中右完整人物與山景視野）
            scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            scd = ImageDraw.Draw(scrim)
            max_sx = int(round(width * 0.54))
            y_top = max(0, bar_h)
            y_bot = min(height, height - bar_h)
            for x in range(max_sx):
                a = int(round(198 * ((1.0 - x / float(max_sx)) ** 1.38)))
                scd.line([(x, y_top), (x, y_bot)], fill=(8, 14, 22, a))
            canvas.alpha_composite(scrim)

            lx = int(round(240 * s))
            by = int(round(1112 * s))
            f_badge = load_truetype_font(FONT_HELV, max(14, int(round(40 * s))), index=1)
            f_main = fit_font_size(FONT_SANS_CJK, 2, line1, max(28, int(round(156 * s))), max(4, int(round(12 * s))), width * 0.62)
            f_en = fit_font_size(FONT_HELV, 1, line2, max(14, int(round(48 * s))), max(2, int(round(8 * s))), width * 0.62)

            d = ImageDraw.Draw(canvas)
            if badge:
                bw = int(round(measure_tracked_text(d, badge, f_badge, max(2, int(round(4 * s)))) + 72 * s))
                bh = max(24, int(round(78 * s)))
                d.rounded_rectangle([lx, by, lx + bw, by + bh], radius=bh // 2, fill=(acc_r, acc_g, acc_b, 235))
                draw_tracked_text(d, badge, f_badge, max(2, int(round(4 * s))), lx + bw / 2.0, by + int(round(17 * s)), (255, 255, 255, 255), align="center")

            ty = by + int(round(120 * s)) if badge else int(round(1180 * s))
            bar_w = max(4, int(round(20 * s)))
            bar_len = max(36, int(round(180 * s)))
            d.rounded_rectangle([lx, ty + int(round(8 * s)), lx + bar_w, ty + int(round(8 * s)) + bar_len], radius=bar_w // 2, fill=(acc_r, acc_g, acc_b, 255))
            _shadowed_tracked(canvas, line1, f_main, max(4, int(round(12 * s))), lx + int(round(58 * s)), ty, (255, 255, 255, 255), align="left", blur_px=12)
            _shadowed_tracked(canvas, line2, f_en, max(2, int(round(8 * s))), lx + int(round(62 * s)), ty + int(round(204 * s)), (226, 236, 246, 242), align="left", blur_px=8)

            if stats:
                d = ImageDraw.Draw(canvas)
                sy = ty + int(round(312 * s))
                col_w = int(round(420 * s))
                card_w = int(round(64 * s)) + col_w * len(stats)
                card_h = max(48, int(round(188 * s)))
                d.rounded_rectangle([lx, sy, lx + card_w, sy + card_h], radius=max(8, int(round(28 * s))), fill=(12, 18, 26, 182), outline=(255, 255, 255, 85), width=max(1, int(round(2 * s))))
                f_sl = load_truetype_font(FONT_HELV, max(11, int(round(32 * s))), index=1)
                f_sv = load_truetype_font(FONT_HELV, max(18, int(round(68 * s))), index=1)
                for idx, (sl, sv) in enumerate(stats):
                    sx = lx + int(round(56 * s)) + idx * col_w
                    draw_tracked_text(d, sl, f_sl, max(2, int(round(6 * s))), sx, sy + int(round(30 * s)), (min(255, acc_r + 35), min(255, acc_g + 55), min(255, acc_b + 55), 245), align="left")
                    draw_tracked_text(d, sv, f_sv, max(1, int(round(4 * s))), sx, sy + int(round(78 * s)), (255, 255, 255, 255), align="left")
            return save_tight_overlay_png(canvas, out_png, pad=12, tight=False)

        elif style == "kinetic_watermark":
            # 撞色大字雙層動感風
            wm_text = watermark or (line2.split("|")[0].strip()[:14] if line2 else "JOURNEY")
            f_giant = fit_font_size(FONT_HELV, 1, wm_text, max(60, int(round(380 * s))), max(6, int(round(24 * s))), width * 0.90)
            f_main = fit_font_size(FONT_SANS_CJK, 2, line1, max(32, int(round(184 * s))), max(6, int(round(20 * s))), width * 0.86)
            f_sub = fit_font_size(FONT_HELV, 1, line2, max(14, int(round(52 * s))), max(3, int(round(10 * s))), width * 0.86)
            d = ImageDraw.Draw(canvas)
            draw_tracked_text(d, wm_text, f_giant, max(6, int(round(24 * s))), cx, int(round(790 * s)), (255, 255, 255, 48), align="center")
            _shadowed_tracked(canvas, line1, f_main, max(6, int(round(20 * s))), cx, int(round(936 * s)), (255, 255, 255, 255), align="center", blur_px=14)
            d = ImageDraw.Draw(canvas)
            uw = int(round(400 * s))
            uy = int(round(1176 * s))
            d.rounded_rectangle([cx - uw, uy, cx + uw, uy + max(3, int(round(14 * s)))], radius=max(2, int(round(6 * s))), fill=(acc_r, acc_g, acc_b, 255))
            _shadowed_tracked(canvas, line2, f_sub, max(3, int(round(10 * s))), cx, int(round(1232 * s)), (255, 232, 210, 250), align="center", blur_px=8)
            return save_tight_overlay_png(canvas, out_png, pad=12, tight=tight_crop)

        elif style == "magazine_editorial":
            # 日雜生活感邊框特輯風
            d = ImageDraw.Draw(canvas)
            mx0, my0 = int(round(176 * s)), max(bar_h + int(round(88 * s)), int(round(208 * s)))
            mx1, my1 = width - mx0, height - my0
            d.rectangle([mx0, my0, mx1, my1], outline=(255, 255, 255, 135), width=max(1, int(round(4 * s))))
            f_top = load_truetype_font(FONT_HELV, max(12, int(round(40 * s))), index=1)
            left_hdr = badge or "TRAVEL FEATURE ISSUE"
            right_hdr = watermark or ""
            _shadowed_tracked(canvas, left_hdr, f_top, max(2, int(round(8 * s))), mx0 + int(round(68 * s)), my0 + int(round(48 * s)), (255, 240, 205, 245), align="left", blur_px=6)
            if right_hdr:
                _shadowed_tracked(canvas, right_hdr, f_top, max(2, int(round(8 * s))), mx1 - int(round(68 * s)), my0 + int(round(48 * s)), (255, 240, 205, 245), align="right", blur_px=6)
            f_main = fit_font_size(FONT_MINCHO, 1, line1, max(32, int(round(176 * s))), max(6, int(round(28 * s))), width * 0.80)
            _shadowed_tracked(canvas, line1, f_main, max(6, int(round(28 * s))), cx, int(round(890 * s)), (255, 255, 255, 255), align="center", blur_px=14)
            if line2:
                f_tag = fit_font_size(FONT_SANS_CJK, 1, line2, max(14, int(round(52 * s))), max(2, int(round(8 * s))), width * 0.72)
                d = ImageDraw.Draw(canvas)
                tw = int(round(measure_tracked_text(d, line2, f_tag, max(2, int(round(8 * s)))) + 120 * s))
                th = max(32, int(round(100 * s)))
                ty = int(round(1136 * s))
                d.rounded_rectangle([cx - tw // 2, ty, cx + tw // 2, ty + th], radius=th // 2, fill=(15, 20, 26, 125), outline=(255, 225, 190, 205), width=max(1, int(round(4 * s))))
                draw_tracked_text(d, line2, f_tag, max(2, int(round(8 * s))), cx, ty + int(round(22 * s)), (255, 248, 235, 255), align="center")
            return save_tight_overlay_png(canvas, out_png, pad=12, tight=False)

        elif style == "vertical_stamp":
            # 日式直書朱印電影風
            scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            scd = ImageDraw.Draw(scrim)
            start_sx = int(round(width * 0.68))
            y_top, y_bot = max(0, bar_h), min(height, height - bar_h)
            for x in range(start_sx, width):
                a = int(round(150 * (((x - start_sx) / float(width - start_sx)) ** 1.3)))
                scd.line([(x, y_top), (x, y_bot)], fill=(8, 14, 20, a))
            canvas.alpha_composite(scrim)

            vx = int(round(width * 0.865))
            f_vert = load_truetype_font(FONT_MINCHO, max(24, int(round(136 * s))), index=1, text=line1)
            f_vsub = load_truetype_font(FONT_SANS_CJK, max(12, int(round(52 * s))), index=0)
            f_seal = load_truetype_font(FONT_MINCHO, max(14, int(round(56 * s))), index=1, text=(seal or "旅")[:1])
            step_main = int(round(168 * s))
            y0 = int(round(380 * s))
            for idx, ch in enumerate(line1):
                _shadowed_tracked(canvas, ch, f_vert, 0, vx, y0 + idx * step_main, (255, 255, 255, 255), align="left", blur_px=10)
            d = ImageDraw.Draw(canvas)
            end_y = y0 + len(line1) * step_main
            d.line([(vx - int(round(52 * s)), y0 + int(round(10 * s))), (vx - int(round(52 * s)), end_y - int(round(20 * s)))], fill=(255, 215, 160, 200), width=max(1, int(round(4 * s))))
            sub_clean = badge or line2[:12]
            step_sub = int(round(88 * s))
            for idx, ch in enumerate(sub_clean):
                _shadowed_tracked(canvas, ch, f_vsub, 0, vx - int(round(144 * s)), y0 + int(round(80 * s)) + idx * step_sub, (240, 245, 250, 242), align="left", blur_px=6)
            d = ImageDraw.Draw(canvas)
            sz = max(24, int(round(96 * s)))
            sx0, sy0 = vx + int(round(20 * s)), end_y + int(round(12 * s))
            d.rounded_rectangle([sx0, sy0, sx0 + sz, sy0 + sz], radius=max(4, int(round(12 * s))), fill=(215, 55, 48, 240))
            draw_tracked_text(d, (seal or "旅")[:1], f_seal, 0, sx0 + sz / 2.0, sy0 + int(round(16 * s)), (255, 248, 240, 255), align="center")
            return save_tight_overlay_png(canvas, out_png, pad=12, tight=False)

    if is_vertical:
        s = width / 2160.0
        track1 = max(4, int(round(width * 0.0095)))
        track2 = max(2, int(round(width * 0.0042)))
        # 放大 15%+ 提升手機直立觀看辨識度
        font_main = fit_font_size(FONT_MINCHO, 0, line1, max(20, int(round(width * 0.072))), track1, width * 0.88, min_size=max(18, int(round(56 * s))))
        font_sub = fit_font_size(FONT_HELV, 1, line2, max(12, int(round(width * 0.025))), track2, width * 0.88, min_size=max(10, int(round(28 * s))))
        y_center = int(round(height * (y_ratio if y_ratio is not None else 0.42)))
        y1 = y_center - int(round(font_main.size * 0.92))
        divider_y = y1 + int(round(font_main.size * 1.32))
        y2 = divider_y + int(round(font_sub.size * 0.68))
        div_half_w = int(round(width * 0.085))
        shadow_blur = max(3, int(round(12 * s)))
        sh_off_main, sh_off_sub = max(2, int(round(6 * s))), max(1, int(round(4 * s)))
    else:
        s = width / 3840.0
        track1, track2 = max(4, int(round(28 * s))), max(2, int(round(12 * s)))
        font_main = load_truetype_font(FONT_MINCHO, max(24, int(round(124 * s))), index=0, text=line1)
        font_sub = load_truetype_font(FONT_HELV, max(14, int(round(48 * s))), index=1, text=line2)
        y1 = height // 2 - int(round(110 * s))
        y2 = height // 2 + int(round(58 * s))
        divider_y = None
        div_half_w = 0
        shadow_blur = max(3, int(round(10 * s)))
        sh_off_main, sh_off_sub = max(1, int(round(4 * s))), max(1, int(round(3 * s)))

    soft_shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(soft_shadow)
    draw_tracked_text(sd, line1, font_main, track1, cx + sh_off_main, y1 + sh_off_main, (0, 0, 0, 245), align="center")
    draw_tracked_text(sd, line2, font_sub, track2, cx + sh_off_sub, y2 + sh_off_sub, (0, 0, 0, 245), align="center")
    # 額外疊一層正下方柔和濃影，讓亮色石磚／葉縫背景下字體依然銳利立體
    draw_tracked_text(sd, line1, font_main, track1, cx, y1 + max(1, int(round(4 * s))), (0, 0, 0, 235), align="center")
    draw_tracked_text(sd, line2, font_sub, track2, cx, y2 + max(1, int(round(3 * s))), (0, 0, 0, 235), align="center")
    if is_vertical and divider_y is not None:
        sd.rectangle([cx - div_half_w, divider_y + max(1, int(round(3 * s))), cx + div_half_w, divider_y + max(2, int(round(7 * s)))], fill=(0, 0, 0, 220))
    soft_shadow = soft_shadow.filter(ImageFilter.GaussianBlur(radius=shadow_blur))

    crisp_shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    cd = ImageDraw.Draw(crisp_shadow)
    c_off = max(1, int(round((4 if is_vertical else 3) * s)))
    draw_tracked_text(cd, line1, font_main, track1, cx + c_off, y1 + c_off, (0, 0, 0, 245 if is_vertical else 235), align="center")
    draw_tracked_text(cd, line2, font_sub, track2, cx + max(1, int(round(4 * s))), y2 + max(1, int(round(4 * s))), (0, 0, 0, 250 if is_vertical else 235), align="center")

    text_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)
    draw_tracked_text(td, line1, font_main, track1, cx, y1, (255, 255, 255, 255), align="center")
    if divider_y is not None:
        td.rectangle([cx - div_half_w, divider_y, cx + div_half_w, divider_y + max(2, int(round(4 * s)))], fill=(255, 255, 255, 220))
    draw_tracked_text(td, line2, font_sub, track2, cx, y2, (248, 248, 248, 250), align="center")

    if scrim_alpha > 0.0:
        scrim_a = int(round(255 * min(0.85, max(0.0, float(scrim_alpha)))))
        scrim_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        scd = ImageDraw.Draw(scrim_layer)
        w1 = measure_tracked_text(scd, line1, font_main, track1)
        w2 = measure_tracked_text(scd, line2, font_sub, track2)
        block_half_w = int(round(max(w1, w2) * 0.56)) + max(24, int(round(120 * s)))
        top_y = y1 - max(18, int(round(88 * s)))
        bot_y = y2 + font_sub.size + max(18, int(round(88 * s)))
        scd.ellipse([max(0, cx - block_half_w), max(0, top_y), min(width, cx + block_half_w), min(height, bot_y)], fill=(0, 0, 0, scrim_a))
        scrim_layer = scrim_layer.filter(ImageFilter.GaussianBlur(radius=max(16, int(round(90 * s)))))
        # 局部微羽化黑漸層墊底並略微加強陰影，確保亮色花海／天空背景下白字主標銳利易讀
        soft_shadow = soft_shadow.filter(ImageFilter.GaussianBlur(radius=max(2, int(round(3 * s)))))
        comp = Image.alpha_composite(scrim_layer, soft_shadow)
        comp = Image.alpha_composite(comp, soft_shadow)
        comp = Image.alpha_composite(comp, crisp_shadow)
    else:
        comp = Image.alpha_composite(soft_shadow, crisp_shadow)
        comp = Image.alpha_composite(soft_shadow, comp)
    final_img = Image.alpha_composite(comp, text_layer)
    out_pad = max(12, int(round(36 * s))) if scrim_alpha > 0.0 else 12
    return save_tight_overlay_png(final_img, out_png, pad=out_pad, tight=tight_crop)


def create_lower_left_caption_png(
    out_png: Path,
    text: str,
    bar_h: int = BAR_H,
    width: int = TARGET_WIDTH,
    height: int = TARGET_HEIGHT,
    x_ratio: float = 0.05,
    y_ratio: float = 0.655,
    font_scale: float = 1.0,
    tight_crop: bool = False,
    bg_alpha: int = 178,
) -> Tuple[int, int]:
    is_vertical = height > width

    if bar_h > 0 and not is_vertical:
        s = width / 3840.0
        font_px = max(12, int(round(38 * font_scale * s)))
        font = load_truetype_font(FONT_SANS_CJK, font_px, index=0, text=text)
        x_left = int(round(150 * s))
        tracking = max(1, int(round(7 * font_scale * s)))
        fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fg)
        bbox = fd.textbbox((0, 0), text, font=font)
        glyph_h = bbox[3] - bbox[1]
        bar_center_y = height - (bar_h / 2.0)
        y_pos = int(round(bar_center_y - (glyph_h / 2.0) - bbox[1]))
        accent_half_h = max(6, int(round(font_px * 0.50)))
        accent_w = max(2, int(round(4 * font_scale * s)))
        gap_x = max(8, int(round(24 * s)))
        fd.rectangle(
            [x_left - gap_x - accent_w, int(round(bar_center_y - accent_half_h)),
             x_left - gap_x, int(round(bar_center_y + accent_half_h))],
            fill=(255, 255, 255, 245),
        )
        draw_tracked_text(fd, text, font, tracking, x_left, y_pos, (255, 255, 255, 255), align="left")
        return save_tight_overlay_png(fg, out_png, pad=8, tight=tight_crop)

    # 全滿版（特別是 9:16 Reels / Shorts）：固定左邊距 x=54 (@1080p) 與固定膠囊 Y 高度，長字串自動微縮 10% 防貼邊
    if is_vertical:
        s = width / 2160.0
        base_font_px = max(14, int(round(width * 0.024 * font_scale)))
        is_long = len(text) >= 28
        init_font_px = max(12, int(round(base_font_px * 0.90))) if is_long else base_font_px
        tracking = max(1, int(round(width * (0.0022 if is_long else 0.0028))))
        x_box = int(round(width * x_ratio))
        max_text_w = width * min(0.82, 0.64 * max(1.0, font_scale))
        font = fit_font_size(FONT_SANS_CJK, 0, text, init_font_px, tracking, max_text_w, min_size=max(10, int(round(26 * s))))
        pad_x = max(8, int(round(width * 0.022)))
        base_pad_y = max(4, int(round(base_font_px * 0.44)))
        bar_w = max(2, int(round(width * 0.0032)))
        radius = max(4, int(round(base_font_px * 0.36)))
        # 固定膠囊上下邊界（所有小標維持 100% 相同 Y 高度與外框高度，字級微縮時自動垂直置中）
        box_y1 = int(round(height * y_ratio)) - base_pad_y
        box_h = int(round(base_font_px * 1.12)) + base_pad_y * 2
        box_y2 = box_y1 + box_h
        y_pos = box_y1 + int(round((box_h - font.size * 1.10) / 2.0))
        bar_y1 = box_y1 + int(round(base_pad_y * 0.95))
        bar_y2 = box_y2 - int(round(base_pad_y * 0.95))
    else:
        s = width / 3840.0
        tracking = max(2, int(round(6 * font_scale * s)))
        x_box = int(round(136 * s))
        font = fit_font_size(FONT_SANS_CJK, 0, text, max(14, int(round(40 * font_scale * s))), tracking, width * 0.72, min_size=max(10, int(round(28 * font_scale * s))))
        y_pos = height - int(round(180 * s))
        pad_x, pad_y = max(10, int(round(32 * s))), max(6, int(round(18 * s)))
        bar_w = max(2, int(round(5 * s)))
        radius = max(4, int(round(14 * s)))
        box_y1 = y_pos - pad_y
        box_y2 = int(round(y_pos + font.size * 1.12 + pad_y))
        bar_y1 = y_pos + max(1, int(round(4 * s)))
        bar_y2 = int(round(y_pos + font.size * 1.02))

    eff_alpha = int(max(0, min(255, bg_alpha)))
    high_contrast = eff_alpha >= 200
    base = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    _measure_d = ImageDraw.Draw(base)
    tw = measure_tracked_text(_measure_d, text, font, tracking)
    text_x = x_box + pad_x + bar_w + int(round(pad_x * 0.55))
    box_x1 = x_box
    box_x2 = int(round(text_x + tw + pad_x))
    if high_contrast:
        pill_shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        psd = ImageDraw.Draw(pill_shadow)
        pill_off = max(2, int(round(4 * s)))
        psd.rounded_rectangle(
            [box_x1, box_y1 + pill_off, box_x2, box_y2 + pill_off],
            radius=radius,
            fill=(0, 0, 0, 128),
        )
        pill_shadow = pill_shadow.filter(ImageFilter.GaussianBlur(radius=max(3, int(round(8 * s)))))
        base = Image.alpha_composite(base, pill_shadow)
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle(
        [box_x1, box_y1, box_x2, box_y2],
        radius=radius,
        fill=(10, 12, 16, eff_alpha),
        outline=(255, 255, 255, 76 if high_contrast else 52),
        width=max(1, int(round(2 * s))),
    )
    bd.rectangle(
        [x_box + pad_x, bar_y1, x_box + pad_x + bar_w, bar_y2],
        fill=(255, 224, 170, 248 if high_contrast else 240),
    )

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sh_off = max(2, int(round(3 * s))) if high_contrast else max(1, int(round(2 * s)))
    sh_alpha = 242 if high_contrast else 210
    draw_tracked_text(sd, text, font, tracking, text_x + sh_off, y_pos + sh_off, (0, 0, 0, sh_alpha), align="left")
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(1, int(round(3 * s)))))

    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    draw_tracked_text(fd, text, font, tracking, text_x, y_pos, (255, 255, 255, 252), align="left")

    final_img = Image.alpha_composite(Image.alpha_composite(base, shadow), fg)
    return save_tight_overlay_png(final_img, out_png, pad=8, tight=tight_crop)


def create_dialogue_subtitle_png(
    out_png: Path,
    text: str,
    bar_h: int = 120,
    width: int = TARGET_WIDTH,
    height: int = TARGET_HEIGHT,
    tight_crop: bool = True,
) -> Tuple[int, int]:
    """繪製畫面正中下方高對比簡潔對話字幕膠囊 PNG（固定參考字框鎖死全片膠囊高度與基線，避免句子間跳動）。"""
    is_vertical = height > width
    s = (width / 2160.0) if is_vertical else (width / 3840.0)
    font_px = max(14, int(round((58 if is_vertical else 56) * s)))
    tracking = max(1, int(round(4 * s)))
    max_w = width * (0.86 if is_vertical else 0.78)
    font = fit_font_size(FONT_SANS_CJK, 0, text, font_px, tracking, max_w, min_size=max(12, int(round(28 * s))))
    ref_font = load_truetype_font(FONT_SANS_CJK, font_px, index=0, text="阿里山眠月線Go！")

    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
    tw = measure_tracked_text(probe, text, font, tracking)
    pad_x = max(10, int(round(36 * s)))
    pad_y = max(6, int(round(16 * s)))

    bottom_safe = (height - int(round(height * 0.14))) if is_vertical else (height - bar_h - int(round(58 * s)))
    ref_bbox = probe.textbbox((0, 0), "阿里山眠月線Go！", font=ref_font)
    ref_glyph_h = ref_bbox[3] - ref_bbox[1]
    ref_top = ref_bbox[1]
    box_h = ref_glyph_h + pad_y * 2
    box_y2 = bottom_safe
    box_y1 = box_y2 - box_h
    text_y = int(round(box_y1 + pad_y - ref_top))
    cx = width / 2.0
    box_x1 = int(round(cx - tw / 2.0 - pad_x))
    box_x2 = int(round(cx + tw / 2.0 + pad_x))
    radius = max(6, int(round(16 * s)))

    base = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle(
        [box_x1, box_y1, box_x2, box_y2],
        radius=radius,
        fill=(10, 14, 20, 192),
        outline=(255, 255, 255, 68),
        width=max(1, int(round(2 * s))),
    )

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sh_off = max(1, int(round(2 * s)))
    draw_tracked_text(sd, text, font, tracking, cx + sh_off, text_y + sh_off, (0, 0, 0, 220), align="center")
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(1, int(round(3 * s)))))

    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    draw_tracked_text(fd, text, font, tracking, cx, text_y, (255, 255, 255, 252), align="center")

    final_img = Image.alpha_composite(Image.alpha_composite(base, shadow), fg)
    return save_tight_overlay_png(final_img, out_png, pad=8, tight=tight_crop)


def create_outro_png(
    out_png: Path,
    text: str,
    width: int = TARGET_WIDTH,
    height: int = TARGET_HEIGHT,
    font_scale: float = 1.0,
    tight_crop: bool = False,
    bg_alpha: int = 178,
) -> Tuple[int, int]:
    is_vertical = height > width
    if is_vertical:
        s = width / 2160.0
        tracking = max(2, int(round(width * 0.0048 * font_scale)))
        font = fit_font_size(FONT_HELV, 1, text, max(12, int(round(width * 0.025 * font_scale))), tracking, width * 0.86, min_size=max(10, int(round(26 * s))))
        y_pos = int(round(height * 0.46))
    else:
        s = width / 3840.0
        tracking = max(4, int(round(12 * font_scale * s)))
        font = load_truetype_font(FONT_HELV, max(14, int(round(36 * font_scale * s))), index=1, text=text)
        y_pos = height // 2 - int(round(20 * font_scale * s))
    cx = width // 2

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sh_off = max(1, int(round(3 * s)))
    draw_tracked_text(sd, text, font, tracking, cx + sh_off, y_pos + sh_off, (0, 0, 0, 235), align="center")
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(2, int(round((6 if is_vertical else 4) * s)))))

    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    draw_tracked_text(fd, text, font, tracking, cx, y_pos, (255, 255, 255, 255), align="center")
    final_img = Image.alpha_composite(shadow, fg)
    return save_tight_overlay_png(final_img, out_png, pad=10, tight=tight_crop)
