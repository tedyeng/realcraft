#!/usr/bin/env python3
"""
主題專案檔：2024 東京小石川後樂園・江戶庭園秋楓 9:16 Reels (projects/koishikawa_korakuen_2024_reel.py)
全數選用 12-03 小石川後樂園原生直式 9:16 4K iPhone HDR（BT.2020 HLG）素材，
以大泉水池畔鏡面紅葉倒影開場，接續江戶古垣銀杏步道、紅楓迎賓拱道、金杏落葉石徑、
大泉水紅楓池影、晴空金綠林冠、朱紅木橋與池畔茅亭石徑，最後停格於逆光火紅楓葉樹冠收束。

已套用預覽審片精修：
  1. 移除含道路標線的 IMG_2555 天橋鏡頭，改以對稱乾淨的 IMG_2561 古垣銀杏步道開場推進。
  2. IMG_2563 起點由 13.0s 改至 2.0s，避開中央立式入場告示牌；IMG_2574 由 18.0s 改至 21.0s，避開左下角人頭。
  3. IMG_2591 起點由 24.0s 改至 26.5s，避開遮擋起幅的暗色樹幹並俐落收於 3.6s 朱紅木橋視角。
  4. 全面校正小標與封面文案以精準對應實際畫面（IMG_2588「林冠染金 · 晴空枝影」、IMG_2592「池畔茅亭 · 晚秋楓色」）。

配樂：romantic-2025-01-16-01-05-12-utc/Romantic.wav（127.4s，純鋼琴獨奏，約 41s 處收束溫暖樂句）
全片 10 鏡（刻意略過重複角度 IMG_2584、IMG_2589 與天橋 IMG_2555），約 41.1 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/koishikawa_korakuen_2024_reel.py --preflight
  .venv/bin/python projects/koishikawa_korakuen_2024_reel.py --edition short --preview --review --sync-doc
  .venv/bin/python projects/koishikawa_korakuen_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-03"),
    )
)

# 開場 Hook 微提陰影與暖調，凸顯水面鏡面紅楓層次
HDR_HOOK_GRADE = (
    "eq=contrast=1.04:brightness=0.005:gamma=1.02:saturation=1.08,"
    "curves=all='0/0.01 0.25/0.27 0.5/0.51 0.85/0.83 1/0.96'"
)
# 庭園日間自然光景（保留水面與枝葉細節）
HDR_GARDEN_GRADE = (
    "eq=contrast=1.05:brightness=-0.015:saturation=1.08,"
    "curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
)
# 紅楓拱道、池畔與逆光紅葉強化
HDR_MAPLE_GRADE = (
    "eq=contrast=1.06:brightness=-0.015:saturation=1.10,"
    "curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
)

REEL_CLIPS = [
    # ===== Hook (0.00–3.60s)：大泉水鏡面紅楓倒影 =====
    clip(
        "IMG_2582.MOV",
        2.50,
        3.60,
        hdr=True,
        zoom=True,
        mute=True,
        exposure=HDR_HOOK_GRADE,
    ),
    # ===== Act 1：江戶古垣銀杏與入園紅楓 =====
    clip(
        "IMG_2561.MOV",
        3.50,
        3.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GARDEN_GRADE,
        caption=("江戶古垣 · 銀杏漫步  |  KOISHIKAWA KORAKUEN", 2.5),
    ),
    clip(
        "IMG_2563.MOV",
        2.00,
        3.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_MAPLE_GRADE,
    ),
    clip(
        "IMG_2569.MOV",
        15.00,
        2.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GARDEN_GRADE,
    ),
    # ===== Act 2：大泉水畔・紅楓倒影 =====
    clip(
        "IMG_2575.MOV",
        2.50,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_MAPLE_GRADE,
        caption=("大泉水畔 · 紅楓倒影  |  DAISENSUI POND", 2.4),
    ),
    clip(
        "IMG_2574.MOV",
        21.00,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_MAPLE_GRADE,
    ),
    # ===== Act 3：林冠金暉・池畔茅亭（已移除受樹幹遮擋的 IMG_2591 朱紅橋鏡頭） =====
    clip(
        "IMG_2588.MOV",
        1.50,
        3.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GARDEN_GRADE,
        caption=("林冠金暉 · 晴空枝影  |  GOLDEN CANOPY", 2.5),
    ),
    clip(
        "IMG_2592.MOV",
        2.50,
        4.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_MAPLE_GRADE,
        caption=("池畔茅亭 · 晚秋楓色  |  LAKESIDE PAVILION", 2.6),
    ),
    # ===== Closing：逆光紅楓樹冠收束 =====
    clip(
        "IMG_2593.MOV",
        30.00,
        5.20,
        hdr=True,
        trans="none",
        zoom=True,
        mute=True,
        exposure=HDR_MAPLE_GRADE,
    ),
]

KOISHIKAWA_BGM = "romantic-2025-01-16-01-05-12-utc/Romantic.wav"

PROJECT = ThemeProject(
    theme_id="koishikawa_korakuen_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="小石川後樂園 · 秋楓",
    title_sub="KOISHIKAWA KORAKUEN  |  EDO AUTUMN GARDEN",
    outro_text="KOISHIKAWA KORAKUEN TOKYO  ·  DEC 2024",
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
    caption_bg_alpha=232,
    outro_dur_sec=2.10,
    outro_fade_out_sec=0.55,
    fade_out_sec=2.40,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 東京小石川後樂園・江戶庭園秋楓 9:16 Reels (約31秒)",
            output_stem="2024_東京小石川後樂園_江戶庭園秋楓_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[KOISHIKAWA_BGM],
            ambient_volume="0.00",
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=2.80,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_小石川後樂園_楓紅池影.jpg",
            src_file="IMG_2582.MOV",
            timestamp=4.0,
            hdr=True,
            badge="EDO AUTUMN GARDEN  ·  東京秘境",
            main_title="小石川後樂園",
            sub_title="大泉水楓紅倒影 × 江戶迴遊庭園",
            en_footer="KOISHIKAWA KORAKUEN  |  DEC 2024",
            accent_rgba=(255, 190, 110, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_小石川後樂園_茅亭紅楓.jpg",
            src_file="IMG_2592.MOV",
            timestamp=4.0,
            hdr=True,
            badge="TOKYO MAPLE WALK  ·  深秋限定",
            main_title="江戶庭園秋楓",
            sub_title="池畔茅亭石徑與滿園火紅楓影",
            en_footer="KOISHIKAWA KORAKUEN  |  DEC 2024",
            accent_rgba=(255, 165, 105, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
