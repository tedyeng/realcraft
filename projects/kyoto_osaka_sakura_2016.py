#!/usr/bin/env python3
"""
主題專案檔：2016 京阪姬路賞櫻紀錄片 (projects/kyoto_osaka_sakura_2016.py)

嚴格依據 2016/04/04–04/08 實際拍攝素材（688 張 JPG，無影片）編排：
  - 自 Fujifilm / Ricoh GR / Olympus 原始照片中精選 65 張，編排為 63 段呼吸節奏分鏡
    （含 2 組直式對應雙拼 Diptych，總長約 3m58s，精準貼合配樂自然尾音收束）。
  - 五幕真實旅程時間軸：
      - Act I（04/04）：大阪城天守閣與大川河畔櫻色序曲
      - Act II（04/05）：鴨川・高野川・叡山電車・哲學之道・蹴上傾斜鐵道・祇園白川・圓山公園
      - Act III（04/05）：東山黃昏・八坂神社・法觀寺八坂之塔・清水寺夕照星芒與藍調夜櫻
      - Act IV（04/06）：嵐山野宮神社・天龍寺・大河內山莊・竹林・渡月橋・嵐電・花吹雪・大阪夕暮
      - Act V（04/07–04/08）：心齋橋雨日和牛饗宴・姬路城白鷺天守與櫻雪地毯終章
  - 全片啟用雙層人物零裁切保護（`person_safe=True`）：
      所有直式人像、群體合照、以及天守閣／五重塔／鳥居等高聳建築均採 `floating_card` 或 `diptych_mate` 完整保留原圖；
      僅構圖餘裕充裕之橫幅全景套用極柔和 Ken Burns 緩慢運鏡。
  - 全新未曾使用過之「單一母帶」溫暖輕爵士春櫻配樂（由 `tools/build_kyoto_osaka_2016_score.py` 產出）：
      - 來源：`~/Music/Instrumental Music/school-of-smooth_Myv6gvSO.mp3`（100% 未使用過，全片單一調性與穩定律動）
      - 精準節拍與和聲對齊延展：`t_a=50.25s ↔ t_b=87.60s`（`+37.35s`），原曲自然結尾剛好落在片尾落款！
      - 夜櫻段微調（`01:31–01:57`）：平滑漸入低通濾波（`4.2 kHz`）與 `-2.0 dB` 柔和收斂，不切歌、不變調。

執行方式：
  .venv/bin/python projects/kyoto_osaka_sakura_2016.py --preflight
  .venv/bin/python projects/kyoto_osaka_sakura_2016.py --edition short --preview --sync-doc --review
  .venv/bin/python projects/kyoto_osaka_sakura_2016.py --edition short --thumbnails --sync-doc --clean-cache
"""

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
        str(Path.home() / "Photos" / "2016" / "京都大阪賞櫻"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_kyoto_osaka_2016"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "kyoto_osaka_sakura_2016_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))

DEFAULT_MUSIC_DIR = PHOTO_STAGE_DIR
SCORE_BUILDER = REPO_ROOT / "tools" / "build_kyoto_osaka_2016_score.py"
CUSTOM_SCORE_PATH = PHOTO_STAGE_DIR / "kyoto_osaka_2016_score.wav"


def ensure_custom_score() -> None:
    """若單一母帶春櫻輕爵士配樂缺檔，自動呼叫建置腳本重新產出。"""
    if CUSTOM_SCORE_PATH.is_file() and CUSTOM_SCORE_PATH.stat().st_size > 0:
        return
    if SCORE_BUILDER.is_file():
        subprocess.run(
            [sys.executable, str(SCORE_BUILDER), "--out", str(CUSTOM_SCORE_PATH)],
            check=True,
        )


# Module import must stay side-effect free for CI/test discovery (~/Music unavailable on runners).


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


# 柔和通透的春日粉櫻電影調色：微提亮度與淡粉層次，保持膚色自然乾淨
SAKURA_GRADE = (
    "eq=gamma=1.02:contrast=1.04:saturation=1.06,"
    "colorbalance=rs=0.012:gs=0.002:bs=0.002:rh=0.010:bh=0.006"
)

