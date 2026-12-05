#!/usr/bin/env python3
"""
主題專案檔：2026 日本富山 · 朝日町舟川【春之四重奏】加長版紀錄片 (projects/asahi_funakawa_2026.py)
套用 ReelCraft v2.2 五階段雙重自審閉環流程 + Gemini 實耳音訊試聽驗證：
  - 嚴格剔除所有 DJI 雙手舉手機／單眼遮光罩入鏡陷阱（#15, #25-#27, #35-#36, #42-#44, #60-#61, #66-#73, #102, #111-#116）
  - 因應滿開豐富素材，編排 39 鏡加長版（02:42.50 = 162.5 秒，4K 60fps 2.0:1 紀錄片遮幅）：
    * 序幕：鬱金香 × 油菜花 × 舟川櫻並木 × 北阿爾卑斯殘雪連峰「春之四重奏」同框破題
    * Chapter 1：北陸新幹線 · 奔向富山雪山與碧海（車站出發、車窗雪山溪流、湛藍富山灣、晴空抵達）
    * Chapter 2：朝日町舟川 · 春之四重奏絕景（紅粉鬱金香花毯、金黃油菜花、滿開櫻堤與壯麗白雪連峰）
    * Chapter 3：舟川兩岸 · 翠綠溪流與千本櫻（經典橋上對稱河道櫻花峽谷、清澈雪水急流、垂櫻親水特寫）
    * Chapter 4：櫻花隧道漫步 · 春日歡笑時光（1.2 公里櫻花拱門、旅伴漫步、粉紅祭典燈籠、可愛樹懶吊飾與花間微笑）
    * Chapter 5：殘雪連峰道別 · 北陸新幹線歸途（白橋回望櫻堤、午後雪山全景、北陸新幹線藍銅列車進站完美首尾呼應）
  - 配樂：經 Gemini 實耳試聽評選全新未用輕快溫暖木吉他民謠
    `audiojungle-26423410-inspiring-indie-folk/1. Inspiring Folk - Main version.mp3`
    （167.1s，161.5-162.5s 自然尾音漸弱與成片 162.5s 精準對齊）

執行方式：
  .venv/bin/python projects/asahi_funakawa_2026.py --preflight
  .venv/bin/python projects/asahi_funakawa_2026.py --edition short --preview --review
  .venv/bin/python projects/asahi_funakawa_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/岡山賞櫻/04-08",
    )
)

# 中性微調 iPhone HLG HDR 對比與飽和度，與 DJI Rec.709 廣角無縫銜接
TELE_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.04"

SHORT_CLIPS = [
    # ===== 序幕：春之四重奏全景破題（鬱金香、油菜花、滿開櫻堤、北阿爾卑斯殘雪同框）=====
    clip("IMG_1410.MOV", 3.00, 6.4, hdr=True, zoom=True, exposure=TELE_GRADE),

    # ===== Chapter 1：北陸新幹線 · 奔向富山雪山與碧海 =====
    clip(
        "IMG_1130.MOV",
        0.60,
        3.6,
        hdr=True,
        trans="none",
        mute=True,
        exposure=TELE_GRADE,
        caption=("北陸新幹線 · 奔向富山雪山與碧海  |  HOKURIKU SHINKANSEN", 3.2),
    ),
    # 精準切在 4.0s 鐵橋鋼架入鏡前，保留純淨車窗雪山與翠綠河川
    clip("IMG_1134.MOV", 0.60, 3.4, hdr=True, trans="none", mute=True, exposure=TELE_GRADE),
    clip("IMG_1137.MOV", 1.60, 4.0, hdr=True, trans="none", mute=True, exposure=TELE_GRADE),
    clip("IMG_1139.MOV", 1.80, 3.6, hdr=True, trans="none", mute=True, exposure=TELE_GRADE),
    clip("DJI_20260408130025_0060_D.MP4", 13.00, 3.6, hdr=False, trans="none"),

    # ===== Chapter 2：朝日町舟川 · 春之四重奏絕景（刪除 0:30 同機位跳接重複的 IMG_1148）=====
    clip(
        "IMG_1147.MOV",
        0.50,
        5.9,
        hdr=True,
        trans="none",
        exposure=TELE_GRADE,
        caption=("朝日町舟川 · 春之四重奏絕景  |  ASAHI FUNAKAWA SPRING QUARTET", 3.4),
    ),
    clip("IMG_1409.MOV", 2.00, 4.8, hdr=True, trans="none", exposure=TELE_GRADE),
    # 替換原重複黑衣路人鏡頭，改以純淨北阿爾卑斯殘雪連峰與滿開櫻堤全景銜接
    clip("IMG_1411.MOV", 0.60, 4.2, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1153.MOV", 0.80, 5.8, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1156.MOV", 3.00, 4.3, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1228.MOV", 4.50, 4.5, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1224.MOV", 6.80, 4.2, hdr=True, trans="none", exposure=TELE_GRADE),

    # ===== Chapter 3：舟川兩岸 · 翠綠溪流與千本櫻 =====
    clip(
        "IMG_1167.MOV",
        6.50,
        5.2,
        hdr=True,
        trans="none",
        exposure=TELE_GRADE,
        caption=("舟川兩岸 · 翠綠溪流與千本櫻  |  FUNAKAWA RIVER SAKURA", 3.4),
    ),
    clip("IMG_1172.MOV", 8.20, 5.0, hdr=True, trans="none", zoom=True, exposure=TELE_GRADE),
    clip("IMG_1182.MOV", 6.80, 4.2, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1184.MOV", 10.50, 4.2, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1232.MOV", 19.50, 4.0, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1233.MOV", 0.50, 3.8, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1384.MOV", 0.60, 4.0, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1385.MOV", 7.50, 4.0, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1386.MOV", 5.80, 3.8, hdr=True, trans="none", exposure=TELE_GRADE),

    # ===== Chapter 4：櫻花隧道漫步 · 春日歡笑時光（先景後人，緊密串聯鑽樹枝比 YA -> 樹懶 -> 河岸 -> 花叢探頭）=====
    clip(
        "IMG_1232.MOV",
        13.50,
        4.4,
        hdr=True,
        trans="none",
        exposure=TELE_GRADE,
        caption=("櫻花隧道漫步 · 春日歡笑時光  |  SAKURA TUNNEL STROLL", 3.4),
    ),
    clip("IMG_1289.MOV", 3.00, 3.8, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1375.MOV", 0.60, 4.0, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1235.MOV", 2.00, 4.4, hdr=True, trans="none", exposure=TELE_GRADE),
    # 9.6s 從準備鑽過櫻花枝條切入，完整保留 12.5-14.2s 抬頭微笑比 YA 的情緒高點！
    clip("IMG_1275.MOV", 9.60, 4.6, hdr=True, trans="none", exposure=TELE_GRADE),
    # 櫻花樹下與巨型毛孩（阿拉斯加雪橇犬與薩摩耶）親親合照亮點（保留原廣角與手機、拉高人聲並自動閃避配樂）
    clip(
        "DJI_20260408123023_0058_D.MP4",
        85.40,
        7.4,
        hdr=False,
        trans="none",
        ambient=1.05,
        duck_bgm=True,
    ),
    clip("IMG_1376.MOV", 21.00, 3.1, hdr=True, trans="none", mute=True, exposure=TELE_GRADE),
    clip("IMG_1381.MOV", 11.20, 4.0, hdr=True, trans="none", exposure=TELE_GRADE),
    clip("IMG_1381.MOV", 22.60, 3.4, hdr=True, trans="none", exposure=TELE_GRADE),
    # 精準切在 8.2s 笑容最清晰瞬間，避開 8.4-8.8s 前景櫻花遮臉
    clip("IMG_1383.MOV", 6.10, 2.1, hdr=True, trans="none", mute=True, exposure=TELE_GRADE),

    # ===== Chapter 5：殘雪連峰道別 · 北陸新幹線歸途（已刪除 02:17 路邊照相之 DJI_0062）=====
    clip(
        "DJI_20260408125642_0059_D.MP4",
        43.00,
        4.0,
        hdr=False,
        trans="none",
        caption=("殘雪連峰道別 · 北陸新幹線歸途  |  FAREWELL TO TOYAMA", 3.4),
    ),
    clip("IMG_1408.MOV", 21.80, 5.4, hdr=True, trans="none", zoom=True, exposure=TELE_GRADE),
    clip("IMG_1418.MOV", 0.60, 4.2, hdr=True, trans="none", mute=True, exposure=TELE_GRADE),
    clip("IMG_1424.MOV", 0.60, 3.8, hdr=True, trans="none", mute=True, exposure=TELE_GRADE),
    # 北陸新幹線藍銅列車進站，左上微幅裁切避開右側鐵道迷與尾段模糊，對齊 162.5s 木吉他自然尾音
    clip(
        "IMG_1424.MOV",
        16.00,
        6.8,
        hdr=True,
        trans="none",
        mute=True,
        base_scale=1.20,
        crop_left=True,
        crop_up=True,
        exposure=TELE_GRADE,
    ),
]

# 全新未用：輕快溫暖春日木吉他民謠（167.1s，161.5-162.5s 自然尾音收束）
FUNAKAWA_DOC_BGM = "audiojungle-26423410-inspiring-indie-folk/1. Inspiring Folk - Main version.mp3"

PROJECT = ThemeProject(
    theme_id="asahi_funakawa_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="朝日町舟川 · 春之四重奏",
    title_sub="ASAHI FUNAKAWA SPRING QUARTET  |  TOYAMA, JAPAN",
    outro_text="ASAHI FUNAKAWA, TOYAMA  ·  APRIL 2026",
    intro_dim_alpha=0.44,
    title_fade_out_start=4.00,
    title_fade_out_sec=0.90,
    outro_dur_sec=3.20,
    fade_out_sec=5.40,
    color_grade="eq=contrast=1.05:saturation=1.08,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.15,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.18,
    editions={
        "short": EditionSpec(
            name="2026 日本富山朝日町舟川春之四重奏紀錄片 (2分43秒加長版)",
            output_stem="2026_日本富山_朝日町舟川春之四重奏_紀錄片",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[FUNAKAWA_DOC_BGM],
            ambient_volume="0.10",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_日本富山_朝日町舟川春之四重奏_紀錄片.jpg",
            src_file="IMG_1410.MOV",
            timestamp=5.5,
            hdr=True,
            badge="4K 60P  ·  TOYAMA SPRING QUARTET",
            main_title="舟川春之四重奏",
            sub_title="北阿爾卑斯殘雪 × 千本櫻 × 鬱金香 × 油菜花",
            en_footer="ASAHI FUNAKAWA  ·  TOYAMA, JAPAN  |  APR 2026",
            accent_rgba=(255, 195, 215, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
