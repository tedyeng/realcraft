#!/usr/bin/env python3
"""
主題專案檔：2023 阿里山眠月線 4K 健行紀實 · 耶穌光鐵道 × 明隧道大崩壁 × GPX 軌跡動畫
(projects/alishan_mianyue_2023.py)

特色亮點：
  1. 完整敘事弧線：日出晨光 → 姊妹潭倒影 → 森林耶穌光鐵道 → 明隧道大崩壁攀行（核心高潮）
     → 塔山車站暗黑隧道與高架鐵橋 → 石猴遊憩區 → 雲霧歸途 → 沼平車站紅色小火車鳴笛發車 → 4K GPX 軌跡動畫。
  2. 影音交錯設計：穿插 15 張精選 Sony 全幅照片（走原生 cv2.warpAffine 浮點子像素 Ken Burns 運鏡），
     同時兼作呼吸停頓點與同檔防跳剪遮蓋鏡（Cutaway）。
  3. 現場對話完整保留：經實聽核實之 8 段高張力／趣味現場原音（含「眠月線，Go！」「等一下是要走前面那個…崩壁」
     「喔～哇雲海捏！美賣！」「這有點滑，踩穩再走第二步」「這個是空的，好，再踩下一個，好，可以」「哎咻，過關！」
     「他不是不敢走嗎？結果一馬當先欸！」「不要往下看啊…我覺得蠻開心的」「石猴到了！」）搭配人聲強化、
     BGM 平滑閃避與精準對齊繁體中文對話字幕；片尾保留阿里山森林鐵路真實鳴笛與車輪節奏。

執行方式：
  .venv/bin/python gpx_map_outro.py --gpx /Users/tedyeng/Downloads/activity_12048753814.gpx --config projects/alishan_mianyue_2023_gpx.json --output ~/Movies/alishan_mianyue_map_outro.mp4
  .venv/bin/python projects/alishan_mianyue_2023.py --preflight
  .venv/bin/python projects/alishan_mianyue_2023.py --edition short --preview --review
  .venv/bin/python projects/alishan_mianyue_2023.py --edition short --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Videos" / "Life" / "2023" / "09-18_眠月線"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2023" / "阿里山眠月線" / "09-18" / "jpeg"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_alishan_mianyue_2023"


def photo_path(filename: str, fallback: str | None = None) -> str:
    """優先讀取本機快取之精選 Sony JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / filename
    if cached.is_file():
        return str(cached)
    if fallback:
        fb_cached = LOCAL_PHOTO_CACHE / fallback
        if fb_cached.is_file():
            return str(fb_cached)
        return str(PHOTO_DIR / fallback)
    return str(PHOTO_DIR / filename)


# 森林鐵道微電影統一調色：微暖高光與深翠林間暗部，降低霧林過度偏冷
FOREST_GRADE = "eq=contrast=1.05:brightness=0.01:saturation=1.05,colorbalance=rs=0.01:gs=0.005:bs=-0.01"
# Sony 靜態照輕微對齊 DJI 影片反差與色溫，避免切換時明顯跳色
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.03"
# 明隧道與陰暗岩壁微提暗部細節
CLIFF_GRADE = "eq=contrast=1.06:brightness=0.02:saturation=1.06,colorbalance=rs=0.008:gs=0.004:bs=-0.008"
# DJI_0971 強日照崩壁天色微壓亮與降飽和，無縫銜接 Sony 照片 DSC02178 / DSC02169
SUNLIT_CLIFF_GRADE = "eq=contrast=1.08:brightness=-0.03:saturation=0.95,colorbalance=rs=-0.01:gs=0.00:bs=0.015"


