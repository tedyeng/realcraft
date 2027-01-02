#!/usr/bin/env python3
"""
主題專案檔：2023 陽明山風櫃嘴・擎天崗賞芒 4K 健行紀實 · 秋芒山海 × 頂山柳杉林 × 大草原水牛 × GPX 軌跡動畫
(projects/fengguizui_qingtiangang_2023.py)

特色亮點：
  1. 完整健行敘事弧線：風櫃嘴啟程（遠眺基隆嶼與金白芒海）→ 芒草迷宮趣味互動
     → 頂山柳杉林仰望星芒與林間小憩 → 石梯嶺避牛樁與山巒雲海 → 擎天崗大草原水牛與陽光歸途
     → 4K GPX 軌跡地圖動畫（風櫃嘴 → 頂山 → 石梯嶺 → 擎天崗 → 冷水坑，8.71 KM）。
  2. 影音交錯設計：穿插 19 張精選 Sony 全幅照片（含 `_gf` 與編輯潔淨版）與 3 張橫式 iPhone HEIC 合照
     （統一轉檔至本機快取目錄並走原生 cv2.warpAffine 浮點子像素 Ken Burns 運鏡），兼作呼吸停頓點與防跳剪遮蓋鏡。
  3. 輕鬆活潑原創配樂：選用全專案從未使用過之 `Upbeat Corporate Motivational Inspiring.mp3`
     （全長 140.8s、自然尾音 137.5s、BPM≈130.4），02:00 起鼓組退場轉清亮鋼琴獨奏，精準貼合 GPX 片尾自然收束。
  4. 趣味互動原音保留：精準保留 `DJI_0994.MOV` 「舉手！就跟日本小學生過馬路一樣！／左邊啦！」現場笑點，
     搭配人聲強化、BGM 平滑閃避與固定基準線繁體中文對話字幕。

執行方式：
  .venv/bin/python gpx_map_outro.py --gpx /Users/tedyeng/Downloads/activity_12589447442.gpx --config projects/fengguizui_qingtiangang_2023_gpx.json --output ~/Movies/fengguizui_qingtiangang_map_outro.mp4
  .venv/bin/python projects/fengguizui_qingtiangang_2023.py --preflight
  .venv/bin/python projects/fengguizui_qingtiangang_2023.py --edition short --preview --review
  .venv/bin/python projects/fengguizui_qingtiangang_2023.py --edition short --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Videos" / "Life" / "2023" / "11-04_風櫃嘴、擎天崗賞芒"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2023" / "11-04_風櫃嘴、擎天崗賞芒" / "jpeg"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_fengguizui_qingtiangang_2023"


def photo_path(filename: str, fallback: str | None = None) -> str:
    """優先讀取本機快取之精選 JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / filename
    if cached.is_file():
        return str(cached)
    if fallback:
        fb_cached = LOCAL_PHOTO_CACHE / fallback
        if fb_cached.is_file():
            return str(fb_cached)
        return str(PHOTO_DIR / fallback)
    return str(PHOTO_DIR / filename)


# 秋陽微暖、藍天通透、芒草金白立體
AUTUMN_GRADE = (
    "eq=contrast=1.05:brightness=0.01:saturation=1.06,"
    "colorbalance=rs=0.012:gs=0.005:bs=-0.012:rh=0.015:bh=-0.01"
)
# 靜態照輕微對齊 DJI 影片反差與飽和度，避免切換跳色
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.04"


