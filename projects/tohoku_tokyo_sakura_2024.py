#!/usr/bin/env python3
"""
主題專案檔：2024 東北・關東追櫻六日紀行 (projects/tohoku_tokyo_sakura_2024.py)
行程依 UTC/JST 嚴格時間序編排（2024-04-03 ～ 2024-04-08）：
  Day 1 (04/03) 宮城・松島海岸 ＆ 福浦橋
  Day 2 (04/04) 埼玉・大宮公園
  Day 3 (04/05) 福島・花見山公園
  Day 4 (04/06) 東京・上野恩賜公園（含不忍池天鵝船＆櫻花電車照片）
  Day 5 (04/07) 埼玉川越・新河岸川櫻花舟遊
  Day 6 (04/08) 宮城仙台・西公園 (DJI_0149..0151) ＋ 仙台・錦町公園 (DJI_0152..0153, C0011..C0015)

特色：
  - 5 景 Sony A7C II 4K 2.5D 視差序章（short 接 15s；B / C 接 24s，目前採用 720p30 預覽版）
  - 3 張 YouTube 縮圖皆採用 24MP Sony 全片幅 JPEG 實拍照片製作
  - 影片內適時穿插 Sony JPEG（平滑 3% Ken Burns 推鏡）補強松島福浦橋、上野不忍池與川越彩燈等經典角度
  - 全部 37 支原始素材皆為 SDR（嚴禁對 Sony C00xx.MP4 設定 hdr=True）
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
        str(Path.home() / "Videos" / "Life" / "2024" / "宮城、福島、東京賞櫻"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "宮城、福島、東京賞櫻"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_tohoku_2024"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))

# 4K 60fps 正式版視差序章預設路徑
PARALLAX_INTRO_15S = Path(
    os.environ.get(
        "PARALLAX_INTRO_15S",
        str(DEFAULT_OUTPUT_DIR / "tohoku-tokyo-sakura-parallax-intro-15s-4k.mp4"),
    )
)
PARALLAX_INTRO_24S = Path(
    os.environ.get(
        "PARALLAX_INTRO_24S",
        str(DEFAULT_OUTPUT_DIR / "tohoku-tokyo-sakura-parallax-intro-24s-4k.mp4"),
    )
)


def photo_path(day: str, filename: str) -> str:
    """優先讀取本機已快取之 24MP Sony JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / f"{day}_{filename}"
    if cached.is_file():
        return str(cached)
    return str(PHOTO_DIR / day / "jpeg" / filename)


# 雙機位中性調色補償（避免白櫻過曝、陰天松島／大宮偏灰，並維持油菜花自然不螢光）
SONY_BAY_GRADE = "eq=contrast=1.06:brightness=-0.01:saturation=1.08"
SONY_CANAL_GRADE = "eq=contrast=1.05:brightness=-0.03:saturation=1.04"
SONY_PARK_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.06"
PHOTO_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.05"
DJI_OVERCAST_GRADE = "eq=contrast=1.05:brightness=0.005:saturation=1.06"
DJI_FLOWER_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.04"
DJI_BOAT_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.05"
DJI_PARK_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.05"

