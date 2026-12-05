#!/usr/bin/env python3
"""
主題專案檔：2026 抹茶提拉米蘇 9:16 Reels / FB & IG 短影音 (projects/matcha_tiramisu_2026_reel.py)
以 2 支原生 9:16 4K 60fps iPhone 16 Pro HDR 素材（IMG_6546.MOV 旋轉撒粉 + IMG_6547.MOV 一鏡到底挖匙高光），
前半段以同空間柔和疊化（fade 0.55s）呈現抹茶粉如雪輕落、綠絨漸厚的療癒縮時感，
後半段以一鏡到底完整呈現銀匙切入、破層、舀起綿密馬斯卡彭乳酪的療癒瞬間，
搭配輕快愉悅的原聲木吉他配樂（audiojungle-28299565-acoustic-guitar/V5.wav，25.0s 自然和弦尾音），
精準對齊 22.2 秒輕盈收束，適合直接發佈於 Facebook Reels 與 Instagram Reels。

執行方式：
  .venv/bin/python projects/matcha_tiramisu_2026_reel.py --preflight
  .venv/bin/python projects/matcha_tiramisu_2026_reel.py --edition short --preview --review
  .venv/bin/python projects/matcha_tiramisu_2026_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026",
    )
)

HDR_GRADE = "eq=contrast=1.04:brightness=0.00:saturation=1.06"

REEL_CLIPS = [
    # ===== Shot 1 (0.0s–4.5s)：開場撒粉 Hook · 抹茶如雪輕落 =====
    clip(
        "IMG_6546.MOV",
        0.50,
        4.50,
        hdr=True,
        zoom=True,
        base_scale=1.08,
        pan_y=0.47,
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 2 (3.95s–7.95s)：同空間柔和疊化縮時 · 翠綠絨面漸厚 =====
    clip(
        "IMG_6546.MOV",
        6.60,
        4.00,
        hdr=True,
        trans="fade",
        trans_dur=0.55,
        zoom=True,
        base_scale=1.18,
        pan_y=0.48,
        mute=True,
        exposure=HDR_GRADE,
        caption=("細緻抹茶粉 · 如雪輕落  |  VELVETY MATCHA SNOW", 2.4),
    ),
    # ===== Shot 3 (7.40s–11.80s)：同空間柔和疊化 · 飽滿綠絨旋轉全貌 =====
    clip(
        "IMG_6546.MOV",
        12.60,
        4.40,
        hdr=True,
        trans="fade",
        trans_dur=0.55,
        zoom=True,
        base_scale=1.10,
        pan_y=0.48,
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Shot 4 (11.80s–21.90s)：一鏡到底完整挖匙高光 · 切入、破層、舀起雪白馬斯卡彭 =====
    clip(
        "IMG_6547.MOV",
        0.40,
        10.10,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.08,
        pan_y=0.47,
        mute=True,
        exposure=HDR_GRADE,
        caption=("一匙挖下 · 綿密療癒  |  THE PERFECT SCOOP", 2.4),
    ),
]

# 輕快愉悅原聲木吉他（25.0s，18-19s 樂句高點對齊挖匙起手，19-22.2s 自然延長和弦收束，低頻清爽 sub=0.12）
MATCHA_REEL_BGM = "audiojungle-28299565-acoustic-guitar/V5.wav"

PROJECT = ThemeProject(
    theme_id="matcha_tiramisu_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="抹茶提拉米蘇",
    title_sub="MATCHA TIRAMISU  |  SWEET MOMENT",
    outro_text="MATCHA TIRAMISU  ·  DEC 2026",
    intro_dim_alpha=0.22,
    title_fade_out_start=2.20,
    title_fade_out_sec=1.10,
    outro_dur_sec=1.50,
    fade_out_sec=1.60,
    auto_contrast=False,
    color_grade="eq=contrast=1.05:saturation=1.08,colorbalance=rs=0.01:gs=0.01:bs=-0.01:rh=0.01:gh=0.01:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.14,colorbalance=rs=0.01:gs=0.02:bs=-0.01:rh=0.02:gh=0.01:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2026 抹茶提拉米蘇 Reels 精修版 (22秒)",
            output_stem="2026_抹茶提拉米蘇_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[MATCHA_REEL_BGM],
            ambient_volume="0.00",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2026_抹茶提拉米蘇.jpg",
            src_file="IMG_6547.MOV",
            timestamp=9.6,
            hdr=True,
            badge="SWEET MOMENT  ·  DESSERT",
            main_title="抹茶提拉米蘇",
            sub_title="如雪抹茶粉 × 綿密馬斯卡彭",
            en_footer="MATCHA TIRAMISU  |  DEC 2026",
            accent_rgba=(168, 224, 128, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
