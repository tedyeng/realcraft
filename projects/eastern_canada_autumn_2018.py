#!/usr/bin/env python3
"""
主題專案檔：2018 加東賞楓十四日旅遊紀錄片 (projects/eastern_canada_autumn_2018.py)

嚴格依據 2018/09/26–10/09 實際拍攝素材編排（1,242 張 JPG ＋ 82 張「相機會壞掉系列」合照
＋ 118 支 4K 實拍影片 ＋ 5 支 4K+ 縮時攝影）：
  - 全片採六章節長篇紀錄片架構，每個章節皆有專屬 4K 章節開場畫面（`chapter_card_01..06_*.png`）。
  - 全片啟用統一暖灰浮雕邊框與人物零裁切保護（`bar_h=0`, `person_safe=True`, `motion="floating_card"`）：
    所有人物照、雙人合照、直式照片、高塔與教堂尖頂均 100% 完整保留原圖，絕不裁切到人。
  - 五支 4K+ 縮時皆於算圖前轉為 Rec.709 3840x2160 中繼檔（解決原生 `bt2020c` 標籤相容問題），
    並固定設定 `zoom=False` 確保定點縮時穩定無跳格。
  - 全片統一溫暖原聲秋日配樂（由 `tools/build_eastern_canada_2018_score.py` 建置，總長約 8 分 21 秒；每首來源曲長皆大於段落長度，零循環重播）：
      - Ch 01（多倫多）：`audiojungle-26423410-inspiring-indie-folk/1. Inspiring Folk - Main version.mp3`（溫暖獨立民謠木吉他）
      - Ch 02（尼加拉瀑布）：`audiojungle-10631243-this-amazing-world/This Amazing World 1.wav`（開闊明亮電影旅拍風）
      - Ch 03（魁北克古城）：`audiojungle-19194476-the-folk/The Folk.wav`（溫暖原聲木吉他民謠）
      - Ch 04（楓紅公路與峽谷）：`audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/Inspiring and Uplifting Acoustic Travel Upbeat Background_01.WAV`（公路旅行原聲民謠）
      - Ch 05a（蒙特婁聖母大教堂與燭火）：`Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Intro Version.wav`（靜謐鋼琴與大提琴）
      - Ch 05b（尚塔隆市場、酒莊與翠湖山莊）：`audiojungle-19681308-be-inspired/Be Inspired 2.wav`（溫柔鋼琴起手，自然推升至纜車與山頂秋湖大景）
      - Ch 06（千島湖、京士頓與終章）：`audiojungle-27233304-emotional-elegant-inspiring-music/Emotional Elegant Piano and Strings Main.wav`（溫柔鋼琴與輕弦樂，尾音對齊 `08:16` 自然收束）
      - 現場水聲（尼加拉瀑布、聖安妮峽谷）：混入母帶作為 `-34 LUFS` 柔和環境點綴，含 `1.0s` `qsin` 淡入淡出與配樂 `-2.0 dB` 閃避。

執行方式：
  .venv/bin/python projects/eastern_canada_autumn_2018.py --preflight
  .venv/bin/python projects/eastern_canada_autumn_2018.py --edition full --preview --sync-doc --review
  .venv/bin/python projects/eastern_canada_autumn_2018.py --edition full --thumbnails --sync-doc --clean-cache
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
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

PHOTO_SOURCE_ROOT = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2018" / "加東賞楓"),
    )
)
VIDEO_SOURCE_ROOT = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2018" / "加東賞楓"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_eastern_canada_2018"
TL_STAGE_DIR = PHOTO_STAGE_DIR / "timelapses"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "eastern_canada_autumn_2018_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))
DEFAULT_MUSIC_DIR = PHOTO_STAGE_DIR

TL_PREP_SCRIPT = REPO_ROOT / "tools" / "prepare_eastern_canada_2018_timelapses.py"
CARD_GEN_SCRIPT = REPO_ROOT / "tools" / "generate_eastern_canada_2018_chapter_cards.py"
SCORE_BUILDER = REPO_ROOT / "tools" / "build_eastern_canada_2018_score.py"
CUSTOM_SCORE_PATH = PHOTO_STAGE_DIR / "eastern_canada_2018_score.wav"

BGM_MAIN = "eastern_canada_2018_score.wav"

# 溫潤通透的加東楓紅電影調色
AUTUMN_GRADE = (
    "eq=gamma=1.01:contrast=1.04:saturation=1.06,"
    "colorbalance=rs=0.010:gs=0.002:bs=-0.006:rh=0.008:bh=-0.004"
)


def ph(name: str) -> str:
    return str(PHOTO_STAGE_DIR / name)


def tl(name: str) -> str:
    return str(TL_STAGE_DIR / name)


def vid(relpath: str) -> str:
    return str(VIDEO_SOURCE_ROOT / relpath)


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "floating_card",
    trans: str = "fade",
    trans_dur: float = 0.42,
    card_theme: str = "warm_slate",
    motion_amount: float = 0.028,
) -> dict:
    """建立統一暖灰浮雕邊框、確保人物與建築零裁切的靜態照片分鏡。"""
    eff_td = trans_dur if trans != "none" else 0.0
    cap_dur = round(max(2.9, dur - eff_td - 0.14), 2) if caption else 0.0
    return clip(
        ph(filename),
        0.0,
        dur=dur,
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        motion=motion,
        motion_ease="linear",
        motion_amount=motion_amount,
        person_safe=True,
        card_theme=card_theme,
        ambient=0.0,
    )


def _chapter(card_png: str, dur: float = 3.6) -> dict:
    """專屬 4K 章節開場畫面（由 fadeblack 銜接上一章節）。"""
    return clip(
        ph(card_png),
        0.0,
        dur=dur,
        caption=None,
        trans="fade",
        trans_dur=0.35,
        motion="push_in",
        motion_ease="linear",
        motion_amount=0.020,
        card_theme="warm_slate",
        ambient=0.0,
    )


def _v(
    relpath: str,
    start: float,
    dur: float,
    *,
    caption: str = "",
    trans: str = "none",
    trans_dur: float = 0.45,
    ambient: float = 0.0,
    is_timelapse: bool = False,
) -> dict:
    """建立 4K 實拍影片或 Rec.709 縮時分鏡（縮時固定 zoom=False 防跳格）。"""
    eff_td = trans_dur if trans != "none" else 0.0
    cap_dur = round(max(2.9, dur - eff_td - 0.14), 2) if caption else 0.0
    src = tl(relpath) if is_timelapse else vid(relpath)
    return clip(
        src,
        start,
        dur=dur,
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        zoom=False,
        ambient=ambient,
        mute=(ambient <= 0.0),
    )


FULL_CLIPS = [
    # ═══════════════════════════════════════════════════════════════════════
    # OPENING HERO — 多倫多天際線黃昏至紫光藍調縮時 (X-T2)
    # ═══════════════════════════════════════════════════════════════════════
    _v(
        "tl_01_toronto_xt2_opening.mp4",
        0.0,
        5.8,
        caption="",
        trans="fadeblack",
        trans_dur=0.90,
        is_timelapse=True,
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # CHAPTER 01 — 多倫多 · 天際線序曲 (09/26)
    # ═══════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_01_toronto.png", 3.6),
    _p("01_toronto_hero_skyline.jpg", 3.8, caption="多倫多港畔・遠眺安大略湖畔天際線  |  TORONTO  ·  HARBOURFRONT SKYLINE", trans="none"),
    _p("02_toronto_union_station.jpg", 3.4, caption="聯合車站大廳・宏偉拱頂與旅程起點  |  TORONTO  ·  UNION STATION", trans="none"),
    _p("03_toronto_ttc_pass.jpg", 2.9, caption="TTC 一日券・啟動多倫多城市漫步  |  TORONTO  ·  TTC DAY PASS", trans="none"),
    _p("04_toronto_casa_loma_up.jpg", 3.5, caption="卡薩羅馬古堡・藍天下的石造尖塔  |  TORONTO  ·  CASA LOMA", trans="fade"),
    _p("05_toronto_casa_loma_fountain.jpg", 3.6, caption="古堡花園噴泉・宛如置身歐洲莊園  |  CASA LOMA  ·  FOUNTAIN GARDEN", trans="none"),
    _p("06_toronto_casa_loma_library.jpg", 3.6, caption="卡薩羅馬書房・溫潤木質與水晶吊燈  |  CASA LOMA  ·  GRAND LIBRARY", trans="fade"),
    _p("07_toronto_casa_loma_glass.jpg", 3.4, caption="溫室彩繪穹頂・陽光灑落百年玻璃花房  |  CASA LOMA  ·  CONSERVATORY", trans="none"),
    _p("08_toronto_uoft_bench.jpg", 3.7, caption="多倫多大學・樹蔭長椅下的秋日微笑  |  U OF T  ·  CAMPUS STROLL", trans="none"),
    _p("09_toronto_uoft_college.jpg", 3.6, caption="大學學院・石砌古樓與開闊綠茵草地  |  U OF T  ·  UNIVERSITY COLLEGE", trans="none"),
    _p("10_toronto_uoft_tower.jpg", 3.3, caption="陣亡將士紀念塔・晴空下的經典地標  |  U OF T  ·  SOLDIERS' TOWER", trans="none"),
    _p("11_toronto_uoft_lawn.jpg", 3.5, caption="多倫多大學・張開雙臂擁抱晴朗秋風  |  U OF T  ·  SUNNY LAWN", trans="none"),
    _p("12_toronto_cn_tower_up.jpg", 3.3, caption="仰望 CN 塔・摩天大樓間的雲端針尖  |  TORONTO  ·  CN TOWER", trans="none"),
    _p("13_toronto_cn_tower_portrait.jpg", 3.4, caption="CN 塔草坪・仰拍與地標的趣味合影  |  TORONTO  ·  CN TOWER VIEW", trans="none"),
    _p("14_toronto_cn_tower_couple.jpg", 3.5, caption="多倫多午後・相機與城市地標同框  |  TORONTO  ·  TRAVEL MEMORY", trans="none"),
    _v("tl_02_toronto_gr.mp4", 0.0, 5.2, caption="中央島湖畔・GR 視角下的流雲天際線  |  TORONTO ISLAND  ·  GR TIMELAPSE", trans="fade", trans_dur=0.50, is_timelapse=True),
    _p("15_toronto_skyline_sunset.jpg", 3.7, caption="湖畔日落・晚霞輕撫城市輪廓  |  LAKE ONTARIO  ·  GOLDEN HOUR", trans="fade"),
    _v("tl_03_toronto_xt2_night.mp4", 0.0, 5.6, caption="華燈初上・紫光點亮的 CN 塔夜色縮時  |  TORONTO  ·  BLUE HOUR TO NIGHT", trans="fade", trans_dur=0.50, is_timelapse=True),
    _p("16_toronto_skyline_night.jpg", 4.0, caption="多倫多夜景・倒映湖面的璀璨燈火  |  TORONTO  ·  NIGHT SKYLINE", trans="fadeblack", trans_dur=0.90),

    # ═══════════════════════════════════════════════════════════════════════
    # CHAPTER 02 — 尼加拉瀑布 · 雷鳴水霧 (09/27 – 09/28 AM)
    # ═══════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_02_niagara.png", 3.6),
    _p("17_niagara_sunrise_hotel.jpg", 3.5, caption="尼加拉晨曦・金橘朝霞映照玻璃帷幕  |  NIAGARA FALLS  ·  SUNRISE", trans="none"),
    _p("18_niagara_incline_railway.jpg", 3.3, caption="瀑布斜坡纜車・緩步下行靠近轟鳴水牆  |  NIAGARA  ·  INCLINE RAILWAY", trans="none"),
    _p("19_niagara_horseshoe_wide.jpg", 3.9, caption="馬蹄瀑布全景・萬馬奔騰的碧綠水幕  |  HORSESHOE FALLS  ·  PANORAMA", trans="none"),
    _v("09-27/C0006.MP4", 6.0, 5.4, caption="霍恩布洛爾遊船・紅衣旅人駛入水霧核心  |  HORNBLOWER CRUISE  ·  4K", trans="none", ambient=0.0),
    _v("09-27/C0007.MP4", 2.0, 5.0, caption="水簾洞隧道・置身瀑布背後的震撼視野  |  JOURNEY BEHIND THE FALLS", trans="none", ambient=0.0),
    _p("20_niagara_behind_falls_tunnel.jpg", 3.5, caption="水幕洞口・光影剪影與漫天飛沫  |  BEHIND THE FALLS  ·  TUNNEL", trans="none"),
    _v("09-27/C0011.MP4", 12.0, 5.4, caption="碧綠奔流・每秒數千噸傾瀉而下的壯闊  |  HORSESHOE FALLS  ·  TORRENT", trans="none", ambient=0.0),
    _p("21_niagara_boats_mist.jpg", 3.5, caption="水霧之間・美國瀑布與穿梭遊船  |  AMERICAN FALLS  ·  MIST", trans="none"),
    _p("22_niagara_dog_overlook.jpg", 3.5, caption="觀景台暖心一幕・旅人與小狗共賞瀑布  |  NIAGARA  ·  OVERLOOK", trans="none"),
    _p("23_niagara_portrait_falls.jpg", 3.7, caption="瀑布欄畔・伴著水聲留下晴朗側寫  |  NIAGARA FALLS  ·  PORTRAIT", trans="none"),
    _p("24_niagara_skylon_view.jpg", 3.6, caption="史凱隆塔視野・俯瞰雙瀑布與彩虹橋  |  SKYLON TOWER  ·  AERIAL VIEW", trans="none"),
    _p("25_niagara_poutine.jpg", 3.1, caption="道地美食・熱騰騰肉汁起司薯條 Poutine  |  CANADA  ·  CLASSIC POUTINE", trans="none"),
    _p("26_niagara_skylon_night.jpg", 3.7, caption="藍調尼加拉・夜色中的史凱隆塔與水霧  |  NIAGARA  ·  BLUE HOUR", trans="fade"),
    _v("tl_04_niagara_night.mp4", 0.0, 6.2, caption="光影幻變・青藍與紅光交織的瀑布夜縮時  |  NIAGARA ILLUMINATION  ·  TIMELAPSE", trans="fade", trans_dur=0.50, is_timelapse=True),
    _p("27_niagara_falls_illuminated.jpg", 3.9, caption="七彩水幕・夜晚依然沸騰的震撼奇景  |  NIAGARA FALLS  ·  NIGHT LIGHTS", trans="none"),
    _p("28_niagara_morning_clouds.jpg", 3.6, caption="翌日破曉・晨霧繚繞的河流與曙光  |  NIAGARA  ·  MISTY DAWN", trans="fade"),
    _p("29_niagara_golden_mist.jpg", 4.2, caption="金色水霧・告別尼加拉的夢幻晨光  |  NIAGARA FALLS  ·  GOLDEN MIST", trans="fadeblack", trans_dur=0.90),

    # ═══════════════════════════════════════════════════════════════════════
    # CHAPTER 03 — 魁北克古城 · 芳堤娜之夜 (09/28 PM – 09/29)
    # ═══════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_03_quebec.png", 3.6),
    _p("30_quebec_frontenac_bastion.jpg", 3.9, caption="魁北克古城・遠眺矗立崖上的芳堤娜城堡  |  CHATEAU FRONTENAC  ·  QUEBEC", trans="none"),
    _p("31_quebec_frontenac_couple_grass.jpg", 4.0, caption="堡壘公園草坡・與城堡和河港的悠閒合照  |  BASTION DE LA REINE  ·  COUPLE", trans="none"),
    _p("32_quebec_frontenac_couple_v.jpg", 3.6, caption="經典視角・藍天下依偎的古城留影  |  QUEBEC CITY  ·  PORTRAIT", trans="none"),
    _p("33_quebec_arms_open.jpg", 3.5, caption="張開雙臂・擁抱聖羅倫斯河畔的微風  |  QUEBEC  ·  SUNNY TERRACE", trans="none"),
    _p("34_quebec_shadow_trio.jpg", 3.2, caption="綠茵剪影・草地上的歡樂舉手影子  |  PLAINS OF ABRAHAM  ·  SHADOWS", trans="none"),
    _p("35_quebec_city_hall.jpg", 3.3, caption="魁北克市政廳・飄揚於銅頂之上的楓葉旗  |  QUEBEC  ·  CITY HALL", trans="none"),
    _p("36_quebec_petit_champlain_dusk.jpg", 3.8, caption="小香普蘭街・華燈點亮的法式石板巷弄  |  PETIT-CHAMPLAIN  ·  DUSK", trans="none"),
    _p("37_quebec_beer_couple.jpg", 3.6, caption="古城乾杯・露天座的冰涼生啤酒時光  |  OLD QUEBEC  ·  CHEERS", trans="none"),
    _p("38_quebec_frontenac_bluehour.jpg", 4.0, caption="藍調城堡・宛如童話書頁裡的夜色  |  CHATEAU FRONTENAC  ·  BLUE HOUR", trans="none"),
    _p("39_quebec_tourny_fountain.jpg", 3.4, caption="圖爾尼噴泉・古城門前的優雅水景  |  FONTAINE DE TOURNY", trans="none"),
    _p("40_quebec_st_jean_gate.jpg", 3.5, caption="聖約翰城門・穿越北美唯一完整古城牆  |  PORTE SAINT-JEAN", trans="none"),
    _p("41_quebec_frontenac_lobby.jpg", 3.5, caption="芳堤娜大廳・金碧輝煌的復古木質長廊  |  CHATEAU FRONTENAC  ·  LOBBY", trans="none"),
    _p("42_quebec_notre_dame_interior.jpg", 3.7, caption="魁北克聖母聖殿・莊嚴璀璨的金色祭壇  |  NOTRE-DAME DE QUEBEC", trans="none"),
    _p("43_quebec_harpist.jpg", 3.6, caption="街頭豎琴師・雨傘下流淌的浪漫樂章  |  OLD QUEBEC  ·  STREET MUSIC", trans="none"),
    _p("44_quebec_street_couple.jpg", 3.7, caption="小香普蘭街・牽手漫步在異國秋色裡  |  PETIT-CHAMPLAIN  ·  COUPLE", trans="none"),
    _p("45_quebec_red_door.jpg", 3.4, caption="紅門石牆・街角最上鏡的童話小屋  |  OLD QUEBEC  ·  RED DOOR", trans="none"),
    _p("46_quebec_christmas_shop.jpg", 3.4, caption="全年聖誕商店・琳瑯滿目的節慶吊飾  |  BOUTIQUE DE NOEL", trans="none"),
    _v("09-29/C0022.MP4", 2.0, 4.6, caption="彩虹水柱南瓜・秋日限定的可愛街景  |  QUEBEC  ·  AUTUMN FOUNTAIN", trans="none"),
    _p("47_quebec_vintage_truck.jpg", 3.4, caption="復古老爺貨車・萬聖節市集裡的時光記憶  |  OLD QUEBEC  ·  VINTAGE TRUCK", trans="none"),
    _v("09-29/C0029.MP4", 4.0, 4.8, caption="聖羅倫斯河渡輪・駛向對岸李維斯港  |  LEVIS FERRY  ·  ST. LAWRENCE", trans="none"),
    _p("48_quebec_alley_night_v.jpg", 3.6, caption="巷弄仰望・暖燈盡頭巍峨的城堡剪影  |  QUEBEC  ·  NIGHT ALLEY", trans="none"),
    _v("tl_05_frontenac_levis.mp4", 0.0, 6.4, caption="李維斯對岸・郵輪與城堡點燈黃昏縮時  |  CHATEAU FRONTENAC  ·  LEVIS TIMELAPSE", trans="fade", trans_dur=0.50, is_timelapse=True),
    _p("49_quebec_levis_night.jpg", 4.1, caption="河畔倒影・此行最難忘的魁北克之夜  |  QUEBEC CITY  ·  NIGHT REFLECTION", trans="fadeblack", trans_dur=0.90),

    # ═══════════════════════════════════════════════════════════════════════
    # CHAPTER 04 — 楓紅公路與自然奇景 (09/30 – 10/01)
    # ═══════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_04_maple_road.png", 3.6),
    _p("50_maple_dawn_plains.jpg", 3.6, caption="破曉草原・金色朝陽灑落靜謐起伏綠丘  |  QUEBEC  ·  GOLDEN DAWN", trans="none"),
    _p("51_maple_road_curve.jpg", 3.8, caption="紅葉公路・駛入層林盡染的秋色隧道  |  AUTUMN DRIVE  ·  MAPLE ROAD", trans="none"),
    _p("52_maple_pond_reflection.jpg", 3.7, caption="池畔倒影・紅黃楓葉與木屋靜立水面  |  ILE D'ORLEANS  ·  REFLECTION", trans="none"),
    _p("53_maple_highway_hill.jpg", 3.6, caption="天際公路・筆直延伸進斑斕山巒  |  QUEBEC  ·  FOLIAGE HIGHWAY", trans="none"),
    _p("54_maple_stream_gold.jpg", 3.5, caption="山間金溪・秋葉點綴潺潺清流  |  AUTUMN STREAM  ·  GOLDEN LEAVES", trans="none"),
    _p("55_orchard_cider_donut.jpg", 3.2, caption="現炸肉桂蘋果甜甜圈・咬下滿滿秋日香氣  |  ORCHARD  ·  CIDER DONUT", trans="none"),
    _p("56_orchard_apple_arms.jpg", 3.5, caption="奧爾良島果園・滿樹結實纍纍的紅蘋果  |  APPLE PICKING  ·  ILE D'ORLEANS", trans="none"),
    _p("57_orchard_pumpkins.jpg", 3.4, caption="南瓜田畔・橘紅交織的豐收季節  |  PUMPKIN PATCH  ·  AUTUMN HARVEST", trans="none"),
    _p("58_ste_anne_basilica_fountain.jpg", 3.8, caption="聖安妮大教堂・雙塔噴泉與滿園秋意  |  SAINTE-ANNE-DE-BEAUPRE", trans="none"),
    _p("59_ste_anne_couple_v.jpg", 3.6, caption="教堂前合照・秋日晴空下的燦爛笑顏  |  SAINTE-ANNE  ·  COUPLE", trans="none"),
    _p("60_ste_anne_mosaic_dome.jpg", 3.5, caption="馬賽克穹頂・金色光芒照耀百年聖殿  |  BASILICA  ·  MOSAIC DOME", trans="none"),
    _p("61_ste_anne_red_maple.jpg", 3.7, caption="紅楓映尖塔・藍天白雲下的絕美構圖  |  SAINTE-ANNE  ·  RED MAPLE", trans="none"),
    _p("62_canyon_bridge_couple.jpg", 3.7, caption="聖安妮峽谷吊橋・並肩走過水霧與松林  |  CANYON SAINTE-ANNE  ·  BRIDGE", trans="none"),
    _v("10-01/C0031.MP4", 3.0, 4.8, caption="峽谷激流・秋日陽光下的奔騰溪水  |  CANYON SAINTE-ANNE  ·  RAPIDS", trans="none", ambient=0.0),
    _p("63_canyon_falls_portrait.jpg", 3.5, caption="觀瀑平台・紅外套與白浪相映成趣  |  CANYON SAINTE-ANNE  ·  FALLS", trans="none"),
    _v("10-01/C0038.MP4", 2.0, 4.8, caption="峽谷飛瀑・切開古老花崗岩的驚人氣勢  |  CANYON SAINTE-ANNE  ·  WATERFALL", trans="none", ambient=0.0),
    _p("64_canyon_waterfall.jpg", 3.5, caption="岩壁深潭・純淨清冽的山林水勢  |  CANYON SAINTE-ANNE  ·  GORGE", trans="none"),
    _p("65_jacques_cartier_river.jpg", 3.9, caption="傑克卡地亞國家公園・壯麗倒映的秋色河谷  |  JACQUES-CARTIER PARK", trans="none"),
    _p("66_jacques_cartier_couple.jpg", 3.8, caption="河畔合影・群山與紅葉為背景的紀念  |  JACQUES-CARTIER  ·  COUPLE", trans="none"),
    _p("67_mont_ste_anne_gold.jpg", 3.6, caption="聖安妮山・漫山遍野鋪滿金黃秋葉  |  MONT-SAINTE-ANNE  ·  GOLD", trans="none"),
    _v("tl_06_frontenac_bastion.mp4", 0.0, 6.2, caption="重返堡壘公園・夕照城堡與聖羅倫斯河縮時  |  FRONTENAC  ·  BASTION TIMELAPSE", trans="fade", trans_dur=0.50, is_timelapse=True),
    _p("68_quebec_bastion_dusk.jpg", 4.0, caption="告別魁北克・暮色籠罩的童話城郭  |  QUEBEC CITY  ·  FAREWELL DUSK", trans="fadeblack", trans_dur=0.90),

    # ═══════════════════════════════════════════════════════════════════════
    # CHAPTER 05 — 蒙特婁與翠湖山莊 (10/02 – 10/05)
    # ═══════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_05_montreal_tremblant.png", 3.6),
    _p("69_via_rail_train.jpg", 3.3, caption="VIA 國鐵列車・悠閒駛向法語大城蒙特婁  |  VIA RAIL  ·  TO MONTREAL", trans="none"),
    _p("70_montreal_station_skylight.jpg", 3.3, caption="車站穹頂天窗・優雅對稱的古典建築  |  QUEBEC  ·  GARE DU PALAIS", trans="none"),
    _p("71_montreal_notre_dame_wide.jpg", 4.0, caption="蒙特婁諾特丹聖母大教堂・璀璨寶藍星空  |  NOTRE-DAME BASILICA", trans="none"),
    _p("72_montreal_stained_glass.jpg", 3.4, caption="百年彩繪玻璃・細訴城市歷史的斑斕光影  |  NOTRE-DAME  ·  STAINED GLASS", trans="none"),
    _p("73_montreal_maple_leaf_eye.jpg", 3.6, caption="拾起紅葉・指尖遮眼的俏皮秋日寫真  |  OLD MONTREAL  ·  MAPLE LEAF", trans="none"),
    _p("74_montreal_candles.jpg", 3.3, caption="祈願燭火・靜謐教堂裡溫暖搖曳的微光  |  MONTREAL  ·  CANDLELIGHT", trans="none"),
    _p("75_montreal_mary_queen_dome.jpg", 3.6, caption="瑪麗世界女王主教座堂・宏偉壁畫圓頂  |  MARY QUEEN OF THE WORLD", trans="none"),
    _p("76_montreal_notre_dame_night.jpg", 3.8, caption="兵器廣場夜色・寶藍燈光映照雙塔立面  |  PLACE D'ARMES  ·  NIGHT", trans="none"),
    _p("77_montreal_market_berries.jpg", 3.3, caption="尚塔隆市場・色彩繽紛的新鮮莓果攤位  |  JEAN-TALON MARKET", trans="none"),
    _p("78_montreal_market_bakery.jpg", 3.2, caption="手工烘焙坊・剛出爐的酥香可頌與麵包  |  PREMIERE MOISSON  ·  BAKERY", trans="none"),
    _p("79_winery_barn.jpg", 3.5, caption="鄉間酒莊・充滿秋意的木造穀倉與橡木桶  |  LE MAS DES PATRIOTES", trans="none"),
    _p("80_winery_wine_couple.jpg", 3.7, caption="紅酒微醺・舉杯慶祝難忘的加拿大之旅  |  WINERY  ·  TOAST", trans="none"),
    _p("81_winery_bread_bowl.jpg", 3.2, caption="法式洋蔥麵包盅・暖胃又滿足的午間饗宴  |  QUEBEC  ·  SOUP BOWL", trans="none"),
    _p("82_winery_goat.jpg", 3.1, caption="莊園小山羊・好奇張望的可愛身影  |  FARM  ·  FRIENDLY GOAT", trans="none"),
    _p("83_montreal_oldport_night.jpg", 3.8, caption="蒙特婁老港・摩天輪與倒影交織的夜色  |  OLD PORT  ·  NIGHT SKYLINE", trans="fade"),
    _v("10-05/C0040.MP4", 1.5, 5.2, caption="翠湖山莊纜車・穿梭在如火焰般的楓紅樹海  |  MONT-TREMBLANT  ·  GONDOLA", trans="none"),
    _p("84_tremblant_gondola_gold.jpg", 3.7, caption="滿山金黃・緩緩升向洛朗山脈之巔  |  MONT-TREMBLANT  ·  GOLDEN ASCENT", trans="none"),
    _v("10-05/C0041.MP4", 4.0, 5.4, caption="登頂俯瞰・群山碧湖與無邊無際的秋色地毯  |  LAURENTIAN MOUNTAINS  ·  4K", trans="none"),
    _p("85_tremblant_lake_fall.jpg", 3.9, caption="絕美秋湖・色彩飽滿到宛如油畫的世界  |  MONT-TREMBLANT  ·  LAKE VIEW", trans="none"),
    _p("86_tremblant_summit_couple.jpg", 3.9, caption="山頂合照・身後是最壯麗的加東楓紅盛景  |  TREMBLANT SUMMIT  ·  COUPLE", trans="none"),
    _p("87_tremblant_red_chair_couple.jpg", 3.9, caption="巨型紅椅・加拿大國家公園經典打卡留念  |  TREMBLANT  ·  RED CHAIR", trans="none"),
    _p("88_tremblant_gondola_couple.jpg", 3.6, caption="彩色纜車・帶著滿滿笑意緩步下山  |  MONT-TREMBLANT  ·  VILLAGE", trans="none"),
    _p("89_tremblant_village.jpg", 3.6, caption="童話小鎮・五彩屋頂點綴於楓林山腳  |  TREMBLANT  ·  PEDESTRIAN VILLAGE", trans="none"),
    _v("10-05/C0057.MP4", 4.0, 5.0, caption="驚喜邂逅・草坪上悠閒覓食的野生小鹿  |  MONT-TREMBLANT  ·  WILD DEER", trans="none"),
    _p("90_tremblant_deer.jpg", 3.5, caption="秋日生靈・溫柔對望的森林訪客  |  MONT-TREMBLANT  ·  DEER", trans="none"),
    _p("91_montreal_downtown_night.jpg", 4.0, caption="皇家山遠眺・繁華燈海下的蒙特婁天際線  |  MONT ROYAL  ·  NIGHT VIEW", trans="fadeblack", trans_dur=0.90),

    # ═══════════════════════════════════════════════════════════════════════
    # CHAPTER 06 — 千島湖、京士頓與終章 (10/06 – 10/09)
    # ═══════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_06_finale.png", 3.6),
    _p("92_kingston_pier_cruise.jpg", 3.5, caption="京士頓碼頭・微霧清晨登上千島湖遊船  |  KINGSTON  ·  CRUISE PIER", trans="none"),
    _v("10-06/C0063.MP4", 2.0, 5.2, caption="千島湖巡航・靜謐水域與紅葉島嶼緩緩掠過  |  THOUSAND ISLANDS  ·  CRUISE", trans="none"),
    _p("93_thousand_islands_cottage.jpg", 3.6, caption="一島一屋・隱藏在秋林裡的夢幻湖畔別墅  |  THOUSAND ISLANDS  ·  COTTAGE", trans="none"),
    _p("94_thousand_islands_window.jpg", 3.6, caption="船艙窗邊・靜靜依偎享受微涼的湖上時光  |  THOUSAND ISLANDS  ·  MOMENT", trans="none"),
    _p("95_kingston_red_trolley.jpg", 3.4, caption="京士頓街景・復古紅色電車穿梭古城石街  |  KINGSTON  ·  RED TROLLEY", trans="none"),
    _p("96_kingston_sign.jpg", 3.2, caption="地標留影・站在 KINGSTON 大字中央微笑  |  KINGSTON  ·  WATERFRONT", trans="none"),
    _p("97_kingston_city_hall.jpg", 3.5, caption="京士頓市政廳・百年石灰岩圓頂建築  |  KINGSTON  ·  CITY HALL", trans="none"),
    _p("98_kingston_maple_reach.jpg", 3.6, caption="滿枝火紅・輕觸頭頂隨風搖曳的楓葉  |  KINGSTON  ·  AUTUMN LEAVES", trans="none"),
    _p("99_kingston_queens_arch.jpg", 3.5, caption="皇后大學・爬滿常春藤與紅楓的石拱門  |  QUEEN'S UNIVERSITY  ·  CAMPUS", trans="none"),
    _p("100_kingston_church_interior.jpg", 3.5, caption="靜謐教堂・柔和光線灑落木質長椅  |  KINGSTON  ·  CATHEDRAL", trans="none"),
    _p("101_distillery_brick_plaza.jpg", 3.6, caption="重返多倫多・紅磚工業風古釀酒廠區  |  TORONTO  ·  DISTILLERY DISTRICT", trans="none"),
    _p("102_distillery_love_couple.jpg", 3.8, caption="LOVE 藝術裝置・為旅程鎖下最甜美的見證  |  DISTILLERY  ·  LOVE SIGN", trans="none"),
    _p("103_distillery_locks.jpg", 3.3, caption="愛情鎖牆・乘載世界各地旅人的祝福  |  DISTILLERY  ·  LOVE LOCKS", trans="none"),
    _v("10-08/GX010893.MP4", 4.0, 5.2, caption="紅磚石街・漫步在充滿藝術氣息的古老巷弄  |  DISTILLERY DISTRICT  ·  WALK", trans="none"),
    _p("104_autumn_feet_leaves.jpg", 3.5, caption="落葉地毯・並肩踩過秋天的金黃與火紅  |  TORONTO  ·  AUTUMN STEPS", trans="none"),
    _p("105_toronto_harbour_twilight.jpg", 3.9, caption="港灣薄暮・霧氣輕籠的靜謐帆船碼頭  |  TORONTO  ·  HARBOUR TWILIGHT", trans="fade"),
    _p("106_toronto_tall_ship_night.jpg", 4.1, caption="夜色桅杆・告別北國秋意的最後一夜  |  TORONTO  ·  FINAL NIGHT", trans="fade"),
    _v("10-09/GX010951.MP4", 18.0, 5.6, caption="啟程返航・窗外藍天見證十四天滿載而歸  |  AIR CANADA  ·  HOMEWARD", trans="fade"),
    _p("107_air_canada_finale.jpg", 6.0, caption="2018 加東賞楓・這段金色秋日永遠留在記憶裡  |  EASTERN CANADA  ·  AUTUMN 2018", trans="fadeblack", trans_dur=1.00),
]


def _compute_chapter_timestamps() -> dict:
    """Compute exact timeline start timestamps for each chapter card and total duration."""
    starts = {}
    card_names = {
        "chapter_card_01_toronto.png",
        "chapter_card_02_niagara.png",
        "chapter_card_03_quebec.png",
        "chapter_card_04_maple_road.png",
        "chapter_card_05_montreal_tremblant.png",
        "chapter_card_06_finale.png",
    }
    cursor = 0.0
    for i, c in enumerate(FULL_CLIPS):
        bn = Path(c["file"]).name
        if bn in card_names:
            starts[bn] = round(cursor, 2)
        dur = float(c["dur"])
        td = float(c["trans_dur"] or 0.0) if c.get("trans", "none") != "none" else 0.0
        if i < len(FULL_CLIPS) - 1:
            cursor += max(0.0, dur - td)
        else:
            cursor += dur
    total_dur = round(cursor + 6.0, 2)
    return {"cards": starts, "total": total_dur}


def ensure_staged_photos() -> None:
    if not PHOTO_MANIFEST_PATH.is_file():
        return
    manifest = json.loads(PHOTO_MANIFEST_PATH.read_text(encoding="utf-8"))
    PHOTO_STAGE_DIR.mkdir(parents=True, exist_ok=True)
    for entry in manifest.get("photos", []):
        dst = PHOTO_STAGE_DIR / entry["staged_name"]
        if dst.is_file() and dst.stat().st_size > 0:
            continue
        src = PHOTO_SOURCE_ROOT / entry["source_relpath"]
        if src.is_file():
            shutil.copy2(src, dst)


def ensure_timelapses() -> None:
    expected = [
        "tl_01_toronto_xt2_opening.mp4",
        "tl_02_toronto_gr.mp4",
        "tl_03_toronto_xt2_night.mp4",
        "tl_04_niagara_night.mp4",
        "tl_05_frontenac_levis.mp4",
        "tl_06_frontenac_bastion.mp4",
    ]
    if all((TL_STAGE_DIR / f).is_file() for f in expected):
        return
    if TL_PREP_SCRIPT.is_file():
        subprocess.run([sys.executable, str(TL_PREP_SCRIPT)], check=True)


def ensure_chapter_cards() -> None:
    expected = [
        "chapter_card_01_toronto.png",
        "chapter_card_02_niagara.png",
        "chapter_card_03_quebec.png",
        "chapter_card_04_maple_road.png",
        "chapter_card_05_montreal_tremblant.png",
        "chapter_card_06_finale.png",
    ]
    if all((PHOTO_STAGE_DIR / f).is_file() for f in expected):
        return
    if CARD_GEN_SCRIPT.is_file():
        subprocess.run([sys.executable, str(CARD_GEN_SCRIPT)], check=True)


def ensure_custom_score() -> None:
    if CUSTOM_SCORE_PATH.is_file() and CUSTOM_SCORE_PATH.stat().st_size > 0:
        return
    if SCORE_BUILDER.is_file():
        ts = _compute_chapter_timestamps()
        cards = ts["cards"]
        total = ts["total"]
        sys.path.insert(0, str(REPO_ROOT / "tools"))
        from build_eastern_canada_2018_score import build_score

        build_score(
            CUSTOM_SCORE_PATH,
            t_ch2=cards.get("chapter_card_02_niagara.png", 72.54),
            t_ch3=cards.get("chapter_card_03_quebec.png", 142.55),
            t_ch4=cards.get("chapter_card_04_maple_road.png", 232.40),
            t_ch5=cards.get("chapter_card_05_montreal_tremblant.png", 318.95),
            t_ch5b=350.85,
            t_ch6=cards.get("chapter_card_06_finale.png", 418.68),
            t_finale_end=495.59,
            total_dur=total,
        )


PROJECT = ThemeProject(
    theme_id="eastern-canada-autumn-2018",
    source_dir=PHOTO_STAGE_DIR,
    music_dir=DEFAULT_MUSIC_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="加東賞楓・十四日紀行",
    title_badge="EASTERN CANADA  ·  AUTUMN 2018",
    title_accent_rgba=(238, 128, 72, 240),
    title_sub="TORONTO · NIAGARA · QUEBEC · MONTREAL  |  2018",
    title_stats=[("DEST", "CANADA"), ("DAYS", "14"), ("SEASON", "AUTUMN")],
    outro_text="TORONTO · NIAGARA · QUEBEC · MONTREAL · TREMBLANT · KINGSTON  ·  2018",
    bar_h=0,
    caption_bg_alpha=236,
    caption_font_scale=1.22,
    intro_dim_alpha=0.38,
    fade_in_sec=1.00,
    title_fade_out_start=4.00,
    title_fade_out_sec=0.90,
    outro_black_hold_sec=6.00,
    outro_dur_sec=4.60,
    outro_fade_in_sec=0.55,
    outro_fade_out_sec=1.80,
    fade_out_sec=2.60,
    color_grade=AUTUMN_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.06:saturation=1.08,"
        "colorbalance=rs=0.012:gs=0.002:bs=-0.006:rh=0.008:bh=-0.004"
    ),
    editions={
        "full": EditionSpec(
            name="2018 加東賞楓十四日旅遊紀錄片（16:9 完整六章節長版）",
            output_stem="eastern-canada-autumn-2018",
            clips=FULL_CLIPS,
            bgm_tracks=[BGM_MAIN],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=False,
            ambient_volume="0.00",
            audio_ramp_sec=1.20,
            bgm_fade_out_sec=5.50,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2018 加東賞楓十四日紀錄片｜多倫多天際線・尼加拉瀑布・魁北克芳堤娜城堡・翠湖山莊・千島湖 (4K)",
                description=(
                    "【正體中文】\n"
                    "記錄 2018 年 9 月 26 日至 10 月 9 日，橫跨安大略與魁北克省的十四天賞楓紀行。\n"
                    "結合 107 張精選照片（含雙人合照零裁切保護）、4K 實拍影片與 5 支 4K+ 縮時攝影，\n"
                    "依六個章節完整呈現多倫多天際線、尼加拉瀑布水霧與夜景、魁北克芳堤娜城堡、"
                    "奧爾良島紅葉公路與聖安妮峽谷、蒙特婁與翠湖山莊金黃秋色、以及千島湖與京士頓終章。"
                ),
                tags=[
                    "加東賞楓",
                    "加拿大旅遊",
                    "多倫多",
                    "尼加拉瀑布",
                    "魁北克古城",
                    "芳堤娜城堡",
                    "翠湖山莊",
                    "蒙特婁",
                    "千島湖",
                    "京士頓",
                    "Eastern Canada",
                    "旅遊紀錄片",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2018加東賞楓.jpg",
                recording_date="2018-09-26",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2018加東賞楓.jpg",
            src_file=ph("31_quebec_frontenac_couple_grass.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="EASTERN CANADA  ·  AUTUMN 2018",
            main_title="加東賞楓",
            sub_title="十四日紀行・楓紅滿城",
            en_footer="TORONTO · NIAGARA · QUEBEC",
            accent_rgba=(248, 178, 118, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    ensure_staged_photos()
    ensure_timelapses()
    ensure_chapter_cards()
    ensure_custom_score()
    run_theme_cli(PROJECT)
