#!/usr/bin/env python3
"""
主題專案檔：2024 東京井之頭恩賜公園・湖畔秋色 9:16 Reels (projects/inokashira_park_2024_reel.py)
嚴選 12-04 吉祥寺・井之頭恩賜公園原生 4K iPhone HDR（BT.2020 HLG）直式與橫式（置中裁切滿版 9:16）素材，
以七井橋落羽松倒影開場，精煉呈現天鵝船秋岸、單隻秋池水鳥、曲折木棧道與油畫感紅楓池影。

已套用預覽審片精修：
  1. 刪除重複木橋與多餘水鳥鏡頭（移除 IMG_2652、IMG_2635 與第二段 IMG_2654），精煉為節奏明快的 6 鏡（23.2s）。
  2. 對手持平移鏡頭（IMG_2640 兩段、IMG_2624）啟用 stabilize=True 消除微晃並縮短單鏡秒數。
  3. 全片設 mute=True 與 ambient_volume="0.00"（搭配已確認純器樂木吉他鋼琴配樂 V2.wav），杜絕路人英文雜音干擾。
  4. 提高字卡底框不透明度至 caption_bg_alpha=242，確保亮水面上的「秋池水鳥」字卡清晰易讀。

配樂：audiojungle-30248299-valentines-day/V2.wav（77.0s，溫暖明亮木吉他與鋼琴）
全片 6 鏡，無同檔相鄰跳剪，約 23.2 秒，9:16 直式滿版。

執行方式：
  .venv/bin/python projects/inokashira_park_2024_reel.py --preflight
  .venv/bin/python projects/inokashira_park_2024_reel.py --edition short --preview --review --sync-doc
  .venv/bin/python projects/inokashira_park_2024_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-04"),
    )
)

HDR_HOOK_GRADE = (
    "eq=contrast=1.04:brightness=0.005:gamma=1.02:saturation=1.08,"
    "curves=all='0/0.01 0.25/0.27 0.5/0.51 0.85/0.83 1/0.96'"
)
HDR_PARK_GRADE = "eq=contrast=1.05:brightness=-0.015:saturation=1.08,curves=all='0/0 0.5/0.49 0.85/0.82 1/0.95'"

REEL_CLIPS = [
    # ===== Hook (0.00–3.80s)：七井橋與落羽松鏡面湖光（全片僅此處保留全景橋景） =====
    clip("IMG_2654.MOV", 3.00, 3.80, hdr=True, zoom=True, mute=True, exposure=HDR_HOOK_GRADE),
    # ===== Act 1：吉祥寺・井之頭恩賜公園（防手震＋縮短秒數） =====
    clip(
        "IMG_2640.MOV",
        7.00,
        3.40,
        hdr=True,
        trans="none",
        stabilize=True,
        mute=True,
        exposure=HDR_PARK_GRADE,
        caption=("吉祥寺・井之頭恩賜公園  |  INOKASHIRA PARK", 2.4),
    ),
    clip("IMG_2624.MOV", 2.00, 3.20, hdr=True, trans="none", stabilize=True, mute=True, exposure=HDR_PARK_GRADE),
    # ===== Act 2：秋池水鳥（精煉保留最具張力單段） =====
    clip(
        "IMG_2630.MOV",
        3.00,
        3.40,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_PARK_GRADE,
        caption=("秋池水鳥 · 湖畔時光  |  AUTUMN POND", 2.4),
    ),
    # ===== Act 3：七井橋畔木棧道與油畫紅葉收束 =====
    clip(
        "IMG_2640.MOV",
        19.00,
        3.80,
        hdr=True,
        trans="none",
        stabilize=True,
        mute=True,
        exposure=HDR_PARK_GRADE,
        caption=("七井橋畔 · 紅葉倒影  |  LAKESIDE WALK", 2.4),
    ),
    clip("IMG_2666.MOV", 2.50, 5.60, hdr=True, trans="none", zoom=True, mute=True, exposure=HDR_PARK_GRADE),
]

INOKASHIRA_BGM = "audiojungle-30248299-valentines-day/V2.wav"

PROJECT = ThemeProject(
    theme_id="inokashira_park_2024_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="井之頭恩賜公園 · 湖畔秋色",
    title_sub="INOKASHIRA PARK  |  KICHIJOJI, TOKYO",
    outro_text="INOKASHIRA PARK TOKYO  ·  DEC 2024",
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
    caption_bg_alpha=242,
    outro_dur_sec=2.50,
    outro_fade_out_sec=0.75,
    fade_out_sec=3.00,
    auto_contrast=False,
    color_grade="eq=contrast=1.04:saturation=1.05,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.015:gs=0.005:bs=-0.01:rh=0.015:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2024 東京井之頭恩賜公園・湖畔秋色 9:16 Reels (約23秒)",
            output_stem="2024_東京井之頭恩賜公園_湖畔秋色_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[INOKASHIRA_BGM],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.25,
            bgm_fade_out_sec=3.20,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_井之頭公園_七井橋秋影.jpg",
            src_file="IMG_2654.MOV",
            timestamp=4.0,
            hdr=True,
            badge="KICHIJOJI TOKYO  ·  吉祥寺散步",
            main_title="井之頭恩賜公園",
            sub_title="七井橋落羽松倒影 × 湖畔秋色慢旅",
            en_footer="INOKASHIRA PARK  |  DEC 2024",
            accent_rgba=(255, 200, 120, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_井之頭公園_落羽松湖光.jpg",
            src_file="IMG_2640.MOV",
            timestamp=8.0,
            hdr=True,
            badge="TOKYO AUTUMN WALK  ·  油畫池景",
            main_title="湖畔落羽松倒影",
            sub_title="吉祥寺秋池水鳥與紅葉木棧道",
            en_footer="INOKASHIRA KICHIJOJI  |  DEC 2024",
            accent_rgba=(255, 185, 110, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
