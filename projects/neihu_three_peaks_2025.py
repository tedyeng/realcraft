#!/usr/bin/env python3
"""
主題專案檔：2025 台北內湖三峰週末縱走（白鷺鷥山、康樂山、明舉山）＋ 4K GPX 軌跡地圖動畫
(projects/neihu_three_peaks_2025.py)

特色設計：
  - 片頭採用 `outdoor_hud` 戶外探險數據徽章樣板（內嵌 Garmin GPX 真實數據：6.97 KM / +403 M / 3 SUMMITS），
    底圖選用 100% 無路人之高處展望大景（0023 @14.5s，俯瞰翡翠大湖與台北盆地，左下樹冠天然壓暗利於文字閱讀）。
  - 配樂選用充滿動感又保有戶外山林呼吸感的木吉他輕快鼓點曲 `audiojungle-28299565-acoustic-guitar/V2.wav`
    （BPM≈111、全長 94.0s，84.05s 主片 ＋ 7.50s GPX 片尾 - 0.60s 淡黑轉場 = 90.95s 精準落在自然尾音上）。
  - 節奏依樂句重拍推進：
      0.00– 4.40s  序幕：大湖盆地全景 + outdoor_hud 數據片頭
      4.40–19.80s  Ch1 大湖公園起登 · 錦帶橋與林蔭石階
     19.80–37.85s  Ch2 登頂白鷺鷥山 · 岩壁裂隙與湖光展望
     37.85–63.35s  Ch3 連走康樂山 · 稜線大景與竹林古徑（配樂 -6.3dB 高潮段）
     63.35–84.05s  Ch4 穿越明舉山 · 樹根攀爬與拉繩完登
     83.45–90.95s  片尾：4K 60fps 琥珀金 GPX 軌跡動畫（7.5s，三峰地標清晰標註）

執行方式：
  .venv/bin/python gpx_map_outro.py --gpx /Users/tedyeng/Downloads/activity_20582637236.gpx --config projects/neihu_three_peaks_2025_gpx.json --output ~/Movies/neihu_three_peaks_map_outro.mp4
  .venv/bin/python projects/neihu_three_peaks_2025.py --preflight
  .venv/bin/python projects/neihu_three_peaks_2025.py --edition short --preview --review
  .venv/bin/python projects/neihu_three_peaks_2025.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2025" / "10-04_白鷺鷥山、康樂山、明舉山"),
    )
)

# 樹蔭山徑提亮暗部，維持晴朗週末森林翠綠通透感
FOREST_LIFT = "eq=brightness=0.02:gamma=1.05:saturation=1.05"

SHORT_CLIPS = [
    # ===== 序幕：高處俯瞰大湖與台北盆地全景（0.00–4.40s，搭配左下 outdoor_hud 戶外數據片頭）=====
    clip("DJI_20251004111455_0023_D.MP4", 14.50, 4.40, hdr=False, zoom=True, mute=True),

    # ===== Chapter 1：大湖公園起登 · 錦帶橋與林蔭石階（4.40–19.80s）=====
    clip(
        "DJI_20251004101216_0009_D.MP4",
        12.00,
        2.60,
        hdr=False,
        trans="none",
        mute=True,
        caption=("大湖公園起登 · 錦帶橋  |  DAHU PARK TRAILHEAD", 2.4),
    ),
    # 錦帶橋頂與湖畔微疊入自然風聲／環境音（量測均値 -39.0dB / -33.4dB，以 ambient=2.50 / 1.80 輕襯於配樂下）
    clip("DJI_20251004101216_0009_D.MP4", 43.80, 3.00, hdr=False, trans="none", zoom=True, mute=False, ambient=2.50),
    # 112% 放大靠上裁切（crop_up=True），完全避開畫面下緣摺疊椅雜物
    clip("DJI_20251004101216_0009_D.MP4", 67.00, 2.20, hdr=False, trans="none", base_scale=1.12, crop_up=True, mute=False, ambient=1.80),
    clip("DJI_20251004101858_0011_D.MP4", 12.00, 2.40, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004101858_0011_D.MP4", 34.00, 2.60, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004102608_0013_D.MP4", 23.00, 2.60, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),

    # ===== Chapter 2：登頂白鷺鷥山 · 岩壁裂隙與湖光展望（19.80–37.85s）=====
    # 29.10s 起 0.8x 慢動作延長至 3.80s ＋ 微推鏡，放大靠左上裁切避開右下角手指，清楚呈現「白鷺鷥山 143M」三角點
    clip(
        "DJI_20251004103553_0014_D.MP4",
        29.10,
        3.80,
        hdr=False,
        trans="none",
        zoom=True,
        base_scale=1.25,
        pan_x=-0.85,
        pan_y=-0.75,
        exposure="setpts=1.25*PTS",
        mute=True,
        caption=("白鷺鷥山 143M · 第一座山頭  |  BAILUSISHAN SUMMIT", 3.4),
    ),
    clip("DJI_20251004104139_0015_D.MP4", 45.00, 2.80, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004104139_0015_D.MP4", 56.00, 2.45, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004104139_0015_D.MP4", 67.00, 2.60, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004104413_0016_D.MP4", 16.40, 3.60, hdr=False, trans="none", zoom=True, mute=True),
    # 合併原兩段 1.7s 過渡鏡為單顆穩健林道 2.80s，抵消三角點延長秒數並維持 84.05s 精準對拍
    clip("DJI_20251004104947_0017_D.MP4", 23.00, 2.80, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),

    # ===== Chapter 3：連走康樂山 · 稜線大景與竹林古徑（37.85–63.35s，配樂高潮段）=====
    clip(
        "DJI_20251004110530_0020_D.MP4",
        1.50,
        2.50,
        hdr=False,
        trans="none",
        mute=True,
        exposure=FOREST_LIFT,
        caption=("前往康樂山 · 稜線林道  |  TOWARD KANGLESHAN RIDGE", 2.3),
    ),
    clip("DJI_20251004110530_0020_D.MP4", 34.00, 2.30, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004110754_0021_D.MP4", 23.00, 2.30, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004111233_0022_D.MP4", 12.00, 2.50, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    # 陽光灑落的林間岔路與木牌指標（替換原靜音自拍，維持全片動感一致）
    clip("DJI_20251004110754_0021_D.MP4", 55.80, 2.60, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    # 原素材無康樂山基石特寫，於俯瞰大湖公園與市區展望大景明確標註「康樂山 121M」地標
    clip(
        "DJI_20251004111801_0024_D.MP4",
        14.50,
        3.80,
        hdr=False,
        trans="none",
        zoom=True,
        mute=True,
        caption=("康樂山 121M · 俯瞰大湖公園與市區展望  |  KANGLESHAN SUMMIT", 3.4),
    ),
    # 竹林段微疊入林間風聲／鳥鳴環境音（量測均值 -50.6dB / -45.9dB，適度提振至配樂下方柔和襯托）
    clip("DJI_20251004112836_0025_D.MP4", 23.00, 2.30, hdr=False, trans="none", mute=False, ambient=4.50, exposure=FOREST_LIFT),
    clip("DJI_20251004112836_0025_D.MP4", 34.00, 2.20, hdr=False, trans="none", mute=False, ambient=3.50, exposure=FOREST_LIFT),
    clip("DJI_20251004113335_0026_D.MP4", 45.00, 2.20, hdr=False, trans="none", mute=True),
    clip("DJI_20251004113335_0026_D.MP4", 56.80, 2.80, hdr=False, trans="none", mute=True),

    # ===== Chapter 4：穿越明舉山 · 樹根攀爬與拉繩完登（63.35–84.05s）=====
    clip("DJI_20251004114204_0027_D.MP4", 2.00, 2.00, hdr=False, trans="none", mute=True),
    # 小標移至真正進入泥土樹根陡坡時再出現，與畫面完全呼應
    clip(
        "DJI_20251004114204_0027_D.MP4",
        37.00,
        2.30,
        hdr=False,
        trans="none",
        mute=True,
        exposure=FOREST_LIFT,
        caption=("明舉山 101M · 樹根與稜線挑戰  |  MINGJUSHAN TRAVERSE", 2.1),
    ),
    clip("DJI_20251004114204_0027_D.MP4", 109.00, 2.30, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004114204_0027_D.MP4", 163.00, 2.40, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004115046_0028_D.MP4", 1.50, 2.30, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    clip("DJI_20251004115046_0028_D.MP4", 34.00, 2.30, hdr=False, trans="none", mute=True, exposure=FOREST_LIFT),
    # 9.20–12.30s：放大 122% 並往右上偏移避開左下拍攝者影子，略提暗部讓「明舉山」三角點標牌清晰俐落
    clip(
        "DJI_20251004115337_0029_D.MP4",
        9.20,
        3.10,
        hdr=False,
        trans="none",
        zoom=True,
        base_scale=1.22,
        pan_x=0.55,
        pan_y=-0.55,
        mute=True,
        exposure="eq=gamma=1.06:brightness=0.01",
    ),
    # 晴朗藍天與翠綠樹冠收尾，穩定明亮地銜接 fadeblack 進入 7.5s 4K GPX 軌跡地圖動畫
    clip("DJI_20251004115500_0030_D.MP4", 108.50, 4.00, hdr=False, trans="none", zoom=True, mute=True, exposure=FOREST_LIFT),
]

NEIHU_THREE_PEAKS_BGM = "audiojungle-28299565-acoustic-guitar/V2.wav"

PROJECT = ThemeProject(
    theme_id="neihu_three_peaks_2025",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="內湖三峰週末縱走",
    title_sub="BAILUSISHAN  ·  KANGLESHAN  ·  MINGJUSHAN",
    outro_text="NEIHU THREE PEAKS HIKE, TAIPEI  ·  OCT 2025",
    title_style="outdoor_hud",
    title_badge="TAIPEI WEEKEND HIKE  ·  2025.10.04",
    title_stats=[
        ("DISTANCE", "6.97 KM"),
        ("ELEV GAIN", "+403 M"),
        ("PEAKS", "3 SUMMITS"),
    ],
    title_accent_rgba=(248, 184, 62, 255),
    intro_dim_alpha=0.14,
    fade_in_sec=0.55,
    title_start_sec=0.35,
    title_fade_in_sec=0.60,
    title_fade_out_start=3.40,
    title_fade_out_sec=0.70,
    color_grade="eq=contrast=1.07:saturation=1.10,colorbalance=rs=0.006:gs=0.005:bs=-0.006:rh=0.015:bh=-0.01",
    thumb_color_grade="eq=contrast=1.10:saturation=1.16,colorbalance=rs=0.01:gs=0.008:bs=-0.01:rh=0.02:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.60,
    editions={
        "short": EditionSpec(
            name="2025 台北內湖三峰週末縱走（白鷺鷥山、康樂山、明舉山）＋ 4K GPX 軌跡地圖 (91秒)",
            output_stem="2025_台北內湖_白鷺鷥康樂明舉山_週末健行",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[NEIHU_THREE_PEAKS_BGM],
            bgm_start=0.0,
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.45,
            bgm_fade_out_sec=2.8,
            bgm_fade_out_curve="qsin",
            custom_outro_video=Path.home() / "Movies" / "neihu_three_peaks_map_outro.mp4",
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2025_台北內湖_白鷺鷥康樂明舉山_週末健行.jpg",
            src_file="DJI_20251004111455_0023_D.MP4",
            timestamp=17.5,
            hdr=False,
            badge="4K 60P  ·  6.97 KM  ·  +403M THREE PEAKS",
            main_title="內湖三峰週末縱走",
            sub_title="白鷺鷥山 × 康樂山 × 明舉山｜大湖公園直上稜線",
            en_footer="BAILUSISHAN · KANGLESHAN · MINGJUSHAN  |  OCT 2025",
            accent_rgba=(248, 184, 62, 255),
            use_mincho=False,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
