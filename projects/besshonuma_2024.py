#!/usr/bin/env python3
"""
主題專案檔：2024 埼玉・別所沼公園：晴空水杉倒影 16:9 微電影 (projects/besshonuma_2024.py)
選用 12-01 上午別所沼公園 6 段原生 4K 橫式 iPhone HDR（BT.2020 HLG）影片，
搭配 2 張 Sony 33MP 全片幅橫式靜態照片（OpenCV 次像素 Ken Burns 緩慢推鏡），
精煉呈現「晴空水杉倒影 → 倚樹旅人 → 湖畔長椅 → 逆光垂釣人剪影」的靜謐詩意弧線。

已套用最終精修（約 39.5 秒精煉版）：
  1. 移除晨跑人群（IMG_1990）、孤立鴿子特寫（DSC06092）與重複倒影鏡頭，總長收斂至 39.5s。
  2. 改配純大提琴與鋼琴尾音版（Emotional Inspiring Cello & Piano Outro Version.wav，39.9s，無任何旁白與人聲合音）。
  3. Shot 08（DSC06386 垂釣人逆光剪影）採 trans="none" 硬切，徹底消除人影疊化殘影。

執行方式：
  .venv/bin/python projects/besshonuma_2024.py --preflight
  .venv/bin/python projects/besshonuma_2024.py --edition short --thumbnails --sync-doc --clean-cache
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

# 開場 Hook 微調對比與暖意，兼顧藍天與鏡面水杉倒影層次
HDR_HOOK_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.07,curves=all='0/0 0.5/0.49 0.85/0.83 1/0.96'"
# 日間湖景 HDR 轉 Rec.709 微修
HDR_LAKE_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
# Sony 全幅靜態照微修（與 iPhone HDR 平衡）
SONY_STILL_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.05"

SHORT_CLIPS = [
    # ===== Hook (00:00.0–00:05.2)：晴空水杉鏡面湖光倒影 =====
    clip(
        "IMG_2003.MOV",
        12.50,
        5.20,
        hdr=True,
        ambient=0.14,
        duck_bgm=False,
        exposure=HDR_HOOK_GRADE,
    ),
    # ===== Chapter 1：埼玉・別所沼公園 =====
    clip(
        "IMG_1996.MOV",
        8.50,
        4.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_LAKE_GRADE,
        caption=("埼玉・別所沼公園  |  BESSHONUMA PARK", 3.0),
    ),
    clip(
        str(SONY_PHOTO_DIR / "DSC05998.jpg"),
        0.0,
        3.60,
        hdr=False,
        zoom=True,
        trans="none",
        mute=True,
        exposure=SONY_STILL_GRADE,
    ),
    # ===== Chapter 2：湖畔噴泉 · 晨光漫步（約 00:13.5s 大提琴進入）=====
    clip(
        "IMG_2010.MOV",
        2.50,
        5.00,
        hdr=True,
        trans="none",
        ambient=0.14,
        duck_bgm=False,
        exposure=HDR_LAKE_GRADE,
        caption=("湖畔噴泉 · 晨光漫步  |  LAKESIDE MORNING", 3.0),
    ),
    clip(
        "IMG_2005.MOV",
        1.80,
        4.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_LAKE_GRADE,
    ),
    # ===== Chapter 3：水杉林倒影 · 晴空秋色（約 00:26s 弦樂綻放）=====
    clip(
        "IMG_2016.MOV",
        7.50,
        5.50,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_LAKE_GRADE,
        caption=("水杉林倒影 · 晴空秋色  |  METASEQUOIA REFLECTION", 3.0),
    ),
    clip(
        "IMG_2026.MOV",
        13.50,
        5.20,
        hdr=True,
        trans="fade",
        mute=True,
        exposure=HDR_LAKE_GRADE,
    ),
    # ===== 收尾高光 (00:33.2–00:39.5)：逆光噴泉與垂釣人剪影（硬切杜絕殘影，收束於柔和鋼琴尾音）=====
    clip(
        str(SONY_PHOTO_DIR / "DSC06386.jpg"),
        0.0,
        6.30,
        hdr=False,
        zoom=True,
        trans="none",
        mute=True,
        exposure=SONY_STILL_GRADE,
    ),
]

BESSHONUMA_BGM = (
    "Emotional Inspiring Cello & Piano/"
    "Emotional Inspiring Cello & Piano Outro Version.wav"
)

PROJECT = ThemeProject(
    theme_id="besshonuma_2024",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="別所沼公園 · 晴空水杉倒影",
    title_sub="BESSHONUMA PARK  |  SAITAMA, JAPAN",
    outro_text="BESSHONUMA PARK, SAITAMA  ·  DEC 2024",
    bar_h=120,
    intro_dim_alpha=0.38,
    title_scrim_alpha=0.44,
    title_fade_out_start=3.10,
    title_fade_out_sec=0.80,
    outro_dur_sec=2.40,
    outro_fade_out_sec=0.75,
    fade_out_sec=3.00,
    caption_font_scale=1.12,
    auto_contrast=False,
    color_grade="eq=contrast=1.05:saturation=1.06,colorbalance=rs=0.01:gs=0.005:bs=-0.005:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.12,colorbalance=rs=0.01:gs=0.005:bs=-0.005:rh=0.02:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 埼玉別所沼公園晴空水杉倒影微電影 (40秒)",
            output_stem="2024_埼玉別所沼公園_晴空水杉倒影_微電影",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BESSHONUMA_BGM],
            ambient_volume="0.14",
            bgm_fade_out_sec=2.40,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2024_別所沼公園_晴空水杉倒影.jpg",
            src_file=str(SONY_PHOTO_DIR / "DSC06129.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  TOKYO AUTUMN HIDDEN GEM",
            main_title="別所沼公園",
            sub_title="埼玉秘境 × 晴空水杉鏡面湖光倒影",
            en_footer="BESSHONUMA PARK, SAITAMA  |  DEC 2024",
            accent_rgba=(255, 198, 118, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2024_別所沼公園_晨光噴泉垂釣.jpg",
            src_file=str(SONY_PHOTO_DIR / "DSC06386.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  SAITAMA AUTUMN MORNING",
            main_title="別所沼公園",
            sub_title="冬日晨光噴泉 × 水杉湖畔靜謐時光",
            en_footer="BESSHONUMA PARK, SAITAMA  |  DEC 2024",
            accent_rgba=(255, 212, 132, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
