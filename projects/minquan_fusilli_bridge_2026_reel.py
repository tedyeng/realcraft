#!/usr/bin/env python3
"""
主題專案檔：2026 台北民權大橋跨河景觀橋（螺旋麵橋）9:16 Reels / Shorts (projects/minquan_fusilli_bridge_2026_reel.py)
以 9 支原生 9:16 4K 60fps iPhone HDR 素材拍攝於冬季高積雲（綿羊雲）盛景下的民權跨河景觀橋，
串聯中央白色斜張塔柱、螺旋迴圈坡道（螺旋麵橋）、單車與跑者活力律動、基隆河畔開闊水岸與遠山天際線，
搭配輕快愉悅原聲節奏配樂 `audiojungle-20555892-fun-upbeat/Fun Upbeat (0.38min).wav`（42.0s，自然尾音 39.5s），
全片 13 鏡共 39.4 秒、全滿版 9:16 4K 60fps 精準收束。

執行方式：
  .venv/bin/python projects/minquan_fusilli_bridge_2026_reel.py --preflight
  .venv/bin/python projects/minquan_fusilli_bridge_2026_reel.py --edition short --preview --review
  .venv/bin/python projects/minquan_fusilli_bridge_2026_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/12-13_民權大橋跨河景觀橋(螺旋麵橋)",
    )
)

HDR_GRADE = "eq=contrast=1.05:brightness=0.00:saturation=1.08"

REEL_CLIPS = [
    # ===== Shot 1 (0.0s–3.7s)：開場 Hook · 白色斜張塔柱 × 螺旋草坡 × 綿羊雲海 =====
    clip(
        "IMG_6731.MOV",
        0.60,
        3.70,
        hdr=True,
        zoom=True,
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 2 (3.7s–6.3s)：仰望白色塔柱 · 走進螺旋橋幾何張力 =====
    clip(
        "IMG_6718.MOV",
        0.80,
        2.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("螺旋造型景觀橋  |  SPIRAL ARCHITECTURE", 2.3),
    ),
    # ===== Shot 3 (6.3s–8.8s)：沿白欄杆推鏡展開內湖天際線與高積雲 =====
    clip(
        "IMG_6718.MOV",
        14.20,
        2.50,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 4 (8.8s–11.5s)：上層橋面俯瞰完整螺旋迴圈 =====
    clip(
        "IMG_6719.MOV",
        1.20,
        2.70,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 5 (11.5s–14.5s)：單車順著螺旋坡道輕快滑下 =====
    clip(
        "IMG_6719.MOV",
        11.20,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("單車與行人螺旋坡道  |  CYCLING & WALKING LOOP", 2.4),
    ),
    # ===== Shot 6 (14.5s–16.9s)：紅磚木紋橋面與潔白護欄透視線 =====
    clip(
        "IMG_6729.MOV",
        10.50,
        2.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 7 (16.9s–19.7s)：從平靜河面轉入懸空螺旋圓環 =====
    clip(
        "IMG_6729.MOV",
        4.20,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 8 (19.7s–22.8s)：開闊呼吸點 · 基隆河翠綠河濱與遠山 =====
    clip(
        "IMG_6721.MOV",
        7.20,
        3.10,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("基隆河畔風光  |  KEELUNG RIVER VIEW", 2.4),
    ),
    # ===== Shot 9 (22.8s–25.2s)：滿天高積雲下的上層觀景步道 =====
    clip(
        "IMG_6721.MOV",
        13.00,
        2.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 10 (25.2s–27.8s)：壯觀綿羊雲海下搖望向河岸綠意 =====
    clip(
        "IMG_6714.MOV",
        7.80,
        2.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 11 (27.8s–30.8s)：潔白弧線欄杆俯望基隆河畔與綿羊雲海 =====
    clip(
        "IMG_6729.MOV",
        1.20,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 12 (30.8s–34.0s)：低角度仰望白色斜張塔柱與高積雲、民權跨河景觀橋 =====
    clip(
        "IMG_6718.MOV",
        8.20,
        3.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("民權跨河景觀橋  |  MINQUAN FUSILLI BRIDGE", 2.4),
    ),
    # ===== Shot 13 (34.0s–39.4s)：大景收尾 · 螺旋麵橋、藍色民權大橋與基隆河岸尾韻 =====
    clip(
        "IMG_6732.MOV",
        3.20,
        5.40,
        hdr=True,
        trans="none",
        zoom=True,
        mute=True,
        exposure=HDR_GRADE,
    ),
]

# 輕快愉悅節奏配樂（42.0s，自然尾音 39.5s，BPM≈103，sub=0.12，無後半突兀暴衝）
MINQUAN_REEL_BGM = "audiojungle-20555892-fun-upbeat/Fun Upbeat (0.38min).wav"

PROJECT = ThemeProject(
    theme_id="minquan_fusilli_bridge_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="民權跨河景觀橋",
    title_sub="MINQUAN FUSILLI BRIDGE  |  TAIPEI",
    outro_text="MINQUAN FUSILLI BRIDGE  ·  DEC 2026",
    fade_in_sec=0.20,
    intro_dim_alpha=0.24,
    intro_dim_fade_out_start=0.20,
    intro_dim_fade_out_sec=0.55,
    title_fade_out_start=2.20,
    title_fade_out_sec=0.60,
    outro_dur_sec=2.00,
    fade_out_sec=2.60,
    caption_font_scale=1.20,
    auto_contrast=False,
    color_grade="eq=contrast=1.05:saturation=1.08,colorbalance=rs=0.01:gs=0.01:bs=0.01:rh=0.01:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.14,colorbalance=rs=0.01:gs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2026 民權大橋跨河景觀橋（螺旋麵橋）Reels (40秒)",
            output_stem="2026_台北民權大橋跨河景觀橋_螺旋麵橋_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[MINQUAN_REEL_BGM],
            ambient_volume="0.00",
            bgm_fade_out_sec=2.80,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2026_民權大橋跨河景觀橋_螺旋麵橋.jpg",
            src_file="IMG_6731.MOV",
            timestamp=1.8,
            hdr=True,
            badge="TAIPEI  ·  KEELUNG RIVER",
            main_title="民權跨河景觀橋",
            sub_title="螺旋麵橋奇景 × 綿羊雲海",
            en_footer="MINQUAN FUSILLI BRIDGE  |  DEC 2026",
            accent_rgba=(255, 226, 138, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
