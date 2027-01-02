#!/usr/bin/env python3
"""
主題專案檔：2016 克羅埃西亞、斯洛維尼亞與維也納旅遊紀錄片
(projects/croatia_slovenia_vienna_2016.py)

嚴格依據實際拍攝素材（2016/04/29–05/13，1,975 張照片、7 段 1080p 實拍、2 段 4K 布萊德湖縮時、
1 份杜布羅夫尼克半馬 Garmin GPX）真實時間軸編排，並將 **4/30 Run on the Wall 城牆跑** 與
**5/01 Dubrovnik Half Marathon 21.1KM（含 GPX 軌跡地圖動畫）** 設為全片焦點核心：
  - 開場主標 Hero：十六湖翠綠階梯瀑布與木棧道俯瞰實拍（`05-06/R0680316.MOV`）
  - Chapter 01｜杜布羅夫尼克 · 城牆之跑（04/29–04/30）
  - Chapter 02｜焦點篇章：杜布羅夫尼克半程馬拉松（05/01，含 4K 60fps GPX 軌跡地圖動畫與雨夜挑戰）
  - Chapter 03｜史普利特與十六湖國家公園（05/02–05/06，穿插 4 段十六湖實拍瀑布與自然水聲）
  - Chapter 04｜斯洛維尼亞 · 地底奇觀與布萊德湖（05/07–05/10，穿插洞穴實拍、許願鐘與 2 段 4K 布萊德湖縮時）
  - Chapter 05｜終章：帝國維也納（05/11–05/13，史蒂芬大教堂、霍夫堡、美泉宮與 Figlmüller 炸豬排）

100% 全新未使用四樂章配樂（由 `tools/build_croatia_2016_score.py` 對齊章節轉場合成）：
  1. Movement I–II（Dubrovnik + Run on the Wall + Half Marathon + GPX）：
     `audiojungle-17372429-upbeat-music/wav/Energetic Upbeat Music (long version).wav`
  2. Movement III（Split & Plitvice Lakes National Park）：
     `~/Music/Instrumental Music/propizio-chitarra_fyhsorr_.mp3`
  3. Movement IV（Zagreb, Ljubljana, Caves & Lake Bled）：
     `audiojungle-17141823-epic-three/Epic Three.wav`
  4. Movement V（Lake Bled Timelapses & Imperial Vienna Finale）：
     `audiojungle-23124941-schubert-serenade/Schubert Serenade.wav`（自然樂句收尾）

執行方式：
  .venv/bin/python tools/generate_croatia_2016_chapter_cards.py
  .venv/bin/python tools/build_croatia_2016_score.py
  .venv/bin/python projects/croatia_slovenia_vienna_2016.py --preflight
  .venv/bin/python projects/croatia_slovenia_vienna_2016.py --edition full --preview --sync-doc --review
"""

