#!/usr/bin/env python3
"""
主題專案檔：2026 東京神代植物公園 · 秋日玫瑰花展與熱帶大溫室最終版 (projects/jindai_botanical_2026_reel.py)
與深大寺相鄰（步行 3 分鐘順遊），9:16 直式短影音（Instagram Reels / Facebook Reels / YouTube Shorts）：
  - 4K 直式典藏版（2160x3840 @ 60fps HEVC）
  - 1080p 社群直傳版（1080x1920 @ 60fps H.264 18M +faststart）
  - 4 款 1080x1920 直式 IG 封面（兼顧 IG 個人頁 3:4 / 4:5 安全區）

最終 4 項微調：
  1. 「深大寺門」（IMG_6152）移至最前作為開頭，呈現「入園 → 歐風噴水池與玫瑰園 → 四色玫瑰特寫 → 大溫室」一氣呵成動線
  2. 移除露泥土之過渡俯拍（IMG_6169），粉白玫瑰直接硬切進入大溫室，省下秒數加長秋海棠花水盆（3.34s）與逆光蒲葦（3.34s）
  3. 全片地點小標統一左邊距 x=54 (@1080p) 與固定膠囊 Y 高度，長字串「熱帶植物大溫室 | TROPICAL CONSERVATORY」字體自動微縮 10% 防貼邊
  4. 結尾林間溪流黑場淡出提早啟動（fade_out_sec=3.05s），背景明顯壓暗後再淡入片尾落款（outro_dur_sec=2.35s，停留 1.55s），杜絕水面反光干擾

執行方式：
  .venv/bin/python projects/jindai_botanical_2026_reel.py --edition reel --clean-cache
  .venv/bin/python projects/jindai_botanical_2026_reel.py --only-thumbnails
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/11-07/神代植物園 Reel 素材",
    )
)

# 36.77 秒最終版全硬切對拍分鏡（14 鏡，依 107.7 BPM 輕快木吉他 1 拍 = 0.5571s 編排，共 66 拍）
REEL_CLIPS = [
    # 00:00.00 - 00:03.90 (7拍)：深大寺門木造入口（入園開場＋3% Zoom＋前 2.6s 壓暗 28% 與放大主副標）
    clip("IMG_6152.MOV", 0.40, 3.90, hdr=True, zoom=True),
    # 00:03.90 - 00:06.69 (5拍)：一入園豁然開朗——歐風對稱噴水池直通大溫室
    clip(
        "IMG_6156.MOV",
        0.50,
        2.79,
        hdr=True,
        caption=("秋日玫瑰園  |  AUTUMN ROSE GARDEN", 2.2),
    ),
    # 00:06.69 - 00:08.92 (4拍)：走近玫瑰花叢與跳動噴泉
    clip("IMG_6153.MOV", 4.20, 2.23, hdr=True),
    # 00:08.92 - 00:10.59 (3拍)：桃紅玫瑰花叢特寫
    clip("IMG_6157.MOV", 2.20, 1.67, hdr=True),
    # 00:10.59 - 00:11.70 (2拍)：暖陽金黃玫瑰特寫（2 拍快切對拍）
    clip("IMG_6160.MOV", 1.60, 1.11, hdr=True),
    # 00:11.70 - 00:12.81 (2拍)：夢幻淡紫玫瑰特寫
    clip("IMG_6165.MOV", 2.60, 1.11, hdr=True),
    # 00:12.81 - 00:14.48 (3拍)：白粉漸層發光玫瑰特寫（已移除露泥土俯拍，直接硬切進大溫室！）
    clip("IMG_6167.MOV", 1.00, 1.67, hdr=True),
    # 00:14.48 - 00:17.27 (5拍)：熱帶植物大溫室高挑玻璃拱頂與水池造景（長標題字體自動微縮 10% 統一左邊距 x=54）
    clip(
        "IMG_6174.MOV",
        0.50,
        2.79,
        hdr=True,
        caption=("熱帶植物大溫室  |  TROPICAL CONSERVATORY", 2.2),
    ),
    # 00:17.27 - 00:19.50 (4拍)：陽光穿透玻璃天窗與垂墜空氣鳳梨（穩定度 97.4）
    clip("IMG_6186.MOV", 2.80, 2.23, hdr=True),
    # 00:19.50 - 00:22.84 (6拍)：溫室繽紛球根秋海棠漂浮花池（加長至 3.34s 完整欣賞！）
    clip("IMG_6199.MOV", 1.80, 3.34, hdr=True),
    # 00:22.84 - 00:25.63 (5拍)：熱帶睡蓮鏡池（玻璃穹頂格紋倒映水面）
    clip(
        "IMG_6221.MOV",
        0.60,
        2.79,
        hdr=True,
        caption=("熱帶睡蓮室  |  WATER LILY POND", 2.2),
    ),
    # 00:25.63 - 00:27.86 (4拍)：乾燥植物室巨大金琥仙人掌與銀葉龍舌蘭
    clip("IMG_6224.MOV", 3.00, 2.23, hdr=True),
    # 00:27.86 - 00:31.20 (6拍)：逆光仰拍金色陽光穿透巨型蒲葦草（加長至 3.34s！）
    clip("IMG_6234.MOV", 1.20, 3.34, hdr=True),
    # 00:31.20 - 00:36.77 (10拍)：林間湧泉清溪收尾（3% Zoom；於 33.72s 提早壓暗入黑，34.42s 背景變暗後才淡入落款）
    clip("IMG_6243.MOV", 0.40, 5.57, hdr=True, zoom=True),
]

ACOUSTIC_TRAVEL_03 = (
    "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/"
    "Inspiring and Uplifting Acoustic Travel Upbeat Background_03.WAV"
)

PROJECT = ThemeProject(
    theme_id="jindai_botanical_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="神代植物公園 · 秋日花海",
    title_sub="JINDAI BOTANICAL GARDENS  |  TOKYO",
    outro_text="JINDAI BOTANICAL GARDENS  ·  NOVEMBER 2026",
    color_grade="eq=contrast=1.06:saturation=1.06,colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.10,colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01",
    intro_dim_alpha=0.28,
    title_start_sec=0.15,
    title_fade_in_sec=0.35,
    title_fade_out_start=2.60,
    title_fade_out_sec=0.45,
    # 統一左邊距 x=54 (@1080p) 與固定膠囊 Y 高度（距底約 33%）
    caption_x_ratio=0.05,
    caption_y_ratio=0.655,
    # 黑場淡出提早啟動（3.05s），背景明顯壓暗 0.70s 後再淡入片尾落款（2.35s：0.35s 淡入 + 1.55s 清晰停留 + 0.45s 淡出）
    fade_out_sec=3.05,
    outro_dur_sec=2.35,
    outro_fade_in_sec=0.35,
    outro_fade_out_sec=0.45,
    grain_strength=2,
    editions={
        "reel": EditionSpec(
            name="東京神代植物公園 9:16 直式短影音最終版 (36.8秒 · 108 BPM 硬切對拍)",
            output_stem="2026_東京神代植物公園_秋日玫瑰與大溫室_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[ACOUSTIC_TRAVEL_03],
            bgm_start=0.0,
            ambient_volume="0.14",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_神代植物公園_歐風噴水池版.jpg",
            src_file="IMG_6156.MOV",
            timestamp=2.0,
            hdr=True,
            badge="TOKYO HIDDEN GEM  ·  深大寺順遊",
            main_title="神代植物公園",
            sub_title="深大寺步行3分 · 玫瑰園與大溫室",
            en_footer="JINDAI BOTANICAL GARDENS  |  TOKYO",
            accent_rgba=(255, 214, 135, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_神代植物公園_秋日玫瑰花海版.jpg",
            src_file="IMG_6167.MOV",
            timestamp=2.2,
            hdr=True,
            badge="AUTUMN ROSE FESTA  ·  秋季玫瑰展",
            main_title="東京秋日玫瑰海",
            sub_title="神代植物公園 · 浪漫歐風花園",
            en_footer="JINDAI BOTANICAL GARDENS  |  NOV 2026",
            accent_rgba=(255, 178, 202, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_3_神代植物公園_熱帶大溫室睡蓮版.jpg",
            src_file="IMG_6221.MOV",
            timestamp=2.0,
            hdr=True,
            badge="TROPICAL GLASSHOUSE  ·  熱帶大溫室",
            main_title="東京玻璃大溫室",
            sub_title="穹頂倒影 · 睡蓮鏡池與熱帶花海",
            en_footer="JINDAI BOTANICAL GARDENS  |  TOKYO",
            accent_rgba=(150, 232, 205, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_4_神代植物公園_逆光蒲葦草版.jpg",
            src_file="IMG_6234.MOV",
            timestamp=3.0,
            hdr=True,
            badge="TOKYO AUTUMN  ·  秋日散步",
            main_title="神代植物公園",
            sub_title="金色蒲葦草 · 東京調布秋日秘境",
            en_footer="JINDAI BOTANICAL GARDENS  |  NOV 2026",
            accent_rgba=(255, 224, 145, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
