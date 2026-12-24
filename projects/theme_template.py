#!/usr/bin/env python3
"""
新影片主題專案範本 (projects/theme_template.py)
未來有新的旅遊或影片主題時，請複製此檔案為 `projects/<new_theme>.py`，
填入素材路徑、標題、各版本分鏡與縮圖設定即可直接執行：
  # 1. 自動偵測配樂鼓點秒數（供 beat_anchor 設定）：
  .venv/bin/python projects/<new_theme>.py --detect-beats

  # 2. 快速預覽模式（720p 30fps 免底片顆粒極速算圖，確認對拍與字幕）：
  .venv/bin/python projects/<new_theme>.py --edition short --preview

  # 3. 正式算圖 4K + 720p/1080p + 縮圖 + 自動輸出章節時間軸文件：
  .venv/bin/python projects/<new_theme>.py --edition short --thumbnails --sync-doc
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from reelcraft import EditionSpec, ThemeProject, ThumbnailSpec, YouTubePublishSpec, beats, clip, run_theme_cli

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
                # 範例分鏡：支援 beat_anchor 自動鼓點對拍、ambient/mute 分鏡 ASMR 原音與 pan_x/pan_y 連續構圖偏移
                clip("IMG_0001.MOV", 0.0, 5.5, hdr=True),
                clip("IMG_0002.MOV", 2.0, 4.0, hdr=True, trans="fade", caption=("地點名稱  |  LOCATION NAME", 3.5)),
                # beat_anchor=18.5：自動反推 bgm_start 讓此鏡切入點 100% 咬合配樂 18.5s 鼓點
                clip("DJI_0001.MP4", 10.0, 4.5, zoom=True, beat_anchor=18.5),
                # ambient=0.40：單鏡凸顯現場 ASMR 原音（並自動讓 BGM 微幅閃避）；pan_x=0.35：向右微移 35% 構圖
                clip("DJI_0002.MP4", 2.0, 8.0, trans="fade", zoom=True, base_scale=1.12, pan_x=0.35, ambient=0.40),
            ],
            # 選用：YouTube 固定中繼欄位（長篇標題／說明建議維護於 docs/themes/<id>.md 並透過 reelcraft publish draft 產生）
            # youtube=YouTubePublishSpec(category_id="19", playlist="旅遊影片清單", thumbnail_filename="YT縮圖_1_終極電影版.jpg"),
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
            edition="short",
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