def _build_timeline_and_subs():
    """以硬切時間軸動態推算對話字幕起點，避免手動修改鏡頭秒數後發生字幕偏移。"""
    raw_entries = [
        # (clip_dict, list of (text, local_offset_sec, dur_sec))
        # ===== 序幕：阿里山日出金芒（搭配左下 outdoor_hud 戶外數據片頭）=====
        (clip(photo_path("DSC01608.jpg"), 0.0, 6.4, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.02), []),

        # ===== Chapter 1：晨霧入山 · 沼平、姊妹潭與耶穌光鐵道 =====
        (
            clip(
                photo_path("DSC01697.jpg"), 0.0, 3.8, hdr=False, trans="none", zoom=True, mute=True,
                exposure=PHOTO_GRADE,
            ),
            [],
        ),
        (
            clip(
                "DJI_0965.MOV", 36.0, 4.0, hdr=False, trans="none", ambient=0.18,
                exposure=FOREST_GRADE, caption=("沼平・森林鐵道  |  ZHAOPING FOREST RAILWAY", 3.4),
            ),
            [],
        ),
        (clip(photo_path("DSC01737-Enhanced-NR.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.10, exposure=PHOTO_GRADE), []),
        (clip("DJI_0966.MOV", 35.0, 3.8, hdr=False, trans="none", ambient=0.18, exposure=FOREST_GRADE), []),
        (clip(photo_path("DSC01755.jpg"), 0.0, 3.0, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip("DJI_0967.MOV", 0.8, 3.6, hdr=False, trans="none", ambient=0.18, exposure=FOREST_GRADE), []),
        # 耶穌光森林鐵道（以照片作 Cutaway 隔開 DJI_0970 兩段，避免跳剪）
        (clip("DJI_0970.MOV", 0.5, 4.5, hdr=False, trans="none", mute=True, exposure=FOREST_GRADE), []),
        (clip(photo_path("DSC02079-Enhanced-NR.jpg"), 0.0, 4.4, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.15, exposure=PHOTO_GRADE), []),
        (
            clip("DJI_0970.MOV", 10.8, 3.9, hdr=False, trans="none", ambient=3.40, duck_bgm=0.20, exposure=FOREST_GRADE),
            [("眠月線，Go！", 0.35, 3.00)],
        ),
        (clip(photo_path("DSC02121.jpg"), 0.0, 5.0, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.05, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC02139.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.05, exposure=PHOTO_GRADE), []),

        # ===== Chapter 2：明隧道大崩壁 · 雲海峭壁攀行（全片核心高潮）=====
        (
            clip(
                "DJI_0971.MOV", 11.8, 5.4, hdr=False, trans="none", ambient=2.90, duck_bgm=0.20,
                exposure=SUNLIT_CLIFF_GRADE,
            ),
            [("等一下是要走前面那個……", 0.45, 2.75), ("崩壁。", 3.25, 1.80)],
        ),
        # 章節小標移至無對話之全景照 DSC02178，避免 bar_h=0 全滿版下與底部對話字幕同框
        (
            clip(
                photo_path("DSC02178.jpg"), 0.0, 5.4, hdr=False, trans="none", zoom=True, mute=True, pan_y=-0.05,
                exposure=PHOTO_GRADE, caption=("明隧道大崩壁  |  COLLAPSED GALLERY CLIFF", 3.8),
            ),
            [],
        ),
        (
            clip("DJI_0971.MOV", 31.8, 4.6, hdr=False, trans="none", ambient=2.90, duck_bgm=0.20, exposure=SUNLIT_CLIFF_GRADE),
            [("喔～哇，雲海捏！美賣！", 0.40, 3.70)],
        ),
        (clip(photo_path("DSC02169.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        # 從 10.8s 切入避開左側截斷之「告遊客」警示牌
        (clip("DJI_0972.MOV", 10.8, 4.4, hdr=False, trans="none", ambient=0.20, exposure=CLIFF_GRADE), []),
        (
            clip("DJI_0976_001.MOV", 19.3, 7.8, hdr=False, trans="none", ambient=2.90, duck_bgm=0.20, exposure=CLIFF_GRADE),
            [
                ("這有點滑，踩穩再……", 0.30, 2.00),
                ("你反過來走好了", 2.35, 1.65),
                ("踩穩之後再走第二步", 4.10, 2.35),
                ("好。", 6.50, 1.00),
            ],
        ),
        # 以回程迷霧大崩壁作為不同機位／天色之遮蓋鏡頭，隔開 DJI_0976_001 兩段
        (clip("DJI_0987.MOV", 59.0, 4.4, hdr=False, trans="none", ambient=0.20, exposure=CLIFF_GRADE), []),
        # 裁於 247.7s 之前（11.4s），完整保留抓鐵鍊與雙腳踩踏鐵樁特寫，避開後續過近仰角畫面
        (
            clip("DJI_0976_001.MOV", 236.3, 11.4, hdr=False, trans="none", ambient=3.10, duck_bgm=0.18, exposure=CLIFF_GRADE),
            [
                ("然後左手可以抓另外一條鐵鍊", 0.80, 3.60),
                ("踩下來，另外一隻腳踩下來", 4.70, 3.90),
            ],
        ),
        (
            clip("DJI_0976_002.MOV", 23.5, 5.4, hdr=False, trans="none", ambient=3.10, duck_bgm=0.20, exposure=CLIFF_GRADE),
            [("好，走。哎咻，過關！", 0.30, 4.40)],
        ),
        (clip(photo_path("DSC02212.jpg"), 0.0, 3.8, hdr=False, trans="none", zoom=True, mute=True, pan_y=0.05, exposure=PHOTO_GRADE), []),
        (clip(photo_path("DSC02319.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),

        # ===== Chapter 3：塔山車站 · 暗黑隧道與高架鐵橋 =====
        (
            clip(
                photo_path("DSC02360.jpg"), 0.0, 3.6, hdr=False, trans="none", zoom=True, mute=True,
                exposure=PHOTO_GRADE, caption=("塔山車站・隧道與高架鐵橋  |  TASHAN TUNNELS & TRESTLES", 3.4),
            ),
            [],
        ),
        # 使用 AI 左右＋上方擴圖並羽化貼回原始 7 人像素之 16:9 寬幅版（zoom=False 保留頂端 3 位隊友完整留白）
        (clip(photo_path("DSC02386_wide_16x9.jpg", fallback="DSC02386.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=False, mute=True, exposure=PHOTO_GRADE), []),
        (
            clip("DJI_0978.MOV", 1.3, 5.4, hdr=False, trans="none", ambient=3.20, duck_bgm=0.20, exposure=FOREST_GRADE),
            [("他不是不敢走嗎？", 0.25, 1.85), ("對啊。", 2.15, 0.85), ("結果一馬當先欸！", 3.05, 1.95)],
        ),
        # 改取 44.0s 避開 35s 強烈紫色眩光
        (clip("DJI_0979.MOV", 44.0, 4.2, hdr=False, trans="none", ambient=0.18, exposure=FOREST_GRADE), []),
        # 避開 0980 尖銳蟲鳴，改靜音讓配樂流淌
        (clip("DJI_0980.MOV", 43.8, 4.8, hdr=False, trans="none", mute=True, exposure=FOREST_GRADE), []),
        (clip("DJI_0981.MOV", 18.0, 4.2, hdr=False, trans="none", ambient=0.18, exposure=FOREST_GRADE), []),
        (
            clip("DJI_0982.MOV", 3.4, 8.8, hdr=False, trans="none", ambient=3.10, duck_bgm=0.20, exposure=FOREST_GRADE),
            [
                ("不要往下看啊……", 0.40, 2.30),
                ("你會怕嗎？", 3.40, 1.65),
                ("不會啊，我覺得蠻開心的！", 5.10, 3.20),
            ],
        ),
        (clip(photo_path("DSC02644.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        (clip("DJI_0983.MOV", 6.0, 5.8, hdr=False, trans="none", ambient=0.18, exposure=FOREST_GRADE), []),

        # ===== Chapter 4：石猴車站 · 雲霧歸途與阿里山小火車 =====
        (
            clip(
                photo_path("DSC02653.jpg"), 0.0, 5.2, hdr=False, trans="none", zoom=True, mute=True,
                exposure=PHOTO_GRADE, caption=("石猴遊憩區  |  SHIHOU STATION TERMINUS", 3.6),
            ),
            [],
        ),
        (
            clip("DJI_0984.MOV", 18.0, 4.8, hdr=False, trans="none", ambient=3.20, duck_bgm=0.20, exposure=FOREST_GRADE),
            [("石猴到了！", 0.85, 3.10)],
        ),
        (
            clip(
                "DJI_0985.MOV", 2.0, 8.2, hdr=False, trans="none", ambient=0.18,
                exposure=FOREST_GRADE, caption=("雲霧歸途  |  RETURN IN THE MIST", 3.4),
            ),
            [],
        ),
        (clip("DJI_0986.MOV", 12.0, 6.5, hdr=False, trans="none", ambient=0.18, exposure=FOREST_GRADE), []),
        # 裁為 3.8s 停在迷霧明隧道內，避開結尾沙包與雙腳
        (clip("DJI_0987.MOV", 227.0, 3.8, hdr=False, trans="none", ambient=0.18, exposure=CLIFF_GRADE), []),
        # 微調沼平車站與火車總計 -3.0s，平衡片尾延長 3.0s 之 GPX 軌跡停留時間（維持總長 209.5s）
        (
            clip(
                photo_path("DSC02709.jpg"), 0.0, 3.4, hdr=False, trans="none", zoom=True, mute=True,
                exposure=PHOTO_GRADE, caption=("沼平車站  |  ZHAOPING STATION", 3.0),
            ),
            [],
        ),
        (clip(photo_path("DSC02722.jpg"), 0.0, 4.4, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE), []),
        # 阿里山森林鐵路紅色小火車真實鳴笛與發車聲響收尾
        (clip("DJI_0988.MOV", 6.8, 11.2, hdr=False, trans="none", ambient=1.40, duck_bgm=0.35), []),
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

# audiojungle-19766942-emotional-cinematic/Emotional Cinematic 2.wav
# 212.8s (natural_end_sec=211.0s, has_natural_tail=True), poetic_calm, BPM≈88.2, -12.0dB, 未使用過
MIANYUE_BGM = "audiojungle-19766942-emotional-cinematic/Emotional Cinematic 2.wav"

PROJECT = ThemeProject(
    theme_id="alishan_mianyue_2023",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="阿里山眠月線",
    title_sub="ALISHAN MIANYUE LINE  |  LOST FOREST RAILWAY",
    outro_text="ALISHAN MIANYUE LINE, CHIAYI  ·  SEP 2023",
    title_style="outdoor_hud",
    title_badge="ALISHAN HIKING LOG  ·  2023.09.18",
    title_stats=[
        ("DISTANCE", "21.21 KM"),
        ("ELEV GAIN", "+264 M"),
        ("MAX ELEV", "2,368 M"),
    ],
    title_accent_rgba=(245, 178, 64, 255),
    intro_dim_alpha=0.28,
    title_start_sec=0.45,
    title_fade_in_sec=0.75,
    title_fade_out_start=4.10,
    title_fade_out_sec=0.90,
    color_grade="eq=contrast=1.05:saturation=1.06,colorbalance=rs=0.008:gs=0.004:bs=-0.006:rh=0.012:bh=-0.008",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.012:gs=0.008:bs=-0.008:rh=0.02:bh=-0.01",
    bar_h=0,
    caption_bg_alpha=188,
    caption_font_scale=1.75,
    editions={
        "short": EditionSpec(
            name="2023 阿里山眠月線 4K 健行紀實 · 耶穌光鐵道 × 明隧道大崩壁 ＋ GPX 軌跡動畫 (約 3分30秒)",
            output_stem="2023_阿里山_眠月線_健行紀實",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[MIANYUE_BGM],
            bgm_start=0.5,
            ambient_volume="0.16",
            bgm_duck_ratio=0.20,
            audio_ramp_sec=0.60,
            subtitles=DIALOGUE_SUBTITLES,
            custom_outro_video=Path.home() / "Movies" / "alishan_mianyue_map_outro.mp4",
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
            youtube=YouTubePublishSpec(
                title="阿里山眠月線 4K 60fps 健行紀實｜耶穌光森林鐵道 × 明隧道大崩壁攀行 × 高架鐵橋 × 21.2KM GPX 軌跡",
                description=(
                    "記錄 2023 年 9 月 18 日阿里山眠月線 21.21 公里的雲霧鐵道健行全紀錄！\n"
                    "從阿里山日出金芒、姊妹潭倒影、森林耶穌光鐵道出發，一路挑戰最驚險刺激的「明隧道大崩壁」拉鐵鍊踩鐵樁攀行，\n"
                    "走過第 3 號等暗黑隧道與懸空高架鐵橋，抵達終點石猴遊憩區，再於雲霧中返回沼平車站欣賞紅色小火車鳴笛發車。\n"
                    "全片保留真實現場對話互動、統一 16:9 滿版畫面與固定對話字幕，片尾附上完整 4K GPX 軌跡地圖動畫。\n\n"
                    "📊 行程數據（Garmin GPX）\n"
                    "・距離：21.21 KM（沼平車站往返）\n"
                    "・累計爬升：+264 M\n"
                    "・最高海拔：2,368 M\n"
                    "・總耗時：6:19:05（2023.09.18）"
                ),
                tags=[
                    "阿里山眠月線",
                    "眠月線",
                    "阿里山",
                    "眠月線大崩壁",
                    "明隧道大崩壁",
                    "台灣健行",
                    "森林鐵道",
                    "石猴車站",
                    "沼平車站",
                    "GPX軌跡",
                    "4K60fps",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_1_阿里山眠月線_耶穌光鐵道.jpg",
                recording_date="2023-09-18",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_阿里山眠月線_耶穌光鐵道.jpg",
            src_file=photo_path("DSC02079-Enhanced-NR.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  21.21 KM  ·  2,368M",
            main_title="阿里山眠月線",
            sub_title="耶穌光森林鐵道 × 明隧道大崩壁 × 雲海高架鐵橋",
            en_footer="ALISHAN MIANYUE LINE  ·  CHIAYI, TAIWAN  |  SEP 2023",
            accent_rgba=(245, 178, 64, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_阿里山眠月線_明隧道大崩壁.jpg",
            src_file=photo_path("DSC02178.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  失落鐵道全紀錄  ·  含 GPX 軌跡",
            main_title="眠月線大崩壁",
            sub_title="峭壁明隧道 × 拉鐵鍊攀行 × 21.2KM 雲霧鐵道健行",
            en_footer="2.0:1 CINEMATIC  |  ALISHAN FOREST RAILWAY HIKE",
            accent_rgba=(245, 178, 64, 255),
            use_mincho=False,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
