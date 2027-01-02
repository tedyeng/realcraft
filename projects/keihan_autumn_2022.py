#!/usr/bin/env python3
"""
主題專案檔：2022 京阪秋楓・十日紀 (projects/keihan_autumn_2022.py)
依使用者 Preview v2 審查 4 項建議全面升級（Preview v3）：
  1. 配樂替換與響度標準化：改用全專案（含所有 git 分支）100% 未使用之柔和日系鋼琴與輕量弦樂
     `~/Music/Instrumental Music/searching-for-hope_MyqQQIru.mp3`（121.1s，零鼓點、零人聲、
     零戲劇管弦），啟用 `bgm_loudnorm=True`（I=-16 LUFS / TP=-1.5 dBTP），落於 -14 至 -18 LUFS 區間。
  2. 音樂分層與淡化對位：
     - 總長精準收斂至 ~119.7s（02:00），開頭 1.0s 柔入、片尾 1.40s qsin 淡出貼合自然鋼琴尾韻。
     - 美食與 USJ 段落對齊配樂明亮高音鋼琴樂段（00:58–01:12），零重鼓干擾。
     - 祐齋亭圓窗／橫窗倒影精準對齊 01:30–01:36 獨奏鋼琴空間停頓，並以 audio_ramp_sec=0.60
       搭配 duck_bgm=0.86 微降密度保留呼吸感，常寂光寺平滑回升收束。
  3. 轉場與雙拼一致性：
     - 祐齋亭 → 竹林小徑 → 常寂光寺改為平滑交叉淡入淡出（fade 0.40s），消除連續 fadeblack 暗場停頓。
     - 全部 5 張雙拼統一為 dur=3.1、smoothleft (0.40s)、zoom=True，維持一致邊距與柔和進場節奏。
  4. 保留全部人物防裁切設定（bar_h=0、zoom=False/pan_y、4K 安全邊距雙拼）、祐齋亭圓窗／橫窗鏡射
     與英文 outro_text，避免 FONT_HELV 豆腐字。

執行方式：
  .venv/bin/python projects/keihan_autumn_2022.py --preflight
  .venv/bin/python projects/keihan_autumn_2022.py --edition short --preview --review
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

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2022" / "京阪賞楓"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2022" / "京阪賞楓"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_keihan_autumn_2022"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))

DAY_FOLDER_MAP = {
    "11-17": "11-17_Grand Front OSAKA",
    "11-18": "11-18_善峯寺、長岡天滿宮",
    "11-19": "11-19_三千院、寂光院",
    "11-20": "11-20_神戸牛 ステーキ Ishida",
    "11-21": "11-21_京都御苑、清水寺",
    "11-22": "11-22_大阪環球影城",
    "11-23": "11-23_大阪燒",
    "11-24": "11-24_龍穩寺、南禪寺",
    "11-25": "11-25_祐齋亭、常寂光寺",
    "11-26": "11-26_關西機場",
}


def photo_path(day: str, filename: str) -> str:
    """優先讀取本機快取之精選 JPEG（含預合成 4K 無裁切雙拼與圓窗畫框），若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / f"{day}_{filename}"
    if cached.is_file():
        return str(cached)
    cached_raw = LOCAL_PHOTO_CACHE / filename
    if cached_raw.is_file():
        return str(cached_raw)
    return str(PHOTO_DIR / DAY_FOLDER_MAP[day] / "jpeg" / filename)


# 溫暖電影秋楓色調：保留紅楓層次與金黃銀杏通透感，避免暗部發死
AUTUMN_GRADE = (
    "eq=contrast=1.05:saturation=1.07,"
    "colorbalance=rs=0.015:gs=0.005:bs=-0.015:rh=0.02:bh=-0.01"
)
# Sony A7 III 靜態照輕微對齊影片反差與飽和度
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.05"
# 室內美食與藍調夜景保持純淨色溫
NEUTRAL_GRADE = "eq=contrast=1.04:brightness=0.00:saturation=1.04"
# 片頭暗角＋微壓暗提升右側直書白字對比
OPENING_VIGNETTE = f"{NEUTRAL_GRADE},vignette=PI/4.5"
NIGHT_OPEN_VIGNETTE = f"{NEUTRAL_GRADE},vignette=PI/5.0"
# 暗部提亮補償（避免淡出前與室內窗框死黑）
SHADOW_LIFT_SOFT = "eq=gamma=1.09:brightness=0.015:contrast=1.04:saturation=1.06"
SHADOW_LIFT_MED = "eq=gamma=1.13:brightness=0.02:contrast=1.04:saturation=1.06"

