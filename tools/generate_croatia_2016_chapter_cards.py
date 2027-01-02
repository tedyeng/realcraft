#!/usr/bin/env python3
"""Generate 5 cohesive 4K (3840x2160) chapter intro cards for the 2016 Croatia, Slovenia & Vienna documentary."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 3840, 2160
STAGE_DIR = Path("tmp/selected_photos_croatia_slovenia_vienna_2016")

FONT_CJK_BOLD = "/System/Library/Fonts/Supplemental/Songti.ttc"
FONT_LATIN = "/System/Library/Fonts/HelveticaNeue.ttc"


def load_font(path: str, size: int, index: int = 0) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size, index=index)
    except Exception:
        return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size)


def draw_centered_tracked(draw: ImageDraw.ImageDraw, text: str, y: int, font, fill, tracking: int = 4, latin_font=None, latin_y_offset: int = 0) -> None:
    if not text:
        return
    fonts = []
    widths = []
    offsets = []
    for ch in text:
        cp = ord(ch)
        is_lat = latin_font is not None and (
            (65 <= cp <= 90) or (97 <= cp <= 122) or (0x00C0 <= cp <= 0x024F)
            or (48 <= cp <= 57) or ch in ("·", ".")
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
        "filename": "chapter_card_01_dubrovnik.png",
        "backdrop": "04_0429_dubrovnik_oldtown_sea.jpg",
        "accent": (232, 134, 84, 255),  # Adriatic terracotta
        "eyebrow": "CHAPTER 01   ·   APR 29 – APR 30, 2016",
        "title_zh": "杜布羅夫尼克 · 城牆之跑",
        "title_en": "DUBROVNIK  &  RUN ON THE WALL",
        "desc_zh": "飛抵亞得里亞海明珠，登上纜車遠眺紅瓦古城，並在百年石牆上迎著海風奔跑。",
        "desc_en": "Arrival on the Adriatic coast, sunset cable car views, and racing atop the ancient city walls.",
    },
    {
        "filename": "chapter_card_02_half_marathon.png",
        "backdrop": "32_0501_hm_rain_run.jpg",
        "accent": (238, 120, 74, 255),  # Race terracotta orange
        "eyebrow": "CHAPTER 02   ·   MAY 01, 2016   ·   RACE DAY",
        "title_zh": "焦點篇章：杜布羅夫尼克半程馬拉松",
        "title_en": "DU MOTION  ·  21.1KM HALF MARATHON",
        "desc_zh": "身著台灣背心在雨中起跑，沿著海岸與港灣推進 21.4 公里，重返 Stradun 古城石板道衝線。",
        "desc_en": "Running 21.4 km from Old Town past Gruž Harbor and Rijeka Dubrovačka back to Stradun in the rain.",
    },
    {
        "filename": "chapter_card_03_split_plitvice.png",
        "backdrop": "60_0505_plitvice_falls_wide.jpg",
        "accent": (108, 198, 168, 255),  # Plitvice emerald
        "eyebrow": "CHAPTER 03   ·   MAY 02 – MAY 06, 2016",
        "title_zh": "史普利特與十六湖國家公園",
        "title_en": "SPLIT  &  PLITVICE LAKES",
        "desc_zh": "從戴克里先皇宮的石巷與港灣出發，深入克羅埃西亞最純淨的翠綠瀑布與木棧道。",
        "desc_en": "From Diocletian’s Palace and the Adriatic Riva to three days among Plitvice’s emerald waterfalls.",
    },
    {
        "filename": "chapter_card_04_slovenia.png",
        "backdrop": "91_0509_bled_sunset_castle.jpg",
        "accent": (132, 186, 232, 255),  # Alpine twilight blue
        "eyebrow": "CHAPTER 04   ·   MAY 07 – MAY 10, 2016",
        "title_zh": "斯洛維尼亞 · 地底奇觀與布萊德湖",
        "title_en": "ZAGREB · LJUBLJANA · CAVES · LAKE BLED",
        "desc_zh": "行經雙城古城與鐘乳石地底峽谷，在布萊德湖的粉紅夕陽與晨霧倒影間放慢腳步。",
        "desc_en": "Past Predjama Castle and subterranean limestone caves to sunset and mirror mornings at Lake Bled.",
    },
    {
        "filename": "chapter_card_05_vienna.png",
        "backdrop": "107_0512_schoenbrunn_reflect.jpg",
        "accent": (218, 188, 128, 255),  # Imperial gold
        "eyebrow": "CHAPTER 05   ·   MAY 11 – MAY 13, 2016   ·   FINALE",
        "title_zh": "終章：帝國維也納",
        "title_en": "IMPERIAL VIENNA FINALE",
        "desc_zh": "漫步史蒂芬大教堂、霍夫堡皇宮與美泉宮紫藤長廊，在舒伯特小夜曲中告別歐陸春日。",
        "desc_en": "St. Stephen’s Cathedral, Hofburg, Schönbrunn’s wisteria tunnel, and a farewell toast in Vienna.",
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
        img = img.filter(ImageFilter.GaussianBlur(radius=28))
        img = ImageEnhance.Brightness(img).enhance(0.30)
        img = ImageEnhance.Color(img).enhance(0.55)
    else:
        img = Image.new("RGB", (W, H), (16, 22, 30))

    # Subtle radial-like vignette overlay using dark tint layer
    overlay = Image.new("RGBA", (W, H), (10, 14, 20, 115))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(img)

    f_eyebrow = load_font(FONT_LATIN, 46, index=0)
    f_title_zh = load_font(FONT_CJK_BOLD, 134, index=7)  # Songti TC Regular (Traditional Chinese)
    f_title_dot = load_font(FONT_LATIN, 112, index=0)
    f_title_en = load_font(FONT_LATIN, 56, index=0)
    f_desc_zh = load_font(FONT_CJK_BOLD, 54, index=7)
    f_desc_latin = load_font(FONT_LATIN, 44, index=0)
    f_desc_en = load_font(FONT_LATIN, 38, index=0)

    accent = spec["accent"]
    # Hairline horizontal decorative rules (cleanly separated from eyebrow & desc)
    draw.rectangle([(W // 2 - 140, 760), (W // 2 + 140, 765)], fill=accent)
    draw.rectangle([(W // 2 - 520, 1255), (W // 2 + 520, 1258)], fill=(255, 255, 255, 95))

    draw_centered_tracked(draw, spec["eyebrow"], 660, f_eyebrow, accent, tracking=8)
    draw_centered_tracked(draw, spec["title_zh"], 835, f_title_zh, (250, 248, 244, 255), tracking=6, latin_font=f_title_dot, latin_y_offset=12)
    draw_centered_tracked(draw, spec["title_en"], 1085, f_title_en, (224, 230, 238, 235), tracking=12)
    draw_centered_tracked(draw, spec["desc_zh"], 1320, f_desc_zh, (242, 242, 240, 240), tracking=3, latin_font=f_desc_latin, latin_y_offset=10)
    draw_centered_tracked(draw, spec["desc_en"], 1435, f_desc_en, (205, 212, 222, 215), tracking=2)

    out = STAGE_DIR / spec["filename"]
    img.convert("RGB").save(out, quality=95)
    print(f"Wrote {out}")
    return out


if __name__ == "__main__":
    for ch in CHAPTERS:
        render_card(ch)