# ==============================================================================
# 1. Edition "short"：精華預告電影版（15s 視差序章 shift=+14.4s + 主片 ~83.1s = 97.5s）
#    精準對齊 BGM_SHORT natural_end_sec=97.5s
# ==============================================================================
SHORT_CLIPS = [
    # 宮城・松島海岸 ＆ 福浦橋 (04/03)
    clip("C0002.MP4", 7.5, 3.8, hdr=False, zoom=True, exposure=SONY_BAY_GRADE,
         caption=("宮城・松島海岸 ＆ 福浦橋  |  MATSUSHIMA BAY, MIYAGI", 3.2)),
    clip(photo_path("04-03", "DSC01715.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("DJI_0125.MOV", 14.0, 3.8, hdr=False, trans="fade", trans_dur=0.40, exposure=DJI_OVERCAST_GRADE),

    # 埼玉・大宮公園 (04/04)
    clip("DJI_0127.MOV", 8.0, 4.4, hdr=False, trans="fadeblack", trans_dur=0.50, exposure=DJI_OVERCAST_GRADE,
         caption=("埼玉・大宮公園  |  OMIYA PARK, SAITAMA", 3.0)),
    clip("DJI_0132.MOV", 52.5, 3.8, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),

    # 福島・花見山公園 (04/05)
    clip("DJI_0133.MOV", 2.5, 4.8, hdr=False, trans="fadeblack", trans_dur=0.50, exposure=DJI_FLOWER_GRADE,
         caption=("福島・花見山公園  |  HANAMIYAMA PARK, FUKUSHIMA", 3.2)),
    clip("DJI_0141.MOV", 7.5, 4.2, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE),
    clip("DJI_0142.MOV", 66.0, 5.4, hdr=False, trans="none", zoom=True, exposure=DJI_FLOWER_GRADE),

    # 東京・上野恩賜公園 (04/06)
    clip("C0003.MP4", 2.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.50, exposure=SONY_CANAL_GRADE,
         caption=("東京・上野恩賜公園  |  UENO PARK, TOKYO", 2.5)),
    clip(photo_path("04-06", "DSC03622.jpg"), 0.0, 4.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),

    # 川越・新河岸川櫻花舟遊 (04/07) — 單一防手震橋上鏡頭 C0005（移除 C0007 跳剪）＋ 船上互動 ＋ 櫻花水面倒影
    clip(photo_path("04-07", "DSC04452.jpg"), 0.0, 4.6, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=True, exposure=PHOTO_GRADE,
         caption=("川越・新河岸川櫻花舟  |  SHINGASHI RIVER, KAWAGOE", 3.4)),
    clip("C0005.MP4", 7.5, 6.8, hdr=False, trans="fade", trans_dur=0.40, stabilize=True, exposure=SONY_CANAL_GRADE),
    clip("DJI_0145.MOV", 11.2, 6.2, hdr=False, trans="none", exposure=DJI_BOAT_GRADE, ambient=2.2, duck_bgm=0.30),
    clip("DJI_0144.MOV", 46.5, 3.6, hdr=False, trans="none", exposure=DJI_BOAT_GRADE),

    # 宮城仙台・西公園 (04/08：DJI_0149..0151)
    clip("DJI_0149.MOV", 19.5, 3.4, hdr=False, trans="fadeblack", trans_dur=0.50, exposure=DJI_PARK_GRADE,
         caption=("宮城仙台・西公園  |  NISHI PARK, SENDAI", 2.8)),
    clip("DJI_0150.MOV", 46.5, 3.2, hdr=False, trans="none", exposure=DJI_PARK_GRADE),

    # 仙台・錦町公園 (04/08：移除 DJI_0152 同檔跳剪與 C0014 跳剪，單一連續跳繩收尾跑開瞬間淡出)
    clip("DJI_0152.MOV", 111.5, 3.8, hdr=False, trans="fadeblack", trans_dur=0.50, exposure=DJI_PARK_GRADE,
         caption=("仙台・錦町公園  |  NISHIKICHO PARK, SENDAI", 3.0)),
    clip("C0011.MP4", 6.0, 3.8, hdr=False, trans="none", exposure=SONY_PARK_GRADE),
    clip("C0015.MP4", 11.9, 8.0, hdr=False, trans="fade", trans_dur=0.50, exposure=SONY_PARK_GRADE),
]

# ==============================================================================
# 2. Edition "C"：Slow TV 完整家庭典藏版（已定案取代 B 方案，含 24s 4K 視差序章，約 05:41）
# ==============================================================================
PLAN_C_CLIPS = [
    # --- 第一章：宮城・松島海岸 ＆ 福浦橋 (04/03) ---
    clip("C0002.MP4", 7.5, 5.2, hdr=False, zoom=True, exposure=SONY_BAY_GRADE,
         caption=("第一章 · 宮城松島海岸 ＆ 福浦橋  |  MATSUSHIMA BAY, MIYAGI", 4.2)),
    clip(photo_path("04-03", "DSC01364.jpg"), 0.0, 4.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("04-03", "DSC01715.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("C0001.MP4", 7.0, 6.4, hdr=False, trans="fade", trans_dur=0.50, exposure=SONY_BAY_GRADE),
    clip("C0001.MP4", 20.5, 5.0, hdr=False, trans="none", zoom=True, exposure=SONY_BAY_GRADE),
    clip("DJI_0125.MOV", 14.0, 3.8, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),
    # 現場原音 1：福浦島步道驚嘆松樹造型（人聲大幅增強 + 配樂深幅閃避 -15dB）
    clip("DJI_0125.MOV", 17.8, 6.2, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE, ambient=4.6, duck_bgm=0.18),
    # 修剪 00:58–00:59 起手大晃動，由 40.5s 穩定中段切入
    clip("DJI_0125.MOV", 40.5, 3.8, hdr=False, trans="none", zoom=True, exposure=DJI_OVERCAST_GRADE),

    # --- 第二章：埼玉・大宮公園 (04/04) ---
    clip("DJI_0126.MOV", 2.5, 3.8, hdr=False, trans="fadeblack", trans_dur=0.60, exposure=DJI_OVERCAST_GRADE,
         caption=("第二章 · 埼玉大宮公園  |  OMIYA PARK, SAITAMA", 4.2)),
    clip(photo_path("04-04", "DSC01858.jpg"), 0.0, 4.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("DJI_0126.MOV", 21.0, 3.8, hdr=False, trans="fade", trans_dur=0.40, exposure=DJI_OVERCAST_GRADE),
    clip("DJI_0127.MOV", 8.0, 4.4, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),
    clip("DJI_0127.MOV", 20.5, 4.0, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),
    clip("DJI_0128.MOV", 8.0, 3.6, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),
    clip("DJI_0129.MOV", 8.0, 3.6, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),
    clip("DJI_0130.MOV", 8.0, 3.6, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),
    clip(photo_path("04-04", "DSC02703.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("DJI_0131.MOV", 2.8, 3.2, hdr=False, trans="fade", trans_dur=0.40, exposure=DJI_OVERCAST_GRADE),
    clip("DJI_0132.MOV", 2.5, 4.8, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),
    clip("DJI_0132.MOV", 14.0, 3.6, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),
    # 僅保留單一連續鏡頭走近鳥居（移除 01:50.0 → 01:50.5 同鏡跳剪）
    clip("DJI_0132.MOV", 52.5, 5.6, hdr=False, trans="none", exposure=DJI_OVERCAST_GRADE),

    # --- 第三章：福島・花見山公園 (04/05，精簡重複走路片段約 25%) ---
    clip("DJI_0133.MOV", 2.5, 4.8, hdr=False, trans="fadeblack", trans_dur=0.60, exposure=DJI_FLOWER_GRADE,
         caption=("第三章 · 福島花見山公園  |  HANAMIYAMA PARK, FUKUSHIMA", 4.2)),
    clip(photo_path("04-05", "DSC03331.jpg"), 0.0, 4.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("DJI_0134.MOV", 20.5, 4.4, hdr=False, trans="fade", trans_dur=0.40, exposure=DJI_FLOWER_GRADE),
    clip("DJI_0135.MOV", 26.5, 4.0, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE),
    # 現場原音 2：花見山步道仰望櫻花驚呼（人聲大幅增強 + 配樂深幅閃避 -15dB）
    clip("DJI_0135.MOV", 30.8, 6.2, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE, ambient=4.6, duck_bgm=0.18),
    clip("DJI_0136.MOV", 33.5, 4.2, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE),
    clip("DJI_0137.MOV", 7.5, 3.8, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE),
    clip("DJI_0138.MOV", 8.0, 3.8, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE),
    clip("DJI_0138.MOV", 59.5, 4.4, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE),
    clip("DJI_0140.MOV", 14.0, 3.8, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE),
    clip("DJI_0141.MOV", 7.5, 4.2, hdr=False, trans="none", exposure=DJI_FLOWER_GRADE),
    clip(photo_path("04-05", "DSC03283.jpg"), 0.0, 4.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("DJI_0142.MOV", 33.5, 3.8, hdr=False, trans="fade", trans_dur=0.40, exposure=DJI_FLOWER_GRADE),
    clip("DJI_0142.MOV", 66.0, 5.4, hdr=False, trans="none", zoom=True, exposure=DJI_FLOWER_GRADE),

    # --- 第四章：東京上野 ＆ 川越新河岸川櫻花舟 (04/06–04/07，精簡搭船視角約 25%) ---
    clip("C0003.MP4", 0.5, 6.8, hdr=False, trans="fadeblack", trans_dur=0.60, exposure=SONY_CANAL_GRADE,
         caption=("第四章 · 東京上野恩賜公園  |  UENO PARK, TOKYO", 4.2)),
    clip(photo_path("04-06", "DSC03553.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("04-06", "DSC03622.jpg"), 0.0, 4.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("04-06", "DSC03761.jpg"), 0.0, 4.8, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("04-06", "DSC03969.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("04-07", "DSC04452.jpg"), 0.0, 4.6, hdr=False, trans="fadeblack", trans_dur=0.60, zoom=True, exposure=PHOTO_GRADE,
         caption=("川越・新河岸川櫻花舟遊  |  SHINGASHI RIVER, KAWAGOE", 4.2)),
    # 橋上俯拍：僅保留小船划進畫面的穩定連續鏡頭（移除空河道切小船跳剪）
    clip("C0005.MP4", 7.5, 6.8, hdr=False, trans="fade", trans_dur=0.40, stabilize=True, exposure=SONY_CANAL_GRADE),
    # 船上與岸邊精選代表性視角（駛入櫻花隧道 -> 船上互動 -> 岸邊拍船 -> 櫻花水面倒影 -> 櫻花穹頂收束）
    clip("DJI_0143.MOV", 10.5, 5.4, hdr=False, trans="none", exposure=DJI_BOAT_GRADE),
    # 現場原音 3：舟上錯身揮手笑聲互動
    clip("DJI_0145.MOV", 11.2, 6.2, hdr=False, trans="none", exposure=DJI_BOAT_GRADE, ambient=1.05, duck_bgm=0.52),
    clip(photo_path("04-07", "DSC04615.jpg"), 0.0, 5.0, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),
    clip("DJI_0144.MOV", 46.5, 6.4, hdr=False, trans="fade", trans_dur=0.40, exposure=DJI_BOAT_GRADE),
    clip("DJI_0148.MOV", 19.5, 5.6, hdr=False, trans="fade", trans_dur=0.40, exposure=DJI_BOAT_GRADE),

    # --- 終章：宮城仙台・西公園 (04/08：DJI_0149..0151) ---
    clip("DJI_0149.MOV", 19.5, 6.0, hdr=False, trans="fadeblack", trans_dur=0.60, exposure=DJI_PARK_GRADE,
         caption=("終章 · 宮城仙台西公園  |  NISHI PARK, SENDAI", 4.2)),
    clip("DJI_0149.MOV", 27.0, 5.8, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0149.MOV", 36.5, 5.2, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    # 精簡西公園步道：僅保留 1 段最穩定連續畫面，直接銜接仰拍櫻花天空
    clip("DJI_0150.MOV", 46.5, 6.2, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0150.MOV", 93.0, 5.2, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0151.MOV", 14.0, 5.2, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0151.MOV", 26.5, 5.7, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0151.MOV", 40.0, 5.4, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip(photo_path("04-08", "DSC05711.jpg"), 0.0, 4.6, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_GRADE),

    # --- 仙台・錦町公園 (04/08：DJI_0152..0153, C0011..C0015) ---
    clip("DJI_0152.MOV", 14.0, 5.8, hdr=False, trans="fadeblack", trans_dur=0.60, exposure=DJI_PARK_GRADE,
         caption=("仙台・錦町公園  |  NISHIKICHO PARK, SENDAI", 4.2)),
    clip("DJI_0152.MOV", 46.5, 5.6, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0152.MOV", 79.0, 6.2, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0152.MOV", 111.5, 6.0, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0152.MOV", 124.5, 5.4, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0153.MOV", 14.0, 5.6, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    clip("DJI_0153.MOV", 66.0, 5.4, hdr=False, trans="none", exposure=DJI_PARK_GRADE),
    # 現場原音 4：錦町公園櫻吹雪下的童言驚呼（人聲大幅增強 + 配樂深幅閃避 -15dB），直接銜接結尾跳繩
    clip("C0011.MP4", 6.0, 6.4, hdr=False, trans="none", exposure=SONY_PARK_GRADE, ambient=4.2, duck_bgm=0.18),
    # 單一連續長鏡頭（13.4s 無跳剪）於第二位女孩跳完跑開瞬間 (11.9s) 開始 1.5s 淡出至純黑落款字卡
    clip("C0015.MP4", 6.5, 13.4, hdr=False, trans="fade", trans_dur=0.50, exposure=SONY_PARK_GRADE),
]

BGM_SHORT = "audiojungle-27233304-emotional-elegant-inspiring-music/Emotional Elegant Piano and Strings Main.wav"
BGM_JAPAN = "audiojungle-16286819-lost-in-japan/Lost In Japan 210518.wav"
BGM_CELLO_NODRUMS = "Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Without Drums.wav"
BGM_PIANO_TRACK = "audiojungle-30833437-inspiring-emotional-piano/Track.wav"

PROJECT = ThemeProject(
    theme_id="tohoku_tokyo_sakura_2024",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="東北關東・追櫻紀",
    title_badge="宮城・福島・埼玉・東京",
    title_seal="櫻",
    title_sub="MIYAGI · SAITAMA · FUKUSHIMA · TOKYO  |  APRIL 2024",
    outro_text="TOHOKU & KANTO SAKURA  ·  APRIL 2024",
    bar_h=120,
    intro_dim_alpha=0.42,
    title_fade_out_start=4.20,
    title_fade_out_sec=0.90,
    fade_out_sec=1.50,
    outro_black_hold_sec=3.20,
    outro_dur_sec=3.00,
    outro_fade_in_sec=0.65,
    outro_fade_out_sec=0.90,
    outro_font_scale=1.55,
    caption_font_scale=1.42,
    color_grade="eq=contrast=1.06:saturation=1.06,colorbalance=rs=-0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.00:bs=0.01:rh=0.025:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="精華預告電影版 (97秒追櫻高光 + 2.5D視差序章)",
            output_stem="2024_東北關東追櫻紀行_精華電影版",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BGM_SHORT],
            ambient_volume="0.12",
            bgm_duck_ratio=0.22,
            audio_ramp_sec=0.45,
            bgm_fade_out_sec=3.50,
            bgm_fade_out_curve="qsin",
            custom_intro_video=PARALLAX_INTRO_15S,
            custom_intro_trans="fadeblack",
            custom_intro_trans_dur=0.60,
            custom_intro_skip_title=True,
        ),
        "C": EditionSpec(
            name="Slow TV 完整家庭典藏版 (約5分40秒沉浸精剪 + 2.5D視差序章)",
            output_stem="2024_東北關東追櫻紀行_SlowTV完整典藏版",
            clips=PLAN_C_CLIPS,
            bgm_mode="chain",
            bgm_tracks=[BGM_JAPAN, BGM_CELLO_NODRUMS, BGM_PIANO_TRACK],
            ambient_volume="0.16",
            bgm_duck_ratio=0.20,
            audio_ramp_sec=0.45,
            bgm_fade_out_sec=4.20,
            bgm_fade_out_curve="qsin",
            custom_intro_video=PARALLAX_INTRO_24S,
            custom_intro_trans="fadeblack",
            custom_intro_trans_dur=0.60,
            custom_intro_skip_title=True,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2024東北關東追櫻_精華電影版.jpg",
            src_file=photo_path("04-07", "DSC04452.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  CINEMATIC EDITION",
            main_title="東北關東・追櫻紀",
            sub_title="六日滿開巡禮 × 川越新河岸川櫻花舟",
            en_footer="SHINGASHI RIVER, KAWAGOE  |  APRIL 2024",
            accent_rgba=(255, 195, 210, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2024東北關東追櫻_雙樂章紀實長片.jpg",
            src_file=photo_path("04-05", "DSC03331.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  TWO-CHAPTER DOCUMENTARY",
            main_title="花見山・粉櫻花海",
            sub_title="宮城松島 × 大宮公園 × 福島油菜花與雪嶺",
            en_footer="HANAMIYAMA, FUKUSHIMA  |  APRIL 2024",
            accent_rgba=(255, 224, 130, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_3_2024東北關東追櫻_SlowTV完整典藏版.jpg",
            src_file=photo_path("04-08", "DSC06096.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  SLOW TV 完整典藏版",
            main_title="仙台賞櫻・滿開櫻吹雪",
            sub_title="西公園枝垂櫻 × 錦町公園草坡春光",
            en_footer="NISHI & NISHIKICHO PARK, SENDAI  |  APRIL 2024",
            accent_rgba=(255, 200, 215, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
