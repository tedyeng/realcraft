#!/usr/bin/env python3
"""
主題專案檔：2025 奧捷德・夢幻九日行 (projects/austria_czechia_2025.py)
行程依實際拍攝日期嚴格時間序編排（2025-05-14 ～ 2025-05-22）：
  Day 1 (05/14) 捷克・卡羅維瓦利溫泉迴廊 → 布拉格老城廣場天文鐘 ＆ 查理大橋藍調夜色
  Day 2 (05/15) 布拉格城堡聖維特主教座堂 → 捷克皇室珠寶 → 伏爾塔瓦河遊船 → 查理大橋夕陽
  Day 3 (05/16) 布傑約維采・參孫噴泉 → 庫倫洛夫童話紅瓦小鎮 ＆ 中世紀變裝晚宴 ＆ 藍調城堡
  Day 4 (05/17) 庫倫洛夫晨光小巷 → 奧地利阿爾卑斯山景 → 哈修塔特湖畔彩虹 ＆ 暮色倒影
  Day 5 (05/18) 哈修塔特晨霧日出、市集銅管樂隊、天空步道 → 聖沃夫岡湖畔木棧與天鵝
  Day 6 (05/19) 沃夫岡湖鏡面晨光 → 德國國王湖電動船 ＆ 聖巴托洛買紅蔥頭教堂 → 薩爾斯堡日落
  Day 7 (05/20) 薩爾斯堡米拉貝爾花園、老城金球、薩爾斯堡要塞 ＆ 薩茲堡舒芙蕾甜點
  Day 8 (05/21) 維也納聖史蒂芬大教堂 ＆ 霍夫堡 → 熊布朗宮大畫廊、凱旋門、玫瑰園 → 百水公寓
  Day 9 (05/22) 維也納美景宮 ＆ 大理石廳 → 克林姆《吻》 ＆ 中央咖啡館 → 家族合影與宮廷倒影收尾

人物零裁切保護：
  - 所有含人物之橫式 3:2 與直式 2:3 / 3:4 照片均預合成為 3840x2160 暖棕石板柔焦精裝畫框卡（`*_card_*.jpg`）或雙拼卡（`*_diptych_*.jpg`），固定 `zoom=False`。
  - 3 段精選 9:16 直式動態影片預合成為 3840x2160 60fps Rec.709 動態雙拼（`tmp/composed_videos_austria_czechia_2025/*.mov`，已於預合成階段完成唯一一次 HDR→Rec.709 轉換，於此處設 `hdr=False`）。
  - 所有原生 16:9 4K HDR 影片直接由 `source_dir` 引用，設 `hdr=True`。

全新未使用配樂（全專案與所有 git 分支 100% 未使用）：
  - `~/Music/Instrumental Music/tchaikovsky-sleeping-beauty-waltz_MkeNh44_.mp3`
    （194.8s，柴可夫斯基《睡美人》圓舞曲，自然宏偉尾音收束於 190–192s，純器樂零人聲、零浮水印）

執行方式：
  .venv/bin/python projects/austria_czechia_2025.py --preflight
  .venv/bin/python projects/austria_czechia_2025.py --edition short --preview --review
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
        str(Path.home() / "Videos" / "Life" / "2025" / "奧捷之旅"),
    )
)
PHOTO_CACHE = REPO_ROOT / "tmp" / "selected_photos_austria_czechia_2025"
VIDEO_CACHE = REPO_ROOT / "tmp" / "composed_videos_austria_czechia_2025"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def ph(name: str) -> str:
    return str(PHOTO_CACHE / name)


def vid(name: str) -> str:
    return str(VIDEO_CACHE / name)


# 歐陸暖金清透色調：襯托文藝復興紅瓦、金色宮殿與翡翠湖水
EUROPE_GRADE = (
    "eq=contrast=1.04:saturation=1.06,"
    "colorbalance=rs=0.008:gs=0.003:bs=-0.006:rh=0.012:bh=-0.004"
)
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.05"
BLUE_HOUR_GRADE = (
    "eq=gamma=1.05:contrast=1.05:saturation=1.08,"
    "colorbalance=rs=0.008:gs=0.002:bs=0.008:rh=0.016:bh=-0.006"
)
OPENING_VIGNETTE = f"{BLUE_HOUR_GRADE},vignette=PI/4.6"

# ==============================================================================
# Edition "short"：完整奧捷德九日紀錄片（目標 ~191s，貼合柴可夫斯基圓舞曲自然終止和弦）
# ==============================================================================
SHORT_CLIPS = [
    # ===== OPENING HERO (00:00–00:05.0)：哈修塔特藍調晨霧 =====
    clip(ph("hero_hallstatt_dawn.jpg"), 0.0, 5.0, hdr=False, trans="none", zoom=True, mute=True,
         exposure=OPENING_VIGNETTE),

    # ===== ACT I：卡羅維瓦利 ＆ 布拉格（05/14–05/15）=====
    clip(ph("d1_kv_canal.jpg"), 0.0, 2.5, hdr=False, trans="fadeblack", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("捷克・卡羅維瓦利溫泉小鎮  |  KARLOVY VARY · MAY 14", 2.4)),
    clip(ph("d1_diptych_kv_colonnades.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True, caption=("磨坊溫泉迴廊  |  MILL COLONNADE", 2.4)),
    clip(vid("v_d1_kv_geyser_coffee.mov"), 0.0, 3.6, hdr=False, trans="none", mute=True),
    clip(ph("d1_card_kv_group.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d1_card_kv_blossom.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),

    clip("05-14/IMG_5258.MOV", 2.0, 3.6, hdr=True, trans="fadeblack", trans_dur=0.40, mute=True,
         caption=("布拉格・老城廣場 ＆ 泰恩教堂  |  OLD TOWN SQUARE, PRAGUE", 2.8)),
    clip(ph("d1_prague_rooftops.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d1_diptych_prague_tower.jpg"), 0.0, 2.8, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(ph("d1_charles_bridge_blue.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=BLUE_HOUR_GRADE, caption=("查理大橋・藍調夜色  |  CHARLES BRIDGE, BLUE HOUR", 2.5)),

    clip("05-15/IMG_5342.MOV", 1.5, 3.4, hdr=True, trans="fadeblack", trans_dur=0.40, mute=True,
         caption=("布拉格城堡・聖維特主教座堂  |  ST. VITUS CATHEDRAL", 2.6)),
    clip(ph("d2_diptych_vitus_interior.jpg"), 0.0, 2.8, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True, caption=("彩繪玻璃 ＆ 哥德穹頂  |  STAINED GLASS & VAULTS", 2.4)),
    clip(ph("d2_crown_jewels.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),

    clip("05-15/IMG_5388.MOV", 16.0, 4.4, hdr=True, trans="fadeblack", trans_dur=0.35, mute=True,
         caption=("伏爾塔瓦河遊船  |  VLTAVA RIVER CRUISE", 2.6)),
    clip(ph("d2_card_vltava_couple.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d2_card_charles_wind.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d2_diptych_prague_dinner.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(ph("d2_prague_sunset.jpg"), 0.0, 3.9, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=EUROPE_GRADE),

    # ===== ACT II：布傑約維采 ＆ 庫倫洛夫童話小鎮（05/16–05/17）=====
    clip("05-16/IMG_5475.MOV", 1.5, 3.0, hdr=True, trans="fadeblack", trans_dur=0.40, mute=True,
         caption=("布傑約維采・參孫噴泉  |  ČESKÉ BUDĚJOVICE", 2.4)),
    clip(ph("d3_card_pink_blossoms.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),

    clip("05-16/IMG_5517.MOV", 12.6, 3.2, hdr=True, trans="fadeblack", trans_dur=0.35, mute=True,
         caption=("庫倫洛夫・童話紅瓦小鎮  |  ČESKÝ KRUMLOV", 2.6)),
    clip(ph("d3_ck_overview.jpg"), 0.0, 2.9, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d3_diptych_ck_arches.jpg"), 0.0, 2.8, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(ph("d3_card_medieval_toast.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d3_ck_night.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=BLUE_HOUR_GRADE),

    clip("05-17/IMG_5599.MOV", 28.0, 3.1, hdr=True, trans="fadeblack", trans_dur=0.40, mute=True,
         caption=("庫倫洛夫・晨光漫步  |  ČESKÝ KRUMLOV MORNING", 2.4)),
    clip(ph("d4_card_ck_rooftop_duo.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d4_card_bohem_wall.jpg"), 0.0, 2.4, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d4_diptych_knuckle_dandelion.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),

    # ===== ACT III：哈修塔特 ＆ 聖沃夫岡湖區（05/17–05/18）=====
    clip("05-17/IMG_5631.MOV", 19.2, 2.4, hdr=True, trans="fadeblack", trans_dur=0.40, mute=True,
         exposure="eq=contrast=1.06:brightness=0.04:saturation=1.10",
         caption=("駛入奧地利湖區  |  SALZKAMMERGUT, AUSTRIA", 2.1)),
    clip(ph("d4_hallstatt_rainbow.jpg"), 0.0, 3.1, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("哈修塔特・湖畔彩虹  |  HALLSTATT RAINBOW", 2.4)),
    clip(ph("d4_hallstatt_night.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=BLUE_HOUR_GRADE),

    clip("05-18/IMG_5726.MOV", 2.0, 4.7, hdr=True, trans="fadeblack", trans_dur=0.45, mute=True,
         caption=("哈修塔特・晨霧日出  |  HALLSTATT DAWN MIST", 2.8)),
    clip(ph("d5_card_hallstatt_couple.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d5_card_hallstatt_friends.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d5_hallstatt_sunny.jpg"), 0.0, 2.9, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip("05-18/IMG_5785.MOV", 40.0, 3.4, hdr=True, trans="fadeblack", trans_dur=0.35, mute=True,
         caption=("市集廣場・傳統銅管樂隊  |  HALLSTATT MARKET SQUARE", 2.4)),
    clip(ph("d5_card_skywalk.jpg"), 0.0, 2.6, hdr=False, trans="fadeblack", trans_dur=0.35, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("哈修塔特・世界遺產天空步道  |  HALLSTATT SKYWALK", 2.2)),

    clip(vid("v_d5_wolfgang_swan_deck.mov"), 0.0, 3.5, hdr=False, trans="fadeblack", trans_dur=0.40, mute=True,
         caption=("聖沃夫岡・沃夫岡湖畔  |  ST. WOLFGANG, WOLFGANGSEE", 2.6)),
    clip(ph("d5_card_wolfgang_deck.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d6_wolfgang_mirror.jpg"), 0.0, 3.8, hdr=False, trans="fade", trans_dur=0.45, zoom=True, mute=True,
         exposure=PHOTO_GRADE),

    # ===== ACT IV：德國國王湖 ＆ 薩爾斯堡（05/19–05/20）=====
    clip("05-19/IMG_5916.MOV", 36.0, 3.2, hdr=True, trans="fadeblack", trans_dur=0.40, mute=True,
         caption=("德國・國王湖遊船  |  KÖNIGSSEE, BAVARIA", 2.5)),
    clip("05-19/IMG_5935.MOV", 22.0, 3.3, hdr=True, trans="fade", trans_dur=0.40, mute=True),
    clip("05-19/IMG_5938.MOV", 58.0, 4.4, hdr=True, trans="fade", trans_dur=0.40, mute=True,
         caption=("聖巴托洛買・紅蔥頭教堂  |  ST. BARTHOLOMÄ", 2.6)),
    clip(ph("d6_koenigssee_church.jpg"), 0.0, 3.0, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d6_card_koenigssee_bench.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("國王湖・阿爾卑斯峽灣  |  KÖNIGSSEE FJORD", 2.4)),
    clip(ph("d6_card_koenigssee_heart.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d6_diptych_couple_saltmine.jpg"), 0.0, 2.9, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),

    clip(ph("d6_salzburg_sunset.jpg"), 0.0, 3.0, hdr=False, trans="fadeblack", trans_dur=0.40, zoom=True, mute=True,
         exposure=EUROPE_GRADE, caption=("薩爾斯堡・暮色河畔  |  SALZBURG, AUSTRIA", 2.4)),
    clip(ph("d7_card_mirabell_tunnel.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d7_mirabell_pegasus.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d7_diptych_salzburg_oldtown.jpg"), 0.0, 2.8, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(ph("d7_card_fortress_couple.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip("05-20/IMG_6102.MOV", 2.0, 3.3, hdr=True, trans="none", mute=True,
         caption=("薩爾斯堡要塞 ＆ 薩爾察赫河  |  HOHENSALZBURG FORTRESS", 2.5)),
    clip(ph("d7_salzburg_nockerl.jpg"), 0.0, 2.3, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),

    # ===== ACT V：維也納皇宮與圓舞曲終章（05/21–05/22）=====
    clip(vid("v_d8_vienna_stephans_hofburg.mov"), 0.0, 3.8, hdr=False, trans="fadeblack", trans_dur=0.45, mute=True,
         caption=("維也納・聖史蒂芬大教堂 ＆ 霍夫堡  |  VIENNA · STEPHANSDOM & HOFBURG", 2.8)),
    clip(ph("d8_schonbrunn_palace.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE,
         caption=("熊布朗宮・皇室花園  |  SCHÖNBRUNN PALACE", 2.5)),
    clip(ph("d8_schonbrunn_gallery.jpg"), 0.0, 2.8, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d8_schonbrunn_gloriette.jpg"), 0.0, 2.8, hdr=False, trans="fade", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE),
    clip(ph("d8_card_schonbrunn_roses.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d8_card_schonbrunn_carriage.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d8_hundertwasser.jpg"), 0.0, 2.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE,
         caption=("維也納・百水公寓  |  HUNDERTWASSERHAUS", 2.2)),

    clip(ph("d9_belvedere_palace.jpg"), 0.0, 2.8, hdr=False, trans="fadeblack", trans_dur=0.40, zoom=True, mute=True,
         exposure=PHOTO_GRADE, caption=("美景宮・克林姆《吻》 ＆ 中央咖啡館  |  BELVEDERE & CAFÉ CENTRAL", 2.8)),
    clip(ph("d9_belvedere_marble.jpg"), 0.0, 2.6, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d9_diptych_klimt_cafe.jpg"), 0.0, 3.0, hdr=False, trans="smoothleft", trans_dur=0.40,
         zoom=False, mute=True),
    clip(ph("d9_card_belvedere_family.jpg"), 0.0, 3.5, hdr=False, trans="none", zoom=True, mute=True, exposure=PHOTO_GRADE),
    clip(ph("d9_belvedere_reflection_close.jpg"), 0.0, 4.2, hdr=False, trans="fade", trans_dur=0.50, zoom=True, mute=True,
         exposure=EUROPE_GRADE),
    clip(ph("outro_card_169.jpg"), 0.0, 4.4, hdr=False, trans="fadeblack", trans_dur=0.50, zoom=False, mute=True),
]

BGM_MAIN = "tchaikovsky-sleeping-beauty-waltz_MkeNh44_.mp3"

PROJECT = ThemeProject(
    theme_id="austria_czechia_2025",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "Instrumental Music",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="vertical_stamp",
    title_main="奧捷德・夢幻九日",
    title_badge="布拉格・哈修塔特・國王湖・維也納",
    title_seal="歐",
    title_accent_rgba=(214, 174, 102, 255),
    title_sub="AUSTRIA · CZECHIA · BAVARIA  |  MAY 2025",
    outro_text="",
    bar_h=0,
    caption_bg_alpha=240,
    caption_font_scale=1.06,
    intro_dim_alpha=0.46,
    fade_in_sec=0.80,
    title_fade_out_start=3.30,
    title_fade_out_sec=0.80,
    outro_black_hold_sec=0.0,
    outro_dur_sec=2.30,
    outro_fade_in_sec=0.45,
    outro_fade_out_sec=0.85,
    fade_out_sec=1.80,
    color_grade=EUROPE_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.10,"
        "colorbalance=rs=0.010:gs=0.002:bs=-0.004:rh=0.015:bh=-0.006"
    ),
    editions={
        "short": EditionSpec(
            name="2025 奧捷德夢幻九日行（4K 60fps 紀錄片完整版）",
            output_stem="austria-czechia-2025",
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
                title="2025 奧捷德夢幻九日行 4K 60fps｜布拉格・庫倫洛夫・哈修塔特晨霧・國王湖・薩爾斯堡・維也納熊布朗宮",
                description=(
                    "記錄 2025 年 5 月 14 日至 22 日的奧捷德九日經典之旅（iPhone 16 Pro 4K HDR 實拍 ＋ Sony A7C / A7 IV 零裁切寫真混剪）。\n"
                    "從卡羅維瓦利溫泉迴廊啟程，漫步布拉格老城廣場與查理大橋藍調夜色、聖維特主教座堂與伏爾塔瓦河遊船；\n"
                    "轉往童話紅瓦小鎮庫倫洛夫與中世紀變裝晚宴；駛入奧地利湖區迎接哈修塔特彩虹與晨霧日出、聖沃夫岡湖畔天鵝；\n"
                    "搭船探訪德國國王湖與紅蔥頭教堂；再走過薩爾斯堡米拉貝爾花園與要塞；\n"
                    "最後在維也納聖史蒂芬大教堂、熊布朗宮、百水公寓與美景宮克林姆《吻》中，伴隨柴可夫斯基《睡美人》圓舞曲畫下優雅句點。"
                ),
                tags=[
                    "奧捷旅遊",
                    "布拉格",
                    "庫倫洛夫",
                    "哈修塔特",
                    "國王湖",
                    "薩爾斯堡",
                    "維也納",
                    "熊布朗宮",
                    "美景宮",
                    "歐洲旅遊",
                    "4K60fps",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_1_2025奧捷之旅_哈修塔特晨霧.jpg",
                recording_date="2025-05-14",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2025奧捷之旅_哈修塔特晨霧.jpg",
            src_file=ph("hero_hallstatt_dawn.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  HALLSTATT  ·  9 DAYS",
            main_title="奧捷德・夢幻九日",
            sub_title="布拉格 × 庫倫洛夫 × 哈修塔特 × 國王湖 × 維也納",
            en_footer="AUSTRIA · CZECHIA · BAVARIA  ·  MAY 2025",
            accent_rgba=(214, 174, 102, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2025奧捷之旅_國王湖教堂.jpg",
            src_file=ph("d6_koenigssee_church.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="4K 60P  ·  KÖNIGSSEE  ·  BAVARIA",
            main_title="歐洲童話九日紀",
            sub_title="紅蔥頭教堂 × 查理大橋 × 熊布朗宮 × 美景宮",
            en_footer="ST. BARTHOLOMÄ  ·  MAY 2025",
            accent_rgba=(138, 204, 186, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
