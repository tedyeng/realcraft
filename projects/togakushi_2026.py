#!/usr/bin/env python3
"""
主題專案檔：2026 長野戶隱神社 · 霧雨神木與手打蕎麥職人精修版 (projects/togakushi_2026.py)
濃縮至約 64 秒雙樂章電影感微電影（4K 60fps 2.0:1 紀錄片遮幅，4K 旗艦版 + 720p 分享版 + 2 款 YouTube 縮圖）：
  1. 兩大章節呼吸感轉場：提早 3 秒結束千年杉並木（避開近距離路人），並以 0.8s 過黑轉場（fadeblack）化解冷霧森林→暖亮麵房視覺衝擊
  2. 緊湊化前後段節奏：縮短走往隨神門（4.5s）與仰拍隨神門屋頂貼紙（2s）；配樂重校 bgm_start=2.20s 精準保留穿門鼓點踩點；
     裁掉折麵後 2 秒轉身空白；中景切麵右移放大 1.15x 且縮短至 2.5s（100% 裁出左側 SBC 電視台攝影機）；切麵特寫濃縮為 4.5s
  3. 文字對比度與漢字統一：確認正體「戶隱手打蕎麥 · なおすけ | HANDMADE SOBA MASTER」；片頭前 4.5s 壓暗加深至 48% 搭配濃黑投影；
     片尾裝盒鏡頭黑場淡出提早 0.6s 啟動（fade_out_sec=3.80s），讓淺色砧板先明顯壓暗後再淡入片尾落款

執行方式：
  caffeinate -i .venv/bin/python projects/togakushi_2026.py --edition short --clean-cache
  .venv/bin/python projects/togakushi_2026.py --only-thumbnails
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/10-30/戶隱神社影片素材",
    )
)

# 陰雨神木專屬調色（深翠青苔＋沉穩朱紅）
FOREST_HDR_GRADE = "eq=contrast=1.05:brightness=-0.03:gamma=0.94:saturation=1.08,colorbalance=rs=-0.02:gs=0.02:bs=0.03"
FOREST_DJI_GRADE = "eq=contrast=1.06:brightness=-0.02:gamma=0.98:saturation=1.10,colorbalance=rs=-0.02:gs=0.02:bs=0.03"
# 室內手打蕎麥麵職人專屬暖調（溫暖檜木燈光與溫潤蕎麥色澤）
SOBA_WARM_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.03,colorbalance=rs=0.04:gs=0.01:bs=-0.04:rh=0.05:bh=-0.04"

# 63.7 秒濃縮雙樂章電影精修版（12 鏡，穿過隨神門 00:16.0 精準對齊音樂 18.5s 鼓點！）
SHORT_CLIPS = [
    # ===== 第一章：戶隱神社奧社 · 霧雨千年杉並木 =====
    # 00:00.0 - 00:06.5：序幕——細雨中步入奧社古木大鳥居（前 4.5s 壓暗 48%＋濃黑投影大標題）
    clip("IMG_5426.MOV", 5.50, 6.5, hdr=True, exposure=FOREST_HDR_GRADE, zoom=True),
    # 00:06.0 - 00:10.5：走往隨神門濃縮至 4.5s（100% 無手部穿幫）
    clip("DJI_20261030100822_0015_D.MP4", 5.00, 4.5, hdr=False, exposure=FOREST_DJI_GRADE, trans="fade"),
    # 00:10.0 - 00:16.0：朱紅苔頂「隨神門」對稱定鏡＋3% 微推鏡
    clip(
        "IMG_5427.MOV",
        0.50,
        6.0,
        hdr=True,
        exposure=FOREST_HDR_GRADE,
        trans="fade",
        zoom=True,
        caption=("隨神門 · 奧社參道  |  ZUISHINMON GATE", 4.2),
    ),
    # 00:16.0 - 00:20.5：硬切步入隨神門注連繩之下（精準銜接配樂主鼓點！仰拍屋頂貼紙濃縮至約 2 秒）
    clip("IMG_5427.MOV", 8.50, 4.5, hdr=True, exposure=FOREST_HDR_GRADE),
    # 00:20.5 - 00:26.5：硬切穿出門後豁然開朗——400 年參天巨杉大道！
    clip("IMG_5427.MOV", 21.00, 6.0, hdr=True, exposure=FOREST_HDR_GRADE),
    # 00:26.0 - 00:34.0：仰拍高聳入雲的千年杉樹冠
    clip(
        "IMG_5434.MOV",
        3.50,
        8.0,
        hdr=True,
        exposure=FOREST_HDR_GRADE,
        trans="fade",
        caption=("千年杉並木  |  GIANT CEDAR AVENUE", 4.2),
    ),
    # 00:33.5 - 00:37.5：回程杉並木提早 3 秒結束（4.0s），避開後段近距離路人
    clip("DJI_20261030105548_0016_D.MP4", 6.00, 4.0, hdr=False, exposure=FOREST_DJI_GRADE, trans="fade"),

    # ===== 第二章：奧社前「なおすけ」 · 戶隱手打蕎麥麵職人（0.8s 呼吸感過黑轉場！）=====
    # 00:36.7 - 00:42.7：延し（桿麵）——0.8s fadeblack 緩和冷暖切換；正體漢字「戶隱」小標
    clip(
        "IMG_5447.MOV",
        0.50,
        6.0,
        hdr=True,
        exposure=SOBA_WARM_GRADE,
        base_scale=1.12,
        crop_left=True,
        trans="fadeblack",
        trans_dur=0.8,
        caption=("戶隱手打蕎麥 · なおすけ  |  HANDMADE SOBA MASTER", 4.5),
    ),
    # 00:42.7 - 00:47.7：たたみ（折麵）——硬切，已裁除轉身後 2 秒空白畫面
    clip(
        "IMG_5448.MOV",
        11.00,
        5.0,
        hdr=True,
        exposure=SOBA_WARM_GRADE,
        base_scale=1.08,
        crop_left=True,
    ),
    # 00:47.7 - 00:50.2：中景切麵濃縮至 2.5s 並右移放大 1.15x，100% 裁出左側 SBC 電視台攝影機！
    clip(
        "IMG_5449.MOV",
        59.00,
        2.5,
        hdr=True,
        exposure=SOBA_WARM_GRADE,
        base_scale=1.15,
        crop_right=True,
    ),
    # 00:50.2 - 00:54.7：切り（刀工特寫高潮）濃縮為 4.5s 俐落刀工節奏＋3% 微推鏡
    clip("IMG_5450.MOV", 11.00, 4.5, hdr=True, exposure=SOBA_WARM_GRADE, zoom=True),
    # 00:54.2 - 01:03.7：職人捧麵甩粉與裝盒收尾（最後 3.80s 提早壓暗砧板入黑，再淡入片尾落款）
    clip("IMG_5450.MOV", 34.50, 9.5, hdr=True, exposure=SOBA_WARM_GRADE, trans="fade"),
]

BEAUTY_OF_ASIA_FULL = "audiojungle-19769325-the-beauty-of-asia/The_Beauty_Of_Asia_by_Serg_Maru_full.wav"

PROJECT = ThemeProject(
    theme_id="togakushi_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="戶隱神社 · 霧雨神木與手打蕎麥",
    title_sub="TOGAKUSHI SHRINE  |  NAGANO, JAPAN",
    outro_text="TOGAKUSHI, NAGANO  ·  OCTOBER 2026",
    color_grade="eq=contrast=1.10:saturation=1.12,colorbalance=rs=-0.02:bs=0.03:rh=0.01:bh=-0.01",
    thumb_color_grade="eq=contrast=1.14:brightness=-0.02:saturation=1.18,colorbalance=rs=-0.02:gs=0.01:bs=0.03:rh=0.01:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.15,
    # 前 4.5s 背景壓暗再加深約 15%（0.34 -> 0.48），確保鳥居後方樹梢亮部絕不吃掉標題字
    intro_dim_alpha=0.48,
    # 片尾黑場淡出提早 0.6s 啟動（3.20 -> 3.80s），讓淺色砧板先壓暗 1.4s 後再淡入落款（停留 1.5s）
    fade_out_sec=3.80,
    outro_dur_sec=2.40,
    outro_fade_in_sec=0.40,
    outro_fade_out_sec=0.50,
    editions={
        "short": EditionSpec(
            name="霧雨神木與職人蕎麥電影精修版 (64秒雙樂章)",
            output_stem="2026_長野戶隱神社_霧雨神木與手打蕎麥_電影版",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BEAUTY_OF_ASIA_FULL],
            # 原 0.19s 對應 00:18.0 穿門鼓點；前段微縮 2.0s 後校準為 2.20s，讓 00:16.0 穿過隨神門精準踩在主鼓點上！
            bgm_start=2.20,
            ambient_volume="0.16",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_戶隱神社_霧雨隨神門.jpg",
            src_file="IMG_5427.MOV",
            timestamp=2.5,
            hdr=True,
            badge="4K 60P  ·  NAGANO CINEMA",
            main_title="戶隱神社 · 霧雨神木",
            sub_title="400年杉並木 × 職人手打蕎麥麵",
            en_footer="TOGAKUSHI SHRINE  |  NAGANO 2026",
            accent_rgba=(150, 232, 185, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_戶隱神社_手打蕎麥職人.jpg",
            src_file="IMG_5450.MOV",
            timestamp=16.0,
            hdr=True,
            badge="4K 60P  ·  ARTISAN SOBA",
            main_title="戶隱手打蕎麥職人",
            sub_title="霧雨千年神木 × 奧社前なおすけ",
            en_footer="TOGAKUSHI SOBA  |  NAGANO 2026",
            accent_rgba=(255, 214, 130, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
