#!/usr/bin/env python3
"""
主題專案檔：2025 北陸雪紀・五日賞雪 9:16 Reel (projects/hokuriku_snow_2025_reel.py)
原生 9:16 4K 60fps iPhone 16 Pro HDR 精華片段，穿插 9 張預合成 2160x3840 零人物裁切上下雙拼／雪霧畫框 Sony 寫真：
  - Hook (00:00–00:03.0)：白川鄉夜間點燈合掌造（IMG_4132.MOV）
  - Day 2 (00:03–00:15)：名古屋城與本丸御殿 → 湖北雪湖鐵板燒火焰 → 黑壁廣場 → 柴山潟日出
  - Day 3 (00:15–00:34)：湯之國之森紅燈籠／金箔／龍貓樹樁 → 兼六園雪吊 → 金箔抹茶蒙布朗 → 東茶屋街
  - Day 4 (00:34–00:57)：瑰麗山海號窗邊壽司 → 雨晴海岸女岩 → 白川鄉午雪 → 冬日點燈（對齊 0:53–1:10 音樂橋段）
  - Day 5 (00:57–01:13)：牧歌之里尖塔教會／雪人 → 雪上甜甜圈 → 雪地香蕉船正對石造教會歡樂收束

全新未使用配樂（全專案與所有 git 分支 100% 未使用，並與 16:9 長版來自不同曲庫資料夾）：
  - `audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/Inspiring and Uplifting Acoustic Travel Upbeat Background_02.WAV`
    （76.1s，清新木吉他 + 柔和 ooh/aah 和聲 + 輕快流行民謠鼓組，零主唱、零浮水印）

執行方式：
  .venv/bin/python projects/hokuriku_snow_2025_reel.py --preflight
  .venv/bin/python projects/hokuriku_snow_2025_reel.py --edition short --preview --review
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from reelcraft import (
    EditionSpec,
    ThemeProject,
    ThumbnailSpec,
    YouTubePublishSpec,
    clip,
    run_theme_cli,
)

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2025" / "北陸賞雪"),
    )
)
PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_hokuriku_snow_2025_reel"


def rph(name: str) -> str:
    return str(PHOTO_CACHE / name)


WINTER_HDR_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.07"
GOLD_LEAF_WORKSHOP_GRADE = (
    "eq=contrast=1.02:brightness=-0.01:saturation=0.88,"
    "colorbalance=rs=-0.03:gs=0.005:bs=0.025:rm=-0.035:gm=0.00:bm=0.025:rh=-0.015:bh=0.015"
)
NIGHT_HDR_GRADE = "eq=gamma=1.06:contrast=1.06:saturation=1.08,colorbalance=rs=0.01:rh=0.015:bh=-0.008"
PHOTO_GRADE = "eq=contrast=1.03:saturation=1.04"

REEL_CLIPS = [
    # ===== Hook (0.00–3.20s)：白川鄉合掌造點燈震撼開場（微提亮暗部突出雪屋燈火） =====
    clip("02-02/IMG_4132.MOV", 33.0, 3.20, hdr=True, zoom=True, mute=True,
         exposure="eq=gamma=1.16:contrast=1.08:saturation=1.10,colorbalance=rs=0.012:rh=0.020:bh=-0.008"),

    # ===== Day 2 (03.2–14.8s)：名古屋城 → 鐵板燒火焰 → 黑壁廣場 → 柴山潟日出 =====
    clip(rph("r_nagoya_castle_honmaru.jpg"), 0.0, 3.00, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE, caption=("名古屋城 · 本丸御殿  |  NAGOYA CASTLE", 2.6)),
    clip("01-31/IMG_3858.MOV", 1.50, 3.10, hdr=True, trans="none", ambient=0.22, duck_bgm=0.82,
         exposure=WINTER_HDR_GRADE, caption=("雪湖鐵板燒火焰  |  TEPPANYAKI", 2.3)),
    clip("01-31/IMG_3888.MOV", 0.50, 3.00, hdr=True, trans="none", mute=True,
         exposure=WINTER_HDR_GRADE, caption=("長濱 · 黑壁廣場  |  KUROKABE SQUARE", 2.4)),
    clip(rph("r_sunrise_lake.jpg"), 0.0, 2.80, hdr=False, trans="fadeblack", trans_dur=0.30, zoom=False, mute=True,
         exposure=PHOTO_GRADE, caption=("柴山潟 · 湖畔日出  |  SHIBAYAMAGATA", 2.4)),

    # ===== Day 3 (14.8–35.0s)：湯之國之森 → 兼六園雪吊 → 金箔抹茶 → 東茶屋街 =====
    clip("02-01/IMG_3927.MOV", 1.80, 2.80, hdr=True, trans="none", mute=True,
         exposure=WINTER_HDR_GRADE, caption=("加賀 · 湯之國之森  |  YUNOKUNI NO MORI", 2.5)),
    clip("02-01/IMG_3929.MOV", 2.50, 2.60, hdr=True, trans="none", mute=True, exposure=GOLD_LEAF_WORKSHOP_GRADE),
    clip(rph("r_totoro_stump.jpg"), 0.0, 2.30, hdr=False, trans="none", zoom=False, mute=True, exposure=PHOTO_GRADE),
    clip("02-01/IMG_3946.MOV", 4.00, 3.00, hdr=True, trans="none", mute=True,
         exposure=WINTER_HDR_GRADE, caption=("金澤 · 兼六園雪吊  |  KENROKU-EN", 2.5)),
    clip(rph("r_kenrokuen_yukitsuri.jpg"), 0.0, 2.90, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),
    clip("02-01/IMG_3957.MOV", 1.20, 2.50, hdr=True, trans="none", mute=True,
         exposure=WINTER_HDR_GRADE, caption=("金箔抹茶蒙布朗  |  GOLD MATCHA", 2.1)),
    clip("02-01/IMG_3979.MOV", 12.00, 2.90, hdr=True, trans="none", mute=True,
         exposure=WINTER_HDR_GRADE, caption=("金澤 · 東茶屋街  |  HIGASHI CHAYA", 2.4)),

    # ===== Day 4 (35.0–58.5s)：瑰麗山海號 → 雨晴海岸 → 白川鄉冬日點燈（貼合音樂柔和橋段 0:53） =====
    clip("02-02/IMG_4030.MOV", 2.00, 2.90, hdr=True, trans="fadeblack", trans_dur=0.30, mute=True,
         exposure=WINTER_HDR_GRADE, caption=("氷見線 · 瑰麗山海號  |  SIGHTSEEING TRAIN", 2.5)),
    clip("02-02/IMG_4044.MOV", 4.00, 2.90, hdr=True, trans="none", mute=True,
         exposure=WINTER_HDR_GRADE, caption=("雨晴海岸 · 女岩  |  AMAHARASHI COAST", 2.5)),
    clip(rph("r_train_amaharashi.jpg"), 0.0, 2.80, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),
    clip("02-02/IMG_4087.MOV", 16.50, 2.90, hdr=True, trans="none", mute=True,
         exposure=WINTER_HDR_GRADE, caption=("白川鄉 · 銀白初見  |  SHIRAKAWA-GO", 2.4)),

    clip(rph("r_shirakawa_lightup_stack.jpg"), 0.0, 3.60, hdr=False, trans="none", zoom=False,
         mute=True, exposure=PHOTO_GRADE, caption=("白川鄉 · 冬日點燈  |  WINTER LIGHT-UP", 3.0)),
    clip(rph("r_shirakawa_night_details.jpg"), 0.0, 2.80, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),
    clip(rph("r_shirakawa_red_coat.jpg"), 0.0, 2.60, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),
    clip("02-02/IMG_4136.MOV", 0.80, 3.40, hdr=True, trans="none", mute=True,
         exposure=NIGHT_HDR_GRADE, caption=("相遇橋 · 夜間點燈  |  DEAI BRIDGE", 2.6)),

    # ===== Day 5 (58.5–72.5s)：牧歌之里歡樂玩雪收尾 =====
    clip(rph("r_bokka_church_snowman.jpg"), 0.0, 3.00, hdr=False, trans="none", zoom=False,
         mute=True, exposure=PHOTO_GRADE, caption=("牧歌之里 · 雪原教會  |  BOKKA NO SATO", 2.5)),
    clip("02-03/IMG_4195.MOV", 4.50, 3.00, hdr=True, trans="none", ambient=0.18, duck_bgm=0.85,
         exposure=WINTER_HDR_GRADE, caption=("雪上甜甜圈  |  SNOW TUBING", 2.2)),
    clip("02-03/IMG_4176.MOV", 6.50, 3.00, hdr=True, trans="none", mute=True,
         exposure=WINTER_HDR_GRADE),
    clip("02-03/IMG_4207.MOV", 140.50, 4.40, hdr=True, trans="none", ambient=0.18, duck_bgm=0.85,
         exposure=WINTER_HDR_GRADE, caption=("雪地香蕉船  |  SNOW RAFTING", 2.5)),
]

REEL_BGM = "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/Inspiring and Uplifting Acoustic Travel Upbeat Background_02.WAV"

PROJECT = ThemeProject(
    theme_id="hokuriku_snow_2025_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="北陸雪紀 · 五日賞雪",
    title_sub="SHIRAKAWA-GO  |  KANAZAWA  |  AMAHARASHI",
    outro_text="HOKURIKU WINTER  ·  JAN-FEB 2025",
    bar_h=0,
    fade_in_sec=0.30,
    intro_dim_alpha=0.42,
    title_scrim_alpha=0.58,
    title_y_ratio=0.22,
    intro_dim_fade_out_start=2.40,
    intro_dim_fade_out_sec=0.65,
    title_fade_out_start=2.55,
    title_fade_out_sec=0.65,
    caption_x_ratio=0.05,
    caption_y_ratio=0.735,
    caption_font_scale=1.12,
    caption_bg_alpha=225,
    outro_dur_sec=2.60,
    outro_fade_out_sec=0.90,
    fade_out_sec=1.10,
    auto_contrast=False,
    color_grade="eq=contrast=1.03:saturation=1.05",
    thumb_color_grade="eq=contrast=1.08:saturation=1.10",
    editions={
        "short": EditionSpec(
            name="2025 北陸雪紀五日賞雪 9:16 Reels (約72秒)",
            output_stem="2025_北陸雪紀_五日賞雪_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[REEL_BGM],
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=0.55,
            bgm_fade_out_sec=1.20,
            bgm_fade_out_curve="qsin",
            youtube=YouTubePublishSpec(
                title="2025 北陸雪紀五日賞雪 4K Shorts｜白川鄉冬日點燈・兼六園雪吊・瑰麗山海號・牧歌之里玩雪",
                description=(
                    "2025 年 1 月底至 2 月初北陸賞雪五日精華直式短片（4K 60fps HDR 實拍 ＋ 零裁切寫真混剪）。\n"
                    "名古屋城、湖北雪湖鐵板燒火焰、長濱黑壁廣場、柴山潟日出、湯之國之森、金澤兼六園雪吊、\n"
                    "富山氷見線觀光列車「瑰麗山海號」與雨晴海岸、白川鄉合掌村冬日點燈、牧歌之里雪上甜甜圈與香蕉船。\n\n"
                    "#Shorts #北陸賞雪 #白川鄉點燈 #兼六園 #雨晴海岸 #牧歌之里"
                ),
                tags=[
                    "北陸賞雪",
                    "白川鄉點燈",
                    "兼六園",
                    "雨晴海岸",
                    "牧歌之里",
                    "日本旅遊",
                    "Shorts",
                    "4K",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="IG封面_1_北陸雪紀_白川鄉點燈.jpg",
                recording_date="2025-01-30",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_北陸雪紀_白川鄉點燈.jpg",
            src_file=rph("r_shirakawa_lightup_stack.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="HOKURIKU WINTER  ·  5 DAYS",
            main_title="北陸雪紀・五日行",
            sub_title="白川鄉點燈 × 兼六園 × 雨晴海岸",
            en_footer="JAN-FEB 2025  ·  JAPAN",
            accent_rgba=(140, 198, 245, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_北陸雪紀_相遇橋點燈.jpg",
            src_file="02-02/IMG_4136.MOV",
            timestamp=1.5,
            hdr=True,
            badge="SHIRAKAWA-GO  ·  WINTER LIGHT-UP",
            main_title="走進白川鄉點燈",
            sub_title="雪吊庭園 × 觀光列車 × 牧歌之里玩雪",
            en_footer="DEAI BRIDGE  ·  FEB 2025",
            accent_rgba=(250, 195, 115, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
