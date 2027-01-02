#!/usr/bin/env python3
"""
主題專案檔：2023 新潟・河口湖・北上展勝地 賞櫻紀行 (projects/niigata_kawaguchiko_kitakami_2023.py)
行程依實際拍攝日期嚴格時間序編排（2023-04-06 ～ 2023-04-13）：
  Day 1 (04/06) 東京・上野不忍池 ＆ 弁天堂藍調夜景（純照片）
  Day 2 (04/07) 東京・草莓蛋糕午後茶韻（純照片 ＋ 雙拼無裁切寫真）
  Day 3 (04/08) 新潟・櫻吹雪花毯（DJI + Sony 4K 混剪 ＋ 雙拼無裁切撐傘寫真 ＋ 雪山過場）
  Day 4 (04/09) 富士山・新倉山淺間公園忠靈塔、本町通 ＆ 河口湖（晴空櫻花枠富士）
  Day 5 (04/10) 岩手・北上展勝地（珊瑚橋、燈籠櫻道、鯉魚旗、觀光馬車、SL火車、水仙櫻道與家人合照）
  Day 6 (04/11) 茨城・國營常陸海濱公園（見晴之丘琉璃唐草花海 ＆ 鬱金香）
  Day 7 (04/12) 東京・櫻新町八重櫻街道 ＆ 洋食（C0009 + 雙拼無裁切街拍）
  Day 8 (04/13) 東京・上野公園鏡球倒影趣味終章（純照片）

人物零裁切保護：
  - 所有 3:2 橫式人物照均經 tmp/selected_photos_niigata_crop_check.jpg 逐張核驗起始／結束 16:9 裁切框，
    緊密構圖一律設定 zoom=False 並微調 pan_y 保留頭頂與全身餘裕。
  - 直式 2:3 人物精選改以 4 張 3840x2160 預合成「無裁切雙拼旅行紀念畫框」特殊效果呈現
    （04-07_diptych_cafe.jpg、04-08_diptych_umbrella.jpg、04-10_diptych_kitakami.jpg、04-12_diptych_yaezakura.jpg），
    100% 完整保留原圖比例不裁切到人。

色域與畫幅規範：
  - 全部 32 支原始影片（25 支 DJI 4K60 ＋ 7 支 Sony A7 III 4K30）均為 Rec.709 / iec61966-2-4 SDR → hdr=False
  - 全部 Sony A7 III JPEG 均為 SDR → hdr=False
  - bar_h=0（全滿版 16:9，避免額外上下裁切壓迫人物構圖）

全新配樂（全專案與所有過往曲庫包 100% 從未使用過）：
  - `audiojungle-19726992-uplifting-orchestra/Uplifting Orchestra.wav`
    全長 162.46s，natural_end_sec=157.0s（has_natural_tail=True），surge=+1.7dB，sub=0.078。
    經 Gemini Files API（gemini-flash-latest）完整試聽確認：8/10，純器樂（無合唱、無口白、無浮水印），
    精確 2 秒能量包絡樂句轉折：
      00:00–00:16  獨奏鋼琴前奏（-23.6 ~ -15.3 dB）
      00:16–00:32  大提琴與弦樂溫柔鋪陳（-14.2 ~ -12.6 dB）
      00:32–00:34  戲劇性呼吸停頓（-28.5 dB）
      00:36–01:34  交響弦樂推進旅程（-10.3 ~ -6.9 dB）
      01:34–01:36  高潮前深呼吸（-15.9 dB）
      01:36–02:05  全曲壯麗高潮（-6.5 ~ -5.3 dB）
      02:06–02:37  26 秒晶瑩鋼琴尾奏自然衰減收束於 157.0s

執行方式：
  .venv/bin/python projects/niigata_kawaguchiko_kitakami_2023.py --preflight
  .venv/bin/python projects/niigata_kawaguchiko_kitakami_2023.py --edition short --preview --review
  .venv/bin/python projects/niigata_kawaguchiko_kitakami_2023.py --edition short --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Videos" / "Life" / "2023" / "新潟河口湖北上展勝地賞櫻"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2023" / "新潟河口湖北上展勝地賞櫻"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_niigata_kawaguchiko_kitakami_2023"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def photo_path(day: str, filename: str) -> str:
    """優先讀取本機快取之精選 JPEG（含預合成 4K 無裁切雙拼畫框），若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / filename
    if cached.is_file():
        return str(cached)
    cached_prefixed = LOCAL_PHOTO_CACHE / f"{day}_{filename}"
    if cached_prefixed.is_file():
        return str(cached_prefixed)
    return str(PHOTO_DIR / day / "jpeg" / filename)