# ==============================================================================
# Edition "short"：完整十日京阪賞楓紀錄片（目標 ~119.7s / 02:00，貼合鋼琴曲 121.1s 自然尾音）
# ==============================================================================
SHORT_CLIPS = [
    # ===== ACT I (00:00–00:19.5)：柔美鋼琴前奏 · 關西機場啟程 → 大阪夜色 → 善峯寺＆長岡天滿宮 =====
    clip(photo_path("11-26", "DSC04340.jpg"), 0.0, 4.0, hdr=False, trans="none", zoom=False,
         pan_y=-0.65, mute=True, exposure=OPENING_VIGNETTE,
         caption=("關西機場・啟程  |  AUTUMN IN KYOTO & OSAKA · NOV 2022", 3.0)),
    clip(photo_path("11-17", "DSC05337.jpg"), 0.0, 2.9, hdr=False, trans="fadeblack", trans_dur=0.30,
         zoom=True, pan_y=-0.20, mute=True, exposure=NIGHT_OPEN_VIGNETTE,
         caption=("大阪・Grand Front OSAKA  |  OSAKA NIGHT", 2.3)),

    clip("11-18_善峯寺、長岡天滿宮/DJI_0831.MOV", 31.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.30,
         mute=True, caption=("京都・善峯寺  |  YOSHIMINE-DERA TEMPLE", 2.8)),
    clip(photo_path("11-18", "DSC05712.jpg"), 0.0, 1.9, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("11-18", "diptych_yoshimine.jpg"), 0.0, 3.1, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=True, mute=True),
    clip(photo_path("11-18", "DSC05832.jpg"), 0.0, 1.9, hdr=False, trans="none", zoom=False, pan_y=-0.10,
         mute=True, exposure=PHOTO_GRADE),
    clip(photo_path("11-18", "DSC06054.jpg"), 0.0, 2.1, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("長岡天滿宮  |  NAGAOKA TENMANGU", 2.8)),
    clip(photo_path("11-18", "DSC06311.jpg"), 0.0, 1.8, hdr=False, trans="none", zoom=False, pan_y=0.10,
         mute=True, exposure=PHOTO_GRADE),

    # ===== ACT II (00:19.5–00:34.0)：鋼琴與輕弦樂漸進 · 大原三千院 ＆ 寂光院 =====
    clip("11-19_三千院、寂光院/C0001.MP4", 8.0, 2.7, hdr=False, trans="fadeblack", trans_dur=0.30,
         mute=True, caption=("大原・三千院  |  SANZEN-IN TEMPLE", 2.8)),
    clip(photo_path("11-19", "DSC06587.jpg"), 0.0, 1.8, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip("11-19_三千院、寂光院/DJI_0738.MOV", 58.0, 2.3, hdr=False, trans="none", mute=True),
    clip(photo_path("11-19", "DSC07176.jpg"), 0.0, 1.6, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("11-19", "diptych_sanzenin.jpg"), 0.0, 3.1, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=True, mute=True),

    clip("11-19_三千院、寂光院/DJI_0837.MOV", 63.8, 2.2, hdr=False, trans="fadeblack", trans_dur=0.30,
         mute=True, caption=("大原・寂光院  |  JAKKO-IN TEMPLE", 2.8)),
    clip(photo_path("11-19", "DSC08339.jpg"), 0.0, 1.8, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT III (00:34.0–00:58.1)：溫暖輕弦樂鋪陳 · 神戶牛 → 京都御苑銀杏 → 八坂塔＆清水寺 =====
    clip(photo_path("11-20", "DSC08770.jpg"), 0.0, 1.9, hdr=False, trans="fadeblack", trans_dur=0.30,
         zoom=True, mute=True, exposure=NEUTRAL_GRADE,
         caption=("神戶牛 ステーキ Ishida  |  KOBE BEEF", 2.8)),
    clip(photo_path("11-20", "DSC08911.jpg"), 0.0, 1.8, hdr=False, trans="none", zoom=True, mute=True,
         exposure=NEUTRAL_GRADE),
    clip(photo_path("11-20", "DSC08957.jpg"), 0.0, 1.8, hdr=False, trans="none", zoom=True, mute=True,
         exposure=NEUTRAL_GRADE),

    clip("11-22_大阪環球影城/C0008.MP4", 3.6, 2.5, hdr=False, trans="fadeblack", trans_dur=0.30,
         mute=True, caption=("京都御苑・金黃銀杏  |  KYOTO GYOEN", 2.8)),
    clip(photo_path("11-21", "DSC09365.jpg"), 0.0, 2.0, hdr=False, trans="none", zoom=False, pan_y=-0.20,
         mute=True, exposure=PHOTO_GRADE),
    clip("11-22_大阪環球影城/C0009.MP4", 10.0, 2.0, hdr=False, trans="none", mute=True),
    clip(photo_path("11-21", "DSC09652.jpg"), 0.0, 1.9, hdr=False, trans="none", zoom=False, pan_y=0.25,
         mute=True, exposure=PHOTO_GRADE),
    clip(photo_path("11-21", "DSC09217.jpg"), 0.0, 1.7, hdr=False, trans="none", zoom=True, mute=True,
         exposure=NEUTRAL_GRADE),
    clip(photo_path("11-21", "DSC09885.jpg"), 0.0, 1.7, hdr=False, trans="none", zoom=True, mute=True,
         exposure=NEUTRAL_GRADE),
    clip(photo_path("11-21", "diptych_kyoto.jpg"), 0.0, 3.1, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=True, mute=True),
    clip(photo_path("11-21", "DSC00046.jpg"), 0.0, 2.2, hdr=False, trans="none",
         zoom=True, mute=True, exposure=PHOTO_GRADE,
         caption=("清水寺・夕照與夜楓  |  KIYOMIZU-DERA", 2.8)),
    clip(photo_path("11-21", "DSC00435.jpg"), 0.0, 2.9, hdr=False, trans="fade", trans_dur=0.35,
         zoom=True, mute=True, exposure=SHADOW_LIFT_SOFT),

    # ===== ACT IV (00:58.1–01:12.0)：明亮流暢高音鋼琴樂段（零重鼓）· USJ ＆ 大阪燒 =====
    clip("11-22_大阪環球影城/DJI_0845.MOV", 1.2, 2.5, hdr=False, trans="fadeblack", trans_dur=0.30,
         mute=True, caption=("大阪環球影城  |  UNIVERSAL STUDIOS JAPAN", 2.8)),
    clip("11-22_大阪環球影城/DJI_0847.MOV", 18.0, 2.2, hdr=False, trans="none", mute=True),
    clip(photo_path("11-22", "DSC00965.jpg"), 0.0, 2.0, hdr=False, trans="none", zoom=False, pan_y=-0.45,
         mute=True, exposure=NEUTRAL_GRADE),
    clip(photo_path("11-22", "DSC01006.jpg"), 0.0, 2.2, hdr=False, trans="none", zoom=False, pan_y=-0.85,
         mute=True, exposure=SHADOW_LIFT_SOFT),

    clip(photo_path("11-23", "DSC01145.jpg"), 0.0, 1.9, hdr=False, trans="fadeblack", trans_dur=0.30,
         zoom=True, mute=True, exposure=NEUTRAL_GRADE,
         caption=("大阪・鐵板大阪燒  |  OKONOMIYAKI, OSAKA", 2.8)),
    clip(photo_path("11-23", "DSC01256.jpg"), 0.0, 1.7, hdr=False, trans="none", zoom=True, mute=True,
         exposure=NEUTRAL_GRADE),
    clip(photo_path("11-23", "DSC01285.jpg"), 0.0, 2.0, hdr=False, trans="none", zoom=True, mute=True,
         exposure=SHADOW_LIFT_SOFT),

    # ===== ACT V (01:12.0–01:27.2)：溫柔情感推進 · 龍穩寺 ＆ 南禪寺三門・水路閣 =====
    clip("11-24_龍穩寺、南禪寺/C0015.MP4", 11.0, 2.6, hdr=False, trans="fadeblack", trans_dur=0.30,
         mute=True, caption=("京都・龍穩寺  |  RYOON-JI TEMPLE", 2.8)),
    clip("11-24_龍穩寺、南禪寺/C0016.MP4", 17.5, 2.2, hdr=False, trans="none", mute=True),
    clip(photo_path("11-24", "DSC01591.jpg"), 0.0, 1.9, hdr=False, trans="none", zoom=False, pan_y=-0.20,
         mute=True, exposure=PHOTO_GRADE),

    clip("11-24_龍穩寺、南禪寺/DJI_0854.MOV", 34.8, 2.1, hdr=False, trans="fadeblack", trans_dur=0.30,
         mute=True, caption=("南禪寺・三門與水路閣  |  NANZEN-JI TEMPLE", 2.8)),
    clip(photo_path("11-24", "DSC02477.jpg"), 0.0, 1.9, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("11-24", "diptych_nanzenji.jpg"), 0.0, 3.1, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=True, mute=True),
    clip(photo_path("11-24", "DSC02796.jpg"), 0.0, 1.9, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT VI (01:27.2–01:57.5)：獨奏鋼琴呼吸空間與自然尾韻 · 嵐山桂川 → 祐齋亭窗景鏡射 → 竹林 → 常寂光寺 =====
    clip(photo_path("11-25", "DSC02934.jpg"), 0.0, 2.6, hdr=False, trans="fadeblack", trans_dur=0.30,
         zoom=False, pan_y=0.10, mute=True, exposure=PHOTO_GRADE,
         caption=("嵐山・桂川秋色  |  KATSURA RIVER", 2.1)),

    clip("11-25_祐齋亭、常寂光寺/IMG_20221125_094717.MOV", 0.6, 2.8, hdr=False, trans="fade", trans_dur=0.35,
         mute=True, duck_bgm=0.86, caption=("嵐山・祐齋亭  |  YUSAI-TEI, ARASHIYAMA", 2.8)),
    clip(photo_path("11-25", "card_DSC03190.jpg"), 0.0, 3.8, hdr=False, trans="none", zoom=False,
         mute=True, duck_bgm=0.86, exposure=SHADOW_LIFT_SOFT),
    clip(photo_path("11-25", "DSC03082.jpg"), 0.0, 3.3, hdr=False, trans="none", zoom=True,
         mute=True, duck_bgm=0.86, exposure=SHADOW_LIFT_MED),
    clip("11-25_祐齋亭、常寂光寺/DJI_0861.MP4", 0.5, 2.4, hdr=False, trans="none", mute=True, duck_bgm=0.86),
    clip(photo_path("11-25", "DSC03321.jpg"), 0.0, 2.2, hdr=False, trans="none", zoom=True,
         mute=True, duck_bgm=0.86, exposure=SHADOW_LIFT_SOFT),
    clip(photo_path("11-25", "diptych_yusaitei.jpg"), 0.0, 3.1, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=True, mute=True, duck_bgm=0.86),

    clip("11-25_嵐山竹林小徑.MOV", 1.0, 3.0, hdr=False, trans="fade", trans_dur=0.40,
         mute=True, duck_bgm=0.86, exposure=SHADOW_LIFT_MED,
         caption=("嵐山・竹林小徑  |  ARASHIYAMA BAMBOO GROVE", 2.3)),

    clip("11-25_祐齋亭、常寂光寺/DJI_0866.MOV", 13.0, 2.7, hdr=False, trans="fade", trans_dur=0.40,
         mute=True, caption=("嵐山・常寂光寺  |  JOJAKKO-JI TEMPLE", 2.8)),
    clip(photo_path("11-25", "DSC03960.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=False, pan_y=-0.30,
         mute=True, exposure=PHOTO_GRADE),
    clip(photo_path("11-25", "DSC04185.jpg"), 0.0, 4.3, hdr=False, trans="none", zoom=False, pan_y=0.0,
         mute=True, exposure=SHADOW_LIFT_SOFT),
]

BGM_SOFT_PIANO = "searching-for-hope_MyqQQIru.mp3"

PROJECT = ThemeProject(
    theme_id="keihan_autumn_2022",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "Instrumental Music",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="京阪秋楓・十日紀",
    title_badge="大阪・善峯寺・三千院・清水寺・嵐山祐齋亭",
    title_seal="楓",
    title_accent_rgba=(215, 78, 52, 255),
    title_sub="AUTUMN IN KYOTO & OSAKA  |  NOV 2022",
    outro_text="AUTUMN IN KYOTO & OSAKA  ·  NOV 2022",
    bar_h=0,
    caption_bg_alpha=195,
    intro_dim_alpha=0.46,
    fade_in_sec=0.80,
    title_fade_out_start=3.00,
    title_fade_out_sec=0.80,
    outro_black_hold_sec=2.20,
    outro_dur_sec=1.80,
    outro_fade_in_sec=0.45,
    outro_fade_out_sec=0.60,
    fade_out_sec=1.00,
    color_grade=AUTUMN_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.12,"
        "colorbalance=rs=0.02:gs=0.005:bs=-0.015:rh=0.02:bh=-0.01"
    ),
    editions={
        "short": EditionSpec(
            name="2022 京阪秋楓・十日紀（4K 60fps 旗艦版）",
            output_stem="keihan-autumn-2022",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_SOFT_PIANO],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=0.60,
            bgm_fade_out_sec=1.40,
            bgm_fade_out_curve="qsin",
            youtube=YouTubePublishSpec(
                title="2022 京阪秋楓十日紀 4K 60fps｜善峯寺・三千院・清水寺夜楓・環球影城・南禪寺水路閣・嵐山祐齋亭圓窗鏡射與常寂光寺",
                description=(
                    "記錄 2022 年 11 月 17–26 日京阪賞楓十日旅程（Sony A7 III ＋ DJI 4K 60fps 影片與精選照片穿插剪輯）。\n"
                    "從關西機場起飛啟程與大阪 Grand Front OSAKA 夜間銀杏開場，依序走訪善峯寺、長岡天滿宮、大原三千院與寂光院；\n"
                    "品嚐神戶牛鐵板燒後漫步京都御苑金黃銀杏、清水寺夕照與藍調夜楓；\n"
                    "接著暢遊大阪環球影城超級任天堂世界與霍格華茲、大啖大阪燒；\n"
                    "最後回到京都龍穩寺、南禪寺水路閣、嵐山桂川遊船、祐齋亭圓窗與橫窗紅葉鏡射、嵐山竹林小徑，\n"
                    "在常寂光寺的黃昏金楓全景中留下溫暖秋日回憶。"
                ),
                tags=[
                    "京都賞楓",
                    "大阪賞楓",
                    "善峯寺",
                    "三千院",
                    "清水寺夜楓",
                    "大阪環球影城",
                    "南禪寺",
                    "水路閣",
                    "嵐山竹林小徑",
                    "祐齋亭",
                    "常寂光寺",
                    "4K60fps",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_1_2022京阪秋楓_祐齋亭圓窗.jpg",
                recording_date="2022-11-17",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2022京阪秋楓_祐齋亭圓窗.jpg",
            src_file=photo_path("11-25", "card_DSC03190.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  AUTUMN LEAVES  ·  10 DAYS",
            main_title="京阪秋楓・十日紀",
            sub_title="善峯寺 × 三千院 × 清水寺夜楓 × 嵐山祐齋亭",
            en_footer="KYOTO & OSAKA  ·  NOV 2022",
            accent_rgba=(245, 130, 95, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2022京阪秋楓_清水寺藍調.jpg",
            src_file=photo_path("11-21", "DSC00435.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  京都清水寺  ·  藍調夜楓",
            main_title="楓染古都・十日紀行",
            sub_title="京都御苑 × 南禪寺水路閣 × 常寂光寺 × 環球影城",
            en_footer="KIYOMIZU-DERA  ·  KYOTO  |  NOV 2022",
            accent_rgba=(250, 175, 105, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
