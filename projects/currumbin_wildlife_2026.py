#!/usr/bin/env python3
"""
主題專案檔：2026 澳洲黃金海岸 · 庫倫賓野生動物園 16:9 橫式電影版 (projects/currumbin_wildlife_2026.py)
收錄 25 支橫拍 4K 60fps 素材精選（16 鏡，約 63 秒，2.0:1 紀錄片遮幅）：
  - Slot 1：尤加利樹上的無尾熊
  - Slot 2：澳洲特有動物巡禮（塔斯馬尼亞惡魔、袋鼠草地、變色龍）
  - Slot 3：庫倫賓雨林紅色小火車（含駛過 WildSkies 招牌第一視角）
  - Slot 4：濕地高蹺鴴、WildSkies 猛禽飛行秀、楔尾鷹與紅藍金剛鸚鵡收尾

執行方式：
  .venv/bin/python projects/currumbin_wildlife_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/澳洲親子遊/02-14",
    )
)

SHORT_CLIPS = [
    # ===== Slot 1：尤加利樹上的無尾熊 =====
    # 00:00.0 - 00:06.0：序幕——無尾熊於翠綠尤加利葉間張望（完整承接 5.5s 片頭大標題）
    clip("IMG_9831.MOV", 1.00, 6.0, hdr=True, zoom=True),
    # 00:05.5 - 00:10.0：無尾熊緊抱樹幹近景特寫（5.5s 切入，小標 5.75s 彈出零重疊）
    clip(
        "IMG_9838.MOV",
        0.50,
        4.5,
        hdr=True,
        trans="fade",
        zoom=True,
        caption=("無尾熊保護區  |  KOALA HABITAT", 3.5),
    ),

    # ===== Slot 2：澳洲特有動物巡禮 =====
    # 塔斯馬尼亞惡魔岩台巡遊 -> 硬切正面木台對望
    clip("IMG_9846.MOV", 15.00, 3.8, hdr=True, trans="fade"),
    clip("IMG_9868.MOV", 4.00, 4.0, hdr=True, trans="none"),
    # 袋鼠草地全景 -> 雙袋鼠依偎特寫
    clip(
        "IMG_9848.MOV",
        6.00,
        3.8,
        hdr=True,
        trans="fade",
        caption=("袋鼠草地  |  KANGAROO PADDOCK", 3.0),
    ),
    clip("IMG_9856.MOV", 4.00, 4.8, hdr=True, trans="fade", zoom=True),
    # 枝頭翠綠變色龍特寫
    clip("IMG_9858.MOV", 11.00, 3.5, hdr=True, trans="fade", zoom=True),

    # ===== Slot 3：庫倫賓雨林紅色小火車 =====
    clip(
        "IMG_9866.MOV",
        11.50,
        4.0,
        hdr=True,
        trans="fade",
        caption=("園區小火車  |  MINIATURE TRAIN", 3.2),
    ),
    clip("IMG_9866.MOV", 23.50, 3.5, hdr=True, trans="none"),
    # 列車第一視角駛過 WILDSKIES FREE FLIGHT BIRD SHOW 招牌，自然銜接猛禽秀
    clip("DJI_20260214125846_0019_D.MP4", 57.50, 4.5, hdr=False, trans="fade"),

    # ===== Slot 4：濕地與 WildSkies 猛禽飛行秀 =====
    clip("IMG_9885.MOV", 5.50, 3.6, hdr=True, trans="fade"),
    clip(
        "IMG_9887.MOV",
        4.50,
        3.8,
        hdr=True,
        trans="fade",
        caption=("猛禽飛行秀  |  WILDSKIES BIRD SHOW", 3.0),
    ),
    clip("IMG_9892.MOV", 0.50, 4.0, hdr=True, trans="fade"),
    # 馴鳥師帶猛禽近距離走過小朋友眼前
    clip("IMG_9893.MOV", 1.50, 3.8, hdr=True, trans="none"),
    # 澳洲楔尾鷹佇立木欄
    clip("IMG_9894.MOV", 108.00, 4.5, hdr=True, trans="fade", zoom=True),
    # 紅藍金剛鸚鵡對稱佇立木屋陽台收尾
    clip("IMG_9895.MOV", 2.00, 4.8, hdr=True, trans="fade", zoom=True),
]

ACOUSTIC_TRAVEL_BGM = (
    "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/"
    "Inspiring and Uplifting Acoustic Travel Upbeat Background_01.WAV"
)

PROJECT = ThemeProject(
    theme_id="currumbin_wildlife_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="庫倫賓野生動物園 · 黃金海岸",
    title_sub="CURRUMBIN WILDLIFE SANCTUARY  |  GOLD COAST, AUSTRALIA",
    outro_text="GOLD COAST, AUSTRALIA  ·  FEBRUARY 2026",
    color_grade="eq=contrast=1.06:saturation=1.10,colorbalance=rs=0.01:bs=-0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.10:saturation=1.15,colorbalance=rs=0.01:bs=-0.01:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.12,
    editions={
        "short": EditionSpec(
            name="黃金海岸庫倫賓野生動物園 電影版 (63秒)",
            output_stem="2026_黃金海岸_庫倫賓野生動物園_電影版",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[ACOUSTIC_TRAVEL_BGM],
            ambient_volume="0.12",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_黃金海岸_庫倫賓野生動物園.jpg",
            src_file="IMG_9856.MOV",
            timestamp=5.5,
            hdr=True,
            badge="4K 60P  ·  GOLD COAST AUSTRALIA",
            main_title="庫倫賓野生動物園",
            sub_title="無尾熊 × 袋鼠 × 雨林小火車 × 猛禽飛行秀",
            en_footer="CURRUMBIN WILDLIFE SANCTUARY  |  FEB 2026",
            accent_rgba=(160, 235, 175, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
