#!/usr/bin/env python3
"""
主題專案檔：2026 澳洲黃金海岸 · 庫倫賓野生動物園 9:16 直式 Reels / Shorts 版 (projects/currumbin_wildlife_2026_reel.py)
收錄 17 支直拍 4K 60fps 素材精選（13 鏡，約 33 秒，全滿版 9:16）：
  - Slot 1：無尾熊超近距離賣萌（含啃葉與稀有雙腳直立扶牆！）
  - Slot 2：袋鼠零距離餵食、草地自拍、澳洲彩鸚與白野犬
  - Slot 3：雨林高空滑索（三位小朋友輪番起飛歡樂收尾）

執行方式：
  .venv/bin/python projects/currumbin_wildlife_2026_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/澳洲親子遊/02-14",
    )
)

REEL_CLIPS = [
    # ===== Slot 1：無尾熊賣萌特寫 =====
    # 00:00.0 - 00:03.4：樹梢無尾熊開場（完整承接 3.05s 直式片頭大標題）
    clip("IMG_9834.MOV", 8.50, 3.4, hdr=True, zoom=True),
    # 樹杈正臉大耳朵萌照（3.1s 切入，小標避開片頭標題）
    clip(
        "IMG_9842.MOV",
        3.50,
        2.8,
        hdr=True,
        trans="fade",
        caption=("無尾熊保護區  |  KOALAS", 2.0),
    ),
    clip("IMG_9836.MOV", 11.50, 2.4, hdr=True, trans="none"),
    clip("IMG_9864.MOV", 1.00, 2.6, hdr=True, trans="fade"),
    # 稀有可愛畫面：雙腳站立扶牆的無尾熊！
    clip("IMG_9865.MOV", 0.50, 2.8, hdr=True, trans="none"),

    # ===== Slot 2：袋鼠互動與澳洲萌寵 =====
    clip(
        "IMG_9847.MOV",
        3.00,
        2.8,
        hdr=True,
        trans="fade",
        caption=("袋鼠零距離互動  |  KANGAROOS", 2.0),
    ),
    clip("IMG_9852.MOV", 4.50, 2.8, hdr=True, trans="none"),
    clip("IMG_9863.MOV", 4.50, 2.4, hdr=True, trans="fade", zoom=True),
    clip("IMG_9857.MOV", 4.00, 2.4, hdr=True, trans="fade"),

    # ===== Slot 3：雨林高空滑索親子歡樂 =====
    clip(
        "IMG_9873.MOV",
        0.50,
        2.6,
        hdr=True,
        trans="fade",
        caption=("雨林高空滑索  |  FLYING FOX", 1.8),
    ),
    clip("IMG_9873.MOV", 9.00, 2.6, hdr=True, trans="none"),
    clip("IMG_9874.MOV", 0.50, 2.6, hdr=True, trans="none"),
    clip("IMG_9875.MOV", 0.50, 3.8, hdr=True, trans="fade"),
]

UPBEAT_REEL_BGM = "audiojungle-19190981-upbeat/Upbeat Energetic Pop 1 Minute Edit.wav"

PROJECT = ThemeProject(
    theme_id="currumbin_wildlife_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="庫倫賓野生動物園",
    title_sub="CURRUMBIN  |  GOLD COAST",
    outro_text="GOLD COAST  ·  FEB 2026",
    color_grade="eq=contrast=1.06:saturation=1.10,colorbalance=rs=0.01:bs=-0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.10:saturation=1.15,colorbalance=rs=0.01:bs=-0.01:rh=0.03:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="黃金海岸庫倫賓野生動物園 Reels 精華版 (33秒)",
            output_stem="2026_黃金海岸_庫倫賓野生動物園_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[UPBEAT_REEL_BGM],
            ambient_volume="0.14",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2026_黃金海岸_庫倫賓野生動物園.jpg",
            src_file="IMG_9842.MOV",
            timestamp=4.5,
            hdr=True,
            badge="GOLD COAST  ·  AUSTRALIA",
            main_title="庫倫賓野生動物園",
            sub_title="無尾熊 × 餵袋鼠 × 雨林滑索",
            en_footer="CURRUMBIN WILDLIFE SANCTUARY",
            accent_rgba=(160, 235, 175, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
