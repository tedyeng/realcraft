#!/usr/bin/env python3
"""
主題專案檔：2024 東京近郊・高尾山｜紅葉登山與遠眺富士山 (projects/mt_takao_2024.py)
拍攝日期：2024-12-02（東京都八王子市・高尾山）

色域鐵律：
  - 所有 iPhone .MOV 影片（IMG_2264/2274/2301/2348.MOV）均為 BT.2020 HLG HDR → hdr=True
  - 所有 Sony A7C II 33MP JPEG 靜態照片均為 SDR → hdr=False

排除素材：
  - IMG_2242.MOV（公仔特寫）
  - IMG_2259.MOV（與 IMG_2264.MOV 吊椅角度重複）
  - IMG_2300.MOV（擁擠階梯）
  - IMG_2379.MOV（國立大學通，不同景點）
  - IMG_2391.MOV（阿佐谷傍晚街景）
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
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-02"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "東京賞銀杏" / "12-02" / "jpeg"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_mt_takao_2024"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def photo_path(filename: str) -> str:
    """優先讀取本機已快取之 33MP Sony JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / filename
    if cached.is_file():
        return str(cached)
    return str(PHOTO_DIR / filename)


PHOTO_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.06"
PHOTO_FUJI_GRADE = "eq=contrast=1.07:brightness=-0.01:saturation=1.08"
HDR_TRAIL_GRADE = "eq=contrast=1.05:brightness=-0.01:saturation=1.06"

# ==============================================================================
# 主片：14 段精選分鏡（淨主片 61.50s + 3.20s 片尾落款 = 64.70s，對齊配樂自然尾音 65.5s）
# ==============================================================================
MAIN_CLIPS = [
    # 序幕：清滝登山口紅葉（直式印章主標壓於楓林之上）
    clip(photo_path("DSC06858.jpg"), 0.0, 4.8, hdr=False, zoom=True, exposure=PHOTO_GRADE),
    clip("IMG_2264.MOV", 10.8, 5.6, hdr=True, trans="fade", trans_dur=0.45, exposure=HDR_TRAIL_GRADE,
         caption=("雙人吊椅纜車・穿梭紅葉林海  |  MT. TAKAO CHAIRLIFT", 3.4)),
    clip(photo_path("DSC06862.jpg"), 0.0, 3.6, hdr=False, trans="none", zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("DSC06905.jpg"), 0.0, 4.0, hdr=False, trans="none", zoom=True, exposure=PHOTO_GRADE,
         caption=("靈氣滿山・淨心門  |  JOSHINMON GATE", 3.2)),

    # 藥王院參道・古刹與紅葉
    clip("IMG_2274.MOV", 17.6, 5.8, hdr=True, trans="fadeblack", trans_dur=0.50, exposure=HDR_TRAIL_GRADE,
         caption=("朱紅燈籠參道・漫步古杉林  |  PILGRIMAGE TRAIL", 3.4)),
    clip(photo_path("DSC04958.jpg"), 0.0, 2.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE),
    clip(photo_path("DSC05022.jpg"), 0.0, 3.0, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_GRADE,
         caption=("高尾山藥王院・大本堂  |  YAKUOIN TEMPLE", 2.6)),
    # 硬切接仰望楓紅天空，微放大上移裁除下方零碎人群邊緣
    clip("IMG_2301.MOV", 10.2, 3.6, hdr=True, trans="none", base_scale=1.12, crop_up=True, exposure=HDR_TRAIL_GRADE),

    # 登頂 599.15m・雲端富士山展望（凸顯富士山主視覺，精簡重複展望與市景）
    clip(photo_path("DSC07037.jpg"), 0.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=True, exposure=PHOTO_GRADE,
         caption=("登頂高尾山・海拔 599.15M  |  MT. TAKAO SUMMIT", 2.4)),
    clip(photo_path("DSC07059.jpg"), 0.0, 2.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_FUJI_GRADE),
    clip(photo_path("DSC07124.jpg"), 0.0, 5.2, hdr=False, trans="fade", trans_dur=0.55, zoom=True, exposure=PHOTO_FUJI_GRADE,
         caption=("雲端遠眺・白雪富士山  |  MT. FUJI ABOVE THE CLOUDS", 3.6)),
    clip(photo_path("DSC07001.jpg"), 0.0, 2.6, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_FUJI_GRADE),

    # 下山步道與清滝駅紅葉收尾
    clip("IMG_2348.MOV", 1.5, 5.0, hdr=True, trans="fadeblack", trans_dur=0.50, exposure=HDR_TRAIL_GRADE,
         caption=("秋陽森林步道・緩步下山  |  GOLDEN FOREST DESCENT", 3.4)),
    clip(photo_path("DSC07257.jpg"), 0.0, 4.4, hdr=False, trans="fade", trans_dur=0.55, zoom=True, exposure=PHOTO_GRADE),
]

BGM_MAIN = "audiojungle-19194476-the-folk/The Folk_short.wav"

PROJECT = ThemeProject(
    theme_id="mt_takao_2024",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="高尾山・紅葉登山",
    title_badge="東京近郊・藥王院與富士展望",
    title_seal="楓",
    title_sub="MT. TAKAO AUTUMN HIKE  |  TOKYO, DEC 2024",
    outro_text="MT. TAKAO, TOKYO  ·  DECEMBER 2024",
    bar_h=120,
    intro_dim_alpha=0.42,
    title_fade_out_start=3.50,
    title_fade_out_sec=0.85,
    fade_out_sec=1.60,
    outro_black_hold_sec=2.60,
    outro_dur_sec=2.40,
    outro_fade_in_sec=0.65,
    outro_fade_out_sec=0.90,
    outro_font_scale=1.55,
    caption_font_scale=1.42,
    color_grade="eq=contrast=1.05:saturation=1.07,colorbalance=rs=0.01:gs=0.005:bs=-0.01:rh=0.015:bh=-0.005",
    thumb_color_grade="eq=contrast=1.08:saturation=1.13,colorbalance=rs=0.01:gs=0.005:bs=-0.01:rh=0.02:bh=-0.005",
    editions={
        "short": EditionSpec(
            name="高尾山紅葉登山與富士山微電影 (約53秒原聲民謠版)",
            output_stem="2024_東京高尾山_紅葉登山與遠眺富士山_微電影",
            clips=MAIN_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BGM_MAIN],
            ambient_volume="0.10",
            bgm_duck_ratio=0.35,
            audio_ramp_sec=0.40,
            bgm_fade_out_sec=3.60,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2024高尾山_遠眺富士山與紅葉.jpg",
            src_file=photo_path("DSC07124.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  MT. FUJI VIEW",
            main_title="高尾山・紅葉登山",
            sub_title="登頂 599M × 雲端遠眺白雪富士山",
            en_footer="MT. TAKAO, TOKYO  |  DEC 2024",
            accent_rgba=(245, 195, 125, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2024高尾山_藥王院逆光朱紅鳥居.jpg",
            src_file=photo_path("DSC04958.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  YAKUOIN TEMPLE",
            main_title="高尾山・藥王院",
            sub_title="逆光朱紅鳥居 × 滿山深秋楓海",
            en_footer="JOSHINMON & YAKUOIN  |  DEC 2024",
            accent_rgba=(250, 155, 115, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_3_2024高尾山_清滝駅紅葉登山旅.jpg",
            src_file=photo_path("DSC07257.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  DAY HIKE",
            main_title="東京近郊・賞楓健行",
            sub_title="清滝駅吊椅纜車 × 秋陽森林步道",
            en_footer="KIYOTAKI STATION  |  DEC 2024",
            accent_rgba=(248, 175, 105, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
