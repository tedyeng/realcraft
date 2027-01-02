#!/usr/bin/env python3
"""
主題專案檔：2024 陽明山七星山追雪奇遇記（苗圃 → 東峰 → 主峰 → 冷水坑）＋ 6 張 Sony 全幅高光照片 ＋ 4K GPX 軌跡地圖
(projects/qixingshan_snow_2024.py)

特色設計：
  - 片頭採用 `outdoor_hud` 戶外探險數據徽章樣板（內嵌 Garmin GPX 真實數據：5.73 KM / +709 M / 1,120 M），
    底圖選用最具戲劇張力的對稱積雪石階天梯（DJI_0111 @16.0s，左側暗色雪坡利於白字閱讀）。
  - 配樂選用未使用過之史詩電影預告配樂 `audiojungle-18501606-inspiring-cinematic-trailer/Benzosonix - Epic Inspiration main short.wav`
    （全長 85.1s、自然尾音 81.0s、BPM≈111）：0–15s 低鳴懸疑走入迷霧 → 20–38s 驚喜漸強 →
    40–70s 管弦爆發登上雙峰與主峰 → 75–81s 延長和弦自然收束於雪藍 GPX 地圖片尾。
  - v4 穿插 6 張 Sony 全幅橫式精選照片（由 `tmp/photo_clips_qixingshan_snow_2024/` 預先以次像素平滑運鏡輸出原生 4K 60fps），
    完整補齊影片原本缺少的雙峰登頂敘事：
      - DSC05829.jpg：七星公園迷霧雪亭
      - DSC05889.jpg：雪覆金棕芒草微距特寫
      - DSC05911.jpg：七星山東峰 1,107m 木柱
      - DSC05918.jpg：結滿霧淞冰晶的「七星山主峰 0.15km」路標
      - DSC05951.jpg：踏雪逼近主峰木柱與衛星控制點
      - DSC05984.jpg：登頂七星山主峰 1,120m 主峰木柱＋一等衛星控制點（完整未裁切 3:2 柔霧延伸）
  - 保留兩段經雙重核實之核心拍攝者原音＋獨立增益＋深度閃避配樂（`bgm_duck_ratio=0.14`, `audio_ramp_sec=0.65`）：
      1. DJI_0109 @ 6.5–13.5s（7.0s, ambient=3.60, 字幕 00:07.80–00:10.00）：「哇，七星公園就已經下雪了！」
      2. DJI_0113 @16.3–23.7s（7.4s, ambient=3.20, 字幕 00:54.30–00:57.00）：「哎呀，還要鑽狗洞，啊 shoot！」

執行方式：
  .venv/bin/python projects/qixingshan_snow_2024.py --preflight
  .venv/bin/python projects/qixingshan_snow_2024.py --edition short --preview --review
  .venv/bin/python projects/qixingshan_snow_2024.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SOURCE = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "01-23_七星山賞雪"),
    )
)

PHOTO_CLIP_DIR = Path(__file__).resolve().parent.parent / "tmp" / "photo_clips_qixingshan_snow_2024"


def photo_kb(stem: str, dur: float, **kwargs):
    return clip(str(PHOTO_CLIP_DIR / f"{stem}_kb.mov"), 0.0, dur, hdr=False, trans="none", mute=True, **kwargs)


# 清透冷冬雪景調色：保持雪面潔白層次不過曝，暗部略帶冰藍清冽感
WINTER_SNOW_GRADE = (
    "eq=contrast=1.05:brightness=0.00:saturation=1.06,"
    "colorbalance=rs=-0.015:gs=0.00:bs=0.025:rh=-0.005:bh=0.012"
)

SHORT_CLIPS = [
    # ===== 序幕：積雪石階天梯直入雲霧（0.00–4.50s，搭配左下 outdoor_hud 戶外數據片頭）=====
    clip("DJI_0111.MOV", 16.00, 4.50, hdr=False, zoom=True, mute=True),

    # ===== Chapter 1：林間驚喜 · 七星公園初見白雪（4.50–21.50s）=====
    # 7.0s 完整鋪陳：走出樹林 → 00:07.80「哇，七星公園就已經下雪了」→ 視野打開餘韻
    clip(
        "DJI_0109.MOV",
        6.50,
        7.00,
        hdr=False,
        trans="none",
        mute=False,
        ambient=3.60,
        duck_bgm=True,
    ),
    # 銜接環境音橋接（ambient=0.45, duck_bgm=False），讓風聲與踩雪聲自然延伸進遠景
    clip(
        "DJI_0109.MOV",
        25.00,
        3.20,
        hdr=False,
        trans="none",
        zoom=True,
        mute=False,
        ambient=0.45,
        duck_bgm=False,
        caption=("七星公園 · 走入銀白世界  |  QIXING PARK IN SNOW", 3.0),
    ),
    clip("DJI_0109.MOV", 39.00, 2.60, hdr=False, trans="none", mute=True),
    # 📷 Sony 全幅靜照：迷霧雪覆七星公園涼亭（水墨感構圖，替代重複涼亭影片段）
    photo_kb("DSC05829", 4.20),

    # ===== Chapter 2：拾級而上 · 雪線一路攀升（21.50–33.80s）=====
    # 精剪 1.8s 積雪指標牌（裁除 2.6s 後的快速甩鏡與竹葉暗影）
    clip(
        "DJI_0110.MOV",
        0.80,
        1.80,
        hdr=False,
        trans="none",
        mute=True,
        caption=("雪覆石階 · 向主峰推進  |  ASCENDING INTO THE CLOUDS", 2.6),
    ),
    clip("DJI_0110.MOV", 6.00, 3.20, hdr=False, trans="none", mute=True),
    clip("DJI_0110.MOV", 16.00, 2.30, hdr=False, trans="none", mute=True),
    clip("DJI_0110.MOV", 30.00, 2.60, hdr=False, trans="none", zoom=True, mute=True),
    clip("DJI_0111.MOV", 7.20, 2.40, hdr=False, trans="none", mute=True),

    # ===== Chapter 3：雲端稜線 · 攻上七星山東峰（33.80–49.80s，配樂史詩高潮段）=====
    clip(
        "DJI_0111.MOV",
        39.50,
        2.60,
        hdr=False,
        trans="none",
        mute=True,
        caption=("雲端稜線 · 濃霧白化視野  |  WHITEOUT RIDGE CLIMB", 2.5),
    ),
    # 📷 Sony 全幅靜照：雪覆金棕芒草微距特寫（銳利無晃動，打破石階連切）
    photo_kb("DSC05889", 2.80),
    # 回望蜿蜒白雪石階沒入雲霧，強烈呈現爬升高度與壯闊感
    clip("DJI_0111.MOV", 80.50, 3.40, hdr=False, trans="none", zoom=True, mute=True),
    # 稜線險峻折返雪階懸浮於雲霧之中
    clip("DJI_0112.MOV", 26.50, 3.40, hdr=False, trans="none", mute=True),
    # 📷 Sony 全幅靜照：七星山東峰 1,107m 木柱與覆雪展望牌
    photo_kb(
        "DSC05911",
        3.80,
        caption=("七星山東峰 1,107M  |  MT. QIXING EAST PEAK", 3.2),
    ),

    # ===== Chapter 4：箭竹雪隧道 · 登頂七星山主峰（49.80–74.10s，全數避開 61.0s 後水滴）=====
    # 前段環境音橋接（ambient=0.45, duck_bgm=False），自然鋪入風雪與踩雪聲
    clip(
        "DJI_0113.MOV",
        7.00,
        2.40,
        hdr=False,
        trans="none",
        mute=False,
        ambient=0.45,
        duck_bgm=False,
        caption=("箭竹雪隧道 · 登頂最後衝刺  |  SNOW BAMBOO TUNNEL", 2.3),
    ),
    # 7.4s 完整鋪陳：箭竹擋路準備低頭 → 00:54.30「哎呀，還要鑽狗洞，啊 shoot」→ 結冰石階餘韻
    clip(
        "DJI_0113.MOV",
        16.30,
        7.40,
        hdr=False,
        trans="none",
        mute=False,
        ambient=3.20,
        duck_bgm=True,
    ),
    # 後段環境音橋接（ambient=0.45, duck_bgm=False），保留真實呼吸與風雪餘韻
    clip(
        "DJI_0113.MOV",
        33.50,
        2.30,
        hdr=False,
        trans="none",
        mute=False,
        ambient=0.45,
        duck_bgm=False,
    ),
    # 📷 Sony 全幅靜照：結滿霧淞冰晶的「七星山主峰 0.15km／小油坑 1.75km」路標
    photo_kb("DSC05918", 3.20),
    # 📷 Sony 全幅靜照：低角度踏雪仰望迷霧中的主峰木柱與衛星控制點
    photo_kb("DSC05951", 3.20),
    # 📷 壓軸登頂：七星山主峰 1,120m 木柱＋一等衛星控制點（完整未裁切 3:2 柔霧延伸，5.8s 震撼收尾）
    photo_kb(
        "DSC05984",
        5.80,
        caption=("登頂七星山主峰 1,120M · 一等衛星控制點  |  QIXINGSHAN MAIN PEAK", 4.6),
    ),
]

QIXINGSHAN_BGM = (
    "audiojungle-18501606-inspiring-cinematic-trailer/"
    "Benzosonix - Epic Inspiration main short.wav"
)

PROJECT = ThemeProject(
    theme_id="qixingshan_snow_2024",
    source_dir=DEFAULT_SOURCE,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="七星山追雪奇遇",
    title_sub="QIXINGSHAN WINTER SNOW HIKE  ·  YANGMINGSHAN",
    outro_text="QIXINGSHAN SNOW HIKE, TAIPEI  ·  JAN 23, 2024",
    title_style="outdoor_hud",
    title_badge="YANGMINGSHAN SNOW HIKE  ·  2024.01.23",
    title_stats=[
        ("DISTANCE", "5.73 KM"),
        ("ELEV GAIN", "+709 M"),
        ("SUMMIT", "1,120 M"),
    ],
    title_accent_rgba=(120, 198, 255, 255),
    intro_dim_alpha=0.28,
    fade_in_sec=0.55,
    title_start_sec=0.35,
    title_fade_in_sec=0.60,
    title_fade_out_start=3.45,
    title_fade_out_sec=0.70,
    color_grade=WINTER_SNOW_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.10,"
        "colorbalance=rs=-0.015:gs=0.00:bs=0.03:rh=-0.005:bh=0.015"
    ),
    bar_h=120,
    caption_font_scale=1.60,
    editions={
        "short": EditionSpec(
            name="2024 陽明山七星山追雪奇遇記 ＋ 4K GPX 軌跡地圖 (81秒)",
            output_stem="2024_陽明山七星山_追雪奇遇記",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[QIXINGSHAN_BGM],
            bgm_start=0.0,
            ambient_volume="0.00",
            bgm_duck_ratio=0.14,
            audio_ramp_sec=0.65,
            bgm_fade_out_sec=2.6,
            bgm_fade_out_curve="qsin",
            subtitles=[
                ("「哇，七星公園就已經下雪了！」", 7.80, 2.20),
                ("「哎呀，還要鑽狗洞，啊 shoot！」", 54.30, 2.70),
            ],
            custom_outro_video=Path.home() / "Movies" / "qixingshan_snow_2024_map_outro.mp4",
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2024_陽明山七星山_追雪奇遇記.jpg",
            src_file=str(PHOTO_CLIP_DIR / "DSC05984_thumb_bg.mov"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  5.73 KM  ·  1,120M SNOW SUMMIT",
            main_title="七星山追雪奇遇",
            sub_title="台北之巔賞雪｜主東峰完登",
            en_footer="QIXINGSHAN SNOW HIKE  ·  2024.01.23",
            accent_rgba=(140, 212, 255, 255),
            use_mincho=False,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
