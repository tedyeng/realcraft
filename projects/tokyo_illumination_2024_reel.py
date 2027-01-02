#!/usr/bin/env python3
"""
主題專案檔：2024 東京冬季點燈・丸之內與麻布台聖誕夜景 9:16 Reels (projects/tokyo_illumination_2024_reel.py)
跨日嚴選 11-28 昭和紀念公園秋夜點燈、11-29 丸之內仲通香檳金點燈、12-04 麻布台之丘聖誕市集與藍調東京鐵塔，
混剪 7 段原生直式 9:16 iPhone 4K HDR 影片（hdr=True）與 4 張 Sony A7C II 33MP 直式夜拍照片（hdr=False，子像素 Ken Burns）。

已套用預覽審片修正：
  1. 已實聽確認 audiojungle-22743230-merry-christmas/Short Version 1.wav 為 100% 純器樂聖誕鐘琴管弦配樂（無任何英文對話／爭吵旁白），維持 mute=True 與 ambient_volume="0.00"。
  2. 精簡丸之內（微移入點並縮短至各 2.8s）、銀杏夜燈（9.5s, 2.8s）與麻布台之丘段落（DSC08541 2.6s / IMG_2730 3.0s / DSC08580 2.4s / DSC08612 4.8s），全片收斂至約 33.6s，動線俐落不重複。
  3. 提高字卡底框不透明度至 caption_bg_alpha=240，維持統一安全線 caption_x_ratio=0.05、caption_y_ratio=0.655、caption_font_scale=1.16。
  4. 放緩片尾結尾字卡停留與淡出（outro_dur_sec=3.00、outro_fade_out_sec=1.00、fade_out_sec=3.40、bgm_fade_out_sec=3.60）。

配樂：audiojungle-22743230-merry-christmas/Short Version 1.wav（39.7s，自然尾音 37.5s，溫馨閃耀管弦聖誕風）
全片 11 鏡，約 33.6 秒，9:16 直式滿版，靜音去除街道雜音。

執行方式：
  .venv/bin/python projects/tokyo_illumination_2024_reel.py --preflight
  .venv/bin/python projects/tokyo_illumination_2024_reel.py --edition short --preview --review --sync-doc
  .venv/bin/python projects/tokyo_illumination_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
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
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "東京賞銀杏"),
    )
)

HDR_NIGHT_GRADE = "eq=contrast=1.08:brightness=0.01:gamma=1.05:saturation=1.08"
PHOTO_NIGHT_GRADE = "eq=contrast=1.06:brightness=0.005:saturation=1.06"

REEL_CLIPS = [
    # ===== Hook (0.00–3.60s)：藍調東京鐵塔 =====
    clip(str(PHOTO_DIR / "12-04/jpeg/DSC08530.jpg"), 0.0, 3.60, hdr=False, zoom=True, mute=True, exposure=PHOTO_NIGHT_GRADE),
    # ===== Act 1：丸之內仲通・香檳金點燈（微修入點與精簡秒數） =====
    clip(
        "11-29/IMG_1727.MOV",
        14.00,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NIGHT_GRADE,
        caption=("丸之內仲通 · 香檳金點燈  |  MARUNOUCHI", 2.4),
    ),
    clip("11-29/IMG_1736.MOV", 10.50, 2.80, hdr=True, trans="none", mute=True, exposure=HDR_NIGHT_GRADE),
    clip("11-29/IMG_1747.MOV", 21.50, 2.80, hdr=True, trans="none", mute=True, exposure=HDR_NIGHT_GRADE),
    # ===== Act 2：昭和紀念公園・秋夜點燈 =====
    clip(
        "11-28/IMG_0051.mov",
        9.50,
        3.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NIGHT_GRADE,
        caption=("昭和紀念公園 · 秋夜點燈  |  SHOWA KINEN NIGHT", 2.4),
    ),
    clip("11-28/IMG_0056.mov", 9.50, 2.80, hdr=True, trans="none", mute=True, exposure=HDR_NIGHT_GRADE),
    # ===== Act 3：麻布台之丘・聖誕市集（精簡重複仰拍與廣場視角） =====
    clip(
        "12-04/IMG_2729.MOV",
        26.00,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NIGHT_GRADE,
        caption=("麻布台之丘 · 聖誕市集  |  AZABUDAI HILLS", 2.4),
    ),
    clip(str(PHOTO_DIR / "12-04/jpeg/DSC08541.jpg"), 0.0, 2.60, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_NIGHT_GRADE),
    clip("12-04/IMG_2730.MOV", 18.00, 3.00, hdr=True, trans="none", mute=True, exposure=HDR_NIGHT_GRADE),
    clip(str(PHOTO_DIR / "12-04/jpeg/DSC08580.jpg"), 0.0, 2.40, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_NIGHT_GRADE),
    # ===== Closing：麻布台聖誕拱門與東京鐵塔收束（放緩淡出） =====
    clip(str(PHOTO_DIR / "12-04/jpeg/DSC08612.jpg"), 0.0, 4.80, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_NIGHT_GRADE),
]

ILLUM_BGM = "audiojungle-22743230-merry-christmas/Short Version 1.wav"

PROJECT = ThemeProject(
    theme_id="tokyo_illumination_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="東京冬夜 · 聖誕點燈",
    title_sub="TOKYO WINTER ILLUMINATION  |  2024",
    outro_text="TOKYO WINTER NIGHTS  ·  NOV - DEC 2024",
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
    caption_bg_alpha=240,
    outro_dur_sec=3.00,
    outro_fade_out_sec=1.00,
    fade_out_sec=3.40,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 東京冬季點燈・丸之內與麻布台聖誕夜景 9:16 Reels (約34秒)",
            output_stem="2024_東京冬季點燈_丸之內與麻布台聖誕夜景_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[ILLUM_BGM],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=3.60,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_東京冬夜點燈_藍調東京鐵塔.jpg",
            src_file=str(PHOTO_DIR / "12-04/jpeg/DSC08530.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="TOKYO WINTER NIGHTS  ·  2024",
            main_title="東京冬夜點燈",
            sub_title="藍調東京鐵塔 × 丸之內香檳金大道",
            en_footer="TOKYO ILLUMINATION  |  DEC 2024",
            accent_rgba=(255, 206, 120, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_東京冬夜點燈_麻布台聖誕市集.jpg",
            src_file=str(PHOTO_DIR / "12-04/jpeg/DSC08612.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="CHRISTMAS MARKET  ·  期間限定",
            main_title="麻布台聖誕夜景",
            sub_title="金色拱門市集與東京冬季點燈巡禮",
            en_footer="AZABUDAI HILLS  |  DEC 2024",
            accent_rgba=(255, 215, 130, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
