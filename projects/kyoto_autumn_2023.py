#!/usr/bin/env python3
"""
主題專案檔：2023 京都秋楓・家族紀行 (projects/kyoto_autumn_2023.py)
行程依拍攝日期順序編排（2023-11-19 ～ 2023-11-25）：
  Day 1 (11/19) 京都車站藍調初夜（啟程）
  Day 2 (11/20) 大阪・梅田藍天大廈 ＆ 大阪城金黃銀杏護城河
  Day 3 (11/21) 醍醐寺・弁天堂池畔倒影 ＆ 京都御苑金黃銀杏
  Day 4 (11/22) 嵐山・天龍寺曹源池・大堰川屋形船 ＆ 東寺五重塔夜楓
  Day 5 (11/23) 滋賀・MIHO 美術館（貝聿銘隧道） ＆ 石山寺紅葉參道
  Day 6 (11/24) 宇治・中村藤吉平等院店 ＆ 平等院鳳凰堂
  Day 7 (11/25) 長岡京・總本山光明寺楓葉參道 ＆ 巨型銀杏終章

色域與畫幅規範：
  - 所有 DJI_00xx.MOV 均為 4K60 Rec.709 SDR → hdr=False
  - 所有 Sony A7 III (ILCE-7M3) 橫式 3:2 JPEG 均為 SDR → hdr=False
  - 4 支直式 9:16 手機蒙布朗影片（含唯一的 HDR IMG_20231121_125024.mov）不直接混入 16:9，
    改以橫式 Sony A7 III 蒙布朗特寫（DSC03272.jpg）呈現，避免左右黑邊。

全新配樂（全專案從未使用過）：
  - `audiojungle-20711901-inspired-piano/Inspired Piano.wav`
    全長 150.3s，自然鋼琴尾音收束於 148.0s（has_natural_tail=True），
    exact cues：00:00–00:26 獨奏鋼琴前奏 → 00:26–01:19 弦樂漸強推進 →
    01:20–01:33 靜謐獨奏呼吸橋段 → 01:33–02:13 情感高潮 → 02:14–02:28 鋼琴餘韻收尾。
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
        str(Path.home() / "Videos" / "Life" / "2023" / "京都賞楓"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2023" / "京都賞楓"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_kyoto_autumn_2023"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def photo_path(day: str, filename: str) -> str:
    """優先讀取本機快取之 Sony A7 III 精選 JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / f"{day}_{filename}"
    if cached.is_file():
        return str(cached)
    return str(PHOTO_DIR / day / "jpeg" / filename)


# 溫暖電影秋楓色調：保留紅楓層次與金黃銀杏通透感，避免暗部發死
AUTUMN_GRADE = (
    "eq=contrast=1.06:saturation=1.07,"
    "colorbalance=rs=0.015:gs=0.005:bs=-0.015:rh=0.02:bh=-0.01"
)
# Sony A7 III 靜態照輕微對齊 DJI 反差與飽和度，讓影片 ↔ 照片切換更自然連貫
PHOTO_GRADE = "eq=contrast=1.04:brightness=0.00:saturation=1.05"

