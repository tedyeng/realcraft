#!/usr/bin/env python3
"""
主題專案檔：2024 所澤・角川武藏野博物館｜巨石建築與書架劇場光影 (projects/kadokawa_museum_2024.py)
拍攝日期：2024-12-05（埼玉縣所澤市・所澤櫻花城）

素材與色域鐵律：
  - 所有 Sony A7C II 4K60 影片（C0014/16/17/18/19.MP4）皆為 Rec.709 SDR → hdr=False
  - 所有 Sony A7C II 33MP JPEG 靜態照片皆為 SDR → hdr=False
  - 書架劇場館內投影秀原音（PA 音樂）音量極大（mean≈-16dB），設定 ambient_volume="0.00" 避免與新古典弦樂配樂衝突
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
        str(Path.home() / "Videos" / "Life" / "2024" / "東京賞銀杏" / "12-05"),
    )
)
PHOTO_DIR = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2024" / "東京賞銀杏" / "12-05" / "jpeg"),
    )
)
LOCAL_PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_kadokawa_museum_2024"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def photo_path(filename: str) -> str:
    """優先讀取本機已快取之 33MP Sony JPEG，若無則回退至唯讀 ~/Photos/ 路徑。"""
    cached = LOCAL_PHOTO_CACHE / filename
    if cached.is_file():
        return str(cached)
    return str(PHOTO_DIR / filename)


PHOTO_EXT_GRADE = "eq=contrast=1.06:brightness=-0.01:saturation=1.06"
PHOTO_INT_GRADE = "eq=contrast=1.05:brightness=0.01:saturation=1.05"
SONY_MUSEUM_GRADE = "eq=contrast=1.06:brightness=0.03:gamma=1.16:saturation=1.10"

# ==============================================================================
# 主片：14 段精選分鏡（淨主片約 40.9s + 2.6s 片尾落款 ≈ 43.5s）
# ==============================================================================
MAIN_CLIPS = [
    # 建築外觀序幕（直式印章主標壓於花崗岩巨石與鏡池之上）
    clip(photo_path("DSC08789.jpg"), 0.0, 4.8, hdr=False, zoom=True, exposure=PHOTO_EXT_GRADE),
    clip(photo_path("DSC08808.jpg"), 0.0, 2.2, hdr=False, trans="fade", trans_dur=0.35, zoom=True, exposure=PHOTO_EXT_GRADE),

    # 本棚劇場・空間與閱讀
    clip(photo_path("DSC08986.jpg"), 0.0, 3.6, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, exposure=PHOTO_INT_GRADE,
         caption=("本棚劇場・八公尺高巨型書牆  |  BOOKSHELF THEATER", 2.8)),
    clip(photo_path("DSC08890.jpg"), 0.0, 2.5, hdr=False, trans="fade", trans_dur=0.35, zoom=True, exposure=PHOTO_INT_GRADE),
    clip(photo_path("DSC09007.jpg"), 0.0, 2.7, hdr=False, trans="fade", trans_dur=0.35, zoom=True, exposure=PHOTO_INT_GRADE),
    clip(photo_path("DSC09136.jpg"), 0.0, 3.2, hdr=False, trans="fade", trans_dur=0.35, zoom=True, exposure=PHOTO_INT_GRADE,
         caption=("隈研吾空間美學  |  KENGO KUMA ARCHITECTURE", 2.6)),
    clip(photo_path("DSC09247.jpg"), 0.0, 2.6, hdr=False, trans="fade", trans_dur=0.35, zoom=True, exposure=PHOTO_INT_GRADE),

    # 本棚劇場・光影投影秀（精選 3 段 Sony 4K60 SDR 實拍 + 1 張靜照過場，約 11.6s）
    clip("C0016.MP4", 13.2, 3.4, hdr=False, trans="fadeblack", trans_dur=0.45, exposure=SONY_MUSEUM_GRADE,
         caption=("本棚劇場・光影投影秀  |  PROJECTION MAPPING", 2.6)),
    clip("C0018.MP4", 14.5, 3.2, hdr=False, trans="none", exposure=SONY_MUSEUM_GRADE),
    clip(photo_path("DSC08912.jpg"), 0.0, 2.4, hdr=False, trans="fade", trans_dur=0.40, zoom=True, exposure=PHOTO_INT_GRADE),
    clip("C0019.MP4", 26.0, 3.4, hdr=False, trans="fade", trans_dur=0.40, exposure=SONY_MUSEUM_GRADE),

    # 莫內沉浸式光影展
    clip(photo_path("DSC09258.jpg"), 0.0, 4.0, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, exposure=PHOTO_INT_GRADE,
         caption=("莫內沉浸式光影展  |  MONET IMMERSIVE EXHIBITION", 3.0)),

    # 外觀巨石建築收尾
    clip(photo_path("DSC08804.jpg"), 0.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, exposure=PHOTO_EXT_GRADE,
         caption=("所澤櫻花城・花崗岩巨石  |  TOKOROZAWA SAKURA TOWN", 2.2)),
    clip(photo_path("DSC09364.jpg"), 0.0, 4.0, hdr=False, trans="fade", trans_dur=0.45, zoom=True, exposure=PHOTO_EXT_GRADE),
]

BGM_MAIN = "audiojungle-19404717-classical/Short Version 2.wav"

PROJECT = ThemeProject(
    theme_id="kadokawa_museum_2024",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="角川武藏野博物館",
    title_badge="所澤櫻花城・隈研吾巨石建築",
    title_seal="書",
    title_sub="KADOKAWA CULTURE MUSEUM  |  TOKOROZAWA, DEC 2024",
    outro_text="KADOKAWA CULTURE MUSEUM  ·  DECEMBER 2024",
    bar_h=120,
    intro_dim_alpha=0.42,
    title_fade_out_start=3.50,
    title_fade_out_sec=0.85,
    fade_out_sec=1.50,
    outro_black_hold_sec=2.60,
    outro_dur_sec=2.40,
    outro_fade_in_sec=0.55,
    outro_fade_out_sec=0.80,
    outro_font_scale=1.55,
    caption_font_scale=1.42,
    color_grade="eq=contrast=1.05:saturation=1.06,colorbalance=rs=0.005:bs=0.005:rh=0.01:bh=0.005",
    thumb_color_grade="eq=contrast=1.08:saturation=1.12,colorbalance=rs=0.005:bs=0.005:rh=0.015:bh=0.005",
    editions={
        "short": EditionSpec(
            name="建築與書架劇場微電影 (約43秒新古典弦樂版)",
            output_stem="2024_所澤角川武藏野博物館_巨石建築與書架劇場_微電影",
            clips=MAIN_CLIPS,
            bgm_mode="single",
            bgm_tracks=[BGM_MAIN],
            ambient_volume="0.00",
            bgm_duck_ratio=1.0,
            audio_ramp_sec=0.40,
            bgm_fade_out_sec=3.60,
            bgm_fade_out_curve="qsin",
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2024角川武藏野博物館_花崗岩巨石建築.jpg",
            src_file=photo_path("DSC08789.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  KENGO KUMA ARCHITECTURE",
            main_title="角川武藏野博物館",
            sub_title="所澤櫻花城・花崗岩巨石與八公尺書牆",
            en_footer="TOKOROZAWA SAKURA TOWN  |  DEC 2024",
            accent_rgba=(225, 195, 130, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2024角川武藏野博物館_八公尺書架劇場.jpg",
            src_file=photo_path("DSC08912.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  PROJECTION MAPPING",
            main_title="本棚劇場・光影秀",
            sub_title="兩萬冊藏書化為奇幻光影畫布",
            en_footer="BOOKSHELF THEATER  |  DEC 2024",
            accent_rgba=(195, 175, 255, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_3_2024角川武藏野博物館_莫內光影展.jpg",
            src_file=photo_path("DSC09258.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  IMMERSIVE ART",
            main_title="莫內沉浸式光影展",
            sub_title="走進睡蓮與日本橋的印象派世界",
            en_footer="KADOKAWA CULTURE MUSEUM  |  DEC 2024",
            accent_rgba=(160, 225, 195, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
