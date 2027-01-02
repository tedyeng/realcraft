#!/usr/bin/env python3
"""
主題專案檔：2024 明治神宮外苑 · 銀杏大道日與夜 9:16 Reels (projects/jingu_gaien_2024_reel.py)
全數選用 12-01 明治神宮外苑原生直式 9:16 4K 60fps iPhone HDR（BT.2020 HLG）素材
並穿插 1 張 Sony 33MP 全片幅直幅銀杏大道照片（DSC06609.jpg）作為靜態節奏過場，
完整呈現午後晴空金黃大道、黃昏逆光剪影到藍調夜間點燈的光影敘事。

已套用 5 項 Gemini 審片精修：
  1. 00:00–00:03 開場標題底圖提亮陰影（intro_dim_alpha=0.18 + HDR_HOOK_GRADE），縮小與 00:03 亮度落差。
  2. 00:04–00:05 縮短 IMG_2079.MOV 至 1.80s 並將「銀杏並木」字卡移至乾淨對稱的 IMG_2087.MOV。
  3. 00:15–00:23 裁除 IMG_2101.MOV 看鏡頭路人，並以靜態 Sony 全幅照 DSC06609.jpg 打破兩段右搖重複感。
  4. 00:24「暮色微光・黃昏銀杏」提高字卡底色對比與陰影（caption_bg_alpha=218），增強逆光可讀性。
  5. 00:31–00:35 IMG_2166.MOV 套用 speed=0.72 + stabilize=True 放慢並穩定夜間點燈橫搖。

配樂：Positive Playful Classic/Extra_Short.wav（44.2s，自然尾音 42.0s，未使用過）
全片 12 鏡，約 42.0 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/jingu_gaien_2024_reel.py --preflight
  .venv/bin/python projects/jingu_gaien_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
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
SONY_GAIEN_PHOTO = str(Path.home() / "Photos" / "2024" / "東京賞銀杏" / "12-01" / "jpeg" / "DSC06609.jpg")

# 開場 Hook 提亮陰影，減少與後續明亮銀杏畫面的亮度落差
HDR_HOOK_GRADE = (
    "eq=contrast=1.03:brightness=0.01:gamma=1.04:saturation=1.08,"
    "curves=all='0/0.02 0.25/0.29 0.5/0.52 0.85/0.83 1/0.96'"
)
# 日間晴空金黃銀杏微修（保留藍天層次與銀杏葉通透金黃，避免亮部泛白）
HDR_DAY_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
# Sony 全幅靜態照微修（與 iPhone HDR 暖調平衡）
SONY_PHOTO_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.06"
# 黃昏逆光剪影（適度加深暗部對比、保留夕陽暖光）
HDR_DUSK_GRADE = "eq=contrast=1.07:brightness=-0.02:saturation=1.10"
# 藍調夜景（維持深藍夜空與暖金點燈對比，壓抑暗部雜訊）
HDR_NIGHT_GRADE = "eq=contrast=1.10:brightness=-0.025:saturation=1.08"

REEL_CLIPS = [
    # ===== Hook (0.00–3.60s)：標誌性對稱黃金銀杏 V 型大道（提亮陰影）=====
    clip(
        "IMG_2106.MOV",
        9.00,
        3.60,
        hdr=True,
        zoom=True,
        mute=True,
        exposure=HDR_HOOK_GRADE,
    ),
    # ===== Act 1：午後晴空 · 金色銀杏並木 =====
    clip(
        "IMG_2079.MOV",
        5.00,
        1.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_2086.MOV",
        1.80,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_2087.MOV",
        14.60,
        3.10,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
        caption=("明治神宮外苑 · 銀杏並木  |  MEIJI JINGU GAIEN", 2.4),
    ),
    clip(
        "IMG_2099.MOV",
        38.00,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_2101.MOV",
        2.10,
        2.30,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        SONY_GAIEN_PHOTO,
        0.0,
        3.50,
        hdr=False,
        zoom=True,
        trans="none",
        mute=True,
        exposure=SONY_PHOTO_GRADE,
    ),
    clip(
        "IMG_2101.MOV",
        49.20,
        3.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    # ===== Act 2：暮色微光 · 黃昏逆光剪影 =====
    clip(
        "IMG_2154.MOV",
        1.80,
        4.90,
        hdr=True,
        trans="fade",
        mute=True,
        exposure=HDR_DUSK_GRADE,
        caption=("暮色微光 · 黃昏銀杏  |  GOLDEN DUSK", 2.5),
    ),
    # ===== Act 3：藍調夜間點燈 · 金色拱廊收尾 =====
    clip(
        "IMG_2165.MOV",
        23.50,
        3.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NIGHT_GRADE,
        caption=("夜間點燈 · 藍調銀杏  |  NIGHT ILLUMINATION", 2.6),
    ),
    clip(
        "IMG_2166.MOV",
        45.50,
        4.60,
        hdr=True,
        trans="none",
        mute=True,
        speed=0.72,
        stabilize=True,
        exposure=HDR_NIGHT_GRADE,
    ),
    clip(
        "IMG_2169.MOV",
        0.50,
        6.00,
        hdr=True,
        trans="none",
        zoom=True,
        ambient=0.14,
        duck_bgm=False,
        exposure=HDR_NIGHT_GRADE,
    ),
]

GAIEN_BGM = "Positive Playful Classic/Extra_Short.wav"

PROJECT = ThemeProject(
    theme_id="jingu_gaien_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="明治神宮外苑 · 金秋銀杏",
    title_sub="MEIJI JINGU GAIEN  |  DAY TO NIGHT",
    outro_text="MEIJI JINGU GAIEN, TOKYO  ·  DEC 2024",
    fade_in_sec=0.25,
    intro_dim_alpha=0.18,
    title_scrim_alpha=0.34,
    intro_dim_fade_out_start=2.30,
    intro_dim_fade_out_sec=0.70,
    title_fade_out_start=2.45,
    title_fade_out_sec=0.65,
    caption_x_ratio=0.05,
    caption_y_ratio=0.655,
    caption_font_scale=1.18,
    caption_bg_alpha=218,
    outro_dur_sec=2.50,
    outro_fade_out_sec=0.75,
    fade_out_sec=3.20,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 明治神宮外苑銀杏大道日與夜 9:16 Reels (約42秒)",
            output_stem="2024_明治神宮外苑_銀杏大道日與夜_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[GAIEN_BGM],
            ambient_volume="0.14",
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=3.50,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_明治神宮外苑_黃金銀杏大道.jpg",
            src_file=SONY_GAIEN_PHOTO,
            timestamp=0.0,
            hdr=False,
            badge="TOKYO GOLDEN AUTUMN  ·  銀杏季",
            main_title="明治神宮外苑",
            sub_title="東京黃金銀杏大道 · 日與夜",
            en_footer="MEIJI JINGU GAIEN  |  DEC 2024",
            accent_rgba=(255, 216, 98, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_明治神宮外苑_藍調夜間點燈.jpg",
            src_file="IMG_2169.MOV",
            timestamp=2.5,
            hdr=True,
            badge="NIGHT ILLUMINATION  ·  藍調夜色",
            main_title="明治神宮外苑",
            sub_title="午後金秋走到夜間銀杏點燈",
            en_footer="MEIJI JINGU GAIEN  |  TOKYO 2024",
            accent_rgba=(255, 218, 120, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
