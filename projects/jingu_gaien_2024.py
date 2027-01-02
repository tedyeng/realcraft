#!/usr/bin/env python3
"""
主題專案檔：2024 明治神宮外苑：黃金銀杏大道日與夜 16:9 微電影 (projects/jingu_gaien_2024.py)
選用 12-01 下午至藍調夜晚明治神宮外苑 8 段原生 4K 橫式 iPhone HDR（BT.2020 HLG）影片，
搭配 4 張 Sony 33MP 全片幅橫式靜態照片（OpenCV 次像素 Ken Burns 緩慢推鏡），
以聖德紀念繪畫館「晴空金秋 ↔ 藍調夜色」前後呼應，穿插飛機完整掠過銀杏樹冠與夕陽星芒，
完整呈現東京最具代表性的銀杏大道光影敘事。

配樂：audiojungle-18888486-science-ambient/Science Ambient (Short Version).wav
     （都會微光電子 / Chill Ambient，67.0s，自然尾音 63.0s，00:20.0s 輕快微拍對齊黃金時刻章節）
全片 12 鏡，全數硬切 trans="none"，精準 63.0 秒，16:9 橫式 2.0:1 紀錄片遮幅（bar_h=120）。

執行方式：
  .venv/bin/python projects/jingu_gaien_2024.py --preflight
  .venv/bin/python projects/jingu_gaien_2024.py --edition short --preview --sync-doc
  .venv/bin/python projects/jingu_gaien_2024.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-01"),
    )
)
SONY_PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "東京賞銀杏" / "12-01" / "jpeg"),
    )
)

SONY_DAY_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.06"
HDR_DAY_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
HDR_DUSK_GRADE = "eq=contrast=1.07:brightness=-0.02:saturation=1.10"
HDR_NIGHT_GRADE = "eq=contrast=1.10:brightness=-0.025:saturation=1.08"
SONY_NIGHT_GRADE = "eq=contrast=1.06:brightness=-0.01:saturation=1.06"

SHORT_CLIPS = [
    # ===== Hook (00:00.0–00:05.6)：聖德紀念繪畫館 × 對稱黃金銀杏大道 =====
    clip(
        str(SONY_PHOTO_DIR / "DSC06509.jpg"),
        0.0,
        5.60,
        hdr=False,
        zoom=True,
        mute=True,
        exposure=SONY_DAY_GRADE,
    ),
    # ===== Chapter 1 (00:05.6–00:20.0)：明治神宮外苑 · 銀杏並木 =====
    clip(
        "IMG_2109.MOV",
        10.50,
        4.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
        caption=("明治神宮外苑 · 銀杏並木  |  MEIJI JINGU GAIEN", 3.0),
    ),
    clip(
        "IMG_2150.MOV",
        1.20,
        5.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        str(SONY_PHOTO_DIR / "DSC06571.jpg"),
        0.0,
        4.80,
        hdr=False,
        zoom=True,
        trans="none",
        mute=True,
        exposure=SONY_DAY_GRADE,
    ),
    # ===== Chapter 2 (00:20.0–00:40.0)：暮色逆光 · 黃金時刻（精準對齊 00:20.0s 微拍進場）=====
    clip(
        "IMG_2152.MOV",
        4.50,
        5.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DUSK_GRADE,
        caption=("暮色逆光 · 黃金時刻  |  GOLDEN HOUR", 3.0),
    ),
    clip(
        str(SONY_PHOTO_DIR / "DSC06635.jpg"),
        0.0,
        4.20,
        hdr=False,
        zoom=True,
        trans="none",
        mute=True,
        exposure=SONY_DAY_GRADE,
    ),
    # 完整飛機掠過金黃銀杏尖塔軌跡（約 16.8s 入鏡 → 17–19s 橫越樹冠 → 20.0s 飛出左側）
    clip(
        "IMG_2150.MOV",
        15.60,
        5.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DUSK_GRADE,
    ),
    clip(
        "IMG_2161.MOV",
        7.20,
        5.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DUSK_GRADE,
    ),
    # ===== Chapter 3 (00:40.0–00:63.0)：夜間點燈 · 藍調銀杏 =====
    clip(
        "IMG_2162.MOV",
        23.50,
        6.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NIGHT_GRADE,
        caption=("夜間點燈 · 藍調銀杏  |  NIGHT ILLUMINATION", 3.0),
    ),
    clip(
        str(SONY_PHOTO_DIR / "DSC06799.jpg"),
        0.0,
        4.80,
        hdr=False,
        zoom=True,
        trans="none",
        mute=True,
        exposure=SONY_NIGHT_GRADE,
    ),
    clip(
        "IMG_2168.MOV",
        1.50,
        5.40,
        hdr=True,
        trans="none",
        ambient=0.06,
        duck_bgm=False,
        exposure=HDR_NIGHT_GRADE,
    ),
    # ===== 收尾高光：藍調夜空下的黃金銀杏尖塔（精準收束於 63.0s 自然尾音）=====
    clip(
        "IMG_2170.MOV",
        0.80,
        6.80,
        hdr=True,
        trans="none",
        zoom=True,
        ambient=0.06,
        duck_bgm=False,
        exposure=HDR_NIGHT_GRADE,
    ),
]

GAIEN_H_BGM = "audiojungle-18888486-science-ambient/Science Ambient (Short Version).wav"

PROJECT = ThemeProject(
    theme_id="jingu_gaien_2024",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="明治神宮外苑 · 銀杏日與夜",
    title_sub="MEIJI JINGU GAIEN  |  TOKYO, JAPAN",
    outro_text="MEIJI JINGU GAIEN, TOKYO  ·  DEC 2024",
    bar_h=120,
    intro_dim_alpha=0.34,
    title_scrim_alpha=0.44,
    title_fade_out_start=3.30,
    title_fade_out_sec=0.85,
    outro_dur_sec=2.60,
    outro_fade_out_sec=0.80,
    fade_out_sec=3.20,
    caption_font_scale=1.12,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.02:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 明治神宮外苑黃金銀杏大道日與夜微電影 (63秒)",
            output_stem="2024_明治神宮外苑_黃金銀杏大道日與夜_微電影",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[GAIEN_H_BGM],
            ambient_volume="0.10",
            bgm_fade_out_sec=3.50,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2024_明治神宮外苑_黃金銀杏大道.jpg",
            src_file=str(SONY_PHOTO_DIR / "DSC06509.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  TOKYO GOLDEN AUTUMN",
            main_title="明治神宮外苑",
            sub_title="東京黃金銀杏大道 × 聖德紀念繪畫館日與夜",
            en_footer="MEIJI JINGU GAIEN, TOKYO  |  DEC 2024",
            accent_rgba=(255, 214, 96, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2024_明治神宮外苑_藍調夜間點燈.jpg",
            src_file=str(SONY_PHOTO_DIR / "DSC06799.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  BLUE HOUR ILLUMINATION",
            main_title="明治神宮外苑",
            sub_title="午後晴空走到藍調夜色 · 黃金銀杏點燈",
            en_footer="MEIJI JINGU GAIEN, TOKYO  |  DEC 2024",
            accent_rgba=(255, 218, 120, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
