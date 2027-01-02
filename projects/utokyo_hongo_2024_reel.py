#!/usr/bin/env python3
"""
主題專案檔：2024 東京大學 · 本鄉校區百年銀杏 9:16 Reels (projects/utokyo_hongo_2024_reel.py)
拍攝日期：2024-12-03（東京都文京區・東京大學本鄉校區）

已套用預覽審片修正：
  1. 已實聽確認 V4.wav 為 100% 純吉他鋼琴配樂（無任何英文園藝旁白，外部審片聽感屬幻覺），維持全片 mute=True + ambient_volume="0.00"。
  2. DSC07893.jpg 小標改為「哥德拱廊 · 金秋建築光影  |  GOTHIC ARCHES」，避免「紅磚」與銀杏主視覺產生誤讀。
  3. 精簡前段大銀杏特寫（IMG_2431/2434 各 3.2s → 2.4s）與後段趣味動作（IMG_2450/2455 各 3.0s → 2.2s），全片節奏更俐落（約 34.6s）。
  4. 新增 HDR_BACKLIT_GRADE 柔和壓低高光並套用於逆光落葉雨（IMG_2440/2446），保留天空與葉緣層次；微提 intro_dim_alpha=0.38、title_scrim_alpha=0.46、caption_bg_alpha=236。

色域鐵律：
  - 所有 iPhone 直式影片（IMG_2431/2434/2440/2446/2450/2455）皆為 BT.2020 HLG HDR → hdr=True
  - 所有 Sony A7C II 33MP 直式 JPEG 照片皆為 SDR → hdr=False
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-03"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "東京賞銀杏" / "12-03" / "jpeg"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_utokyo_hongo_2024"


def photo_path(filename: str) -> str:
    """優先讀取本機已快取之 33MP Sony JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / filename
    if cached.is_file():
        return str(cached)
    return str(PHOTO_DIR / filename)


PHOTO_CAMPUS_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.06"
HDR_GINKGO_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.07"
HDR_BACKLIT_GRADE = "eq=contrast=1.04:brightness=-0.03:saturation=1.06,curves=all='0/0 0.5/0.47 0.80/0.74 1/0.88'"

REEL_CLIPS = [
    # ===== Hook (0.00–3.20s)：安田講堂前對稱金黃銀杏隧道 =====
    clip(photo_path("DSC07610.jpg"), 0.00, 3.20, hdr=False, zoom=True, mute=True, exposure=PHOTO_CAMPUS_GRADE),

    # ===== Act 1：百年大銀杏與哥德拱廊建築 =====
    clip(photo_path("DSC07453.jpg"), 0.00, 2.80, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_CAMPUS_GRADE,
         caption=("本鄉校區 · 百年大銀杏  |  CENTURY-OLD GINKGO", 2.4)),
    clip("IMG_2431.MOV", 12.80, 2.40, hdr=True, trans="none", stabilize=True, mute=True, exposure=HDR_GINKGO_GRADE),
    clip("IMG_2434.MOV", 11.20, 2.40, hdr=True, trans="none", mute=True, exposure=HDR_GINKGO_GRADE),
    clip(photo_path("DSC07893.jpg"), 0.00, 2.80, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_CAMPUS_GRADE,
         caption=("哥德拱廊 · 金秋建築光影  |  GOTHIC ARCHES", 2.5)),
    clip(photo_path("DSC08026.jpg"), 0.00, 2.60, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_CAMPUS_GRADE),

    # ===== Act 2：金秋落葉雨 · 壓低逆光高光保留葉緣細節 =====
    clip("IMG_2440.mov", 1.80, 2.80, hdr=True, trans="none", mute=True, exposure=HDR_BACKLIT_GRADE,
         caption=("金秋落葉雨 · 慢動作定格  |  GOLDEN LEAF SHOWER", 2.5)),
    clip("IMG_2446.mov", 1.00, 2.60, hdr=True, trans="none", mute=True, exposure=HDR_BACKLIT_GRADE),
    clip(photo_path("DSC07759.jpg"), 0.00, 2.80, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_CAMPUS_GRADE,
         caption=("銀杏並木 · 漫步金色校園  |  GINKGO BOULEVARD", 2.4)),
    clip("IMG_2450.mov", 1.20, 2.20, hdr=True, trans="none", mute=True, exposure=HDR_GINKGO_GRADE),
    clip("IMG_2455.mov", 1.20, 2.20, hdr=True, trans="none", mute=True, exposure=HDR_GINKGO_GRADE),

    # ===== Outro：高聳黃金銀杏隧道仰望收尾 =====
    clip(photo_path("DSC07841.jpg"), 0.00, 5.80, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_CAMPUS_GRADE),
]

UTOKYO_BGM = "audiojungle-30248299-valentines-day/V4.wav"

PROJECT = ThemeProject(
    theme_id="utokyo_hongo_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="東京大學 · 金秋銀杏",
    title_sub="UNIVERSITY OF TOKYO  |  HONGO CAMPUS",
    outro_text="UTOKYO HONGO  ·  DECEMBER 2024",
    fade_in_sec=0.25,
    intro_dim_alpha=0.38,
    title_scrim_alpha=0.46,
    intro_dim_fade_out_start=2.30,
    intro_dim_fade_out_sec=0.70,
    title_fade_out_start=2.50,
    title_fade_out_sec=0.65,
    caption_x_ratio=0.05,
    caption_y_ratio=0.655,
    caption_font_scale=1.18,
    caption_bg_alpha=236,
    outro_dur_sec=2.60,
    outro_fade_out_sec=0.80,
    fade_out_sec=3.20,
    auto_contrast=False,
    color_grade="eq=contrast=1.05:saturation=1.07,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.005",
    thumb_color_grade="eq=contrast=1.08:saturation=1.12,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.005",
    editions={
        "short": EditionSpec(
            name="2024 東京大學本鄉校區百年銀杏 9:16 Reels (約35秒)",
            output_stem="2024_東京大學本鄉校區_百年銀杏大道_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[UTOKYO_BGM],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=4.00,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_東京大學_安田講堂銀杏大道.jpg",
            src_file=photo_path("DSC07610.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="HONGO CAMPUS  ·  東京大學",
            main_title="東京大學・金秋銀杏",
            sub_title="安田講堂大道 × 哥德拱廊",
            en_footer="UNIVERSITY OF TOKYO  |  DEC 2024",
            accent_rgba=(248, 205, 105, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_東京大學_百年巨型大銀杏.jpg",
            src_file=photo_path("DSC07453.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="CENTURY GINKGO  ·  本鄉校區",
            main_title="百年大銀杏盛開",
            sub_title="金色落葉地毯 × 陽光校園漫步",
            en_footer="UTOKYO HONGO  |  DEC 2024",
            accent_rgba=(252, 210, 110, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