import json
import os
import shutil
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
        str(Path.home() / "Photos" / "2016" / "Croatia, Slovenia & Vienna Trip"),
    )
)
VIDEO_SOURCE_ROOT = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2016" / "Croatia, Slovenia & Vienna Trip"),
    )
)
TIMELAPSE_ROOT = Path(
    os.environ.get(
        "TIMELAPSE_SOURCE_DIR",
        str(Path.home() / "Videos" / "Timelapse" / "2016"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_croatia_slovenia_vienna_2016"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "croatia_slovenia_vienna_2016_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def ensure_staged_photos() -> None:
    """若本機暫存精選照缺檔，依清單 JSON 從唯讀 NAS 補複製。"""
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


ensure_staged_photos()


def ph(name: str) -> str:
    return str(PHOTO_STAGE_DIR / name)


def vid(rel: str) -> str:
    return str(VIDEO_SOURCE_ROOT / rel)


def tl(name: str) -> str:
    return str(TIMELAPSE_ROOT / name)


# 亞得里亞海至阿爾卑斯清透電影調色
ADRIATIC_GRADE = (
    "eq=gamma=1.01:contrast=1.05:saturation=1.07,"
    "colorbalance=rs=0.004:gs=0.002:bs=-0.004:rh=0.008:bh=-0.002"
)
ALPINE_GRADE = (
    "eq=gamma=1.02:contrast=1.05:saturation=1.08,"
    "colorbalance=rs=-0.004:gs=0.004:bs=0.008:rh=0.004:bh=0.006"
)
CAVE_GRADE = "eq=gamma=1.22:contrast=1.08:brightness=0.03:saturation=1.10"
VIENNA_GRADE = (
    "eq=gamma=1.01:contrast=1.04:saturation=1.05,"
    "colorbalance=rs=0.005:gs=0.002:bs=-0.004:rh=0.006:bh=0.000"
)


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "push_in",
    trans: str = "fade",
    trans_dur: float = 0.45,
    card_theme: str = "alpine_slate",
    exposure: str = ADRIATIC_GRADE,
) -> dict:
    cap_dur = round(max(2.9, dur - trans_dur - 0.14), 2) if caption else 0.0
    return clip(
        ph(filename),
        0.0,
        dur=dur,
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        motion=motion,
        person_safe=True,
        card_theme=card_theme,
        exposure=exposure,
    )


def _v(
    path: str,
    start: float,
    end: float,
    *,
    caption: str = "",
    trans: str = "none",
    trans_dur: float = 0.45,
    zoom: bool = False,
    speed: float | None = None,
    ambient: float = 0.0,
    duck_bgm: float | None = None,
    exposure: str = ADRIATIC_GRADE,
    mts_deinterlace: bool = False,
) -> dict:
    raw_dur = (end - start) / (speed if speed else 1.0)
    eff_dur = raw_dur - (0.5 if mts_deinterlace else 0.0)
    cap_dur = round(max(2.9, eff_dur - trans_dur - 0.14), 2) if caption else 0.0
    kw: dict = {
        "caption": (caption, cap_dur) if caption else None,
        "trans": trans,
        "trans_dur": trans_dur if trans != "none" else None,
        "zoom": zoom,
        "exposure": exposure,
    }
    if speed is not None:
        kw["speed"] = speed
    if ambient > 0.0:
        kw["ambient"] = ambient
        kw["mute"] = False
    else:
        kw["mute"] = True
    if duck_bgm is not None:
        kw["duck_bgm"] = duck_bgm
    return clip(path, start, dur=round(end - start, 2), **kw)


def _chapter(card_png: str, dur: float = 3.6) -> dict:
    return clip(
        ph(card_png),
        0.0,
        dur=dur,
        caption=None,
        trans="fade",
        trans_dur=0.35,
        motion="push_in",
        card_theme="alpine_slate",
    )


# ==============================================================================
# Edition "full"：2016 克羅埃西亞・斯洛維尼亞・維也納五樂章紀錄片
# ==============================================================================
FULL_CLIPS = [
    # ===== OPENING HERO（00:00–00:05.4）：杜布羅夫尼克蘇爾德山高空俯瞰古城主視覺 =====
    _p(
        "00_0429_dubrovnik_hero_aerial.jpg", 5.4,
        trans="none",
        caption="",
        motion="push_in",
        exposure=ADRIATIC_GRADE + ",fade=t=in:st=0:d=0.8",
    ),

    # ════════════════════════════════════════════════════════════════════════
    # CHAPTER 01 — 杜布羅夫尼克 · 城牆之跑 (04/29–04/30)
    # ════════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_01_dubrovnik.png", 3.6),
    _p(
        "01_0429_austrian_arrival.jpg", 3.2,
        caption="4/29 抵達・飛抵亞得里亞海門戶  |  ARRIVAL IN DUBROVNIK",
        trans="fade", trans_dur=0.35,
    ),
    _p(
        "02_0429_dumotion_expo.jpg", 3.2,
        caption="Du Motion 賽事會場・領取號碼布  |  RACE EXPO AT LAZARETI",
        trans="none",
    ),
    _p(
        "03_0429_dumotion_standee_v.jpg", 3.2,
        caption="古城拱門前・賽事紀念打卡  |  DU MOTION 2016 ARCHWAY",
        motion="floating_card", trans="none",
    ),
    _p(
        "04_0429_dubrovnik_oldtown_sea.jpg", 4.0,
        caption="亞得里亞海明珠・紅瓦古城與湛藍海灣  |  OLD TOWN & ADRIATIC SEA",
        trans="none",
    ),
    _p(
        "05_0429_orange_cablecar.jpg", 3.2,
        caption="橘色纜車・攀登蘇爾德山坡  |  DUBROVNIK CABLE CAR ASCENT",
        trans="fade",
    ),
    _p(
        "06_0429_cablecar_view.jpg", 3.8,
        caption="回望紅瓦半島與洛克魯姆島  |  VIEWING LOKRUM & OLD TOWN",
        trans="none",
    ),
    _p(
        "07_0429_srd_couple.jpg", 3.4,
        caption="山頂遠眺・合照留念  |  ABOVE THE PEARL OF THE ADRIATIC",
        motion="floating_card", trans="none",
    ),
    _p(
        "08_0429_srd_sunset_car.jpg", 3.8,
        caption="暮色金光・纜車剪影  |  GOLDEN HOUR ON MOUNT SRĐ",
        motion="pull_out", trans="none",
    ),
    _p(
        "09_0429_old_harbor_bluehour.jpg", 3.8,
        caption="古城舊港・寶藍色夜幕  |  OLD HARBOR AT BLUE HOUR",
        trans="fade",
    ),
    _p(
        "10_0429_st_blaise_night.jpg", 3.4,
        caption="聖布萊斯教堂・暖黃石板街夜色  |  CHURCH OF ST. BLAISE NIGHT",
        trans="fade",
    ),
    _p(
        "11_0430_west_harbor_boat.jpg", 3.4,
        caption="4/30 清晨・西港小舟與堡壘  |  WEST HARBOR MORNING CALM",
        trans="fade",
    ),
    _p(
        "12_0430_lovrijenac_view.jpg", 3.8,
        caption="俯瞰羅維里耶納克堡壘全景  |  FORT LOVRIJENAC OVERLOOK",
        trans="fade",
    ),
    _p(
        "13_0430_wall_cannon_sea.jpg", 3.4,
        caption="古城砲台・凝望無垠海面  |  OLD CANNON OVER THE ADRIATIC",
        trans="fade",
    ),
    _p(
        "14_0430_wall_rooftops_portrait.jpg", 3.2,
        caption="城牆高處・層疊紅屋背景  |  PORTRAIT ABOVE THE ROOFTOPS",
        motion="floating_card", trans="none",
    ),
    _p(
        "15_0430_st_blaise_day.jpg", 3.2,
        caption="陽光下的主廣場・賽前人潮  |  LÜŽA SQUARE BEFORE THE RACE",
        trans="none",
    ),
    _p(
        "16_0430_old_port_sailboats_v.jpg", 3.2,
        caption="舊港帆船・碧海晴空  |  SAILBOATS IN THE OLD PORT",
        motion="floating_card", trans="none",
    ),
    _p(
        "17_0430_wall_bibs_cannon.jpg", 3.4,
        caption="別上號碼布・城牆跑蓄勢待發  |  BIBS PINNED FOR WALL RUN",
        motion="floating_card", trans="none",
    ),
    _p(
        "18_0430_run_medals_v.jpg", 3.2,
        caption="Run on the Wall・紅絲帶獎牌排列  |  FINISHER MEDALS LINEUP",
        motion="floating_card", trans="none",
    ),
    _p(
        "19_0430_run_start_arch.jpg", 3.8,
        caption="Stradun 主街・城牆跑鳴槍起跑  |  START ON STRADUN STREET",
        trans="none",
    ),
    _p(
        "20_0430_run_wall_thumbs.jpg", 3.4,
        caption="踏上百年城牆・海風迎面吹來  |  RUNNING ON ANCIENT WALLS",
        motion="floating_card", trans="none",
    ),
    _p(
        "21_0430_run_wall_gate_v.jpg", 3.2,
        caption="石階門洞・歡呼留影  |  STONE GATEWAY ON THE COURSE",
        motion="floating_card", trans="none",
    ),
    _p(
        "22_0430_run_wall_stride.jpg", 3.6,
        caption="緊貼海崖石垛・大步向前推進  |  STRIDING ALONG THE PARAPET",
        trans="none",
    ),
    _p(
        "23_0430_run_wall_harbor.jpg", 3.4,
        caption="舊港灣與紅屋・賽道最美轉角  |  OLD HARBOR VIEW ON THE RUN",
        motion="floating_card", trans="none",
    ),
    _p(
        "24_0430_run_wall_tower_v.jpg", 3.2,
        caption="閔切塔塔樓下・高舉雙臂  |  PASSING MINČETA TOWER",
        motion="floating_card", trans="none",
    ),
    _p(
        "25_0430_run_finish_couple.jpg", 3.8,
        caption="順利完賽・高掛獎牌笑容滿面  |  RUN ON THE WALL FINISHERS",
        motion="floating_card", trans="none",
    ),
    _p(
        "26_0430_run_finish_trio.jpg", 3.6,
        caption="隊友齊聚終點拱門慶賀  |  TEAM CELEBRATION AT THE FINISH",
        motion="floating_card", trans="none",
    ),
    _p(
        "27_0430_run_pizza_celebration.jpg", 3.4,
        caption="賽後補給・熱騰騰披薩慶功  |  POST-RACE PIZZA REWARD",
        motion="floating_card", trans="none",
    ),
    _p(
        "28_0430_fort_bokar_walls.jpg", 3.6,
        caption="博卡爾堡壘・壯麗弧形城牆  |  FORT BOKAR & SEA WALLS",
        trans="none",
    ),
    _p(
        "29_0430_kayak_emerald.jpg", 3.4,
        caption="岩壁下的碧海獨木舟  |  KAYAKING EMERALD WATERS",
        trans="fade",
    ),
    _p(
        "30_0430_adriatic_sailboat.jpg", 3.6,
        caption="白帆點點・午後的亞得里亞海  |  AFTERNOON SAIL IN DUBROVNIK",
        motion="pull_out", trans="fade",
    ),

    # ════════════════════════════════════════════════════════════════════════
    # CHAPTER 02 — 焦點篇章：杜布羅夫尼克半程馬拉松 (05/01)
    # ════════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_02_half_marathon.png", 3.8),
    _p(
        "31_0501_hm_start_duo_v.jpg", 3.8,
        caption="5/1 半馬日・#100 與 #101 台灣背心出發  |  BIBS #100 & #101 READY",
        motion="floating_card", trans="fade", trans_dur=0.30,
    ),
    _p(
        "32_0501_hm_rain_run.jpg", 4.2,
        caption="細雨中起跑・踏出堅定步伐  |  RACING THROUGH SPRING RAIN",
        motion="push_in", trans="none",
    ),
    _p(
        "33_0501_hm_pirate_ship.jpg", 4.2,
        caption="經過木造帆船・港灣濕潤賽道  |  ALONG GRUZ HARBOR PIER",
        motion="push_in", trans="fade",
    ),
    _p(
        "34_0501_hm_finish_arms.jpg", 4.4,
        caption="重返古城石板路・張臂衝向終點  |  FINAL SPRINT ON STRADUN",
        motion="floating_card", trans="none",
    ),
    _p(
        "35_0501_hm_finish_line_v.jpg", 4.2,
        caption="21.4 公里完賽・榮耀舉手歡呼  |  DUBROVNIK HALF FINISHER",
        motion="floating_card", trans="none",
    ),
    _v(
        ph("dubrovnik_half_marathon_gpx.mp4"), 0.0, 7.0,
        caption="",
        zoom=False, trans="fade", trans_dur=0.35,
    ),
    _p(
        "36_0501_hm_risotto.jpg", 3.2,
        caption="完賽晚餐・亞得里亞海淡菜燉飯  |  POST-RACE MUSSEL RISOTTO",
        trans="none",
    ),
    _p(
        "37_0501_oldtown_cat.jpg", 3.0,
        caption="石階轉角的胖貓・雨後歇息  |  OLD TOWN CAT AFTER RAIN",
        trans="none",
    ),
    _v(
        vid("05-01/R0680122.MOV"), 14.0, 19.6,
        caption="Stradun 牆角石階・平衡挑戰實錄  |  OLD TOWN LEDGE CHALLENGE",
        zoom=False, trans="none",
    ),
    _p(
        "38_0501_stradun_rain_blue.jpg", 3.6,
        caption="雨後石板道・倒映寶藍暮光  |  RAIN-SLICK STRADUN DUSK",
        trans="fade",
    ),
    _p(
        "39_0501_rectors_palace.jpg", 3.4,
        caption="總督府中庭・迴廊燈火  |  RECTOR’S PALACE COURTYARD",
        trans="fade",
    ),
    _p(
        "40_0501_st_blaise_bluehour.jpg", 3.6,
        caption="聖布萊斯廣場・深藍夜色  |  ST. BLAISE BLUE HOUR",
        trans="fade",
    ),
    _p(
        "41_0501_stradun_night_mirror.jpg", 4.0,
        caption="告別杜布羅夫尼克・鏡面主街夜色  |  FAREWELL TO STRADUN",
        motion="pull_out", trans="fade",
    ),

    # ════════════════════════════════════════════════════════════════════════
    # CHAPTER 03 — 史普利特與十六湖國家公園 (05/02–05/06)
    # ════════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_03_split_plitvice.png", 3.6),
    _p(
        "42_0502_marjan_view.jpg", 3.6,
        caption="5/2 史普利特・馬里安山俯瞰紅瓦港城  |  SPLIT FROM MARJAN HILL",
        trans="fade", trans_dur=0.35,
    ),
    _p(
        "43_0502_split_alley_v.jpg", 3.2,
        caption="靜謐石巷・海風吹拂窗台  |  CHARMING ALLEY IN SPLIT",
        motion="floating_card", trans="none",
    ),
    _p(
        "44_0502_split_riva_bluehour.jpg", 3.6,
        caption="Riva 海濱長廊・華燈初上  |  SPLIT RIVA AT BLUE HOUR",
        trans="none",
    ),
    _p(
        "45_0502_split_harbor_arms.jpg", 3.4,
        caption="藍色港灣・擁抱微涼夜風  |  HARBOR LIGHTS IN SPLIT",
        motion="floating_card", trans="none",
    ),
    _p(
        "46_0503_diocletian_peristyle.jpg", 3.6,
        caption="5/3 戴克里先皇宮・千年列柱廣場  |  DIOCLETIAN’S PERISTYLE",
        trans="none",
    ),
    _p(
        "47_0503_diocletian_dome.jpg", 3.4,
        caption="羅馬拱頂・歷史光影交錯  |  VESTIBULE OF THE PALACE",
        trans="fade",
    ),
    _p(
        "48_0503_split_pano.jpg", 5.0,
        caption="登高俯瞰史普利特港灣全景  |  SPLIT PANORAMIC VIEW",
        motion="pan_lr", trans="fade",
    ),
    _p(
        "49_0503_split_portrait_v.jpg", 3.2,
        caption="古城石壁前・午後陽光休憩  |  AFTERNOON SUN IN SPLIT",
        motion="floating_card", trans="none",
    ),
    _p(
        "50_0503_split_palm_sea.jpg", 3.4,
        caption="棕櫚海岸與層層白雲  |  PALM PROMENADE & SEA",
        trans="none",
    ),
    _p(
        "51_0503_market_berries.jpg", 3.0,
        caption="露天市集・鮮紅草莓與柑橘  |  LOCAL GREEN MARKET",
        trans="none",
    ),
    _p(
        "52_0503_gregory_toe.jpg", 3.0,
        caption="觸摸寧主教雕像・許願好運  |  GREGORY OF NIN STATUE",
        trans="none",
    ),
    _p(
        "53_0504_split_musicians.jpg", 3.2,
        caption="5/4 皇宮街頭・雙人吉他彈唱  |  STREET MUSICIANS IN SPLIT",
        trans="none",
    ),
    _p(
        "54_0504_sibenik_bridge.jpg", 3.4,
        caption="北上沿途・希貝尼克跨海大橋  |  ŠIBENIK BRIDGE VIEWPOINT",
        trans="fade",
    ),
    _p(
        "55_0504_skradin_bay.jpg", 3.4,
        caption="峽灣小鎮斯克拉丁港灣  |  SKRADIN BAY EN ROUTE",
        trans="fade",
    ),
    _p(
        "56_0504_plitvice_first_fall.jpg", 3.6,
        caption="初見十六湖國家公園・水霧瀰漫  |  ARRIVING AT PLITVICE LAKES",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "57_0505_plitvice_boardwalk_curve.jpg", 3.6,
        caption="5/5 翡翠湖水與弧形木棧道  |  CURVING BOARDWALK & LAKE",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "58_0505_plitvice_stream_pose.jpg", 3.2,
        caption="溪流穿越木橋・春意盎然  |  SPRING STREAMS & BRIDGES",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "59_0505_plitvice_couple.jpg", 3.2,
        caption="林間棧道・雨中漫步留念  |  STROLLING IN THE FOREST",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "60_0505_plitvice_falls_wide.jpg", 3.8,
        caption="層層飛瀑瀉入碧綠深潭  |  PLITVICE CASCADES",
        trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "61_0505_plitvice_mirror_walk.jpg", 3.4,
        caption="倒影如鏡・對岸步道剪影  |  MIRROR REFLECTIONS ON LAKE",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "62_0505_plitvice_boat.jpg", 3.4,
        caption="電動遊船・靜靜滑過翡翠湖面  |  ELECTRIC BOAT CROSSING",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "63_0505_plitvice_upper_falls.jpg", 3.6,
        caption="上湖區瀑布群・水勢奔騰  |  UPPER LAKES WATERFALLS",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _v(
        vid("05-06/R0680297.MOV"), 1.0, 6.2,
        caption="5/6 森林急流・清澈水聲迴盪  |  FOREST STREAM LIVE AUDIO",
        zoom=False, ambient=0.28, duck_bgm=0.35, trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "64_0506_plitvice_emerald_dock.jpg", 3.4,
        caption="靜謐木碼頭・水底魚影清晰  |  EMERALD WATERS & PIER",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _v(
        vid("05-06/00000.MTS"), 1.0, 7.0,
        caption="多股飛瀑傾瀉湖面・生動實拍  |  MULTI-CASCADE FALLS",
        zoom=False, ambient=0.24, duck_bgm=0.40, trans="none",
        exposure=ALPINE_GRADE, mts_deinterlace=True,
    ),
    _p(
        "65_0506_plitvice_portrait_walk.jpg", 3.4,
        caption="沿著水色棧道・走入綠色仙境  |  BOARDWALK AMONG THE FALLS",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _v(
        vid("05-06/R0680315.MOV"), 1.0, 6.2,
        caption="大瀑布轟鳴・水氣拂面  |  THUNDERING PLITVICE FALLS",
        zoom=False, ambient=0.26, duck_bgm=0.35, trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "66_0506_plitvice_boardwalk_cliff.jpg", 3.4,
        caption="岩壁旁的藍綠色湖灣  |  CLIFFSIDE TRAIL & TURQUOISE",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "67_0506_plitvice_reflection_couple.jpg", 3.6,
        caption="湖面倒影・春日裡的亮彩身影  |  REFLECTIONS ON THE WALKWAY",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "68_0506_plitvice_pano.jpg", 5.2,
        caption="高處遠眺・十六湖經典全景  |  PLITVICE GRAND PANORAMA",
        motion="pan_rl", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "69_0506_plitvice_great_fall_v.jpg", 3.6,
        caption="大瀑布傾瀉・壯麗收尾  |  VELIKI SLAP WATERFALL",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),

    # ════════════════════════════════════════════════════════════════════════
    # CHAPTER 04 — 斯洛維尼亞 · 地底奇觀與布萊德湖 (05/07–05/10)
    # ════════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_04_slovenia.png", 3.6),
    _p(
        "70_0507_zagreb_cathedral.jpg", 3.4,
        caption="5/7 札格雷布・雙塔大教堂  |  ZAGREB CATHEDRAL SPIRES",
        trans="fade", trans_dur=0.35, exposure=ALPINE_GRADE,
    ),
    _p(
        "71_0507_zagreb_zrinjevac.jpg", 3.2,
        caption="綠意盎然的茲里涅瓦茨公園  |  ZRINJEVAC PARK, ZAGREB",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "72_0507_zagreb_tomislav.jpg", 3.4,
        caption="托米斯拉夫王廣場・藍天白雲  |  KING TOMISLAV SQUARE",
        trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "73_0507_ljubljana_dragon_bridge.jpg", 3.4,
        caption="抵達盧比安納・飛龍橋地標  |  DRAGON BRIDGE, LJUBLJANA",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "74_0507_ljubljana_castle_crew.jpg", 3.4,
        caption="盧比安納城堡中庭・全員合照  |  LJUBLJANA CASTLE COURTYARD",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "75_0507_ljubljana_river_night.jpg", 3.6,
        caption="盧比安納河畔・夜色倒影  |  LJUBLJANICA RIVER AT DUSK",
        trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "76_0507_ljubljana_preseren_night.jpg", 3.6,
        caption="普雷雪倫廣場・粉紅教堂夜景  |  PREŠEREN SQUARE NIGHT",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "77_0508_predjama_castle.jpg", 3.8,
        caption="5/8 洞窟城堡普列加馬・奇險絕壁  |  PREDJAMA CLIFF CASTLE",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "78_0508_postojna_train.jpg", 3.4,
        caption="波斯托納洞・搭乘黃色地底小火車  |  POSTOJNA CAVE TRAIN",
        trans="fade", exposure=CAVE_GRADE,
    ),
    _p(
        "79_0508_postojna_hall.jpg", 3.6,
        caption="地底宮殿・千年石筍林立  |  POSTOJNA STALAGMITES",
        trans="fade", exposure=CAVE_GRADE,
    ),
    _p(
        "80_0508_postojna_portrait_v.jpg", 3.2,
        caption="巨大鐘乳石前・驚嘆留影  |  INSIDE POSTOJNA CAVERN",
        motion="floating_card", trans="none", exposure=CAVE_GRADE,
    ),
    _v(
        vid("05-08/R0680859.MOV"), 38.0, 43.2,
        caption="燈光映照地底穹頂・實拍紀錄  |  SUBTERRANEAN CAVERN LIGHTS",
        zoom=False, trans="none", exposure=CAVE_GRADE,
    ),
    _p(
        "81_0508_skocjan_bridge_v.jpg", 3.4,
        caption="斯科契揚洞・懸空地底峽谷步道  |  ŠKOCJAN CAVES BRIDGE",
        motion="floating_card", trans="none", exposure=CAVE_GRADE,
    ),
    _p(
        "82_0508_skocjan_canyon_glow.jpg", 3.6,
        caption="微光照亮地下河與深邃岩洞  |  ŠKOCJAN UNDERGROUND CANYON",
        trans="none", exposure=CAVE_GRADE,
    ),
    _p(
        "83_0508_skocjan_pano.jpg", 4.8,
        caption="走出洞穴・壯闊喀斯特峽谷全景  |  KARST CANYON PANORAMA",
        motion="pan_lr", trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "84_0509_ljubljana_canal_day.jpg", 3.2,
        caption="5/9 晨間運河・陽光下的盧比安納  |  LJUBLJANA MORNING CANAL",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "85_0509_bohinj_goldhorn.jpg", 3.4,
        caption="波興湖畔・與金角羚羊雕像合影  |  LAKE BOHINJ & ZLATOROG",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "86_0509_savica_waterfall.jpg", 3.4,
        caption="薩維察瀑布・雙股山泉傾瀉  |  SAVICA WATERFALL",
        trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "87_0509_bled_pletna_boat.jpg", 3.6,
        caption="布萊德湖・搭乘傳統 Pletna 木船  |  PLETNA BOAT TO BLED ISLAND",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "88_0509_bled_crew_boat.jpg", 3.4,
        caption="湖心緩行・全員開心出航  |  SAILING ACROSS LAKE BLED",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _v(
        vid("05-09/R0680985.MOV"), 5.5, 10.6,
        caption="湖心島教堂・敲響許願鐘歡呼  |  RINGING THE WISHING BELL",
        zoom=False, ambient=0.28, duck_bgm=0.35, trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "89_0509_bled_castle_flag.jpg", 3.4,
        caption="布萊德城堡・飄揚國旗俯瞰湖景  |  BLED CASTLE OVERLOOK",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "90_0509_bled_island_overlook.jpg", 3.6,
        caption="綠意環抱的湖心小島教堂  |  CHURCH ON BLED ISLAND",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "91_0509_bled_sunset_castle.jpg", 3.8,
        caption="粉紅晚霞染紅懸崖城堡  |  PINK SUNSET OVER BLED CASTLE",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "92_0509_bled_sunset_boat.jpg", 3.6,
        caption="夕陽金輝・靜臥湖畔的木船  |  SUNSET REFLECTIONS & BOAT",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _v(
        tl("05-09_Bled Lake Sunset Timelapse.mp4"), 0.0, 16.5,
        caption="4K 縮時・布萊德湖日落入夜魔幻時刻  |  BLED SUNSET TIMELAPSE",
        zoom=False, speed=2.0, trans="fade", trans_dur=0.55, exposure=ALPINE_GRADE,
    ),
    _p(
        "93_0509_bled_castle_night.jpg", 3.6,
        caption="夜色中如童話般點亮的城堡  |  ILLUMINATED BLED CASTLE",
        trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "94_0510_bled_morning_pano.jpg", 5.2,
        caption="5/10 晨霧初散・布萊德湖鏡面全景  |  LAKE BLED MORNING PANORAMA",
        motion="pan_rl", trans="fade", exposure=ALPINE_GRADE,
    ),
    _p(
        "95_0510_bled_bench_redcoat.jpg", 3.4,
        caption="湖畔長椅・靜靜凝望小島教堂  |  QUIET MORNING BY THE LAKE",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "96_0510_bled_couple.jpg", 3.4,
        caption="如畫倒影前・雙人暖心合影  |  TOGETHER AT LAKE BLED",
        motion="floating_card", trans="none", exposure=ALPINE_GRADE,
    ),
    _p(
        "97_0510_bled_swan_boat.jpg", 3.2,
        caption="優雅木製天鵝船・停泊岸邊  |  WOODEN SWAN BOATS",
        trans="none", exposure=ALPINE_GRADE,
    ),
    _v(
        tl("05-10_Bled Lake Timelapse.mp4"), 0.0, 22.0,
        caption="4K 縮時・布萊德湖暮色雲湧倒影  |  LAKE BLED DUSK TIMELAPSE",
        zoom=False, speed=2.5, trans="fade", trans_dur=0.55, exposure=ALPINE_GRADE,
    ),
    _p(
        "98_0510_bled_bluehour_island.jpg", 4.0,
        caption="寶藍夜幕・倒映湖心的夢幻島嶼  |  BLED ISLAND BLUE HOUR",
        motion="pull_out", trans="fade", exposure=ALPINE_GRADE,
    ),

    # ════════════════════════════════════════════════════════════════════════
    # CHAPTER 05 — 終章：帝國維也納 (05/11–05/13)
    # ════════════════════════════════════════════════════════════════════════
    _chapter("chapter_card_05_vienna.png", 3.6),
    _p(
        "99_0511_stephansdom_ext.jpg", 3.8,
        caption="5/11 維也納・史蒂芬大教堂哥德尖塔  |  ST. STEPHEN’S CATHEDRAL",
        trans="none", exposure=VIENNA_GRADE,
    ),
    _p(
        "100_0511_stephansdom_candles.jpg", 3.6,
        caption="教堂內點燃燭光・靜謐祈福  |  VOTIVE CANDLES INSIDE",
        trans="none", exposure=VIENNA_GRADE,
    ),
    _p(
        "101_0511_plague_column.jpg", 3.4,
        caption="格拉本大街・金色黑死病紀念柱  |  PLAGUE COLUMN, GRABEN",
        trans="fade", exposure=VIENNA_GRADE,
    ),
    _p(
        "102_0511_peterskirche_day.jpg", 3.4,
        caption="聖彼得教堂・銅綠巴洛克圓頂  |  ST. PETER’S CHURCH",
        trans="fade", exposure=VIENNA_GRADE,
    ),
    _p(
        "103_0511_hofburg_carriage.jpg", 3.6,
        caption="霍夫堡皇宮前・復古馬車緩行  |  FIACKER CARRIAGE AT HOFBURG",
        trans="fade", exposure=VIENNA_GRADE,
    ),
    _p(
        "104_0511_sacher_cake.jpg", 3.2,
        caption="維也納下午茶・經典沙河蛋糕  |  ORIGINAL SACHER-TORTE",
        trans="none", exposure=VIENNA_GRADE,
    ),
    _p(
        "105_0511_carousel_night.jpg", 3.4,
        caption="廣場夜晚旋轉木馬・溫馨流光  |  EVENING CAROUSEL LIGHTS",
        trans="none", exposure=VIENNA_GRADE,
    ),
    _p(
        "106_0511_peterskirche_night.jpg", 3.8,
        caption="聖彼得教堂・金光璀璨藍調夜  |  PETERSKIRCHE BLUE HOUR",
        trans="fade", exposure=VIENNA_GRADE,
    ),
    _p(
        "107_0512_schoenbrunn_reflect.jpg", 4.0,
        caption="5/12 美泉宮・皇家園林水池倒影  |  SCHÖNBRUNN PALACE",
        trans="fade", exposure=VIENNA_GRADE,
    ),
    _p(
        "108_0512_neptune_fountain.jpg", 3.6,
        caption="海神噴泉・奔騰白馬雕塑  |  NEPTUNE FOUNTAIN",
        trans="fade", exposure=VIENNA_GRADE,
    ),
    _p(
        "109_0512_wisteria_tunnel.jpg", 3.8,
        caption="春季限定・浪漫紫藤花拱廊  |  WISTERIA PERGOLA TUNNEL",
        trans="fade", exposure=VIENNA_GRADE,
    ),
    _p(
        "110_0512_gloriette_reflect.jpg", 3.6,
        caption="凱旋門涼亭倒映靜謐水面  |  GLORIETTE REFLECTION",
        trans="fade", exposure=VIENNA_GRADE,
    ),
    _p(
        "111_0512_maze_mirror.jpg", 3.4,
        caption="皇宮花園迷宮・鏡面趣味自拍  |  MIRROR FUN AT SCHÖNBRUNN",
        motion="floating_card", trans="none", exposure=VIENNA_GRADE,
    ),
    _p(
        "112_0512_vienna_ribs_v.jpg", 3.4,
        caption="地窖餐廳・豪邁烤豬肋排大餐  |  VIENNESE RIBS DINNER",
        motion="floating_card", trans="none", exposure=VIENNA_GRADE,
    ),
    _p(
        "113_0513_figlmueller_schnitzel.jpg", 3.8,
        caption="5/13 Figlmüller・比臉還大的炸豬排  |  ICONIC WIENER SCHNITZEL",
        motion="floating_card", trans="none", exposure=VIENNA_GRADE,
    ),
    _p(
        "114_0513_baumkuchen.jpg", 6.4,
        caption="甜蜜煙囪捲・告別十六日歐陸春日旅程  |  FAREWELL TO EUROPE · 2016",
        motion="pull_out", trans="none", exposure=VIENNA_GRADE,
    ),
]


PROJECT = ThemeProject(
    theme_id="croatia_slovenia_vienna_2016",
    title_main="克羅埃西亞・斯洛維尼亞・維也納",
    title_sub="DUBROVNIK HALF MARATHON  ·  APR–MAY 2016",
    outro_text="CROATIA · SLOVENIA · VIENNA  ·  2016",
    intro_dim_alpha=0.48,
    intro_dim_fade_out_start=3.6,
    title_fade_out_start=3.6,
    bar_h=0,
    caption_bg_alpha=242,
    caption_font_scale=1.28,
    outro_dur_sec=5.8,
    fade_out_sec=2.4,
    source_dir=PHOTO_STAGE_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    editions={
        "full": EditionSpec(
            name="2016 克羅埃西亞・斯洛維尼亞與維也納旅遊紀錄片（完整五樂章）",
            output_stem="croatia-slovenia-vienna-2016-full",
            clips=FULL_CLIPS,
            bgm_tracks=[ph("croatia_2016_score.wav")],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=False,
            ambient_volume="0.00",
            bgm_duck_ratio=0.20,
            audio_ramp_sec=0.65,
            bgm_fade_out_sec=5.60,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2016 克羅埃西亞、斯洛維尼亞與維也納紀錄片｜Dubrovnik Half Marathon & Lake Bled (4K)",
                description=(
                    "【正體中文】\n"
                    "2016 年 4 月 29 日至 5 月 13 日，從亞得里亞海一路北上至阿爾卑斯山麓與帝國維也納的十六日旅程。\n"
                    "全片五樂章：\n"
                    "• Chapter 01：杜布羅夫尼克抵達、纜車夕陽與 4/30 Run on the Wall 百年城牆跑。\n"
                    "• Chapter 02（焦點核心）：5/01 Dubrovnik Half Marathon 21.1KM 半程馬拉松（身著台灣背心雨中衝線）＋4K 60fps GPX 軌跡地圖動畫。\n"
                    "• Chapter 03：史普利特戴克里先皇宮、希貝尼克與十六湖國家公園翡翠瀑布。\n"
                    "• Chapter 04：札格雷布、盧比安納、洞窟城堡普列加馬、波斯托納與斯科契揚鐘乳石洞、波興湖與兩段 4K 布萊德湖縮時。\n"
                    "• Chapter 05：維也納史蒂芬大教堂、霍夫堡、美泉宮紫藤長廊與 Figlmüller 炸豬排。\n"
                    "\n---\n\n"
                    "【English】\n"
                    "April 29 – May 13, 2016: Sixteen days across Croatia, Slovenia, and Vienna — featuring Dubrovnik’s Run on the Wall, "
                    "the Du Motion Half Marathon (21.4 km with an animated GPX route map), Plitvice Lakes’ emerald cascades, "
                    "Slovenian caves & Predjama Castle, two 4K Lake Bled timelapses, and an imperial Vienna finale."
                ),
                tags=[
                    "杜布羅夫尼克",
                    "Dubrovnik",
                    "Dubrovnik Half Marathon",
                    "Run on the Wall",
                    "克羅埃西亞",
                    "Croatia",
                    "十六湖國家公園",
                    "Plitvice Lakes",
                    "斯洛維尼亞",
                    "Lake Bled",
                    "布萊德湖",
                    "維也納",
                    "Vienna",
                    "旅遊紀錄片",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2016克羅埃西亞斯洛維尼亞維也納.jpg",
                recording_date="2016-05-01",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2016克羅埃西亞斯洛維尼亞維也納.jpg",
            src_file=ph("04_0429_dubrovnik_oldtown_sea.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="CROATIA · SLOVENIA · VIENNA",
            main_title="杜布羅夫尼克半馬紀實",
            sub_title="2016 城牆跑・十六湖・布萊德湖・維也納",
            en_footer="DUBROVNIK HALF MARATHON  ·  2016",
            accent_rgba=(255, 224, 148, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
