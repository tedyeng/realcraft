#!/usr/bin/env python3
"""
主題專案檔：2024 東京金秋銀杏・九日紀行 (projects/tokyo_ginkgo_2024.py)
行程依拍攝時間序編排（2024-11-28 ～ 2024-12-05）：
  Day 1 (11/28) 立川・昭和記念公園（百年大銀杏 ＆ 日本庭園夜楓倒影）
  Day 2 (11/29) 豐洲・teamLab Planets
  Day 3 (11/30) 皇居乾通り ＆ 日比谷公園
  Day 4 (12/01) 埼玉・別所沼公園（水杉鏡湖）＋ 明治神宮外苑（銀杏大道日與夜）
  Day 5 (12/02) 高尾山紅葉 ＋ 國立大學通銀杏大道
  Day 6 (12/03) 東京大學本鄉校區（百年銀杏）＋ 小石川後樂園（江戶庭園紅楓）
  Day 7 (12/04) 井之頭恩賜公園 ＋ 麻布台之丘（藍調東京鐵塔暮色）
  Day 8 (12/05) 所澤・角川武藏野博物館（書架劇場投影）

色域鐵律：
  - 所有 iPhone .MOV / .mov（11-28 ～ 12-04）均為 BT.2020 HLG HDR → hdr=True
  - 所有 Sony 12-05/C001x.MP4 均為 Rec.709 SDR → hdr=False
  - 所有 Sony A7C II 33MP JPEG 靜態照片均為 SDR → hdr=False

排除素材：
  - 損毀檔 11-29/IMG_0014.mov 與過短鏡頭 11-29/IMG_0020..0022.mov
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "東京賞銀杏"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_tokyo_ginkgo_2024"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def resolve_parallax_intro(env_key: str, stem_4k: str, stem_preview: str) -> Path:
    """優先使用環境變數，否則選用 4K60 正式序章，若尚未產出則退回 720p30 預覽序章。"""
    override = os.environ.get(env_key)
    if override:
        return Path(override)
    p4k = DEFAULT_OUTPUT_DIR / stem_4k
    if p4k.is_file():
        return p4k
    return DEFAULT_OUTPUT_DIR / stem_preview


PARALLAX_INTRO_9S = resolve_parallax_intro(
    "PARALLAX_INTRO_9S",
    "tokyo-ginkgo-2024-parallax-intro-9s-4k.mp4",
    "tokyo-ginkgo-2024-parallax-intro-15s-preview.mp4",
)
PARALLAX_INTRO_15S = resolve_parallax_intro(
    "PARALLAX_INTRO_15S",
    "tokyo-ginkgo-2024-parallax-intro-15s-4k.mp4",
    "tokyo-ginkgo-2024-parallax-intro-15s-preview.mp4",
)
PARALLAX_INTRO_24S = resolve_parallax_intro(
    "PARALLAX_INTRO_24S",
    "tokyo-ginkgo-2024-parallax-intro-24s-4k.mp4",
    "tokyo-ginkgo-2024-parallax-intro-24s-preview.mp4",
)


def photo_path(day: str, filename: str) -> str:
    """優先讀取本機已快取之 33MP Sony JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / f"{day}_{filename}"
    if cached.is_file():
        return str(cached)
    return str(PHOTO_DIR / day / "jpeg" / filename)


PHOTO_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.05"
SONY_MUSEUM_GRADE = "eq=contrast=1.06:brightness=0.03:gamma=1.16:saturation=1.10"

