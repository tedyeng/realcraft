#!/usr/bin/env python3
"""
主題專案檔：2026 澳洲雪梨市區觀光旅遊紀錄片 (projects/sydney_city_2026.py)
從午後晴空港灣一路走到璀璨百年夜色（16 鏡，約 63 秒，4K 60fps 2.0:1 紀錄片遮幅）：
  - Chapter 1：雪梨歌劇院 & 環形碼頭港灣（貝殼建築、港灣步道、天際線與渡輪過海港大橋）
  - Chapter 2：海德公園 & 聖瑪莉大教堂（林蔭大道、阿奇博爾德噴泉與哥德式雙塔同框）
  - Chapter 3：雪梨塔觀景台（高空 360° 俯瞰雪梨港與海岸白帆）
  - Chapter 4：維多利亞女王大廈 QVB 夜色（0.8s 過黑轉場進入百年穹頂與新春火紅裝置藝術）

執行方式：
  .venv/bin/python projects/sydney_city_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/澳洲親子遊/02-11",
    )
)

SHORT_CLIPS = [
    # ===== Chapter 1：雪梨歌劇院 & 環形碼頭港灣（大幅擴充歌劇院多角度精華）=====
    # 00:00.0 - 00:06.0：序幕——晴空下潔白閃耀的雪梨歌劇院貝殼屋頂（完整承接 5.5s 片頭大標題）
    clip("IMG_9649.MOV", 1.50, 6.0, hdr=True, zoom=True),
    # 歌劇院廣場平穩推進，歌劇院與海港大橋同框
    clip(
        "DJI_20260211115554_0003_D.MP4",
        17.00,
        4.2,
        hdr=False,
        trans="fade",
        caption=("雪梨歌劇院 · 港灣步道  |  SYDNEY OPERA HOUSE", 3.4),
    ),
    # 歌劇院貝殼瓷磚結構與大階梯近景仰拍
    clip("IMG_9649.MOV", 13.50, 4.2, hdr=True, trans="fade", zoom=True),
    # 漫步港灣步道迎向歌劇院全景
    clip("DJI_20260211125118_0004_D.MP4", 5.00, 4.2, hdr=False, trans="fade"),
    # 歌劇院寬闊前庭與藍天貝殼全景
    clip("DJI_20260211125118_0004_D.MP4", 53.00, 4.0, hdr=False, trans="fade"),
    # 港邊露台俯瞰 Opera Bar 與雪梨海港大橋
    clip("DJI_20260211125118_0004_D.MP4", 140.50, 4.2, hdr=False, trans="fade"),
    # 環形碼頭摩天大樓天際線與郵輪
    clip("IMG_9651.MOV", 2.00, 4.0, hdr=True, trans="fade", zoom=True),
    # 渡輪緩緩駛過雪梨海港大橋之下
    clip("IMG_9655.MOV", 13.50, 4.4, hdr=True, trans="fade", zoom=True),

    # ===== Chapter 2：海德公園 & 聖瑪莉大教堂 =====
    clip(
        "IMG_9669.MOV",
        5.50,
        4.0,
        hdr=True,
        trans="fade",
        caption=("海德公園 · 聖瑪莉大教堂  |  HYDE PARK & ST MARY'S", 3.2),
    ),
    clip("IMG_9676.MOV", 0.50, 3.8, hdr=True, trans="fade", zoom=True),
    clip("IMG_9679.MOV", 2.00, 4.5, hdr=True, trans="fade", zoom=True),

    # ===== Chapter 3：雪梨塔觀景台 =====
    clip(
        "IMG_9681.MOV",
        14.50,
        3.8,
        hdr=True,
        trans="fade",
        caption=("雪梨塔觀景台  |  SYDNEY TOWER EYE", 3.0),
    ),
    clip("IMG_9682.MOV", 0.50, 4.2, hdr=True, trans="fade", zoom=True),
    clip("IMG_9683.MOV", 1.00, 3.8, hdr=True, trans="fade"),

    # ===== Chapter 4：維多利亞女王大廈 QVB 夜色（精簡為 2 鏡典雅收尾）=====
    clip(
        "DJI_20260211163549_0005_D.MP4",
        0.50,
        4.2,
        hdr=False,
        trans="fadeblack",
        trans_dur=0.8,
        caption=("維多利亞女王大廈  |  QUEEN VICTORIA BUILDING", 3.2),
    ),
    clip("IMG_9692.MOV", 19.00, 4.8, hdr=True, trans="fade", zoom=True),
]

# 全新配樂（與庫倫賓兩支影片完全不同）：氣勢溫潤開闊的旅遊紀錄片配樂
SYDNEY_BGM = "audiojungle-10631243-this-amazing-world/This Amazing World 1.wav"

PROJECT = ThemeProject(
    theme_id="sydney_city_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="雪梨市區散步 · 港灣與百年建築",
    title_sub="SYDNEY CITY WALK  |  NEW SOUTH WALES, AUSTRALIA",
    outro_text="SYDNEY, AUSTRALIA  ·  FEBRUARY 2026",
    color_grade="eq=contrast=1.06:saturation=1.09,colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.10:saturation=1.14,colorbalance=rs=-0.01:bs=0.02:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.12,
    editions={
        "short": EditionSpec(
            name="2026 澳洲雪梨市區觀光旅遊紀錄片 (63秒)",
            output_stem="2026_雪梨市區觀光_旅遊紀錄片",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[SYDNEY_BGM],
            ambient_volume="0.10",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_雪梨市區觀光_旅遊紀錄片.jpg",
            src_file="IMG_9649.MOV",
            timestamp=3.0,
            hdr=True,
            badge="4K 60P  ·  SYDNEY AUSTRALIA",
            main_title="雪梨市區散步",
            sub_title="歌劇院 × 聖瑪莉大教堂 × 雪梨塔 × QVB 夜色",
            en_footer="SYDNEY CITY DOCUMENTARY  |  FEB 2026",
            accent_rgba=(135, 215, 255, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
