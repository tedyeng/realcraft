#!/usr/bin/env python3
"""
主題專案檔：2024 東京・小石川後樂園｜江戶大名庭園的深秋楓影 (projects/koishikawa_korakuen_2024.py)
拍攝日期：2024-12-03（東京都文京區・小石川後樂園）

色域鐵律：
  - 所有 iPhone .MOV 影片（IMG_2565/2583/2587/2590.MOV）均為 BT.2020 HLG HDR → hdr=True
  - 所有 Sony A7C II 33MP JPEG 靜態照片均為 SDR → hdr=False

排除素材：
  - IMG_2505.MOV（迴轉壽司午餐，留給 #17 美食 Reel）
  - IMG_2585.MOV（與 IMG_2583.MOV 構圖重複）
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-03"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "東京賞銀杏" / "12-03" / "jpeg"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_koishikawa_korakuen_2024"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def photo_path(filename: str) -> str:
    """優先讀取本機已快取之 33MP Sony JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / filename
    if cached.is_file():
        return str(cached)
    return str(PHOTO_DIR / filename)


PHOTO_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.06"
HDR_GARDEN_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.05"

# ==============================================================================
# 主片：13 段精選分鏡（淨主片 56.00s + 3.20s 片尾落款 = 59.20s，對齊配樂自然尾音 60.0s）
# ==============================================================================
MAIN_CLIPS = [
    # 序幕：大泉水與紅葉鏡池（直式印章主標壓於池影之上）
    clip(photo_path("DSC08161.jpg"), 0.0, 4.8, hdr=False, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("DSC08093.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE,
         caption=("大泉水・冬日雪吊松影  |  DAISENSUI POND & YUKITSURI", 3.2)),
    clip("IMG_2565.MOV", 23.0, 5.75, hdr=True, trans="fade", trans_dur=0.45, mute=True, exposure=HDR_GARDEN_GRADE),
    # 硬切接逆光楓紅，避免人物與步道疊影在楓枝上
    clip(photo_path("DSC08104.jpg"), 0.0, 3.6, hdr=False, trans="none", zoom=True, exposure=PHOTO_GRADE),

    # 蓬萊島畔・楓紅鏡影與錦鯉（移除與開場重複的 IMG_2583，增加景別層次）
    clip(photo_path("DSC08149.jpg"), 0.0, 4.0, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=True, exposure=PHOTO_GRADE,
         caption=("蓬萊島畔・楓紅鏡影  |  AUTUMN REFLECTIONS", 3.2)),
    # 硬切接錦鯉游水，避免紅葉特寫疊影在錦鯉上
    clip("IMG_2587.MOV", 1.8, 4.8, hdr=True, trans="none", mute=True, exposure=HDR_GARDEN_GRADE),

    # 涵德亭畔・石燈籠、通天橋與踏石秋溪
    clip(photo_path("DSC08268.jpg"), 0.0, 3.8, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=True, exposure=PHOTO_GRADE,
         caption=("涵德亭畔・石燈籠與通天橋  |  KANTOKUTEI & TSUTENKYO", 3.4)),
    clip(photo_path("DSC08276.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("DSC08281.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE,
         caption=("大堰川・踏石秋溪  |  STEPPING STONES STREAM", 3.2)),

    # 江戶格窗・搖曳紅葉倒影與晴空收尾（精簡結尾仰拍至 3.8s）
    clip(photo_path("DSC08245.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE),
    clip("IMG_2590.MOV", 1.2, 6.6, hdr=True, trans="fade", trans_dur=0.50, mute=True, exposure=HDR_GARDEN_GRADE,
         caption=("江戶格窗・搖曳紅葉倒影  |  CRIMSON SHADOWS ON SHOJI", 3.6)),
    clip(photo_path("DSC08315.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.60, zoom=True, exposure=PHOTO_GRADE),
]

BGM_MAIN = "audiojungle-27233304-emotional-elegant-inspiring-music/Emotional Elegant Piano and Strings (Short version).wav"

PROJECT = ThemeProject(
    theme_id="koishikawa_korakuen_2024",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="小石川後樂園",
    title_badge="江戶大名庭園・深秋楓影",
    title_seal="楓",
    title_sub="KOISHIKAWA KORAKUEN GARDEN  |  TOKYO, DEC 2024",
    outro_text="KOISHIKAWA KORAKUEN  ·  DECEMBER 2024",
    bar_h=120,
    intro_dim_alpha=0.42,
    title_fade_out_start=3.50,
    title_fade_out_sec=0.85,
    fade_out_sec=1.50,
    outro_black_hold_sec=2.60,
    outro_dur_sec=2.40,
    outro_fade_in_sec=0.65,
    outro_fade_out_sec=0.90,
    outro_font_scale=1.55,
    caption_font_scale=1.42,
    color_grade="eq=contrast=1.06:saturation=1.07,colorbalance=rs=0.015:gs=0.005:bs=-0.015:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.09:saturation=1.14,colorbalance=rs=0.01:gs=0.005:bs=-0.01:rh=0.025:bh=-0.01",
    editions={
        "short": EditionSpec(
            name="江戶庭園深秋楓影微電影 (約51秒鋼琴弦樂版)",
            output_stem="2024_東京小石川後樂園_江戶庭園深秋楓影_微電影",
            clips=MAIN_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BGM_MAIN],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.45,
            bgm_fade_out_sec=3.60,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2024小石川後樂園_楓紅池影.jpg",
            src_file=photo_path("DSC08161.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  EDO GARDEN AUTUMN",
            main_title="小石川後樂園",
            sub_title="江戶大名庭園 × 深秋楓紅鏡池",
            en_footer="KOISHIKAWA KORAKUEN, TOKYO  |  DEC 2024",
            accent_rgba=(248, 175, 115, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2024小石川後樂園_雪吊り大泉水.jpg",
            src_file=photo_path("DSC08093.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  WINTER YUKITSURI",
            main_title="大泉水・雪吊松影",
            sub_title="都心百年名園的冬初靜謐倒影",
            en_footer="DAISENSUI POND  |  DEC 2024",
            accent_rgba=(245, 210, 120, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_3_2024小石川後樂園_石燈籠與紅葉.jpg",
            src_file=photo_path("DSC08268.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  CRIMSON MAPLE",
            main_title="石燈籠・深秋楓火",
            sub_title="涵德亭格窗 × 踏石秋溪",
            en_footer="KOISHIKAWA KORAKUEN  |  DEC 2024",
            accent_rgba=(250, 155, 120, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
