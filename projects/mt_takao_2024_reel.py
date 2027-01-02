#!/usr/bin/env python3
"""
主題專案檔：2024 高尾山 · 紅葉登山一日旅 9:16 Reels (projects/mt_takao_2024_reel.py)
全數選用 12-02 高尾山原生直式 9:16 4K 60fps iPhone HDR（BT.2020 HLG）素材，
完整呈現清滝駅登山口、雙人吊椅纜車（含真實歡樂對話與字幕）、藥王院紅楓古剎、
登頂 599.15m 慶祝時刻、四號路みやま橋吊橋下山與超陡登山纜車收尾。

已套用 7 項審片精修：
  1. 00:04–00:05 字卡改為「清滝駅 · 登山口 | KIYOTAKI STATION」，不再與開場主標重複。
  2. 00:08–00:12 吊椅自拍 IMG_2253.MOV 拉長涵蓋完整對話（0.70–4.10s），強化人聲並閃避配樂（ambient=1.95, duck_bgm=0.22），搭配雙語句對話字幕。
  3. 移除重複的第二段吊椅纜車（IMG_2258.MOV）。
  4. 00:27–00:29 登頂「599.15M」縮短至 2.60s 並加上 zoom=True 微幅推鏡，全片套用 caption_bg_alpha=220 高對比底框與陰影。
  5. 移除晃動較明顯的下石梯樹林橫搖 IMG_2330.MOV。
  6. IMG_2333.MOV 後移至 11.50s 並以 base_scale=1.12, crop_up=True, crop_left=True 裁除右下角白色雜物。
  7. 移除與森林氛圍不搭的人潮柏油路 IMG_2347.MOV。

配樂：audiojungle-21758505-happy/File B (Short).wav
（55.9s，自然尾音 53.5s，BPM≈115.4，後半能量差 +1.6dB，未使用過）
全片 14 鏡，精準 44.0 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/mt_takao_2024_reel.py --preflight
  .venv/bin/python projects/mt_takao_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-02"),
    )
)

# 晴空山林秋葉微修（維持藍天層次與紅楓、金黃銀杏自然飽和度，避免天空過曝）
HDR_AUTUMN_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
# 林蔭步道暗部微提（避免樹影過暗失去細節）
HDR_FOREST_GRADE = "eq=contrast=1.04:brightness=0.005:saturation=1.07"
# 纜車逆光微修
HDR_CABLE_GRADE = "eq=contrast=1.06:brightness=-0.01:saturation=1.08"
# 雙人吊椅自拍（壓回高光泛白並暖調對齊主鏡頭）
HDR_SELFIE_GRADE = "eq=contrast=1.06:brightness=-0.045:gamma=0.90:saturation=1.08,colorbalance=rs=0.02:gs=0.005:bs=-0.02"

REEL_CLIPS = [
    # ===== Hook (0.00–3.60s)：超陡登山纜車穿越紅葉隧道 =====
    clip(
        "IMG_2372.MOV",
        2.50,
        3.60,
        hdr=True,
        zoom=True,
        mute=True,
        exposure=HDR_CABLE_GRADE,
    ),
    # ===== Act 1：清滝駅登山口 ＆ 雙人吊椅纜車上山 =====
    clip(
        "IMG_2248.MOV",
        49.50,
        2.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_AUTUMN_GRADE,
        caption=("清滝駅 · 登山口  |  KIYOTAKI STATION", 2.4),
    ),
    clip(
        "IMG_2252.MOV",
        7.20,
        2.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_AUTUMN_GRADE,
    ),
    clip(
        "IMG_2253.MOV",
        0.70,
        3.40,
        hdr=True,
        trans="none",
        ambient=1.95,
        duck_bgm=0.22,
        exposure=HDR_SELFIE_GRADE,
    ),
    # ===== Act 2：金黃參道 ＆ 藥王院紅葉古剎 =====
    clip(
        "IMG_2273.MOV",
        13.50,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_AUTUMN_GRADE,
    ),
    clip(
        "IMG_2275.MOV",
        1.20,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_AUTUMN_GRADE,
    ),
    clip(
        "IMG_2280.MOV",
        15.50,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_FOREST_GRADE,
    ),
    clip(
        "IMG_2282.MOV",
        28.00,
        3.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_AUTUMN_GRADE,
        caption=("高尾山藥王院 · 紅葉古剎  |  YAKUOIN TEMPLE", 2.5),
    ),
    clip(
        "IMG_2295.MOV",
        1.50,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_AUTUMN_GRADE,
    ),
    # ===== Act 3：登頂 599.15m 慶祝時刻 =====
    clip(
        "IMG_2328.MOV",
        2.60,
        2.60,
        hdr=True,
        trans="none",
        zoom=True,
        ambient=0.18,
        duck_bgm=False,
        exposure=HDR_AUTUMN_GRADE,
        caption=("登頂高尾山 · 599.15M  |  SUMMIT", 2.3),
    ),
    # ===== Act 4：四號路森林步道 ＆ みやま橋吊橋 =====
    clip(
        "IMG_2333.MOV",
        11.50,
        3.00,
        hdr=True,
        trans="none",
        base_scale=1.12,
        crop_up=True,
        crop_left=True,
        mute=True,
        exposure=HDR_FOREST_GRADE,
    ),
    clip(
        "IMG_2336.MOV",
        39.50,
        3.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_FOREST_GRADE,
        caption=("四號路 · みやま橋  |  MIYAMA BRIDGE", 2.5),
    ),
    clip(
        "IMG_2343.MOV",
        11.50,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_FOREST_GRADE,
    ),
    # ===== Act 5：超陡纜車軌道緩緩下山收尾 =====
    clip(
        "IMG_2358.mov",
        42.00,
        4.80,
        hdr=True,
        trans="none",
        zoom=True,
        ambient=0.14,
        duck_bgm=False,
        exposure=HDR_CABLE_GRADE,
    ),
]

TAKAO_BGM = "audiojungle-21758505-happy/File B (Short).wav"

PROJECT = ThemeProject(
    theme_id="mt_takao_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="高尾山 · 紅葉登山",
    title_sub="MT. TAKAO  |  TOKYO AUTUMN HIKE",
    outro_text="MT. TAKAO, TOKYO  ·  DEC 2024",
    fade_in_sec=0.25,
    intro_dim_alpha=0.32,
    title_scrim_alpha=0.35,
    intro_dim_fade_out_start=2.30,
    intro_dim_fade_out_sec=0.70,
    title_fade_out_start=2.45,
    title_fade_out_sec=0.65,
    caption_x_ratio=0.05,
    caption_y_ratio=0.655,
    caption_font_scale=1.18,
    caption_bg_alpha=220,
    outro_dur_sec=2.60,
    outro_fade_out_sec=0.80,
    fade_out_sec=3.30,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 高尾山紅葉登山一日旅 9:16 Reels (約44秒)",
            output_stem="2024_高尾山_紅葉登山一日旅_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[TAKAO_BGM],
            ambient_volume="0.16",
            bgm_duck_ratio=0.22,
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=4.00,
            bgm_fade_out_curve="tri",
            subtitles=[
                ("坐纜車！後面是哥哥～", 9.00, 2.05),
                ("嗚呼～哈哈哈", 11.15, 1.00),
            ],
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_高尾山_超陡紅葉纜車.jpg",
            src_file="IMG_2372.MOV",
            timestamp=3.5,
            hdr=True,
            badge="TOKYO AUTUMN HIKE  ·  高尾山",
            main_title="高尾山紅葉登山",
            sub_title="超陡紅葉纜車 × 599M 登頂",
            en_footer="MT. TAKAO, TOKYO  |  DEC 2024",
            accent_rgba=(255, 165, 110, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_高尾山_藥王院紅楓古剎.jpg",
            src_file="IMG_2282.MOV",
            timestamp=29.5,
            hdr=True,
            badge="YAKUOIN TEMPLE  ·  東京近郊",
            main_title="高尾山・藥王院",
            sub_title="深秋滿山紅楓與森林吊橋",
            en_footer="MT. TAKAO, TOKYO  |  DEC 2024",
            accent_rgba=(255, 145, 105, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
