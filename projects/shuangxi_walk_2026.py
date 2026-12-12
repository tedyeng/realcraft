#!/usr/bin/env python3
"""
主題專案檔：2026 台北雙溪河濱公園週末散步 · 士林大塊牛排午餐 ＋ 4K GPX 軌跡地圖動畫 (projects/shuangxi_walk_2026.py)
v2 審片精修旗艦版：
  - 節奏精簡緊湊（12 鏡主片 58.7s ＋ 6.9s GPX 片尾 = 總長約 65.6s）：
    - 刪除開頭重複紅磚道構圖，大樹拱廊紅磚道直接銜接復興橋自行車道；
    - 精簡前段柏油步道推進，保留陽光樹影、紅花綠樹與開闊草坪藍天；
    - 水岸棧道對話收在回眸微笑（10.6s）後直接切淡水信義線捷運，拿掉多餘空橋；
    - 士林大塊牛排於濃白蒸氣發白前（0.40–8.10s）淋醬最誘人處平滑淡出進片尾地圖。
  - 配樂升級：改用悠閒溫暖木吉他＋鋼琴＋輕度鼓點 `audiojungle-19194476-the-folk/The Folk_short.wav`
    （acoustic_folk，94 BPM，全長 67.0s，65.5s 自然尾音收束）。
  - 音訊混音升級（audio_ramp_sec=0.50）：
    - 對話段（00:36.2–00:46.8）前後 0.5s 平滑 Audio Ducking 壓低配樂約 13 dB（bgm_duck_ratio=0.22），
      搭配柔和人聲動態壓縮與環境音進出淡變，讓女生問句與男生回應皆清晰立體；
    - 牛排鐵板滋滋聲尾段 0.5s 平滑淡出銜接片尾地圖。
  - 視覺與字級強化：放大左下黑邊說明字幕（caption_font_scale=1.46）垂直置中、加入水岸棧道 3 句對話字幕、
    並針對捷運高架鏡頭（IMG_6553.MOV）壓低高光並補暖調對比以銜接前後畫面。

執行方式：
  .venv/bin/python projects/shuangxi_walk_2026.py --preflight
  .venv/bin/python projects/shuangxi_walk_2026.py --edition short --preview --review
  .venv/bin/python projects/shuangxi_walk_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/12-06_雙溪河濱公園",
    )
)

# 樹蔭綠道暗部微提亮，保持陽光草皮翠綠通透感
PARK_LIFT = "eq=brightness=0.015:gamma=1.03:saturation=1.04"
# iPhone HDR (HLG -> Rec.709) 捷運片段：壓低白天空高光、增加對比與暖色溫，銜接前後河濱與牛排
MRT_WARM_GRADE = (
    "eq=contrast=1.10:brightness=-0.02:gamma=0.95:saturation=1.16,"
    "colorbalance=rs=0.045:gs=0.015:bs=-0.045:rm=0.025:bm=-0.03:rh=0.035:bh=-0.035"
)
STEAK_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.06,colorbalance=rs=0.015:gs=0.005:bs=-0.015:rh=0.015:bh=-0.01"

SHORT_CLIPS = [
    # ===== 序幕：雙溪河濱紅土跑道彎道大景（100% 無路人，mute=True 純淨開場，搭配左下 outdoor_hud 數據片頭）=====
    clip("DJI_20261206121011_0010_D.MP4", 13.50, 5.4, hdr=False, zoom=True, mute=True),

    # ===== Chapter 1：雙溪河濱公園起走 · 陽光紅土跑道 =====
    clip(
        "DJI_20261206120835_0009_D.MP4",
        0.50,
        4.0,
        hdr=False,
        trans="none",
        mute=True,
        exposure=PARK_LIFT,
        caption=("雙溪河濱公園起走 · 陽光紅土跑道  |  SHUANGXI RIVERSIDE START", 3.2),
    ),
    clip("DJI_20261206120835_0009_D.MP4", 7.40, 3.4, hdr=False, trans="none", mute=True, exposure=PARK_LIFT),

    # ===== Chapter 2：復興橋畔綠拱 · 走進濃蔭林道 =====
    clip(
        "DJI_20261206121211_0011_D.MP4",
        104.80,
        4.0,
        hdr=False,
        trans="none",
        mute=True,
        caption=("復興橋畔綠意 · 轉入雙溪自行車道  |  FUXING BRIDGE & PATHWAY", 3.2),
    ),
    clip("DJI_20261206121211_0011_D.MP4", 192.00, 3.2, hdr=False, trans="none", mute=True, exposure=PARK_LIFT),
    clip("DJI_20261206121211_0011_D.MP4", 225.50, 3.4, hdr=False, trans="none", mute=True, exposure=PARK_LIFT),

    # ===== Chapter 3：雨農橋下穿行 · 綠蔭彎道與河岸草坡 =====
    clip(
        "DJI_20261206121956_0012_D.MP4",
        14.20,
        4.0,
        hdr=False,
        trans="none",
        mute=True,
        exposure=PARK_LIFT,
        caption=("雨農橋下穿行 · 微風吹拂的河畔綠道  |  YUNONG BRIDGE", 3.2),
    ),
    clip("DJI_20261206121956_0012_D.MP4", 34.20, 3.8, hdr=False, trans="none", mute=True, exposure=PARK_LIFT),
    clip("DJI_20261206122347_0013_D.MP4", 2.00, 4.4, hdr=False, trans="none", mute=True),

    # ===== Chapter 4：水岸棧道漫步 · 釣客日常對話與捷運掠影 =====
    # 完整現場對話：「他在釣魚啊。」「蛤？湖邊可以釣魚喔？」「沒說不行啊。」（152.0s 留約 1.6s 餘韻含回眸微笑）
    clip(
        "DJI_20261206122347_0013_D.MP4",
        141.40,
        10.6,
        hdr=False,
        trans="none",
        ambient=2.60,
        duck_bgm=True,
        caption=("水岸棧道散步 · 河畔釣客的週末日常  |  RIVERSIDE BOARDWALK", 3.4),
    ),
    clip(
        "IMG_6553.MOV",
        0.20,
        3.8,
        hdr=True,
        trans="none",
        ambient=0.40,
        duck_bgm=False,
        exposure=MRT_WARM_GRADE,
        caption=("淡水信義線列車掠過 · 前往士林午餐  |  TOWARD SHILIN", 3.0),
    ),

    # ===== Chapter 5（片尾高光）：士林大塊牛排 · 散步後的鐵板午餐 =====
    # 0.40-8.10s：醬汁剛淋完、在濃白蒸氣發白前最誘人處平滑淡出進 GPX 地圖
    clip(
        "IMG_6554.MOV",
        0.40,
        7.7,
        hdr=True,
        trans="none",
        zoom=True,
        ambient=0.40,
        duck_bgm=False,
        exposure=STEAK_GRADE,
        caption=("士林大塊牛排 · 散步後的鐵板午餐  |  SHILIN STEAKHOUSE LUNCH", 3.6),
    ),
]

SHUANGXI_WALK_BGM = "audiojungle-19194476-the-folk/The Folk_short.wav"

PROJECT = ThemeProject(
    theme_id="shuangxi_walk_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="雙溪河濱週末散步",
    title_sub="SHUANGXI RIVERSIDE PARK  |  SHILIN STEAKHOUSE",
    outro_text="SHUANGXI RIVERSIDE WALK, TAIPEI  ·  DEC 2026",
    title_style="outdoor_hud",
    title_badge="TAIPEI WEEKEND WALK  ·  2026.12.06",
    title_stats=[
        ("DISTANCE", "2.90 KM"),
        ("DURATION", "48:54"),
        ("AVG HR", "84 BPM"),
    ],
    title_accent_rgba=(255, 168, 52, 255),
    intro_dim_alpha=0.14,
    title_start_sec=0.35,
    title_fade_in_sec=0.70,
    title_fade_out_start=3.95,
    title_fade_out_sec=0.85,
    color_grade="eq=contrast=1.06:saturation=1.08,colorbalance=rs=0.005:gs=0.005:bs=-0.005:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.01:gs=0.01:bs=-0.01:rh=0.02:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.46,
    editions={
        "short": EditionSpec(
            name="2026 台北雙溪河濱週末散步 · 士林大塊牛排 ＋ 4K GPX 軌跡地圖 (66秒)",
            output_stem="2026_台北士林_雙溪河濱週末散步_微電影",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[SHUANGXI_WALK_BGM],
            bgm_start=0.0,
            ambient_volume="0.10",
            bgm_duck_ratio=0.22,
            audio_ramp_sec=0.50,
            subtitles=[
                ("他在釣魚啊。", 36.1, 1.8),
                ("蛤？湖邊可以釣魚喔？", 40.8, 2.0),
                ("沒說不行啊。", 43.0, 1.8),
            ],
            custom_outro_video=Path.home() / "Movies" / "shuangxi_walk_map_outro.mp4",
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_台北士林_雙溪河濱週末散步_微電影.jpg",
            src_file="DJI_20261206122347_0013_D.MP4",
            timestamp=144.2,
            hdr=False,
            badge="4K 60P  ·  2.90 KM  ·  SHUANGXI RIVERSIDE",
            main_title="雙溪河濱週末散步",
            sub_title="林蔭自行車道 × 水岸棧道 × 士林大塊牛排午餐",
            en_footer="SHUANGXI RIVERSIDE WALK  ·  SHILIN, TAIPEI  |  DEC 2026",
            accent_rgba=(255, 182, 72, 255),
            use_mincho=False,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
