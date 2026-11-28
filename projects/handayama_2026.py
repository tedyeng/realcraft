#!/usr/bin/env python3
"""
主題專案檔：2026 日本岡山 · 半田山植物園賞櫻紀錄片 (projects/handayama_2026.py)
套用 ReelCraft v2.2 閉環自審工作流（Recall -> Visual Curation -> Preflight -> Preview & Critic -> 4K）：
  - 嚴格剔除舉手機／相機穿幫、園區外馬路柵欄、售票處白帳篷、園區工程小貨車與告示牌特寫
  - 精選 14 鏡（約 58 秒，4K 60fps 2.0:1 紀錄片遮幅）：
    * 序幕：繽紛春花花壇與滿山粉白櫻花全景
    * Chapter 1：半田山植物園 · 櫻花祭入口與春日花壇漫步
    * Chapter 2：歐風紅磚小屋與石階櫻花坡道
    * Chapter 3：櫻花隧道、桃紅杜鵑映襯與山頂古櫻樹影
    * Chapter 4：山頂展望台俯瞰岡山市景、落櫻花毯與粉紅燈籠櫻花道收尾
  - 配樂：`Emotional Inspiring Cello & Piano Intro Version.wav`（poetic_calm，64.5s，57.5s 大提琴鋼琴自然尾音收束）

執行方式：
  .venv/bin/python projects/handayama_2026.py --preflight
  .venv/bin/python projects/handayama_2026.py --edition short --preview --review
  .venv/bin/python projects/handayama_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/岡山賞櫻/04-05/半田山植物園素材",
    )
)

# 中性微調 iPhone HDR 黑階與對比，與 DJI 超廣角自然銜接
TELE_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.03"

SHORT_CLIPS = [
    # ===== 序幕：繽紛花壇與半田山滿開櫻花坡（承接片頭大標題）=====
    clip("IMG_0892.MOV", 2.50, 5.6, hdr=True, zoom=True, exposure=TELE_GRADE),

    # ===== Chapter 1：半田山植物園 · 櫻花祭 =====
    clip(
        "IMG_0884.MOV",
        0.40,
        2.8,
        hdr=True,
        trans="none",
        exposure=TELE_GRADE,
        caption=("半田山植物園 · 櫻花祭  |  HANDAYAMA BOTANICAL GARDEN", 2.4),
    ),
    clip("IMG_0892.MOV", 19.00, 4.2, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_0925.MOV", 9.80, 4.2, hdr=True, trans="none", exposure=TELE_GRADE),

    # ===== Chapter 2：歐風紅磚小屋 · 櫻花坡道（密集櫻花枝幹間統一硬切防疊影）=====
    clip(
        "IMG_0895.MOV",
        8.50,
        4.4,
        hdr=True,
        trans="none",
        zoom=True,
        exposure=TELE_GRADE,
        caption=("歐風紅磚小屋 · 櫻花坡道  |  CHERRY BLOSSOM SLOPE", 3.2),
    ),
    clip("IMG_0900.MOV", 9.00, 4.2, hdr=True, trans="none", exposure=TELE_GRADE),

    # ===== Chapter 3：櫻花隧道與春色交織 =====
    clip(
        "IMG_0905.MOV",
        2.20,
        4.0,
        hdr=True,
        trans="none",
        exposure=TELE_GRADE,
        caption=("櫻花隧道漫步  |  SAKURA TUNNEL", 3.0),
    ),
    clip("IMG_0907.MOV", 4.00, 3.8, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_0911.MOV", 2.60, 3.6, hdr=True, trans="none", exposure=TELE_GRADE),

    # ===== Chapter 4：山頂展望台俯瞰岡山市景 & 燈籠櫻花道收尾 =====
    clip(
        "IMG_0908.MOV",
        13.00,
        4.8,
        hdr=True,
        trans="none",
        zoom=True,
        exposure=TELE_GRADE,
        caption=("山頂展望台 · 俯瞰岡山市景  |  OKAYAMA CITY PANORAMA", 3.4),
    ),
    clip("IMG_0918.MOV", 60.50, 4.4, hdr=True, trans="none", zoom=True, exposure=TELE_GRADE),
    clip("IMG_0933.MOV", 14.00, 4.0, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_0932.mov", 3.50, 3.2, hdr=True, trans="none", exposure=TELE_GRADE),
    # 收尾鏡頭對齊 57.5s 大提琴鋼琴自然尾音和弦
    clip("IMG_0940.MOV", 0.80, 5.3, hdr=True, trans="none", zoom=True, exposure=TELE_GRADE),
]

# 全新大提琴與鋼琴抒情配樂（poetic_calm，64.5s，57.5s 自然尾音收束，未與先前任何作品重複）
HANDAYAMA_BGM = "Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Intro Version.wav"

PROJECT = ThemeProject(
    theme_id="handayama_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="半田山植物園 · 滿山櫻花與市景展望",
    title_sub="HANDAYAMA BOTANICAL GARDEN  |  OKAYAMA, JAPAN",
    outro_text="HANDAYAMA, OKAYAMA  ·  APRIL 2026",
    intro_dim_alpha=0.44,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    fade_out_sec=4.20,
    color_grade="eq=contrast=1.06:saturation=1.09,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.15,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.12,
    editions={
        "short": EditionSpec(
            name="2026 日本岡山半田山植物園賞櫻紀錄片 (59秒)",
            output_stem="2026_日本岡山_半田山植物園賞櫻_紀錄片",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[HANDAYAMA_BGM],
            ambient_volume="0.18",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_日本岡山_半田山植物園賞櫻_紀錄片.jpg",
            src_file="IMG_0892.MOV",
            timestamp=4.2,
            hdr=True,
            badge="4K 60P  ·  OKAYAMA SAKURA",
            main_title="半田山植物園",
            sub_title="滿山櫻花海 × 紅磚小屋 × 俯瞰岡山市景展望台",
            en_footer="HANDAYAMA BOTANICAL GARDEN  |  APR 2026",
            accent_rgba=(255, 195, 210, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
