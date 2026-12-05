#!/usr/bin/env python3
"""
主題專案檔：2026 日本富山 · 朝日町舟川【春之四重奏】9:16 Reels / Shorts 精修版 (projects/asahi_funakawa_2026_reel.py)
套用 ReelCraft v2.2 五階段雙重自審閉環流程 + 物理頻譜（sub=0.04, mid=0.84）與音訊試聽雙驗證：
  - 配樂升級：改用零銅管、零重鼓之清新輕快原聲室內樂 `Positive Playful Classic/Extra_Short_Soft.wav`
    （53.7s，51-52s 輕柔自然收束，原聲吉他、輕鋼琴與柔和弦樂完美契合春日微風與櫻花療癒氛圍）。
  - 依 Gemini App 審片完成全部 3 項畫面精修（00:52.00 = 52.0 秒，全滿版 9:16 4K 60fps）：
    * 三隻絨毛吊飾（#15–#17）壓縮為每顆 1.2s 輕快跳切，中段節奏更活潑俐落；
    * 替換原 00:57 重複黑衣路人鬱金香鏡頭，改以純風景舟川溪流櫻花峽谷（IMG_1172）銜接；
    * 結尾定格（#22 IMG_1227）套用 base_scale=1.12 + crop_left=True，將右側邊緣半個路人徹底移出畫面。

執行方式：
  .venv/bin/python projects/asahi_funakawa_2026_reel.py --preflight
  .venv/bin/python projects/asahi_funakawa_2026_reel.py --edition short --preview --review
  .venv/bin/python projects/asahi_funakawa_2026_reel.py --edition short --thumbnails --sync-doc --clean-cache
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

HDR_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.04"

REEL_CLIPS = [
    # ===== Hook：垂直四層同框（鬱金香 + 油菜花 + 櫻花堤 + 殘雪連峰）=====
    clip("IMG_1410.MOV", 3.80, 3.6, hdr=True, zoom=True, exposure=HDR_GRADE),

    # ===== Slot 1：春之四重奏 · 殘雪連峰與舟川櫻堤 =====
    clip(
        "IMG_1225.MOV",
        10.40,
        2.5,
        hdr=True,
        trans="none",
        exposure=HDR_GRADE,
        caption=("朝日町舟川 · 春之四重奏  |  SPRING QUARTET", 2.2),
    ),
    clip("IMG_1148.MOV", 4.20, 2.5, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_1147.MOV", 0.60, 2.4, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_1180.MOV", 15.40, 2.4, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_1181.MOV", 18.00, 2.2, hdr=True, trans="none", exposure=HDR_GRADE),

    # ===== Slot 2：舟川千本櫻隧道 · 陽光漫步 =====
    clip(
        "IMG_1181.MOV",
        4.00,
        2.4,
        hdr=True,
        trans="none",
        exposure=HDR_GRADE,
        caption=("舟川千本櫻隧道  |  SAKURA TUNNEL", 2.2),
    ),
    clip("IMG_1229.MOV", 5.00, 2.5, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_1237.MOV", 0.50, 2.3, hdr=True, trans="none", mute=True, exposure=HDR_GRADE),
    clip("IMG_1290.MOV", 15.00, 2.3, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_1294.MOV", 14.50, 2.1, hdr=True, trans="none", exposure=HDR_GRADE),
    clip("IMG_1167.MOV", 7.00, 2.0, hdr=True, trans="none", exposure=HDR_GRADE),

    # ===== Slot 3：春日滿開歡樂時光 & 療癒玩偶 1.2s 輕快跳切 =====
    clip(
        "IMG_1290.MOV",
        1.00,
        2.2,
        hdr=True,
        trans="none",
        mute=True,
        exposure=HDR_GRADE,
        caption=("春日滿開歡樂時光  |  FULL BLOOM JOY", 2.0),
    ),
    clip("IMG_1295.MOV", 13.00, 2.2, hdr=True, trans="none", mute=True, exposure=HDR_GRADE),
    clip("IMG_1367.MOV", 0.80, 1.2, hdr=True, trans="none", mute=True, exposure=HDR_GRADE),
    clip("IMG_1368.MOV", 1.80, 1.2, hdr=True, trans="none", mute=True, exposure=HDR_GRADE),
    clip("IMG_1380.MOV", 1.20, 1.2, hdr=True, trans="none", mute=True, exposure=HDR_GRADE),
    clip("IMG_1383.MOV", 6.20, 2.2, hdr=True, trans="none", mute=True, exposure=HDR_GRADE),

    # ===== Slot 4：純淨舟川櫻花溪流與北阿爾卑斯殘雪收尾 =====
    clip(
        "IMG_1302.MOV",
        25.80,
        2.6,
        hdr=True,
        trans="none",
        exposure=HDR_GRADE,
        caption=("富山朝日町 · 春日記憶  |  TOYAMA, JAPAN", 2.2),
    ),
    clip("IMG_1408.MOV", 22.80, 2.8, hdr=True, trans="none", exposure=HDR_GRADE),
    # 替換原重複路人鏡頭，改用純淨舟川河道千本櫻與遠山雪景
    clip("IMG_1172.MOV", 8.20, 2.6, hdr=True, trans="none", exposure=HDR_GRADE),
    # 從 11.8s 切入並套用 1.12x 左側對齊微幅裁切，從第 1 幀到淡出完全無右側邊緣路人，對齊 52.0s 自然尾音
    clip(
        "IMG_1227.MOV",
        11.80,
        4.6,
        hdr=True,
        trans="none",
        mute=True,
        zoom=True,
        base_scale=1.12,
        crop_left=True,
        exposure=HDR_GRADE,
    ),
]

# 全新未用：輕快柔和原聲吉他、輕鋼琴與室內弦樂（sub=0.04 零銅管零重鼓，53.7s，51-52s 輕柔自然收束）
FUNAKAWA_REEL_BGM = "Positive Playful Classic/Extra_Short_Soft.wav"

PROJECT = ThemeProject(
    theme_id="asahi_funakawa_2026_reel",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="舟川 · 春之四重奏",
    title_sub="ASAHI FUNAKAWA  |  TOYAMA",
    outro_text="ASAHI FUNAKAWA  ·  APR 2026",
    intro_dim_alpha=0.55,
    title_fade_out_start=2.50,
    title_fade_out_sec=0.75,
    outro_dur_sec=2.40,
    fade_out_sec=4.20,
    color_grade="eq=contrast=1.05:saturation=1.09,colorbalance=rs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.15,colorbalance=rs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="2026 日本富山朝日町舟川春之四重奏 Reels 精修版 (52秒)",
            output_stem="2026_日本富山_朝日町舟川春之四重奏_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[FUNAKAWA_REEL_BGM],
            ambient_volume="0.10",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="Reel封面_2026_日本富山_朝日町舟川春之四重奏.jpg",
            src_file="IMG_1229.MOV",
            timestamp=15.5,
            hdr=True,
            badge="TOYAMA  ·  SPRING QUARTET",
            main_title="春之四重奏",
            sub_title="殘雪連峰 × 千本櫻 × 鬱金香花海",
            en_footer="ASAHI FUNAKAWA  |  APR 2026",
            accent_rgba=(255, 195, 215, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