# ==============================================================================
# Edition "short"：完整七日秋楓紀錄片（目標 148.0s，精準貼合 Inspired Piano.wav 自然尾音）
# ==============================================================================
SHORT_CLIPS = [
    # ===== ACT I (00:00–00:26)：獨奏鋼琴前奏 · 京都初夜與大阪啟程 =====
    clip(photo_path("11-19", "DSC06970.jpg"), 0.0, 5.2, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    clip("DJI_0070.MOV", 1.5, 3.6, hdr=False, trans="fadeblack", trans_dur=0.45, mute=True,
         caption=("大阪・梅田藍天大廈  |  UMEDA SKY BUILDING", 2.8)),
    clip("DJI_0071.MOV", 67.5, 4.0, hdr=False, trans="none", mute=True),
    clip("DJI_0075.MOV", 3.5, 4.8, hdr=False, trans="none", mute=True),

    clip(photo_path("11-20", "DSC07781.jpg"), 0.0, 3.8, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("大阪城・秋色護城河  |  OSAKA CASTLE", 2.9)),
    clip(photo_path("11-20", "DSC07756.jpg"), 0.0, 2.9, hdr=False, trans="fade", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("11-20", "DSC07865.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT II (00:26–00:48)：大提琴與弦樂進場 · 醍醐寺 ＆ 京都御苑 =====
    clip(photo_path("11-21", "DSC07966.jpg"), 0.0, 3.8, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=False, mute=True,
         pan_y=0.35, exposure=PHOTO_GRADE, caption=("醍醐寺・弁天堂  |  DAIGO-JI TEMPLE", 3.0)),
    clip("DJI_0077.MOV", 25.5, 4.2, hdr=False, trans="none", mute=True),
    clip(photo_path("11-21", "DSC08232.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip("DJI_0079.MOV", 29.5, 4.4, hdr=False, trans="none", mute=True),

    clip(photo_path("11-21", "DSC09014.jpg"), 0.0, 3.4, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=False, mute=True,
         pan_y=1.0, exposure=PHOTO_GRADE, caption=("京都御苑・金黃銀杏  |  KYOTO GYOEN", 2.8)),
    clip(photo_path("11-21", "DSC09071.jpg"), 0.0, 4.8, hdr=False, trans="none", zoom=True, mute=True,
         pan_y=0.25, exposure=PHOTO_GRADE),

    # ===== ACT III (00:48–01:15)：弦樂流動推進 · 嵐山天龍寺・大堰川 ＆ 東寺夜楓 =====
    clip("DJI_0080.MOV", 17.5, 3.8, hdr=False, trans="fadeblack", trans_dur=0.50, mute=True,
         caption=("嵐山・天龍寺曹源池  |  TENRYU-JI, ARASHIYAMA", 3.0)),
    clip(photo_path("11-22", "DSC09624.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    clip(photo_path("11-22", "DSC00078.jpg"), 0.0, 3.2, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("嵐山大堰川・遊船賞楓  |  ARASHIYAMA BOAT CRUISE", 2.9)),
    clip("DJI_0081.MOV", 46.8, 4.2, hdr=False, trans="none", mute=True),
    clip("DJI_0082.MOV", 40.5, 3.8, hdr=False, trans="none", mute=True),
    clip(photo_path("11-22", "DSC09983.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    clip(photo_path("11-22", "DSC00339.jpg"), 0.0, 4.0, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=True, mute=True,
         pan_y=-0.50, exposure=PHOTO_GRADE, caption=("東寺・五重塔夜楓  |  TO-JI TEMPLE, NIGHT", 3.0)),
    clip(photo_path("11-22", "DSC00392.jpg"), 0.0, 3.6, hdr=False, trans="fade", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT IV (01:15–01:36)：靜謐鋼琴獨奏呼吸橋段 · MIHO 美術館 ＆ 石山寺凝望 =====
    clip("DJI_0091.MOV", 143.0, 5.6, hdr=False, trans="fadeblack", trans_dur=0.50, mute=True,
         caption=("滋賀・MIHO 美術館  |  MIHO MUSEUM, SHIGA", 3.2)),
    clip(photo_path("11-23", "DSC00538.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip("DJI_0092.MOV", 11.5, 3.4, hdr=False, trans="none", mute=True),

    clip(photo_path("11-23", "DSC01381.jpg"), 0.0, 3.2, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("石山寺・紅葉參道  |  ISHIYAMA-DERA", 2.8)),
    clip(photo_path("11-23", "DSC01622.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=False, mute=True,
         pan_y=-0.20, exposure=PHOTO_GRADE),
    clip(photo_path("11-23", "DSC01723.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT V (01:36–02:14)：弦樂高潮 · 逆光紅楓、宇治平等院 ＆ 光明寺紅葉參道 =====
    clip("DJI_0096.MOV", 17.2, 4.4, hdr=False, trans="none", mute=True),
    clip(photo_path("11-23", "DSC01294.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=False, mute=True,
         pan_y=0.60, exposure=PHOTO_GRADE),

    clip("DJI_0100.MOV", 10.8, 3.2, hdr=False, trans="fadeblack", trans_dur=0.45, mute=True,
         caption=("宇治・中村藤吉 ＆ 平等院  |  UJI & BYODO-IN", 3.0)),
    clip(photo_path("11-24", "DSC01982.jpg"), 0.0, 2.8, hdr=False, trans="fade", trans_dur=0.35, zoom=False, mute=True,
         pan_y=0.25, exposure=PHOTO_GRADE),
    clip(photo_path("11-24", "DSC02087.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("11-24", "DSC02216.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=False, mute=True,
         pan_y=1.0, exposure=PHOTO_GRADE),
    clip(photo_path("11-24", "DSC02372.jpg"), 0.0, 3.6, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("11-24", "DSC02356.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=False, mute=True,
         pan_y=1.0, exposure=PHOTO_GRADE),
    clip(photo_path("11-24", "DSC02423.jpg"), 0.0, 2.7, hdr=False, trans="fade", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    clip(photo_path("11-25", "DSC02571.jpg"), 0.0, 3.4, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("長岡京・總本山光明寺  |  KOMYO-JI, NAGAOKAKYO", 3.0)),
    clip("DJI_0102.MOV", 31.0, 4.2, hdr=False, trans="fade", trans_dur=0.40, mute=True),
    clip(photo_path("11-25", "DSC02931.jpg"), 0.0, 3.2, hdr=False, trans="fade", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip("DJI_0103.MOV", 42.0, 4.4, hdr=False, trans="fade", trans_dur=0.40, mute=True),

    # ===== ACT VI (02:14–02:28)：獨奏鋼琴餘韻自然收束 · 藥醫門、蒙布朗 ＆ 巨型銀杏終章 =====
    clip(photo_path("11-25", "DSC03137.jpg"), 0.0, 3.6, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, mute=True,
         pan_y=0.10, exposure=PHOTO_GRADE),
    clip(photo_path("11-25", "DSC03272.jpg"), 0.0, 2.9, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("11-25", "DSC03460.jpg"), 0.0, 4.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         pan_y=-0.10, exposure=PHOTO_GRADE),
]

BGM_INSPIRED_PIANO = "audiojungle-20711901-inspired-piano/Inspired Piano.wav"

PROJECT = ThemeProject(
    theme_id="kyoto_autumn_2023",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="京都秋楓・家族紀",
    title_badge="醍醐寺・嵐山・MIHO・宇治・光明寺",
    title_seal="楓",
    title_accent_rgba=(215, 68, 52, 255),
    title_sub="KYOTO AUTUMN FAMILY JOURNEY  |  NOV 2023",
    outro_text="KYOTO AUTUMN  ·  NOV 2023",
    bar_h=0,
    caption_bg_alpha=185,
    intro_dim_alpha=0.40,
    title_fade_out_start=3.90,
    outro_dur_sec=3.60,
    fade_out_sec=2.40,
    color_grade=AUTUMN_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.09:saturation=1.14,"
        "colorbalance=rs=0.015:gs=0.005:bs=-0.015:rh=0.025:bh=-0.01"
    ),
    editions={
        "short": EditionSpec(
            name="2023 京都秋楓・家族紀行（4K 60fps 旗艦版）",
            output_stem="kyoto-autumn-2023",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_INSPIRED_PIANO],
            bgm_mode="single",
            bgm_start=0.0,
            ambient_volume="0.00",
            bgm_fade_out_sec=None,  # 使用曲目原生 148.0s 鋼琴獨奏自然尾音收束
            youtube=YouTubePublishSpec(
                title="2023 京都秋楓・家族紀行 4K 60fps｜醍醐寺・嵐山遊船・東寺夜楓・MIHO美術館・平等院・光明寺",
                description=(
                    "記錄 2023 年 11 月 19–25 日京都與關西七日賞楓家族之旅（Sony A7 III ＋ DJI 4K 60fps 實拍混剪）。\n"
                    "從京都車站藍調初夜啟程，走訪大阪梅田藍天大廈與大阪城金黃銀杏護城河，\n"
                    "漫步醍醐寺弁天堂池畔倒影、京都御苑金黃銀杏樹下、嵐山天龍寺與大堰川屋形船，\n"
                    "夜賞東寺五重塔點燈倒影；再前往滋賀 MIHO 美術館穿越貝聿銘隧道與石山寺紅葉參道，\n"
                    "最後在宇治中村藤吉、平等院鳳凰堂與長岡京總本山光明寺楓葉參道留下溫暖回憶。"
                ),
                tags=[
                    "京都賞楓",
                    "京都旅遊",
                    "Kyoto Autumn",
                    "醍醐寺",
                    "京都御苑",
                    "嵐山",
                    "天龍寺",
                    "東寺夜楓",
                    "MIHO美術館",
                    "石山寺",
                    "宇治平等院",
                    "光明寺",
                    "家族旅遊",
                    "4K60fps",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_1_2023京都秋楓_醍醐寺弁天堂.jpg",
                recording_date="2023-11-19",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2023京都秋楓_醍醐寺弁天堂.jpg",
            src_file=photo_path("11-21", "DSC08122.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  KYOTO AUTUMN  ·  7 DAYS",
            main_title="京都秋楓・家族紀",
            sub_title="醍醐寺 × 嵐山遊船 × MIHO美術館 × 平等院 × 光明寺",
            en_footer="KYOTO & SHIGA AUTUMN JOURNEY  |  NOV 2023",
            accent_rgba=(245, 130, 88, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2023京都秋楓_光明寺楓葉參道.jpg",
            src_file=photo_path("11-25", "DSC02571.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  長岡京・光明寺  ·  京都賞楓",
            main_title="京都紅葉・七日紀行",
            sub_title="大阪城 × 東寺夜楓 × 石山寺 × 宇治平等院",
            en_footer="KOMYO-JI, NAGAOKAKYO  ·  KYOTO  |  NOV 2023",
            accent_rgba=(245, 175, 85, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
