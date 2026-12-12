#!/usr/bin/env python3
"""
主題專案檔：2025 台北北投唭哩岸烏尖連峰縱走健行紀實 · 北投市場蔡元益紅茶 ＋ 4K GPX 軌跡動畫
(projects/qilian_wujian_hike_2025.py)

v2 精修升級版：
  1. 還原白頭翁清脆鳥鳴（00:35–00:39，IMG_7943.MOV @7.0–11.2s）：開啟現場音 `ambient=3.80` 並以 `duck_bgm=0.35`（平滑壓低約 9 dB）襯托鳥鳴。
  2. 延長遙控越野車互動片段（0028_D @2.0–24.7s）：完整保留「第一次看到有人玩遙控越野車……一般都是帶狗上來玩，他是帶車子上來玩」並留約 1.0 秒自然停頓。
  3. 全面強化 7 段對話人聲（`ambient=2.60~4.00` ＋ 人聲清晰化 EQ ＋ 動態壓縮與限幅）、`bgm_duck_ratio=0.20`（平滑壓低約 14 dB）並加上完整繁體中文對話字幕（含「4 號！」「謝謝」「喔，袂䆀！古早味紅茶，讚！」）。
  4. 放大左下角黑邊章節字級（`caption_font_scale=1.78` 垂直置中）、精簡兩段逆光山景（#16/#17 各縮約 1.5–2s）、片尾 GPX 地圖取消重複「6.53 KM」並統一顯示 `TOTAL DISTANCE 6.53 KM` ＋ `DURATION 2:22:35`。

執行方式：
  .venv/bin/python gpx_map_outro.py --gpx /Users/tedyeng/Downloads/activity_20651423483.gpx --config projects/qilian_wujian_hike_2025_gpx.json --output ~/Movies/qilian_wujian_map_outro.mp4
  .venv/bin/python projects/qilian_wujian_hike_2025.py --preflight
  .venv/bin/python projects/qilian_wujian_hike_2025.py --edition short --preview --review
  .venv/bin/python projects/qilian_wujian_hike_2025.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2025/10-11_唭哩岸烏尖連峰",
    )
)

# 樹蔭山徑提亮暗部，維持早晨林間翠綠通透感
FOREST_LIFT = "eq=brightness=0.02:gamma=1.04:saturation=1.04"
# iPhone HLG (IMG_7943.MOV) 轉 Rec.709 後補暖對比與微暗階，與 DJI 畫面色調一致
IPHONE_BIRD_GRADE = (
    "eq=contrast=1.08:brightness=-0.02:saturation=1.08,"
    "colorbalance=rs=0.02:gs=0.005:bs=-0.02:rh=0.02:bh=-0.01"
)
# 北投市場室內外微調暖色對比，帶出復古紅牆與茶攤溫度
MARKET_GRADE = "eq=contrast=1.05:brightness=-0.005:saturation=1.06,colorbalance=rs=0.015:gs=0.005:bs=-0.015"

SHORT_CLIPS = [
    # ===== 序幕：軍艦岩頂 180° 大台北盆地展望（100% 無路人，搭配左下 outdoor_hud 數據片頭）=====
    clip("DJI_20251011075527_0015_D.MP4", 78.20, 4.4, hdr=False, zoom=True, mute=True),

    # ===== Chapter 1：捷運唭哩岸出發 · 奇岩山西峰與奇岩山 =====
    clip(
        "DJI_20251011065502_0001_D.MP4",
        70.80,
        3.5,
        hdr=False,
        trans="none",
        mute=True,
        caption=("捷運唭哩岸出發 · 走進北投山城  |  QILIAN MRT TRAILHEAD", 3.2),
    ),
    clip("DJI_20251011065502_0001_D.MP4", 29.50, 2.8, hdr=False, trans="none", mute=True),
    clip("DJI_20251011070702_0002_D.MP4", 61.00, 3.0, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011071116_0003_D.MP4", 18.00, 2.9, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011071116_0003_D.MP4", 52.50, 3.6, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011071906_0004_D.MP4", 24.00, 3.1, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011071906_0004_D.MP4", 57.50, 3.5, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011072713_0006_D.MP4", 4.00, 4.6, hdr=False, trans="none", zoom=True, mute=True),

    # ===== Chapter 2：唭哩岸山稜線 · 白頭翁鳴叫與朝陽孤松 =====
    clip(
        "DJI_20251011073111_0007_D.MP4",
        93.50,
        4.2,
        hdr=False,
        trans="none",
        mute=True,
        caption=("唭哩岸山稜線 · 俯瞰山腰操場與晨曦  |  QILIANSHAN RIDGE 164M", 3.4),
    ),
    # iPhone 4K HLG 生態亮點：保留白頭翁清脆叫聲（7.0–11.2s），BGM 平滑閃避約 9 dB
    clip(
        "IMG_7943.MOV",
        6.80,
        4.2,
        hdr=True,
        trans="none",
        ambient=3.80,
        duck_bgm=0.35,
        exposure=IPHONE_BIRD_GRADE,
    ),
    clip("DJI_20251011073545_0008_D.MP4", 20.00, 3.4, hdr=False, trans="none", mute=True),
    clip("DJI_20251011073545_0008_D.MP4", 45.60, 4.4, hdr=False, trans="none", mute=True),
    clip("DJI_20251011073909_0010_D.MP4", 1.80, 3.2, hdr=False, trans="none", mute=True),
    clip("DJI_20251011073909_0010_D.MP4", 28.50, 3.5, hdr=False, trans="none", mute=True),
    # 精簡兩段逆光山景各約 1.5~2 秒，節奏更俐落
    clip("DJI_20251011074242_0011_D.MP4", 3.50, 3.2, hdr=False, trans="none", zoom=True, mute=True),
    clip("DJI_20251011074242_0011_D.MP4", 31.00, 2.2, hdr=False, trans="none", mute=True),
    # 對話 1（階梯遇見越野跑者）
    clip(
        "DJI_20251011074902_0013_D.MP4",
        30.30,
        7.8,
        hdr=False,
        trans="none",
        ambient=3.40,
        duck_bgm=True,
    ),

    # ===== Chapter 3：登上軍艦岩 · 白色石英砂岩巨石與台北盆地 =====
    clip(
        "DJI_20251011075152_0014_D.MP4",
        24.00,
        4.4,
        hdr=False,
        trans="none",
        mute=True,
        caption=("登上軍艦岩 · 白色砂岩與台北盆地  |  BATTLESHIP ROCK 188M", 3.4),
    ),
    clip("DJI_20251011075527_0015_D.MP4", 6.00, 3.2, hdr=False, trans="none", mute=True),
    # 精準從 44.0s 切入避開左側路人，呈現軍艦岩蜂窩風化白色砂岩
    clip("DJI_20251011075527_0015_D.MP4", 44.00, 3.2, hdr=False, trans="none", mute=True),
    # 對話 2（軍艦岩巨石）
    clip(
        "DJI_20251011075927_0016_D.MP4",
        24.30,
        6.4,
        hdr=False,
        trans="none",
        ambient=3.60,
        duck_bgm=True,
    ),
    clip("DJI_20251011075927_0016_D.MP4", 65.20, 4.4, hdr=False, trans="none", zoom=True, mute=True),
    # 對話 3（下山林道婚紗趣談，特別強化人聲辨識度）
    clip(
        "DJI_20251011075927_0016_D.MP4",
        78.00,
        9.0,
        hdr=False,
        trans="none",
        ambient=4.00,
        duck_bgm=True,
    ),

    # ===== Chapter 4：烏尖連峰縱走 · 遙控越野車與 260 峰稜線 =====
    clip(
        "DJI_20251011080447_0017_D.MP4",
        25.50,
        3.2,
        hdr=False,
        trans="none",
        mute=True,
        exposure=FOREST_LIFT,
        caption=("烏尖連峰縱走 · 翠綠山徑與 260 峰稜線  |  WUJIAN RIDGE 243M", 3.4),
    ),
    clip("DJI_20251011083007_0022_D.MP4", 6.00, 3.0, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011083448_0024_D.MP4", 43.50, 3.0, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011084423_0026_D.MP4", 29.00, 3.6, hdr=False, trans="none", mute=True),
    clip("DJI_20251011085352_0027_D.MP4", 39.00, 3.1, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011085650_0028_D.MP4", 32.50, 3.0, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    # 對話 4（延長至 24.70s，完整說完「第一次看到有人…他是帶車子上來玩」並留 1.0s 自然停頓）
    clip(
        "DJI_20251011085650_0028_D.MP4",
        2.00,
        22.7,
        hdr=False,
        trans="none",
        exposure=FOREST_LIFT,
        ambient=3.80,
        duck_bgm=True,
    ),
    clip("DJI_20251011090118_0030_D.MP4", 4.20, 3.2, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251011090118_0030_D.MP4", 44.00, 4.8, hdr=False, trans="none", zoom=True, mute=True),
    # 對話 5（撿起松果，特別強化人聲）
    clip(
        "DJI_20251011090502_0032_D.MP4",
        21.50,
        10.5,
        hdr=False,
        trans="none",
        ambient=4.00,
        duck_bgm=True,
    ),

    # ===== Chapter 5：丹鳳山遇見熱心阿伯 · 中和禪寺下山 =====
    clip(
        "DJI_20251011090658_0033_D.MP4",
        54.00,
        3.2,
        hdr=False,
        trans="none",
        mute=True,
        caption=("丹鳳山與中和禪寺 · 山友阿伯的人情味  |  DANFENGSHAN & TEMPLE", 3.4),
    ),
    clip("DJI_20251011091512_0034_D.MP4", 3.00, 3.4, hdr=False, trans="none", mute=True),
    # 對話 6（丹鳳山阿伯指路，特別強化人聲）
    clip(
        "DJI_20251011091512_0034_D.MP4",
        56.80,
        18.8,
        hdr=False,
        trans="none",
        ambient=4.00,
        duck_bgm=True,
    ),
    clip("DJI_20251011091512_0034_D.MP4", 92.50, 3.2, hdr=False, trans="none", mute=True),
    clip("DJI_20251011092039_0035_D.MP4", 17.50, 3.0, hdr=False, trans="none", mute=True),
    clip("DJI_20251011092039_0035_D.MP4", 56.00, 2.4, hdr=False, trans="none", mute=True),
    clip("DJI_20251011092336_0036_D.MP4", 20.00, 3.8, hdr=False, trans="none", mute=True),

    # ===== Chapter 6：走進北投市場 · 來一杯「蔡元益紅茶」慶功 =====
    clip(
        "DJI_20251011093110_0037_D.MP4",
        28.50,
        2.8,
        hdr=False,
        trans="none",
        mute=True,
        caption=("走進北投市場 · 蔡元益古早味紅茶  |  BEITOU MARKET BLACK TEA", 3.4),
    ),
    clip("DJI_20251011093110_0037_D.MP4", 85.20, 2.8, hdr=False, trans="none", mute=True),
    # 對話 7a（蔡元益點餐）
    clip(
        "DJI_20251011093921_0038_D.MP4",
        120.20,
        4.8,
        hdr=False,
        trans="none",
        exposure=MARKET_GRADE,
        ambient=2.60,
        duck_bgm=True,
    ),
    # 店面景維持低音量市場環境音並同步保持 BGM 閃避，讓點餐與遞茶音場連續不抽吸
    clip("DJI_20251011094452_0039_D.MP4", 0.50, 3.0, hdr=False, trans="none", ambient=0.38, duck_bgm=True, exposure=MARKET_GRADE),
    # 對話 7b（5.0–13.2s 完整保留「4 號！」「謝謝」及阿姨遞上古早味紅茶）
    clip(
        "DJI_20251011094452_0039_D.MP4",
        5.00,
        8.2,
        hdr=False,
        trans="none",
        exposure=MARKET_GRADE,
        ambient=2.85,
        duck_bgm=True,
    ),
    # 對話 7c（Happy Ending 彩蛋：「喔，袂䆀！古早味紅茶，讚！」→ fadeblack 進 4K GPX 地圖）
    clip(
        "DJI_20251011094452_0039_D.MP4",
        27.20,
        7.8,
        hdr=False,
        trans="none",
        zoom=True,
        exposure=MARKET_GRADE,
        ambient=3.50,
        duck_bgm=True,
    ),
]

# 精準計算 7 段對話字幕在主片時間軸中的絕對秒數
# （實測各片段起算偏移：#18=59.70s, #22=78.30s, #24=89.10s, #31=117.00s, #34=147.70s, #37=164.80s, #44=201.60s, #46=209.40s, #47=217.60s）
DIALOGUE_SUBTITLES = [
    # 1. 階梯遇見越野跑者 (#18, start=59.70s)
    ("你們是要去哪裡？", 59.95, 1.35),
    ("陽明山", 62.15, 1.05),
    ("這邊要怎麼去陽明山？", 63.45, 2.05),
    ("我也不知道，哈哈", 65.75, 1.45),

    # 2. 軍艦岩巨石 (#22, start=78.30s)
    ("從這個方向看很像軍艦", 78.65, 2.25),
    ("像艦橋", 83.45, 1.15),

    # 3. 下山林道婚紗趣談 (#24, start=89.10s)
    ("我以前很久以前看到有人在這邊拍婚紗", 89.45, 3.25),
    ("我想說你叫新娘子走上來，你要她的命啊", 93.15, 4.45),

    # 4. 遇見遙控越野車玩家 (#31, start=117.00s)
    ("啊你是從山下開上來的喔？", 118.05, 1.90),
    ("對啊", 120.30, 0.70),
    ("哇這麼強，那你電池可以撐多久？", 121.25, 2.60),
    ("看你帶幾顆啦", 123.90, 2.25),
    ("第一次看到有人玩遙控越野車…", 130.00, 4.95),
    ("一般都是帶狗上來玩，他是帶車子上來玩", 135.35, 3.55),

    # 5. 撿起松果 (#34, start=147.70s)
    ("啊地下有一顆", 147.95, 1.35),
    ("對啊，掉下來一顆松果", 149.70, 2.15),
    ("你看這個被松鼠咬過的痕跡啊", 152.60, 2.45),
    ("被松鼠咬過了", 156.60, 1.15),

    # 6. 丹鳳山熱心阿伯指路 (#37, start=164.80s)
    ("下去就是奇岩路…", 165.00, 1.70),
    ("行程到這邊結束的話，就可以下去那邊的北投捷運站", 166.80, 6.95),
    ("喔好，好謝謝", 174.05, 1.65),
    ("漂不漂亮啊？", 177.15, 1.45),
    ("還不錯啦，有風景啊", 179.85, 3.05),

    # 7. 北投市場蔡元益紅茶 (#44=201.60s, #46=209.40s, #47=217.60s)
    ("你要買嗎？", 203.65, 1.05),
    ("我買啊，喝喝看啊", 204.75, 1.50),
    ("4 號！", 209.75, 1.10),
    ("謝謝", 211.45, 0.90),
    ("喔，袂䆀！古早味紅茶", 218.45, 2.75),
    ("讚！", 221.70, 1.25),
]

QILIAN_BGM_TRACKS = [
    "audiojungle-13855973-inspiration-kit/DEMO TRACKS/DEMO_1.wav",
    "audiojungle-28299565-acoustic-guitar/Full V.wav",
]

PROJECT = ThemeProject(
    theme_id="qilian_wujian_hike_2025",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="唭哩岸烏尖連峰",
    title_sub="QILIAN – WUJIAN RIDGE TRAIL  |  BEITOU, TAIPEI",
    outro_text="QILIAN – WUJIAN RIDGE, TAIPEI  ·  OCT 2025",
    title_style="outdoor_hud",
    title_badge="TAIPEI HIKING LOG  ·  2025.10.11",
    title_stats=[
        ("DISTANCE", "6.53 KM"),
        ("ELEV GAIN", "+424 M"),
        ("MAX PEAK", "243 M"),
    ],
    title_accent_rgba=(245, 178, 64, 255),
    intro_dim_alpha=0.14,
    title_start_sec=0.35,
    title_fade_in_sec=0.65,
    title_fade_out_start=3.15,
    title_fade_out_sec=0.75,
    color_grade="eq=contrast=1.06:saturation=1.08,colorbalance=rs=0.005:gs=0.005:bs=-0.005:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.10:saturation=1.15,colorbalance=rs=0.01:gs=0.01:bs=-0.01:rh=0.02:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.78,
    editions={
        "short": EditionSpec(
            name="2025 台北北投唭哩岸烏尖連峰縱走健行紀實 · 含 4K GPX 軌跡地圖 (約 3分52秒)",
            output_stem="2025_台北北投_唭哩岸烏尖連峰_健行紀實",
            clips=SHORT_CLIPS,
            bgm_mode="chain",
            bgm_tracks=QILIAN_BGM_TRACKS,
            bgm_start=72.25,
            ambient_volume="0.10",
            bgm_duck_ratio=0.20,
            audio_ramp_sec=0.50,
            subtitles=DIALOGUE_SUBTITLES,
            custom_outro_video=Path.home() / "Movies" / "qilian_wujian_map_outro.mp4",
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2025_台北北投_唭哩岸烏尖連峰_健行紀實.jpg",
            src_file="DJI_20251011075527_0015_D.MP4",
            timestamp=79.5,
            hdr=False,
            badge="4K 60P  ·  6.53 KM  ·  +424M RIDGE TRAVERSE",
            main_title="唭哩岸烏尖連峰",
            sub_title="奇岩山 × 唭哩岸山 × 軍艦岩 × 烏尖連峰 × 北投市場紅茶",
            en_footer="QILIAN – WUJIAN RIDGE  ·  BEITOU, TAIPEI  |  OCT 2025",
            accent_rgba=(255, 192, 82, 255),
            use_mincho=False,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
