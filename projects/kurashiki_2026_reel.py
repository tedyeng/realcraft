#!/usr/bin/env python3
"""
主題專案檔：2026 日本岡山 · 倉敷美觀半日遊 9:16 直式 Reels / Shorts 版 (projects/kurashiki_2026_reel.py)
收錄倉敷美觀直拍與街景 4K 60fps 素材精選（13 鏡，約 50 秒，全滿版 9:16）：
  - Slot 1：櫻花運河白天鵝開場 & 白壁古街晨間漫步
  - Slot 2：倉敷人氣美食（米飛兔造型麵包 & 抹茶口味，精準收在完整句尾、人聲強化 + BGM 閃避）
  - Slot 3：倉敷川遊船（斗笠比耶合照、岸邊白無垢婚紗新人、垂柳白壁運河與老街過場）
  - Slot 4：岡山白桃甜點（收在笑聲尾巴）、草莓大福開盒輕過場與爆汁剖面「嗯」收尾 & 雙天鵝首尾呼應

執行方式：
  .venv/bin/python projects/kurashiki_2026_reel.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/岡山賞櫻/04-03/倉敷",
    )
)

REEL_CLIPS = [
    # ===== Slot 1：櫻花運河天鵝開場 + 白壁老街過場 =====
    clip("IMG_0597.MOV", 9.50, 4.4, hdr=True, zoom=True),
    # 街景空間過場：海參壁與倉敷川漫步（補足半日遊空間感）
    clip(
        "DJI_20260403084448_0015_D.MP4",
        70.50,
        2.6,
        hdr=False,
        trans="none",
        caption=("倉敷美觀地區  |  KURASHIKI BIKAN", 2.0),
    ),

    # ===== Slot 2：倉敷人氣美食（跨主題硬切、人聲強化 + BGM 深度閃避至 18%）=====
    clip(
        "IMG_0616.MOV",
        1.50,
        5.2,
        hdr=True,
        trans="none",
        caption=("倉敷人氣美食  |  LOCAL TREATS", 2.2),
        ambient=2.40,
        duck_bgm=True,
    ),
    # 提前收在咬下點頭處，避開尾端「它是起—」斷句
    clip("IMG_0620.MOV", 14.00, 3.6, hdr=True, trans="none", ambient=2.80, duck_bgm=True),

    # ===== Slot 3：倉敷川遊船 & 白壁老街過場 =====
    # 跨主題硬切（避免人臉疊化殘影），同場景內保留柔和疊化
    clip(
        "IMG_0630.MOV",
        1.80,
        4.5,
        hdr=True,
        trans="none",
        caption=("倉敷川遊船  |  CANAL BOAT", 2.4),
    ),
    clip("IMG_0644.MOV", 0.50, 4.2, hdr=True, trans="fade"),
    clip("IMG_0644.MOV", 11.50, 4.0, hdr=True, trans="none"),
    # 街景空間過場：晴空下的白壁土藏老街（從遊船自然帶入甜點店）
    clip("DJI_20260403092821_0016_D.MP4", 108.00, 2.6, hdr=False, trans="none"),

    # ===== Slot 4：岡山白桃與草莓大福 & 雙天鵝首尾呼應 =====
    # 跨主題硬切進入白桃汁特寫（無樹枝人臉殘影）
    clip(
        "IMG_0672.MOV",
        3.50,
        4.6,
        hdr=True,
        trans="none",
        caption=("白桃與草莓大福  |  OKAYAMA SWEETS", 2.4),
        ambient=3.00,
        duck_bgm=True,
    ),
    # 提早 0.7s 乾淨收在笑聲尾巴（切掉「你的手—」斷句）
    clip("IMG_0672.MOV", 8.20, 3.5, hdr=True, trans="none", ambient=3.00, duck_bgm=True),
    # 精簡開盒過程為 2.5s 並壓低原音讓吉他音樂流動（無塑膠盒雜音）
    clip("IMG_0689.MOV", 9.50, 2.5, hdr=True, trans="none"),
    # 切除前段 0.7s 對焦模糊（31.5-32.2s），保留 32.2-34.7s 100% 銳利草莓紅豆剖面與人聲
    clip("IMG_0689.MOV", 32.20, 2.5, hdr=True, trans="none", ambient=2.10, duck_bgm=True),
    # 柔和疊化回雙天鵝櫻花運河收尾
    clip("IMG_0686.mov", 1.50, 5.6, hdr=True, trans="fade", zoom=True),
]

# 全新輕快民謠配樂（未與先前任何作品或橫式版重複）
KURASHIKI_REEL_BGM = "audiojungle-19194476-the-folk/The Folk_short.wav"

PROJECT = ThemeProject(
    theme_id="kurashiki_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="倉敷美觀半日遊",
    title_sub="KURASHIKI  |  OKAYAMA",
    outro_text="KURASHIKI  ·  APR 2026",
    title_fade_out_start=2.55,
    title_fade_out_sec=0.75,
    color_grade="eq=contrast=1.06:saturation=1.09,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="日本岡山倉敷美觀半日遊 Reels 精華版 (49秒)",
            output_stem="2026_日本岡山_倉敷美觀半日遊_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[KURASHIKI_REEL_BGM],
            ambient_volume="0.14",
            bgm_duck_ratio=0.18,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2026_日本岡山_倉敷美觀半日遊.jpg",
            src_file="IMG_0597.MOV",
            timestamp=11.2,
            hdr=True,
            badge="OKAYAMA  ·  JAPAN",
            main_title="倉敷美觀半日遊",
            sub_title="櫻花遊船 × 白桃甜點 × 天鵝運河",
            en_footer="KURASHIKI BIKAN QUARTER",
            accent_rgba=(255, 195, 210, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
