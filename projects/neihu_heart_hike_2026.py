#!/usr/bin/env python3
"""
主題專案檔：2026 台北內湖大愛心縱走健行紀實 · 含 4K Garmin GPX 愛心軌跡動畫 (projects/neihu_heart_hike_2026.py)
套用 ReelCraft v2.3 全新戶外探險片頭樣板 (title_style="outdoor_hud") + 審片精修 v3：
  - 片頭採用 `outdoor_hud` 左下不對稱戶外數據徽章樣板（內嵌 GPX 15.1 KM / +908 M / 516 M 毛玻璃卡），
    底圖採用 100% 無路人之內湖龍船岩懸岩獨站壯闊大景（0005 @734.8s，mute=True 純淨開場）。
  - 100% 清除黑衣白帽路人與同機位跳切（485.4s 取純淨龍船岩砂岩裂隙；509.8s 攜手拉人登頂套用 base_scale=1.24 裁除上緣路人；
    登頂後以 798.8s 穩定廣角全景接 848.5s 微笑揮手攀岩近景，遠近景別轉換自然流暢）。
  - 強化 3 段好友健行現場對話音量（ambient=2.25~2.50 + bgm_duck_ratio=0.25 深度閃避配樂，人聲清晰飽滿）：
    1. 初段陡上喘息互動：「休息一下吧。好。現在你的心跳應該都上來了。」
    2. 樹根陡坡比讚談笑：「等一下，看得見 101 嗎？」
    3. 內湖龍船岩攜手拉人登頂高潮：「給我，來 1、2、3，來上來！謝謝！」
  - 片尾以 0.6s fadeblack 無縫銜接 `gpx_map_outro.py --preset neihu_heart` 渲染之 7.5 秒 4K 珊瑚紅發光大愛心 GPX 軌跡動畫！
  - 配樂：Indie Folk / Outdoor Adventure 木吉他掃弦＋紮實輕快鼓點 `audiojungle-20810895-indie-pop/KZ_Production - Indie Pop.wav`
    （115 BPM，bgm_start=39.2s：前中段穩定推進，01:10 登上龍船岩時副歌熱血推開，113.3s 精準收束於全曲 152.5s 自然尾音和弦）。

執行方式：
  .venv/bin/python gpx_map_outro.py --gpx /Users/tedyeng/Downloads/activity_19008067099.gpx --output ~/Movies/neihu_heart_map_outro.mp4 --preset neihu_heart
  .venv/bin/python projects/neihu_heart_hike_2026.py --preflight
  .venv/bin/python projects/neihu_heart_hike_2026.py --edition short --preview
  .venv/bin/python projects/neihu_heart_hike_2026.py --edition short --thumbnails --sync-doc --clean-cache
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        "/Volumes/Super SSD/Video/2026/07-18_內湖大愛心",
    )
)

# 提亮樹蔭森林暗部層次，保持夏日山林翠綠與晴空岩壁通透感
FOREST_LIFT = "eq=brightness=0.02:gamma=1.04:saturation=1.04"

SHORT_CLIPS = [
    # ===== 序幕：內湖龍船岩懸岩獨站大景（100% 無路人，mute=True 純淨開場，搭配左下 outdoor_hud 數據片頭）=====
    clip("DJI_20260718094041_0005_D.MP4", 734.80, 5.4, hdr=False, zoom=True, mute=True),

    # ===== Chapter 1：溪畔木橋起登 · 走進內湖山徑 =====
    clip(
        "DJI_20260718091237_0003_D.MP4",
        6.00,
        4.2,
        hdr=False,
        trans="none",
        exposure=FOREST_LIFT,
        caption=("溪畔木橋起登 · 走進內湖山徑  |  TRAILHEAD START", 3.2),
    ),
    clip("DJI_20260718091237_0003_D.MP4", 46.00, 3.8, hdr=False, trans="none", exposure=FOREST_LIFT),
    clip("DJI_20260718091237_0003_D.MP4", 113.50, 4.0, hdr=False, trans="none", exposure=FOREST_LIFT),
    clip("DJI_20260718091237_0003_D.MP4", 186.00, 4.5, hdr=False, trans="none", exposure=FOREST_LIFT),
    # 現場對話 1：「休息一下吧。好。現在你的心跳應該都上來了。」
    clip(
        "DJI_20260718091237_0003_D.MP4",
        224.80,
        4.4,
        hdr=False,
        trans="none",
        exposure=FOREST_LIFT,
        ambient=2.45,
        duck_bgm=True,
    ),

    # ===== Chapter 2：樹根陡坡攀爬 · 陡上稜線與好友談笑 =====
    clip(
        "DJI_20260718091733_0004_D.MP4",
        34.00,
        4.2,
        hdr=False,
        trans="none",
        exposure=FOREST_LIFT,
        caption=("樹根陡坡與拉繩 · 陡上稜線挑戰  |  STEEP FOREST SCRAMBLE", 3.4),
    ),
    clip("DJI_20260718091733_0004_D.MP4", 286.00, 4.3, hdr=False, trans="none", exposure=FOREST_LIFT),
    clip("DJI_20260718091733_0004_D.MP4", 503.50, 4.4, hdr=False, trans="none", exposure=FOREST_LIFT),
    clip("DJI_20260718091733_0004_D.MP4", 734.00, 4.4, hdr=False, trans="none", exposure=FOREST_LIFT),
    # 現場對話 2（比讚歡笑）：「等一下，看得見 101 嗎？」
    clip(
        "DJI_20260718091733_0004_D.MP4",
        990.80,
        6.2,
        hdr=False,
        trans="none",
        exposure=FOREST_LIFT,
        ambient=2.25,
        duck_bgm=True,
    ),
    clip("DJI_20260718091733_0004_D.MP4", 1154.00, 4.1, hdr=False, trans="none", exposure=FOREST_LIFT),
    clip("DJI_20260718091733_0004_D.MP4", 1294.00, 3.5, hdr=False, trans="none", exposure=FOREST_LIFT),

    # ===== Chapter 3：內湖龍船岩 · 攜手登上石英砂岩巨石（配樂副歌於此熱血推開！）=====
    clip(
        "DJI_20260718094041_0005_D.MP4",
        62.00,
        4.1,
        hdr=False,
        trans="none",
        caption=("穿出林間稜線 · 初見台北盆地  |  TAIPEI BASIN VIEW", 3.2),
    ),
    clip("DJI_20260718094041_0005_D.MP4", 232.00, 4.1, hdr=False, trans="none"),
    clip("DJI_20260718094041_0005_D.MP4", 342.00, 4.3, hdr=False, trans="none"),
    # 純淨白色石英砂岩大裂隙空景（避開 426s 與 482~484.5s 左側黑衣路人）
    clip(
        "DJI_20260718094041_0005_D.MP4",
        485.40,
        3.8,
        hdr=False,
        trans="none",
        caption=("內湖龍船岩 · 巨石裂隙攀登  |  LONGCHUANYAN DRAGON BOAT ROCK", 3.4),
    ),
    # 現場對話 3（全片友情高潮！伸手拉夥伴登上龍船岩，base_scale=1.24 向下向右對齊裁除上緣與左上路人）：
    # 「給我，來 1、2、3，來上來！謝謝！」
    clip(
        "DJI_20260718094041_0005_D.MP4",
        509.80,
        5.2,
        hdr=False,
        trans="none",
        base_scale=1.24,
        crop_down=True,
        pan_x=0.45,
        ambient=2.50,
        duck_bgm=True,
    ),
    # 登頂後穩定廣角全景（798.8~805.6s）流暢切入微笑揮手攀岩近景（848.5~855.9s），消除同機位跳切
    clip("DJI_20260718094041_0005_D.MP4", 798.80, 6.8, hdr=False, trans="none", zoom=True),
    clip("DJI_20260718094041_0005_D.MP4", 848.50, 7.4, hdr=False, trans="none"),

    # ===== Chapter 4：翠綠蕨類森林山徑 · 銜接 4K 大愛心 GPX 軌跡片尾 =====
    clip(
        "DJI_20260718102218_0006_D.MP4",
        26.00,
        4.2,
        hdr=False,
        trans="none",
        exposure=FOREST_LIFT,
        caption=("翠綠蕨類山徑 · 完成 15K 大愛心  |  15K HEART LOOP COMPLETE", 3.4),
    ),
    clip("DJI_20260718102218_0006_D.MP4", 86.00, 4.3, hdr=False, trans="none", exposure=FOREST_LIFT),
    clip("DJI_20260718102218_0006_D.MP4", 166.00, 4.8, hdr=False, trans="none", zoom=True, exposure=FOREST_LIFT),
]

# Indie Folk / Outdoor Adventure：木吉他掃弦＋紮實輕快鼓點（115 BPM，無熱帶木琴，152.5s 自然尾音收束）
NEIHU_HIKE_BGM = "audiojungle-20810895-indie-pop/KZ_Production - Indie Pop.wav"

PROJECT = ThemeProject(
    theme_id="neihu_heart_hike_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies"))),
    format_mode="landscape",
    title_main="內湖大愛心縱走",
    title_sub="NEIHU HEART LOOP TRAIL  |  WITH FRIENDS",
    outro_text="NEIHU HEART LOOP, TAIPEI  ·  JULY 2026",
    title_style="outdoor_hud",
    title_badge="TAIPEI HIKING LOG  ·  2026.07.18",
    title_stats=[
        ("DISTANCE", "15.1 KM"),
        ("ELEV GAIN", "+908 M"),
        ("MAX PEAK", "516 M"),
    ],
    title_accent_rgba=(255, 98, 102, 255),
    # 因為 outdoor_hud 內建左側柔和漸層暗角，全畫面壓暗僅需 0.14 即可讓晴空與人物保持清透鮮明！
    intro_dim_alpha=0.14,
    title_start_sec=0.35,
    title_fade_in_sec=0.70,
    title_fade_out_start=3.95,
    title_fade_out_sec=0.85,
    color_grade="eq=contrast=1.06:saturation=1.09,colorbalance=rs=-0.01:gs=0.01:bs=0.01:rh=0.02:bh=-0.01",
    thumb_color_grade="eq=contrast=1.10:saturation=1.16,colorbalance=rs=0.01:gs=0.01:bs=0.01:rh=0.03:bh=-0.01",
    bar_h=120,
    caption_font_scale=1.16,
    editions={
        "short": EditionSpec(
            name="2026 台北內湖大愛心縱走健行紀實 · 含 4K GPX 愛心軌跡動畫 (1分53秒)",
            output_stem="2026_台北內湖_大愛心縱走_健行紀實",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[NEIHU_HIKE_BGM],
            bgm_start=39.2,
            ambient_volume="0.12",
            bgm_duck_ratio=0.25,
            custom_outro_video=Path.home() / "Movies" / "neihu_heart_map_outro.mp4",
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2026_台北內湖_大愛心縱走_健行紀實.jpg",
            src_file="DJI_20260718094041_0005_D.MP4",
            timestamp=736.2,
            hdr=False,
            badge="4K 60P  ·  15.1 KM  ·  +908M HEART LOOP",
            main_title="內湖大愛心縱走",
            sub_title="圓覺瀑布 × 內湖龍船岩 × 開眼山 × 大崙頭尾山",
            en_footer="NEIHU HEART TRAIL  ·  TAIPEI, TAIWAN  |  JUL 2026",
            accent_rgba=(255, 120, 125, 255),
            use_mincho=False,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
