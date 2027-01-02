#!/usr/bin/env python3
"""
主題專案檔：2025 北陸雪紀・五日行 (projects/hokuriku_snow_2025.py)
行程依實際拍攝日期嚴格時間序編排（2025-01-30 ～ 2025-02-03）：
  Day 1 (01/30) 名古屋抵達（世界的山將、OHAYO 烤布蕾）
  Day 2 (01/31) 熱田神宮 → 名古屋城・本丸御殿 → 湖北雪湖鐵板燒火焰料理 → 長濱黑壁廣場 → 加賀・片山津溫泉
  Day 3 (02/01) 柴山潟湖畔日出 → 加賀・湯之國之森（雪徑、金箔貼體驗、雪獅子）→ 金澤・兼六園（雪吊、屋簷融雪）＆ 金澤城 → 金箔抹茶蒙布朗 → 東茶屋街
  Day 4 (02/02) 富山・氷見線觀光列車「瑰麗山海號」＆ 雨晴海岸女岩 → 紅色除雪車 → 高岡草莓大福 → 白川鄉・合掌村冬日點燈（含 2 支原生 4K 橫式展望台空景、水面倒影、雪人與相遇橋）
  Day 5 (02/03) 白川鄉晨雪與朴葉味噌早餐 → 牧歌之里（尖塔教會、雪上甜甜圈、雪地香蕉船、堆雪人）→ 名古屋大須觀音通與喫茶店

人物零裁切保護：
  - 所有含人物的橫式 3:2 照片均已預合成為 3840x2160 雪霧柔焦精裝畫框卡（`*_card_*.jpg`，`zoom=False`）。
  - 所有直式 2:3 照片／HEIC 均預合成為 3840x2160 無裁切雙拼畫框（`*_diptych_*.jpg`，`zoom=False`）。
  - 所有選用之 9:16 直式影片均預合成為 3840x2160 60fps Rec.709 動態雙拼／精裝雪霧畫框（`tmp/composed_videos_hokuriku_snow_2025/*.mov`，已執行唯一一次 HDR→Rec.709 轉換，於此處固定設 `hdr=False`）。
  - 3 支原生 16:9 橫式 4K HDR 影片（`02-01/IMG_3948.MOV`、`02-02/IMG_4117.MOV`、`02-02/IMG_4121.MOV`）直接由 `source_dir` 引用，設 `hdr=True`。

全新未使用配樂（全專案與所有 git 分支 100% 未使用，並通過無提示盲測驗證）：
  - `~/Music/Instrumental Music/long-nights_MJXpfUS_.mp3`（197.1s，自然木吉他和弦尾音收束於 ~192s）
  - 零主唱、零浮水印、溫暖 Indie Folk 木吉他指彈與沙鈴律動。
  - 另於 3 個最具氛圍的亮點適度混入極低音量現場音：鐵板燒火焰（ambient=0.22）、雪上甜甜圈歡笑（ambient=0.35）、雪地香蕉船歡呼（ambient=0.28）。

執行方式：
  .venv/bin/python projects/hokuriku_snow_2025.py --preflight
  .venv/bin/python projects/hokuriku_snow_2025.py --edition short --preview --review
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
        str(Path.home() / "Videos" / "Life" / "2025" / "北陸賞雪"),
    )
)
PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_hokuriku_snow_2025"
VIDEO_CACHE = REPO_ROOT / "tmp" / "composed_videos_hokuriku_snow_2025"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def ph(name: str) -> str:
    return str(PHOTO_CACHE / name)


def vid(name: str) -> str:
    return str(VIDEO_CACHE / name)


# 冬日清透電影色調：保持白雪純淨層次、不過度偏黃或死白
WINTER_GRADE = (
    "eq=contrast=1.04:saturation=1.06,"
    "colorbalance=rs=-0.004:gs=0.002:bs=0.012:rh=0.010:bh=0.006"
)
# Sony 靜態照輕微對齊影片反差
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.04"
# 白川鄉冬日點燈微提亮暗部、保留暖金燈火與冷藍雪夜對比
NIGHT_LIGHTUP_GRADE = (
    "eq=gamma=1.06:contrast=1.05:saturation=1.08,"
    "colorbalance=rs=0.010:gs=0.002:bs=-0.005:rh=0.018:bh=-0.010"
)
# 開場日出微壓暗角，凸顯右側直書白字主標
OPENING_VIGNETTE = f"{PHOTO_GRADE},vignette=PI/4.8"

# ==============================================================================
# Edition "short"：完整五日北陸賞雪紀錄片（目標 ~192s / 03:12，貼合 long-nights 自然木吉他尾音）
# ==============================================================================
SHORT_CLIPS = [
    # ===== ACT I (00:00–00:40)：木吉他獨奏前奏 → 沙鈴加入 · 柴山潟晨光開場 → 名古屋 → 湖北 → 長濱 → 加賀溫泉 =====
    clip(ph("d3_sunrise_lake_hero.jpg"), 0.0, 4.6, hdr=False, trans="none", zoom=True, mute=True,
         exposure=OPENING_VIGNETTE),

    clip(ph("d1_diptych_yamachan_brulee.jpg"), 0.0, 2.9, hdr=False, trans="fadeblack", trans_dur=0.40,
         zoom=False, mute=True, caption=("名古屋・啟程夜宵  |  NAGOYA ARRIVAL · JAN 30", 2.6)),

    clip(ph("d2_atsuta_hall.jpg"), 0.0, 2.5, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("名古屋・熱田神宮  |  ATSUTA SHRINE", 2.4)),
    clip(ph("d2_diptych_atsuta.jpg"), 0.0, 2.8, hdr=False, trans="smoothleft", trans_dur=0.40, zoom=False, mute=True),
    clip(ph("d2_card_atsuta_arms.jpg"), 0.0, 2.3, hdr=False, trans="none", zoom=False, mute=True),

    clip(ph("d2_nagoya_castle.jpg"), 0.0, 2.6, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("名古屋城・本丸御殿  |  NAGOYA CASTLE", 2.4)),
    clip(ph("d2_castle_deer.jpg"), 0.0, 2.1, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d2_card_castle_couple.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d2_honmaru_tigers.jpg"), 0.0, 1.9, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d2_honmaru_ceiling.jpg"), 0.0, 1.9, hdr=False, trans="none", zoom=False, base_scale=1.18, pan_y=-0.75,
         mute=True, exposure=PHOTO_GRADE),
    clip(ph("d2_diptych_honmaru_portrait.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),

    clip(vid("v_d2_teppanyaki_flame.mov"), 0.0, 3.6, hdr=False, trans="fadeblack", trans_dur=0.35,
         ambient=0.22, duck_bgm=0.80, caption=("湖北・雪湖鐵板燒  |  LAKESIDE TEPPANYAKI", 2.6)),
    clip(ph("d2_diptych_teppanyaki_food.jpg"), 0.0, 1.8, hdr=False, trans="none",
         zoom=False, mute=True),

    clip(ph("d2_kurokabe_street.jpg"), 0.0, 2.4, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("長濱・黑壁廣場  |  KUROKABE SQUARE", 2.4)),
    clip(vid("v_d2_kurokabe_walk.mov"), 0.0, 3.1, hdr=False, trans="none", mute=True),
    clip(ph("d2_diptych_kurokabe.jpg"), 0.0, 2.8, hdr=False, trans="smoothleft", trans_dur=0.40, zoom=False, mute=True),

    clip(ph("d2_diptych_onsen_dinner.jpg"), 0.0, 1.9, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=False, mute=True,
         caption=("加賀・片山津溫泉  |  KATAYAMAZU ONSEN", 1.7)),

    # ===== ACT II (00:40–01:28)：溫暖民謠律動 · 柴山潟日出 → 湯之國之森 → 兼六園＆金澤城 → 東茶屋街 =====
    clip(ph("d3_sunrise_lake_2.jpg"), 0.0, 3.0, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("柴山潟・湖畔日出  |  LAKE SHIBAYAMAGATA", 2.5)),

    clip(ph("d3_yunokuni_snow_garden.jpg"), 0.0, 2.4, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("加賀・湯之國之森  |  YUNOKUNI NO MORI", 2.5)),
    clip(vid("v_d3_yunokuni_split.mov"), 0.0, 3.7, hdr=False, trans="none", mute=True),
    clip(ph("d3_card_yunokuni_steps.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d3_diptych_yunokuni_corridor.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(ph("d3_card_totoro_stump.jpg"), 0.0, 2.3, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d3_snow_lion.jpg"), 0.0, 2.0, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d3_moss_stream.jpg"), 0.0, 2.1, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),

    clip(ph("d3_kenrokuen_yukitsuri.jpg"), 0.0, 3.0, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("金澤・兼六園雪吊  |  KENROKU-EN GARDEN", 2.6)),
    clip(vid("v_d3_kenrokuen_split.mov"), 0.0, 3.7, hdr=False, trans="none", mute=True),
    clip("02-01/IMG_3948.MOV", 0.3, 3.9, hdr=True, trans="none", mute=True),
    clip(ph("d3_kenrokuen_lantern.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d3_card_kenrokuen_yukitsuri_pose.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d3_diptych_kenrokuen_bridge.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(ph("d3_kenrokuen_fountain.jpg"), 0.0, 2.2, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),

    clip(ph("d3_kanazawa_castle_snow.jpg"), 0.0, 2.5, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("金澤城・雪中天守  |  KANAZAWA CASTLE", 2.3)),
    clip(ph("d3_card_kanazawa_castle_pose.jpg"), 0.0, 2.3, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d3_diptych_gold_matcha.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True, caption=("金箔抹茶蒙布朗  |  GOLD LEAF MATCHA", 2.3)),

    clip(ph("d3_higashi_chaya_street.jpg"), 0.0, 2.4, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("金澤・東茶屋街  |  HIGASHI CHAYA DISTRICT", 2.4)),
    clip(vid("v_d3_higashi_chaya_walk.mov"), 0.0, 3.1, hdr=False, trans="none", mute=True),
    clip(ph("d3_higashi_chaya_snowmen.jpg"), 0.0, 2.0, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d3_diptych_higashi_chaya.jpg"), 0.0, 2.8, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),

    # ===== ACT III (01:28–01:58)：富山氷見線・瑰麗山海號 ＆ 雨晴海岸 ＆ 草莓大福 =====
    clip(ph("d4_himi_train_arrive.jpg"), 0.0, 2.6, hdr=False, trans="fadeblack", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("富山氷見線・瑰麗山海號  |  BELLES MONTAGNES ET MER", 2.8)),
    clip(ph("d4_card_train_couple.jpg"), 0.0, 2.7, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d4_diptych_train_sushi.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(vid("v_d4_train_coast_split.mov"), 0.0, 3.5, hdr=False, trans="none", mute=True),
    clip(ph("d4_amaharashi_onnaiwa.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE,
         caption=("雨晴海岸・女岩  |  AMAHARASHI COAST", 2.5)),
    clip(ph("d4_red_snowplow.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(vid("v_d4_daifuku_split.mov"), 0.0, 3.0, hdr=False, trans="fade", trans_dur=0.30, mute=True,
         caption=("高岡・草莓大福  |  STRAWBERRY DAIFUKU", 2.3)),

    # ===== ACT IV (01:58–02:42)：全片核心高潮 · 白川鄉合掌村 ＆ 冬日點燈 =====
    clip(ph("d4_shirakawa_approach.jpg"), 0.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("白川鄉・銀白合掌村  |  SHIRAKAWA-GO, GIFU", 2.6)),
    clip(ph("d4_card_shirakawa_snow_smile.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d4_diptych_shirakawa_pair.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),

    clip("02-02/IMG_4117.MOV", 17.6, 3.8, hdr=True, trans="fadeblack", trans_dur=0.45, mute=True,
         exposure=NIGHT_LIGHTUP_GRADE, caption=("白川鄉・冬日點燈  |  WINTER LIGHT-UP", 3.2)),
    clip(ph("d4_lightup_overview_hero.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=NIGHT_LIGHTUP_GRADE),
    clip("02-02/IMG_4121.MOV", 3.4, 4.4, hdr=True, trans="fade", trans_dur=0.45, mute=True,
         exposure=NIGHT_LIGHTUP_GRADE),
    clip(ph("d4_lightup_reflection.jpg"), 0.0, 3.6, hdr=False, trans="fade", trans_dur=0.40, zoom=True, mute=True,
         exposure=NIGHT_LIGHTUP_GRADE),
    clip(ph("d4_lightup_pine_house.jpg"), 0.0, 3.2, hdr=False, trans="none", zoom=True, mute=True,
         exposure=NIGHT_LIGHTUP_GRADE),
    clip(ph("d4_diptych_lightup_portrait.jpg"), 0.0, 3.0, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(ph("d4_card_lightup_red_coat.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d4_lightup_snowmen_row.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True,
         exposure=NIGHT_LIGHTUP_GRADE),
    clip(vid("v_d4_deai_bridge_run.mov"), 0.0, 3.8, hdr=False, trans="none", mute=True,
         caption=("白川鄉・相遇橋夜色  |  DEAI BRIDGE, NIGHT", 2.5)),
    clip(ph("d4_lightup_deai_bridge.jpg"), 0.0, 3.4, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=NIGHT_LIGHTUP_GRADE),

    # ===== ACT V (02:42–03:12)：晨雪 → 牧歌之里歡樂玩雪 → 大須觀音通 → 木吉他尾韻收束 =====
    clip(ph("d5_diptych_breakfast.jpg"), 0.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.45, zoom=False, mute=True,
         caption=("白川鄉・御宿 結之莊  |  MORNING BREAKFAST", 2.5)),
    clip(ph("d5_card_morning_snow.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=False, mute=True),

    clip(ph("d5_bokka_church.jpg"), 0.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("牧歌之里・雪原教會  |  BOKKA NO SATO", 2.6)),
    clip(vid("v_d5_snow_tubes_split.mov"), 0.0, 4.4, hdr=False, trans="none",
         ambient=0.15, duck_bgm=0.90, caption=("雪上甜甜圈  |  SNOW TUBING", 2.4)),
    clip(vid("v_d5_banana_boat_church.mov"), 0.0, 4.9, hdr=False, trans="none",
         ambient=0.15, duck_bgm=0.90, caption=("雪地香蕉船  |  SNOW RAFTING", 2.5)),
    clip(ph("d5_card_bokka_snowman.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=False, mute=True),
    clip(ph("d5_diptych_bokka_joy.jpg"), 0.0, 2.9, hdr=False, trans="none",
         zoom=False, mute=True),

    clip(ph("d5_diptych_osu_kissa.jpg"), 0.0, 2.9, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=False, mute=True,
         caption=("名古屋・大須觀音通  |  OSU KANNON, NAGOYA", 2.6)),
    clip(vid("v_d5_nagoya_sandwich.mov"), 0.0, 3.2, hdr=False, trans="none", mute=True),
    clip(ph("d4_lightup_overview_2.jpg"), 0.0, 5.6, hdr=False, trans="fade", trans_dur=0.50, zoom=True, mute=True,
         exposure=NIGHT_LIGHTUP_GRADE),
]

BGM_MAIN = "long-nights_MJXpfUS_.mp3"

PROJECT = ThemeProject(
    theme_id="hokuriku_snow_2025",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "Instrumental Music",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="北陸雪紀・五日行",
    title_badge="名古屋・長濱・加賀・金澤・雨晴・白川鄉",
    title_seal="雪",
    title_accent_rgba=(108, 172, 224, 255),
    title_sub="HOKURIKU WINTER JOURNEY  |  JAN-FEB 2025",
    outro_text="HOKURIKU WINTER  ·  JAN-FEB 2025",
    bar_h=0,
    caption_bg_alpha=232,
    caption_font_scale=1.08,
    intro_dim_alpha=0.50,
    fade_in_sec=0.80,
    title_fade_out_start=3.40,
    title_fade_out_sec=0.80,
    outro_black_hold_sec=3.10,
    outro_dur_sec=2.40,
    outro_fade_in_sec=0.45,
    outro_fade_out_sec=0.85,
    fade_out_sec=1.80,
    color_grade=WINTER_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.10,"
        "colorbalance=rs=0.008:gs=0.002:bs=0.005:rh=0.015:bh=-0.005"
    ),
    editions={
        "short": EditionSpec(
            name="2025 北陸雪紀・五日行（4K 60fps 紀錄片完整版）",
            output_stem="hokuriku-snow-2025",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_MAIN],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=0.85,
            bgm_fade_out_sec=2.40,
            bgm_fade_out_curve="qsin",
            youtube=YouTubePublishSpec(
                title="2025 北陸賞雪五日紀 4K 60fps｜白川鄉冬日點燈・金澤兼六園雪吊・瑰麗山海號雨晴海岸・湯之國之森・牧歌之里玩雪",
                description=(
                    "記錄 2025 年 1 月 30 日至 2 月 3 日北陸五日賞雪旅程（iPhone 16 Pro 4K HDR 動態雙拼／畫框 ＋ Sony A7 III / A7C II 精選零裁切寫真混剪）。\n"
                    "從名古屋熱田神宮、名古屋城與本丸御殿啟程，途經湖北雪湖鐵板燒火焰料理與長濱黑壁廣場，\n"
                    "入住加賀片山津溫泉迎著柴山潟湖畔日出；接著漫步湯之國之森雪徑體驗金箔工藝、\n"
                    "金澤兼六園雪吊與屋簷融雪、金澤城與東茶屋街；搭乘富山氷見線觀光列車「瑰麗山海號」品嚐壽司遠眺雨晴海岸女岩；\n"
                    "重頭戲迎接白川鄉合掌村冬日點燈與相遇橋夜色；最後在牧歌之里大玩雪上甜甜圈與雪地香蕉船，返回名古屋大須觀音通畫下溫暖句點。"
                ),
                tags=[
                    "北陸賞雪",
                    "白川鄉點燈",
                    "兼六園雪吊",
                    "金澤旅遊",
                    "雨晴海岸",
                    "瑰麗山海號",
                    "湯之國之森",
                    "牧歌之里",
                    "名古屋城",
                    "日本冬季旅遊",
                    "4K60fps",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_1_2025北陸雪紀_白川鄉點燈.jpg",
                recording_date="2025-01-30",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2025北陸雪紀_白川鄉點燈.jpg",
            src_file=ph("d4_lightup_overview_hero.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  SHIRAKAWA-GO  ·  5 DAYS",
            main_title="北陸雪紀・五日行",
            sub_title="白川鄉點燈 × 兼六園雪吊 × 瑰麗山海號 × 牧歌之里",
            en_footer="HOKURIKU WINTER  ·  JAN-FEB 2025",
            accent_rgba=(140, 198, 245, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2025北陸雪紀_兼六園雪吊.jpg",
            src_file=ph("d3_kenrokuen_yukitsuri.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  金澤兼六園  ·  冬日雪吊",
            main_title="雪國紀行・北陸五日",
            sub_title="雨晴海岸 × 湯之國之森 × 東茶屋街 × 名古屋",
            en_footer="KENROKU-EN, KANAZAWA  ·  FEB 2025",
            accent_rgba=(245, 195, 120, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
