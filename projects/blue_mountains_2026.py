#!/usr/bin/env python3
"""
主題專案檔：2026 澳洲藍山國家公園旅遊紀錄片 (projects/blue_mountains_2026.py)
嚴格剔除手機／相機穿幫與擁擠排隊鏡頭，精選 15 鏡（約 62 秒，4K 60fps 2.0:1 紀錄片遮幅）：
  - 序幕：傑米遜山谷藍霧全景
  - Chapter 1：藍山景觀世界 · 礦坑鐵路（全球最陡紅色森林火車俯衝入谷與隧道瞬間）
  - Chapter 2：雨林棧道 & 景觀纜車（古木蕨類棧道、Cableway 爬坡、Skyway 高空纜車與卡通巴瀑布）
  - Chapter 3：回音谷觀景台 & 三姊妹岩（藍天白雲遠眺山谷、三姊妹岩特寫、百年石拱門與懸崖步道收尾）

執行方式：
  .venv/bin/python projects/blue_mountains_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/澳洲親子遊/02-12/藍山國家公園素材",
    )
)

SHORT_CLIPS = [
    # ===== 序幕：傑米遜山谷藍霧全景（完整承接 5.5s 片頭大標題）=====
    clip("IMG_9772.MOV", 7.00, 5.8, hdr=True, zoom=True),

    # ===== Chapter 1：藍山景觀世界 · 礦坑鐵路 (Scenic Railway) =====
    clip(
        "IMG_9764.MOV",
        1.50,
        3.8,
        hdr=True,
        trans="fade",
        caption=("藍山景觀世界 · 礦坑鐵路  |  SCENIC RAILWAY", 3.0),
    ),
    # 52 度陡坡紅色玻璃車廂俯衝入谷 -> 硬切進入岩壁隧道
    clip("DJI_20260212080431_0008_D.MP4", 22.50, 3.5, hdr=False, trans="fade"),
    clip("DJI_20260212080431_0008_D.MP4", 47.00, 3.0, hdr=False, trans="none"),

    # ===== Chapter 2：雨林棧道 & 景觀纜車（精簡節奏，把時間留給尾聲步道高潮）=====
    clip(
        "DJI_20260212081628_0010_D.MP4",
        33.00,
        3.6,
        hdr=False,
        trans="fade",
        caption=("雨林棧道  |  RAINFOREST BOARDWALK", 2.8),
    ),
    clip("DJI_20260212081628_0010_D.MP4", 60.00, 3.2, hdr=False, trans="fade"),
    clip(
        "IMG_9768.MOV",
        3.00,
        3.2,
        hdr=True,
        trans="fade",
        zoom=True,
        caption=("景觀高空纜車  |  SCENIC CABLEWAY & SKYWAY", 2.6),
    ),
    clip("IMG_9773.MOV", 0.50, 3.2, hdr=True, trans="fade", zoom=True),
    clip("IMG_9779.MOV", 18.00, 3.8, hdr=True, trans="fade", zoom=True),

    # ===== Chapter 3：回音谷觀景台（全程維持晴朗大藍天，無陰天斷層）=====
    clip(
        "DJI_20260212102321_0015_D.MP4",
        55.00,
        3.8,
        hdr=False,
        trans="fade",
        caption=("回音谷 · 傑米遜山谷  |  ECHO POINT LOOKOUT", 3.0),
    ),
    clip("IMG_9780.MOV", 14.00, 3.4, hdr=True, trans="fade", zoom=True),

    # ===== Chapter 4：三姊妹岩秘境獨行步道（約 25 秒完整四幕：出發 -> 懸崖推進 -> 震撼直擊 -> 滿足折返）=====
    # 1. 脫離人潮、經過指標牌穿過百年石拱門進入小徑
    clip(
        "IMG_9792.MOV",
        0.50,
        4.5,
        hdr=True,
        trans="fade",
        caption=("三姊妹岩秘境步道  |  THREE SISTERS WALK", 3.5),
    ),
    # 2. 沿光影斑駁的懸崖彎道前進 -> 深入峭壁鋼鐵階梯（100% 無手部／相機穿幫）
    clip("DJI_20260212104212_0016_D.MP4", 163.50, 4.5, hdr=False, trans="fade"),
    clip("DJI_20260212104212_0016_D.MP4", 262.00, 4.2, hdr=False, trans="fade"),
    # 3. 高潮震撼：踏出觀景平台仰望巨岩柱 -> 停留 5.2s 完整飽覽晴空三姊妹岩！
    clip("DJI_20260212104212_0016_D.MP4", 308.80, 2.3, hdr=False, trans="fade"),
    clip(
        "IMG_9780.MOV",
        38.00,
        5.2,
        hdr=True,
        trans="fade",
        zoom=True,
        caption=("三姊妹岩  |  THE THREE SISTERS", 3.6),
    ),
    # 4. 滿足折返收尾：沿陽光灑落的尤加利樹小徑穿回百年石拱門，壓上片尾落款淡出
    clip("DJI_20260212104212_0016_D.MP4", 760.50, 6.5, hdr=False, trans="fade"),
]

# 全新史詩冒險配樂（與庫倫賓、雪梨市區完全不同）
BLUE_MOUNTAINS_BGM = "audiojungle-13706567-epic-adventure/01_Epic Adventure - Main Version.wav"

PROJECT = ThemeProject(
    theme_id="blue_mountains_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="藍山國家公園 · 峽谷與三姊妹岩",
    title_sub="BLUE MOUNTAINS NATIONAL PARK  |  NEW SOUTH WALES, AUSTRALIA",
    outro_text="BLUE MOUNTAINS, AUSTRALIA  ·  FEBRUARY 2026",
    color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.10:saturation=1.15,colorbalance=rs=-0.01:bs=0.02:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.12,
    editions={
        "short": EditionSpec(
            name="2026 澳洲藍山國家公園旅遊紀錄片 (56秒)",
            output_stem="2026_澳洲藍山國家公園_旅遊紀錄片",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BLUE_MOUNTAINS_BGM],
            ambient_volume="0.12",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_澳洲藍山國家公園_旅遊紀錄片.jpg",
            src_file="IMG_9780.MOV",
            timestamp=40.5,
            hdr=True,
            badge="4K 60P  ·  BLUE MOUNTAINS AUSTRALIA",
            main_title="藍山國家公園",
            sub_title="回音谷 × 三姊妹岩 × 景觀世界纜車與雨林棧道",
            en_footer="BLUE MOUNTAINS NATIONAL PARK  |  FEB 2026",
            accent_rgba=(140, 215, 255, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
