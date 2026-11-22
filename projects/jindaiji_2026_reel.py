#!/usr/bin/env python3
"""
主題專案檔：2026 東京深大寺 · 秋日古剎 9:16 直式短影音最終精修版 (projects/jindaiji_2026_reel.py)
- 4K 直式典藏版（2160x3840 @ 60fps HEVC）
- 1080p 社群直傳版（1080x1920 @ 60fps H.264 18M +faststart）
- 1080x1920 直式 Reels 封面（兼顧 IG 個人頁 4:5 安全區）

五項導演精修規格：
  1. 片頭 00:00–00:02.6 背景壓暗 25%+ 並隨文字淡出平滑恢復，主副標放大 15%+ 搭配雙層加深黑影
  2. 半透明黑底地點小標上移至距離底部 33%（IG Reels 安全區），不動の滝標示為 FUDO WATERFALL
  3. 全片改為乾淨俐落硬切（Hard Cut）並精準對齊 112 BPM 木吉他配樂節拍；移除重複本堂遠景 IMG_6136
  4. 古茶屋紅燈籠人潮（IMG_6147）前移至表參道逛街段落（~00:08.6）；改以玫瑰花手水（IMG_6143）作為餘韻收尾，最後 2.2s 慢淡入黑場，片尾落款清晰停留 1.65s 後淡出
  5. 更換為輕快溫暖木吉他配樂（Acoustic Guitar V4.wav），最後 2.0s 平滑淡出

執行方式：
  .venv/bin/python projects/jindaiji_2026_reel.py --edition reel --thumbnails --clean-cache
  .venv/bin/python projects/jindaiji_2026_reel.py --edition reel --no-music
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/11-07/深大寺 Reel 素材",
    )
)

# 35.36 秒最終精修分鏡（11 鏡全硬切，依 112 BPM 木吉他 1 拍 = 0.5357s 對拍編排，共 66 拍）
REEL_CLIPS = [
    # 00:00.00 - 00:04.29 (8拍)：深沙大王堂（片頭 Hook + 壓暗背景至 2.6s 平滑恢復 + 放大主副標）
    clip("IMG_6128.MOV", 0.50, 4.29, hdr=True, zoom=True),
    # 00:04.29 - 00:06.43 (4拍)：境內湧泉清溪
    clip("IMG_6130.MOV", 1.20, 2.14, hdr=True),
    # 00:06.43 - 00:08.57 (4拍)：深大寺表參道光影人潮
    clip("IMG_6132.MOV", 1.80, 2.14, hdr=True),
    # 00:08.57 - 00:11.25 (5拍)：紅燈籠古茶屋與表參道逛街人潮（從原片尾前移至表參道段落）
    clip("IMG_6147.MOV", 1.00, 2.68, hdr=True),
    # 00:11.25 - 00:13.39 (4拍)：表參道老舖「草もち」旗幟飄揚
    clip("IMG_6133.MOV", 1.80, 2.14, hdr=True),
    # 00:13.39 - 00:16.61 (6拍)：不動の滝雙龍湧泉（IG 安全區 33% 高度小標）
    clip(
        "IMG_6134.MOV",
        0.50,
        3.21,
        hdr=True,
        caption=("不動の滝  |  FUDO WATERFALL", 2.4),
    ),
    # 00:16.61 - 00:19.29 (5拍)：江戶時代茅草山門（俐落硬切，並銜接木吉他副歌推升）
    clip(
        "IMG_6135.MOV",
        2.00,
        2.68,
        hdr=True,
        caption=("深大寺 · 山門  |  SANMON GATE", 2.2),
    ),
    # 00:19.29 - 00:23.57 (8拍)：本堂廣場菊花展與七五三和服小朋友（已移除重複本堂 IMG_6136）
    clip("IMG_6145.MOV", 2.20, 4.29, hdr=True),
    # 00:23.57 - 00:26.25 (5拍)：本堂五色幕 × 秋日菊花塔鮮明特寫
    clip("IMG_6146.MOV", 1.60, 2.68, hdr=True),
    # 00:26.25 - 00:30.00 (7拍)：常香爐插香與陽光下嫋嫋線香
    clip("IMG_6138.MOV", 0.20, 3.75, hdr=True),
    # 00:30.00 - 00:35.36 (10拍)：秋薔薇花手水餘韻收尾（3% 微推鏡，小標結束後最後 2.2s 緩慢入黑＋落款停留 1.65s）
    clip(
        "IMG_6143.MOV",
        0.10,
        5.36,
        hdr=True,
        zoom=True,
        caption=("秋薔薇 · 花手水  |  ROSE HANACHOZU", 2.1),
    ),
]

ACOUSTIC_GUITAR_V4 = "audiojungle-28299565-acoustic-guitar/V4.wav"

PROJECT = ThemeProject(
    theme_id="jindaiji_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="深大寺 · 東京秘境",
    title_sub="JINDAIJI TEMPLE  |  CHOFU, TOKYO",
    outro_text="JINDAIJI, TOKYO  ·  NOVEMBER 2026",
    # 保留東京晴朗秋陽、古木翠綠與五色幕／花手水自然濃郁層次
    color_grade="eq=contrast=1.06:saturation=1.06,colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.10,colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01",
    # 前 2.6s 壓暗背景約 28%（相當於 brightness=-0.12 視覺壓暗力道），隨標題 2.60s–3.05s 平滑恢復原亮度
    intro_dim_alpha=0.28,
    title_start_sec=0.15,
    title_fade_in_sec=0.35,
    title_fade_out_start=2.60,
    title_fade_out_sec=0.45,
    # 地點小標上移至距離底部約 33% 高度（文字頂部 65.5%，膠囊中心 ~66.8%）
    caption_y_ratio=0.655,
    # 最後 2.2s 緩慢壓暗至黑場；片尾落款於最後 2.60s 出現（0.40s 淡入 -> 1.70s 清晰停留 -> 0.50s 淡出）
    fade_out_sec=2.20,
    outro_dur_sec=2.60,
    outro_fade_in_sec=0.40,
    outro_fade_out_sec=0.50,
    grain_strength=2,
    editions={
        "reel": EditionSpec(
            name="東京深大寺 9:16 直式短影音最終精修版 (35.4秒 · 112 BPM 硬切對拍)",
            output_stem="2026_東京深大寺_秋日古剎_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[ACOUSTIC_GUITAR_V4],
            bgm_start=0.20,  # 略過開頭 0.20s 靜音，讓木吉他第 1 拍精準對齊 00:00.00
            ambient_volume="0.14",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_東京深大寺_古剎秘境版.jpg",
            src_file="IMG_6128.MOV",
            timestamp=2.8,
            hdr=True,
            badge="TOKYO HIDDEN GEM  ·  深大寺",
            main_title="深大寺 · 東京秘境",
            sub_title="離新宿30分鐘 · 千年古剎散步",
            en_footer="JINDAIJI TEMPLE  |  CHOFU, TOKYO",
            accent_rgba=(255, 210, 130, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_東京深大寺_秋薔薇花手水版.jpg",
            src_file="IMG_6143.MOV",
            timestamp=2.8,
            hdr=True,
            badge="AUTUMN LIMITED  ·  秋季限定",
            main_title="深大寺 · 花手水",
            sub_title="秋薔薇綻放 · 東京古寺湧泉",
            en_footer="JINDAIJI TEMPLE  |  NOVEMBER 2026",
            accent_rgba=(255, 175, 198, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_3_東京深大寺_茅草山門版.jpg",
            src_file="IMG_6135.MOV",
            timestamp=4.8,
            hdr=True,
            badge="EDO HERITAGE  ·  東京古剎",
            main_title="深大寺 · 千年山門",
            sub_title="江戶茅草古門 · 秋日慢旅",
            en_footer="JINDAIJI TEMPLE  |  CHOFU, TOKYO",
            accent_rgba=(255, 214, 140, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_4_東京深大寺_五色幕菊花展版.jpg",
            src_file="IMG_6146.MOV",
            timestamp=2.6,
            hdr=True,
            badge="TOKYO AUTUMN  ·  秋日祭典",
            main_title="深大寺 · 秋彩古寺",
            sub_title="五色幕與秋菊 · 東京調布秘境",
            en_footer="JINDAIJI TEMPLE  |  NOVEMBER 2026",
            accent_rgba=(255, 224, 125, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
