#!/usr/bin/env python3
"""
主題專案檔：2024 皇居乾通り秋季公開 × 日比谷公園 9:16 Reels (projects/imperial_inui_2024_reel.py)
全數選用 11-30 皇居乾通り與日比谷公園原生直式 9:16 4K 30fps iPhone HDR（BT.2020 HLG）素材，
從紅楓掩映的富士見櫓開場，穿過乾門走入金黃銀杏大道與護城河倒影，
最後收束於日比谷公園百年大銀杏與大噴水池晴空明信片景緻。

已套用最終精修：
  1. 確認保留純配樂 Love Story (Version 3).wav（無英文旁白）並維持富士見櫓紅楓開場。
  2. 強化開場暗層（intro_dim_alpha=0.38、title_scrim_alpha=0.48）提升細碎紅楓背景上白字可讀性。
  3. 提升字卡底條不透明度（caption_bg_alpha=232）並微縮 IMG_1898 字卡時長至 2.2s 讓淡出更俐落。
  4. 微調 IMG_1874（20.90s）與 IMG_1890（13.00s）起點，清淨開頭左下邊角；尾段噴泉環境音收束至 0.08。

配樂：audiojungle-19872094-love-story/Love Story (Version 3).wav（53.1s，自然尾音 51.5s，未使用過）
全片 14 鏡，約 50.6 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/imperial_inui_2024_reel.py --preflight
  .venv/bin/python projects/imperial_inui_2024_reel.py --edition short --preview --review
  .venv/bin/python projects/imperial_inui_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "11-30"),
    )
)

# 開場 Hook 微提陰影與暖調，突出紅楓與白牆富士見櫓對比
HDR_HOOK_GRADE = (
    "eq=contrast=1.04:brightness=0.005:gamma=1.02:saturation=1.08,"
    "curves=all='0/0.01 0.25/0.27 0.5/0.51 0.85/0.83 1/0.96'"
)
# 日間晴空銀杏／古垣微修（保留藍天層次與銀杏葉通透金黃）
HDR_DAY_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
# 紅楓特寫與逆光紅葉強化
HDR_MAPLE_GRADE = "eq=contrast=1.06:brightness=-0.015:saturation=1.10,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"

REEL_CLIPS = [
    # ===== Hook (0.00–4.00s)：紅楓掩映富士見櫓 =====
    clip(
        "IMG_1864.MOV",
        4.20,
        4.00,
        hdr=True,
        zoom=True,
        mute=True,
        exposure=HDR_HOOK_GRADE,
    ),
    # ===== Act 1：皇居乾通り · 秋季一般公開 =====
    clip(
        "IMG_1867.MOV",
        5.20,
        3.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
        caption=("皇居乾通り · 秋季一般公開  |  IMPERIAL PALACE", 2.5),
    ),
    clip(
        "IMG_1871.MOV",
        5.20,
        2.90,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_1874.MOV",
        20.90,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_MAPLE_GRADE,
    ),
    clip(
        "IMG_1879.MOV",
        15.40,
        3.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    # ===== Act 2：皇居周邊 · 紅葉與金杏 =====
    clip(
        "IMG_1898.MOV",
        1.80,
        3.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_MAPLE_GRADE,
        caption=("紅葉與金杏 · 皇居周邊  |  AUTUMN FOLIAGE", 2.2),
    ),
    clip(
        "IMG_1890.MOV",
        13.00,
        3.90,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_1921.MOV",
        1.50,
        3.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_1902.MOV",
        16.00,
        3.50,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_1883.MOV",
        18.50,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    # ===== Act 3：日比谷公園 · 百年大銀杏與大噴水池 =====
    clip(
        "IMG_1926.MOV",
        1.50,
        3.70,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
        caption=("日比谷公園 · 百年大銀杏  |  HIBIYA PARK", 2.5),
    ),
    clip(
        "IMG_1934.MOV",
        2.50,
        3.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_1939.MOV",
        23.50,
        3.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DAY_GRADE,
    ),
    clip(
        "IMG_1942.MOV",
        0.50,
        5.80,
        hdr=True,
        trans="none",
        zoom=True,
        ambient=0.08,
        duck_bgm=False,
        exposure=HDR_DAY_GRADE,
    ),
]

INUI_BGM = "audiojungle-19872094-love-story/Love Story (Version 3).wav"

PROJECT = ThemeProject(
    theme_id="imperial_inui_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="皇居乾通り · 金秋紅葉",
    title_sub="IMPERIAL PALACE INUI-DORI  |  HIBIYA PARK",
    outro_text="IMPERIAL PALACE & HIBIYA PARK  ·  NOV 2024",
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
    outro_dur_sec=2.50,
    outro_fade_out_sec=0.75,
    fade_out_sec=3.20,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 皇居乾通り秋季公開 × 日比谷公園 9:16 Reels (約51秒)",
            output_stem="2024_皇居乾通り_日比谷公園_秋楓銀杏_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[INUI_BGM],
            ambient_volume="0.16",
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=3.20,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_皇居乾通り_富士見櫓紅葉.jpg",
            src_file="IMG_1864.MOV",
            timestamp=6.3,
            hdr=True,
            badge="IMPERIAL PALACE TOKYO  ·  期間限定",
            main_title="皇居乾通り",
            sub_title="秋季一般公開 × 日比谷百年銀杏",
            en_footer="INUI-DORI & HIBIYA PARK  |  NOV 2024",
            accent_rgba=(255, 196, 118, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_日比谷公園_大噴水金黃銀杏.jpg",
            src_file="IMG_1942.MOV",
            timestamp=2.6,
            hdr=True,
            badge="TOKYO AUTUMN WALK  ·  金秋秘境",
            main_title="皇居 × 日比谷",
            sub_title="紅楓古垣走到百年大銀杏噴水池",
            en_footer="IMPERIAL PALACE & HIBIYA  |  NOV 2024",
            accent_rgba=(255, 218, 102, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
