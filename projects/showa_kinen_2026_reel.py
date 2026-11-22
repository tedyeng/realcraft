#!/usr/bin/env python3
"""
主題專案檔：2026 國營昭和記念公園 · 金秋銀杏 9:16 直式短影音最終精修版 (projects/showa_kinen_2026_reel.py)
原生直式 4K 60fps 獨立素材剪輯（Instagram Reels / Facebook Reels / YouTube Shorts）：
  - 4K 直式典藏版（2160x3840 @ 60fps HEVC）
  - 1080p 社群直傳版（1080x1920 @ 60fps H.264 18M +faststart）
  - 3 款 1080x1920 直式 IG 封面（兼顧 IG 個人頁 3:4 / 4:5 安全區）

最終 4 項細節精修：
  1. 第二張地點小標「かたらいのイチョウ並木 | GINKGO TUNNEL」延長至 2.5 秒，於銀杏隧道開頭出現並自然跨切點淡出
  2. 紅蜻蜓點水（IMG_6039）前移至運河噴水池（IMG_6007）之後，形成連貫水景段落並改善色溫過渡
  3. 綠色復古遊園小火車（IMG_6086）精簡為 2.5 秒並改取 10.0–12.5s（避開路人、保留車頭駛近最可愛中段）
  4. 結尾銀杏大道仰拍（IMG_6056）起點後移至 10.20s，徹底避開右側長椅滑手機路人，純淨收在金黃樹冠與壓暗片尾落款

執行方式：
  .venv/bin/python projects/showa_kinen_2026_reel.py --edition reel --clean-cache
  .venv/bin/python projects/showa_kinen_2026_reel.py --only-thumbnails
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/11-06/國營昭和記念公園銀杏 Reel 素材",
    )
)

# 35.80 秒最終精修全硬切對拍分鏡（12 鏡，110 BPM 輕快秋日民謠）
REEL_CLIPS = [
    # 00:00.00 - 00:03.82 (7拍)：黃金銀杏隧道（全場 94.9 分神鏡 Hook ＋ 3% Zoom ＋ 片頭主副標）
    clip("IMG_6028.MOV", 0.50, 3.82, hdr=True, zoom=True),
    # 00:03.82 - 00:06.00 (4拍)：滿地金黃銀杏落葉上的兩人秋日剪影
    clip("IMG_6056.MOV", 0.80, 2.18, hdr=True),
    # 00:06.00 - 00:08.73 (5拍)：【水景段 1/3】漫步高聳運河銀杏大道（統一 x=54 安全區小標）
    clip(
        "IMG_6007.MOV",
        11.00,
        2.73,
        hdr=True,
        caption=("カナール · 運河銀杏並木  |  CANAL AVENUE", 2.3),
    ),
    # 00:08.73 - 00:11.45 (5拍)：【水景段 2/3】金黃銀杏葉前景框住運河噴水池
    clip("IMG_6007.MOV", 27.50, 2.73, hdr=True),
    # 00:11.45 - 00:14.18 (5拍)：【水景段 3/3】紅蜻蜓點水激起藍天池面漣漪（前移銜接噴水池，水景連貫！）
    clip("IMG_6039.MOV", 0.40, 2.73, hdr=True),
    # 00:14.18 - 00:16.91 (5拍)：金黃落葉石階緩緩上搖銀杏林（100% 避開藍色 3 號牌）
    clip("IMG_6023.MOV", 11.50, 2.73, hdr=True),
    # 00:16.91 - 00:19.64 (5拍)：清/彩 99.9 滿天燦金銀杏樹冠（第二張地點小標延長至 2.5s 跨切點自然淡出！）
    clip(
        "IMG_6025.MOV",
        0.50,
        2.73,
        hdr=True,
        caption=("かたらいのイチョウ並木  |  GINKGO TUNNEL", 2.5),
    ),
    # 00:19.64 - 00:22.36 (5拍)：空靈雙排高聳銀杏拱門大道
    clip("IMG_6055.MOV", 9.50, 2.73, hdr=True),
    # 00:22.36 - 00:24.86 (精簡 2.5s)：復古綠色遊園小火車「けやき号」優雅駛近（改取 10.0–12.5s 零路人最可愛中段）
    clip("IMG_6086.MOV", 10.00, 2.50, hdr=True),
    # 00:24.86 - 00:27.59 (5拍)：朱紅風鈴回廊全景
    clip(
        "IMG_6085.MOV",
        0.50,
        2.73,
        hdr=True,
        caption=("秋日風鈴回廊  |  WIND CHIME WALK", 2.4),
    ),
    # 00:27.59 - 00:30.32 (5拍)：陽光下晶瑩搖曳的玻璃風鈴仰拍特寫
    clip("IMG_6085.MOV", 21.50, 2.73, hdr=True),
    # 00:30.32 - 00:35.78 (10拍)：起點後移至 10.20s 徹底避開右側長椅路人，純淨收在仰拍金黃樹冠與壓暗片尾落款！
    clip("IMG_6056.MOV", 10.20, 5.46, hdr=True, zoom=True),
]

INSPIRING_FOLK_SHORT2 = "audiojungle-26423410-inspiring-indie-folk/3. Inspiring Folk - Short version 2.mp3"

PROJECT = ThemeProject(
    theme_id="showa_kinen_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="昭和記念公園 · 金秋銀杏",
    title_sub="SHOWA KINEN PARK  |  TOKYO AUTUMN",
    outro_text="SHOWA KINEN PARK, TOKYO  ·  NOVEMBER 2026",
    color_grade="eq=contrast=1.06:saturation=1.03,colorbalance=rs=-0.02:bs=0.03:rh=0.01:bh=-0.01",
    thumb_color_grade="eq=contrast=1.08:saturation=1.08,colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01",
    intro_dim_alpha=0.28,
    title_start_sec=0.15,
    title_fade_in_sec=0.35,
    title_fade_out_start=2.60,
    title_fade_out_sec=0.45,
    caption_x_ratio=0.05,
    caption_y_ratio=0.655,
    fade_out_sec=3.05,
    outro_dur_sec=2.35,
    outro_fade_in_sec=0.35,
    outro_fade_out_sec=0.45,
    grain_strength=2,
    editions={
        "reel": EditionSpec(
            name="東京國營昭和記念公園 9:16 直式短影音最終版 (35.8秒 · 110 BPM 硬切對拍)",
            output_stem="2026_國營昭和記念公園_金秋銀杏_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[INSPIRING_FOLK_SHORT2],
            bgm_start=0.74,
            ambient_volume="0.14",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_昭和記念公園_黃金銀杏隧道版.jpg",
            src_file="IMG_6028.MOV",
            timestamp=2.2,
            hdr=True,
            badge="TOKYO GOLDEN AUTUMN  ·  銀杏季",
            main_title="昭和記念公園",
            sub_title="東京最美黃金銀杏隧道",
            en_footer="SHOWA KINEN PARK  |  TOKYO 2026",
            accent_rgba=(255, 216, 98, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_昭和記念公園_燦金落葉大道版.jpg",
            src_file="IMG_6025.MOV",
            timestamp=1.8,
            hdr=True,
            badge="4K 60P  ·  TOKYO AUTUMN REEL",
            main_title="東京金秋銀杏海",
            sub_title="滿地金黃落葉 · 昭和記念公園",
            en_footer="SHOWA KINEN PARK  |  NOV 2026",
            accent_rgba=(255, 218, 108, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_3_昭和記念公園_朱紅風鈴回廊版.jpg",
            src_file="IMG_6085.MOV",
            timestamp=2.0,
            hdr=True,
            badge="AUTUMN LIMITED  ·  風鈴回廊",
            main_title="昭和記念公園",
            sub_title="金秋銀杏 × 朱紅玻璃風鈴廊道",
            en_footer="SHOWA KINEN PARK  |  TOKYO",
            accent_rgba=(255, 168, 130, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
