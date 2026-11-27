#!/usr/bin/env python3
"""
主題專案檔：2026 東京皇居 5 公里晨跑 · 零紅綠燈的江戶古城與摩天樓路線（最終精修版）
收錄 70.9 秒 4K 60fps 動感節奏電影版（2.0:1 紀錄片遮幅，4K 旗艦版 + 720p 分享版）與 2 款 1920x1080 滿版 YouTube 縮圖。

最終 4 項導演精修：
  1. 片尾落款年份確認為正體精準落款：`IMPERIAL PALACE 5K, TOKYO  ·  NOVEMBER 2026`
  2. 取消片頭 00:04 樹影與車流疊化（xfade），改為標題淡出後 00:04.25 俐落硬切（Hard Cut）進入 0.0 KM 半藏門起跑
  3. 精簡中段直路強化節奏：皇居外苑空曠平地縮短 2 秒（4.17s→2.08s），丸之內石墩大道後半段濃縮至 3.13s（6.24s→3.13s），
     並將大手濠垂柳起點前移至 935.2s（白帽跑者超車，5.20s 精準對齊 00:41.74 副歌大爆發！）
  4. 純淨化 5.0 KM 完跑結尾：改取 224.8–229.47s（4.67s，100% 避開 230s 上班族與 231s 紅藍交通標誌），
     總片長收斂至 70.93s 精準對齊配樂第 34 小節樂句收束點並提前 3.5s 壓暗入黑

執行方式：
  .venv/bin/python projects/imperial_palace_run_2026.py --edition short --preview
  caffeinate -i .venv/bin/python projects/imperial_palace_run_2026.py --edition short --sync-doc --clean-cache
  .venv/bin/python projects/imperial_palace_run_2026.py --only-thumbnails
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/11-02/皇居跑步影片素材",
    )
)

# 晨間陰影提亮微調（讓日出前段護城河、木構城門與黑松層次通透乾淨）
EARLY_LIFT = "eq=brightness=0.03:gamma=1.04"
# iPhone HDR 長焦開場微調（壓實對比並融合 DJI 晨光調性）
IPHONE_OPEN = "eq=contrast=1.05:brightness=-0.02:saturation=1.04"

# 70.93 秒最終精修動感 5K 晨跑電影版（17 鏡，115.1 BPM 精準對拍：8.42s 第一重拍、41.74s 副歌爆發、70.93s 第 34 小節收束）
SHORT_CLIPS = [
    # ===== 序幕：東京晨跑氛圍開場 (00:00.00 - 00:08.42，硬切零疊影！) =====
    # 00:00.00 - 00:04.25：iPhone 4K 長焦——晨光秋樹下紅衣跑團輕快掠過（標題於 4.10s 完全淡出，零疊影！）
    clip(
        "IMG_5700.MOV",
        17.50,
        4.25,
        hdr=True,
        exposure=IPHONE_OPEN,
        zoom=True,
        base_scale=1.08,
        pan_y=-0.85,
    ),
    # 00:04.25 - 00:08.42 (2小節，乾淨硬切 Hard Cut！)：0.0 KM 半藏門起跑——切入第一人稱視角展開序幕
    clip(
        "DJI_20261102075449_0023_D.MP4",
        20.00,
        4.17,
        hdr=False,
        exposure=EARLY_LIFT,
        mute=True,
        caption=("0.0 KM · 半藏門起跑  |  HANZOMON START", 3.4),
    ),

    # ===== 第一樂章：江戶古城門 × 現代摩天樓 (00:08.42 - 00:41.74，精準 16 小節！) =====
    # 00:08.42 - 00:12.59 (2小節，精準踩 8.42s 第一重拍！)：櫻田濠鏡面護城河倒映魚鱗晨雲與霞關天際線
    clip(
        "DJI_20261102075449_0023_D.MP4",
        340.50,
        4.17,
        hdr=False,
        exposure=EARLY_LIFT,
        beat_anchor=8.42,
        caption=("0.8 KM · 櫻田濠  |  SAKURADA-BORI MOAT", 3.5),
    ),
    # 00:12.59 - 00:16.75 (2小節)：接近白牆黑瓦江戶城櫓與古石垣護城河（避開施工鐵網）
    clip(
        "DJI_20261102075449_0023_D.MP4",
        518.50,
        4.16,
        hdr=False,
        exposure=EARLY_LIFT,
        caption=("1.2 KM · 櫻田門  |  SAKURADAMON GATE", 4.0),
    ),
    # 00:16.75 - 00:20.92 (2小節，全片核心神鏡 1/2)：步入 400 年江戶木構櫻田門暗門廊（停於 554.97s，100% 零手勢穿幫）
    clip(
        "DJI_20261102075449_0023_D.MP4",
        550.80,
        4.17,
        hdr=False,
        exposure=EARLY_LIFT,
        mute=True,
    ),
    # 00:20.92 - 00:25.08 (2小節，全片核心神鏡 2/2)：重拍硬切衝出木構城門——豁然開朗直見陽光與東京摩天樓！
    clip(
        "DJI_20261102075449_0023_D.MP4",
        556.10,
        4.16,
        hdr=False,
        exposure=EARLY_LIFT,
        mute=True,
    ),
    # 00:25.08 - 00:27.16 (1小節，精修縮短 2 秒！)：皇居外苑開闊晨光廣場俐落過場
    clip(
        "DJI_20261102075449_0023_D.MP4",
        602.00,
        2.08,
        hdr=False,
        exposure=EARLY_LIFT,
    ),
    # 00:27.16 - 00:33.41 (3小節)：皇居最經典構圖——左側蒼勁黑松、前方白衣跑者、正面丸之內摩天樓群！
    clip(
        "DJI_20261102075449_0023_D.MP4",
        792.00,
        6.25,
        hdr=False,
        exposure=EARLY_LIFT,
        caption=("2.0 KM · 皇居外苑 · 丸之內  |  MARUNOUCHI SKYLINE", 4.2),
    ),
    # 00:33.41 - 00:36.54 (1.5小節，精修濃縮至 3.13s！)：保留圓形花崗岩車阻與丸之內大樓天際線最開闊精華
    clip(
        "DJI_20261102075449_0023_D.MP4",
        858.00,
        3.13,
        hdr=False,
        exposure=EARLY_LIFT,
    ),
    # 00:36.54 - 00:41.74 (2.5小節，935.2–940.4s 100% 避開左側樹幹白帶)：大手濠翠綠垂柳與白帽跑者超車，銜接副歌爆發！
    clip(
        "DJI_20261102075449_0023_D.MP4",
        935.20,
        5.20,
        hdr=False,
        exposure=EARLY_LIFT,
        caption=("2.6 KM · 大手濠 · 垂柳步道  |  OTE-BORI WILLOWS", 3.6),
    ),

    # ===== 第二樂章（副歌爆發！）：鏡面護城河 × 金秋晨光衝刺 (00:41.74 - 01:10.93，每 2 小節動感硬切！) =====
    # 00:41.74 - 00:45.91 (2小節，精準踩 41.74s 副歌爆發！)：竹橋前鏡面護城河，湛藍天空與古橋倒影清晰如畫
    clip(
        "DJI_20261102075449_0023_D.MP4",
        1299.00,
        4.17,
        hdr=False,
    ),
    # 00:45.91 - 00:50.08 (2小節)：金色朝陽正式灑落竹橋步道，地面拖曳清透修長樹影與跑者剪影！
    clip(
        "DJI_20261102075449_0023_D.MP4",
        1319.50,
        4.17,
        hdr=False,
        caption=("3.2 KM · 竹橋 · 晨光樹影  |  TAKEBASHI MORNING LIGHT", 3.5),
    ),
    # 00:50.08 - 00:54.25 (2小節)：跨越經典青綠欄杆橋，與成群東京晨跑者並肩前行
    clip(
        "DJI_20261102075449_0023_D.MP4",
        1414.50,
        4.17,
        hdr=False,
    ),
    # 00:54.25 - 00:58.42 (2小節)：北之丸公園森綠陽光小徑（100% 避開建築與紅錐）
    clip(
        "DJI_20261102075449_0023_D.MP4",
        1559.20,
        4.17,
        hdr=False,
    ),
    # 00:58.42 - 01:02.59 (2小節)：千鳥ヶ淵碧綠護城河、木欄杆與澄澈秋日藍天
    clip(
        "DJI_20261102082458_0024_D.MP4",
        45.00,
        4.17,
        hdr=False,
        caption=("4.4 KM · 千鳥ヶ淵  |  CHIDORIGAFUCHI MOAT", 3.5),
    ),
    # 01:02.59 - 01:06.76 (2小節)：跟隨身穿「Run」字樣黑衣跑者奔向半藏門最後衝刺！
    clip(
        "DJI_20261102082458_0024_D.MP4",
        179.80,
        4.17,
        hdr=False,
    ),
    # 01:06.26 - 01:10.93 (0.5s fade 進場＋3% 微推鏡，224.80–229.47s)：100% 避開 230s 上班族與 231s 紅藍交通標誌，純淨晨光樹蔭銜接 0.6s fadeblack 進入 4K 地圖軌跡片尾！
    clip(
        "DJI_20261102082458_0024_D.MP4",
        224.80,
        4.67,
        hdr=False,
        trans="fade",
        zoom=True,
        caption=("5.0 KM · 皇居一圈完跑  |  ZERO TRAFFIC LIGHTS · 5K COMPLETE", 3.4),
    ),
]

INDIE_POP_SHORT = "audiojungle-20810895-indie-pop/File B (Short version).wav"

PROJECT = ThemeProject(
    theme_id="imperial_palace_run_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="東京皇居 · 5公里晨跑",
    title_sub="IMPERIAL PALACE 5K RUN  |  ZERO TRAFFIC LIGHTS",
    outro_text="IMPERIAL PALACE 5K, TOKYO  ·  NOVEMBER 2026",
    # 清新通透東京秋晨色調：乾淨對比、鮮活綠意與藍天、微微暖金高光
    color_grade="eq=contrast=1.08:brightness=0.01:saturation=1.12,colorbalance=rs=-0.01:gs=0.01:bs=0.02:rh=0.03:gh=0.01:bh=-0.02",
    thumb_color_grade="eq=contrast=1.12:brightness=0.02:saturation=1.18,colorbalance=rs=-0.01:gs=0.01:bs=0.02:rh=0.03:gh=0.01:bh=-0.02",
    # 2.0:1 紀錄片遮幅（4K 上下各 120px），保有極佳第一人稱道路與天空視野
    bar_h=120,
    caption_font_scale=1.12,
    # 片頭前 4.1s 壓暗晨光背景 40%，標題於 00:04.25 硬切前乾淨淡出完畢
    intro_dim_alpha=0.40,
    title_start_sec=0.40,
    title_fade_in_sec=0.70,
    title_fade_out_start=3.40,
    title_fade_out_sec=0.70,
    # 片尾自 67.43s 啟動 3.5s 黑場淡出（對應配樂 67.93–70.93s 3 秒尾奏淡出），落款純淨停留於壓暗晨光樹影上
    fade_out_sec=3.50,
    outro_dur_sec=2.40,
    outro_fade_in_sec=0.40,
    outro_fade_out_sec=0.50,
    grain_strength=2,
    editions={
        "short": EditionSpec(
            name="東京皇居 5K 晨跑電影版 · 含 4K Garmin GPX 軌跡地圖片尾 (77.8秒)",
            output_stem="2026_東京皇居_5K晨跑_零紅綠燈路線",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[INDIE_POP_SHORT],
            bgm_start=0.0,
            ambient_volume="0.06",
            custom_outro_video=Path.home() / "Movies" / "imperial_palace_map_outro.mp4",
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_東京皇居5K晨跑_穿越櫻田門.jpg",
            src_file="DJI_20261102075449_0023_D.MP4",
            timestamp=555.0,
            hdr=False,
            badge="4K 60P  ·  TOKYO RUNNING GUIDE",
            main_title="東京皇居 5K 晨跑",
            sub_title="0紅綠燈 · 穿越400年江戶城門與丸之內",
            en_footer="IMPERIAL PALACE 5K RUN  |  TOKYO 2026",
            accent_rgba=(255, 214, 102, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_東京皇居5K晨跑_丸之內天際線.jpg",
            src_file="DJI_20261102075449_0023_D.MP4",
            timestamp=794.5,
            hdr=False,
            badge="4K 60P  ·  BUCKET LIST 5K",
            main_title="此生必跑 · 東京皇居",
            sub_title="一圈5公里 · 古城黑松 × 摩天樓天際線",
            en_footer="TOKYO IMPERIAL PALACE  |  5KM LOOP",
            accent_rgba=(135, 224, 255, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
