#!/usr/bin/env python3
"""
主題專案檔：2024 埼玉別所沼公園・晴空水杉鏡湖 9:16 Reels (projects/besshonuma_2024_reel.py)
全數選用 12-01 上午埼玉・別所沼公園原生直式 9:16 4K iPhone HDR（BT.2020 HLG）素材，
呈現晴空下水杉林湖面鏡面梯形倒影、木棧道漫步與野鴨戲水的靜謐晨光氛圍。

已套用預覽審片精修：
  1. 精簡停頓感較重的鏡頭（IMG_2011 3.8s→2.6s、IMG_2015 3.8s→2.6s、IMG_2034 3.4s→2.4s），全片收斂至約 32.1s。
  2. 全片所有鏡頭改設 mute=True 與 ambient_volume="0.00"，徹底消除 00:28 附近微弱人聲殘留，完整保留純大提琴鋼琴配樂。
  3. 放緩片尾淡出節奏（outro_dur_sec=2.80、outro_fade_out_sec=1.00、fade_out_sec=3.40、bgm_fade_out_sec=3.80）。
  （備註：字卡左側細線為引擎統一品牌裝飾條，並非多餘文字「|」。）

配樂：Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Main Version.wav
     （36.0s，溫柔大提琴與鋼琴純音樂）
全片 9 鏡，約 32.1 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/besshonuma_2024_reel.py --preflight
  .venv/bin/python projects/besshonuma_2024_reel.py --edition short --preview --review --sync-doc
  .venv/bin/python projects/besshonuma_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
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

HDR_HOOK_GRADE = (
    "eq=contrast=1.04:brightness=0.005:gamma=1.02:saturation=1.08,"
    "curves=all='0/0.01 0.25/0.27 0.5/0.51 0.85/0.83 1/0.96'"
)
HDR_LAKE_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"

REEL_CLIPS = [
    # ===== Hook (0.00–3.80s)：水杉鏡面湖光倒影 =====
    clip("IMG_2002.MOV", 5.50, 3.80, hdr=True, zoom=True, mute=True, exposure=HDR_HOOK_GRADE),
    # ===== Act 1：埼玉・別所沼公園 =====
    clip(
        "IMG_1989.MOV",
        13.00,
        3.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_LAKE_GRADE,
        caption=("埼玉・別所沼公園  |  BESSHONUMA PARK", 2.5),
    ),
    clip("IMG_1995.MOV", 5.50, 3.80, hdr=True, trans="none", mute=True, exposure=HDR_LAKE_GRADE),
    # ===== Act 2：水杉鏡湖・晴空散步（精簡停頓與長走近） =====
    clip(
        "IMG_2011.MOV",
        20.00,
        2.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_LAKE_GRADE,
        caption=("水杉鏡湖 · 晴空散步  |  METASEQUOIA LAKE", 2.3),
    ),
    clip("IMG_2015.MOV", 34.50, 2.60, hdr=True, trans="none", mute=True, exposure=HDR_LAKE_GRADE),
    clip(
        "IMG_2019.MOV",
        42.50,
        3.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_LAKE_GRADE,
        caption=("湖畔倒影 · 靜謐晨光  |  MORNING REFLECTION", 2.5),
    ),
    clip("IMG_2034.MOV", 1.80, 2.40, hdr=True, trans="none", mute=True, exposure=HDR_LAKE_GRADE),
    clip("IMG_2036.MOV", 9.50, 3.90, hdr=True, trans="none", mute=True, exposure=HDR_LAKE_GRADE),
    # ===== Closing：晴空水杉大道收束（平順淡出） =====
    clip("IMG_2038.MOV", 6.50, 5.60, hdr=True, trans="none", zoom=True, mute=True, exposure=HDR_LAKE_GRADE),
]

BESSHO_BGM = "Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Main Version.wav"

PROJECT = ThemeProject(
    theme_id="besshonuma_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="別所沼公園 · 水杉鏡湖",
    title_sub="BESSHONUMA PARK  |  SAITAMA, JAPAN",
    outro_text="BESSHONUMA PARK SAITAMA  ·  DEC 2024",
    fade_in_sec=0.25,
    intro_dim_alpha=0.38,
    title_scrim_alpha=0.48,
    intro_dim_fade_out_start=2.35,
    intro_dim_fade_out_sec=0.70,
    title_fade_out_start=2.50,
    title_fade_out_sec=0.65,
    caption_x_ratio=0.05,
    caption_y_ratio=0.655,
    caption_font_scale=1.16,
    caption_bg_alpha=236,
    outro_dur_sec=2.80,
    outro_fade_out_sec=1.00,
    fade_out_sec=3.40,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 埼玉別所沼公園・晴空水杉鏡湖 9:16 Reels (約32秒)",
            output_stem="2024_埼玉別所沼公園_晴空水杉鏡湖_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BESSHO_BGM],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=3.80,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_別所沼公園_水杉鏡湖.jpg",
            src_file="IMG_2002.MOV",
            timestamp=7.0,
            hdr=True,
            badge="SAITAMA HIDDEN GEM  ·  東京近郊",
            main_title="別所沼公園",
            sub_title="晴空水杉鏡湖 × 靜謐晨光散步",
            en_footer="BESSHONUMA PARK  |  DEC 2024",
            accent_rgba=(255, 200, 120, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_別所沼公園_湖畔晴空漫步.jpg",
            src_file="IMG_2011.MOV",
            timestamp=21.4,
            hdr=True,
            badge="TOKYO DAY TRIP  ·  秋色秘境",
            main_title="水杉鏡湖倒影",
            sub_title="木棧道漫步與野鴨戲水的療癒晨光",
            en_footer="SAITAMA JAPAN  |  DEC 2024",
            accent_rgba=(185, 220, 255, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
