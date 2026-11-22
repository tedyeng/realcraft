#!/usr/bin/env python3
"""
主題專案檔：2026 國營昭和記念公園 · 金秋銀杏微電影精修版 (projects/showa_kinen_2026.py)
收錄 60.3 秒 4K 60fps 純淨金秋電影版（2.0:1 紀錄片遮幅，4K 旗艦版 + 720p 分享版）與 2 款 1920x1080 滿版 YouTube 縮圖。

四項導演精修規格：
  1. 移除小火車車廂人物畫面（IMG_6087），盆栽紅楓順暢溶鏡銜接結尾仰拍銀杏樹冠與下搖大道
  2. 前 4.5s 片頭標題期間背景壓暗 36%（平滑恢復）並加深主副標雙層濃黑投影，確保亮色石磚上清晰銳利
  3. 剔除白色雲朵彈跳床（IMG_6049）與帶 3 號指示牌之靜態花架（IMG_6022）；黃金銀杏隧道小標移至 IMG_6027 開頭；仰拍金葉（IMG_6018）起點後移至 24.20s 徹底避開藍色 3 號牌
  4. 同區域一律改為乾淨俐落硬切（Hard Cut），僅於 4 處大場景轉換保留 0.5s 溶鏡；底部黑邊小標放大 15% 並精準垂直居中

執行方式：
  .venv/bin/python projects/showa_kinen_2026.py --edition short --clean-cache
  .venv/bin/python projects/showa_kinen_2026.py --only-thumbnails
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/11-06/國營昭和記念公園銀杏影片素材",
    )
)

# 60.3 秒純淨金秋電影精修版（11 段分鏡，同區域硬切，僅 4 處大場景轉換 0.5s fade）
SHORT_CLIPS = [
    # 00:00.0 - 00:06.0：序幕——石縫間金黃銀杏落葉（前 4.5s 壓暗背景 36%＋加深黑影雙語片頭大標題）
    clip("IMG_6018.MOV", 1.50, 6.0, hdr=True, zoom=True),
    # 00:06.0 - 00:12.0：硬切步入陽光灑落的運河銀杏大道
    clip("IMG_6003.MOV", 1.00, 6.0, hdr=True),
    # 00:11.5 - 00:15.5：【大場景轉換 1】運河噴泉群——金黃銀杏葉前景框住噴水池
    clip(
        "IMG_6008.MOV",
        1.00,
        4.0,
        hdr=True,
        trans="fade",
        caption=("カナール · 運河銀杏並木  |  CANAL GINKGO AVENUE", 4.2),
    ),
    # 00:15.5 - 00:19.5：運河主噴泉雕塑與兩側銀杏大道遠景（硬切）
    clip("IMG_6011.MOV", 0.50, 4.0, hdr=True),
    # 00:19.5 - 00:24.0：五連噴泉斜角透視全景（硬切）
    clip("IMG_6012.MOV", 0.80, 4.5, hdr=True),
    # 00:24.0 - 00:31.5：運河「金黃銀杏鏡面倒影」慢橫搖＋3% 微推鏡（硬切進入高光慢鏡！）
    clip("IMG_6014.MOV", 2.50, 7.5, hdr=True, zoom=True),
    # 00:31.0 - 00:37.8：【大場景轉換 2】黃金銀杏隧道走路主景（已移除花架 3 號牌，小標直上隧道開頭！）
    clip(
        "IMG_6027.MOV",
        0.20,
        6.8,
        hdr=True,
        trans="fade",
        zoom=True,
        caption=("かたらいのイチョウ並木  |  GOLDEN GINKGO TUNNEL", 4.2),
    ),
    # 00:37.8 - 00:42.0：逆光閃耀金黃樹冠與落葉林間（硬切）
    clip("IMG_6031.MOV", 0.60, 4.2, hdr=True),
    # 00:42.0 - 00:45.3：純淨藍天金葉仰拍（硬切；起點後移至 24.20s，徹底避開左側藍色 3 號指示牌！）
    clip("IMG_6018.MOV", 24.20, 3.3, hdr=True),
    # 00:44.8 - 00:53.3：【大場景轉換 3】日本庭園・盆栽苑百年紅楓盆栽（已移除雲朵彈跳床，金黃轉豔紅！）
    clip(
        "IMG_6075.MOV",
        1.20,
        8.5,
        hdr=True,
        trans="fade",
        caption=("日本庭園 · 盆栽苑  |  JAPANESE GARDEN", 4.2),
    ),
    # 00:52.8 - 01:00.3：【大場景轉換 4】仰拍銀杏樹冠與下搖大道收尾（已移除小火車人物；3% 微推鏡＋最後 3.2s 慢淡入黑場）
    clip("IMG_6003.MOV", 26.00, 7.5, hdr=True, trans="fade", zoom=True),
]

INSPIRING_FOLK_SHORT1 = "audiojungle-26423410-inspiring-indie-folk/2. Inspiring Folk - Short version 1.mp3"

PROJECT = ThemeProject(
    theme_id="showa_kinen_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="昭和記念公園 · 金秋銀杏",
    title_sub="SHOWA KINEN PARK  |  AUTUMN IN TOKYO",
    outro_text="SHOWA KINEN PARK, TOKYO  ·  NOVEMBER 2026",
    color_grade="eq=contrast=1.06:saturation=1.03,colorbalance=rs=-0.02:bs=0.03:rh=0.01:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.08,colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01",
    # 2.0:1 紀錄片遮幅（4K 上下各 120px）；底部黑邊小標放大 15% 並精準垂直居中
    bar_h=120,
    caption_font_scale=1.15,
    # 前 4.5s 壓暗石磚落葉背景約 36%（接近 brightness=-0.15 視覺對比）並隨標題淡出平滑恢復
    intro_dim_alpha=0.36,
    fade_out_sec=3.20,
    outro_dur_sec=2.60,
    outro_fade_in_sec=0.50,
    outro_fade_out_sec=0.60,
    editions={
        "short": EditionSpec(
            name="金秋銀杏電影精修版 (60秒純淨金秋版)",
            output_stem="2026_國營昭和記念公園_金秋銀杏_電影版",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[INSPIRING_FOLK_SHORT1],
            bgm_start=0.63,
            ambient_volume="0.12",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_昭和記念公園_黃金銀杏隧道.jpg",
            src_file="IMG_6027.MOV",
            timestamp=4.5,
            hdr=True,
            badge="4K 60P  ·  TOKYO AUTUMN CINEMA",
            main_title="昭和記念公園 · 金秋銀杏",
            sub_title="絕美黃金隧道 · 運河銀杏倒影",
            en_footer="SHOWA KINEN PARK  |  TOKYO 2026",
            accent_rgba=(255, 214, 92, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_昭和記念公園_運河鏡面倒影.jpg",
            src_file="IMG_6014.MOV",
            timestamp=7.0,
            hdr=True,
            badge="4K 60P  ·  TOKYO GOLDEN AUTUMN",
            main_title="東京絕美銀杏海",
            sub_title="昭和記念公園 · 運河鏡面倒影",
            en_footer="SHOWA KINEN PARK  |  NOVEMBER 2026",
            accent_rgba=(255, 214, 92, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
