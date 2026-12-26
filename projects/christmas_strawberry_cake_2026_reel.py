#!/usr/bin/env python3
"""
主題專案檔：2026 聖誕草莓蛋糕 9:16 Reels / Shorts 短影音 (projects/christmas_strawberry_cake_2026_reel.py)
嚴格選用 `/Volumes/Super SSD/Video/2026/12-25_草莓蛋糕` 之原生直式 9:16 4K HDR 素材，
依製作時間順序從 90 支素材去重精選 29 鏡（全硬切）：
  1. Hook：IMG_8646 金箔草莓芙蓮完整高光開場，搭配上方留白細明體主標題「聖誕草莓蛋糕」。
  2. Act 1（海綿蛋糕）：包含 IMG_8556 與 IMG_8562 兩段電動攪拌器打發蛋白霜 ASMR（適度壓低配樂），
     並於兩段之間穿插原生 120fps 慢動作 IMG_8557（speed=0.5 轉原生 60fps，靜音避免降調嗡鳴）。
  3. Act 2（香草卡士達）：刮香草籽、手動打蛋器快速拌勻蛋黃糖（微保留原音）、煮至濃稠滑順。
  4. Act 3（出爐與草莓備料）：金黃蛋糕片出爐、新鮮草莓切片、撕開烘焙紙（微保留原音）、壓模取圓底。
  5. Act 4（慕斯與組裝）：圍邊排滿草莓切面、IMG_8603 電動攪拌器打順卡士達（第二段攪拌器 ASMR 呼應）、
     拌入鮮奶油、擠花填縫、抹草莓果醬入模、螺旋擠花、鋪草莓夾心、蓋上頂層蛋糕片。
  6. Act 5（療癒脫模與成果三連發）：揭開保鮮膜 → 抹刀修整鏡面 → 拉起不鏽鋼慕斯圈 →
     依序收尾 IMG_8646（完整金箔蛋糕）→ IMG_8631（分切，裁除上方桌面手機）→ IMG_8632（裝盤切面壓軸），
     後接 2.00s 純黑屏落款。

配樂：audiojungle-34758820-christmas-is-coming/Christmas 60s.wav（60.5s，natural_end_sec=57.0s，BPM≈62）
全片 29 鏡主畫面 55.10s ＋ 2.00s 黑屏落款 ＝ 總長 57.10s。

執行方式：
  .venv/bin/python projects/christmas_strawberry_cake_2026_reel.py --preflight
  .venv/bin/python projects/christmas_strawberry_cake_2026_reel.py --edition short --preview --review
  .venv/bin/python projects/christmas_strawberry_cake_2026_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/12-25_草莓蛋糕",
    )
)

# 開場金箔成品：淨白提亮、柔和微暖，讓草莓鮮紅與奶油淨白第一眼吸睛
HOOK_GRADE = (
    "eq=contrast=1.06:brightness=0.03:saturation=1.12,"
    "colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:gh=0.005:bh=-0.005"
)
# 廚房備料與組裝段：溫潤奶油調，強化蛋黃、卡士達與鮮紅草莓光澤
PREP_GRADE = (
    "eq=contrast=1.06:brightness=0.01:saturation=1.12,"
    "colorbalance=rs=0.02:gs=0.005:bs=-0.02:rh=0.02:gh=0.005:bh=-0.01"
)
# 最終成品三連發：通透乾淨、奶油純白、草莓晶亮欲滴
HERO_GRADE = (
    "eq=contrast=1.06:brightness=0.02:saturation=1.13,"
    "colorbalance=rs=0.015:gs=0.005:bs=-0.012:rh=0.015:gh=0.005:bh=-0.008"
)
# 分切蛋糕鏡頭：微降曝光與高光，保留奶油層次與草莓紅潤
SLICE_GRADE = (
    "eq=contrast=1.05:brightness=-0.04:saturation=1.12,"
    "colorbalance=rs=0.01:gs=0.0:bs=-0.01:rh=-0.04:gh=-0.04:bh=-0.04"
)

REEL_CLIPS = [
    # ===== Hook (0.00s–2.60s)：清晰旋轉金箔草莓芙蓮開場（上方留白處放主標題）=====
    clip(
        "IMG_8646.MOV",
        0.50,
        2.60,
        hdr=True,
        zoom=True,
        base_scale=1.06,
        pan_y=0.05,
        mute=True,
        exposure=HOOK_GRADE,
    ),
    # ===== Act 1：手打海綿蛋糕體（含電動攪拌器 ASMR #1 ＋ IMG_8557 120fps 慢動作）=====
    clip(
        "IMG_8551.MOV",
        3.20,
        1.70,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.08,
        pan_y=0.25,
        mute=True,
        exposure=PREP_GRADE,
        caption=("手作海綿蛋糕  |  SPONGE & MERINGUE", 2.8),
    ),
    clip(
        "IMG_8553.MOV",
        5.60,
        1.50,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.35,
        mute=True,
        exposure=PREP_GRADE,
    ),
    # 電動攪拌器 ASMR #1A（原音平均 -17.9 dB，調降約 7–8 dB 融入配樂）
    clip(
        "IMG_8556.MOV",
        1.60,
        2.10,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.30,
        ambient=0.58,
        duck_bgm=0.80,
        exposure=PREP_GRADE,
    ),
    # 原生 120fps 慢動作 IMG_8557.MOV（speed=0.5 → 60fps，src_dur=1.15s，靜音避開降調嗡鳴）
    clip(
        "IMG_8557.MOV",
        1.00,
        2.30,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.12,
        pan_y=0.30,
        speed=0.5,
        mute=True,
        exposure=PREP_GRADE,
    ),
    # 電動攪拌器 ASMR #1B（絲滑蛋白霜紋理近拍，原音平均 -20.9 dB，調降約 7–8 dB）
    clip(
        "IMG_8562.MOV",
        4.80,
        1.90,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.06,
        pan_y=0.10,
        ambient=0.72,
        duck_bgm=0.80,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8568.MOV",
        4.80,
        1.50,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.30,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8571.MOV",
        8.20,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.12,
        pan_y=0.35,
        mute=True,
        exposure=PREP_GRADE,
    ),
    # ===== Act 2：香草卡士達醬（微保留手動打蛋器拌勻原音）=====
    clip(
        "IMG_8574.MOV",
        29.50,
        1.80,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.14,
        pan_y=0.35,
        mute=True,
        exposure=PREP_GRADE,
        caption=("香草卡士達 × 新鮮草莓  |  VANILLA CUSTARD", 2.8),
    ),
    clip(
        "IMG_8577.MOV",
        4.20,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.35,
        ambient=1.10,
        duck_bgm=False,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8583.MOV",
        3.60,
        1.70,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.08,
        pan_y=0.25,
        mute=True,
        exposure=PREP_GRADE,
    ),
    # ===== Act 3：蛋糕出爐 × 新鮮草莓備料 × 壓模 =====
    clip(
        "IMG_8586.MOV",
        2.80,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.12,
        pan_y=0.35,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8593.MOV",
        4.80,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.12,
        pan_y=0.30,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8595.MOV",
        1.40,
        1.50,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.08,
        pan_y=0.20,
        ambient=2.00,
        duck_bgm=False,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8598.MOV",
        5.60,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.30,
        mute=True,
        exposure=PREP_GRADE,
    ),
    # ===== Act 4：慕斯打順（攪拌器 ASMR #2）× 層層組裝 =====
    clip(
        "IMG_8600.MOV",
        3.20,
        1.50,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.12,
        pan_y=0.35,
        mute=True,
        exposure=PREP_GRADE,
        caption=("層層堆疊 · 療癒組裝  |  FRAISIER LAYERS", 2.8),
    ),
    # 電動攪拌器 ASMR #2（打順卡士達慕斯，原音平均 -21.8 dB，調降約 7–8 dB 不蓋配樂）
    clip(
        "IMG_8603.MOV",
        6.80,
        2.10,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.30,
        ambient=0.82,
        duck_bgm=0.80,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8607.MOV",
        7.50,
        1.40,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.25,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8610.MOV",
        8.20,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.08,
        pan_y=0.30,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8615.MOV",
        8.20,
        1.40,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.14,
        pan_y=0.35,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8619.MOV",
        2.20,
        1.50,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.30,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8622.MOV",
        3.20,
        1.50,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.08,
        pan_y=0.25,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_8636.MOV",
        5.80,
        1.50,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.12,
        pan_y=0.35,
        mute=True,
        exposure=PREP_GRADE,
    ),
    # ===== Act 5：療癒脫模 × 最終成果三連發 (IMG_8646 → IMG_8631 → IMG_8632) =====
    clip(
        "IMG_8640.MOV",
        0.90,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.08,
        pan_y=0.20,
        mute=True,
        exposure=HERO_GRADE,
    ),
    clip(
        "IMG_8642.MOV",
        11.00,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.30,
        mute=True,
        exposure=HERO_GRADE,
    ),
    clip(
        "IMG_8645.MOV",
        4.80,
        2.80,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.08,
        pan_y=0.22,
        mute=True,
        exposure=HERO_GRADE,
    ),
    # 成果 1/3：清晰近角旋轉金箔草莓芙蓮（字幕於切蛋糕前淡出）
    clip(
        "IMG_8646.MOV",
        14.50,
        2.60,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.06,
        pan_y=0.05,
        mute=True,
        exposure=HERO_GRADE,
        caption=("聖誕草莓芙蓮  |  MERRY CHRISTMAS", 1.8),
    ),
    # 成果 2/3：分切瞬間（微降曝光高光，裁除頂端桌面手機）
    clip(
        "IMG_8631.MOV",
        1.20,
        2.40,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.34,
        pan_y=0.78,
        mute=True,
        exposure=SLICE_GRADE,
    ),
    # 成果 3/3：黑白條紋盤草莓切面壓軸延長停留（後接 2.00s 純黑屏落款）
    clip(
        "IMG_8632.MOV",
        4.20,
        5.00,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.08,
        pan_y=0.10,
        mute=True,
        exposure=HERO_GRADE,
    ),
]

CHRISTMAS_REEL_BGM = "audiojungle-34758820-christmas-is-coming/Christmas 60s.wav"

PROJECT = ThemeProject(
    theme_id="christmas_strawberry_cake_2026_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="聖誕草莓蛋糕",
    title_sub="CHRISTMAS STRAWBERRY CAKE  |  HANDMADE",
    outro_text="CHRISTMAS STRAWBERRY CAKE  ·  DEC 25, 2026",
    fade_in_sec=0.15,
    intro_dim_alpha=0.22,
    title_y_ratio=0.15,
    title_scrim_alpha=0.72,
    intro_dim_fade_out_start=2.00,
    intro_dim_fade_out_sec=0.55,
    title_fade_out_start=2.05,
    title_fade_out_sec=0.55,
    outro_dur_sec=2.00,
    outro_black_hold_sec=2.00,
    outro_fade_in_sec=0.35,
    outro_fade_out_sec=0.40,
    fade_out_sec=1.20,
    caption_font_scale=1.34,
    caption_y_ratio=0.69,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.06",
    thumb_color_grade="eq=contrast=1.08:saturation=1.16,colorbalance=rs=0.02:gs=0.005:bs=-0.015:rh=0.02:gh=0.005:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2026 聖誕草莓蛋糕 Reels (57.1秒)",
            output_stem="2026_聖誕草莓蛋糕_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[CHRISTMAS_REEL_BGM],
            bgm_start=1.40,
            ambient_volume="0.00",
            audio_ramp_sec=0.28,
            bgm_duck_ratio=0.80,
            bgm_fade_out_sec=3.80,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2026_聖誕草莓蛋糕.jpg",
            src_file="IMG_8632.MOV",
            timestamp=5.3,
            hdr=True,
            badge="HANDMADE  ·  CHRISTMAS",
            main_title="聖誕草莓蛋糕",
            sub_title="香草卡士達 × 滿滿鮮紅草莓",
            en_footer="CHRISTMAS STRAWBERRY CAKE  |  DEC 2026",
            accent_rgba=(255, 118, 128, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
