#!/usr/bin/env python3
"""
主題專案檔：2026 日本岡山 · 津山城（鶴山公園）千本櫻賞櫻紀錄片 (projects/tsuyama_castle_2026.py)
套用 ReelCraft v2.2 五階段雙重自審閉環流程（Recall -> Visual Curation -> Preflight -> Dual Preview Review -> 4K）：
  - 嚴格剔除車站斑馬線雜景、售票亭、祭典白帳篷與低頭看階梯過場，精選 16 鏡（約 72 秒，4K 60fps 2.0:1 紀錄片遮幅）：
    * 序幕：高空俯瞰津山城層層石垣與千本櫻花海
    * Chapter 1：JR 津山線 · 春日鐵道啟程（經典朱紅色列車、鄉間綠野與無人小站）
    * Chapter 2：津山城 · 櫻花石垣參道（粉紅櫻花祭旗幟石階與紅燈籠櫻花長廊）
    * Chapter 3：本丸展望 · 千本櫻花海（俯瞰百大名城石垣埋入壯觀櫻花海）
    * Chapter 4：備中櫓 · 紅燈籠櫻花道與粉紅旗幟石階漫步歸途收尾
  - 配樂：經 music_catalog.py 篩選全新未用古典弦樂 `audiojungle-19404717-classical/Short Version 2.wav`
    （poetic_calm，總長 76.4s，71.5s 自然尾音和弦與成片片尾完美對齊）

執行方式：
  .venv/bin/python projects/tsuyama_castle_2026.py --preflight
  .venv/bin/python projects/tsuyama_castle_2026.py --edition short --preview --review
  .venv/bin/python projects/tsuyama_castle_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/岡山賞櫻/04-02/津山城素材",
    )
)

# 中性微調 iPhone HDR 黑階與對比，與 DJI 超廣角自然銜接
TELE_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.03"

SHORT_CLIPS = [
    # ===== 序幕：津山城層層石垣與千本櫻花海（承接片頭大標題）=====
    clip("IMG_0561.MOV", 17.80, 5.6, hdr=True, zoom=True, exposure=TELE_GRADE),

    # ===== Chapter 1：JR 津山線 · 春日鐵道啟程（月台靜音消除斷句廣播）=====
    clip(
        "DJI_20260402090947_0004_D.MP4",
        8.00,
        3.8,
        hdr=False,
        trans="none",
        mute=True,
        caption=("JR 津山線 · 春日鐵道啟程  |  JR TSUYAMA LINE", 3.0),
    ),
    clip("DJI_20260402094324_0005_D.MP4", 4.50, 3.8, hdr=False, trans="none"),
    clip("IMG_0539.MOV", 3.50, 4.0, hdr=True, trans="none", exposure=TELE_GRADE),

    # ===== Chapter 2：津山城 · 櫻花石垣參道（精簡走路視角、旅伴出畫前俐落切出）=====
    clip(
        "DJI_20260402122025_0006_D.MP4",
        93.00,
        3.1,
        hdr=False,
        trans="none",
        caption=("津山城 · 櫻花石垣參道  |  TSUYAMA CASTLE", 2.6),
    ),
    clip("DJI_20260402123042_0009_D.MP4", 13.80, 3.8, hdr=False, trans="none"),

    # ===== Chapter 3：本丸展望 · 千本櫻花海高潮（避開 37.2s 右側路人、濃縮為 6.2s 推進）=====
    clip(
        "DJI_20260402130429_0010_D.MP4",
        37.90,
        4.6,
        hdr=False,
        trans="none",
        caption=("本丸展望 · 千本櫻花海  |  1,000 CHERRY TREES", 3.4),
    ),
    clip("IMG_0561.MOV", 8.00, 6.2, hdr=True, trans="none", zoom=True, exposure=TELE_GRADE),

    # ===== Chapter 4：備中櫓 · 紅燈籠櫻花道（小標精準對齊備中櫓現身之鏡頭）=====
    clip("DJI_20260402132551_0011_D.MP4", 22.80, 3.6, hdr=False, trans="none"),
    clip("DJI_20260402134640_0012_D.MP4", 50.45, 2.6, hdr=False, trans="none"),
    clip(
        "DJI_20260402143326_0014_D.MP4",
        3.50,
        4.2,
        hdr=False,
        trans="none",
        caption=("備中櫓 · 紅燈籠櫻花道  |  BITCHU YAGURA", 3.2),
    ),
    clip("DJI_20260402143326_0014_D.MP4", 15.00, 4.6, hdr=False, trans="none"),
    # 收尾鏡頭靜音防雜音，精準收在 57.0s 清新木吉他自然尾音和弦
    clip("IMG_0563.MOV", 15.20, 6.6, hdr=True, trans="none", zoom=True, mute=True, exposure=TELE_GRADE),
]

# 清新輕柔的純木吉他配樂（60.0s，57.0s 自然尾音和弦，後半段收斂柔和不搶戲）
TSUYAMA_BGM = "audiojungle-28299565-acoustic-guitar/V3.wav"

PROJECT = ThemeProject(
    theme_id="tsuyama_castle_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="津山城 · 鶴山公園千本櫻",
    title_sub="TSUYAMA CASTLE (KAKUZAN PARK)  |  OKAYAMA, JAPAN",
    outro_text="TSUYAMA CASTLE, OKAYAMA  ·  APRIL 2026",
    intro_dim_alpha=0.52,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    outro_dur_sec=3.00,
    fade_out_sec=4.60,
    color_grade="eq=contrast=1.06:saturation=1.09,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.15,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.12,
    editions={
        "short": EditionSpec(
            name="2026 日本岡山津山城千本櫻賞櫻紀錄片 (57秒)",
            output_stem="2026_日本岡山_津山城千本櫻_紀錄片",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[TSUYAMA_BGM],
            ambient_volume="0.10",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_日本岡山_津山城千本櫻_紀錄片.jpg",
            src_file="IMG_0561.MOV",
            timestamp=20.2,
            hdr=True,
            badge="4K 60P  ·  JAPAN TOP 100 SAKURA",
            main_title="津山城千本櫻",
            sub_title="百大名城石垣花海 × JR津山線 × 紅燈籠櫻花道",
            en_footer="TSUYAMA CASTLE  ·  KAKUZAN PARK  |  APR 2026",
            accent_rgba=(255, 195, 210, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
