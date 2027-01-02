#!/usr/bin/env python3
"""
主題專案檔：2024 東京 · 美食巡禮 9:16 Reels (projects/tokyo_autumn_food_2024_reel.py)
嚴選 2024-11-28 ～ 12-07 橫跨 10 天旅程的 13 支原生直式 9:16 4K HDR（iPhone BT.2020 HLG）美食實拍，
多數以電動旋轉盤拍攝具商業廣告級質感：和牛厚切燒肉、暖胃沸騰鍋物、炸牛排本村、
根室花丸迴轉壽司（炙燒鮭魚／大腹／牡丹蝦／鮭魚卵）、巨無霸草莓聖代、HARBS 水果千層、
白鬍子泡芙工房龍貓泡芙與 SNOWS / ECHIRE 東京伴手禮。

已套用預覽審片修正：
  1. 移除失焦／動態模糊的炸牛排石板鏡頭 (12-05/IMG_2863.MOV)，將銳利度極高的炸牛排擺盤 (IMG_2859.mov) 延至 3.0s 並直切根室花丸壽司。
  2. 針對所有旋轉盤鏡頭（壽司 4 鏡、兩款草莓聖代、龍貓泡芙、伴手禮 2 鏡）套用 base_scale=1.22–1.38 + crop_up=True，完整裁除黑色底座與紅燈同時保留頂部主體。
  3. 統一全片敘事為「東京 · 美食巡禮」（移除秋日／冬日混用），並提高字卡底框不透明度（caption_bg_alpha=242）強化鍋物段落辨識度。

色域鐵律：
  - 全部 13 支素材皆為 iPhone .MOV / .mov BT.2020 HLG HDR → hdr=True
音訊原則：
  - 餐廳環境吵雜且與俏皮撥弦配樂衝突，全片設 mute=True 與 ambient_volume="0.00"
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏"),
    )
)

# 暖調食慾增幅微調（讓和牛焦香、鮭魚卵光澤與草莓紅潤通透）
FOOD_GRILL_GRADE = "eq=contrast=1.06:brightness=0.005:saturation=1.10"
FOOD_FRESH_GRADE = "eq=contrast=1.05:brightness=0.005:saturation=1.08"

REEL_CLIPS = [
    # ===== Hook (0.00–3.20s)：和牛厚切燒肉烈火滋滋 =====
    clip("11-30/IMG_1982.MOV", 2.20, 3.20, hdr=True, zoom=True, mute=True, exposure=FOOD_GRILL_GRADE),

    # ===== Act 1：熱食主餐（暖胃鍋物 ＋ 炸牛排本村） =====
    clip("11-29/IMG_1767.MOV", 2.00, 2.60, hdr=True, trans="none", mute=True, exposure=FOOD_GRILL_GRADE,
         caption=("暖胃鍋物 · 沸騰香氣  |  JAPANESE HOTPOT", 2.3)),
    clip("12-05/IMG_2859.mov", 6.00, 3.00, hdr=True, trans="none", mute=True, exposure=FOOD_GRILL_GRADE,
         caption=("炸牛排本村 · 外酥內嫩  |  GYUKATSU MOTOMURA", 2.5)),

    # ===== Act 2：根室花丸 · 迴轉壽司巡禮（放大並上移裁除黑色旋轉盤底座與紅燈） =====
    clip("12-03/IMG_2498.MOV", 6.00, 2.80, hdr=True, trans="none", mute=True,
         base_scale=1.22, crop_up=True, exposure=FOOD_FRESH_GRADE,
         caption=("根室花丸 · 迴轉壽司巡禮  |  NEMURO HANAMARU", 2.5)),
    clip("12-03/IMG_2533.MOV", 1.50, 2.60, hdr=True, trans="none", mute=True,
         base_scale=1.36, crop_up=True, exposure=FOOD_FRESH_GRADE),
    clip("12-03/IMG_2535.MOV", 2.50, 2.40, hdr=True, trans="none", mute=True,
         base_scale=1.35, crop_up=True, exposure=FOOD_FRESH_GRADE),
    clip("12-03/IMG_2538.MOV", 3.20, 2.60, hdr=True, trans="none", mute=True,
         base_scale=1.32, crop_up=True, exposure=FOOD_FRESH_GRADE),

    # ===== Act 3：人氣甜點（草莓聖代 ＋ HARBS 水果千層 ＋ 龍貓泡芙） =====
    clip("11-28/IMG_0040.mov", 1.00, 3.00, hdr=True, trans="none", mute=True,
         base_scale=1.35, crop_up=True, exposure=FOOD_FRESH_GRADE,
         caption=("人氣甜點 · 草莓聖代與千層  |  TOKYO SWEETS", 2.6)),
    clip("12-01/IMG_2063.MOV", 3.50, 3.00, hdr=True, trans="none", mute=True, exposure=FOOD_FRESH_GRADE),
    clip("12-03/IMG_2604.MOV", 2.20, 2.60, hdr=True, trans="none", mute=True,
         base_scale=1.38, crop_up=True, exposure=FOOD_FRESH_GRADE),
    clip("12-04/IMG_2691.MOV", 4.50, 3.60, hdr=True, trans="none", mute=True,
         base_scale=1.32, crop_up=True, exposure=FOOD_FRESH_GRADE,
         caption=("白鬍子泡芙工房 · 龍貓泡芙  |  TOTORO CREAM PUFF", 2.8)),

    # ===== Act 4：SNOWS ＆ ECHIRE 東京伴手禮收尾 =====
    clip("12-07/IMG_2922.MOV", 2.00, 2.80, hdr=True, trans="none", mute=True,
         base_scale=1.24, crop_up=True, exposure=FOOD_FRESH_GRADE,
         caption=("SNOWS ＆ ECHIRE · 東京伴手禮  |  TOKYO SOUVENIRS", 2.5)),
    clip("12-07/IMG_2923.MOV", 7.00, 4.60, hdr=True, trans="none", zoom=True, mute=True,
         base_scale=1.22, crop_up=True, exposure=FOOD_FRESH_GRADE),
]

FOOD_BGM = "Positive Playful Classic/Extra_Short.wav"

PROJECT = ThemeProject(
    theme_id="tokyo_autumn_food_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="東京 · 美食巡禮",
    title_sub="TOKYO FOOD TOUR  |  2024",
    outro_text="TOKYO FOOD TOUR  ·  NOV - DEC 2024",
    fade_in_sec=0.25,
    intro_dim_alpha=0.34,
    title_scrim_alpha=0.38,
    intro_dim_fade_out_start=2.30,
    intro_dim_fade_out_sec=0.70,
    title_fade_out_start=2.50,
    title_fade_out_sec=0.65,
    caption_x_ratio=0.05,
    caption_y_ratio=0.655,
    caption_font_scale=1.18,
    caption_bg_alpha=242,
    outro_dur_sec=2.60,
    outro_fade_out_sec=0.80,
    fade_out_sec=3.20,
    auto_contrast=False,
    color_grade="eq=contrast=1.05:saturation=1.08,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.005",
    thumb_color_grade="eq=contrast=1.08:saturation=1.12,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.005",
    editions={
        "short": EditionSpec(
            name="2024 東京美食巡禮 9:16 Reels (約39秒)",
            output_stem="2024_東京秋日_美食巡禮_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[FOOD_BGM],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=2.80,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_東京秋日美食_龍貓泡芙與草莓聖代.jpg",
            src_file="12-04/IMG_2691.MOV",
            timestamp=6.0,
            hdr=True,
            badge="TOKYO FOOD TOUR  ·  2024",
            main_title="東京美食巡禮",
            sub_title="龍貓泡芙 × 根室花丸 × 炸牛排",
            en_footer="TOKYO SWEETS & EATS  |  2024",
            accent_rgba=(255, 195, 120, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_東京秋日美食_和牛燒肉與迴轉壽司.jpg",
            src_file="11-30/IMG_1982.MOV",
            timestamp=3.5,
            hdr=True,
            badge="TOKYO GOURMET  ·  旋轉盤實拍",
            main_title="東京必吃美食",
            sub_title="和牛燒肉 × 迴轉壽司 × 草莓聖代",
            en_footer="WAGYU & SUSHI TOUR  |  2024",
            accent_rgba=(255, 155, 115, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
