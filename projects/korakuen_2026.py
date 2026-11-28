#!/usr/bin/env python3
"""
主題專案檔：2026 日本岡山 · 後樂園賞櫻半日遊紀錄片 (projects/korakuen_2026.py)
套用 ReelCraft v2.2 標準閉環工作流（Recall -> Visual Curation -> Preflight -> Preview -> 4K）：
  - 嚴格剔除單眼遮光罩穿幫 (#01~#03, #05~#07)、雙手舉手機／相機穿幫 (#11, #26, #32)、停車場雜景與夜間室內火鍋片段
  - 精選 13 鏡（約 59.5 秒，4K 60fps 2.0:1 紀錄片遮幅）：
    * 序幕：滿開櫻花倒映後樂園池畔翠綠草坪
    * Chapter 1：岡山後樂園 · 澤之池與茅草茶屋松影
    * Chapter 2：唯心山迴遊式庭園拾級而上
    * Chapter 3：後樂園滿開櫻花林漫步與花見隧道
    * Chapter 4：鶴見橋橫跨旭川、遠眺烏城岡山城，並以岡山路面電車歸途溫暖收尾
  - 配樂：經 music_catalog.py 聲學篩選 `Emotional Uplifting Cinematic Piano Orchestra 60s wav.wav`
    （poetic_calm，總長 60.6s，59.0s 自然收尾和弦與成片片尾完美對齊，無重拍電音暴衝）

執行方式：
  .venv/bin/python projects/korakuen_2026.py --preflight
  .venv/bin/python projects/korakuen_2026.py --edition short --preview --sync-doc
  .venv/bin/python projects/korakuen_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/岡山賞櫻/04-03/後樂園素材",
    )
)

# 微幅壓深 iPhone HDR 暗部黑階並維持中性色溫，使草皮綠意與櫻花白平衡無縫銜接 DJI 廣角畫面
TELE_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.03"

SHORT_CLIPS = [
    # ===== 序幕：滿開櫻花與後樂園池畔草坪（完整承接片頭大標題）=====
    clip("IMG_0701.MOV", 1.20, 6.0, hdr=True, zoom=True, exposure=TELE_GRADE),

    # ===== Chapter 1：岡山後樂園 · 澤之池（避開 58s 邊緣半張墨鏡臉與 240.5s 單眼鏡筒穿幫）=====
    clip(
        "DJI_20260403145938_0027_D.MP4",
        59.20,
        4.4,
        hdr=False,
        trans="none",
        caption=("岡山後樂園 · 澤之池  |  OKAYAMA KORAKUEN", 3.2),
    ),
    clip("DJI_20260403145938_0027_D.MP4", 93.50, 5.2, hdr=False, trans="fade"),
    clip("DJI_20260403145938_0027_D.MP4", 236.80, 3.6, hdr=False, trans="fade"),

    # ===== Chapter 2：唯心山迴遊式庭園 =====
    clip(
        "DJI_20260403150752_0028_D.MP4",
        16.50,
        4.8,
        hdr=False,
        trans="none",
        caption=("唯心山迴遊式庭園  |  YUISHINZAN HILL", 3.0),
    ),
    clip("DJI_20260403150752_0028_D.MP4", 110.50, 4.2, hdr=False, trans="fade"),

    # ===== Chapter 3：後樂園滿開櫻花林（遠景切樹幹中景改硬切消除枝幹殘影）=====
    clip(
        "DJI_20260403151331_0029_D.MP4",
        21.50,
        4.0,
        hdr=False,
        trans="none",
        caption=("後樂園櫻花林  |  SAKURA GROVE", 3.0),
    ),
    clip("IMG_0700.MOV", 0.20, 4.0, hdr=True, trans="none", zoom=True, exposure=TELE_GRADE),
    clip("IMG_0690.MOV", 19.20, 4.7, hdr=True, trans="fade", zoom=True, exposure=TELE_GRADE),
    clip("IMG_0703.MOV", 2.80, 5.0, hdr=True, trans="fade", exposure=TELE_GRADE),
    clip("IMG_0710.MOV", 0.80, 4.6, hdr=True, trans="fade", zoom=True, exposure=TELE_GRADE),

    # ===== Chapter 4：鶴見橋遠眺岡山城 & 午後長影漫步收尾 =====
    clip(
        "DJI_20260403162409_0031_D.MP4",
        14.50,
        4.4,
        hdr=False,
        trans="none",
        caption=("鶴見橋 · 遠眺岡山城  |  OKAYAMA CASTLE VIEW", 3.2),
    ),
    # 收尾高光：由波光粼粼的旭川與烏城岡山城轉向午後斜陽長影鐵橋背影，精準落於 59.0s 鋼琴管弦自然尾音和弦
    clip("DJI_20260403162409_0031_D.MP4", 92.00, 7.9, hdr=False, trans="fade"),
]

# 經 music_catalog.py 篩選之詩意鋼琴管弦配樂（60.6s，59.0s 自然收尾和弦，未與先前任何作品重複）
KORAKUEN_BGM = "audiojungle-26691354-emotional-uplifting-cinematic-piano-orchestra/Emotional Uplifting Cinematic Piano Orchestra 60s wav.wav"

PROJECT = ThemeProject(
    theme_id="korakuen_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="岡山後樂園 · 日本三大名園賞櫻",
    title_sub="OKAYAMA KORAKUEN GARDEN  |  OKAYAMA, JAPAN",
    outro_text="OKAYAMA KORAKUEN  ·  APRIL 2026",
    intro_dim_alpha=0.42,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    color_grade="eq=contrast=1.06:saturation=1.09,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.15,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.12,
    editions={
        "short": EditionSpec(
            name="2026 日本岡山後樂園賞櫻紀錄片 (60秒)",
            output_stem="2026_日本岡山_後樂園賞櫻_紀錄片",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[KORAKUEN_BGM],
            ambient_volume="0.20",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_日本岡山_後樂園賞櫻_紀錄片.jpg",
            src_file="IMG_0701.MOV",
            timestamp=3.2,
            hdr=True,
            badge="4K 60P  ·  THREE GREAT GARDENS OF JAPAN",
            main_title="岡山後樂園",
            sub_title="日本三大名園 × 滿開櫻花林 × 遠眺烏城岡山城",
            en_footer="OKAYAMA KORAKUEN GARDEN  |  APR 2026",
            accent_rgba=(255, 195, 210, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