def _build_timeline_and_subs():
    """以硬切時間軸動態推算對話字幕起點，避免手動修改鏡頭秒數後發生字幕偏移。"""
    raw_entries = [
        # (clip_dict, list of (text, local_offset_sec, dur_sec))
        # ===== 序幕：風櫃嘴金芒遠眺基隆嶼（搭配左下 outdoor_hud 戶外數據片頭）=====
        (
            clip(photo_path("DSC06004.jpg"), 0.0, 5.8, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.02),
            [],
        ),

        # ===== Chapter 1：風櫃嘴啟程 · 秋芒山海 =====
        (
            clip(
                "DJI_0992.MOV", 18.0, 4.2, hdr=False, trans="none", mute=True,
                exposure=AUTUMN_GRADE, caption=("風櫃嘴登山口 · 秋芒啟程  |  FENGGUIZUI TRAILHEAD", 3.4),
            ),
            [],
        ),
        (clip(photo_path("DSC06017_gf.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True, pan_y=-0.03, exposure=PHOTO_GRADE), []),
        (clip("DJI_0992.MOV", 36.2, 4.0, hdr=False, trans="none", mute=True, exposure=AUTUMN_GRADE), []),
        (clip(photo_path("DSC06073_edit.jpg", fallback="DSC06073-編輯.jpg"), 0.0, 3.0, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip("DJI_0993.MOV", 26.0, 4.3, hdr=False, trans="none", mute=True, exposure=AUTUMN_GRADE), []),
        (clip(photo_path("DSC06098.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC06115.jpg"), 0.0, 3.0, hdr=False, trans="none", zoom=True, mute=True, pan_y=-0.03, exposure=PHOTO_GRADE), []),
        (clip("DJI_0993.MOV", 65.5, 4.0, hdr=False, trans="none", mute=True, exposure=AUTUMN_GRADE), []),

        # ===== Chapter 2：芒草迷宮 · 舉手過馬路趣味互動 =====
        (
            clip(
                photo_path("DSC06134.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True,
                exposure=PHOTO_GRADE, caption=("芒草迷宮  |  INTO THE SILVERGRASS SEA", 2.5),
            ),
            [],
        ),
        (clip(photo_path("DSC06222.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        # 核心趣味互動原音：「舉手！就跟日本小學生過馬路一樣！」「左邊還是右邊？左邊啦！」
        (
            clip("DJI_0994.MOV", 8.5, 8.5, hdr=False, trans="none", ambient=3.20, duck_bgm=0.20, exposure=AUTUMN_GRADE),
            [
                ("舉手！就跟日本小學生過馬路一樣", 0.65, 3.55),
                ("左邊還是右邊？", 4.25, 0.95),
                ("左邊啦！", 5.25, 1.45),
            ],
        ),
        (clip(photo_path("IMG_5977.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, mute=True, pan_y=-0.05, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC06311.jpg"), 0.0, 3.0, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),

        # ===== Chapter 3：頂山柳杉林 · 仰望森海與林間小憩 =====
        (clip("DJI_0995.MOV", 9.0, 5.2, hdr=False, trans="none", mute=True, exposure=AUTUMN_GRADE), []),
        (
            clip(
                photo_path("DSC06340.jpg"), 0.0, 4.0, hdr=False, trans="none", zoom=True, mute=True,
                exposure=PHOTO_GRADE, caption=("頂山・柳杉林  |  DINGSHAN CEDAR FOREST", 3.4),
            ),
            [],
        ),
        (clip(photo_path("IMG_7888.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.02, exposure=PHOTO_GRADE), []),

        # ===== Chapter 4：石梯嶺 · 避牛樁、大草原與山巒雲海 =====
        (
            clip(
                photo_path("DSC06491.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, mute=True, pan_y=-0.03,
                exposure=PHOTO_GRADE, caption=("石梯嶺・避牛樁與大草原  |  SHITILING GRASSLAND", 3.1),
            ),
            [],
        ),
        # DJI_0996 全數設 mute=True，避開前段私人職場閒聊與牛糞討論
        (clip("DJI_0996.MOV", 0.5, 5.8, hdr=False, trans="none", mute=True, exposure=AUTUMN_GRADE), []),
        (clip(photo_path("DSC06500.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip("DJI_0996.MOV", 14.5, 5.2, hdr=False, trans="none", mute=True, exposure=AUTUMN_GRADE), []),
        (clip(photo_path("IMG_5981.jpg"), 0.0, 3.6, hdr=False, trans="none", zoom=True, mute=True, pan_y=-0.03, exposure=PHOTO_GRADE), []),
        (clip("DJI_0996.MOV", 25.5, 5.4, hdr=False, trans="none", mute=True, exposure=AUTUMN_GRADE), []),
        (clip(photo_path("DSC06581_gf.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC06629.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC06706.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True, pan_y=-0.03, exposure=PHOTO_GRADE), []),
        (clip("DJI_0996.MOV", 68.0, 4.8, hdr=False, trans="none", mute=True, exposure=AUTUMN_GRADE), []),

        # ===== Chapter 5：擎天崗大草原 · 野化水牛與陽光歸途 =====
        (
            clip(
                photo_path("DSC06732.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, mute=True,
                exposure=PHOTO_GRADE, caption=("擎天崗大草原  |  QINGTIANGANG GRASSLAND", 3.0),
            ),
            [],
        ),
        (clip(photo_path("DSC06750.jpg"), 0.0, 3.0, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC06762.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC06769.jpg"), 0.0, 3.0, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.90, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC06792.jpg"), 0.0, 5.3, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
    ]

    clips_out = []
    subs_out = []
    cursor = 0.0
    for c_item, local_subs in raw_entries:
        clips_out.append(c_item)
        for text, off, dur in local_subs:
            subs_out.append((text, round(cursor + off, 2), round(dur, 2)))
        cursor += float(c_item["dur"])
    return clips_out, subs_out


SHORT_CLIPS, DIALOGUE_SUBTITLES = _build_timeline_and_subs()

# audiojungle-40037397-upbeat-corporate-motivational-inspiring/Upbeat Corporate Motivational Inspiring.mp3
# 全長 140.8s (natural_end_sec=137.5s, has_natural_tail=True), acoustic_folk, BPM≈130.4, surge=+0.2dB, 未使用過
HIKE_BGM = (
    "audiojungle-40037397-upbeat-corporate-motivational-inspiring/"
    "Upbeat Corporate Motivational Inspiring.mp3"
)

PROJECT = ThemeProject(
    theme_id="fengguizui_qingtiangang_2023",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="風櫃嘴・擎天崗賞芒",
    title_sub="YANGMINGSHAN AUTUMN SILVERGRASS HIKE",
    outro_text="YANGMINGSHAN NATIONAL PARK, TAIPEI  ·  NOV 2023",
    title_style="outdoor_hud",
    title_badge="YANGMINGSHAN HIKE  ·  2023.11.04",
    title_stats=[
        ("DISTANCE", "8.71 KM"),
        ("ELEV GAIN", "+425 M"),
        ("MAX ELEV", "874 M"),
    ],
    title_accent_rgba=(210, 146, 36, 255),
    intro_dim_alpha=0.28,
    title_start_sec=0.45,
    title_fade_in_sec=0.75,
    title_fade_out_start=3.90,
    title_fade_out_sec=0.80,
    color_grade=AUTUMN_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.12,"
        "colorbalance=rs=0.015:gs=0.008:bs=-0.012:rh=0.02:bh=-0.012"
    ),
    bar_h=0,
    caption_bg_alpha=188,
    caption_font_scale=1.70,
    editions={
        "short": EditionSpec(
            name="2023 陽明山風櫃嘴・擎天崗賞芒 4K 健行紀實 · 秋芒山海 × 頂山柳杉林 × 大草原水牛 ＋ GPX 軌跡 (約 2分17秒)",
            output_stem="2023_陽明山_風櫃嘴擎天崗賞芒_健行紀實",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[HIKE_BGM],
            bgm_start=0.0,
            ambient_volume="0.00",
            bgm_duck_ratio=0.20,
            audio_ramp_sec=0.60,
            subtitles=DIALOGUE_SUBTITLES,
            custom_outro_video=Path.home() / "Movies" / "fengguizui_qingtiangang_map_outro.mp4",
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
            youtube=YouTubePublishSpec(
                title="陽明山風櫃嘴→擎天崗賞芒 4K 60fps 健行紀實｜秋芒山海 × 頂山柳杉林 × 大草原水牛 × 8.7KM GPX 軌跡",
                description=(
                    "記錄 2023 年 11 月 4 日陽明山東西大縱走經典段：從風櫃嘴登山口一路走到擎天崗與冷水坑！\n"
                    "沿途遠眺基隆嶼海景與滿山金白秋芒、穿過比人高的芒草迷宮、在頂山柳杉林仰望陽光星芒，\n"
                    "跨越石梯嶺避牛樁與遼闊草原，最後抵達擎天崗遇見悠閒吃草的野化水牛與藍天木柵步道。\n"
                    "片尾附上 Garmin 實錄 4K GPX 軌跡地圖動畫，搭配輕鬆活潑配樂與現場趣味對話原音。\n\n"
                    "📊 行程數據（Garmin GPX）\n"
                    "・距離：8.71 KM（風櫃嘴 → 頂山 → 石梯嶺 → 擎天崗 → 冷水坑）\n"
                    "・累計爬升：+425 M\n"
                    "・最高海拔：874 M\n"
                    "・總耗時：3:59:13（2023.11.04）"
                ),
                tags=[
                    "風櫃嘴",
                    "擎天崗",
                    "頂山石梯嶺步道",
                    "陽明山賞芒",
                    "陽明山健行",
                    "台灣健行",
                    "芒草季",
                    "水牛",
                    "冷水坑",
                    "GPX軌跡",
                    "4K60fps",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_1_風櫃嘴擎天崗_秋芒山海.jpg",
                recording_date="2023-11-04",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_風櫃嘴擎天崗_秋芒山海.jpg",
            src_file=photo_path("DSC06500.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  8.71 KM  ·  874M",
            main_title="風櫃嘴・擎天崗",
            sub_title="陽明山秋芒健行 × 頂山柳杉林 × 大草原水牛",
            en_footer="YANGMINGSHAN SILVERGRASS HIKE  ·  TAIPEI  |  NOV 2023",
            accent_rgba=(245, 190, 72, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_風櫃嘴擎天崗_大草原水牛.jpg",
            src_file=photo_path("DSC06732.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  陽明山賞芒全紀錄  ·  含 GPX 軌跡",
            main_title="擎天崗大草原",
            sub_title="風櫃嘴 → 石梯嶺 → 冷水坑  8.7KM 芒海縱走",
            en_footer="YANGMINGSHAN NATIONAL PARK  |  AUTUMN HIKE",
            accent_rgba=(245, 190, 72, 255),
            use_mincho=False,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
