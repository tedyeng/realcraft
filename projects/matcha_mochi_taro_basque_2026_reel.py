#!/usr/bin/env python3
"""
主題專案檔：2026 抹茶麻糬芋頭巴斯克 9:16 Reels / FB & IG 短影音 (projects/matcha_mochi_taro_basque_2026_reel.py)
嚴格選用 `/Volumes/Super SSD/Video/2026/12-18_抹茶麻糬芋頭巴斯克` 之原生直式 9:16 4K 60fps iPhone HDR 素材，
依使用者修片清單完成全部精修：
  1. 開場主標題上移至盤子上方留白處（title_y_ratio=0.22），搭配柔和羽化底影（title_scrim_alpha=0.38）不遮蛋糕切面。
  2. 資訊條放大字體（caption_font_scale=1.34）並維持在 Reels/Shorts 底部 UI 安全區之上（caption_y_ratio=0.69）。
  3. 結尾落款獨立顯示於純黑畫面 2.0 秒（outro_black_hold_sec=2.00），與主畫面品嚐高光乾淨分離。
  4. 開場畫面（IMG_7652.MOV）提升曝光並校正偏黃白平衡（HOOK_GRADE），與結尾白盤光線一致。
  5. 備料（IMG_7498 / 7500 / 7502 / 7503）與出爐（IMG_7508）加大裁切聚焦鋼盆、模具與焦糖表面，減少藍衣與隔熱手套入鏡。
  6. 芋泥層補上揭開保鮮膜露出芋泥的 1.1s 畫面（IMG_7501 48.6s），再接湯匙抹平；結尾移除重複挖取，保留 IMG_7658 拉絲三層高光收尾。
  7. 於熱水沖抹茶粉（IMG_7497）與撕開烘焙紙（IMG_7647）微幅保留 ASMR 原音（duck_bgm=False，不壓過配樂）。

配樂：audiojungle-30248299-valentines-day/V4.wav（40.95s，natural_end_sec=38.5s，acoustic_folk，BPM≈111，sub=0.194，後半起伏 +0.2dB）
全片 17 鏡主畫面 35.40s ＋ 2.00s 黑屏落款 ＝ 總長 37.40s。

執行方式：
  .venv/bin/python projects/matcha_mochi_taro_basque_2026_reel.py --preflight
  .venv/bin/python projects/matcha_mochi_taro_basque_2026_reel.py --edition short --preview
  .venv/bin/python projects/matcha_mochi_taro_basque_2026_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/12-18_抹茶麻糬芋頭巴斯克",
    )
)

# 開場白盤旋轉段：提升曝光並微幅降黃轉淨白，與結尾 IMG_7658 光線色調一致
HOOK_GRADE = "eq=contrast=1.06:brightness=0.05:saturation=1.10,colorbalance=rs=-0.02:gs=0.01:bs=0.03:rh=-0.01:gh=0.01:bh=0.02"
# 廚房日光燈備料段：略增暖調與對比，讓抹茶更翠綠、芋泥更柔潤
PREP_GRADE = "eq=contrast=1.06:brightness=0.01:saturation=1.10,colorbalance=rs=0.02:gs=0.01:bs=-0.02:rh=0.02:gh=0.01:bh=-0.01"
# 剛出爐焦香巴斯克：微暖焦糖感，保留抹茶邊緣翠色
OVEN_GRADE = "eq=contrast=1.06:brightness=0.01:saturation=1.10,colorbalance=rs=0.03:gs=0.01:bs=-0.02:rh=0.02:bh=-0.01"
# 隔日成品白盤段：通透乾淨、柔和微暖，凸顯焦皮、抹茶、麻糬與芋泥層次
HERO_GRADE = "eq=contrast=1.05:brightness=0.01:saturation=1.08,colorbalance=rs=0.015:gs=0.01:bs=-0.015:rh=0.015:gh=0.01:bh=-0.01"

REEL_CLIPS = [
    # ===== Hook (0.00s–3.00s)：明亮淨白盤旋轉三重奏剖面（留白處上方放主標題）=====
    clip(
        "IMG_7652.MOV",
        9.40,
        3.00,
        hdr=True,
        zoom=True,
        base_scale=1.12,
        pan_y=0.22,
        mute=True,
        exposure=HOOK_GRADE,
    ),
    # ===== Act 1：手作抹茶糊（微幅保留沖水 ASMR，放大裁切避開藍衣）=====
    clip(
        "IMG_7497.MOV",
        2.60,
        1.80,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.14,
        pan_y=0.18,
        ambient=1.40,
        duck_bgm=False,
        exposure=PREP_GRADE,
        caption=("濃郁抹茶 · 手作焙烤  |  RICH MATCHA & TARO", 2.6),
    ),
    clip(
        "IMG_7498.MOV",
        4.00,
        1.80,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.58,
        pan_y=0.96,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_7498.MOV",
        36.40,
        1.70,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.14,
        pan_y=0.52,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_7499.MOV",
        32.00,
        1.70,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.18,
        pan_y=0.45,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_7500.MOV",
        8.20,
        2.00,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.55,
        pan_y=0.95,
        mute=True,
        exposure=PREP_GRADE,
    ),
    # ===== Act 2：芋泥層揭開與抹平 × 雙層 Q 彈白麻糬夾心 =====
    # 注：原始素材中芋泥為保鮮袋壓入，無湯匙舀入畫面，故補上 1.1s 揭膜露出完整芋泥層過場
    clip(
        "IMG_7501.MOV",
        48.60,
        1.10,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.24,
        pan_y=0.58,
        mute=True,
        exposure=PREP_GRADE,
        caption=("綿密芋泥 × 雙層 Q 彈麻糬  |  DOUBLE MOCHI LAYERS", 2.6),
    ),
    clip(
        "IMG_7501.MOV",
        63.20,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.12,
        pan_y=0.28,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_7501.MOV",
        127.80,
        1.70,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.14,
        pan_y=0.38,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_7502.MOV",
        7.80,
        1.80,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.52,
        pan_y=0.95,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_7502.MOV",
        101.20,
        1.70,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.20,
        pan_y=0.52,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_7503.MOV",
        4.80,
        1.80,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.50,
        pan_y=0.95,
        mute=True,
        exposure=PREP_GRADE,
    ),
    clip(
        "IMG_7504.MOV",
        3.40,
        1.60,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.42,
        pan_y=0.92,
        mute=True,
        exposure=PREP_GRADE,
    ),
    # ===== Act 3：剛出爐焦糖金黃巴斯克（放大裁切移除隔熱手套與背景雜物）=====
    clip(
        "IMG_7508.MOV",
        9.40,
        2.50,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.42,
        pan_y=0.60,
        mute=True,
        exposure=OVEN_GRADE,
    ),
    # ===== Act 4：隔日拆紙（微幅保留烘焙紙清脆聲）・切開爆餡三重奏 =====
    clip(
        "IMG_7647.MOV",
        0.60,
        2.10,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.28,
        pan_y=0.55,
        ambient=2.20,
        duck_bgm=False,
        exposure=HERO_GRADE,
    ),
    clip(
        "IMG_7649.MOV",
        24.80,
        2.90,
        hdr=True,
        trans="none",
        zoom=False,
        base_scale=1.10,
        pan_y=0.28,
        mute=True,
        exposure=HERO_GRADE,
        caption=("切開瞬間 · 爆餡三重奏  |  PURE INDULGENCE", 2.4),
    ),
    # ===== Act 5：精簡重複動作，直達麻糬拉絲與三層切面高光 (30.80–35.40s，後接 2.0s 黑屏落款) =====
    clip(
        "IMG_7658.MOV",
        4.20,
        4.60,
        hdr=True,
        trans="none",
        zoom=True,
        base_scale=1.06,
        pan_y=0.20,
        mute=True,
        exposure=HERO_GRADE,
    ),
]

BASQUE_REEL_BGM = "audiojungle-30248299-valentines-day/V4.wav"

PROJECT = ThemeProject(
    theme_id="matcha_mochi_taro_basque_2026_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="抹茶麻糬芋頭巴斯克",
    title_sub="MATCHA MOCHI TARO BASQUE  |  HANDMADE",
    outro_text="MATCHA MOCHI TARO BASQUE  ·  DEC 2026",
    fade_in_sec=0.15,
    intro_dim_alpha=0.14,
    title_y_ratio=0.22,
    title_scrim_alpha=0.38,
    intro_dim_fade_out_start=2.00,
    intro_dim_fade_out_sec=0.60,
    title_fade_out_start=2.10,
    title_fade_out_sec=0.60,
    outro_dur_sec=2.00,
    outro_black_hold_sec=2.00,
    outro_fade_in_sec=0.35,
    outro_fade_out_sec=0.40,
    fade_out_sec=1.00,
    caption_font_scale=1.34,
    caption_y_ratio=0.69,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.06",
    thumb_color_grade="eq=contrast=1.08:saturation=1.14,colorbalance=rs=0.015:gs=0.02:bs=-0.015:rh=0.02:gh=0.01:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2026 抹茶麻糬芋頭巴斯克 Reels 精修版 (37.4秒)",
            output_stem="2026_抹茶麻糬芋頭巴斯克_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BASQUE_REEL_BGM],
            ambient_volume="0.00",
            audio_ramp_sec=0.18,
            bgm_fade_out_sec=2.60,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2026_抹茶麻糬芋頭巴斯克.jpg",
            src_file="IMG_7658.MOV",
            timestamp=7.6,
            hdr=True,
            badge="HANDMADE  ·  DESSERT",
            main_title="抹茶麻糬芋頭巴斯克",
            sub_title="焦香外皮 × 翡翠抹茶 × 雙層白麻糬",
            en_footer="MATCHA MOCHI TARO BASQUE  |  DEC 2026",
            accent_rgba=(168, 224, 128, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