BGM_MAIN = "kyoto_osaka_2016_score.wav"


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "floating_card",
    trans: str = "fade",
    trans_dur: float = 0.45,
    card_theme: str = "warm_slate",
    diptych_mate: str | None = None,
    motion_amount: float = 0.032,
) -> dict:
    """建立統一風格且確保人物與建築零裁切的靜態照片分鏡。"""
    eff_td = trans_dur if trans != "none" else 0.0
    cap_dur = round(max(2.9, dur - eff_td - 0.14), 2) if caption else 0.0
    kwargs = dict(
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
    if diptych_mate:
        kwargs["diptych_mate"] = ph(diptych_mate)
    return clip(ph(filename), 0.0, **kwargs)


SHORT_CLIPS = [
    # ═══════════════════════════════════════════════════════════════════════
    # Act I — 大阪城與大川河畔櫻色序曲 (04/04)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "01_osaka_castle_hero.jpg",
        5.0,
        caption="",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "02_okawa_boats.jpg",
        3.6,
        caption="大川河畔・遊船與粉櫻相映的午後  |  OKAWA RIVER  ·  BOATS IN BLOOM",
        motion="push_in",
        trans="none",
    ),
    _p(
        "03_osaka_moat_family3.jpg",
        3.8,
        caption="大阪城護城河・櫻花滿開的合照時光  |  OSAKA CASTLE MOAT  ·  SPRING PORTRAIT",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "04_osaka_couple_bench.jpg",
        3.6,
        caption="石椅上的並肩微笑・春日旅程序曲  |  MOMENT BY THE BLOSSOMS",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "05_osaka_sister_bench.jpg",
        3.4,
        caption="櫻雪護城河畔・輕鬆愜意的午後  |  CHERRY BLOSSOM PROMENADE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "06_okawa_cruise_top.jpg",
        3.2,
        caption="俯瞰大川・水上巴士穿梭白色櫻岸  |  AQUA LINER ON OKAWA RIVER",
        motion="pull_out",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "07_okawa_yatai_dusk.jpg",
        3.4,
        caption="黃昏屋台街・熱鬧揭開賞櫻之夜  |  DUSK FESTIVAL STALLS  ·  OSAKA",
        motion="push_in",
        trans="none",
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act II — 京都河畔・哲學之道・蹴上・祇園白川 (04/05)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "08_kamogawa_stones.jpg",
        3.6,
        caption="鴨川跳烏龜・踏著春日微風出發  |  KAMOGAWA STEPPING STONES  ·  KYOTO",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "09_takanogawa_corgi.jpg",
        3.6,
        caption="高野川河堤・櫻花草坡與可愛柯基  |  TAKANOGAWA BANK  ·  SPRING ENCOUNTER",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "10_takanogawa_couple.jpg",
        3.6,
        caption="粉櫻天幕下・靜靜享受京都早晨  |  UNDER THE SAKURA CANOPY",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "11_eizan_train_sakura.jpg",
        3.4,
        caption="叡山電車・緩緩駛過櫻花隧道  |  EIZAN RAILWAY  ·  BLOOM TUNNEL",
        motion="push_in",
        trans="none",
    ),
    _p(
        "12_philosopher_canal.jpg",
        3.6,
        caption="哲學之道・花枝垂落的靜謐水道  |  PHILOSOPHER'S PATH  ·  CANAL IN BLOOM",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "13_philosopher_sign.jpg",
        3.4,
        caption="哲學之道牌樓・留下花季足跡  |  TETSU-GAKU NO MICHI  ·  KYOTO",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "14_philosopher_group.jpg",
        3.8,
        caption="櫻樹下的歡笑・同行是最好的風景  |  TOGETHER BENEATH THE BLOSSOMS",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "15_keage_picnic.jpg",
        3.6,
        caption="鋪開野餐墊・共享京都的暖陽午後  |  HANAMI PICNIC IN KYOTO",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "16_keage_rail_wide.jpg",
        3.6,
        caption="蹴上傾斜鐵道・無邊際的櫻花大道  |  KEAGE INCLINE  ·  KYOTO",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "17_keage_rail_p1.jpg",
        4.2,
        caption="鐵道與櫻影・定格青春好心情  |  KEAGE INCLINE  ·  PORTRAIT DIPTYCH",
        motion="floating_card",
        diptych_mate="18_keage_rail_p2.jpg",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "19_keage_blue_sky.jpg",
        3.2,
        caption="仰望晴空・粉櫻與蔚藍交織  |  SAKURA AGAINST THE SPRING SKY",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "20_shirakawa_machiya.jpg",
        3.4,
        caption="祇園白川・町家木格窗外的春色  |  GION SHIRAKAWA  ·  MACHIYA & SAKURA",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "21_shirakawa_canal.jpg",
        3.6,
        caption="巽橋流水畔・最經典的京都風情  |  TATSUMI BRIDGE  ·  GION",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "22_maruyama_weeping.jpg",
        4.0,
        caption="圓山公園・仰望蒼天下的巨大枝垂櫻  |  MARUYAMA PARK  ·  WEEPING CHERRY",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "23_cafe_moms.jpg",
        3.4,
        caption="午後咖啡館・歇腳聊天的溫暖笑容  |  AFTERNOON TEA BREAK",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "24_cafe_guidebook.jpg",
        3.2,
        caption="翻開旅遊書・規劃下一站京都風景  |  PLANNING THE NEXT STOP",
        motion="floating_card",
        trans="none",
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act III — 東山黃昏・法觀寺・清水寺夕照與夜櫻 (04/05)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "25_yasaka_shrine.jpg",
        3.4,
        caption="八坂神社・藍天下朱紅耀眼的古殿  |  YASAKA SHRINE  ·  HIGASHIYAMA",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "26_hokanji_pagoda_wide.jpg",
        3.6,
        caption="法觀寺八坂之塔・櫻花簇擁的古塔  |  HOKAN-JI PAGODA  ·  KYOTO",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "27_hokanji_alley.jpg",
        3.6,
        caption="八坂通石板路・走進夕陽斜照的時光  |  YASAKA-DORI  ·  GOLDEN HOUR",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "28_kiyomizu_gate.jpg",
        3.4,
        caption="清水寺仁王門・暮色中的莊嚴紅門  |  KIYOMIZU-DERA  ·  NIO-MON GATE",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "29_kiyomizu_sunburst.jpg",
        4.2,
        caption="清水寺夕照・金色星芒灑落山谷  |  SUNBURST OVER KIYOMIZU-DERA",
        motion="push_in",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "30_kyoto_tower_sunset.jpg",
        3.6,
        caption="遠眺京都塔・整座古都染上橘金晚霞  |  KYOTO TOWER AT SUNSET",
        motion="pull_out",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "31_kiyomizu_eave_gold.jpg",
        3.4,
        caption="飛簷剪影・餘暉中凝結的一瞬  |  SILHOUETTE AGAINST THE DUSK",
        motion="push_in",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "32_kiyomizu_night_stage.jpg",
        4.4,
        caption="清水舞台夜櫻・藍調光影點亮百年木構  |  KIYOMIZU-DERA  ·  NIGHT ILLUMINATION",
        motion="push_in",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "33_kiyomizu_pagoda_p.jpg",
        3.6,
        caption="三重塔夜燈・暮色漸深裡的琥珀光暈  |  THREE-STORY PAGODA  ·  BLUE HOUR",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "34_kiyomizu_night_path.jpg",
        3.4,
        caption="夜間光影迴廊・金光穿透層層枝葉  |  ILLUMINATED TEMPLE PATHWAY",
        motion="push_in",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "35_kiyomizu_reflection.jpg",
        4.2,
        caption="鏡面倒影池・夜櫻如夢似幻映在水面  |  NIGHT SAKURA REFLECTION POND",
        motion="pull_out",
        trans="none",
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act IV — 嵐山野宮竹林・渡月橋・花吹雪・大阪夕暮 (04/06)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "36_nonomiya_torii.jpg",
        3.6,
        caption="野宮神社・青苔庭院與朱紅鳥居  |  NONOMIYA SHRINE  ·  ARASHIYAMA",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "37_tenryuji_petals.jpg",
        3.2,
        caption="天龍寺青苔・灑滿一地溫柔花瓣  |  PETALS ON MOSS  ·  TENRYU-JI",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "38_tenryuji_pond.jpg",
        3.6,
        caption="曹源池庭園・古寺松影與白櫻映水  |  SOGENCHI POND GARDEN  ·  TENRYU-JI",
        motion="pull_out",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "39_tenryuji_group.jpg",
        3.6,
        caption="曹源池畔・四人並肩的嵐山回憶  |  FRIENDS BY SOGENCHI POND",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "40_okochi_rooftop.jpg",
        3.4,
        caption="大河內山莊・櫻海包圍的傳統屋瓦  |  OKOCHI SANSO VILLA  ·  ARASHIYAMA",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "41_bamboo_grove_wide.jpg",
        3.8,
        caption="嵐山竹林小徑・穿越翠綠靜謐的光廊  |  ARASHIYAMA BAMBOO GROVE",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "42_bamboo_canopy.jpg",
        3.2,
        caption="竹海仰望・陽光穿透筆直翠梢  |  SUNLIGHT THROUGH THE BAMBOO",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "43_bamboo_friends.jpg",
        3.6,
        caption="竹林柵欄・留下四人燦爛笑容  |  TOGETHER IN THE BAMBOO GROVE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "44_arashiyama_couple.jpg",
        3.6,
        caption="粉櫻草坡・嵐山午間的悠閒依偎  |  RESTING UNDER THE SAKURA",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "45_arashiyama_river.jpg",
        3.8,
        caption="渡月橋與嵐山・粉紅春意點綴群山  |  TOGETSUKYO BRIDGE  ·  ARASHIYAMA",
        motion="pull_out",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "46_hozu_boats.jpg",
        3.4,
        caption="保津川畔・小舟泛遊春日青山綠水  |  HOZUGAWA RIVER BOATS",
        motion="push_in",
        trans="none",
    ),
    _p(
        "47_randen_tram.jpg",
        3.2,
        caption="嵐電小電車・叮叮噹噹駛回城市  |  RANDEN TRAMWAY  ·  KYOTO",
        motion="push_in",
        trans="none",
    ),
    _p(
        "48_blow_petals_1.jpg",
        4.6,
        caption="大川花吹雪・捧起滿手春櫻輕輕一吹  |  BLOWING SAKURA PETALS  ·  DIPTYCH",
        motion="floating_card",
        diptych_mate="49_blow_petals_2.jpg",
        trans="none",
    ),
    _p(
        "50_sakura_picnic_4.jpg",
        3.6,
        caption="櫻花樹下野餐・滿地落英最動人  |  HANAMI PICNIC  ·  OSAKA",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "51_okawa_red_bridge.jpg",
        3.6,
        caption="紅橋遠望大阪城・春日黃昏的畫框  |  OSAKA CASTLE & CRIMSON BRIDGE",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "52_okawa_sunset_sakura.jpg",
        3.8,
        caption="逆光櫻花・金陽灑落大阪城市天際線  |  GOLDEN HOUR  ·  OSAKA SKYLINE",
        motion="push_in",
        trans="none",
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act V — 雨日大阪美食・姬路城白鷺櫻雪終章 (04/07 – 04/08)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "53_shinsaibashi_rain.jpg",
        3.4,
        caption="雨日心齋橋・霓虹映照微濕街景  |  SHINSAIBASHI  ·  RAINY OSAKA",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "54_wagyu_nabe.jpg",
        3.4,
        caption="和牛鍋物饗宴・雨夜裡最暖心的滋味  |  WAGYU NABE DINNER  ·  OSAKA",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "55_warabimochi.jpg",
        3.2,
        caption="黑糖黃豆粉蕨餅・細緻甜美的收尾  |  WARABIMOCHI DESSERT",
        motion="pull_out",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "56_nishiya_dinner.jpg",
        3.4,
        caption="心齋橋にし家・滿足的微笑合影  |  EVENING AT NISHIYA  ·  OSAKA",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "57_himeji_petal_carpet.jpg",
        3.8,
        caption="姬路城晨景・落櫻鋪成粉紅絨毯  |  HIMEJI CASTLE  ·  PETAL CARPET",
        motion="push_in",
        trans="none",
    ),
    _p(
        "58_himeji_gate_couple.jpg",
        3.6,
        caption="國寶姬路城・木門前開啟白鷺之旅  |  NATIONAL TREASURE HIMEJI CASTLE",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "59_himeji_roof_overlook.jpg",
        3.6,
        caption="登頂遠眺・層層瓦簷包圍粉色城海  |  OVERLOOKING HIMEJI IN BLOOM",
        motion="pull_out",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "60_himeji_tenshu_sakura.jpg",
        4.2,
        caption="白鷺天守與櫻雲・最壯麗的春日名畫  |  WHITE HERON CASTLE & SAKURA",
        motion="floating_card",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "61_himeji_group_sakura.jpg",
        3.8,
        caption="櫻雪草地四人行・把這片春天記住  |  TOGETHER AT HIMEJI CASTLE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "62_himeji_closeup_branch.jpg",
        3.6,
        caption="粉櫻前景・白鷺城牆更顯溫柔典雅  |  CHERRY BLOSSOMS FRAME THE KEEP",
        motion="floating_card",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "63_himeji_couple_carpet.jpg",
        4.0,
        caption="席地而坐・滿滿花瓣是最浪漫的絨毯  |  MOMENT ON THE PETAL CARPET",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "64_himeji_picnic_end.jpg",
        3.8,
        caption="花吹雪野餐・珍藏五日的歡笑與春光  |  FAREWELL PICNIC  ·  HIMEJI",
        motion="floating_card",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "65_himeji_bridge_finale.jpg",
        5.8,
        caption="櫻橋回望白鷺城・2016 春櫻之旅圓滿落幕  |  KYOTO · OSAKA · HIMEJI  ·  2016",
        motion="floating_card",
        trans="fadeblack",
        trans_dur=1.20,
    ),
]


