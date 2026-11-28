#!/usr/bin/env python3
"""
主題專案檔：2026 日本岡山 · 倉敷美觀地區半日遊紀錄片 (projects/kurashiki_2026.py)
純粹詩意戶外風景路線，精選 13 鏡（約 60 秒，4K 60fps 2.0:1 紀錄片遮幅）：
  - 序幕：滿開櫻花框景下的倉敷川與白壁土藏（加深片頭壓暗保護白字可讀性）
  - Chapter 1：倉敷美觀地區漫步（海參壁古街、石拱橋垂柳、傳統木船初現；移除白帳篷／廂型車雜景）
  - Chapter 2：阿智神社 · 鶴形山（單段乾淨石階參道、晴空神社與俯瞰櫻花瓦屋街景；移除室內麵包店與重複階梯）
  - Chapter 3：倉敷川遊船高潮（白無垢婚禮遊船、斗笠船夫撐篙、穿過石拱橋豁然開朗、繫繩靠岸與垂柳倒影收尾）
  - 聲音設計：溫柔詩意鋼琴弦樂（Emotional Elegant Piano and Strings Short Version, 61.8s）精準收在尾音和弦，底層鋪設自然水聲微風環境音
  - 色彩統一：針對 iPhone 長焦／HDR 鏡頭加上暖調暗部對比微調，與超廣角 DJI 畫面維持一致電影感

執行方式：
  .venv/bin/python projects/kurashiki_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/岡山賞櫻/04-03/倉敷",
    )
)

# 統一 iPhone 長焦／HDR 片段與超廣角 DJI 機位色調：略微壓深暗部黑階、補足暖調與對比消除霧感
TELE_GRADE = "eq=contrast=1.08:brightness=-0.02:saturation=1.08,colorbalance=rs=0.02:gs=0.005:bs=-0.02:rh=0.02:bh=-0.01"

SHORT_CLIPS = [
    # ===== 序幕：滿開櫻花與倉敷川白壁（完整承接片頭大標題）=====
    clip("IMG_0593.MOV", 0.50, 6.0, hdr=True, zoom=True, exposure=TELE_GRADE),

    # ===== Chapter 1：倉敷美觀地區晨間漫步（跨場景俐落硬切、同場景柔和疊化）=====
    clip(
        "DJI_20260403084448_0015_D.MP4",
        70.50,
        4.6,
        hdr=False,
        trans="none",
        caption=("倉敷美觀地區  |  KURASHIKI BIKAN", 3.2),
    ),
    clip("IMG_0594.MOV", 25.00, 4.2, hdr=True, trans="fade", exposure=TELE_GRADE),
    clip("IMG_0595.MOV", 11.50, 5.2, hdr=True, trans="fade", zoom=True, exposure=TELE_GRADE),

    # ===== Chapter 2：阿智神社 · 鶴形山賞櫻（跨場景硬切、只留最乾淨單段階梯）=====
    clip(
        "DJI_20260403095956_0019_D.MP4",
        20.50,
        4.2,
        hdr=False,
        trans="none",
        caption=("阿智神社 · 鶴形山  |  ACHI SHRINE", 3.0),
    ),
    clip("IMG_0599.MOV", 32.50, 4.5, hdr=True, trans="fade", zoom=True, exposure=TELE_GRADE),
    # 高光鏡頭：阿智神社石階俯瞰瓦片屋簷與滿開櫻花（加長至 5.2s 留白呼吸）
    clip("DJI_20260403101854_0021_D.MP4", 35.50, 5.2, hdr=False, trans="fade"),

    # ===== Chapter 3：倉敷川遊船高潮 & 繫繩靠岸尾聲（高光鏡頭 5.4s～6.8s 慢板發酵）=====
    # 跨場景硬切進入白無垢婚禮遊船高光（5.4s）
    clip(
        "IMG_0621.MOV",
        7.50,
        5.4,
        hdr=True,
        trans="none",
        exposure=TELE_GRADE,
        caption=("倉敷川遊船  |  KURASHIKI CANAL BOAT", 3.4),
    ),
    clip("IMG_0622.MOV", 40.00, 4.4, hdr=True, trans="fade", exposure=TELE_GRADE),
    clip("DJI_20260403112053_0024_D.MP4", 63.00, 4.6, hdr=False, trans="fade"),
    clip("IMG_0631.MOV", 18.00, 4.2, hdr=True, trans="fade", zoom=True, exposure=TELE_GRADE),
    # 高光鏡頭：船身從低矮石拱橋底下穿出、視野豁然開朗（5.4s）
    clip("IMG_0642.MOV", 19.50, 5.4, hdr=True, trans="fade", exposure=TELE_GRADE),
    # 收尾高光：繫繩靠岸與平靜垂柳運河倒影（6.8s，剛好收在鋼琴弦樂 60s 柔和尾音和弦）
    clip("IMG_0654.MOV", 40.80, 6.8, hdr=True, trans="fade", zoom=True, exposure=TELE_GRADE),
]

# 溫柔優雅的鋼琴與弦樂短版（61.80s，無重拍鼓點／電子合成器，自然收在柔和延長和弦）
KURASHIKI_BGM = "audiojungle-27233304-emotional-elegant-inspiring-music/Emotional Elegant Piano and Strings (Short version).wav"

PROJECT = ThemeProject(
    theme_id="kurashiki_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="倉敷美觀地區 · 櫻花與白壁運河",
    title_sub="KURASHIKI BIKAN HISTORICAL QUARTER  |  OKAYAMA, JAPAN",
    outro_text="KURASHIKI, OKAYAMA  ·  APRIL 2026",
    # 強化片頭壓暗保護白字在亮白櫻花上的可讀性，並略微提前優雅退場
    intro_dim_alpha=0.45,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    color_grade="eq=contrast=1.06:saturation=1.09,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.12,
    editions={
        "short": EditionSpec(
            name="2026 日本岡山倉敷美觀地區半日遊紀錄片 (60秒)",
            output_stem="2026_日本岡山_倉敷美觀半日遊_紀錄片",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[KURASHIKI_BGM],
            # 底層鋪上自然水聲、微風與現場環境音（約 -22dB～-26dB 臨場感）
            ambient_volume="0.22",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_日本岡山_倉敷美觀半日遊_紀錄片.jpg",
            src_file="IMG_0595.MOV",
            timestamp=14.2,
            hdr=True,
            badge="4K 60P  ·  OKAYAMA JAPAN",
            main_title="倉敷美觀地區",
            sub_title="櫻花運河 × 倉敷川遊船 × 阿智神社半日散步",
            en_footer="KURASHIKI BIKAN HISTORICAL QUARTER  |  APR 2026",
            accent_rgba=(255, 195, 210, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
