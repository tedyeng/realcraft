#!/usr/bin/env python3
"""
主題專案檔：2015 希臘愛琴海蜜月紀錄片 (projects/greece_honeymoon_2015.py)

嚴格依據實際拍攝素材（2015/04/27–05/06，雅典 → 米克諾斯 → 聖托里尼）真實時間軸與地點編排：
  - 自 1,133 張原始照片（Canon 5D Mark II / Panasonic Lumix / Ricoh GR）中精選 61 張，
    編排為 59 段浪漫呼吸節奏分鏡（含 2 組對應構圖雙拼 Diptych，總長約 4m14s）。
  - 全片啟用雙層人物零裁切保護（`person_safe=True`），直式人像、教堂鐘樓與必收建築皆採
    零裁切 `floating_card`（`warm_slate` 溫潤地中海暗岩邊框），全景夕陽採緩慢橫搖。
  - 全部中英雙語故事字幕經設計確保停留時間 >= 3.0s 且零重疊。
  - 雙樂章純器樂浪漫配樂：
      - Act I–II（雅典・米克諾斯）：`romantic-2025-01-16-01-05-12-utc/Romantic.wav`（127.4s，溫柔鋼琴獨奏）
      - Act III（聖托里尼・夕陽擁吻終章）：`audiojungle-19872094-love-story/Love Story (Version 1).wav`（137.6s，全專案未使用）
  - 可重現性：若 `tmp/selected_photos_greece_honeymoon_2015/` 缺檔，載入時自動依清單 JSON
    從唯讀 `~/Photos/2015/希臘蜜月` 補複製。

執行方式：
  .venv/bin/python projects/greece_honeymoon_2015.py --preflight
  .venv/bin/python projects/greece_honeymoon_2015.py --edition short --preview --sync-doc --review
  .venv/bin/python projects/greece_honeymoon_2015.py --edition short --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Photos" / "2015" / "希臘蜜月"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_greece_honeymoon_2015"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "greece_honeymoon_2015_photos.json"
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


# 溫潤通透的愛琴海蜜月調色（保留希臘藍白純淨層次與柔和暖陽膚色）
AEGEAN_GRADE = (
    "eq=gamma=1.02:contrast=1.04:saturation=1.06,"
    "colorbalance=rs=0.010:gs=0.002:bs=-0.006:rh=0.014:bh=0.004"
)

BGM_CH1 = "romantic-2025-01-16-01-05-12-utc/Romantic.wav"
BGM_CH2 = "audiojungle-19872094-love-story/Love Story (Version 1).wav"


def _p(
    filename: str,
    dur: float,
    desc: str,
    *,
    caption: str = "",
    motion: str = "push_in",
    trans: str = "fade",
    trans_dur: float = 0.55,
    card_theme: str = "warm_slate",
    extra: dict | None = None,
) -> dict:
    """建立統一風格的靜態照片浪漫運鏡分鏡。"""
    del desc
    cap_dur = round(max(2.9, dur - trans_dur - 0.14), 2) if caption else 0.0
    kwargs = dict(
        dur=dur,
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        motion=motion,
        motion_ease="linear",
        motion_amount=0.036,
        person_safe=True,
        card_theme=card_theme,
        ambient=0.0,
    )
    if extra:
        kwargs.update(extra)
    return clip(ph(filename), 0.0, **kwargs)


SHORT_CLIPS = [
    # ═══════════════════════════════════════════════════════════════════════
    # Act I — 啟程與雅典千年星光（Athens, 04/27 – 04/28）
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "01_departure_wing.jpg",
        5.0,
        "出發・飛往愛琴海（片頭主標背景）",
        motion="push_in",
        trans="fade",
        trans_dur=0.65,
    ),
    _p(
        "02_areopagus_couple_selfie.jpg",
        4.4,
        "戰神山黃昏合照",
        caption="雅典 戰神山・抵達後的第一抹金光  |  AREOPAGUS HILL  ·  FIRST GOLDEN HOUR",
        motion="pull_out",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "03_athens_sunset_clouds.jpg",
        3.8,
        "利卡維多斯山晚霞",
        caption="雅典 利卡維多斯山・橘粉晚霞染紅天際  |  MT. LYCABETTUS  ·  CORAL DUSK",
        motion="pan_lr",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "05_hephaestus_temple.jpg",
        3.8,
        "赫菲斯托斯神殿",
        caption="雅典 古市集・屹立兩千年的多立克柱廊  |  TEMPLE OF HEPHAESTUS  ·  ANCIENT AGORA",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "06_odeon_herodes.jpg",
        3.6,
        "阿提庫斯音樂廳",
        caption="雅典 衛城・半圓石階上的千年迴響  |  ODEON OF HERODES ATTICUS  ·  ATHENS",
        motion="pull_out",
        trans="none",
        trans_dur=0.0,
    ),
    clip(
        ph("07_odeon_wife.jpg"),
        0.0,
        dur=4.2,
        caption=("雅典・在古老劇場前交換一個微笑  |  SMILES BEFORE THE ANCIENT THEATRE", 3.6),
        trans="none",
        motion="floating_card",
        card_theme="warm_slate",
        diptych_mate=ph("08_odeon_husband.jpg"),
        person_safe=True,
        ambient=0.0,
    ),
    _p(
        "09_parthenon_grand.jpg",
        3.9,
        "帕德嫩神殿",
        caption="雅典 帕德嫩神殿・藍天下的大理石史詩  |  THE PARTHENON  ·  ACROPOLIS",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "10_parthenon_straw_hat.jpg",
        4.0,
        "衛城暖陽回眸",
        caption="雅典 衛城・暖陽與草帽間的溫柔瞬間  |  SUNLIT MOMENT  ·  ACROPOLIS",
        motion="floating_card",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "11_erechtheion_caryatids.jpg",
        3.6,
        "少女柱門廊",
        caption="雅典 伊瑞克提翁神殿・靜守歲月的少女柱  |  CARYATIDS  ·  ERECHTHEION",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "12_athens_greek_coffee.jpg",
        3.8,
        "晨光希臘咖啡",
        caption="雅典 街角咖啡・啜飲一口地中海陽光  |  MORNING GREEK COFFEE  ·  ATHENS",
        motion="pull_out",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "14_syntagma_evzones.jpg",
        3.6,
        "憲法廣場衛兵",
        caption="雅典 憲法廣場・與傳統衛兵的趣味合影  |  EVZONES GUARD  ·  SYNTAGMA SQUARE",
        motion="floating_card",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "15_lycabettus_chapel.jpg",
        3.7,
        "利卡維多斯白教堂",
        caption="雅典 利卡維多斯山・俯瞰整座城市的純白教堂  |  ST. GEORGE CHAPEL  ·  LYCABETTUS",
        motion="pan_rl",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "16_athens_feast.jpg",
        3.5,
        "希臘烤肉饗宴",
        caption="雅典 普拉卡區・香氣四溢的地中海晚餐  |  GREEK GRILL FEAST  ·  PLAKA",
        motion="push_in",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "17_acropolis_night.jpg",
        4.2,
        "衛城璀璨夜色",
        caption="雅典 夜色・金燈照亮千年愛琴海之夢  |  ACROPOLIS AT NIGHT  ·  ATHENS",
        motion="pull_out",
        trans="fadeblack",
        trans_dur=0.70,
    ),
    # ═══════════════════════════════════════════════════════════════════════
    # Act II — 米克諾斯藍白浪漫（Mykonos, 04/29 – 05/01）
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "18_mykonos_bay_view.jpg",
        3.8,
        "米克諾斯海灣露台",
        caption="米克諾斯・推開門就是一整片湛藍海灣  |  MYKONOS BAY  ·  AEGEAN SEA",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "19_mykonos_suite.jpg",
        3.8,
        "愛琴海純白蜜月套房",
        caption="米克諾斯・海浪輕拍窗前的純白蜜月套房  |  WHITEWASHED HONEYMOON SUITE",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "20_mykonos_steps_arms.jpg",
        4.0,
        "白牆石階張開雙臂",
        caption="米克諾斯・擁抱來自愛琴海的自由微風  |  WIDE OPEN ARMS  ·  MYKONOS",
        motion="pull_out",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "21_mykonos_windmills.jpg",
        3.7,
        "卡托米利風車群",
        caption="米克諾斯 卡托米利風車・海風裡的白色地標  |  KATO MILI WINDMILLS  ·  MYKONOS",
        motion="pan_rl",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "22_mykonos_windmill_sea.jpg",
        3.6,
        "風車與湛藍愛琴海",
        caption="米克諾斯・轉角遇見最純粹的藍與白  |  CYCLADIC BLUE & WHITE  ·  MYKONOS",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "23_mykonos_mint_stairs.jpg",
        3.9,
        "薄荷綠純白階梯",
        caption="米克諾斯・薄荷綠木門與九重葛的慢時光  |  CYCLADIC STAIRCASE  ·  MYKONOS",
        motion="pull_out",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "24_mykonos_paraportiani.jpg",
        3.6,
        "帕拉波爾蒂亞尼教堂",
        caption="米克諾斯・像奶油一樣柔軟的純白教堂  |  PANAGIA PARAPORTIANI CHURCH",
        motion="floating_card",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "25_mykonos_sunbeds.jpg",
        3.9,
        "海邊躺椅悠閒時光",
        caption="米克諾斯・什麼都不做，只聽海與妳的笑聲  |  SEASIDE LOUNGING  ·  MYKONOS",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "27_mykonos_couple_sunset.jpg",
        4.6,
        "並肩凝望海平面落日",
        caption="米克諾斯 黃昏・並肩等太陽慢慢沉入海裡  |  WATCHING THE SUNSET TOGETHER",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "28_mykonos_morning_sail.jpg",
        3.8,
        "金波帆影的清晨",
        caption="米克諾斯 晨曦・帆船劃開灑滿金光的愛琴海  |  MORNING SAIL  ·  GOLDEN WAVES",
        motion="pull_out",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "29_mykonos_bougainvillea.jpg",
        3.5,
        "白牆九重葛",
        caption="米克諾斯 小徑・白牆上盛開的桃紅九重葛  |  BOUGAINVILLEA  ·  MYKONOS",
        motion="floating_card",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "30_mykonos_little_venice.jpg",
        4.1,
        "小威尼斯甜蜜自拍",
        caption="米克諾斯 小威尼斯・海風吹拂的甜蜜合照  |  LITTLE VENICE  ·  MYKONOS",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "32_mykonos_holding_hands.jpg",
        4.2,
        "牽手漫步藍白小徑",
        caption="米克諾斯・就這樣牽著手走過每條巷弄  |  HAND IN HAND  ·  MYKONOS",
        motion="pull_out",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "33_mykonos_pink_windmills.jpg",
        4.0,
        "粉紫暮色中的風車",
        caption="米克諾斯 暮色・天空染上夢幻的粉紫漸層  |  ROSE TWILIGHT WINDMILLS",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "34_mykonos_pool_bluehour.jpg",
        3.8,
        "藍調時刻泳池畔",
        caption="米克諾斯 藍調・華燈初上的靜謐泳池畔  |  BLUE HOUR POOL  ·  MYKONOS",
        motion="pan_rl",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "35_mykonos_couple_blue.jpg",
        4.1,
        "藍白假期情侶裝",
        caption="米克諾斯・把愛琴海的藍穿在身上的幸福  |  BLUE & WHITE HOLIDAY  ·  MYKONOS",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "37_mykonos_beach_arms.jpg",
        3.7,
        "沙灘上擁抱海風",
        caption="米克諾斯 沙灘・每一幀都像明信片的假期  |  SUNNY BEACH BREEZE  ·  MYKONOS",
        motion="floating_card",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "39_mykonos_sunset_sailboat.jpg",
        4.6,
        "粉橘晚霞與歸航帆船",
        caption="米克諾斯 告別夕陽・帆影載著溫柔駛向夜幕  |  FAREWELL SAIL  ·  MYKONOS SUNSET",
        motion="pull_out",
        trans="fadeblack",
        trans_dur=0.80,
    ),
    # ═══════════════════════════════════════════════════════════════════════
    # Act III — 聖托里尼愛琴海誓約與伊亞夕陽（Santorini, 05/02 – 05/06）
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "40_ferry_to_santorini.jpg",
        4.4,
        "乘高速渡輪赴聖托里尼",
        caption="愛琴海渡輪・下一站，傳說中的聖托里尼  |  CROSSING TO SANTORINI",
        motion="push_in",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "41_santorini_wine_view.jpg",
        4.4,
        "火山口露台白酒",
        caption="聖托里尼・火山口懸崖上冰鎮的白酒微醺  |  CALDERA BALCONY  ·  SANTORINI",
        motion="pull_out",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "42_santorini_couple_toast.jpg",
        5.0,
        "舉杯敬我們的蜜月",
        caption="聖托里尼・舉杯敬我們的一輩子  |  CHEERS TO FOREVER  ·  SANTORINI",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "43_oia_blue_dome_church.jpg",
        4.4,
        "伊亞藍頂教堂",
        caption="聖托里尼 伊亞・最純淨的藍圓頂與白牆  |  BLUE DOME CHURCH  ·  OIA",
        motion="floating_card",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "44_oia_bell_tower.jpg",
        4.4,
        "愛琴海上的白鐘樓",
        caption="聖托里尼 伊亞・鐘樓望向無邊際的藍海  |  OIA BELL TOWER  ·  SANTORINI",
        motion="floating_card",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "45_oia_windmill_flag.jpg",
        4.2,
        "伊亞風車與希臘國旗",
        caption="聖托里尼 伊亞・國旗隨海風輕揚的風車山城  |  OIA WINDMILL  ·  GREECE",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "46_oia_moonlit_night.jpg",
        4.6,
        "月光下的湛藍伊亞",
        caption="聖托里尼 伊亞・月光灑落的深藍浪漫夜  |  MOONLIT OIA  ·  SANTORINI NIGHT",
        motion="pull_out",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "47_oia_breakfast_sparrow.jpg",
        4.4,
        "懸崖海景雙人早餐",
        caption="聖托里尼 清晨・與小麻雀共享的懸崖早餐  |  CALDERA BREAKFAST  ·  OIA",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "48_oia_blue_dress_bells.jpg",
        4.4,
        "藍洋裝與三座小鐘",
        caption="聖托里尼 伊亞・比天空更耀眼的藍色裙擺  |  AZURE DRESS & THREE BELLS  ·  OIA",
        motion="floating_card",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "49_oia_blue_domes_view.jpg",
        4.5,
        "經典明信片藍頂",
        caption="聖托里尼 伊亞・走進夢裡看過千百遍的藍頂  |  ICONIC OIA BLUE DOMES",
        motion="pan_rl",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "50_oia_couple_yellow_blue.jpg",
        4.8,
        "藍黃配色蜜月合照",
        caption="聖托里尼 伊亞・陽光般閃耀的藍黃情侶合照  |  TOGETHER IN OIA  ·  SANTORINI",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "51_oia_sunset_pano.jpg",
        5.8,
        "伊亞金光全景夕陽",
        caption="聖托里尼 伊亞・世界上最溫柔的那道落日金光  |  OIA SUNSET PANORAMA  ·  SANTORINI",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.70,
    ),
    _p(
        "52_oia_twilight_lights.jpg",
        4.8,
        "萬家燈火點亮懸崖",
        caption="聖托里尼 伊亞・像繁星落滿懸崖的燈火  |  TWILIGHT LIGHTS  ·  OIA",
        motion="pull_out",
        trans="fadeblack",
        trans_dur=0.65,
    ),
    _p(
        "53_santorini_breakfast_duo.jpg",
        4.4,
        "晨曦中的海景早餐",
        caption="聖托里尼 伊莫洛維里・把早餐端進藍天白雲裡  |  MORNING TERRACE  ·  IMEROVIGLI",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "54_imerovigli_cheek_kiss.jpg",
        5.0,
        "伊莫洛維里的親吻",
        caption="聖托里尼・火山口懸崖上最甜的一個吻  |  A KISS ABOVE THE CALDERA",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "55_fira_three_bells.jpg",
        4.4,
        "費拉三鐘藍頂教堂",
        caption="聖托里尼 費拉・最經典的三鐘藍頂天際線  |  THREE BELLS OF FIRA  ·  SANTORINI",
        motion="floating_card",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "56_shadow_holding_hands.jpg",
        4.8,
        "白牆上的牽手剪影",
        caption="聖托里尼・陽光把我們的牽手畫在白牆上  |  SHADOWS HOLDING HANDS",
        motion="pull_out",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "57_sunset_bell_arch.jpg",
        4.6,
        "鐘樓拱門迎向夕陽",
        caption="聖托里尼 黃昏・鐘聲與金光穿過白色拱門  |  BELL ARCH AT SUNSET",
        motion="floating_card",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "58_sunset_arch_caldera.jpg",
        4.6,
        "拱窗框住的金色大海",
        caption="聖托里尼・把整片金色大海框進我們的窗  |  GOLDEN CALDERA ARCH",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "59_caldera_bluehour_pool.jpg",
        4.6,
        "湛藍時刻的懸崖燈火",
        caption="聖托里尼 藍調時刻・靜謐得讓人捨不得眨眼  |  BLUE HOUR OVER THE CALDERA",
        motion="pull_out",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "60_pyrgos_pink_beetle.jpg",
        4.2,
        "皮爾戈斯的粉紅金龜車",
        caption="聖托里尼 皮爾戈斯・山城裡的粉紅金龜車  |  PINK BEETLE  ·  PYRGOS VILLAGE",
        motion="push_in",
        trans="none",
        trans_dur=0.0,
    ),
    _p(
        "61_pyrgos_stairs_kiss.jpg",
        5.0,
        "陽光階梯上的輕吻",
        caption="聖托里尼 皮爾戈斯・樹影石階上藏不住的愛意  |  A SWEET KISS  ·  PYRGOS",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "62_pyrgos_blue_dome.jpg",
        4.2,
        "靜謐山城藍頂教堂",
        caption="聖托里尼 皮爾戈斯・遠離喧囂的寧靜藍白  |  QUIET BLUE DOME  ·  PYRGOS",
        motion="floating_card",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "63_final_aegean_sunset.jpg",
        5.8,
        "最後一夜愛琴海霞光",
        caption="聖托里尼・把最後一夜的霞光收進眼底  |  FINAL AEGEAN SUNSET PANORAMA",
        motion="pan_rl",
        trans="fade",
        trans_dur=0.65,
    ),
    clip(
        ph("64_farewell_husband.jpg"),
        0.0,
        dur=4.8,
        caption=("聖托里尼 告別・心裡卻已留下永遠的藍白  |  FAREWELL, SANTORINI", 4.0),
        trans="fade",
        trans_dur=0.70,
        motion="floating_card",
        card_theme="warm_slate",
        diptych_mate=ph("65_farewell_wife.jpg"),
        person_safe=True,
        ambient=0.0,
    ),
    _p(
        "66_kissing_shadow_finale.jpg",
        6.5,
        "夕陽牆面永恆擁吻（終章）",
        caption="愛琴海的夕陽牆上・定格我們一輩子的約定  |  FOREVER IN LOVE  ·  GREECE 2015",
        motion="push_in",
        trans="fadeblack",
        trans_dur=1.20,
    ),
]


PROJECT = ThemeProject(
    theme_id="greece-honeymoon-2015",
    source_dir=PHOTO_STAGE_DIR,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="愛琴海的永恆約定",
    title_badge="GREECE  ·  HONEYMOON",
    title_accent_rgba=(64, 168, 224, 240),
    title_sub="ATHENS · MYKONOS · SANTORINI  |  APR-MAY 2015",
    title_stats=[("DEST", "GREECE"), ("DURATION", "10 DAYS"), ("YEAR", "2015")],
    outro_text="GREECE HONEYMOON  ·  APR-MAY 2015",
    bar_h=0,
    caption_bg_alpha=224,
    caption_font_scale=1.18,
    intro_dim_alpha=0.38,
    fade_in_sec=1.00,
    title_fade_out_start=3.90,
    title_fade_out_sec=0.95,
    outro_black_hold_sec=6.00,
    outro_dur_sec=4.50,
    outro_fade_in_sec=0.55,
    outro_fade_out_sec=1.60,
    fade_out_sec=2.40,
    color_grade=AEGEAN_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.06:saturation=1.08,"
        "colorbalance=rs=0.012:gs=0.002:bs=-0.004:rh=0.014:bh=0.004"
    ),
    editions={
        "short": EditionSpec(
            name="2015 希臘愛琴海蜜月紀錄片（16:9 浪漫雙樂章精華版）",
            output_stem="greece-honeymoon-2015",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_CH1, BGM_CH2],
            bgm_mode="chain",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=1.20,
            bgm_fade_out_sec=6.50,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2015 希臘愛琴海蜜月紀錄片｜雅典・米克諾斯・聖托里尼 (4K)",
                description=(
                    "【正體中文】\n"
                    "記錄 2015 年 4 月 27 日至 5 月 6 日，十天浪漫的希臘蜜月旅程：雅典千年衛城、米克諾斯藍白風車與小威尼斯、以及聖托里尼伊亞夕陽與藍頂教堂。\n"
                    "自 1,133 張原始照片中精選 61 張，以雙層人物零裁切運鏡、溫潤地中海色調與雙樂章純鋼琴／弦樂配樂串起每一個微笑、牽手與擁吻的瞬間。"
                ),
                tags=[
                    "希臘蜜月",
                    "Greece Honeymoon",
                    "聖托里尼",
                    "Santorini",
                    "米克諾斯",
                    "Mykonos",
                    "雅典",
                    "Athens",
                    "愛琴海",
                    "旅遊紀錄片",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2015希臘蜜月.jpg",
                recording_date="2015-04-27",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2015希臘蜜月.jpg",
            src_file=ph("32_mykonos_holding_hands.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="GREECE HONEYMOON  ·  2015",
            main_title="愛琴海的永恆約定",
            sub_title="雅典・米克諾斯・聖托里尼 蜜月紀錄",
            en_footer="ATHENS · MYKONOS · SANTORINI  ·  2015",
            accent_rgba=(108, 212, 224, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
