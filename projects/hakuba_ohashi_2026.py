#!/usr/bin/env python3
"""
主題專案檔：2026 白馬大橋日出 · 白馬三山晨光鎏金 (projects/hakuba_ohashi_2026.py)
收錄 48 秒精修電影版（2.0:1 山岳紀錄片比例，4K 旗艦版 + 720p 分享版）與 1920x1080 滿版 YouTube 縮圖設定。

執行方式：
  .venv/bin/python projects/hakuba_ohashi_2026.py --edition short --clean-cache
  .venv/bin/python projects/hakuba_ohashi_2026.py --edition short --thumbnails --clean-cache
  .venv/bin/python projects/hakuba_ohashi_2026.py --edition short --no-music
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/10-29/白馬大橋日出影片素材",
    )
)

# 精修電影版 (~48 秒，4 段緊扣白馬三山主角的流暢溶鏡分鏡，全片僅保留 2 個黑邊地點小標)
SHORT_CLIPS = [
    # 00:00.0 - 00:15.5：松川溪流緩慢上搖，揭開日照金黃山巒與雪白白馬三山（0.0-4.5s 壓暗河床碎石，隨標題淡出平滑恢復原亮度）
    clip("IMG_5184.MOV", 0.0, 15.5, hdr=True),
    # 00:15.0 - 00:31.0：中長焦壓縮特寫白馬三山朝燒（Morgenrot）金光雪峰，於 00:31 提早收尾避開左側滑雪道山坡
    clip(
        "IMG_5191.MOV",
        0.5,
        16.0,
        hdr=True,
        trans="fade",
        caption=("白馬三山 · 朝燒  |  HAKUBA SANZAN  2,932M", 4.2),
    ),
    # 00:30.5 - 00:38.5：拉回廣角山谷視野，將白馬三山穩穩留在畫面右側黃金構圖，與蜿蜒松川溪谷交織
    clip("IMG_5184.MOV", 15.5, 8.0, hdr=True, trans="fade"),
    # 00:38.0 - 00:48.0：白馬大橋經典對稱構圖＋靠上裁切（crop_up=True）3% 緩慢推鏡收尾，確保雪峰上方保有完整藍天呼吸空間
    clip(
        "IMG_5193.MOV",
        0.2,
        10.0,
        hdr=True,
        trans="fade",
        zoom=True,
        crop_up=True,
        caption=("松川 · 白馬大橋  |  MATSUKAWA RIVER  06:30", 3.8),
    ),
]

PIANO_ORCHESTRA_60S = (
    "audiojungle-26691354-emotional-uplifting-cinematic-piano-orchestra/"
    "Emotional Uplifting Cinematic Piano Orchestra 60s wav.wav"
)

PROJECT = ThemeProject(
    theme_id="hakuba_ohashi_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    title_main="白馬三山 · 晨光鎏金",
    title_sub="HAKUBA OHASHI  |  FIRST LIGHT",
    outro_text="HAKUBA, NAGANO  ·  OCTOBER 2026",
    # 針對日出金光素材特別取消高光偏暖（rh=0.00:bh=0.00）並收斂飽和度，保留冷調陰影層次且避免雪峰過黃
    color_grade="eq=contrast=1.06:saturation=1.04,colorbalance=rs=-0.02:bs=0.03:rh=0.00:bh=0.00",
    thumb_color_grade="eq=contrast=1.08:saturation=1.08,colorbalance=rs=-0.01:bs=0.02:rh=0.00:bh=0.00",
    # 2.0:1 山岳紀錄片遮幅（4K 上下各 120px），釋放雪山垂直呼吸空間
    bar_h=120,
    # 片頭 0.0-4.5s 加強背景壓暗對比，帶出「暗溪谷 → 亮晨光」破曉層次
    intro_dim_alpha=0.45,
    editions={
        "short": EditionSpec(
            name="晨光電影版 (48秒導演精修)",
            output_stem="2026_白馬大橋日出_白馬三山晨光鎏金_電影版",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[PIANO_ORCHESTRA_60S],
            ambient_volume="0.15",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_白馬三山_晨光鎏金.jpg",
            src_file="IMG_5193.MOV",
            timestamp=5.0,
            hdr=True,
            badge="4K 60P  ·  CINEMATIC EDITION",
            main_title="白馬三山 · 晨光鎏金",
            sub_title="白馬大橋破曉 · 日照北阿爾卑斯",
            en_footer="HAKUBA OHASHI  |  FIRST LIGHT 2026",
            accent_rgba=(255, 206, 115, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