# 春櫻清透電影色調：保持白／粉櫻通透不死灰、晴空清亮不過曝
SAKURA_GRADE = (
    "eq=contrast=1.05:saturation=1.07,"
    "colorbalance=rs=-0.005:gs=0.002:bs=0.015:rh=0.015:bh=0.005"
)
# Sony 靜態照片輕微對齊 DJI 反差與飽和度
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.04"
# 新潟陰天落瓣雪片段微提亮補暖，銜接清晰人像照
NIIGATA_OVERCAST_GRADE = (
    "eq=contrast=1.06:brightness=0.015:saturation=1.06,"
    "colorbalance=rh=0.015:bh=-0.005"
)

# ==============================================================================
# Edition "short"：完整八日春櫻紀錄片（目標 ~157.0s，精準貼合 Uplifting Orchestra.wav 自然鋼琴尾音）
# ==============================================================================
SHORT_CLIPS = [
    # ===== ACT I (00:00.0–00:16.0)：獨奏鋼琴前奏 · 東京上野啟程與午後茶韻 =====
    clip(photo_path("04-06", "DSC04989.jpg"), 0.0, 5.0, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-06", "DSC04964.jpg"), 0.0, 3.6, hdr=False, trans="fade", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-07", "DSC05035.jpg"), 0.0, 3.4, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("東京・午後茶韻  |  AFTERNOON TEA, TOKYO", 2.6)),
    clip(photo_path("04-07", "04-07_diptych_cafe.jpg"), 0.0, 4.8, hdr=False, trans="none", zoom=False, mute=True),

    # ===== ACT II (00:16.0–00:33.7)：大提琴與弦樂溫柔進場 → 00:32 呼吸停頓 · 新潟櫻吹雪花毯 =====
    clip("DJI_0899.MOV", 16.5, 4.2, hdr=False, trans="fadeblack", trans_dur=0.45, mute=True,
         exposure=NIIGATA_OVERCAST_GRADE, caption=("新潟・櫻吹雪花毯  |  NIIGATA SAKURA PETAL CARPET", 3.0)),
    clip(photo_path("04-08", "DSC05767.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=False, pan_y=-0.45, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-08", "04-08_diptych_umbrella.jpg"), 0.0, 3.8, hdr=False, trans="none", zoom=False, mute=True),
    clip("DJI_0904.MOV", 22.0, 3.6, hdr=False, trans="none", mute=True,
         exposure=NIIGATA_OVERCAST_GRADE),
    clip(photo_path("04-08", "DSC07757.jpg"), 0.0, 3.6, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT III (00:33.7–01:02.8)：全編制弦樂昂揚登場 · 新倉山淺間公園忠靈塔、本町通 ＆ 河口湖 =====
    clip(photo_path("04-09", "DSC08324.jpg"), 0.0, 4.4, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=False,
         pan_y=-0.75, mute=True, exposure=PHOTO_GRADE,
         caption=("新倉山淺間公園・忠靈塔  |  CHUREITO PAGODA & MT. FUJI", 3.2)),
    clip(photo_path("04-09", "DSC08111.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=False, pan_y=-0.35, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-09", "DSC08746.jpg"), 0.0, 3.0, hdr=False, trans="none", zoom=False, pan_y=-0.40, mute=True,
         exposure=PHOTO_GRADE),

    clip("DJI_0905.MOV", 3.5, 2.9, hdr=False, trans="fadeblack", trans_dur=0.45,
         base_scale=1.08, pan_x=-1.0, pan_y=-1.0, mute=True,
         caption=("河口湖・富士櫻影  |  LAKE KAWAGUCHIKO", 2.6)),
    clip(photo_path("04-09", "DSC08874.jpg"), 0.0, 4.2, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-09", "DSC08891.jpg"), 0.0, 4.8, hdr=False, trans="none", zoom=False, pan_y=-0.25, mute=True,
         exposure=PHOTO_GRADE),
    clip("DJI_0907.MOV", 44.6, 3.2, hdr=False, trans="none", mute=True),
    clip(photo_path("04-09", "DSC08927.jpg"), 0.0, 4.1, hdr=False, trans="none", zoom=False, pan_y=-0.20, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT IV (01:02.8–01:34.2)：交響弦樂推進 → 01:34 深呼吸 · 岩手北上展勝地序曲 =====
    clip("DJI_0908.MOV", 20.0, 3.4, hdr=False, trans="fadeblack", trans_dur=0.50, mute=True,
         caption=("岩手・北上展勝地  |  KITAKAMI TENSHOCHI, IWATE", 3.2)),
    clip(photo_path("04-10", "DSC00001.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip("DJI_0909.MOV", 20.5, 3.6, hdr=False, trans="none", mute=True),
    clip("C0002.MP4", 2.0, 4.4, hdr=False, trans="none", mute=True),
    clip(photo_path("04-10", "04-10_diptych_kitakami.jpg"), 0.0, 4.4, hdr=False, trans="none", zoom=False, mute=True),
    clip(photo_path("04-10", "DSC00397.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=False, pan_y=0.25, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-10", "DSC00651.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=False, pan_y=0.15, mute=True,
         exposure=PHOTO_GRADE),
    clip("DJI_0917.MOV", 1.0, 3.2, hdr=False, trans="none", mute=True),
    clip(photo_path("04-10", "DSC01107.jpg"), 0.0, 2.9, hdr=False, trans="none", zoom=True, pan_y=0.20, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT V (01:34.2–02:05.1)：全曲壯麗高潮 · 北上展勝地馬車＆水仙道 → 國營常陸海濱公園琉璃唐草 =====
    clip("DJI_0918.MOV", 0.5, 3.6, hdr=False, trans="none", mute=True),
    clip("C0005.MP4", 1.5, 4.0, hdr=False, trans="none", mute=True),
    clip("C0007.MP4", 2.2, 2.6, hdr=False, trans="none", stabilize=True, mute=True),
    clip(photo_path("04-10", "DSC09881.jpg"), 0.0, 4.0, hdr=False, trans="none", zoom=False, pan_y=0.10, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-10", "DSC01228.jpg"), 0.0, 3.9, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    clip("DJI_0921.MOV", 0.5, 5.6, hdr=False, trans="fadeblack", trans_dur=0.50, mute=True,
         caption=("茨城・國營常陸海濱公園  |  HITACHI SEASIDE PARK", 3.2)),
    clip(photo_path("04-11", "DSC02000.jpg"), 0.0, 3.6, hdr=False, trans="none", zoom=False, pan_y=-0.70, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-11", "DSC01891.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-11", "DSC02769.jpg"), 0.0, 4.1, hdr=False, trans="none", zoom=False, pan_y=-0.75, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT VI (02:06–02:37)：26 秒晶瑩鋼琴尾奏自然收束 · 東京櫻新町八重櫻 ＆ 鏡球終章 =====
    clip("C0009.MP4", 8.0, 5.2, hdr=False, trans="fadeblack", trans_dur=1.20, stabilize=True, mute=True,
         caption=("東京・櫻新町八重櫻  |  SAKURA-SHINMACHI, TOKYO", 3.0)),
    clip(photo_path("04-12", "04-12_diptych_yaezakura.jpg"), 0.0, 5.6, hdr=False, trans="none", zoom=False, mute=True),
    clip(photo_path("04-12", "DSC03088.jpg"), 0.0, 4.2, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-12", "DSC03191.jpg"), 0.0, 3.8, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(photo_path("04-13", "DSC03275.jpg"), 0.0, 5.4, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=False,
         pan_y=0.0, mute=True, exposure=PHOTO_GRADE,
         caption=("東京・春末回望  |  FINAL DAY IN TOKYO", 3.0)),
    clip(photo_path("04-13", "DSC03289.jpg"), 0.0, 6.6, hdr=False, trans="none", zoom=False,
         pan_y=-0.05, mute=True, exposure=PHOTO_GRADE),
]

BGM_UPLIFTING_ORCHESTRA = "audiojungle-19726992-uplifting-orchestra/Uplifting Orchestra.wav"

PROJECT = ThemeProject(
    theme_id="niigata_kawaguchiko_kitakami_2023",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="日本春櫻・八日紀",
    title_badge="新潟・河口湖・北上展勝地・常陸海濱",
    title_seal="櫻",
    title_accent_rgba=(228, 128, 148, 255),
    title_sub="NIIGATA · MT. FUJI · KITAKAMI SAKURA  |  APR 2023",
    outro_text="SPRING SAKURA IN JAPAN  ·  APR 2023",
    bar_h=0,
    caption_bg_alpha=185,
    intro_dim_alpha=0.42,
    title_fade_out_start=3.80,
    outro_dur_sec=3.60,
    fade_out_sec=3.60,
    color_grade=SAKURA_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.12,"
        "colorbalance=rs=-0.005:gs=0.002:bs=0.015:rh=0.02:bh=0.005"
    ),
    editions={
        "short": EditionSpec(
            name="2023 新潟・河口湖・北上展勝地 賞櫻紀行（4K 60fps 旗艦版）",
            output_stem="niigata-kawaguchiko-kitakami-2023",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_UPLIFTING_ORCHESTRA],
            bgm_mode="single",
            bgm_start=0.0,
            ambient_volume="0.00",
            bgm_fade_out_sec=None,  # 貼合曲目原生 157.0s 鋼琴獨奏自然尾音收束
            youtube=YouTubePublishSpec(
                title="2023 日本春櫻八日紀 4K 60fps｜新潟櫻吹雪・河口湖富士山忠靈塔・北上展勝地鯉魚旗・常陸海濱琉璃唐草",
                description=(
                    "記錄 2023 年 4 月 6–13 日日本春季賞櫻八日旅程（Sony A7 III ＋ DJI 4K 60fps 實拍混剪）。\n"
                    "從東京上野不忍池藍調夜景與午後草莓蛋糕啟程，走進新潟滿地粉色櫻吹雪花毯；\n"
                    "晴空下造訪新倉山淺間公園忠靈塔、本町通日川時計店與河口湖富士山櫻影；\n"
                    "北上岩手北上展勝地，漫步珊瑚橋、燈籠櫻並木隧道、鯉魚旗河畔與紅頂觀光馬車；\n"
                    "再前往茨城國營常陸海濱公園擁抱整片琉璃唐草與鬱金香花海，\n"
                    "最後在東京櫻新町八重櫻街道與上野公園鏡球趣味倒影中留下溫暖春末回憶。"
                ),
                tags=[
                    "日本賞櫻",
                    "新潟賞櫻",
                    "河口湖",
                    "富士山",
                    "忠靈塔",
                    "北上展勝地",
                    "常陸海濱公園",
                    "琉璃唐草",
                    "櫻新町",
                    "八重櫻",
                    "家族旅遊",
                    "4K60fps",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_1_2023春櫻_忠靈塔富士山.jpg",
                recording_date="2023-04-06",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2023春櫻_忠靈塔富士山.jpg",
            src_file=photo_path("04-09", "DSC08324.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  SPRING SAKURA  ·  8 DAYS",
            main_title="日本春櫻・八日紀",
            sub_title="新潟櫻吹雪 × 忠靈塔富士山 × 北上展勝地 × 琉璃唐草",
            en_footer="NIIGATA · KAWAGUCHIKO · KITAKAMI  |  APR 2023",
            accent_rgba=(245, 160, 178, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2023春櫻_北上展勝地.jpg",
            src_file=photo_path("04-10", "DSC01228.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  岩手・北上展勝地  ·  日本賞櫻",
            main_title="櫻並木・春之紀行",
            sub_title="鯉魚旗 × 觀光馬車 × 河口湖富士 × 常陸海濱公園",
            en_footer="KITAKAMI TENSHOCHI  ·  IWATE  |  APR 2023",
            accent_rgba=(250, 195, 150, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
