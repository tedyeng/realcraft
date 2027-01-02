#!/usr/bin/env python3
"""
主題專案檔：2016 關西賞楓紀錄片 (projects/kansai_autumn_2016.py)

嚴格依據 2016/11/11–11/17 實際拍攝素材（638 張 JPG，無影片）真實時間軸編排：
  - 自 Fujifilm X-T10 / Ricoh GR 原始轉檔照片中精選 64 張，編排為五幕呼吸節奏分鏡
    （總長約 4m04s，精準貼合配樂自然鋼琴尾音收束）。
  - 五幕真實旅程時間軸：
      - Act I（11/11）：京都高雄・神護寺・西明寺紅橋・東本願寺與京都車站
      - Act II（11/12）：比叡山延曆寺・琵琶湖・坂本纜車與日吉大社
      - Act III（11/13）：奈良公園鹿影・東大寺鏡池・春日大社・浮見堂與大阪道頓堀
      - Act IV（11/14–11/15）：大阪秋色日常・卡娜赫拉咖啡廳・星乃珈琲與大阪城金黃銀杏
      - Act V（11/16–11/17）：神戶市立森林植物園紅葉倒影・梅田藍調水池與天王寺通天閣終章
  - 全片啟用統一暖灰浮雕邊框與人物零裁切保護（`person_safe=True`）：
      除開場 #01 Hero 滿版呈現主標題外，#02–#64 所有橫式與直式照片統一採用
      `motion="floating_card"` + `card_theme="warm_slate"`，邊框一致且人物、全景與高塔 100% 零裁切。
  - 三樂章溫暖分段配樂（v4 呼吸留白・秋風橋接・統一 EQ/LUFS/空間殘響，由 `tools/build_kansai_autumn_2016_score.py` 建置）：
      - 4 處城市／章節切換均採 `fadeblack (0.90s)` 搭配柔和秋風落葉環境音（`-27 dB`）橋接：
        `01:01.40`（京都→比叡山，疊 `-25 dB` 微弱風鈴）、`01:49.65`（日吉→奈良，換曲留白 `0.65s`）、
        `02:31.95`（道頓堀→大阪日常）、`03:07.25`（大阪車站→神戶森林植物園，換曲留白 `0.75s`）。
      - Movement I（Act I 高雄・Act II 比叡山與日吉大社）：`my-thoughts-are-with-you_zkNYWzHd.mp3`（溫柔慢板指彈木吉他）
      - Movement II（Act III 奈良鹿影與東大寺・Act IV 大阪咖啡廳美食與銀杏）：`acoustic-loop-10_zyj2_N4u.mp3`（100% 未使用過之溫暖木吉他）
      - Movement III（Act V 神戶市立森林植物園・梅田與天王寺通天閣終章）：`Romantic.wav`（慢速純鋼琴尾段自然收束）

執行方式：
  .venv/bin/python projects/kansai_autumn_2016.py --preflight
  .venv/bin/python projects/kansai_autumn_2016.py --edition short --preview --sync-doc --review
  .venv/bin/python projects/kansai_autumn_2016.py --edition short --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Photos" / "2016" / "關西賞楓"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_kansai_autumn_2016"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "kansai_autumn_2016_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))
DEFAULT_MUSIC_DIR = PHOTO_STAGE_DIR
SCORE_BUILDER = REPO_ROOT / "tools" / "build_kansai_autumn_2016_score.py"
CUSTOM_SCORE_PATH = PHOTO_STAGE_DIR / "kansai_autumn_2016_score.wav"


def ensure_custom_score() -> None:
    """若三樂章秋楓配樂母帶缺檔，自動呼叫建置腳本重新產出。"""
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


# 柔和暖潤的關西秋楓電影調色：保留楓紅層次與自然膚色，避免過飽和
AUTUMN_GRADE = (
    "eq=gamma=1.01:contrast=1.04:saturation=1.05,"
    "colorbalance=rs=0.010:gs=0.002:bs=-0.006:rh=0.008:bh=-0.004"
)

BGM_MAIN = "kansai_autumn_2016_score.wav"


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "floating_card",
    trans: str = "fade",
    trans_dur: float = 0.45,
    card_theme: str = "warm_slate",
    motion_amount: float = 0.030,
) -> dict:
    """建立統一風格且確保人物與建築零裁切的靜態照片分鏡。"""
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


SHORT_CLIPS = [
    # ═══════════════════════════════════════════════════════════════════════
    # Act I — 京都高雄・神護寺、西明寺與東本願寺 (11/11)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "01_saimyoji_red_bridge_hero.jpg",
        5.2,
        caption="",
        motion="push_in",
        trans="fade",
        trans_dur=0.60,
    ),
    _p(
        "02_jingoji_teahouse.jpg",
        3.6,
        caption="神護寺・深秋山林裡的茅草茶屋  |  JINGO-JI  ·  AUTUMN TEAHOUSE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "03_jingoji_tanuki_umbrella.jpg",
        3.2,
        caption="神護寺・紅傘與狸貓的可愛迎賓  |  JINGO-JI  ·  RED UMBRELLA & TANUKI",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "04_jingoji_sign.jpg",
        3.2,
        caption="高雄神護寺・踏入古剎紅葉之門  |  TAKAO  ·  JINGO-JI TEMPLE GATE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "05_jingoji_maple_starburst.jpg",
        3.6,
        caption="神護寺・陽光穿透火紅楓葉的星芒  |  JINGO-JI  ·  SUNBURST THROUGH MAPLES",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "06_jingoji_portrait.jpg",
        3.8,
        caption="神護寺・暖陽與楓林間的微笑時刻  |  JINGO-JI  ·  AUTUMN PORTRAIT",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "07_jingoji_hall_maples.jpg",
        4.2,
        caption="神護寺金堂・雙楓相映的古樸建築  |  JINGO-JI  ·  KONDO HALL IN CRIMSON",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "08_jingoji_udon_portrait.jpg",
        3.5,
        caption="山中休憩・紅傘下的一碗熱烏龍麵  |  JINGO-JI  ·  WARM UDON BREAK",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "09_jingoji_tiny_leaf.jpg",
        3.3,
        caption="拾起秋日・掌心裡的一片小紅葉  |  TAKAO  ·  A TINY MAPLE LEAF",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "10_saimyoji_bridge_portrait.jpg",
        3.9,
        caption="西明寺指月橋・停留在朱紅與楓海之間  |  SAIMYO-JI  ·  SHIGETSU BRIDGE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "11_saimyoji_hall_red.jpg",
        3.8,
        caption="西明寺本堂・層層燃燒的紅葉山坡  |  SAIMYO-JI  ·  MAPLE HILLSIDE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "12_saimyoji_corridor.jpg",
        3.5,
        caption="西明寺迴廊・深邃木框裡的秋色畫卷  |  SAIMYO-JI  ·  CORRIDOR FRAME",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "13_saimyoji_tatami_window.jpg",
        4.3,
        caption="西明寺・榻榻米窗邊靜賞庭院楓紅  |  SAIMYO-JI  ·  TATAMI WINDOW VIEW",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "14_saimyoji_silhouette.jpg",
        3.9,
        caption="西明寺・窗前紅葉逆光裡的靜謐剪影  |  SAIMYO-JI  ·  AUTUMN SILHOUETTE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "15_higashi_honganji_roof.jpg",
        3.3,
        caption="東本願寺・藍天下宏偉的飛簷屋脊  |  HIGASHI HONGAN-JI  ·  GRAND ROOF",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "16_higashi_honganji_shadow_portrait.jpg",
        3.9,
        caption="東本願寺・夕陽拉長的黃金影子  |  HIGASHI HONGAN-JI  ·  GOLDEN SHADOWS",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "17_kyoto_station_night.jpg",
        3.6,
        caption="京都車站・入夜後點亮的聖誕燈飾  |  KYOTO STATION  ·  NIGHT ILLUMINATION",
        motion="floating_card",
        trans="fadeblack",
        trans_dur=0.90,
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act II — 比叡山延曆寺、琵琶湖與日吉大社 (11/12)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "18_eizan_cable_track.jpg",
        3.4,
        caption="叡山纜車・穿梭在紅葉隧道中的軌道  |  EIZAN CABLE  ·  AUTUMN TRACKS",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "19_eizan_ropeway_maple.jpg",
        3.5,
        caption="叡山空中纜車・漂浮於染紅的山谷之上  |  EIZAN ROPEWAY  ·  ABOVE THE MAPLES",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "20_hiei_giant_cedar.jpg",
        3.6,
        caption="比叡山・雙手環抱千年巨杉的溫度  |  MT. HIEI  ·  ANCIENT CEDAR",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "21_enryakuji_temizuya.jpg",
        3.3,
        caption="延曆寺手水舍・落葉點綴的清澈山泉  |  ENRYAKU-JI  ·  TEMIZUYA FOUNTAIN",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "22_enryakuji_crimson_canopy.jpg",
        3.8,
        caption="比叡山延曆寺・鋪天蓋地的深紅楓幕  |  ENRYAKU-JI  ·  CRIMSON CANOPY",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "23_enryakuji_arms_open.jpg",
        3.9,
        caption="比叡山・張開雙臂擁抱整片秋日森林  |  ENRYAKU-JI  ·  EMBRACING AUTUMN",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "24_enryakuji_konpon_chudo.jpg",
        3.6,
        caption="延曆寺根本中堂・晴空下的千年古剎  |  ENRYAKU-JI  ·  KONPON CHUDO",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "25_enryakuji_eaves_gold.jpg",
        3.6,
        caption="延曆寺・金黃楓影輕拂莊嚴飛簷  |  ENRYAKU-JI  ·  GOLDEN EAVES",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "26_enryakuji_bell_portrait.jpg",
        3.7,
        caption="開運之鐘・敲響山林裡的祈福鐘聲  |  ENRYAKU-JI  ·  TEMPLE BELL",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "27_lake_biwa_panorama.jpg",
        4.1,
        caption="比叡山展望台・遠眺蔚藍開闊的琵琶湖  |  MT. HIEI  ·  LAKE BIWA PANORAMA",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "28_sakamoto_cable_portrait.jpg",
        3.5,
        caption="坂本纜車・緩緩駛向湖畔小鎮的下山路  |  SAKAMOTO CABLE  ·  DESCENT",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "29_hiyoshi_sanno_torii.jpg",
        3.7,
        caption="日吉大社・獨具特色的山王鳥居  |  HIYOSHI TAISHA  ·  SANNO TORII",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "30_hiyoshi_sign.jpg",
        3.1,
        caption="日吉大社・秋日陽光灑落朱紅參道  |  HIYOSHI TAISHA  ·  AUTUMN APPROACH",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "31_hiyoshi_main_hall.jpg",
        3.7,
        caption="日吉大社・古柏與紅葉環抱的莊嚴拜殿  |  HIYOSHI TAISHA  ·  MAIN HALL",
        motion="floating_card",
        trans="fadeblack",
        trans_dur=0.90,
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act III — 奈良古都鹿影、東大寺、春日大社與大阪道頓堀 (11/13)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "32_nara_park_carpet.jpg",
        3.6,
        caption="奈良公園・落楓鋪成的秋日紅地毯  |  NARA PARK  ·  AUTUMN CARPET",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "33_nara_deer_feeding.jpg",
        3.8,
        caption="奈良公園・紅葉樹下與小鹿的溫柔互動  |  NARA PARK  ·  FEEDING THE DEER",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "34_todaiji_daibutsuden.jpg",
        3.7,
        caption="東大寺大佛殿・千年木造巨構的氣勢  |  TODAI-JI  ·  DAIBUTSUDEN HALL",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "35_todaiji_pond_reflection.jpg",
        5.0,
        caption="東大寺鏡池・秋楓與古殿倒映的絕景  |  TODAI-JI  ·  KAGAMI-IKE REFLECTION",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "36_nara_deer_maples_portrait.jpg",
        4.1,
        caption="奈良・漫天紅楓下與鹿群相遇的午後  |  NARA  ·  DANCING WITH DEER",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "37_nara_moss_leaves.jpg",
        3.5,
        caption="奈良林間・靜謐青苔上的點點落紅  |  NARA  ·  MOSS & FALLEN MAPLES",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "38_kasuga_taisha_gate.jpg",
        3.6,
        caption="春日大社・朱紅南門映照古老森意  |  KASUGA TAISHA  ·  VERMILION GATE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "39_kasuga_stag_light.jpg",
        4.2,
        caption="春日森徑・林光中昂首挺立的梅花鹿  |  KASUGA FOREST  ·  STAG IN LIGHT",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "40_ukimido_reflection.jpg",
        4.8,
        caption="鷺池浮見堂・水波輕漾的古亭秋色倒影  |  UKIMIDO  ·  PAVILION REFLECTION",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "41_dotonbori_glico_night.jpg",
        3.5,
        caption="大阪道頓堀・入夜後五光十色的霓虹河岸  |  DOTONBORI  ·  NEON NIGHT",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "42_dotonbori_takoyaki.jpg",
        3.4,
        caption="大阪街頭・滋滋作響的現烤章魚燒  |  DOTONBORI  ·  FRESH TAKOYAKI",
        motion="floating_card",
        trans="fadeblack",
        trans_dur=0.90,
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act IV — 大阪秋色日常與黃金銀杏 (11/14–11/15)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "43_kanahei_cafe_couple.jpg",
        3.8,
        caption="心齋橋・與卡娜赫拉的可愛午後合照  |  SHINSAIBASHI  ·  KANAHEI CAFE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "44_kanahei_pancake.jpg",
        3.3,
        caption="主題咖啡廳・捨不得切開的聯名鬆餅  |  OSAKA  ·  CUTE PANCAKE PLATE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "45_hoshino_souffle.jpg",
        3.4,
        caption="星乃珈琲・香氣四溢的厚燒舒芙蕾  |  HOSHINO COFFEE  ·  SOUFFLE PANCAKE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "46_osaka_autumn_avenue.jpg",
        3.7,
        caption="大阪秋林・落葉鋪滿的安靜林蔭大道  |  OSAKA  ·  FALLEN LEAF AVENUE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "47_osaka_autumn_portrait.jpg",
        3.8,
        caption="大阪秋林・在微涼落葉中放慢腳步  |  OSAKA  ·  STROLL IN AUTUMN",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "48_osaka_castle_moat_ginkgo.jpg",
        3.6,
        caption="大阪城護城河・石垣與金黃銀杏相輝映  |  OSAKA CASTLE  ·  GOLDEN MOAT",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "49_osaka_ginkgo_avenue_portrait.jpg",
        3.8,
        caption="黃金銀杏大道・停留在最溫暖的秋天裡  |  OSAKA  ·  GINKGO PROMENADE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "50_osaka_history_museum_pool.jpg",
        3.8,
        caption="大阪歷史博物館・水池倒映藍天與銀杏  |  OSAKA  ·  MUSEUM REFLECTING POOL",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "51_fukutaro_okonomiyaki.jpg",
        3.3,
        caption="福太郎・鐵板上熱騰騰的道地大阪燒  |  OSAKA  ·  FUKUTARO OKONOMIYAKI",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "52_osaka_station_twilight.jpg",
        3.7,
        caption="大阪車站時之廣場・穹頂下的華麗燈海  |  OSAKA STATION  ·  TWILIGHT ATRIUM",
        motion="floating_card",
        trans="fadeblack",
        trans_dur=0.90,
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act V — 神戶市立森林植物園紅葉倒影與大阪終章 (11/16–11/17)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "53_kobe_arboretum_entrance.jpg",
        3.7,
        caption="神戶市立森林植物園・迎面而來的彩林大道  |  KOBE ARBORETUM  ·  AUTUMN TRAIL",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "54_kobe_arboretum_metasequoia_art.jpg",
        3.6,
        caption="森林植物園・水杉林間的冬日藝術裝置  |  KOBE  ·  METASEQUOIA ART",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "55_kobe_arboretum_canopy_pond.jpg",
        4.0,
        caption="森林植物園・層次漸染的紅葉與靜水  |  KOBE  ·  LAYERED MAPLE POND",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "56_kobe_arboretum_crimson_garden.jpg",
        3.9,
        caption="森林植物園・深紅與金黃交織的秋日庭園  |  KOBE  ·  CRIMSON & GOLD",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "57_kobe_arboretum_pano.jpg",
        4.6,
        caption="長谷池寬景・環湖燃燒的秋色倒影全景  |  KOBE  ·  HASE-IKE PANORAMA",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "58_kobe_maple_heart_hands.jpg",
        4.0,
        caption="楓葉之框・用雙手把溫暖秋天留住  |  KOBE  ·  FRAMING THE AUTUMN",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "59_kobe_maple_boots.jpg",
        3.4,
        caption="足跡・踩過滿地火紅的秋日絨毯  |  KOBE  ·  FOOTSTEPS IN MAPLES",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "60_kobe_crimson_wave.jpg",
        4.0,
        caption="森林植物園・如浪潮般湧現的火紅楓林  |  KOBE  ·  CRIMSON WAVE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "61_kobe_pond_reflection.jpg",
        4.2,
        caption="長谷池・倒映在鏡面湖水裡的晚秋詩意  |  KOBE  ·  MIRROR LAKE",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "62_kobe_metasequoia_sun.jpg",
        4.0,
        caption="水杉林逆光・穿透金黃枝葉的午後暖陽  |  KOBE  ·  SUNLIT METASEQUOIA",
        motion="floating_card",
        trans="fade",
    ),
    _p(
        "63_grand_front_osaka_night.jpg",
        4.2,
        caption="梅田梅北廣場・藍調夜色中的水池光球  |  UMEDA  ·  BLUE HOUR LANTERNS",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "64_tennoji_tsutenkaku_finale.jpg",
        5.8,
        caption="天王寺河底池・通天閣倒影與 2016 關西秋旅終章  |  OSAKA  ·  KANSAI AUTUMN 2016",
        motion="floating_card",
        trans="fadeblack",
        trans_dur=1.00,
    ),
]


PROJECT = ThemeProject(
    theme_id="kansai-autumn-2016",
    source_dir=PHOTO_STAGE_DIR,
    music_dir=DEFAULT_MUSIC_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="關西賞楓・秋色紀行",
    title_badge="JAPAN  ·  AUTUMN 2016",
    title_accent_rgba=(232, 118, 72, 240),
    title_sub="KYOTO · MT. HIEI · NARA · OSAKA · KOBE  |  NOV 11–17, 2016",
    title_stats=[("DEST", "KANSAI"), ("DURATION", "7 DAYS"), ("SEASON", "AUTUMN")],
    outro_text="KYOTO · MT. HIEI · NARA · OSAKA · KOBE  ·  NOV 2016",
    bar_h=0,
    caption_bg_alpha=236,
    caption_font_scale=1.22,
    intro_dim_alpha=0.40,
    fade_in_sec=1.00,
    title_fade_out_start=3.60,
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
        "short": EditionSpec(
            name="2016 關西賞楓旅遊紀錄片（16:9 完整七日精華版）",
            output_stem="kansai-autumn-2016",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_MAIN],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=False,
            ambient_volume="0.00",
            audio_ramp_sec=1.20,
            bgm_fade_out_sec=5.50,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2016 關西賞楓紀錄片｜高雄神護寺・比叡山・奈良東大寺・大阪銀杏・神戶森林植物園 (4K)",
                description=(
                    "【正體中文】\n"
                    "記錄 2016 年 11 月 11 日至 17 日，七天關西紅葉紀行：京都高雄神護寺與西明寺紅橋、"
                    "比叡山延曆寺與遠眺琵琶湖、日吉大社山王鳥居、奈良公園鹿影與東大寺鏡池倒影、"
                    "大阪城金黃銀杏與道頓堀夜景，最後在神戶市立森林植物園火紅倒影與天王寺通天閣劃下句點。\n"
                    "全片採用人物與建築零裁切保護，搭配雙語故事字幕與抒情鋼琴弦樂配樂。"
                ),
                tags=[
                    "關西賞楓",
                    "京都楓葉",
                    "神護寺",
                    "西明寺",
                    "比叡山延曆寺",
                    "日吉大社",
                    "奈良東大寺",
                    "浮見堂",
                    "神戶市立森林植物園",
                    "大阪銀杏",
                    "Kansai Autumn",
                    "旅遊紀錄片",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2016關西賞楓.jpg",
                recording_date="2016-11-11",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2016關西賞楓.jpg",
            src_file=ph("01_saimyoji_red_bridge_hero.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="KANSAI AUTUMN  ·  2016",
            main_title="關西賞楓・秋色紀行",
            sub_title="京都・比叡山・奈良・大阪・神戶 七日紅葉紀實",
            en_footer="KYOTO · MT. HIEI · NARA · OSAKA · KOBE  ·  2016",
            accent_rgba=(248, 178, 118, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    ensure_custom_score()
    run_theme_cli(PROJECT)
