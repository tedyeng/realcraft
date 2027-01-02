#!/usr/bin/env python3
"""
主題專案檔：2024 東京昭和紀念公園・銀杏與秋夜點燈 9:16 Reels (projects/showa_kinen_2024_reel.py)
全數選用 11-28 立川・昭和紀念公園原生直式 9:16 4K iPhone HDR（BT.2020 HLG）素材，
從黃金銀杏隧道、色彩繽紛的和傘／風鈴迴廊與紅楓庭園亭閣開場，
於 00:18.2s 配樂重拍落點無縫切換至秋夜點燈：風鈴暖燈、光影錦鯉投影與夜間銀杏大道。

已套用預覽審片精修：
  1. 全面啟用 stabilize=True 消除手持跟拍／走動微晃（IMG_0007、0024、0026、0031、0050、0051、0054、0056）。
  2. 將顛簸且含掛鉤的遊園小火車 (IMG_0034) 替換為平穩雅緻的紅楓庭園亭閣 (IMG_0031)，維持日→夜節拍切點精準落在 00:18.2s。
  3. 實聽確認 The_Beauty_Of_Asia_by_Serg_Maru_short.wav 為 100% 純器樂東方絲竹＋電子節拍（無任何英文旁白），並設 ambient_volume="0.00" 杜絕環境雜音。
  4. 放緩片尾淡出節奏（outro_dur_sec=2.80、outro_fade_out_sec=1.00、fade_out_sec=3.80、bgm_fade_out_sec=4.20）。
  （備註：字卡左側細線為引擎統一品牌裝飾條，並非多餘文字「|」。）

配樂：audiojungle-19769325-the-beauty-of-asia/The_Beauty_Of_Asia_by_Serg_Maru_short.wav
     （60.0s，東方絲竹＋現代電子節拍，00:18.2s 節拍進場精準對齊黃昏入夜）
全片 10 鏡，約 36.8 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/showa_kinen_2024_reel.py --preflight
  .venv/bin/python projects/showa_kinen_2024_reel.py --edition short --preview --review --sync-doc
  .venv/bin/python projects/showa_kinen_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "11-28"),
    )
)

HDR_DAY_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
HDR_NIGHT_GRADE = "eq=contrast=1.08:brightness=0.01:gamma=1.06:saturation=1.08"

REEL_CLIPS = [
    # ===== Hook (0.00–3.80s)：黃金銀杏隧道 =====
    clip("IMG_0018.mov", 4.50, 3.80, hdr=True, zoom=True, mute=True, exposure=HDR_DAY_GRADE),
    # ===== Act 1：日間金秋（昭和紀念公園・和傘與風鈴迴廊・紅楓亭閣，防手震精修） =====
    clip(
        "IMG_0007.mov",
        17.50,
        3.40,
        hdr=True,
        trans="none",
        stabilize=True,
        mute=True,
        exposure=HDR_DAY_GRADE,
        caption=("立川・昭和紀念公園  |  SHOWA KINEN PARK", 2.4),
    ),
    clip("IMG_0024.mov", 4.50, 3.60, hdr=True, trans="none", stabilize=True, mute=True, exposure=HDR_DAY_GRADE),
    clip(
        "IMG_0026.mov",
        4.80,
        3.80,
        hdr=True,
        trans="none",
        stabilize=True,
        mute=True,
        exposure=HDR_DAY_GRADE,
        caption=("和傘與風鈴迴廊  |  WIND CHIME TUNNEL", 2.4),
    ),
    clip("IMG_0031.mov", 9.50, 3.60, hdr=True, trans="none", stabilize=True, mute=True, exposure=HDR_DAY_GRADE),
    # ===== Act 2 (18.20s 節拍進場)：黃昏入夜・秋夜點燈（防手震＋俐落節奏） =====
    clip(
        "IMG_0050.mov",
        4.50,
        3.20,
        hdr=True,
        trans="none",
        stabilize=True,
        mute=True,
        exposure=HDR_NIGHT_GRADE,
        caption=("黃昏入夜 · 秋夜點燈  |  AUTUMN NIGHT WALK", 2.4),
    ),
    clip("IMG_0051.mov", 9.50, 3.00, hdr=True, trans="none", stabilize=True, mute=True, exposure=HDR_NIGHT_GRADE),
    clip(
        "IMG_0054.mov",
        8.50,
        3.40,
        hdr=True,
        trans="none",
        stabilize=True,
        mute=True,
        exposure=HDR_NIGHT_GRADE,
        caption=("光影錦鯉 · 夜間投影  |  LIGHT PROJECTION", 2.4),
    ),
    clip(
        "IMG_0056.mov",
        7.50,
        3.60,
        hdr=True,
        trans="none",
        stabilize=True,
        mute=True,
        exposure=HDR_NIGHT_GRADE,
        caption=("銀杏夜燈 · 金秋迴廊  |  NIGHT GINKGO AVENUE", 2.4),
    ),
    # ===== Closing：銀杏夜燈樹冠收束（平順淡出） =====
    clip("IMG_0057.mov", 9.50, 5.40, hdr=True, trans="none", zoom=True, mute=True, exposure=HDR_NIGHT_GRADE),
]

SHOWA_BGM = "audiojungle-19769325-the-beauty-of-asia/The_Beauty_Of_Asia_by_Serg_Maru_short.wav"

PROJECT = ThemeProject(
    theme_id="showa_kinen_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="昭和紀念公園 · 金秋日與夜",
    title_sub="SHOWA KINEN PARK  |  TACHIKAWA, TOKYO",
    outro_text="SHOWA KINEN PARK TOKYO  ·  NOV 2024",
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
    fade_out_sec=3.80,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 東京昭和紀念公園・銀杏與秋夜點燈 9:16 Reels (約37秒)",
            output_stem="2024_東京昭和紀念公園_銀杏與秋夜點燈_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[SHOWA_BGM],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=4.20,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_昭和紀念公園_黃金銀杏隧道.jpg",
            src_file="IMG_0018.mov",
            timestamp=6.0,
            hdr=True,
            badge="SHOWA KINEN PARK  ·  金秋東京",
            main_title="昭和紀念公園",
            sub_title="黃金銀杏隧道 × 秋夜點燈雙重魅力",
            en_footer="SHOWA KINEN PARK  |  NOV 2024",
            accent_rgba=(255, 215, 105, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_昭和紀念公園_秋夜風鈴點燈.jpg",
            src_file="IMG_0051.mov",
            timestamp=11.0,
            hdr=True,
            badge="AUTUMN NIGHT WALK  ·  期間限定",
            main_title="秋夜風鈴點燈",
            sub_title="昭和紀念公園 · 日景和傘到夜燈銀杏",
            en_footer="TACHIKAWA TOKYO  |  NOV 2024",
            accent_rgba=(255, 190, 115, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
