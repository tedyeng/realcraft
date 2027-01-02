#!/usr/bin/env python3
"""
主題專案檔：2017 挪威羅浮敦・極圈越野馬拉松與芬蘭赫爾辛基紀實 (projects/lofoten_helsinki_2017.py)

嚴格依據實際拍攝素材（2017/05/30–06/09）與行程文件編排，並將 **6/03 Lofoten Ultra-Trail 24KM 正賽** 設為全片情緒核心：
  - 第一樂章｜羅浮敦群島・峽灣與漁村（05/30–06/02，約 155s）：
      Reine Rorbuer 紅屋拉遠空拍開場、Widerøe 小飛機飛越極圈、Reine 全景、跨海彎橋空拍、
      4K Reine 港口縮時（bt2020c 已預轉 Rec.709，關閉 zoom 杜絕抖動）、雨後彩虹、晨間暖身跑、
      Fredvang 雙橋、Rambergstranda 白沙灘圍圈、Nusfjord 黃屋與海鷗、Haukland 沙灘、
      Henningsvær 漁港防波堤、魚架倒影合跳與賽前木架拱門預告。
  - 第二樂章｜焦點篇章：Lofoten Ultra-Trail 24KM 馬拉松日（06/03，約 150s）：
      賽前粉紅旗與強裝檢查、全團與賽事總監合照、Barstrand 海岸起跑、當地人揮旗加油、
      Gimsøy 大橋與鏡面峽灣、高山湖泊碎石越野、深入極圈純白雪嶺與午夜太陽星芒、
      俯瞰 Svolvær 群島的金色午夜夕陽，以及 `IMG_4909.MOV` 終點前衝刺＋`IMG_4912.MOV` 慶祝原音保留。
  - 第三樂章｜赫爾辛基・塔林・波爾沃・坦佩雷・芬蘭堡終章（06/04–06/09，約 115s）：
      告別羅浮敦、赫爾辛基大教堂與老農貿市場鮭魚湯、波羅的海渡輪前往塔林古城與紅屋尖塔、
      波爾沃中世紀白教堂、康皮靜默教堂、芬蘭堡海防砲台與 Silja Line 郵輪、
      VR 綠白火車前往坦佩雷憤怒鳥樂園與姆明銅像、岩石教堂空拍與銅穹頂、西貝流士紀念碑，
      最後以陽光下的赫爾辛基彩屋空拍收尾。

全新三樂章電影配樂（`bgm_mode="chain"` 平滑交叉淡入淡出）：
  - Act I: `audiojungle-13706567-epic-adventure/01_Epic Adventure - Main Version.wav` (162.3s)
  - Act II: `Epic Sport/Epic Sport Full Version.wav` (144.0s)
  - Act III: `Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Full Version.wav` (122.7s)

執行方式：
  .venv/bin/python projects/lofoten_helsinki_2017.py --preflight
  .venv/bin/python projects/lofoten_helsinki_2017.py --edition full --preview --sync-doc
  .venv/bin/python projects/lofoten_helsinki_2017.py --edition full --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Photos" / "2017" / "Lofoten & Helsinki Trip"),
    )
)
VIDEO_SOURCE_ROOT = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2017" / "Lofoten & Helsinki Trip"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_lofoten_2017"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "lofoten_helsinki_2017_photos.json"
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


# 北歐清透電影調色：微提對比與冷青峽灣通透感，保留雪地與紅屋層次
NORDIC_GRADE = (
    "eq=gamma=1.01:contrast=1.05:saturation=1.07,"
    "colorbalance=rs=-0.004:gs=0.002:bs=0.010:rh=0.006:bh=0.008"
)

BGM_ACT1 = "audiojungle-26423410-inspiring-indie-folk/1. Inspiring Folk - Main version.mp3"
BGM_ACT2 = "Epic Sport/Epic Sport Full Version.wav"
BGM_ACT3 = "Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Full Version.wav"


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "push_in",
    trans: str = "fade",
    trans_dur: float = 0.45,
    card_theme: str = "alpine_slate",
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
        exposure=NORDIC_GRADE,
    )


def _v(
    rel_or_abs: str,
    start: float,
    end: float,
    *,
    caption: str = "",
    trans: str = "none",
    trans_dur: float = 0.40,
    zoom: bool = False,
    ambient: float = 0.0,
    duck_bgm: float | None = None,
    exposure: str = NORDIC_GRADE,
    person_safe: bool = False,
    motion: str | None = None,
) -> dict:
    dur = end - start
    eff_td = trans_dur if trans != "none" else 0.0
    cap_dur = round(max(2.9, dur - eff_td - 0.14), 2) if caption else 0.0
    kwargs = dict(
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        zoom=zoom,
        ambient=ambient,
        exposure=exposure,
    )
    if duck_bgm is not None:
        kwargs["duck_bgm"] = duck_bgm
    if person_safe:
        kwargs["person_safe"] = True
    if motion:
        kwargs["motion"] = motion
    return clip(rel_or_abs, start, end, **kwargs)


FULL_CLIPS = [
    # ════════════════════════════════════════════════════════════════════════
    # ACT I — 羅浮敦初見・峽灣與漁村 (05/30 – 06/02)
    # ════════════════════════════════════════════════════════════════════════
    _v(
        vid("05-31/DJI_0049.MOV"), 0.5, 6.2,
        trans="none",
        caption="",  # 片頭主標佔位
    ),
    _p(
        "chapter_card_part1_lofoten.png", 3.0,
        caption="",
        motion="push_in", trans="fadeblack", trans_dur=0.60,
    ),
    _p(
        "05-30_leknes_plane.jpg", 3.4,
        caption="萊克內斯機場・飛進北極圈  |  LEKNES AIRPORT · ENTERING THE ARCTIC",
        trans="fadeblack", trans_dur=0.55,
    ),
    _p(
        "05-30_flight_couple.jpg", 3.2,
        caption="2017 啟程・飛向北方群島  |  BOUND FOR LOFOTEN ISLANDS",
        motion="floating_card", trans="none",
    ),
    _p(
        "05-31_reine_pano.jpg", 5.0,
        caption="雷納峽灣全景・絕壁與碧海  |  REINE FJORD · PANORAMIC VIEW",
        motion="pan_lr", trans="fade",
    ),
    _p(
        "05-31_reine_crew.jpg", 3.6,
        caption="雷納漁屋碼頭・五人合體出發  |  REINE RORBUER · CREW ARRIVES",
        trans="none",
    ),
    _v(
        vid("05-31/DJI_0077.MOV"), 2.0, 6.8,
        caption="雪山直插冰藍峽灣  |  SNOW-CAPPED PEAKS ABOVE THE FJORD",
        trans="fade",
    ),
    _p(
        "05-31_cod_racks.jpg", 3.4,
        caption="羅浮敦經典・露天風乾鱈魚架  |  ICONIC ARCTIC STOCKFISH RACKS",
        trans="none",
    ),
    _p(
        "05-31_cod_snow_peaks.jpg", 3.4,
        caption="雪山與碧海交織的漁業地景  |  DRYING RACKS & SNOWY PEAKS",
        trans="fade",
    ),
    _p(
        "05-31_reine_harbor.jpg", 3.4,
        caption="雷納漁港・雪峰與靜謐海面  |  REINE HARBOR & SNOWY WALLS",
        trans="fade",
    ),
    _p(
        "05-31_sakrisoy_anitas.jpg", 3.4,
        caption="薩克里斯島・黃色海鮮小屋  |  SAKRISØY · ANITA'S SJØMAT",
        trans="none",
    ),
    _v(
        vid("05-31/DJI_0090.MOV"), 2.0, 6.8,
        caption="跨越翡翠色峽灣的弧形公路橋  |  CURVING COASTAL BRIDGE OVER TURQUOISE",
        trans="none",
    ),
    _v(
        vid("05-31/DJI_0091.MOV"), 5.0, 9.2,
        caption="上帝視角・行駛於海上絲帶  |  TOP-DOWN DRIVE ACROSS THE FJORD",
        trans="fade",
    ),
    _p(
        "05-31_hamnoy_couple.jpg", 3.6,
        caption="哈姆訥伊・明信片山海合影  |  HAMNØY · POSTCARD OVERLOOK",
        trans="none",
    ),
    _p(
        "05-31_aa_cove.jpg", 3.4,
        caption="奧鎮一隅・橘紅小舟與倒影  |  Å VILLAGE · GLASSY COVE",
        trans="fade",
    ),
    _v(
        ph("reine_timelapse_rec709.mp4"), 0.0, 6.5,
        caption="4K 縮時・雲霧掠過雷納山巔  |  REINE TIMELAPSE · DRIFTING MIST",
        zoom=False, trans="fade", trans_dur=0.55,
    ),
    _p(
        "06-01_reine_rainbow.jpg", 3.8,
        caption="雨後驚喜・紅屋上的雙峽彩虹  |  RAINBOW OVER REINE RORBUER",
        trans="none",
    ),
    _v(
        vid("06-01/DJI_0115.MOV"), 2.0, 7.2,
        caption="群山環抱的雷納群島全貌  |  AERIAL REVEAL OF REINE",
        trans="fade",
    ),
    _p(
        "06-01_morning_run.jpg", 3.4,
        caption="極圈晨跑・為週末賽事暖身  |  MORNING WARM-UP ON COASTAL ROAD",
        motion="floating_card", trans="none",
    ),
    _v(
        vid("06-01/DJI_0140.MOV"), 3.0, 8.2,
        caption="弗雷德旺雙橋・飛越寶石藍淺灣  |  FREDVANG BRIDGES FROM ABOVE",
        trans="fade",
    ),
    _p(
        "06-01_fredvang_bridges.jpg", 3.4,
        caption="雙拱橋影・羅浮敦最美公路  |  TWIN ARCHES OF FREDVANG",
        trans="none",
    ),
    _v(
        vid("06-01/DJI_0153.MOV"), 1.5, 6.0,
        caption="拉姆貝格白沙灘・圍成一圈笑鬧  |  RAMBERGSTRANDA · BEACH CIRCLE",
        trans="none",
    ),
    _v(
        vid("06-01/DJI_0159.MOV"), 3.0, 8.0,
        caption="極圈也有漸層Tiffany藍沙灘  |  ARCTIC WHITE SAND & TURQUOISE SEA",
        trans="fade",
    ),
    _p(
        "06-01_ramberg_boardwalk.jpg", 3.4,
        caption="紅屋木棧道通往無盡白沙海岸  |  BOARDWALK TO RAMBERGSTRANDA",
        trans="none",
    ),
    _p(
        "06-01_nusfjord_village.jpg", 3.6,
        caption="努斯峽灣・童話般的黃木漁村  |  NUSFJORD HISTORIC FISHING VILLAGE",
        trans="none",
    ),
    _p(
        "06-01_nusfjord_gull.jpg", 3.2,
        caption="窗台築巢的三趾鷗一家  |  KITTIWAKE NESTING ON YELLOW CABIN",
        trans="fade",
    ),
    _p(
        "06-01_reine_midnight_sun.jpg", 4.2,
        caption="午夜陽光灑落雷納靜謐港灣  |  MIDNIGHT SUN GLOW · REINE HARBOR",
        trans="fade",
    ),
    _v(
        vid("06-02/DJI_0174.MOV"), 4.0, 8.8,
        caption="雪壁環抱的冰蝕高山湖  |  ALPINE CIRQUE & GLACIAL LAKE",
        trans="none",
    ),
    _v(
        vid("06-02/DJI_0187.MOV"), 2.0, 6.4,
        caption="對稱排列的北極漁船隊  |  FISHING FLEET FROM DIRECTLY ABOVE",
        trans="fade",
    ),
    _v(
        vid("06-02/DJI_0230.MOV"), 1.5, 6.2,
        caption="豪克蘭沙灘・兩人與整片海灣  |  HAUKLAND BEACH · TURQUOISE BAY",
        trans="none",
    ),
    _v(
        vid("06-02/DJI_0232.MOV"), 2.0, 6.6,
        caption="牽手漫步在極圈白色沙岸  |  WALKING ALONG ARCTIC SHORELINE",
        trans="fade",
    ),
    _v(
        vid("06-02/DJI_0250.MOV"), 2.0, 6.8,
        caption="亨寧斯韋爾・群山護衛的漁港  |  HENNINGSVÆR HARBOR & PEAKS",
        trans="none",
    ),
    _v(
        vid("06-02/DJI_0255.MOV"), 1.5, 6.0,
        caption="走向石堤盡頭・迎著北大西洋風  |  STONE BREAKWATER JETTY",
        trans="fade",
    ),
    _p(
        "06-02_cod_rack_jump.jpg", 3.8,
        caption="魚架水面倒影・起跳定格青春  |  MIRROR JUMP UNDER COD RACKS",
        trans="none",
    ),
    _p(
        "06-02_cod_sunburst.jpg", 3.4,
        caption="陽光穿透上千尾風乾北極鱈魚  |  SUNBURST THROUGH ARCTIC STOCKFISH",
        trans="fade",
    ),
    _p(
        "06-02_henningsvaer_beacon.jpg", 3.4,
        caption="亨寧斯韋爾岬角迷你燈塔  |  HENNINGSVÆR COASTAL BEACON",
        trans="none",
    ),
    _p(
        "06-02_svolvaer_reflection.jpg", 3.8,
        caption="斯沃爾韋爾港・金色黃昏倒影  |  SVOLVÆR HARBOR AT GOLDEN HOUR",
        trans="fade",
    ),
    _p(
        "06-02_race_gantry_eve.jpg", 3.8,
        caption="賽前夕・廣場木架拱門已就位  |  EVE OF LOFOTEN ULTRA-TRAIL 24KM",
        trans="fade", trans_dur=0.60,
    ),

    # ════════════════════════════════════════════════════════════════════════
    # ACT II — 焦點篇章：Lofoten Ultra-Trail 24KM 馬拉松日 (06/03)
    # ════════════════════════════════════════════════════════════════════════
    _p(
        "chapter_card_part2_marathon.png", 3.2,
        caption="",
        motion="push_in", trans="fadeblack", trans_dur=0.60,
    ),
    _p(
        "06-03_01_pink_flag.jpg", 3.6,
        caption="6/03 馬拉松日・The Arctic Triple  |  RACE DAY · 24KM ULTRA-TRAIL",
        trans="fadeblack", trans_dur=0.55,
    ),
    _p(
        "06-03_02_finish_gantry.jpg", 3.2,
        caption="斯沃爾韋爾終點拱門・賽前踩點  |  FINISH GANTRY IN SVOLVÆR SQUARE",
        trans="fade",
    ),
    _p(
        "06-03_03_shuttle_bus.jpg", 3.0,
        caption="搭上接駁車・前往起點巴斯特蘭  |  SHUTTLE TO BARSTRAND START LINE",
        trans="none",
    ),
    _p(
        "06-03_04_gear_check.jpg", 3.4,
        caption="鱈魚倉庫內的強裝檢查  |  MANDATORY GEAR CHECK IN WAREHOUSE",
        trans="fade",
    ),
    _p(
        "06-03_05_crew_fjord.jpg", 3.6,
        caption="別上號碼布・台灣跑團準備好了  |  BIBS ON · READY AT GIMSØY",
        trans="none",
    ),
    _p(
        "06-03_06_race_director.jpg", 3.4,
        caption="與笑容滿面的賽事總監自拍  |  SELFIE WITH THE RACE DIRECTOR",
        trans="fade",
    ),
    _p(
        "06-03_07_start_banner.jpg", 3.8,
        caption="巴斯特蘭海岸・16:00 起跑倒數  |  BARSTRAND · STARTING LINE",
        trans="none",
    ),
    _p(
        "06-03_08_start_corral.jpg", 3.4,
        caption="各國越野跑者齊聚北極圈起點  |  RUNNERS GATHERED UNDER SNOW PEAKS",
        trans="fade",
    ),
    _p(
        "06-03_09_race_start.jpg", 3.8,
        caption="鳴槍開跑・迎向 24 公里極圈山海  |  16:00 GO · INTO THE ARCTIC TRAIL",
        trans="none",
    ),
    _p(
        "06-03_10_locals_cheer.jpg", 3.4,
        caption="挪威居民揮舞國旗・沿路熱情加油  |  LOCALS CHEERING WITH FLAGS",
        trans="fade",
    ),
    _p(
        "06-03_11_coastal_road.jpg", 3.6,
        caption="沿著碧藍峽灣海岸奔跑  |  RUNNING ALONG THE TURQUOISE SHORE",
        trans="none",
    ),
    _p(
        "06-03_12_gimsoy_bridge.jpg", 3.8,
        caption="橫跨吉姆瑟大橋・雪山就在眼前  |  CROSSING GIMSØY BRIDGE",
        trans="fade",
    ),
    _p(
        "06-03_13_fjord_mirror.jpg", 3.6,
        caption="無風的鏡面海灣倒映整排雪峰  |  MIRROR-STILL ARCTIC FJORD",
        trans="none",
    ),
    _p(
        "06-03_14_turquoise_lagoon.jpg", 3.4,
        caption="清澈見底的冰藍潟湖賽道風景  |  CRYSTAL LAGOON BESIDE THE COURSE",
        trans="fade",
    ),
    _p(
        "06-03_15_spectators.jpg", 3.2,
        caption="熱情的群眾與補給站擊掌鼓舞  |  SPECTATORS LINING THE COURSE",
        trans="none",
    ),
    _p(
        "06-03_16_red_cabin_lake.jpg", 3.4,
        caption="轉入山谷・紅木小屋與靜湖  |  LEAVING ROAD FOR ALPINE VALLEY",
        trans="fade",
    ),
    _p(
        "06-03_17_pink_flag_trail.jpg", 3.2,
        caption="跟著粉紅賽事旗踏上原始土徑  |  PINK FLAGS MARKING SINGLETRACK",
        trans="none",
    ),
    _p(
        "06-03_18_happy_lakeside.jpg", 3.4,
        caption="踩過泥濘山徑依然滿臉笑容  |  ALL SMILES BY THE MOUNTAIN LAKE",
        trans="fade",
    ),
    _p(
        "06-03_19_runners_lake.jpg", 3.6,
        caption="跑者穿梭在雪峰環抱的湖畔  |  TRAIL RUNNERS BESIDE MIRROR LAKE",
        trans="none",
    ),
    _p(
        "06-03_extra_lake_runner.jpg", 3.4,
        caption="停下腳步遠眺冰藍山湖與雪壁  |  OVERLOOKING THE ALPINE LAKE",
        trans="fade",
    ),
    _p(
        "06-03_20_glaciated_valley.jpg", 3.6,
        caption="深入開闊無垠的冰蝕山谷  |  INTO THE GLACIATED VALLEY",
        trans="fade",
    ),
    _p(
        "06-03_21_tarn_pano.jpg", 4.4,
        caption="高山冰湖倒影・全景橫掃  |  ALPINE TARN REFLECTION · PANORAMA",
        motion="pan_lr", trans="none",
    ),
    _p(
        "06-03_22_glacial_stream.jpg", 3.2,
        caption="躍過冰涼湍急的融雪溪流  |  GLACIAL MELTWATER STREAM",
        trans="fade",
    ),
    _p(
        "06-03_23_climb_snowline.jpg", 3.6,
        caption="陡坡爬升・一步步接近雪線  |  CLIMBING TOWARD THE SNOWLINE",
        trans="none",
    ),
    _p(
        "06-03_24_deep_snow.jpg", 3.4,
        caption="踏入及膝的六月極圈殘雪  |  JUNE SNOWFIELD AT HIGH ALTITUDE",
        motion="floating_card", trans="none",
    ),
    _p(
        "06-03_extra_snow_angel.jpg", 3.4,
        caption="在北極圈的雪坡上大字躺平笑開懷  |  PURE JOY IN JUNE SNOW",
        motion="floating_card", trans="none",
    ),
    _p(
        "06-03_25_lone_runner_snow.jpg", 3.8,
        caption="雪原上唯一的腳印與孤獨跑者  |  CARVING TRACKS ACROSS PURE SNOW",
        trans="fade",
    ),
    _p(
        "06-03_26_snow_ridge_couple.jpg", 3.8,
        caption="雪嶺比讚・我們真的跑上來了  |  THUMBS UP ON THE SNOWY RIDGE",
        trans="none",
    ),
    _p(
        "06-03_27_flag_in_snow.jpg", 3.6,
        caption="雪地中的粉紅指標旗格外耀眼  |  RACE FLAG STAKED IN DEEP SNOW",
        trans="fade",
    ),
    _p(
        "06-03_28_flag_over_fjord.jpg", 3.8,
        caption="越過稜線・腳下是整片羅浮敦海灣  |  FJORD VIEW FROM THE HIGH RIDGE",
        trans="none",
    ),
    _p(
        "06-03_29_snow_bowl_pano.jpg", 4.8,
        caption="360° 純白雪谷全景・震撼身心  |  SNOW BOWL RIDGE · 360 PANORAMA",
        motion="pan_lr", trans="fade",
    ),
    _p(
        "06-03_30_three_shadows.jpg", 3.4,
        caption="雪坡上拉長的三道歡呼剪影  |  THREE RUNNER SHADOWS ON THE SNOW",
        motion="floating_card", trans="none",
    ),
    _p(
        "06-03_31_sunburst_snow.jpg", 4.2,
        caption="午夜太陽星芒穿透湛藍雪嶺  |  MIDNIGHT SUNBURST OVER SNOW RIDGE",
        trans="fade",
    ),
    _p(
        "06-03_32_ridge_track.jpg", 3.6,
        caption="刃狀雪脊・一步步通往天際  |  KNIFE-EDGE SNOW RIDGE FOOTPATH",
        trans="none",
    ),
    _p(
        "06-03_extra_alpine_bowl.jpg", 3.6,
        caption="群峰鋸齒圍成震撼的純白雪谷  |  JAGGED ALPINE SNOW BOWL",
        trans="fade",
    ),
    _p(
        "06-03_extra_shadow_peak.jpg", 3.4,
        caption="拉長影子・指向眼前的潔白雪巔  |  SHADOW POINTING TO THE SUMMIT",
        motion="floating_card", trans="none",
    ),
    _p(
        "06-03_33_frozen_lake_sun.jpg", 4.0,
        caption="冰封的高山湖在陽光下閃耀  |  FROZEN ALPINE LAKE & STARBURST",
        trans="fade",
    ),
    _p(
        "06-03_34_shadow_ocean.jpg", 3.8,
        caption="站在群島制高點・長影遙望大海  |  LONG SHADOW OVER LOFOTEN SEA",
        trans="none",
    ),
    _p(
        "06-03_35_snow_descent.jpg", 3.6,
        caption="朝著深藍峽灣順坡滑降而下  |  DESCENDING THE STEEP SNOW CHUTE",
        trans="fade",
    ),
    _p(
        "06-03_36_boardwalk_tarn.jpg", 3.4,
        caption="木棧道繞過傍晚寧靜的山湖  |  BOARDWALK BESIDE EVENING TARN",
        trans="none",
    ),
    _p(
        "06-03_extra_rock_overlook.jpg", 3.6,
        caption="岩石峭壁上俯瞰斯沃爾韋爾群島  |  GRANITE OVERLOOK ABOVE SVOLVÆR",
        trans="fade",
    ),
    _p(
        "06-03_37_summit_panorama.jpg", 4.2,
        caption="最後山頭・整座羅浮敦盡收眼底  |  SUMMIT SWEEP OVER ARCHIPELAGO",
        trans="fade",
    ),
    _p(
        "06-03_38_midnight_sun_sea.jpg", 4.4,
        caption="永不落下的太陽照亮金色島嶼  |  GOLDEN MIDNIGHT SUN OVER ISLANDS",
        trans="none",
    ),
    _p(
        "06-03_39_svolvaer_below.jpg", 3.8,
        caption="斯沃爾韋爾港灣就在雪坡腳下  |  SVOLVÆR GLOWING BELOW THE CREST",
        trans="fade",
    ),
    _p(
        "06-03_40_final_checkpoint.jpg", 3.4,
        caption="最後檢查站・終點近在咫尺  |  FINAL RIDGE CHECKPOINT BANNER",
        motion="floating_card", trans="none",
    ),
    _p(
        "06-03_41_valley_sun_rays.jpg", 3.8,
        caption="午夜斜陽穿透山谷・下山衝刺  |  MIDNIGHT RAYS · FINAL DESCENT",
        trans="fade",
    ),
    _v(
        ph("race_finish_sprint_16x9.mp4"), 0.0, 7.9,
        caption="最後直線衝刺・通過終點感應墊  |  CROSSING THE FINISH LINE",
        ambient=1.45, duck_bgm=0.22,
        trans="none",
        zoom=False,
    ),
    _v(
        ph("race_finish_celeb_16x9.mp4"), 0.0, 8.8,
        caption="完賽擊掌與擁抱・我們辦到了  |  FINISH LINE CELEBRATION",
        ambient=1.65, duck_bgm=0.20,
        trans="none",
        zoom=False,
    ),
    _p(
        "06-03_42_post_race_couple.jpg", 3.6,
        caption="賽後餐車前・滿滿的成就與幸福  |  POST-RACE SMILES IN SVOLVÆR",
        trans="none",
    ),
    _p(
        "06-04_01_finisher_shirts.jpg", 4.0,
        caption="全員完賽・換上 FINISHER 紀念衣  |  PROUD FINISHERS · 24KM COMPLETE",
        trans="none",
    ),
    _p(
        "06-04_02_finish_arch_crew.jpg", 3.6,
        caption="Lofoten Ultra-Trail 難忘的榮耀  |  CREW UNDER THE FINISH ARCH",
        motion="floating_card", trans="fade", trans_dur=0.60,
    ),
    _v(
        ph("lofoten_24k_gpx_animation.mp4"), 0.0, 7.5,
        caption="",
        zoom=False, trans="fadeblack", trans_dur=0.60,
    ),

    # ════════════════════════════════════════════════════════════════════════
    # ACT III — 波羅的海與芬蘭終章 (06/04 – 06/09)
    # ════════════════════════════════════════════════════════════════════════
    _p(
        "06-04_03_aerial_farewell.jpg", 3.8,
        caption="從機窗再見・碧海點綴的羅浮敦  |  AERIAL FAREWELL TO LOFOTEN",
        trans="none",
    ),
    _p(
        "chapter_card_helsinki.png", 3.2,
        caption="",
        motion="push_in", trans="fadeblack", trans_dur=0.60,
    ),
    _p(
        "06-05_helsinki_cathedral.jpg", 3.6,
        caption="赫爾辛基大教堂・白色新古典地標  |  HELSINKI CATHEDRAL · SENATE SQ.",
        trans="fadeblack", trans_dur=0.55,
    ),
    _p(
        "06-05_market_hall.jpg", 3.4,
        caption="老農貿市場・溫暖的北歐木構時光  |  OLD MARKET HALL · HELSINKI",
        trans="none",
    ),
    _p(
        "06-05_salmon_soup.jpg", 3.2,
        caption="熱騰騰芬蘭鮭魚湯與黑麥麵包  |  SALMON SOUP & DARK RYE BREAD",
        trans="fade",
    ),
    _p(
        "06-06_helsinki_harbor.jpg", 3.8,
        caption="陽光晴好・啟航橫渡波羅的海  |  SUNNY DEPARTURE ACROSS BALTIC",
        trans="none",
    ),
    _p(
        "06-06_ferry_couple.jpg", 3.4,
        caption="甲板微風・一日往返愛沙尼亞  |  FERRY BOUND FOR TALLINN",
        trans="fade",
    ),
    _p(
        "06-06_tallinn_spires.jpg", 3.8,
        caption="塔林古城・紅瓦屋頂與中世紀尖塔  |  TALLINN OLD TOWN · SPIRES & ROOFS",
        trans="none",
    ),
    _p(
        "06-06_tallinn_towers.jpg", 3.6,
        caption="綠蔭環抱的古城牆與圓錐高塔  |  MEDIEVAL WALLS & TOWERS",
        trans="fade",
    ),
    _p(
        "06-06_tallinn_square.jpg", 3.6,
        caption="市政廳廣場・明亮的波羅的海藍天  |  TOWN HALL SQUARE · TALLINN",
        trans="none",
    ),
    _p(
        "06-07_porvoo_church.jpg", 3.4,
        caption="波爾沃・純白中世紀石造老教堂  |  PORVOO MEDIEVAL STONE CHURCH",
        trans="fade",
    ),
    _p(
        "06-07_kamppi_chapel.jpg", 3.4,
        caption="康皮靜默教堂・溫潤流線木建築  |  KAMPPI CHAPEL OF SILENCE",
        trans="none",
    ),
    _p(
        "06-07_finnish_flag.jpg", 3.2,
        caption="藍白十字旗飄揚・前往芬蘭堡  |  SAILING TO SUOMENLINNA",
        trans="fade",
    ),
    _p(
        "06-07_suomenlinna_cannon.jpg", 3.4,
        caption="芬蘭堡海防砲台與花崗岩堡壘  |  SUOMENLINNA SEA FORTRESS",
        trans="none",
    ),
    _p(
        "06-07_silja_line.jpg", 3.6,
        caption="巨型郵輪滑過古老岩岸堡壘  |  SILJA LINE PASSING THE BASTION",
        trans="fade",
    ),
    _p(
        "06-08_vr_train.jpg", 3.2,
        caption="搭上 VR 綠白火車前往坦佩雷  |  VR EXPRESS TRAIN TO TAMPERE",
        trans="none",
    ),
    _p(
        "06-08_angry_birds.jpg", 3.2,
        caption="坦佩雷・繽紛的憤怒鳥主題樂園  |  ANGRY BIRDS LAND · SÄRKÄNNIEMI",
        trans="fade",
    ),
    _p(
        "06-08_moomin_statue.jpg", 3.2,
        caption="森林一角的姆明小銅像  |  MOOMIN STATUE · TAMPERE",
        motion="floating_card", trans="none",
    ),
    _p(
        "06-09_rock_church_dome.jpg", 4.0,
        caption="岩石教堂・銅質穹頂與岩壁光影  |  COPPER DOME · ROCK CHURCH",
        trans="fade",
    ),
    _p(
        "06-09_sibelius_monument.jpg", 3.6,
        caption="西貝流士公園・六百支不鏽鋼管  |  SIBELIUS MONUMENT · HELSINKI",
        trans="fade",
    ),
    _p(
        "06-09_sibelius_pipes_up.jpg", 3.4,
        caption="仰望金屬管風琴框住北歐藍天  |  LOOKING UP THROUGH STEEL PIPES",
        trans="none",
    ),
    _p(
        "06-09_central_station.jpg", 3.6,
        caption="赫爾辛基中央車站・百年綠頂建築  |  HELSINKI CENTRAL STATION",
        trans="fade",
    ),
    clip(
        ph("06-09_helsinki_aerial_finale.jpg"),
        0.0,
        dur=7.6,
        caption=("2017 北歐極圈與波羅的海・珍藏回憶  |  LOFOTEN & HELSINKI · JUNE 2017", 3.4),
        trans="fadeblack",
        trans_dur=0.80,
        motion="push_in",
        person_safe=True,
        exposure=NORDIC_GRADE,
    ),
]


PROJECT = ThemeProject(
    theme_id="lofoten_helsinki_2017",
    title_main="羅浮敦・極圈馬拉松",
    title_sub="LOFOTEN ULTRA-TRAIL 24KM  ·  MAY–JUNE 2017",
    outro_text="LOFOTEN ULTRA-TRAIL 24KM & HELSINKI  ·  2017",
    intro_dim_alpha=0.42,
    intro_dim_fade_out_start=3.6,
    title_fade_out_start=3.6,
    bar_h=0,
    caption_bg_alpha=225,
    caption_font_scale=1.28,
    outro_dur_sec=4.2,
    fade_out_sec=1.6,
    source_dir=PHOTO_STAGE_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    editions={
        "full": EditionSpec(
            name="2017 羅浮敦極圈馬拉松與赫爾辛基紀實（完整三樂章長版）",
            output_stem="lofoten-helsinki-2017-full",
            clips=FULL_CLIPS,
            bgm_tracks=[ph("lofoten_3act_score.wav")],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=False,
            ambient_volume="0.00",
            bgm_duck_ratio=0.20,
            audio_ramp_sec=0.65,
            bgm_fade_out_sec=4.50,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2017 挪威羅浮敦極圈越野馬拉松 24KM｜Lofoten Ultra-Trail & Helsinki Documentary (4K)",
                description=(
                    "【正體中文】\n"
                    "2017 年 5 月 29 日至 6 月 10 日，飛進北極圈的挪威羅浮敦群島與波羅的海之旅。\n"
                    "全片三樂章：\n"
                    "• 第一樂章：雷納峽灣紅屋、空拍跨海彎橋、4K 雷納港縮時、雨後彩虹、Fredvang 雙橋、Rambergstranda 白沙灘、Nusfjord 與 Henningsvær 漁港。\n"
                    "• 第二樂章（焦點核心）：6/03 Lofoten Ultra-Trail 24KM 極圈越野馬拉松！從 Barstrand 海岸起跑、橫跨 Gimsøy 大橋、穿越冰蝕山谷與六月雪嶺、午夜太陽星芒照射冰封高山湖，到斯沃爾韋爾終點線前衝刺與完賽歡呼原音！\n"
                    "• 第三樂章：赫爾辛基、波羅的海渡輪前往塔林古城、波爾沃、康皮靜默教堂、芬蘭堡、坦佩雷憤怒鳥樂園與姆明銅像、岩石教堂空拍與西貝流士紀念碑。\n"
                    "\n---\n\n"
                    "【English】\n"
                    "May 29 – June 10, 2017: Into the Arctic Circle for the Lofoten Ultra-Trail 24KM and onward to Helsinki, Tallinn, Porvoo, and Tampere.\n"
                    "Featuring 4K DJI aerials of Reine, Fredvang Bridges, Rambergstranda, and Henningsvær; a 4K Reine timelapse; the full emotional arc of Race Day (from the coastal start at Barstrand over Gimsøy Bridge up onto snowy midnight-sun ridges to the live finish sprint in Svolvær); and our sunny Baltic finale across Finland and Estonia."
                ),
                tags=[
                    "羅浮敦群島",
                    "Lofoten",
                    "Lofoten Ultra-Trail",
                    "極圈馬拉松",
                    "越野跑",
                    "挪威",
                    "赫爾辛基",
                    "Helsinki",
                    "塔林",
                    "Tallinn",
                    "旅遊紀錄片",
                    "4K空拍",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2017羅浮敦極圈馬拉松.jpg",
                recording_date="2017-06-03",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2017羅浮敦極圈馬拉松.jpg",
            src_file=ph("yt_thumb_lofoten_fjord.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="LOFOTEN ULTRA-TRAIL  ·  24KM",
            main_title="羅浮敦極圈馬拉松",
            sub_title="2017 挪威峽灣與芬蘭赫爾辛基紀實",
            en_footer="LOFOTEN · HELSINKI · TALLINN  ·  2017",
            accent_rgba=(240, 88, 152, 255),  # The Arctic Triple 經典粉紅旗配色
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