# ==============================================================================
# 1. Edition "short"：精華電影版（9s 4K視差序章 + 主片約 57s ≈ 66s，收斂於 60–75s）
#    完全避開繪畫館與東京鐵塔視差重複，並關閉環境原音消除背景人聲
# ==============================================================================
SHORT_CLIPS = [
    # Day 1：立川・昭和記念公園 (11/28)
    clip("11-28/IMG_0019.mov", 2.2, 3.2, hdr=True,
         caption=("立川・昭和記念公園  |  SHOWA KINEN PARK", 2.4)),
    clip("11-28/IMG_0030.mov", 27.5, 3.0, hdr=True, trans="none"),
    clip(photo_path("11-28", "DSC04707.jpg"), 0.0, 3.0, hdr=False, trans="fade", trans_dur=0.35, zoom=True, exposure=PHOTO_GRADE),

    # Day 2：豐洲・teamLab Planets (11/29)
    clip("11-29/IMG_0017.mov", 13.0, 2.8, hdr=True, trans="fadeblack", trans_dur=0.45,
         caption=("豐洲・teamLab Planets  |  TOYOSU, TOKYO", 2.4)),
    clip("11-29/IMG_0029.mov", 6.0, 2.6, hdr=True, trans="none"),

    # Day 3：皇居乾通り・日比谷公園 (11/30)
    clip(photo_path("11-30", "DSC05559.jpg"), 0.0, 2.6, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE,
         caption=("皇居乾通り・日比谷公園  |  IMPERIAL PALACE & HIBIYA", 2.4)),
    clip("11-30/IMG_1882.MOV", 2.0, 2.4, hdr=True, trans="fade", trans_dur=0.35),
    clip("11-30/IMG_1929.MOV", 1.5, 2.4, hdr=True, trans="none"),

    # Day 4：埼玉別所沼公園 ＋ 明治神宮外苑 (12/01)
    clip("12-01/IMG_2016.MOV", 7.5, 2.6, hdr=True, trans="fadeblack", trans_dur=0.45,
         caption=("埼玉・別所沼公園  |  BESSHONUMA PARK, SAITAMA", 2.2)),
    clip("12-01/IMG_2109.MOV", 10.5, 2.8, hdr=True, trans="fadeblack", trans_dur=0.45,
         caption=("明治神宮外苑・銀杏大道  |  MEIJI JINGU GAIEN", 2.4)),
    clip("12-01/IMG_2150.MOV", 15.6, 3.4, hdr=True, trans="none"),

    # Day 5：高尾山紅葉・國立大學通 (12/02)
    clip("12-02/IMG_2264.MOV", 11.0, 2.8, hdr=True, trans="fadeblack", trans_dur=0.45,
         caption=("高尾山・國立大學通  |  MT. TAKAO & KUNITACHI", 2.4)),
    clip("12-02/IMG_2274.MOV", 18.0, 2.6, hdr=True, trans="none"),
    clip("12-02/IMG_2379.MOV", 6.0, 2.8, hdr=True, trans="none"),

    # Day 6：東京大學・小石川後樂園 (12/03)
    clip(photo_path("12-03", "DSC08071.jpg"), 0.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE,
         caption=("東京大學・小石川後樂園  |  UTOKYO & KOISHIKAWA", 2.4)),
    clip("12-03/IMG_2583.MOV", 2.0, 3.0, hdr=True, trans="fade", trans_dur=0.35),

    # Day 7：井之頭恩賜公園 (12/04)
    clip("12-04/IMG_2624.MOV", 1.5, 2.8, hdr=True, trans="fadeblack", trans_dur=0.45,
         caption=("井之頭恩賜公園  |  INOKASHIRA PARK", 2.2)),

    # Day 8：所澤・角川武藏野博物館 (12/05，Sony Rec.709 SDR → hdr=False)
    clip("12-05/C0014.MP4", 12.5, 3.6, hdr=False, trans="fadeblack", trans_dur=0.45, exposure=SONY_MUSEUM_GRADE,
         caption=("所澤・角川武藏野博物館  |  KADOKAWA CULTURE MUSEUM", 2.6)),

    # 終章：外苑夜燈 ＋ 麻布台藍調東京鐵塔
    clip("12-01/IMG_2170.MOV", 1.0, 3.8, hdr=True, trans="fadeblack", trans_dur=0.50,
         caption=("暮色東京・金秋餘韻  |  TWILIGHT IN TOKYO", 2.6)),
    clip(photo_path("12-04", "DSC08488.jpg"), 0.0, 4.4, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE),
]