PROJECT = ThemeProject(
    theme_id="kyoto-osaka-sakura-2016",
    source_dir=PHOTO_STAGE_DIR,
    music_dir=DEFAULT_MUSIC_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="京阪姬路・春櫻漫旅",
    title_badge="JAPAN  ·  SPRING 2016",
    title_accent_rgba=(240, 152, 178, 240),
    title_sub="OSAKA · KYOTO · ARASHIYAMA · HIMEJI  |  APR 4–8, 2016",
    title_stats=[("DEST", "KANSAI"), ("DURATION", "5 DAYS"), ("SEASON", "SAKURA")],
    outro_text="KYOTO · OSAKA · HIMEJI  ·  APR 2016",
    bar_h=0,
    caption_bg_alpha=224,
    caption_font_scale=1.24,
    intro_dim_alpha=0.42,
    fade_in_sec=1.00,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    outro_black_hold_sec=5.50,
    outro_dur_sec=4.20,
    outro_fade_in_sec=0.55,
    outro_fade_out_sec=1.60,
    fade_out_sec=2.40,
    color_grade=SAKURA_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.06:saturation=1.08,"
        "colorbalance=rs=0.012:gs=0.002:bs=0.002:rh=0.010:bh=0.006"
    ),
    editions={
        "short": EditionSpec(
            name="2016 京阪姬路賞櫻紀錄片（16:9 完整五日精華版）",
            output_stem="kyoto-osaka-sakura-2016",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_MAIN],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=False,
            ambient_volume="0.00",
            audio_ramp_sec=1.00,
            bgm_fade_out_sec=4.50,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2016 京阪姬路賞櫻紀錄片｜大阪城・哲學之道・清水寺夜櫻・嵐山・姬路城 (4K)",
                description=(
                    "【正體中文】\n"
                    "記錄 2016 年 4 月 4 日至 8 日，五天關西滿開春櫻旅程：大阪城與大川遊船、鴨川與高野川、哲學之道與蹴上傾斜鐵道、"
                    "祇園白川與圓山公園枝垂櫻、清水寺夕照星芒與藍調夜櫻、嵐山竹林與渡月橋、雨日心齋橋和牛饗宴，最後在姬路城粉櫻地毯中劃下句點。\n"
                    "全片採用人物與建築零裁切保護，搭配雙語故事字幕與柔和器樂配樂。"
                ),
                tags=[
                    "京都賞櫻",
                    "大阪賞櫻",
                    "姬路城",
                    "清水寺夜櫻",
                    "嵐山竹林",
                    "哲學之道",
                    "蹴上傾斜鐵道",
                    "Kyoto Sakura",
                    "Osaka",
                    "Himeji Castle",
                    "旅遊紀錄片",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2016京阪姬路賞櫻.jpg",
                recording_date="2016-04-04",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2016京阪姬路賞櫻.jpg",
            src_file=ph("60_himeji_tenshu_sakura.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="KANSAI SAKURA  ·  2016",
            main_title="京阪姬路・春櫻漫旅",
            sub_title="大阪・京都・嵐山・姬路 五日賞櫻紀實",
            en_footer="OSAKA · KYOTO · ARASHIYAMA · HIMEJI  ·  2016",
            accent_rgba=(248, 178, 200, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    ensure_custom_score()
    run_theme_cli(PROJECT)
