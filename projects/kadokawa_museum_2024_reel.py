#!/usr/bin/env python3
"""
主題專案檔：2024 所澤角川武藏野博物館・巨石建築與書架劇場 9:16 Reels (projects/kadokawa_museum_2024_reel.py)
嚴選 12-05 所澤櫻花城原生直式 9:16 素材混剪：
  - 3 段 iPhone 4K HDR 外觀實拍（hdr=True）
  - 2 段 Sony A7C II 4K 直式本棚劇場光影投影秀（C0015.MP4，Rec.709 SDR → hdr=False，加明亮拉暗曲線）
  - 6 張 Sony A7C II 33MP 直式建築／閱讀／投影特寫照片（hdr=False，子像素 Ken Burns）

已套用預覽審片修正：
  1. 已實聽確認 Short Version 1.wav 為 100% 純新古典鋼琴＋弦樂配樂（無任何英文旁白），維持 mute=True 與 ambient_volume="0.00" 消除館內 PA 噪音。
  2. 精簡前段外景（00:00–00:11 → 00:00–00:08.6）讓「本棚劇場」更快進場；精簡中段光雕投影秀至約 7.6s（C0015 兩段各 2.8s＋DSC08928 2.0s），節奏俐落不重複。
  3. 統一用語為「本棚劇場 · 光影投影秀」；所有中段小標皆鎖定統一基準線 caption_x_ratio=0.05、caption_y_ratio=0.655、caption_font_scale=1.16。
  4. 片尾 DSC09307.jpg 維持 base_scale=1.08 + crop_right=True 避開左下陰影，並收斂至 4.2s 與更俐落淡出（outro_dur_sec=2.20, fade_out_sec=2.60, bgm_fade_out_sec=3.20）。

配樂：audiojungle-19404717-classical/Short Version 1.wav（93.8s，新古典鋼琴＋弦樂）
全片 11 鏡，約 32.4 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/kadokawa_museum_2024_reel.py --preflight
  .venv/bin/python projects/kadokawa_museum_2024_reel.py --edition short --preview --review --sync-doc
  .venv/bin/python projects/kadokawa_museum_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-05"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "東京賞銀杏" / "12-05" / "jpeg"),
    )
)

HDR_EXT_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.06,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"
PHOTO_EXT_GRADE = "eq=contrast=1.06:brightness=-0.01:saturation=1.06"
PHOTO_INT_GRADE = "eq=contrast=1.05:brightness=0.01:saturation=1.05"
SONY_MUSEUM_GRADE = "eq=contrast=1.06:brightness=0.03:gamma=1.16:saturation=1.10"

REEL_CLIPS = [
    # ===== Hook (0.00–3.00s)：隈研吾花崗岩巨石建築 =====
    clip("IMG_2776.MOV", 71.00, 3.00, hdr=True, zoom=True, mute=True, exposure=HDR_EXT_GRADE),
    # ===== Act 1：巨石建築外觀與本棚劇場 (00:03.0–00:15.0) =====
    clip(
        "IMG_2779.MOV",
        46.00,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_EXT_GRADE,
        caption=("隈研吾 · 花崗岩巨石建築  |  KENGO KUMA", 2.4),
    ),
    clip("IMG_2848.MOV", 2.50, 2.60, hdr=True, trans="none", mute=True, exposure=HDR_EXT_GRADE),
    clip(
        str(PHOTO_DIR / "DSC08966.jpg"),
        0.0,
        3.20,
        hdr=False,
        trans="none",
        zoom=True,
        mute=True,
        exposure=PHOTO_INT_GRADE,
        caption=("本棚劇場 · 八公尺高書牆  |  BOOKSHELF THEATER", 2.4),
    ),
    clip(str(PHOTO_DIR / "DSC08820.jpg"), 0.0, 3.20, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_INT_GRADE),
    # ===== Act 2：本棚劇場・光影投影秀 (精簡至 7.6s) =====
    clip(
        "C0015.MP4",
        3.50,
        2.80,
        hdr=False,
        trans="none",
        mute=True,
        exposure=SONY_MUSEUM_GRADE,
        caption=("本棚劇場 · 光影投影秀  |  PROJECTION MAPPING", 2.4),
    ),
    clip(str(PHOTO_DIR / "DSC08928.jpg"), 0.0, 2.00, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_INT_GRADE),
    clip("C0015.MP4", 12.50, 2.80, hdr=False, trans="none", mute=True, exposure=SONY_MUSEUM_GRADE),
    clip(str(PHOTO_DIR / "DSC08998.jpg"), 0.0, 2.80, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_INT_GRADE),
    clip(str(PHOTO_DIR / "DSC09233.jpg"), 0.0, 2.80, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_INT_GRADE),
    # ===== Closing：藍天巨石建築收束（4.2s 俐落淡出） =====
    clip(str(PHOTO_DIR / "DSC09307.jpg"), 0.0, 4.20, hdr=False, trans="none", zoom=True, base_scale=1.08, crop_right=True, mute=True, exposure=PHOTO_EXT_GRADE),
]

KADOKAWA_BGM = "audiojungle-19404717-classical/Short Version 1.wav"

PROJECT = ThemeProject(
    theme_id="kadokawa_museum_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="角川武藏野博物館",
    title_sub="KADOKAWA CULTURE MUSEUM  |  KENGO KUMA",
    outro_text="KADOKAWA CULTURE MUSEUM  ·  DEC 2024",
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
    outro_dur_sec=2.20,
    outro_fade_out_sec=0.65,
    fade_out_sec=2.60,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.01:gs=0.005:bs=-0.005:rh=0.01:bh=-0.005",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.01:gs=0.005:bs=-0.005:rh=0.015:bh=-0.005",
    editions={
        "short": EditionSpec(
            name="2024 所澤角川武藏野博物館・巨石建築與書架劇場 9:16 Reels (約32秒)",
            output_stem="2024_所澤角川武藏野博物館_巨石建築與書架劇場_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[KADOKAWA_BGM],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=3.20,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_角川武藏野博物館_八公尺書架劇場.jpg",
            src_file=str(PHOTO_DIR / "DSC08966.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="KENGO KUMA  ·  所澤櫻花城",
            main_title="角川武藏野博物館",
            sub_title="八公尺高本棚劇場 × 光影投影秀",
            en_footer="KADOKAWA MUSEUM  |  DEC 2024",
            accent_rgba=(255, 200, 125, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_角川武藏野博物館_隈研吾巨石建築.jpg",
            src_file=str(PHOTO_DIR / "DSC08783.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="TOKOROZAWA  ·  建築美學",
            main_title="巨石與書架劇場",
            sub_title="隈研吾花崗岩地標 × 沉浸式閱讀空間",
            en_footer="SAITAMA JAPAN  |  DEC 2024",
            accent_rgba=(200, 225, 255, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
