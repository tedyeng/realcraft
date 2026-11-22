#!/usr/bin/env python3
"""
新影片主題專案範本 (projects/theme_template.py)
未來有新的旅遊或影片主題時，請複製此檔案為 `projects/<new_theme>.py`，
填入素材路徑、標題、各版本分鏡與縮圖設定即可直接執行：
  ../.venv/bin/python projects/<new_theme>.py --edition short --thumbnails
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

PROJECT = ThemeProject(
    theme_id="new_trip_template",
    source_dir=Path("/Volumes/ExternalSSD/Video/YourTripFolder"),
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path.home() / "Movies",
    title_main="主標題 · 旅程名稱",
    title_sub="LOCATION, COUNTRY  |  ELEVATION / TAGLINE",
    outro_text="LOCATION  ·  MONTH YEAR",
    editions={
        "short": EditionSpec(
            name="終極電影版 (80–95秒精華)",
            output_stem="新旅程_終極電影版",
            bgm_mode="single",
            bgm_tracks=[
                "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/Inspiring and Uplifting Acoustic Travel Upbeat Background_01.WAV",
            ],
            ambient_volume="0.08",
            clips=[
                # 範例分鏡：請替換為階段一分析與縮圖排雷後的實際檔名與秒數
                clip("IMG_0001.MOV", 0.0, 5.5, hdr=True),
                clip("IMG_0002.MOV", 2.0, 4.0, hdr=True, trans="fade", caption=("地點名稱  |  LOCATION NAME", 3.5)),
                clip("DJI_0001.MP4", 10.0, 4.5, zoom=True),
                clip("DJI_0002.MP4", 2.0, 8.0, trans="fade", zoom=True, base_scale=1.12, crop_down=True),
            ],
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_終極電影版.jpg",
            src_file="IMG_0001.MOV",
            timestamp=2.5,
            hdr=True,
            badge="4K 60P  ·  CINEMATIC EDITION",
            main_title="主標題名稱",
            sub_title="副標題亮點描述",
            en_footer="LOCATION  |  YEAR",
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
