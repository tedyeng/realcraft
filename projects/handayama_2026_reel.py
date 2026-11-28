#!/usr/bin/env python3
"""
主題專案檔：2026 日本岡山 · 半田山植物園賞櫻 9:16 直式 Reels / Shorts 版 (projects/handayama_2026_reel.py)
套用 ReelCraft v2.2 閉環自審工作流（Recall -> Visual Curation -> Preflight -> Preview & Critic -> 4K）：
  - 剔除園區外馬路車輛 (#01~#02) 與地面失焦片段 (#23)
  - 精選 12 鏡（約 38 秒，全滿版 9:16 4K 60fps）：
    * Slot 1：藍天櫻花拱門步道開場 & 黃花磚道拾級而上
    * Slot 2：陽光穿透滿開櫻花樹冠星芒 & 綠坡登高
    * Slot 3：落櫻花瓣小徑、櫻花樹下野餐與櫻花拱門比耶留念
    * Slot 4：粉紅燈籠櫻花大道眺望與漫步收尾
  - 配樂：`audiojungle-20810895-indie-pop/File A (Extra Short).wav`（acoustic_folk，39.6s，37.5s 自然尾音收束）

執行方式：
  .venv/bin/python projects/handayama_2026_reel.py --preflight
  .venv/bin/python projects/handayama_2026_reel.py --edition short --preview --review
  .venv/bin/python projects/handayama_2026_reel.py --edition short --thumbnails --sync-doc --clean-cache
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

REEL_CLIPS = [
    # ===== Slot 1：櫻花拱門開場 & 黃花磚道登高 =====
    clip("IMG_0906.MOV", 0.50, 3.8, hdr=True, zoom=True),
    clip(
        "IMG_0897.MOV",
        0.50,
        3.2,
        hdr=True,
        trans="none",
        caption=("半田山植物園  |  HANDAYAMA", 2.2),
    ),
    clip("IMG_0897.MOV", 7.80, 3.0, hdr=True, trans="none"),
    clip("IMG_0906.MOV", 6.80, 3.0, hdr=True, trans="none"),

    # ===== Slot 2：陽光穿透滿開櫻花樹冠 & 綠坡漫步 =====
    clip(
        "IMG_0913.mov",
        16.20,
        3.2,
        hdr=True,
        trans="none",
        zoom=True,
        caption=("滿開櫻花林  |  SAKURA CANOPY", 2.2),
    ),
    clip("IMG_0915.mov", 4.30, 3.0, hdr=True, trans="none"),
    clip("IMG_0917.MOV", 8.80, 3.2, hdr=True, trans="none"),

    # ===== Slot 3：落櫻花瓣小徑 & 櫻花樹下比耶留念 =====
    clip(
        "IMG_0935.MOV",
        3.50,
        3.0,
        hdr=True,
        trans="none",
        caption=("櫻吹雪步道  |  PETAL CARPET", 2.2),
    ),
    clip("IMG_0935.MOV", 26.20, 3.2, hdr=True, trans="none"),
    clip("IMG_0931.mov", 8.40, 3.0, hdr=True, trans="none"),

    # ===== Slot 4：粉紅燈籠櫻花道漫步收尾 =====
    clip(
        "IMG_0938.MOV",
        11.50,
        3.0,
        hdr=True,
        trans="none",
        caption=("粉紅燈籠櫻花道  |  SAKURA AVENUE", 2.2),
    ),
    clip("IMG_0938.MOV", 16.80, 4.2, hdr=True, trans="fade", zoom=True),
]

# 全新輕快春日 Indie Folk 配樂（39.6s，37.5s 自然尾音收束，未與先前任何作品重複）
HANDAYAMA_REEL_BGM = "audiojungle-20810895-indie-pop/File A (Extra Short).wav"

PROJECT = ThemeProject(
    theme_id="handayama_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="半田山植物園賞櫻",
    title_sub="HANDAYAMA  |  OKAYAMA",
    outro_text="HANDAYAMA  ·  APR 2026",
    intro_dim_alpha=0.40,
    title_fade_out_start=2.55,
    title_fade_out_sec=0.75,
    color_grade="eq=contrast=1.05:saturation=1.08,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="日本岡山半田山植物園賞櫻 Reels 精華版 (38秒)",
            output_stem="2026_日本岡山_半田山植物園賞櫻_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[HANDAYAMA_REEL_BGM],
            ambient_volume="0.16",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2026_日本岡山_半田山植物園賞櫻.jpg",
            src_file="IMG_0906.MOV",
            timestamp=1.8,
            hdr=True,
            badge="OKAYAMA  ·  SAKURA",
            main_title="半田山植物園",
            sub_title="櫻花隧道 × 粉紅花毯 × 燈籠櫻花道",
            en_footer="HANDAYAMA BOTANICAL GARDEN",
            accent_rgba=(255, 195, 210, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
