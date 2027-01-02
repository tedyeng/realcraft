#!/usr/bin/env python3
"""Generate 6 cohesive 4K (3840x2160) chapter opening cards for the 2018 Eastern Canada Autumn documentary."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 3840, 2160
STAGE_DIR = Path("tmp/selected_photos_eastern_canada_2018")

FONT_CJK_BOLD = "/System/Library/Fonts/Supplemental/Songti.ttc"
FONT_LATIN = "/System/Library/Fonts/HelveticaNeue.ttc"


def load_font(path: str, size: int, index: int = 0) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size, index=index)
    except Exception:
        return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size)


def draw_centered_tracked(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    font,
    fill,
    tracking: int = 4,
    latin_font=None,
    latin_y_offset: int = 0,
) -> None:
    if not text:
        return
    fonts = []
    widths = []
    offsets = []
    for ch in text:
        cp = ord(ch)
        is_lat = latin_font is not None and (
            (65 <= cp <= 90)
            or (97 <= cp <= 122)
            or (0x00C0 <= cp <= 0x024F)
            or (48 <= cp <= 57)
            or ch in ("·", ".")
        )
        use_f = latin_font if is_lat else font
        fonts.append(use_f)
        offsets.append(latin_y_offset if is_lat else 0)
        widths.append(draw.textbbox((0, 0), ch, font=use_f)[2])
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    x = (W - total_w) // 2
    for ch, cw, use_f, yo in zip(text, widths, fonts, offsets):
        draw.text((x, y + yo), ch, font=use_f, fill=fill)
        x += cw + tracking


CHAPTERS = [
    {
        "filename": "chapter_card_01_toronto.png",
        "backdrop": "15_toronto_skyline_sunset.jpg",
        "accent": (236, 162, 92, 255),  # Golden skyline amber
        "eyebrow": "CHAPTER 01   ·   SEP 26, 2018",
        "title_zh": "多倫多 · 天際線序曲",
        "title_en": "TORONTO SKYLINE OVERTURE",
        "desc_zh": "從聯合車站與卡薩羅馬古堡出發，在多倫多大學草地與安大略湖畔迎接第一道秋日暮色。",
        "desc_en": "Union Station, Casa Loma, University of Toronto, CN Tower, and golden hour over Lake Ontario.",
    },
    {
        "filename": "chapter_card_02_niagara.png",
        "backdrop": "19_niagara_horseshoe_wide.jpg",
        "accent": (106, 202, 224, 255),  # Niagara glacial cyan
        "eyebrow": "CHAPTER 02   ·   SEP 27 – SEP 28, 2018",
        "title_zh": "尼加拉瀑布 · 雷鳴水霧",
        "title_en": "NIAGARA FALLS",
        "desc_zh": "乘著遊船衝入白茫茫的水霧，穿越水簾洞石砌隧道，靜待夜幕下的繽紛光影瀑布。",
        "desc_en": "Hornblower cruises, Journey Behind the Falls, Skylon Tower panoramas, and illuminated night falls.",
    },
    {
        "filename": "chapter_card_03_quebec.png",
        "backdrop": "38_quebec_frontenac_bluehour.jpg",
        "accent": (238, 128, 86, 255),  # Frontenac warm copper
        "eyebrow": "CHAPTER 03   ·   SEP 28 – SEP 29, 2018",
        "title_zh": "魁北克古城 · 芳堤娜之夜",
        "title_en": "OLD QUEBEC & CHATEAU FRONTENAC",
        "desc_zh": "漫步北美最具歐風的石板老街與聖母聖殿，搭渡輪橫越聖羅倫斯河，凝望城堡華燈初上。",
        "desc_en": "Petit-Champlain, Notre-Dame Basilica, autumn festivities, and twilight reflections across the river.",
    },
    {
        "filename": "chapter_card_04_maple_road.png",
        "backdrop": "51_maple_road_curve.jpg",
        "accent": (232, 92, 68, 255),  # Crimson maple
        "eyebrow": "CHAPTER 04   ·   SEP 30 – OCT 01, 2018",
        "title_zh": "楓紅公路與自然奇景",
        "title_en": "MAPLE HIGHWAYS, ORCHARDS & CANYONS",
        "desc_zh": "馳騁奧爾良島紅葉公路與蘋果果園，走訪聖安妮大教堂、咆哮峽谷與傑克卡地亞河谷。",
        "desc_en": "Foliage drives, fresh cider donuts, Sainte-Anne-de-Beaupré, Canyon Sainte-Anne, and Jacques-Cartier.",
    },
    {
        "filename": "chapter_card_05_montreal_tremblant.png",
        "backdrop": "85_tremblant_lake_fall.jpg",
        "accent": (244, 178, 76, 255),  # Laurentian golden maple
        "eyebrow": "CHAPTER 05   ·   OCT 02 – OCT 05, 2018",
        "title_zh": "蒙特婁與翠湖山莊",
        "title_en": "MONTREAL & MONT-TREMBLANT",
        "desc_zh": "在諾特丹聖母大教堂與尚塔隆市場感受法式日常，再乘纜車登頂翠湖山莊擁抱漫山金黃。",
        "desc_en": "Basilicas, Jean-Talon Market, local winery, and peak autumn panoramas atop Mont-Tremblant.",
    },
    {
        "filename": "chapter_card_06_finale.png",
        "backdrop": "105_toronto_harbour_twilight.jpg",
        "accent": (218, 192, 146, 255),  # Soft farewell champagne
        "eyebrow": "CHAPTER 06   ·   OCT 06 – OCT 09, 2018   ·   FINALE",
        "title_zh": "千島湖、京士頓與終章",
        "title_en": "THOUSAND ISLANDS · KINGSTON · FINALE",
        "desc_zh": "航行靜謐的千島群島與紅色電車古城京士頓，重返多倫多古釀酒廠區，為十四天秋旅畫下句點。",
        "desc_en": "Thousand Islands cruise, historic Kingston, Distillery District, and the flight home.",
    },
]


def render_card(spec: dict) -> Path:
    bg_path = STAGE_DIR / spec["backdrop"]
    if bg_path.is_file():
        img = Image.open(bg_path).convert("RGB")
        iw, ih = img.size
        target_ratio = W / H
        if iw / ih > target_ratio:
            nw = int(ih * target_ratio)
            left = (iw - nw) // 2
            img = img.crop((left, 0, left + nw, ih))
        else:
            nh = int(iw / target_ratio)
            top = (ih - nh) // 2
            img = img.crop((0, top, iw, top + nh))
        img = img.resize((W, H), Image.Resampling.LANCZOS)
        img = img.filter(ImageFilter.GaussianBlur(radius=30))
        img = ImageEnhance.Brightness(img).enhance(0.28)
        img = ImageEnhance.Color(img).enhance(0.55)
    else:
        img = Image.new("RGB", (W, H), (16, 20, 26))

    overlay = Image.new("RGBA", (W, H), (10, 12, 18, 118))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(img)

    f_eyebrow = load_font(FONT_LATIN, 46, index=0)
    f_title_zh = load_font(FONT_CJK_BOLD, 136, index=7)
    f_title_dot = load_font(FONT_LATIN, 112, index=0)
    f_title_en = load_font(FONT_LATIN, 56, index=0)
    f_desc_zh = load_font(FONT_CJK_BOLD, 54, index=7)
    f_desc_latin = load_font(FONT_LATIN, 44, index=0)
    f_desc_en = load_font(FONT_LATIN, 38, index=0)

    accent = spec["accent"]
    draw.rectangle([(W // 2 - 150, 760), (W // 2 + 150, 765)], fill=accent)
    draw.rectangle([(W // 2 - 540, 1255), (W // 2 + 540, 1258)], fill=(255, 255, 255, 95))

    draw_centered_tracked(draw, spec["eyebrow"], 660, f_eyebrow, accent, tracking=8)
    draw_centered_tracked(
        draw,
        spec["title_zh"],
        835,
        f_title_zh,
        (250, 248, 244, 255),
        tracking=6,
        latin_font=f_title_dot,
        latin_y_offset=12,
    )
    draw_centered_tracked(draw, spec["title_en"], 1085, f_title_en, (224, 230, 238, 235), tracking=12)
    draw_centered_tracked(
        draw,
        spec["desc_zh"],
        1320,
        f_desc_zh,
        (242, 242, 240, 240),
        tracking=3,
        latin_font=f_desc_latin,
        latin_y_offset=10,
    )
    draw_centered_tracked(draw, spec["desc_en"], 1435, f_desc_en, (205, 212, 222, 215), tracking=2)

    out = STAGE_DIR / spec["filename"]
    img.convert("RGB").save(out, quality=95)
    print(f"Wrote {out}", flush=True)
    return out


def generate_all() -> None:
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    for ch in CHAPTERS:
        render_card(ch)


if __name__ == "__main__":
    generate_all()
