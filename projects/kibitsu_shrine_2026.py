#!/usr/bin/env python3
"""
主題專案檔：2026 日本岡山 · 吉備津神社春日參拜紀錄片 (projects/kibitsu_shrine_2026.py)
套用 ReelCraft v2.2 五階段雙重自審閉環流程 + Gemini 實耳音訊試聽驗證：
  - 配樂升級：改採經 Gemini 實際試聽獲 9/10 之全新未用日系清新鋼琴與室內弦樂
    `audiojungle-19872094-love-story/Love Story (Version 3).wav`
    （總長 53.1s，0–14s 靜謐鋼琴獨奏、15–32s 溫潤室內弦樂展開、33–52.4s 柔和收斂至單音自然尾音，
    零史詩重鼓與張力過載，完美契合春日陽光古神社與鐵道漫步氣質）。
  - 畫面精修（52.4 秒，4K 60fps 2.0:1 紀錄片遮幅）：
    * 消除迴廊重複：開場改用直向深遠透視迴廊空鏡（IMG_0969 @ 62.0s），中段為側拍廊柱與石燈籠落櫻（@ 34.5s）
    * 消除月台影子穿幫：IMG_0962 套用 base_scale=1.18 + crop_up + crop_left 避開右下角持機人影
    * 淨化古松參道：IMG_0966 改由 10.2s 切入，完全移除左下角橘紅欄杆頭
    * 精簡北隨神門穿門：IMG_0968 穿門段濃縮為 1.8s，俐落銜接白燈籠仰拍特寫

執行方式：
  .venv/bin/python projects/kibitsu_shrine_2026.py --preflight
  .venv/bin/python projects/kibitsu_shrine_2026.py --edition short --preview --review
  .venv/bin/python projects/kibitsu_shrine_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/岡山賞櫻/04-05/吉備津彥神社",
    )
)

# 全片皆為 iPhone 4K60 HLG HDR，微調暗部層次與暖金木質光影
HDR_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.04"

SHORT_CLIPS = [
    # ===== 序幕：直向深遠透視 360 公尺木造迴廊（與中段側拍廊柱角度完全不同，承接片頭大標題）=====
    clip("IMG_0969.MOV", 62.00, 5.0, hdr=True, exposure=HDR_GRADE),

    # ===== Chapter 1：JR 桃太郎線 · 吉備津啟程（左上放大裁切 1.18x 消除右下月台持機人影）=====
    clip(
        "IMG_0962.MOV",
        19.20,
        3.5,
        hdr=True,
        trans="none",
        mute=True,
        base_scale=1.18,
        crop_up=True,
        crop_left=True,
        exposure=HDR_GRADE,
        caption=("JR 桃太郎線 · 吉備津啟程  |  JR MOMOTARO LINE", 2.8),
    ),
    # 從 10.2s 切入古松參道，徹底避開左下角橘紅欄杆頭與橋頭民宅
    clip("IMG_0966.MOV", 10.20, 3.3, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_0966.MOV", 18.80, 3.2, hdr=True, trans="none", exposure=HDR_GRADE),

    # ===== Chapter 2：北隨神門 · 白燈籠參拜石階（15s 弦樂溫潤展開 -> 俐落穿門 -> 燈籠仰拍 -> 拜殿）=====
    clip(
        "IMG_0968.MOV",
        11.50,
        3.4,
        hdr=True,
        trans="none",
        exposure=HDR_GRADE,
        caption=("北隨神門 · 白燈籠參拜石階  |  KITAZUISHINMON GATE", 2.8),
    ),
    # 穿門段濃縮為 1.8s 輕快帶過，避免在路人背影停留過久
    clip("IMG_0968.MOV", 45.20, 1.8, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_0968.MOV", 71.40, 2.8, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_0968.MOV", 81.80, 3.4, hdr=True, trans="none", exposure=HDR_GRADE),

    # ===== Chapter 3：三百六十公尺 · 國寶木造迴廊與春櫻石階（側拍廊柱框景石燈籠落櫻）=====
    clip(
        "IMG_0969.MOV",
        34.50,
        4.0,
        hdr=True,
        trans="none",
        exposure=HDR_GRADE,
        caption=("三百六十公尺 · 國寶木造迴廊  |  360M WOODEN CORRIDOR", 3.0),
    ),
    clip("IMG_0970.MOV", 23.00, 3.2, hdr=True, trans="none", exposure=HDR_GRADE),

    # ===== Chapter 4：宇賀神社 · 春櫻池畔紅橋與藍天櫻花特寫（33s 樂句轉入輕柔鋼琴尾聲）=====
    clip(
        "IMG_0975.MOV",
        0.10,
        3.2,
        hdr=True,
        trans="none",
        exposure=HDR_GRADE,
        caption=("宇賀神社 · 春櫻池畔紅橋  |  UGA SHRINE POND", 2.8),
    ),
    clip("IMG_0975.MOV", 13.80, 3.8, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_0976.MOV", 36.40, 2.8, hdr=True, trans="none", zoom=True, exposure=HDR_GRADE),

    # ===== Chapter 5：JR 吉備津站 · 春日鐵道歸途（輕柔鋼琴配旅伴微笑 + 列車進站自然餘韻收尾）=====
    clip(
        "IMG_0977.MOV",
        0.90,
        3.2,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("JR 吉備津站 · 春日鐵道歸途  |  KIBITSU STATION", 2.8),
    ),
    # 精準收在 52.8s 最後一個鋼琴自然餘韻單音，搭配 4.8s 緩慢淡出讓列車與樂音從容落幕
    clip("IMG_0981.MOV", 1.40, 6.2, hdr=True, trans="none", mute=True, exposure=HDR_GRADE),
]

# 全新未用：清新柔和鋼琴與室內弦樂（53.1s，後半段轉趨輕柔空靈，51.5-52.5s 自然單音收束）
KIBITSU_BGM = "audiojungle-19872094-love-story/Love Story (Version 3).wav"

PROJECT = ThemeProject(
    theme_id="kibitsu_shrine_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="吉備津神社 · 千年迴廊與春櫻",
    title_sub="KIBITSU SHRINE  |  OKAYAMA, JAPAN",
    outro_text="KIBITSU SHRINE, OKAYAMA  ·  APRIL 2026",
    intro_dim_alpha=0.58,
    title_fade_out_start=3.20,
    title_fade_out_sec=0.80,
    outro_dur_sec=3.00,
    fade_out_sec=4.80,
    color_grade="eq=contrast=1.05:saturation=1.08,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.12,
    editions={
        "short": EditionSpec(
            name="2026 日本岡山吉備津神社春日參拜紀錄片 (52秒)",
            output_stem="2026_日本岡山_吉備津神社_紀錄片",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[KIBITSU_BGM],
            ambient_volume="0.10",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_日本岡山_吉備津神社_紀錄片.jpg",
            src_file="IMG_0969.MOV",
            timestamp=25.0,
            hdr=True,
            badge="4K 60P  ·  NATIONAL TREASURE SHRINE",
            main_title="吉備津神社",
            sub_title="國寶 360 公尺木造迴廊 × 白燈籠參道 × 宇賀池春櫻",
            en_footer="KIBITSU SHRINE  ·  OKAYAMA, JAPAN  |  APR 2026",
            accent_rgba=(255, 200, 170, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
