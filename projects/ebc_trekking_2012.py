#!/usr/bin/env python3
"""
主題專案檔：2012 尼泊爾聖母峰基地營 EBC 健行十八日紀實 (projects/ebc_trekking_2012.py)

首發實證 ReelCraft V1 (Rev 2)「靜態照片主導紀錄片之雙層人物零裁切自適應運鏡引擎」：
  - 素材盤點：18 天（09/26–10/13）共 3,849 張照片（Nikon D300 / Canon 5D II / Lumix G5 / Lumix TS3）
    ＋ 12 支 1080i 50fps .MTS 實拍影片 ＋ 4 支 EBC 高海拔縮時影片（~/Videos/Timelapse/2012）。
  - Preview v2 改版重點（依使用者與 Gemini Review 回饋）：
      1. 全片 Tier 1 靜態照片改用等速線性緩動 `motion_ease="linear"` 與微幅位移／縮放（`3.5%–4%`），
         複雜構圖／明確地平線改用極緩慢中心縮放（`push_in`/`pull_out`），重點與字幕畫面延長至 `3.6s–5.6s`。
      2. 新增帕克丁當地孩童合照與山村水煙時光 diptych。
      3. 新增同伴高山症發作、當地阿北暖心按摩舒緩照片（含清楚文字說明）。
      4. 完整納入盧卡拉機場飛機起飛至飛出山谷實拍（`00006.MTS` + `00010.MTS`）並收錄真實螺旋槳引擎聲。
      5. 擴充多張精選風景與人文鏡頭，總片長約 `4m50s–4m58s`，並對齊第二樂章 `victory-is-mine` 自然管弦終章尾音（3:13）。
  - 雙層人物零裁切：全片靜態照片一律啟用 `person_safe=True`，含人物橫照走 Tier 1 凸集合視窗邊界插值運鏡，
    `4:3` 頂天立地合照、直式人像與必收雙鏡頭自動走 Tier 2 Living Floating Card / Narrative Diptych（0 像素裁切）。
  - 必收雙鏡頭（使用者指定）：
      1. `58_ebc_yellow_sign.jpg`（`10-05/jpeg/P1040925.JPG`）：EBC 黃色牌子「WAY TO MT. EVEREST B.C.」
      2. `61_ebc_group_photo.jpg`（`10-05/jpeg/P1040937.JPG`）：Base Camp 4 人合照與「Everest Base Camp 2012」布條
  - 全新未使用雙樂章配樂（跨全 repo 27 個 git ref 排重 0 次命中，經 Gemini 無提示盲測零人聲、零浮水印）：
      - Act I–II：`my-thoughts-are-with-you_zknYwZHd.mp3`（溫暖木吉他／電吉他健行啟程律動）
      - Act III–IV：`victory-is-mine_f1HUHXB_.mp3`（氣勢管弦樂攻頂高潮與返程收束）
  - 可重現性：若 `tmp/selected_photos_ebc_trekking_2012/` 被清空，載入時可依 `projects/ebc_trekking_2012_photos.json`
    自動從唯讀 `~/Photos/2012/EBC Trekking` 循序補複製重現。

執行方式：
  .venv/bin/python projects/ebc_trekking_2012.py --preflight
  .venv/bin/python projects/ebc_trekking_2012.py --edition short --preview --sync-doc --review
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

DEFAULT_VIDEO_DIR = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2012" / "EBC Trekking"),
    )
)
PHOTO_SOURCE_ROOT = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2012" / "EBC Trekking"),
    )
)
TIMELAPSE_ROOT = Path(
    os.environ.get(
        "TIMELAPSE_SOURCE_DIR",
        str(Path.home() / "Videos" / "Timelapse" / "2012"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_ebc_trekking_2012"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "ebc_trekking_2012_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def ensure_staged_photos() -> None:
    """若 tmp/selected_photos_ebc_trekking_2012/ 缺檔，依清單 JSON 循序從唯讀原始碟補複製。"""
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


def tl(name: str) -> str:
    return str(TIMELAPSE_ROOT / name)


# 喜馬拉雅清透冷暖平衡色調：統一 Nikon D300 / Canon 5D II / Lumix G5 / Lumix TS3 高海拔反差與藍天層次
HIMALAYA_GRADE = (
    "eq=contrast=1.04:saturation=1.06,"
    "colorbalance=rs=0.004:gs=0.002:bs=0.006:rh=0.010:bh=-0.004"
)
# 照片微調（保持雪白細節與膚色自然）
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.05"
# 藍調晨光與星夜微提亮暗部細節
DAWN_GRADE = (
    "eq=gamma=1.06:contrast=1.04:saturation=1.08,"
    "colorbalance=rs=0.006:gs=0.002:bs=0.010:rh=0.012:bh=-0.004"
)
# 縮時攝影輕微提升反差與暖金日光層次
TL_GRADE = "eq=contrast=1.08:brightness=0.01:saturation=1.08"
# 老式 1080i .MTS 影片對齊現代 DSLR 反差
MTS_GRADE = (
    "eq=contrast=1.07:brightness=0.00:saturation=1.07,"
    "colorbalance=rs=0.008:gs=0.002:bs=-0.004:rh=0.010:bh=-0.004"
)

# 統一從容緩動預設
CALM_EASE = "linear"
CALM_AMT = 0.04

# ==============================================================================
# Edition "short"：2012 EBC 健行十八日完整紀錄片（目標 ~293s / 04:53，雙樂章）
#   Ch1: ~103s (<= 158.2s) | Ch2: ~190s (對齊 victory-is-mine 自然終章尾音 193s)
# ==============================================================================
SHORT_CLIPS = [
    # ===== OPENING HERO（00:00–00:06.0）：阿瑪達布拉姆峰日出縮時 =====
    clip(
        tl("10-02_EBC_Trekking_TimelapseSunrise15fps.mov"),
        36.0, 6.0, hdr=False, trans="none", speed=2.5, mute=True, exposure=TL_GRADE,
    ),

    # ===== ACT I（啟程入山）：加德滿都 → 盧卡拉 → 帕克丁 → 南崎巴札（09/27–09/30）=====
    clip(
        ph("02_ktm_durbar_square.jpg"), 0.0, 3.8, trans="fadeblack", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("加德滿都・杜巴廣場  |  KATHMANDU · 1,400M", 3.0),
    ),
    clip(
        ph("01_ktm_boudhanath_group.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("05_ktm_durbar_sunset.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("06_ktm_aerial_takeoff.jpg"), 0.0, 3.2, trans="fadeblack", trans_dur=0.40,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("飛往盧卡拉  |  FLIGHT TO LUKLA", 2.6),
    ),
    clip(
        ph("13_phakding_trail_kid.jpg"), 0.0, 2.8, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("08_lukla_runway.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("盧卡拉・徒步起點  |  LUKLA · 2,860M", 3.2),
    ),
    clip(
        ph("09_phakding_gate.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("10_phakding_bridge.jpg"), 0.0, 2.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("12_phakding_mani_stone.jpg"), 0.0, 2.6, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    # 使用者新增：帕克丁當地孩童合照與山村水煙時光
    clip(
        ph("80_phakding_kids_group.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("帕克丁村落・與當地孩童同樂  |  PHAKDING · LOCAL KIDS", 3.2),
    ),
    clip(
        ph("81_phakding_hookah_kid_1.jpg"), 0.0, 4.2, trans="none",
        diptych_mate=ph("82_phakding_hookah_kid_2.jpg"), card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("山村水煙時光  |  VILLAGE HOOKAH MOMENTS", 3.0),
    ),
    clip(
        ph("15_namche_morning_peak.jpg"), 0.0, 2.8, trans="fade", trans_dur=0.45,
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("17_namche_hillary_bridge.jpg"), 0.0, 4.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.038,
        exposure=PHOTO_GRADE,
        caption=("希拉蕊吊橋  |  HILLARY SUSPENSION BRIDGE", 3.2),
    ),
    clip(
        ph("18_namche_yaks.jpg"), 0.0, 3.2, trans="none",
        diptych_mate=ph("24_namche_prayer_wheels.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("21_namche_village_mist.jpg"), 0.0, 4.4, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("南崎巴札・雪巴之都  |  NAMCHE BAZAAR · 3,440M", 3.4),
    ),
    clip(
        ph("19_namche_trio.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("22_namche_trekkers_mist.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("25_namche_cloud_peaks.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),

    # ===== ACT II（聖山初現與適應）：湯坡切 → 丁坡切（10/01–10/03）=====
    clip(
        ph("26_tengboche_trail_blue.jpg"), 0.0, 3.2, trans="fadeblack", trans_dur=0.40,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
        caption=("湯坡切古道  |  TRAIL TO TENGBOCHE · 3,867M", 2.8),
    ),
    clip(
        ph("27_tengboche_stupa_ama.jpg"), 0.0, 4.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.038,
        exposure=PHOTO_GRADE,
        caption=("阿瑪達布拉姆峰  |  AMA DABLAM · 6,812M", 3.2),
    ),
    clip(
        ph("28_tengboche_two_hikers.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("29_tengboche_monastery_gate.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("30_tengboche_stupa_bw.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    # 日出 #1–#2（10-02 湯坡切）：日照金山
    clip(
        ph("85_tengboche_sunrise_gold.jpg"), 0.0, 3.8, trans="fadeblack", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
        caption=("湯坡切・日照金山  |  TENGBOCHE GOLDEN SUNRISE", 3.0),
    ),
    clip(
        ph("86_tengboche_sunrise_peaks.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
    clip(
        tl("10-02_EBC_Trekking_TimelapseCloud.mov"),
        0.5, 4.0, trans="fade", trans_dur=0.45, speed=2.0, mute=True, exposure=TL_GRADE,
    ),
    clip(
        ph("32_dingboche_dawn_ridge.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("丁坡切・高海拔適應  |  DINGBOCHE · 4,410M", 3.0),
    ),
    # 日出 #3–#4（10-03 丁坡切）：日照金山與明月、山脊曙光
    clip(
        ph("87_dingboche_alpenglow_moon.jpg"), 0.0, 3.6, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=DAWN_GRADE,
        caption=("日照金山與明月  |  ALPENGLOW & MOON · 4,410M", 2.8),
    ),
    clip(
        ph("88_dingboche_sun_crest.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("39_dingboche_three_ridge.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("40_dingboche_flags_peak.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("35_dingboche_sunburst.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("43_dingboche_clouds_cairn.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("42_dingboche_pano_camp.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        tl("10-03_EBC_Trekking_TimelapseCloud.mov"),
        0.0, 3.8, trans="fade", trans_dur=0.50, speed=1.5, mute=True, exposure=TL_GRADE,
    ),

    # ===== CHAPTER 2 BRIDGE（5s 靜默呼吸）→ ACT III（冰河高潮・高山症溫情・必收雙照）：羅布切 → 戈拉雪 → EBC 5,364m =====
    clip(
        ph("49_lobuche_blue_dawn.jpg"), 0.0, 5.4, trans="fadeblack", trans_dur=0.55,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
        caption=("羅布切・破曉前  |  LOBUCHE · 4,940M", 3.6),
    ),
    clip(
        ph("50_lobuche_reflection.jpg"), 0.0, 4.2, trans="fade", trans_dur=0.45,
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
    # 日出 #5–#6（10-04/10-05 羅布切）：朝霞破曉與日照倒影
    clip(
        ph("89_lobuche_sunrise_glow.jpg"), 0.0, 4.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("90_lobuche_sunrise_reflection.jpg"), 0.0, 4.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
        caption=("羅布切・晨光日出  |  LOBUCHE SUNRISE · 4,940M", 3.4),
    ),
    clip(
        ph("47_lobuche_pano_wide.jpg"), 0.0, 4.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("44_lobuche_stream_bridge.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("45_lobuche_memorial_sign.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("46_lobuche_porters_sun.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("48_lobuche_sunset_glacier.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("51_khumbu_trail_couple.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    # 替換 02:40 原有髒點照片（52_khumbu_sunburst.jpg）為乾淨的冰磧步道健行者照
    clip(
        ph("97_khumbu_trail_clean.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("53_gorakshep_village.jpg"), 0.0, 4.8, trans="fade", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.038,
        exposure=PHOTO_GRADE,
        caption=("戈拉雪・最後聚落  |  GORAKSHEP · 5,164M", 3.6),
    ),
    clip(
        ph("54_gorakshep_two_hikers.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("55_khumbu_moraine_hike.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("56_khumbu_ice_pond.jpg"), 0.0, 4.6, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("昆布冰河  |  KHUMBU GLACIER", 3.4),
    ),
    clip(
        ph("57_ebc_duo_blue_sky.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    # 使用者新增：同伴高山症發作・當地阿北暖心按摩舒緩（含清楚文字描述，硬切防殘影）
    clip(
        ph("83_ebc_massage_wide.jpg"), 0.0, 4.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("84_ebc_massage_uncle.jpg"), 0.0, 5.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("同伴高山症發作・當地阿北暖心按摩舒緩  |  ALTITUDE SICKNESS · LOCAL MASSAGE", 4.4),
    ),
    clip(
        ph("59_ebc_yellow_sign_wide.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    # 必收 #1：EBC 黃色牌子（10-05/jpeg/P1040925.JPG）— Tier 2 懸浮畫框 100% 零裁切（硬切俐落登場防殘影）
    clip(
        ph("58_ebc_yellow_sign.jpg"), 0.0, 6.0, trans="none",
        person_safe=True, safe_boxes=[(0.19, 0.22, 0.56, 0.60)],
        motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
        caption=("聖母峰基地營步道標誌  |  WAY TO MT. EVEREST B.C.", 4.0),
    ),
    clip(
        ph("60_ebc_crowd_arrival.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    clip(
        ph("62_ebc_group_wide.jpg"), 0.0, 4.5, trans="fade", trans_dur=0.45,
        person_safe=True, safe_boxes=[(0.19, 0.49, 0.72, 0.96)],
        motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    # 必收 #2：Base Camp 合照（10-05/jpeg/P1040937.JPG）— Tier 2 懸浮畫框 100% 零裁切
    clip(
        ph("61_ebc_group_photo.jpg"), 0.0, 6.8, trans="fade", trans_dur=0.45,
        person_safe=True, safe_boxes=[(0.05, 0.33, 0.94, 1.00)],
        motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
        caption=("聖母峰基地營  |  EVEREST BASE CAMP · 5,364M", 4.4),
    ),
    # 替換 03:34 原獨照（63_ebc_banner_solo.jpg）為基地營上方潔淨雪峰
    clip(
        ph("98_ebc_icefall_peaks.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("64_ebc_banner_bear.jpg"), 0.0, 3.0, trans="none",
        motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    clip(
        ph("65_ebc_alpenglow_peak.jpg"), 0.0, 4.2, trans="fade", trans_dur=0.50,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("66_ebc_star_trails.jpg"), 0.0, 3.8, trans="fade", trans_dur=0.50,
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),

    # ===== ACT IV（基地營隔日卡拉帕塔日出・下撤動態・盧卡拉起飛真實引擎聲・歸途）=====
    clip(
        ph("68_kp_blue_dawn.jpg"), 0.0, 4.2, trans="fadeblack", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.038,
        exposure=DAWN_GRADE,
        caption=("卡拉帕塔・清晨登頂看日出  |  KALA PATTHAR SUNRISE · 5,550M", 3.4),
    ),
    clip(
        ph("93_kp_sunrise_ama_gold.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("94_kp_sunrise_climb_duo.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("95_kp_sunrise_summit_duo.jpg"), card_theme="alpine_slate",
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("96_kp_everest_sunrise_plume.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
        caption=("聖母峰日出・金色旗雲  |  MT. EVEREST SUNRISE · 8,848M", 3.0),
    ),
    clip(
        tl("10-06_EBC_Trekking_TimelapseCloud.mov"),
        10.0, 4.8, trans="fade", trans_dur=0.45, speed=2.5, mute=True, exposure=TL_GRADE,
    ),
    clip(
        ph("72_return_heli_peak.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("23_namche_everest_arms.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("70_return_thukla_group.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    clip(
        ph("71_return_three_ridge.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    # 1080i 50fps .MTS 實拍（自動兩段式定位 + bwdif 去交錯，適度保留犛牛鈴與蹄聲氛圍）
    clip("00001.MTS", 10.5, 4.6, hdr=False, trans="none", ambient=0.24, duck_bgm=0.72, exposure=MTS_GRADE),
    clip("00002.MTS", 6.0, 4.0, hdr=False, trans="none", ambient=0.24, duck_bgm=0.72, exposure=MTS_GRADE),
    clip(
        ph("73_return_yak_bridge.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    clip("00004.MTS", 10.0, 3.8, hdr=False, trans="none", mute=True, exposure=MTS_GRADE),
    # 日出 #7（10-09 南崎巴札回程）：喜馬拉雅晨曦雲海
    clip(
        ph("91_namche_sunrise_clouds.jpg"), 0.0, 4.8, trans="fadeblack", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
        caption=("喜馬拉雅晨曦雲海  |  HIMALAYAN SUNRISE CLOUDS", 3.4),
    ),
    clip(
        ph("74_return_prayer_flag.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("75_lukla_departure_plane.jpg"), 0.0, 3.2, trans="fadeblack", trans_dur=0.40,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    # 使用者指定：盧卡拉機場起飛至飛出山谷實拍＋「世界最危險的機場」字幕＋真實引擎聲（收在遊客講話前 58.5s）
    clip(
        "00006.MTS", 42.5, 16.0, hdr=False, trans="fadeblack", trans_dur=0.45,
        ambient=0.88, duck_bgm=0.22, exposure=MTS_GRADE,
        caption=("世界最危險的機場・盧卡拉起飛  |  WORLD'S MOST DANGEROUS AIRPORT · LUKLA", 4.4),
    ),
    # 機窗視角離地爬升飛入山谷（引擎聲平滑過渡）
    clip(
        "00010.MTS", 44.0, 6.0, hdr=False, trans="none",
        ambient=0.45, duck_bgm=0.48, exposure=MTS_GRADE,
    ),
    clip(
        ph("76_flight_himalaya_wing.jpg"), 0.0, 4.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip("00011.MTS", 18.0, 3.8, hdr=False, trans="none", mute=True, exposure=MTS_GRADE),
    clip(
        ph("78_ktm_school_girls.jpg"), 0.0, 3.0, trans="fade", trans_dur=0.45,
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("77_ktm_pigeons_square.jpg"), 0.0, 4.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate", exposure=PHOTO_GRADE,
        caption=("重返加德滿都  |  BACK IN KATHMANDU", 3.0),
    ),
    clip(
        ph("79_ktm_closing_dalbhat.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    # 終鏡：金色魚鱗雲喜馬拉雅日出（取代原銀河星空照，淡黑轉入對齊第二樂章終章尾音）
    clip(
        ph("92_himalaya_sunrise_finale.jpg"), 0.0, 7.8, trans="fadeblack", trans_dur=0.60,
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
]

BGM_CH1 = "my-thoughts-are-with-you_zknYwZHd.mp3"
BGM_MID = "../audiojungle/audiojungle-19527073-epic-cinematic/Full Version.mp3"
BGM_CH2 = "victory-is-mine_f1HUHXB_.mp3"

# ==============================================================================
# Edition "full"：2012 EBC 健行十八日完整版紀錄片（目標 ~498.6s clips / 502.8s 含片尾，三樂章）
#   Track 0: my-thoughts-are-with-you (155.3s)
#   Track 1: audiojungle-19527073-epic-cinematic/Full Version (155.3s)
#   Track 2: victory-is-mine (切入 @ 304.6s, 終章大合弦 @ 497.6s, 自然尾音收束 @ 502.8s)
# ==============================================================================
FULL_CLIPS = [
    clip(
        tl("10-02_EBC_Trekking_TimelapseSunrise15fps.mov"),
        36.0, 6.2, hdr=False, trans="none", speed=2.5, mute=True, exposure=TL_GRADE,
    ),

    # ===== 2012-09-27 =====
    clip(
        ph("99_ktm_boudhanath_sky.jpg"), 0.0, 3.8, trans="fadeblack", trans_dur=0.45,
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
        caption=("博達哈大佛塔  |  BOUDHANATH STUPA", 2.8),
    ),
    clip(
        ph("02_ktm_durbar_square.jpg"), 0.0, 4.4, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("加德滿都・杜巴廣場  |  KATHMANDU · 1,400M", 3.2),
    ),
    clip(
        ph("100_ktm_durbar_brick.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("101_ktm_durbar_group4.jpg"), 0.0, 4.4, trans="none",
        diptych_mate=ph("102_ktm_temple_group4.jpg"), card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("103_ktm_stone_pond.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("05_ktm_durbar_sunset.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),

    # ===== 2012-09-28 =====
    clip(
        ph("104_ktm_sita_air.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("加德滿都國內線・飛往盧卡拉  |  FLIGHT TO LUKLA", 2.6),
    ),
    clip(
        ph("13_phakding_trail_kid.jpg"), 0.0, 3.2, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("06_ktm_aerial_takeoff.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("08_lukla_runway.jpg"), 0.0, 4.4, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("盧卡拉・徒步起點  |  LUKLA · 2,860M", 3.4),
    ),
    clip(
        ph("09_phakding_gate.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("108_phakding_local_vendor.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("12_phakding_mani_stone.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("105_phakding_mani_wall.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("10_phakding_bridge.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("106_phakding_baby_bed.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("107_phakding_spring_water.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("80_phakding_kids_group.jpg"), 0.0, 4.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("帕克丁村落・與當地孩童同樂  |  PHAKDING · LOCAL KIDS", 3.4),
    ),
    clip(
        ph("81_phakding_hookah_kid_1.jpg"), 0.0, 4.6, trans="none",
        diptych_mate=ph("82_phakding_hookah_kid_2.jpg"), card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("山村水煙時光  |  VILLAGE HOOKAH MOMENTS", 3.2),
    ),

    # ===== 2012-09-29 =====
    clip(
        ph("15_namche_morning_peak.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("109_namche_teahouse_rest.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("18_namche_yaks.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("24_namche_prayer_wheels.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("112_namche_gorge_duo.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("110_namche_double_bridge.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("17_namche_hillary_bridge.jpg"), 0.0, 4.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.038,
        exposure=PHOTO_GRADE,
        caption=("希拉蕊吊橋  |  HILLARY SUSPENSION BRIDGE", 3.4),
    ),
    clip(
        ph("19_namche_trio.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("111_namche_village_flags.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),

    # ===== 2012-09-30 =====
    clip(
        ph("21_namche_village_mist.jpg"), 0.0, 4.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("南崎巴札・雪巴之都  |  NAMCHE BAZAAR · 3,440M", 3.4),
    ),
    clip(
        ph("114_namche_prayer_turn.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("115_namche_arms_snow.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("22_namche_trekkers_mist.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("25_namche_cloud_peaks.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("113_namche_amphitheater.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),

    # ===== 2012-10-01 =====
    clip(
        ph("26_tengboche_trail_blue.jpg"), 0.0, 3.6, trans="fadeblack", trans_dur=0.40,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
        caption=("湯坡切古道  |  TRAIL TO TENGBOCHE · 3,867M", 3.0),
    ),
    clip(
        ph("27_tengboche_stupa_ama.jpg"), 0.0, 4.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.038,
        exposure=PHOTO_GRADE,
        caption=("阿瑪達布拉姆峰  |  AMA DABLAM · 6,812M", 3.4),
    ),
    clip(
        ph("116_tengboche_stupa_clouds.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("28_tengboche_two_hikers.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("117_tengboche_yak_closeup.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("118_tengboche_overlook_hiker.jpg"), card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("30_tengboche_stupa_bw.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("29_tengboche_monastery_gate.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("119_tengboche_gate_red.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),

    # ===== 2012-10-02 =====
    clip(
        ph("85_tengboche_sunrise_gold.jpg"), 0.0, 4.4, trans="fadeblack", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
        caption=("湯坡切・日照金山  |  TENGBOCHE GOLDEN SUNRISE", 3.2),
    ),
    clip(
        ph("86_tengboche_sunrise_peaks.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("32_dingboche_dawn_ridge.jpg"), 0.0, 4.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("丁坡切・高海拔適應  |  DINGBOCHE · 4,410M", 3.2),
    ),
    clip(
        ph("123_dingboche_alpine_bird.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("121_dingboche_valley_line.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("120_dingboche_sunstar_bush.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("122_dingboche_stone_wall.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("124_dingboche_white_yak.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        tl("10-02_EBC_Trekking_TimelapseCloud.mov"),
        0.5, 4.6, trans="fade", trans_dur=0.45, speed=2.0, mute=True, exposure=TL_GRADE,
    ),

    # ===== 2012-10-03 =====
    clip(
        ph("87_dingboche_alpenglow_moon.jpg"), 0.0, 4.2, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=DAWN_GRADE,
        caption=("日照金山與明月  |  ALPENGLOW & MOON · 4,410M", 3.0),
    ),
    clip(
        ph("88_dingboche_sun_crest.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("125_dingboche_chorten_star.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("39_dingboche_three_ridge.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("127_dingboche_cairn_sit.jpg"), 0.0, 2.8, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("43_dingboche_clouds_cairn.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("128_dingboche_glacier_lake.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("126_dingboche_orange_rock.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("40_dingboche_flags_peak.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("42_dingboche_pano_camp.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        tl("10-03_EBC_Trekking_TimelapseCloud.mov"),
        0.0, 4.4, trans="fade", trans_dur=0.50, speed=1.5, mute=True, exposure=TL_GRADE,
    ),

    # ===== 2012-10-04 =====
    clip(
        ph("89_lobuche_sunrise_glow.jpg"), 0.0, 4.4, trans="fadeblack", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("46_lobuche_porters_sun.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("131_lobuche_stream_duo.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("44_lobuche_stream_bridge.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("129_lobuche_stone_trail.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("48_lobuche_sunset_glacier.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("130_lobuche_blue_lodges.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("47_lobuche_pano_wide.jpg"), 0.0, 5.0, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),

    # ===== 2012-10-05 =====
    clip(
        ph("49_lobuche_blue_dawn.jpg"), 0.0, 5.4, trans="fadeblack", trans_dur=0.50,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
        caption=("羅布切・破曉前  |  LOBUCHE · 4,940M", 3.6),
    ),
    clip(
        ph("50_lobuche_reflection.jpg"), 0.0, 5.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
        caption=("羅布切・晨光日出  |  LOBUCHE SUNRISE · 4,940M", 3.4),
    ),
    clip(
        ph("97_khumbu_trail_clean.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("51_khumbu_trail_couple.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("132_ebc_prayer_cairn.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("53_gorakshep_village.jpg"), 0.0, 5.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.038,
        exposure=PHOTO_GRADE,
        caption=("戈拉雪・最後聚落  |  GORAKSHEP · 5,164M", 3.6),
    ),
    clip(
        ph("54_gorakshep_two_hikers.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("58_ebc_yellow_sign.jpg"), 0.0, 6.4, trans="none",
        person_safe=True, safe_boxes=[(0.19, 0.22, 0.56, 0.60)],
        motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
        caption=("聖母峰基地營步道標誌  |  WAY TO MT. EVEREST B.C.", 4.0),
    ),
    clip(
        ph("59_ebc_yellow_sign_wide.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("55_khumbu_moraine_hike.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="auto", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("134_ebc_glacial_duo.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("133_ebc_icefall_hiker.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("84_ebc_massage_uncle.jpg"), 0.0, 5.6, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("同伴高山症發作・當地阿北暖心按摩舒緩  |  ALTITUDE SICKNESS · LOCAL MASSAGE", 4.4),
    ),
    clip(
        ph("83_ebc_massage_wide.jpg"), 0.0, 4.4, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("98_ebc_icefall_peaks.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("56_khumbu_ice_pond.jpg"), 0.0, 4.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("昆布冰河  |  KHUMBU GLACIER", 3.4),
    ),
    clip(
        ph("62_ebc_group_wide.jpg"), 0.0, 4.8, trans="none",
        person_safe=True, safe_boxes=[(0.19, 0.49, 0.72, 0.96)],
        motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    clip(
        ph("61_ebc_group_photo.jpg"), 0.0, 7.2, trans="none",
        person_safe=True, safe_boxes=[(0.05, 0.33, 0.94, 1.00)],
        motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
        caption=("聖母峰基地營  |  EVEREST BASE CAMP · 5,364M", 4.4),
    ),
    clip(
        ph("64_ebc_banner_bear.jpg"), 0.0, 3.0, trans="none",
        motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    clip(
        ph("60_ebc_crowd_arrival.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    clip(
        ph("65_ebc_alpenglow_peak.jpg"), 0.0, 4.0, trans="fade", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("66_ebc_star_trails.jpg"), 0.0, 3.8, trans="fade", trans_dur=0.45,
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),

    # ===== 2012-10-06 =====
    clip(
        ph("68_kp_blue_dawn.jpg"), 0.0, 4.6, trans="fadeblack", trans_dur=0.45,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.038,
        exposure=DAWN_GRADE,
        caption=("卡拉帕塔・清晨登頂看日出  |  KALA PATTHAR SUNRISE · 5,550M", 3.6),
    ),
    clip(
        ph("94_kp_sunrise_climb_duo.jpg"), 0.0, 4.4, trans="none",
        diptych_mate=ph("95_kp_sunrise_summit_duo.jpg"), card_theme="alpine_slate",
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("93_kp_sunrise_ama_gold.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("96_kp_everest_sunrise_plume.jpg"), 0.0, 4.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
        caption=("聖母峰日出・金色旗雲  |  MT. EVEREST SUNRISE · 8,848M", 3.4),
    ),
    clip(
        tl("10-06_EBC_Trekking_TimelapseCloud.mov"),
        10.0, 5.4, trans="fade", trans_dur=0.45, speed=2.5, mute=True, exposure=TL_GRADE,
    ),
    clip(
        ph("70_return_thukla_group.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),

    # ===== 2012-10-07 =====
    clip(
        ph("135_return_group4_sun.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("踏上歸途・陽光下的四人合照  |  RETURN JOURNEY", 3.0),
    ),
    clip(
        ph("137_return_ridge_walk.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("138_return_herder_yaks.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("139_return_boulder_duo.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("143_return_yak_bridge_line.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("136_return_red_heli.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),

    # ===== 2012-10-08 =====
    clip(
        ph("140_return_dawn_lodge.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("73_return_yak_bridge.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate", exposure=PHOTO_GRADE,
    ),
    clip(
        ph("74_return_prayer_flag.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("141_return_green_roof.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("142_return_valley_mist.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip("00001.MTS", 10.5, 4.8, hdr=False, trans="none", ambient=0.24, duck_bgm=0.72, exposure=MTS_GRADE),

    # ===== 2012-10-09 =====
    clip(
        ph("91_namche_sunrise_clouds.jpg"), 0.0, 5.4, trans="fade", trans_dur=0.50,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=DAWN_GRADE,
        caption=("喜馬拉雅晨曦雲海  |  HIMALAYAN SUNRISE CLOUDS", 3.4),
    ),
    clip(
        ph("92_himalaya_sunrise_finale.jpg"), 0.0, 5.4, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=DAWN_GRADE,
    ),
    clip(
        ph("144_return_namche_stupa.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("146_return_porter_timber.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
        caption=("致敬高山背夫  |  SHERPA PORTERS", 2.8),
    ),
    clip(
        ph("145_return_double_gorge.jpg"), 0.0, 2.6, trans="none",
        motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip("00002.MTS", 6.0, 4.2, hdr=False, trans="none", ambient=0.14, duck_bgm=0.82, exposure=MTS_GRADE),

    # ===== 2012-10-10 =====
    clip("00004.MTS", 10.0, 3.8, hdr=False, trans="none", mute=True, exposure=MTS_GRADE),
    clip(
        ph("147_lukla_park_gate.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("150_lukla_team_farewell.jpg"), 0.0, 4.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("告別盧卡拉・感謝當地嚮導團隊  |  FAREWELL LUKLA", 3.4),
    ),

    # ===== 2012-10-11 =====
    clip(
        ph("75_lukla_departure_plane.jpg"), 0.0, 2.8, trans="fadeblack", trans_dur=0.40,
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        "00006.MTS", 42.5, 14.5, hdr=False, trans="fadeblack", trans_dur=0.45,
        ambient=0.68, duck_bgm=0.28, exposure=MTS_GRADE,
        caption=("世界最危險的機場・盧卡拉起飛  |  WORLD'S MOST DANGEROUS AIRPORT · LUKLA", 4.4),
    ),
    clip(
        "00010.MTS", 44.0, 6.0, hdr=False, trans="none",
        ambient=0.45, duck_bgm=0.48, exposure=MTS_GRADE,
    ),
    clip(
        ph("76_flight_himalaya_wing.jpg"), 0.0, 4.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("151_flight_himalaya_sea.jpg"), 0.0, 4.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("152_flight_snow_range.jpg"), 0.0, 4.6, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip("00011.MTS", 18.0, 3.8, hdr=False, trans="none", mute=True, exposure=MTS_GRADE),
    clip(
        ph("153_ktm_everest_beer.jpg"), 0.0, 3.2, trans="none",
        motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),

    # ===== 2012-10-12 =====
    clip(
        ph("154_ktm_pigeons_flight.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("77_ktm_pigeons_square.jpg"), 0.0, 4.6, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("重返加德滿都  |  BACK IN KATHMANDU", 3.0),
    ),
    clip(
        ph("78_ktm_school_girls.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("156_ktm_thamel_street.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),

    # ===== 2012-10-13 =====
    clip(
        ph("79_ktm_closing_dalbhat.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("157_ktm_farewell_street.jpg"), 0.0, 6.2, trans="none",
        person_safe=True, motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.035,
        exposure=PHOTO_GRADE,
    ),
]

PROJECT = ThemeProject(
    theme_id="ebc_trekking_2012",
    source_dir=DEFAULT_VIDEO_DIR,
    music_dir=Path.home() / "Music" / "Instrumental Music",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="聖母峰基地營・十八日",
    title_badge="NEPAL  ·  HIMALAYA",
    title_accent_rgba=(188, 126, 22, 240),
    title_sub="EVEREST BASE CAMP TREK  |  SEP-OCT 2012",
    title_stats=[("MAX ELEV", "5,364M"), ("DURATION", "18 DAYS"), ("YEAR", "2012")],
    outro_text="EVEREST BASE CAMP 5,364M  ·  NEPAL 2012",
    bar_h=0,
    caption_bg_alpha=232,
    caption_font_scale=1.08,
    intro_dim_alpha=0.38,
    fade_in_sec=0.90,
    title_fade_out_start=3.80,
    title_fade_out_sec=0.90,
    outro_black_hold_sec=4.20,
    outro_dur_sec=3.20,
    outro_fade_in_sec=0.45,
    outro_fade_out_sec=1.20,
    fade_out_sec=1.80,
    color_grade=HIMALAYA_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.10,"
        "colorbalance=rs=0.006:gs=0.002:bs=0.006:rh=0.014:bh=-0.004"
    ),
    editions={
        "short": EditionSpec(
            name="2012 聖母峰基地營 EBC 十八日健行紀實・精華版（16:9 4K 紀錄片）",
            output_stem="ebc-trekking-2012",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_CH1, BGM_CH2],
            bgm_mode="two_chapter",
            chapter2_keyword="49_lobuche_blue_dawn",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=1.10,
            bgm_fade_out_sec=4.50,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2012 尼泊爾聖母峰基地營 EBC 18日健行紀實（精華版）｜Everest Base Camp 5,364m Highlight (4K)",
                description=(
                    "【精華版 Highlight Edition｜正體中文】\n"
                    "記錄 2012 年 9 月 26 日至 10 月 13 日，歷時 18 天的尼泊爾聖母峰基地營（Everest Base Camp, 5,364m）健行旅程。\n"
                    "從四台相機共 3,849 張照片中精選關鍵畫面（全片人物零裁切雙層自適應運鏡／懸浮畫框／雙拼 diptych），"
                    "結合高海拔日出雲海縮時與 1080i .MTS 實拍動態去交錯混剪。\n"
                    "旅程自加德滿都杜巴廣場啟程，飛越雲海降落盧卡拉，經帕克丁與當地孩童同樂與水煙時光、南崎巴札、湯坡切日照金山、丁坡切與羅布切晨光日出；"
                    "途中記錄同伴高山症發作時當地阿北暖心按摩舒緩的珍貴片刻，最終抵達 EBC 黃色標誌牌（WAY TO MT. EVEREST B.C.）與基地營留下四人合照；"
                    "隔日清晨登上卡拉帕塔迎接聖母峰日出金色旗雲，並完整收錄世界最危險的盧卡拉機場懸崖跑道起飛引擎轟鳴聲，振翅重返加德滿都。\n"
                    "\n"
                    "🎬 觀看 08:24 完整版（Full Documentary）：https://youtu.be/-87wH_eSg1I\n"
                    "\n"
                    "---\n"
                    "\n"
                    "【English】\n"
                    "A 4K highlight documentary capturing our 18-day Everest Base Camp trek (5,364m) in Nepal, from September 26 to October 13, 2012.\n"
                    "Curated from 3,849 photographs across four cameras—with zero unintentional person-cropping via adaptive motion, floating frames, and diptychs—"
                    "blended with high-altitude sunrise timelapses and deinterlaced 1080i .MTS footage.\n"
                    "Highlights include Kathmandu's Durbar Square, the flight to Lukla, sharing laughs and hookah with local kids in Phakding, "
                    "Namche Bazaar, golden sunrises at Tengboche, Dingboche, and Lobuche, a warm massage from a local uncle when a teammate suffered altitude sickness, "
                    "the iconic 'WAY TO MT. EVEREST B.C.' yellow sign and our group photo at Base Camp, dawn atop Kala Patthar watching Mt. Everest's golden snow plume, "
                    "live engine roar takeoff from Lukla—the world's most dangerous airport—and our return to Kathmandu.\n"
                    "\n"
                    "🎬 Watch the 08:24 Full Documentary: https://youtu.be/-87wH_eSg1I"
                ),
                tags=[
                    "EBC",
                    "聖母峰基地營",
                    "Everest Base Camp",
                    "尼泊爾健行",
                    "Nepal Trekking",
                    "喜馬拉雅",
                    "Himalaya",
                    "阿瑪達布拉姆峰",
                    "Ama Dablam",
                    "盧卡拉機場",
                    "Lukla Airport",
                    "卡拉帕塔日出",
                    "Kala Patthar",
                    "精華版",
                    "Highlight",
                    "旅遊紀錄片",
                    "Travel Documentary",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2_2012EBC_黃色牌子.jpg",
                recording_date="2012-09-26",
            ),
        ),
        "full": EditionSpec(
            name="2012 聖母峰基地營 EBC 十八日健行紀實・完整版（16:9 4K 紀錄片）",
            output_stem="ebc-trekking-2012-full",
            clips=FULL_CLIPS,
            bgm_tracks=[BGM_CH1, BGM_MID, BGM_CH2],
            bgm_mode="chain",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=1.10,
            bgm_fade_out_sec=3.50,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2012 尼泊爾聖母峰基地營 EBC 18日健行紀實（完整版）｜Everest Base Camp 5,364m Full Documentary (4K)",
                description=(
                    "【完整版 Full Documentary｜正體中文】\n"
                    "依真實拍攝時間軸完整記錄 2012 年 9 月 26 日至 10 月 13 日，歷時 18 天的尼泊爾聖母峰基地營（Everest Base Camp, 5,364m）健行旅程。\n"
                    "從四台相機共 3,849 張照片中精選零重複人文與雪山寫真（全片人物零裁切雙層自適應運鏡／懸浮畫框／雙拼 diptych），"
                    "結合高海拔日出雲海縮時與 6 支 1080i .MTS 實拍動態去交錯混剪，搭配三樂章全新純配樂完整收尾。\n"
                    "旅程涵蓋加德滿都博達哈大佛塔與杜巴廣場、飛往盧卡拉、帕克丁當地孩童與水煙時光、南崎巴札、湯坡切與丁坡切日照金山、羅布切晨光日出、"
                    "同伴高山症發作時當地阿北暖心按摩舒緩、EBC 黃色標誌牌與基地營四人合照、隔日清晨登上卡拉帕塔迎接聖母峰金色旗雲日出、"
                    "下撤途中雪巴背夫與盧卡拉告別嚮導團隊、完整收錄世界最危險的盧卡拉機場懸崖跑道起飛引擎轟鳴聲，以及重返加德滿都的溫馨終章。\n"
                    "\n"
                    "🎬 觀看 05:31 精華版（Highlight Edition）：https://youtu.be/oZwQokvJ4EE\n"
                    "\n"
                    "---\n"
                    "\n"
                    "【English】\n"
                    "A full, strictly chronological 4K documentary capturing our 18-day Everest Base Camp trek (5,364m) in Nepal, from September 26 to October 13, 2012.\n"
                    "Curated from 3,849 photographs across four cameras—with zero duplicates and zero unintentional person-cropping via adaptive motion, floating frames, and diptychs—"
                    "blended with high-altitude sunrise timelapses, deinterlaced 1080i .MTS footage, and a fresh three-movement instrumental score.\n"
                    "Highlights include Kathmandu's Boudhanath Stupa and Durbar Square, the flight to Lukla, sharing laughs and hookah with local kids in Phakding, "
                    "Namche Bazaar, golden sunrises at Tengboche, Dingboche, and Lobuche, a warm massage from a local uncle when a teammate suffered altitude sickness, "
                    "the iconic 'WAY TO MT. EVEREST B.C.' yellow sign and our group photo at Base Camp, dawn atop Kala Patthar watching Mt. Everest's golden snow plume, "
                    "Sherpa porters and our farewell in Lukla, live engine roar takeoff from Lukla—the world's most dangerous airport—and our return to Kathmandu.\n"
                    "\n"
                    "🎬 Watch the 05:31 Highlight Edition: https://youtu.be/oZwQokvJ4EE"
                ),
                tags=[
                    "EBC",
                    "聖母峰基地營",
                    "Everest Base Camp",
                    "尼泊爾健行",
                    "Nepal Trekking",
                    "喜馬拉雅",
                    "Himalaya",
                    "阿瑪達布拉姆峰",
                    "Ama Dablam",
                    "盧卡拉機場",
                    "Lukla Airport",
                    "卡拉帕塔日出",
                    "Kala Patthar",
                    "完整版",
                    "旅遊紀錄片",
                    "Travel Documentary",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_1_2012EBC_基地營合照.jpg",
                recording_date="2012-09-26",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_2012EBC_基地營合照.jpg",
            src_file=ph("62_ebc_group_wide.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="NEPAL  ·  EBC 5,364M  ·  18 DAYS",
            main_title="聖母峰基地營",
            sub_title="2012 尼泊爾喜馬拉雅十八日健行紀實・完整版",
            en_footer="EVEREST BASE CAMP  ·  SEP-OCT 2012",
            accent_rgba=(240, 185, 72, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_2012EBC_黃色牌子.jpg",
            src_file=ph("58_ebc_yellow_sign.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="5,364M  ·  KHUMBU GLACIER",
            main_title="通往世界之巔",
            sub_title="2012 尼泊爾 EBC 十八日健行紀實・精華版",
            en_footer="WAY TO MT. EVEREST B.C.  ·  2012",
            accent_rgba=(240, 185, 72, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
