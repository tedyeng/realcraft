#!/usr/bin/env python3
"""
主題專案檔：2024 豐洲 teamLab Planets · 沉浸光影花海 9:16 Reels (projects/teamlab_planets_2024_reel.py)
全數選用 11-29 豐洲 teamLab Planets 原生直式 9:16 4K 60fps iPhone HDR（BT.2020 HLG）素材
（排除損毀 IMG_0014.mov 與過短 IMG_0018.mov），依展區動線編排：
  水晶宇宙 → 水面錦鯉光影 → 變色光球空間 → 漂浮花之穹頂 → 懸浮蘭花園鏡面收尾。

已套用 6 項審片精修：
  1. 00:03–00:08「水晶宇宙」字卡提前至 00:03；IMG_0006.mov 縮短並右上方裁切（base_scale=1.14）避開左下路人。
  2. 00:14–00:21 變色光球改用純淨 IMG_0025 / IMG_0026 段（移除工作人員告示牌、陌生遊客與左側入鏡手臂），字卡提前至 00:14。
  3. 00:22–00:26「漂浮花之穹頂」字卡提前至 00:22，IMG_0028.mov 後移至 76.50s 避開中央黑影橫過。
  4. 00:28–00:31 IMG_1694.mov 套用 base_scale=1.12, crop_right=True 裁除左側綠色逃生出口燈反射。
  5. 00:31–00:33 IMG_1695.mov 套用 HDR_DARK_LIFT_GRADE 拉亮暗場陰影並縮短為 2.00s。
  6. 00:33–00:36 IMG_1702.MOV 改取 7.80s 純淨垂掛蘭花樹冠，移除敏感坐姿倒影與擋臉蘭花。

配樂：Future Technology Corporate/Future Technology Corporate (Version 3).wav
（43.4s，自然尾音 41.0s，後半能量差 -0.1dB，未使用過）
全片 14 鏡，精準 41.0 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/teamlab_planets_2024_reel.py --preflight
  .venv/bin/python projects/teamlab_planets_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "11-29"),
    )
)

# 暗房光影展廳微調（壓穩純黑底、保留 LED 水晶與霓虹花朵飽和層次不過曝）
HDR_NEON_GRADE = "eq=contrast=1.06:brightness=-0.015:saturation=1.08"
# 暗場花海人像提亮陰影／曝光
HDR_DARK_LIFT_GRADE = "eq=contrast=1.04:brightness=0.05:gamma=1.18:saturation=1.12"
# 懸浮蘭花園亮場微修（避免白色鏡面與蘭花高光泛白）
HDR_ORCHID_GRADE = "eq=contrast=1.05:brightness=-0.02:saturation=1.07,curves=all='0/0 0.5/0.49 0.85/0.81 1/0.94'"

REEL_CLIPS = [
    # ===== Hook (0.00–3.40s)：電光藍水晶宇宙光幕瀑布 =====
    clip(
        "IMG_0008.mov",
        1.00,
        3.40,
        hdr=True,
        zoom=True,
        mute=True,
        exposure=HDR_NEON_GRADE,
    ),
    # ===== Act 1：水晶宇宙 · 無限鏡面 =====
    clip(
        "IMG_0004.mov",
        18.50,
        2.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NEON_GRADE,
        caption=("水晶宇宙  |  INFINITE CRYSTAL UNIVERSE", 2.4),
    ),
    clip(
        "IMG_0006.mov",
        16.20,
        2.40,
        hdr=True,
        trans="none",
        base_scale=1.14,
        crop_up=True,
        crop_right=True,
        mute=True,
        exposure=HDR_NEON_GRADE,
    ),
    clip(
        "IMG_0009.mov",
        0.60,
        2.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_ORCHID_GRADE,
    ),
    # ===== Act 2：水面錦鯉光影（保留輕微涉水環境音增加沉浸感）=====
    clip(
        "IMG_0019.mov",
        0.60,
        3.80,
        hdr=True,
        trans="none",
        ambient=0.18,
        duck_bgm=False,
        exposure=HDR_NEON_GRADE,
        caption=("水面錦鯉光影  |  KOI & WATER PROJECTION", 2.4),
    ),
    # ===== Act 3：變色光球空間 · 三色純淨律動 =====
    clip(
        "IMG_0025.mov",
        12.60,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NEON_GRADE,
        caption=("變色光球空間  |  EXPANDING 3D EXISTENCE", 2.4),
    ),
    clip(
        "IMG_0026.mov",
        2.00,
        2.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NEON_GRADE,
    ),
    clip(
        "IMG_0025.mov",
        1.20,
        2.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NEON_GRADE,
    ),
    # ===== Act 4：漂浮花之穹頂 · 宇宙花海 =====
    clip(
        "IMG_0028.mov",
        76.50,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NEON_GRADE,
        caption=("漂浮花之穹頂  |  FALLING UNIVERSE OF FLOWERS", 2.5),
    ),
    clip(
        "IMG_1693.mov",
        5.50,
        3.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_NEON_GRADE,
    ),
    clip(
        "IMG_1694.mov",
        24.50,
        3.60,
        hdr=True,
        trans="none",
        base_scale=1.12,
        crop_right=True,
        mute=True,
        exposure=HDR_NEON_GRADE,
    ),
    clip(
        "IMG_1695.mov",
        12.00,
        2.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_DARK_LIFT_GRADE,
    ),
    # ===== Act 5：懸浮蘭花園 · 純淨花海鏡面收尾 =====
    clip(
        "IMG_1702.MOV",
        7.80,
        2.60,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_ORCHID_GRADE,
        caption=("懸浮蘭花園  |  FLOATING FLOWER GARDEN", 2.4),
    ),
    clip(
        "IMG_1703.MOV",
        0.60,
        4.80,
        hdr=True,
        trans="none",
        zoom=True,
        mute=True,
        exposure=HDR_ORCHID_GRADE,
    ),
]

TEAMLAB_BGM = "Future Technology Corporate/Future Technology Corporate (Version 3).wav"

PROJECT = ThemeProject(
    theme_id="teamlab_planets_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="teamLab Planets · 沉浸光影",
    title_sub="TOYOSU, TOKYO  |  DIGITAL ART MUSEUM",
    outro_text="TEAMLAB PLANETS TOKYO  ·  NOV 2024",
    fade_in_sec=0.25,
    intro_dim_alpha=0.28,
    title_scrim_alpha=0.36,
    intro_dim_fade_out_start=2.30,
    intro_dim_fade_out_sec=0.70,
    title_fade_out_start=2.45,
    title_fade_out_sec=0.65,
    caption_x_ratio=0.05,
    caption_y_ratio=0.655,
    caption_font_scale=1.18,
    caption_bg_alpha=210,
    outro_dur_sec=2.40,
    outro_fade_out_sec=0.75,
    fade_out_sec=3.00,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.04",
    thumb_color_grade="eq=contrast=1.08:saturation=1.10",
    editions={
        "short": EditionSpec(
            name="2024 豐洲 teamLab Planets 沉浸光影花海 9:16 Reels (約41秒)",
            output_stem="2024_豐洲teamLab_Planets_光影花海_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[TEAMLAB_BGM],
            ambient_volume="0.18",
            audio_ramp_sec=0.20,
            bgm_fade_out_sec=3.40,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_teamLab_水晶宇宙藍光.jpg",
            src_file="IMG_0008.mov",
            timestamp=2.2,
            hdr=True,
            badge="TOYOSU, TOKYO  ·  沉浸光影",
            main_title="teamLab Planets",
            sub_title="走進無限水晶宇宙與光影花海",
            en_footer="TEAMLAB PLANETS TOKYO  |  NOV 2024",
            accent_rgba=(135, 225, 255, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_teamLab_漂浮花之穹頂.jpg",
            src_file="IMG_1694.mov",
            timestamp=26.5,
            hdr=True,
            badge="DIGITAL ART MUSEUM  ·  豐洲",
            main_title="teamLab Planets",
            sub_title="漂浮花之穹頂 × 懸浮蘭花園",
            en_footer="TOYOSU, TOKYO  |  NOV 2024",
            accent_rgba=(240, 175, 255, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
