#!/usr/bin/env python3
"""
主題專案檔：2025 奧捷德九日精華 9:16 Reel（精修 ~50s 拍點版）(projects/austria_czechia_2025_reel.py)
依 120 BPM（0.50s 拍點 / 2.00s 小節）精準剪接，全長約 49.8s（落於 35–55s 黃金完播區間）：
  - Hook (00:00–00:03.0)：哈修塔特晨霧教堂倒影 (1.5s) ＋ 布拉格老城廣場 (1.5s) 雙強地標震撼開場
  - 布拉格 (03.0–12.0s)：天文鐘 → 聖維特座堂 → 藍調夜色雙拼 → 晚宴歡笑雙拼
  - 庫倫洛夫 (12.0–18.5s)：童話紅瓦俯瞰 → 晨光石板巷 → 紅門＆中世紀變裝乾杯雙拼
  - 哈修塔特＆聖沃夫岡 (18.5–25.5s)：湖畔合影雙拼 → 沃夫岡湖白鵝 → 湖畔甲板
  - 德國國王湖 (25.5–32.5s)：紅蔥頭教堂 → 翡翠峽灣船頭 → 湖畔長椅＆情侶合影雙拼
  - 薩爾斯堡 (32.5–37.5s)：老城漫遊 → 要塞俯瞰綠圓頂
  - 維也納終章 (37.5–46.8s)：聖史蒂芬大教堂 → 熊布朗宮大畫廊 → 紅色電車 → 美景宮全家福＆克林姆《吻》
  - 精裝收尾卡 (46.8–49.8s)：城市清單＋互動提問，隨小提琴尾音自然淡出

人物零裁切保護：
  - 所有含人物之照片均以 ImageOps.contain 完整保留全幅構圖（2160x3840 雙格對比／畫框，固定 zoom=False）。
  - 徹底移除原 00:42 雨滴鹽礦纜車鏡頭；減少滿版↔雙格頻繁跳換。

全新未使用配樂（全專案與所有 git 分支 100% 未使用）：
  - `~/Music/Instrumental Music/lady-be-mine_fJSRlZrO.mp3`
    （50.4s，120 BPM 歐陸爵士小提琴＋木吉他輕快弦樂，純器樂零人聲、零浮水印，48–50s 自然收尾）

執行方式：
  .venv/bin/python projects/austria_czechia_2025_reel.py --preflight
  .venv/bin/python projects/austria_czechia_2025_reel.py --edition short --preview --sync-doc
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from reelcraft import (
    EditionSpec,
    ThemeProject,
    ThumbnailSpec,
    YouTubePublishSpec,
    clip,
    run_theme_cli,
)

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2025" / "奧捷之旅"),
    )
)
PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_austria_czechia_2025_reel"


def rph(name: str) -> str:
    return str(PHOTO_CACHE / name)


EUROPE_HDR_GRADE = (
    "eq=contrast=1.04:brightness=-0.01:saturation=1.07,"
    "colorbalance=rs=0.006:gs=0.002:bs=-0.004"
)
PHOTO_GRADE = "eq=contrast=1.03:saturation=1.05"
HOOK_GRADE = "eq=gamma=1.05:contrast=1.06:saturation=1.08"

REEL_CLIPS = [
    # ===== Hook (0.0–3.0s)：哈修塔特晨霧 ＋ 布拉格老城廣場（1.5s + 1.5s，3拍+3拍） =====
    clip("05-18/IMG_5725.MOV", 2.0, 1.50, hdr=True, zoom=True, mute=True, exposure=HOOK_GRADE),
    clip("05-14/IMG_5257.MOV", 2.0, 1.50, hdr=True, trans="none", mute=True, exposure=EUROPE_HDR_GRADE),

    # ===== 布拉格（3.0–12.0s，統一先動態再雙格對比） =====
    clip("05-14/IMG_5266.MOV", 37.0, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE, caption=("布拉格 · 天文鐘  |  PRAGUE", 1.8)),
    clip("05-15/IMG_5328.MOV", 26.0, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE, caption=("聖維特主教座堂  |  ST. VITUS", 1.8)),
    clip(rph("r_d1_prague_night.jpg"), 0.0, 2.50, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),
    clip(rph("r_d2_prague_dinner.jpg"), 0.0, 2.50, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),

    # ===== 庫倫洛夫（12.0–18.5s） =====
    clip("05-16/IMG_5519.MOV", 7.5, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE, caption=("庫倫洛夫 · 童話紅瓦  |  ČESKÝ KRUMLOV", 1.8)),
    clip("05-17/IMG_5603.MOV", 1.5, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE),
    clip(rph("r_d3_ck_medieval.jpg"), 0.0, 2.50, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),

    # ===== 哈修塔特 ＆ 聖沃夫岡（已移除雨滴纜車鏡頭，精簡雙格停留） =====
    clip(rph("r_d5_hallstatt_people.jpg"), 0.0, 2.00, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),
    clip("05-18/IMG_5862.MOV", 0.5, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE, caption=("聖沃夫岡 · 湖畔天鵝  |  ST. WOLFGANG", 1.8)),
    clip(rph("r_d5_wolfgang_deck.jpg"), 0.0, 1.80, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),

    # ===== 德國國王湖（25.0–32.0s） =====
    clip("05-19/IMG_5937.MOV", 1.0, 2.50, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE, caption=("德國國王湖 · 紅蔥頭教堂  |  KÖNIGSSEE", 2.2)),
    clip("05-19/IMG_5983.MOV", 2.0, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE),
    clip(rph("r_d6_koenigssee_stack.jpg"), 0.0, 2.50, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),

    # ===== 薩爾斯堡（32.0–36.0s） =====
    clip("05-20/IMG_6071.MOV", 16.0, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE, caption=("薩爾斯堡 · 老城漫遊  |  SALZBURG", 1.8)),
    clip("05-20/IMG_6085.MOV", 29.0, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE),

    # ===== 維也納終章（分散停留節奏：玫瑰園 → 美景宮全家福＆《吻》） =====
    clip("05-21/IMG_6144.MOV", 18.0, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE, caption=("維也納 · 聖史蒂芬大教堂  |  VIENNA", 1.8)),
    clip("05-21/IMG_6146.MOV", 16.0, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE, caption=("熊布朗宮 · 大畫廊  |  SCHÖNBRUNN PALACE", 1.8)),
    clip("05-21/IMG_6156.MOV", 7.5, 2.00, hdr=True, trans="none", mute=True,
         exposure=EUROPE_HDR_GRADE),
    clip(rph("r_d8_schonbrunn_roses.jpg"), 0.0, 2.00, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE),
    clip(rph("r_d9_belvedere_klimt.jpg"), 0.0, 2.60, hdr=False, trans="none", zoom=False, mute=True,
         exposure=PHOTO_GRADE, caption=("美景宮 · 克林姆《吻》  |  BELVEDERE", 2.2)),

    # ===== 精裝收尾卡（隨小提琴尾音自然淡出） =====
    clip(rph("outro_card_916.jpg"), 0.0, 3.40, hdr=False, trans="fadeblack", trans_dur=0.40,
         zoom=False, mute=True),
]

REEL_BGM = "lady-be-mine_fJSRlZrO.mp3"

PROJECT = ThemeProject(
    theme_id="austria_czechia_2025_reel",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "Instrumental Music",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="reel",
    title_main="奧捷德 · 九日精華",
    title_sub="PRAGUE  |  HALLSTATT  |  KÖNIGSSEE  |  VIENNA",
    outro_text="",
    bar_h=0,
    fade_in_sec=0.25,
    intro_dim_alpha=0.42,
    title_scrim_alpha=0.58,
    title_y_ratio=0.22,
    intro_dim_fade_out_start=2.20,
    intro_dim_fade_out_sec=0.55,
    title_fade_out_start=2.35,
    title_fade_out_sec=0.55,
    caption_x_ratio=0.05,
    caption_y_ratio=0.790,
    caption_font_scale=1.08,
    caption_bg_alpha=246,
    outro_black_hold_sec=0.0,
    outro_dur_sec=0.0,
    outro_fade_out_sec=0.0,
    fade_out_sec=1.20,
    auto_contrast=False,
    color_grade="eq=contrast=1.03:saturation=1.05",
    thumb_color_grade="eq=contrast=1.08:saturation=1.10",
    editions={
        "short": EditionSpec(
            name="2025 奧捷德九日精華 9:16 Reels (約50秒)",
            output_stem="2025_奧捷之旅_九日精華_Reel",
            clips=REEL_CLIPS,
            bgm_mode="single",
            bgm_tracks=[REEL_BGM],
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=0.45,
            bgm_fade_out_sec=1.80,
            bgm_fade_out_curve="qsin",
            youtube=YouTubePublishSpec(
                title="2025 奧捷德夢幻九日 4K Shorts｜哈修塔特晨霧・國王湖・布拉格・庫倫洛夫・薩爾斯堡・維也納",
                description=(
                    "2025 年 5 月奧捷德九日精華 50 秒直式短片（iPhone 16 Pro 4K HDR 實拍 ＋ 零裁切寫真混剪）。\n"
                    "布拉格、庫倫洛夫童話紅瓦、哈修塔特晨霧日出、聖沃夫岡天鵝、\n"
                    "德國國王湖紅蔥頭教堂、薩爾斯堡要塞與維也納熊布朗宮・美景宮克林姆《吻》。\n\n"
                    "哪一站是你最想去的歐洲夢幻小鎮？歡迎留言分享！\n"
                    "#Shorts #奧捷旅遊 #哈修塔特 #國王湖 #布拉格 #維也納 #歐洲旅遊"
                ),
                tags=[
                    "奧捷旅遊",
                    "哈修塔特",
                    "國王湖",
                    "布拉格",
                    "庫倫洛夫",
                    "維也納",
                    "歐洲旅遊",
                    "Shorts",
                    "4K",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="IG封面_1_奧捷之旅_哈修塔特晨霧.jpg",
                recording_date="2025-05-14",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="IG封面_1_奧捷之旅_哈修塔特晨霧.jpg",
            src_file="05-18/IMG_5725.MOV",
            timestamp=2.5,
            hdr=True,
            badge="AUSTRIA · CZECHIA · BAVARIA  ·  9 DAYS",
            main_title="奧捷德・夢幻九日",
            sub_title="哈修塔特晨霧 × 國王湖 × 布拉格 × 維也納",
            en_footer="MAY 2025  ·  EUROPE",
            accent_rgba=(214, 174, 102, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="IG封面_2_奧捷之旅_國王湖教堂.jpg",
            src_file="05-19/IMG_5937.MOV",
            timestamp=1.5,
            hdr=True,
            badge="KÖNIGSSEE  ·  ST. BARTHOLOMÄ",
            main_title="走進童話湖區",
            sub_title="庫倫洛夫 × 薩爾斯堡 × 熊布朗宮 × 美景宮",
            en_footer="BAVARIA, GERMANY  ·  MAY 2025",
            accent_rgba=(138, 204, 186, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