# ==============================================================================
# 2. Edition "C"：完整九日紀行典藏版（24s 4K視差序章 + 主片 ~194s + 3s 片尾 ≈ 221s）
#    搭配輕快明亮木吉他散步感配樂（BGM_LONG_1 + BGM_LONG_2），移除晃動與重複段
# ==============================================================================
PLAN_C_CLIPS = [
    # --- 第一章：立川・昭和記念公園 (11/28) ---
    clip("11-28/IMG_0019.mov", 1.8, 4.4, hdr=True,
         caption=("第一章 · 立川昭和記念公園  |  SHOWA KINEN PARK", 3.4)),
    clip(photo_path("11-28", "DSC03990.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("11-28/IMG_0030.mov", 1.2, 3.4, hdr=True, trans="fade", trans_dur=0.40),
    # 已移除原 00:38–00:43 晃動且尾端暗角片段（IMG_0030 @ 26.5s），改以穩定靜態紅葉倒影銜接
    clip(photo_path("11-28", "DSC04257.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("11-28", "DSC04037.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("11-28", "DSC04707.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),

    # --- 第二章：豐洲・teamLab Planets (11/29) ---
    clip("11-29/IMG_0017.mov", 12.5, 4.6, hdr=True, trans="fadeblack", trans_dur=0.55,
         caption=("第二章 · 豐洲 teamLab Planets  |  TOYOSU, TOKYO", 3.4)),
    clip("11-29/IMG_0029.mov", 5.5, 4.8, hdr=True, trans="none"),

    # --- 第三章：皇居乾通り ＆ 日比谷公園 (11/30) ---
    clip(photo_path("11-30", "DSC05500.jpg"), 0.0, 3.4, hdr=False, trans="fadeblack", trans_dur=0.55, zoom=True, exposure=PHOTO_GRADE,
         caption=("第三章 · 皇居乾通り ＆ 日比谷公園  |  IMPERIAL PALACE & HIBIYA", 3.6)),
    clip("11-30/IMG_1872.MOV", 1.5, 4.0, hdr=True, trans="fade", trans_dur=0.40),
    clip(photo_path("11-30", "DSC05559.jpg"), 0.0, 3.6, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("11-30/IMG_1875.MOV", 16.5, 4.6, hdr=True, trans="fade", trans_dur=0.40),
    clip("11-30/IMG_1882.MOV", 1.8, 4.2, hdr=True, trans="none"),
    clip("11-30/IMG_1929.MOV", 1.2, 4.2, hdr=True, trans="none"),
    clip(photo_path("11-30", "DSC05859.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, exposure=PHOTO_GRADE),

    # --- 第四章：埼玉別所沼公園 ＆ 明治神宮外苑日與夜 (12/01) ---
    # 精簡水杉鏡湖重複角度，保留晴空構圖、湖畔代表鏡與倒影收束
    clip(photo_path("12-01", "DSC06129.jpg"), 0.0, 3.4, hdr=False, trans="fadeblack", trans_dur=0.55, zoom=True, exposure=PHOTO_GRADE,
         caption=("第四章 · 埼玉別所沼公園  |  BESSHONUMA PARK, SAITAMA", 3.2)),
    clip("12-01/IMG_2016.MOV", 7.5, 4.2, hdr=True, trans="fade", trans_dur=0.40),
    clip(photo_path("12-01", "DSC06386.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),

    clip(photo_path("12-01", "DSC06509.jpg"), 0.0, 3.6, hdr=False, trans="fadeblack", trans_dur=0.55, zoom=True, exposure=PHOTO_GRADE,
         caption=("明治神宮外苑・銀杏大道日與夜  |  MEIJI JINGU GAIEN", 3.6)),
    clip("12-01/IMG_2109.MOV", 10.5, 4.0, hdr=True, trans="fade", trans_dur=0.40),
    clip("12-01/IMG_2150.MOV", 15.6, 4.4, hdr=True, trans="none"),
    clip("12-01/IMG_2152.MOV", 4.5, 4.2, hdr=True, trans="none"),
    clip("12-01/IMG_2162.MOV", 23.5, 4.4, hdr=True, trans="fade", trans_dur=0.40),
    clip(photo_path("12-01", "DSC06799.jpg"), 0.0, 3.6, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("12-01/IMG_2170.MOV", 0.8, 4.8, hdr=True, trans="fade", trans_dur=0.40),

    # --- 第五章：高尾山紅葉 ＆ 國立大學通 (12/02) ---
    clip("12-02/IMG_2264.MOV", 10.5, 4.6, hdr=True, trans="fadeblack", trans_dur=0.55,
         caption=("第五章 · 高尾山紅葉  |  MT. TAKAO, TOKYO", 3.4)),
    clip("12-02/IMG_2274.MOV", 17.0, 4.6, hdr=True, trans="none"),
    clip(photo_path("12-02", "DSC06905.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("12-02/IMG_2301.MOV", 10.5, 4.4, hdr=True, trans="fade", trans_dur=0.40),
    clip(photo_path("12-02", "DSC07001.jpg"), 0.0, 3.6, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),

    clip(photo_path("12-02", "DSC05124.jpg"), 0.0, 3.4, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=True, exposure=PHOTO_GRADE,
         caption=("國立・大學通銀杏並木  |  DAIGAKU-DORI, KUNITACHI", 3.2)),
    clip("12-02/IMG_2379.MOV", 5.5, 4.8, hdr=True, trans="fade", trans_dur=0.40),

    # --- 第六章：東京大學本鄉校區 ＆ 小石川後樂園 (12/03) ---
    clip(photo_path("12-03", "DSC05246.jpg"), 0.0, 3.6, hdr=False, trans="fadeblack", trans_dur=0.55, zoom=True, exposure=PHOTO_GRADE,
         caption=("第六章 · 東京大學本鄉校區  |  UNIVERSITY OF TOKYO", 3.4)),
    clip(photo_path("12-03", "DSC08071.jpg"), 0.0, 4.0, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),

    clip(photo_path("12-03", "DSC08161.jpg"), 0.0, 3.8, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=True, exposure=PHOTO_GRADE,
         caption=("小石川後樂園・江戶庭園紅楓  |  KOISHIKAWA KORAKUEN", 3.4)),
    clip("12-03/IMG_2565.MOV", 23.0, 4.6, hdr=True, trans="fade", trans_dur=0.40),
    clip("12-03/IMG_2583.MOV", 1.8, 4.4, hdr=True, trans="none"),
    clip("12-03/IMG_2587.MOV", 2.2, 4.0, hdr=True, trans="none"),
    clip("12-03/IMG_2590.MOV", 1.8, 4.4, hdr=True, trans="none"),
    clip(photo_path("12-03", "DSC08281.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),

    # --- 第七章：井之頭恩賜公園 ＆ 麻布台之丘 (12/04) ---
    clip("12-04/IMG_2624.MOV", 1.2, 4.4, hdr=True, trans="fadeblack", trans_dur=0.55,
         caption=("第七章 · 井之頭恩賜公園  |  INOKASHIRA PARK", 3.4)),
    clip("12-04/IMG_2652.MOV", 1.8, 4.0, hdr=True, trans="none"),
    clip("12-04/IMG_2666.MOV", 1.8, 4.4, hdr=True, trans="none"),
    clip(photo_path("12-04", "DSC08430.jpg"), 0.0, 3.6, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),

    # --- 第八章 / 終章：所澤角川武藏野博物館 (12/05 Sony SDR) ＆ 暮色東京鐵塔 ---
    # 精簡書架光雕投影停留，提升推進感
    clip(photo_path("12-05", "DSC08804.jpg"), 0.0, 3.2, hdr=False, trans="fadeblack", trans_dur=0.55, zoom=True, exposure=PHOTO_GRADE,
         caption=("第八章 · 角川武藏野博物館  |  KADOKAWA CULTURE MUSEUM", 3.2)),
    clip(photo_path("12-05", "DSC08939.jpg"), 0.0, 3.0, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("12-05/C0016.MP4", 10.5, 3.6, hdr=False, trans="fade", trans_dur=0.40, exposure=SONY_MUSEUM_GRADE),
    clip("12-05/C0019.MP4", 10.5, 3.6, hdr=False, trans="none", exposure=SONY_MUSEUM_GRADE),

    clip(photo_path("12-04", "DSC08615.jpg"), 0.0, 3.2, hdr=False, trans="fadeblack", trans_dur=0.55, zoom=True, exposure=PHOTO_GRADE,
         caption=("暮色東京・金秋餘韻  |  TWILIGHT IN TOKYO", 3.2)),
    clip(photo_path("12-04", "DSC08488.jpg"), 0.0, 4.6, hdr=False, trans="fade", trans_dur=0.50, zoom=True, exposure=PHOTO_GRADE),
]

BGM_SHORT = "audiojungle-26691354-emotional-uplifting-cinematic-piano-orchestra/Emotional Uplifting Cinematic Piano Orchestra Short wav.wav"
BGM_LONG = "audiojungle-26691354-emotional-uplifting-cinematic-piano-orchestra/Emotional Uplifting Cinematic Piano Orchestra Long wav.wav"
BGM_LONG_1 = "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/Inspiring and Uplifting Acoustic Travel Upbeat Background_01.WAV"
BGM_LONG_2 = "audiojungle-28299565-acoustic-guitar/Full V.wav"

PROJECT = ThemeProject(
    theme_id="tokyo_ginkgo_2024",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="東京金秋・銀杏紀",
    title_badge="立川・皇居・外苑・高尾・所澤",
    title_seal="杏",
    title_sub="TOKYO GOLDEN AUTUMN  |  NOV - DEC 2024",
    outro_text="TOKYO GOLDEN AUTUMN  ·  NOV - DEC 2024",
    bar_h=120,
    intro_dim_alpha=0.40,
    title_fade_out_start=4.00,
    title_fade_out_sec=0.90,
    fade_out_sec=1.50,
    outro_black_hold_sec=3.00,
    outro_dur_sec=3.00,
    outro_fade_in_sec=0.65,
    outro_fade_out_sec=0.90,
    outro_font_scale=1.55,
    caption_font_scale=1.42,
    color_grade="eq=contrast=1.06:saturation=1.07,colorbalance=rs=0.015:gs=0.005:bs=-0.015:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.01:gs=0.005:bs=-0.01:rh=0.025:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="精華電影版 (約66秒九日高光 + 4K視差序章)",
            output_stem="2024_東京金秋銀杏_九日紀行_精華電影版",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BGM_SHORT],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.45,
            bgm_fade_out_sec=3.60,
            bgm_fade_out_curve="qsin",
            custom_intro_video=PARALLAX_INTRO_9S,
            custom_intro_trans="fadeblack",
            custom_intro_trans_dur=0.60,
            custom_intro_skip_title=True,
        ),
        "C": EditionSpec(
            name="完整典藏版 (約3分40秒八章紀行 + 4K視差序章)",
            output_stem="2024_東京金秋銀杏_九日紀行_完整典藏版",
            clips=PLAN_C_CLIPS,
            bgm_mode="playlist",
            bgm_tracks=[BGM_LONG_1, BGM_LONG_2],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.45,
            bgm_fade_out_sec=4.00,
            bgm_fade_out_curve="qsin",
            custom_intro_video=PARALLAX_INTRO_24S,
            custom_intro_trans="fadeblack",
            custom_intro_trans_dur=0.60,
            custom_intro_skip_title=True,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2024東京金秋銀杏_精華電影版.jpg",
            src_file=photo_path("12-01", "DSC06509.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  CINEMATIC EDITION",
            main_title="東京金秋・銀杏紀",
            sub_title="九日紅葉銀杏巡禮 × 明治神宮外苑黃金大道",
            en_footer="MEIJI JINGU GAIEN, TOKYO  |  DEC 2024",
            accent_rgba=(245, 200, 95, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2024東京金秋銀杏_昭和記念夜楓.jpg",
            src_file=photo_path("11-28", "DSC04707.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  AUTUMN ILLUMINATION",
            main_title="昭和記念・夜楓鏡湖",
            sub_title="日本庭園點燈倒影 × 黃金銀杏與高尾山紅葉",
            en_footer="SHOWA KINEN PARK, TACHIKAWA  |  NOV 2024",
            accent_rgba=(250, 175, 110, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_3_2024東京金秋銀杏_完整九日典藏版.jpg",
            src_file=photo_path("12-04", "DSC08488.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  COMPLETE ARCHIVE",
            main_title="暮色東京・金秋餘韻",
            sub_title="麻布台藍調東京鐵塔 × 八大名所完整典藏",
            en_footer="AZABUDAI HILLS, TOKYO  |  DEC 2024",
            accent_rgba=(245, 185, 120, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
