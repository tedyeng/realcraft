#!/usr/bin/env python3
"""
主題專案檔：2025 台北狗殷勤古道・平菁街賞櫻 9:16 Reels 輕旅行 (projects/gouyinqin_pingjing_sakura_2025_reel.py)
嚴格僅選用 24 支原生直式 9:16 4K 60fps iPhone HDR（BT.2020 HLG）素材（完全排除 3 支橫式素材），
依 Gemini Review 完成五項精修：
  1. [00:00–00:02] 開場白字主標加入局部微羽化深色漸層遮罩（title_scrim_alpha=0.32）並降低全圖壓暗（intro_dim_alpha=0.26），
     外圍櫻花通透亮麗且主標辨識度大幅提升。
  2. [00:04–00:26] 縮短重複步道背影（1.8–2.0s），穿插林冠仰角、水圳流動近景與空景竹林步道增添呼吸感。
  3. [00:24] 逆光直射片段（IMG_3729.MOV）收緊至 7.70–9.65s（強光閃現僅約 0.35s 俐落切入石階），
     並套用 FLARE_GRADE 拉回高光層次。
  4. [00:41–00:43] 移除拍到路人、單車群與電線的 IMG_3730.MOV 車道段，時間配給純淨寒櫻特寫（IMG_3740）與藍天櫻花枝（IMG_3756）。
  5. [00:08–00:18 & 00:49–00:56] 適度疊入水圳（IMG_3724/3722/3727）、竹林溪畔（IMG_3728）與小瀑（IMG_3761）自然流水原音（不壓配樂、不觸發閃避），
     並將片尾淡出與配樂收尾拉長約 1.2s（fade_out_sec=3.60、bgm_fade_out_sec=4.20），柔和收束於 V3.wav 自然尾音（56.5s）。

配樂：audiojungle-30248299-valentines-day/V3.wav（59.4s，自然尾音 56.5s，acoustic_folk，後半起伏 +1.6dB，未使用過）
全片 22 鏡共 56.15 秒、全滿版 9:16 4K 60fps。

執行方式：
  .venv/bin/python projects/gouyinqin_pingjing_sakura_2025_reel.py --preflight
  .venv/bin/python projects/gouyinqin_pingjing_sakura_2025_reel.py --edition short --preview --review
  .venv/bin/python projects/gouyinqin_pingjing_sakura_2025_reel.py --edition short --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2025" / "01_29_狗殷勤、平菁街櫻花"),
    )
)

# 柔和春日暖調微修正（避免淺粉櫻花過曝，維持森林翠綠與水圳層次）
HDR_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.06"
# 逆光直射片段專用高光壓制（拉回泛白高光並維持暗部層次）
FLARE_GRADE = "eq=contrast=1.06:brightness=-0.03:gamma=0.90:saturation=1.08,curves=all='0/0 0.5/0.47 0.82/0.76 1/0.91'"
# 晴空櫻花逆光微修（輕微拉回天空與白牆高光，讓粉櫻更立體）
SKY_GRADE = "eq=contrast=1.05:brightness=-0.02:gamma=0.95:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.80 1/0.94'"

REEL_CLIPS = [
    # ===== Hook (0.00s–3.50s)：平菁街盛開寒櫻拱廊 =====
    clip(
        "IMG_3746.MOV",
        0.60,
        3.50,
        hdr=True,
        zoom=True,
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Act 1：狗殷勤古道 · 森林水圳健行（短快步行＋空景近景交錯）=====
    clip(
        "IMG_3712.MOV",
        8.80,
        1.90,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("狗殷勤古道 · 森林水圳步道  |  GOUYINQIN TRAIL", 1.9),
    ),
    clip(
        "IMG_3714.MOV",
        13.80,
        1.70,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3714.MOV",
        8.90,
        2.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3724.MOV",
        0.70,
        2.20,
        hdr=True,
        trans="none",
        ambient=0.38,
        duck_bgm=False,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3722.MOV",
        6.20,
        2.00,
        hdr=True,
        trans="none",
        ambient=0.40,
        duck_bgm=False,
        exposure=HDR_GRADE,
        caption=("百年古圳 · 碧綠林蔭  |  HISTORIC WATER CANAL", 2.0),
    ),
    clip(
        "IMG_3725.MOV",
        9.20,
        1.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3724.MOV",
        5.60,
        2.00,
        hdr=True,
        trans="none",
        ambient=0.38,
        duck_bgm=False,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3727.MOV",
        9.00,
        1.90,
        hdr=True,
        trans="none",
        ambient=0.40,
        duck_bgm=False,
        exposure=HDR_GRADE,
    ),
    # ===== Act 2：漫步竹林 · 迎向晨光 =====
    clip(
        "IMG_3728.MOV",
        24.60,
        1.90,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3728.MOV",
        33.50,
        2.20,
        hdr=True,
        trans="none",
        ambient=0.28,
        duck_bgm=False,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3729.MOV",
        7.70,
        1.70,
        hdr=True,
        trans="none",
        mute=True,
        exposure=FLARE_GRADE,
    ),
    clip(
        "IMG_3729.MOV",
        22.60,
        2.15,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    # ===== Act 3：公平橋・平菁街42巷 · 寒櫻盛開（移除雜亂車道，全純淨櫻景）=====
    clip(
        "IMG_3730.MOV",
        1.80,
        2.80,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("平菁街42巷 · 寒櫻盛開  |  PINGJING ST. SAKURA", 2.3),
    ),
    clip(
        "IMG_3755.MOV",
        0.60,
        2.20,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3735.MOV",
        1.00,
        3.00,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3740.MOV",
        0.80,
        3.30,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
    ),
    clip(
        "IMG_3756.MOV",
        0.80,
        3.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=SKY_GRADE,
    ),
    clip(
        "IMG_3756.MOV",
        6.00,
        2.50,
        hdr=True,
        trans="none",
        mute=True,
        exposure=SKY_GRADE,
    ),
    clip(
        "IMG_3756.MOV",
        10.50,
        2.70,
        hdr=True,
        trans="none",
        mute=True,
        exposure=SKY_GRADE,
    ),
    # ===== Act 4：竹林歸途 · 溪澗微風柔和收尾 =====
    clip(
        "IMG_3757.MOV",
        2.60,
        2.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("溪畔微風 · 春日輕旅  |  SPRING HIKE IN TAIPEI", 2.1),
    ),
    clip(
        "IMG_3761.MOV",
        0.40,
        6.90,
        hdr=True,
        trans="none",
        zoom=True,
        ambient=0.40,
        duck_bgm=False,
        exposure=HDR_GRADE,
    ),
]

SAKURA_REEL_BGM = "audiojungle-30248299-valentines-day/V3.wav"

PROJECT = ThemeProject(
    theme_id="gouyinqin_pingjing_sakura_2025_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="狗殷勤 · 平菁街賞櫻",
    title_sub="GOUYINQIN TRAIL & PINGJING ST.  |  TAIPEI",
    outro_text="GOUYINQIN & PINGJING  ·  JAN 2025",
    fade_in_sec=0.25,
    intro_dim_alpha=0.26,
    title_scrim_alpha=0.32,
    intro_dim_fade_out_start=2.30,
    intro_dim_fade_out_sec=0.70,
    title_fade_out_start=2.45,
    title_fade_out_sec=0.65,
    outro_dur_sec=2.60,
    outro_fade_out_sec=0.80,
    fade_out_sec=3.60,
    caption_font_scale=1.18,
    auto_contrast=False,
    color_grade="eq=contrast=1.05:saturation=1.08,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.14,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2025 台北狗殷勤古道・平菁街賞櫻 Reels 輕旅行 (56秒)",
            output_stem="2025_台北狗殷勤古道_平菁街賞櫻_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[SAKURA_REEL_BGM],
            ambient_volume="0.20",
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=4.20,
            bgm_fade_out_curve="tri",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2025_台北狗殷勤古道_平菁街賞櫻.jpg",
            src_file="IMG_3740.MOV",
            timestamp=2.00,
            hdr=True,
            badge="TAIPEI  ·  SPRING HIKE",
            main_title="狗殷勤・平菁街",
            sub_title="森林水圳健行 × 寒櫻盛開輕旅行",
            en_footer="GOUYINQIN & PINGJING  |  JAN 2025",
            accent_rgba=(255, 195, 215, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
