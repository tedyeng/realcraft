#!/usr/bin/env python3
"""
主題專案檔：2014 冰島・極光環島紀實 (projects/iceland_aurora_2014.py)

嚴格依據實際拍攝素材（2014/10/04–10/17）真實時間軸與地點編排：
  - 全片 68 段分鏡（除片頭主標外其餘 67 段全數配備對應畫面之豐富中英雙語地點＆情境故事字幕，
    且經程式驗證相鄰字幕零重疊）。
  - 3 段經典縮時（維京船日出、索斯莫克火山小屋極光、塞濟斯菲厄澤極光大爆發）經 OpenCV ECC
    子像素虛擬腳架鎖定＋去閃爍處理，關閉數位縮放杜絕抖動。
  - 哈爾格林姆教堂夜景、維京船骨架與雷克雅維克市景皆採零裁切 `floating_card`，頂端 100% 完整保留。
  - 片尾銜接 12 秒 4K 60fps 冰島一號公路真實路網（OSRM ~1,888 KM）極光翠綠發光環島軌跡地圖動畫。

全新未使用純器樂電影配樂（全專案零重複、零人聲、零浮水印）：
  - `Emotional Uplifting Cinematic Piano Orchestra Long mp3.mp3`（267.8s，自然鋼琴尾音收束於 264.5s）

執行方式：
  .venv/bin/python tools/stabilize_iceland_timelapses.py
  .venv/bin/python tools/render_iceland_ring_road_map.py
  .venv/bin/python projects/iceland_aurora_2014.py --preflight
  .venv/bin/python projects/iceland_aurora_2014.py --edition short --preview --sync-doc
  .venv/bin/python projects/iceland_aurora_2014.py --edition short --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Videos" / "Life" / "2014" / "冰島極光之旅"),
    )
)
PHOTO_SOURCE_ROOT = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2014" / "冰島極光之旅"),
    )
)
TIMELAPSE_ROOT = Path(
    os.environ.get(
        "TIMELAPSE_SOURCE_DIR",
        str(Path.home() / "Videos" / "Timelapse" / "2014"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_iceland_aurora_2014"
STAB_TL_DIR = REPO_ROOT / "tmp" / "stabilized_timelapses_iceland_aurora_2014"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "iceland_aurora_2014_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))
MAP_OUTRO_VIDEO = DEFAULT_OUTPUT_DIR / "iceland_ring_road_2014_map_outro.mp4"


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


def find_video(prefix: str) -> str:
    """跨 NFC/NFD 檔名正規化安全定位 NAS 影片檔名。"""
    if DEFAULT_VIDEO_DIR.is_dir():
        for p in DEFAULT_VIDEO_DIR.iterdir():
            if p.name.startswith(prefix):
                return p.name
    return prefix


def tl_stab(stab_name: str, fallback_path: str) -> str:
    """優先使用本機 OpenCV ECC 虛擬腳架鎖定＋去閃爍後之縮時檔，缺檔則回退原始檔。"""
    p = STAB_TL_DIR / stab_name
    return str(p) if p.is_file() else fallback_path


SUNVOYAGER_STAB = tl_stab(
    "sun_voyager_sunrise_stable.mov",
    str(TIMELAPSE_ROOT / "SunVoyagerTimelapseSunrise.mov"),
)
VOLCANO_AURORA_STAB = tl_stab(
    "volcano_huts_aurora_stable.mov",
    "NorthernLightVolcanoHuts.mov",
)
SEYDIS_AURORA_STAB = tl_stab(
    "seydisfjordur_aurora_stable.mov",
    find_video("NorthernLightSeydis"),
)

# 北歐冷冽通透色調（統一全片暗部層次與冰川極光色彩）
NORDIC_GRADE = (
    "eq=gamma=1.04:contrast=1.05:saturation=1.07,"
    "colorbalance=rs=-0.004:gs=0.004:bs=0.010:rh=0.008:bh=0.004"
)
PHOTO_GRADE = "eq=gamma=1.03:contrast=1.04:brightness=0.005:saturation=1.06"
CAVE_GRADE = "eq=gamma=1.12:contrast=1.05:brightness=0.025:saturation=1.08"
AURORA_GRADE = (
    "eq=gamma=1.14:contrast=1.08:brightness=0.03:saturation=1.15,"
    "colorbalance=rs=-0.004:gs=0.014:bs=0.008"
)
MTS_GRADE = (
    "eq=gamma=1.07:contrast=1.07:brightness=0.015:saturation=1.08,"
    "colorbalance=rs=0.004:gs=0.004:bs=0.006"
)
GOPRO_GRADE = (
    "eq=gamma=1.05:contrast=1.09:brightness=0.02:saturation=1.10,"
    "colorbalance=rs=-0.004:gs=0.004:bs=0.010"
)

CALM_EASE = "linear"
CALM_AMT = 0.038

BGM_MAIN = (
    "audiojungle-26691354-emotional-uplifting-cinematic-piano-orchestra/"
    "Emotional Uplifting Cinematic Piano Orchestra Long mp3.mp3"
)
BGM_FULL_CH1 = "audiojungle-19766942-emotional-cinematic/Emotional Cinematic 1.mp3"  # 212.8s, natural end 211.0s
BGM_FULL_CH2 = BGM_MAIN  # 267.8s, natural end 264.5s

# ==============================================================================
# Edition "short"：2014 冰島極光環島紀實（精華版，68 鏡 ~04:20，全段豐富中英字幕）
# ==============================================================================
SHORT_CLIPS = [
    # ===== OPENING HERO（00:00–00:05.4）：雷克雅維克・維京船骨架日出縮時（ECC 鎖定零抖動）=====
    clip(
        SUNVOYAGER_STAB, 1.2, 5.4, hdr=False, trans="none",
        speed=1.5, zoom=False, mute=True, exposure=NORDIC_GRADE,
    ),

    # ===== ACT I：啟程・台北 → 阿姆斯特丹轉機 → 雷克雅維克（10/04–10/06）=====
    clip(
        ph("01_tpe_flight_wing.jpg"), 0.0, 3.8, trans="fadeblack", trans_dur=0.45,
        diptych_mate=ph("02_ams_schiphol_sign.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("台北出發・長途飛越雲海轉機阿姆斯特丹  |  TAIPEI → AMSTERDAM SCHIPHOL", 3.68),
    ),
    clip(
        ph("04_ams_iamsterdam.jpg"), 0.0, 3.6, trans="none",
        diptych_mate=ph("05_icelandair_approach.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("搭乘冰島航空・飛抵凱夫拉維克  |  AMSTERDAM → KEFLAVÍK, ICELAND", 3.08),
    ),
    clip(
        ph("06_reykjavik_harpa_sunset.jpg"), 0.0, 3.6, trans="fadeblack", trans_dur=0.40,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("雷克雅維克・哈帕音樂廳金色暮光  |  HARPA CONCERT HALL AT DUSK", 3.48),
    ),
    clip(
        ph("08_reykjavik_hotdog.jpg"), 0.0, 3.6, trans="none",
        diptych_mate=ph("09_reykjavik_lobster_soup.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("冰島第一餐・百年羊肉熱狗 ＆ 港邊龍蝦湯  |  BÆJARINS BEZTU & SÆGREIFINN", 3.48),
    ),
    clip(
        ph("10_hallgrimskirkja_night.jpg"), 0.0, 3.6, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("哈爾格林姆教堂・玄武岩管風琴夜景  |  HALLGRÍMSKIRKJA AT NIGHT", 3.48),
    ),
    clip(
        ph("11_sun_voyager_full.jpg"), 0.0, 3.6, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("維京船骨架・迎向北大西洋夢想之舟  |  SUN VOYAGER, REYKJAVÍK", 3.48),
    ),
    clip(
        ph("07_reykjavik_tjornin.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("12_reykjavik_esja_bay.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("托寧湖教堂 ＆ 遠眺覆雪艾斯亞山  |  TJÖRNIN POND & MT. ESJA", 3.28),
    ),
    clip(
        ph("13_reykjavik_skyline_perlan.jpg"), 0.0, 3.4, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("珍珠樓遠眺・北歐海港與教堂天際線  |  REYKJAVÍK SKYLINE FROM PERLAN", 2.88),
    ),

    # ===== ACT II：黃金圈奇觀（10/07）=====
    clip(
        ph("14_thingvellir_rift.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("黃金圈・漫步歐亞與北美板塊大裂谷  |  ÞINGVELLIR TECTONIC RIFT", 3.28),
    ),
    clip(
        ph("15_thingvellir_oxararfoss.jpg"), 0.0, 3.5, trans="none",
        diptych_mate=ph("16_icelandic_sheep.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("辛格韋德利瀑布 ＆ 路邊蓬鬆冰島綿羊  |  ÖXARÁRFOSS & ICELANDIC SHEEP", 3.38),
    ),
    clip(
        "00001.MTS", 1.5, 4.8, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("黃金瀑布・雙層巨瀑奔騰墜入峽谷  |  GULLFOSS GOLDEN WATERFALL", 4.18),
    ),
    clip(
        ph("18_geysir_eruption.jpg"), 0.0, 3.4, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("蓋錫爾間歇泉・沸騰水柱直衝天際  |  STROKKUR GEYSIR ERUPTION", 3.28),
    ),
    clip(
        ph("19_skalholt_turf_church.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("20_kerid_crater_lake.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("史卡浩特草皮教堂 ＆ 凱瑞斯火山口湖  |  SKÁLHOLT & KERIÐ CRATER", 3.28),
    ),
    clip(
        ph("21_hallgrimskirkja_sunset.jpg"), 0.0, 3.5, trans="fade", trans_dur=0.40,
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("返回雷克雅維克・秋日壯麗暮雲  |  REYKJAVÍK GOLDEN DUSK", 2.98),
    ),

    # ===== ACT III：南岸雙瀑布、藍湖溫泉與首遇極光（10/08）=====
    clip(
        "00003.MTS", 2.0, 4.4, hdr=False, trans="fadeblack", trans_dur=0.40,
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("塞里雅蘭瀑布・六十公尺銀白水幕  |  SELJALANDSFOSS WATERFALL", 3.78),
    ),
    clip(
        ph("22_seljalandsfoss_behind.jpg"), 0.0, 3.4, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("穿過水簾洞後方・凝望瀑布奇景  |  WALKING BEHIND THE WATERFALL", 3.28),
    ),
    clip(
        "00004.MTS", 4.5, 4.8, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("斯科加瀑布・水霧中綻放完整彩虹  |  SKÓGAFOSS VIVID RAINBOW", 3.78),
    ),
    clip(
        ph("24_blue_lagoon_turquoise.jpg"), 0.0, 3.5, trans="fadeblack", trans_dur=0.40,
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("藍湖溫泉・熔岩間的牛奶藍地熱泉  |  BLUE LAGOON, GRINDAVÍK", 3.38),
    ),
    clip(
        ph("26_blue_lagoon_sunset_steam.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("27_blue_lagoon_mud_mask.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("夕陽蒸氣繚繞 ＆ 敷上火山白矽泥面膜  |  SILICA MUD MASK AT SUNSET", 3.28),
    ),
    clip(
        ph("25_blue_lagoon_group.jpg"), 0.0, 3.5, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("四人小隊・藍湖溫暖合影留念  |  FOUR FRIENDS AT BLUE LAGOON", 2.93),
    ),
    clip(
        ph("28_first_aurora_lava.jpg"), 0.0, 3.6, trans="fadeblack", trans_dur=0.45,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=AURORA_GRADE,
        caption=("苔原熔岩夜空・冰島旅程首遇極光  |  FIRST AURORA OVER LAVA FIELD", 3.08),
    ),

    # ===== ACT IV：4x4 越野巴士涉水・索斯莫克自然保護區與火山小屋極光（10/09–10/10）=====
    clip(
        ph("28b_thorsmork_bus_seljalandsfoss.jpg"), 0.0, 3.6, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("28c_thorsmork_bus_offroad_river.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("搭 4x4 越野巴士・涉水穿越 F249 冰川河道  |  4x4 OFF-ROAD BUS TO ÞÓRSMÖRK", 3.48),
    ),
    clip(
        ph("29_thorsmork_river_bus.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("31_thorsmork_ridge_arms.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("破浪深入雷神之谷・登頂張開雙臂  |  ÞÓRSMÖRK NATURE RESERVE", 3.28),
    ),
    clip(
        ph("30_thorsmork_valahnukur_vista.jpg"), 0.0, 3.6, trans="none",
        motion="pan_rl", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("瓦拉努庫爾山稜線・360° 俯瞰冰川河谷  |  VALAHNÚKUR RIDGE, ÞÓRSMÖRK", 3.48),
    ),
    clip(
        ph("32_thorsmork_braided_valley.jpg"), 0.0, 3.5, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("群峰雪嶺包圍・壯闊辮狀冰川河谷  |  BRAIDED GLACIAL VALLEY", 2.93),
    ),
    clip(
        VOLCANO_AURORA_STAB, 1.5, 6.2, hdr=False, trans="fadeblack", trans_dur=0.45,
        speed=1.8, zoom=False, mute=True, exposure=AURORA_GRADE,
        caption=("索斯莫克火山小屋・翠綠極光漫舞山谷  |  AURORA AT VOLCANO HUTS", 5.63),
    ),
    clip(
        ph("33_volcano_huts_aurora_peak.jpg"), 0.0, 3.4, trans="fade", trans_dur=0.45,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=AURORA_GRADE,
        caption=("天頂爆發・翡翠極光光帶籠罩夜空  |  EMERALD AURORA OVERHEAD", 2.88),
    ),
    clip(
        ph("34_seljalandsfoss_golden_sunset.jpg"), 0.0, 3.8, trans="fadeblack", trans_dur=0.40,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("重返塞里雅蘭瀑布・火燒金色夕陽奇景  |  SELJALANDSFOSS GOLDEN SUNSET", 3.28),
    ),

    # ===== ACT V：維克黑沙灘與瓦特納冰川健行攀冰（10/11）=====
    clip(
        ph("36_vik_church.jpg"), 0.0, 3.6, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("38_reynisfjara_seastacks.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("維克紅頂教堂 ＆ 黑沙灘海上玄武岩柱  |  VÍK & REYNISFJARA BEACH", 3.48),
    ),
    clip(
        ph("37_reynisfjara_basalt.jpg"), 0.0, 3.5, trans="none",
        diptych_mate=ph("39_ring_road_sheep_herd.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("鬼斧神工六角柱狀岩 ＆ 公路趕羊奇景  |  BASALT COLUMNS & SHEEP HERDING", 2.98),
    ),
    clip(
        "00005.MTS", 4.0, 3.8, hdr=False, trans="fadeblack", trans_dur=0.40,
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("搭超級吉普顛簸深入・瓦特納冰川前緣  |  SUPER JEEP TO SKAFTAFELL", 3.18),
    ),
    clip(
        ph("40_skaftafell_glacier_overview.jpg"), 0.0, 3.5, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("歐洲最大瓦特納冰原・壯觀冰舌全景  |  VATNAJÖKULL GLACIER TONGUE", 3.38),
    ),
    clip(
        "GOPR0802.MP4", 7.0, 4.0, hdr=False, trans="none",
        mute=True, exposure=GOPRO_GRADE,
        caption=("穿上冰爪手握冰斧・踏上千年冰川健行  |  GLACIER HIKING, SKAFTAFELL", 3.88),
    ),
    clip(
        "GOPR0813.MP4", 1.2, 4.0, hdr=False, trans="none",
        mute=True, exposure=GOPRO_GRADE,
        caption=("火山灰與白雪交織・行進在奇幻冰脊  |  TREKKING THE VOLCANIC ICE RIDGE", 3.88),
    ),
    clip(
        "00007.MTS", 58.0, 4.4, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("垂直藍冰壁攀冰挑戰・步步向上  |  ICE CLIMBING, VATNAJÖKULL", 3.78),
    ),
    clip(
        "00010.MTS", 13.0, 4.4, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("揮舞雙冰斧・奮力登頂湛藍冰牆  |  TOPPING OUT THE BLUE ICE WALL", 3.78),
    ),
    clip(
        ph("41_skaftafell_blue_moulin.jpg"), 0.0, 3.5, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("俯探冰川豎井・純粹晶瑩的千年藍冰  |  ELECTRIC BLUE GLACIAL MOULIN", 3.38),
    ),
    clip(
        ph("42_skaftafell_crevasse_portrait.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("43_skaftafell_glacier_jump.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("深入藍冰裂縫探險 ＆ 冰原歡呼飛躍  |  ICE CREVASSE & GLACIER LEAP", 3.23),
    ),

    # ===== ACT VI：傑古沙龍冰河湖與東峽灣童話漁村（10/12–10/13）=====
    clip(
        "00011.MTS", 4.0, 5.2, hdr=False, trans="fadeblack", trans_dur=0.45,
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("傑古沙龍冰河湖・湛藍冰山靜靜漂向大海  |  JÖKULSÁRLÓN GLACIER LAGOON", 4.58),
    ),
    clip(
        ph("44_jokulsarlon_blue_ice.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("45_jokulsarlon_ice_arch.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("天然冰雕拱門與晶瑩浮冰群  |  SCULPTED CYAN ICEBERGS", 3.28),
    ),
    clip(
        ph("46_jokulsarlon_hold_ice.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("47_jokulsarlon_push_pose.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("手捧千年冰川冰 ＆ 岸邊趣味借位合影  |  HOLDING THOUSAND-YEAR ICE", 2.88),
    ),
    clip(
        ph("48_eastfjords_horses.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("49_eastfjords_mirror_fjord.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("駛入東峽灣一號公路・冰島馬與鏡面海灣  |  EASTFJORDS SCENIC RING ROAD", 3.28),
    ),
    clip(
        ph("50_djupivogur_bulandstindur.jpg"), 0.0, 3.4, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("都皮沃古爾・仰望金字塔形冰島聖山  |  DJÚPIVOGUR & BÚLANDSTINDUR", 3.28),
    ),
    clip(
        ph("51_seydisfjordur_snow_pass.jpg"), 0.0, 3.5, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("翻越初雪覆蓋的山嶺・蜿蜒駛向峽灣  |  FJARÐARHEIÐI SNOWY PASS", 2.98),
    ),
    clip(
        ph("52_seydisfjordur_harbor.jpg"), 0.0, 3.4, trans="fade", trans_dur=0.40,
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("塞濟斯菲厄澤・宛如世外桃源的東岸漁村  |  SEYÐISFJÖRÐUR FJORD VILLAGE", 3.28),
    ),
    clip(
        ph("53_seydisfjordur_boats.jpg"), 0.0, 3.5, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("峽灣靜謐如鏡・彩色漁船停泊倒影  |  FJORD HARBOR REFLECTIONS", 3.38),
    ),
    clip(
        ph("55_seydisfjordur_blue_church.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("54_seydisfjordur_skateboard.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("藍教堂秋色倒影 ＆ 致敬白日夢冒險王滑板路  |  BLÁA KIRKJAN & WALTER MITTY ROAD", 3.18),
    ),

    # ===== 極光爆發亮點（塞濟斯菲厄澤・ECC 鎖定零抖動）=====
    clip(
        SEYDIS_AURORA_STAB, 1.5, 7.2, hdr=False, trans="fadeblack", trans_dur=0.50,
        speed=1.8, zoom=False, mute=True, exposure=AURORA_GRADE,
        caption=("塞濟斯菲厄澤・漁村夜空極光大爆發  |  AURORA BOREALIS, SEYÐISFJÖRÐUR", 6.58),
    ),
    clip(
        ph("56_seydisfjordur_aurora_corona.jpg"), 0.0, 4.0, trans="fade", trans_dur=0.50,
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=AURORA_GRADE,
        caption=("紫綠光芒交織・夢幻極光天幕傾瀉而下  |  PURPLE & GREEN AURORA CORONA", 3.48),
    ),

    # ===== ACT VII：北冰島雪原、地熱、米湖溫泉與地下藍冰洞（10/14–10/15）=====
    clip(
        ph("58_snowy_ring_road.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("北上一號公路・瞬間駛入銀白初雪世界  |  WINTER RING ROAD NORTH", 3.28),
    ),
    clip(
        "00012.MTS", 2.5, 4.4, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("納馬菲亞爾地熱區・滾燙硫磺蒸氣噴發  |  NÁMAFJALL HVERIR GEOTHERMAL", 3.78),
    ),
    clip(
        "00013.MTS", 6.0, 3.6, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("濃煙籠罩赭紅大地・彷彿置身火星表面  |  STEAMING SULFUR FUMAROLES", 2.98),
    ),
    clip(
        ph("59_namafjall_mud_pool.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("60_myvatn_nature_baths.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("沸騰泥漿池 ＆ 零下飄雪中泡米湖溫泉  |  MÝVATN NATURE BATHS IN SNOW", 3.28),
    ),
    clip(
        ph("61_lofthellir_snow_trek.jpg"), 0.0, 3.6, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("62_lofthellir_cave_entry.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("徒步穿越雪原熔岩・垂降洛夫特赫利爾冰洞  |  LOFTHELLIR LAVA TUBE ICE CAVE", 3.48),
    ),
    clip(
        ph("63_lofthellir_ice_stalagmites.jpg"), 0.0, 4.0, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=CAVE_GRADE,
        caption=("深入熔岩地底・與千年冰筍奇觀合影  |  SUBTERRANEAN ICE STALAGMITES", 3.48),
    ),
    clip(
        ph("64_lofthellir_blue_cathedral.jpg"), 0.0, 4.2, trans="fade", trans_dur=0.40,
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=CAVE_GRADE,
        caption=("燈光穿透藍冰・彷彿地底冰晶聖殿  |  ELECTRIC BLUE FROZEN CAVERN", 4.08),
    ),
    clip(
        ph("65_dimmuborgir_snow.jpg"), 0.0, 3.4, trans="none",
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("黑色城堡熔岩迷宮・覆滿純白新雪  |  DIMMUBORGIR SNOWY LAVA FIELDS", 3.28),
    ),
    clip(
        ph("66_skutustadagigar_snow.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("67_snow_icecream.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("米湖偽火山口雪原 ＆ 零下戶外大口吃冰  |  LAKE MÝVATN · ICE CREAM IN SNOW", 3.28),
    ),

    # ===== ACT VIII：北部巨瀑、阿克雷里與環島落日歸途（10/16–10/17）=====
    clip(
        "00015.MTS", 3.5, 5.0, hdr=False, trans="fadeblack", trans_dur=0.40,
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("黛提瀑布・雷霆萬鈞的歐洲水量第一巨瀑  |  DETTIFOSS · EUROPE'S MIGHTIEST FALLS", 4.38),
    ),
    clip(
        ph("68_dettifoss_gorge.jpg"), 0.0, 3.5, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("冰雪玄武岩大峽谷・見證洪荒地貌  |  JÖKULSÁRGLJÚFUR BASALT CANYON", 3.38),
    ),
    clip(
        ph("69_selfoss_waterfall.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("70_krafla_viti_crater.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("塞爾福斯瀑布簾幕 ＆ 克拉夫拉雪白火山口湖  |  SELFOSS & KRAFLA VÍTI CRATER", 3.68),
    ),
    clip(
        "00014.MTS", 3.5, 5.2, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("眾神瀑布・氣勢磅礴的冰藍馬蹄瀑群  |  GOÐAFOSS · WATERFALL OF THE GODS", 4.18),
    ),
    clip(
        ph("74_akureyri_christmas_house.jpg"), 0.0, 3.8, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("72_akureyri_brynja_cone.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("阿克雷里・童話聖誕屋 ＆ Brynja 百年冰淇淋  |  AKUREYRI · JÓLAHÚSIÐ & BRYNJA", 3.68),
    ),
    clip(
        ph("74b_akureyri_icelandic_friend_chat.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("74c_akureyri_icelandic_friend_group.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("阿克雷里・與冰島友人山坡暢談＆港邊合影  |  WITH OUR ICELANDIC FRIEND, AKUREYRI", 3.88),
    ),
    clip(
        ph("75_north_iceland_horses.jpg"), 0.0, 4.0, trans="none",
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("北西岸一號公路・金色草原與冰島馬群  |  NORTH ICELAND RING ROAD HORSES", 3.43),
    ),
    clip(
        ph("76_west_fjord_mirror.jpg"), 0.0, 5.4, trans="fade", trans_dur=0.45,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("西峽灣靜水無波・天空雲影完美映照  |  FJORD MIRROR REFLECTION", 4.78),
    ),
    clip(
        ph("77_ring_road_sunset_rays.jpg"), 0.0, 6.7, trans="fadeblack", trans_dur=0.50,
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("駛向光芒彼端・十四天冰島環島圓滿達成  |  ICELAND RING ROAD COMPLETE", 5.85),
    ),
]

# ==============================================================================
# Edition "full"：2014 冰島極光環島紀實（雙樂章完整珍藏版，~06:05 含 14s 4K 環島軌跡地圖）
#   - 第一樂章（~198s <= 211.0s）：台北出發/阿姆斯特丹/雷克雅維克 → 黃金圈 → 南岸雙瀑/藍湖/首遇極光 → 索斯莫克 → 維克/瓦特納冰川全員攀冰
#   - 第二樂章（~166s + 13.4s 地圖 <= 264.5s）：傑古沙龍冰河湖 → 東峽灣 → 塞濟斯菲厄澤/極光大爆發 → 北冰島雪原/米湖/地下藍冰洞 → 北部巨瀑 → 阿克雷里/冰島友人 → 環島落日歸途
# ==============================================================================
FULL_CLIPS = [
    # ===== OPENING HERO（00:00–00:05.4）：雷克雅維克・維京船骨架日出縮時（ECC 鎖定零抖動）=====
    clip(
        SUNVOYAGER_STAB, 1.2, 5.4, hdr=False, trans="none",
        speed=1.5, zoom=False, mute=True, exposure=NORDIC_GRADE,
    ),

    # ===== CHAPTER 1 — ACT I：啟程・台北 → 阿姆斯特丹 → 雷克雅維克（10/04–10/06）=====
    clip(
        ph("01_tpe_flight_wing.jpg"), 0.0, 3.6, trans="fadeblack", trans_dur=0.45,
        diptych_mate=ph("02_ams_schiphol_sign.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("台北出發・長途飛越雲海轉機阿姆斯特丹  |  TAIPEI → AMSTERDAM SCHIPHOL", 3.48),
    ),
    clip(
        ph("f01_ams_citizenm.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("04_ams_iamsterdam.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("阿姆斯特丹史基浦過夜 ＆ 地標合影  |  CITIZENM SCHIPHOL & I AMSTERDAM", 3.28),
    ),
    clip(
        ph("05_icelandair_approach.jpg"), 0.0, 3.6, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("搭乘冰島航空・飛抵凱夫拉維克  |  AMSTERDAM → KEFLAVÍK, ICELAND", 3.08),
    ),
    clip(
        ph("06_reykjavik_harpa_sunset.jpg"), 0.0, 3.6, trans="fadeblack", trans_dur=0.40,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("雷克雅維克・哈帕音樂廳金色暮光  |  HARPA CONCERT HALL AT DUSK", 3.48),
    ),
    clip(
        ph("08_reykjavik_hotdog.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("09_reykjavik_lobster_soup.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("冰島第一餐・百年羊肉熱狗 ＆ 港邊龍蝦湯  |  BÆJARINS BEZTU & SÆGREIFINN", 3.28),
    ),
    clip(
        ph("10_hallgrimskirkja_night.jpg"), 0.0, 3.6, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("哈爾格林姆教堂・玄武岩管風琴夜景  |  HALLGRÍMSKIRKJA AT NIGHT", 3.48),
    ),
    clip(
        ph("11_sun_voyager_full.jpg"), 0.0, 3.6, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("維京船骨架・迎向北大西洋夢想之舟  |  SUN VOYAGER, REYKJAVÍK", 3.48),
    ),
    clip(
        ph("07_reykjavik_tjornin.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("12_reykjavik_esja_bay.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("托寧湖教堂 ＆ 遠眺覆雪艾斯亞山  |  TJÖRNIN POND & MT. ESJA", 3.28),
    ),
    clip(
        ph("f02_reykjavik_old_harbour.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("f03_reykjavik_street_art.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("雷克雅維克舊港船影 ＆ 繽紛街頭彩繪  |  OLD HARBOUR & STREET ART", 3.28),
    ),
    clip(
        ph("f04_seltjarnarnes_church.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("f05_perlan_glass_dome.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("塞爾蒂亞納內斯教堂 ＆ 珍珠樓玻璃穹頂  |  SELTJARNARNES & PERLAN DOME", 3.28),
    ),
    clip(
        ph("f26_iceland_krona.jpg"), 0.0, 3.4, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("冰島克朗鈔票・啟程前的旅行印記  |  ICELANDIC KRÓNA BANKNOTES", 3.28),
    ),
    clip(
        ph("13_reykjavik_skyline_perlan.jpg"), 0.0, 3.6, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("珍珠樓遠眺・北歐海港與教堂天際線  |  REYKJAVÍK SKYLINE FROM PERLAN", 3.08),
    ),

    # ===== CHAPTER 1 — ACT II：黃金圈奇觀與環島戰車（10/07）=====
    clip(
        ph("14_thingvellir_rift.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("黃金圈・漫步歐亞與北美板塊大裂谷  |  ÞINGVELLIR TECTONIC RIFT", 3.28),
    ),
    clip(
        ph("f06_thingvellir_touch_plates.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("f07_thingvellir_church_cottages.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("親手觸摸雙板塊裂縫 ＆ 湖畔紅頂小屋  |  PLATES RIFT & ÞINGVELLIR CHURCH", 3.28),
    ),
    clip(
        ph("15_thingvellir_oxararfoss.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("16_icelandic_sheep.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("辛格韋德利瀑布 ＆ 路邊蓬鬆冰島綿羊  |  ÖXARÁRFOSS & ICELANDIC SHEEP", 3.28),
    ),
    clip(
        "00001.MTS", 1.5, 4.8, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("黃金瀑布・雙層巨瀑奔騰墜入峽谷  |  GULLFOSS GOLDEN WATERFALL", 4.18),
    ),
    clip(
        ph("17_gullfoss_wide.jpg"), 0.0, 3.4, trans="none",
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("黃金瀑布全景・水霧直衝雲霄的峽谷  |  GULLFOSS CANYON PANORAMA", 3.28),
    ),
    clip(
        "00000.MTS", 3.0, 4.6, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("黃金瀑布近景・感受震撼水霧氣勢  |  GULLFOSS UP CLOSE", 3.98),
    ),
    clip(
        ph("18_geysir_eruption.jpg"), 0.0, 3.4, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("蓋錫爾間歇泉・沸騰水柱直衝天際  |  STROKKUR GEYSIR ERUPTION", 3.28),
    ),
    clip(
        ph("19_skalholt_turf_church.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("f08_kia_sportage_4x4.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("史卡爾霍特草皮教堂 ＆ 環島夥伴四驅車  |  SKÁLHOLT & KIA SPORTAGE 4×4", 3.28),
    ),
    clip(
        ph("20_kerid_crater_lake.jpg"), 0.0, 3.6, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("凱瑞斯火山口湖・赭紅熔岩懷抱翡翠湖水  |  KERIÐ VOLCANIC CRATER LAKE", 3.08),
    ),
    clip(
        ph("21_hallgrimskirkja_sunset.jpg"), 0.0, 3.5, trans="fade", trans_dur=0.40,
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("返回雷克雅維克・秋日壯麗暮雲  |  REYKJAVÍK GOLDEN DUSK", 2.98),
    ),

    # ===== CHAPTER 1 — ACT III：南岸雙瀑布、藍湖溫泉與首遇極光（10/08）=====
    clip(
        "00003.MTS", 2.0, 4.6, hdr=False, trans="fadeblack", trans_dur=0.40,
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("塞里雅蘭瀑布・六十公尺銀白水幕  |  SELJALANDSFOSS WATERFALL", 3.98),
    ),
    clip(
        ph("22_seljalandsfoss_behind.jpg"), 0.0, 3.4, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("穿過水簾洞後方・凝望瀑布奇景  |  WALKING BEHIND THE WATERFALL", 3.28),
    ),
    clip(
        "00004.MTS", 4.5, 4.8, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("斯科加瀑布・水霧中綻放完整彩虹  |  SKÓGAFOSS VIVID RAINBOW", 4.18),
    ),
    clip(
        ph("f09_skogafoss_top_overlook.jpg"), 0.0, 3.5, trans="none",
        motion="pan_rl", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("登頂斯科加瀑布上方・俯瞰壯闊南岸平原  |  SKÓGAFOSS TOP OVERLOOK", 2.98),
    ),
    clip(
        ph("24_blue_lagoon_turquoise.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("f10_blue_lagoon_geothermal_dusk.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("藍湖溫泉・熔岩間的牛奶藍與地熱蒸氣  |  BLUE LAGOON & SVARTSENGI", 3.28),
    ),
    clip(
        ph("26_blue_lagoon_sunset_steam.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("27_blue_lagoon_mud_mask.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("夕陽蒸氣繚繞 ＆ 敷上火山白矽泥面膜  |  SILICA MUD MASK AT SUNSET", 3.28),
    ),
    clip(
        ph("25_blue_lagoon_group.jpg"), 0.0, 3.5, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("四人小隊・藍湖溫暖合影留念  |  FOUR FRIENDS AT BLUE LAGOON", 2.93),
    ),
    clip(
        ph("28_first_aurora_lava.jpg"), 0.0, 4.0, trans="fadeblack", trans_dur=0.45,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=AURORA_GRADE,
        caption=("苔原熔岩夜空・冰島旅程首遇極光  |  FIRST AURORA OVER LAVA FIELD", 3.48),
    ),

    # ===== CHAPTER 1 — ACT IV：4x4 越野巴士涉水・索斯莫克與火山小屋極光（10/09–10/10）=====
    clip(
        ph("28b_thorsmork_bus_seljalandsfoss.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("28c_thorsmork_bus_offroad_river.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("搭 4x4 越野巴士・涉水穿越 F249 冰川河道  |  4×4 OFF-ROAD BUS TO ÞÓRSMÖRK", 3.28),
    ),
    clip(
        ph("29_thorsmork_river_bus.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("31_thorsmork_ridge_arms.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("破浪深入雷神之谷・登頂張開雙臂  |  ÞÓRSMÖRK NATURE RESERVE", 3.28),
    ),
    clip(
        ph("f11_volcano_huts_camp.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("32_thorsmork_braided_valley.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("火山小屋營地 ＆ 群峰包圍的辮狀河谷  |  VOLCANO HUTS & GLACIAL VALLEY", 3.28),
    ),
    clip(
        ph("30_thorsmork_valahnukur_vista.jpg"), 0.0, 3.5, trans="none",
        motion="pan_rl", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("瓦拉努庫爾山稜線・360° 俯瞰冰川河谷  |  VALAHNÚKUR RIDGE, ÞÓRSMÖRK", 2.93),
    ),
    clip(
        VOLCANO_AURORA_STAB, 1.5, 6.7, hdr=False, trans="fadeblack", trans_dur=0.45,
        speed=1.8, zoom=False, mute=True, exposure=AURORA_GRADE,
        caption=("索斯莫克火山小屋・翠綠極光漫舞山谷  |  AURORA AT VOLCANO HUTS", 6.13),
    ),
    clip(
        ph("33_volcano_huts_aurora_peak.jpg"), 0.0, 3.5, trans="fade", trans_dur=0.45,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=AURORA_GRADE,
        caption=("天頂爆發・翡翠極光光帶籠罩夜空  |  EMERALD AURORA OVERHEAD", 2.98),
    ),
    clip(
        ph("34_seljalandsfoss_golden_sunset.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("35_seljalandsfoss_sunset_silh.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("重返塞里雅蘭瀑布・金色夕陽與逆光剪影  |  SELJALANDSFOSS SUNSET SILHOUETTE", 3.28),
    ),
    clip(
        ph("f12_vik_viking_beer_dinner.jpg"), 0.0, 3.6, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("維克小鎮晚餐・舉杯冰島 Viking 啤酒慶祝  |  DINNER TOAST IN VÍK", 3.08),
    ),

    # ===== CHAPTER 1 — ACT V：維克黑沙灘與瓦特納冰川全員攀冰（10/11）=====
    clip(
        ph("36_vik_church.jpg"), 0.0, 3.4, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("38_reynisfjara_seastacks.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("維克紅頂教堂 ＆ 黑沙灘海上玄武岩柱  |  VÍK & REYNISFJARA BEACH", 3.28),
    ),
    clip(
        ph("37_reynisfjara_basalt.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("39_ring_road_sheep_herd.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("鬼斧神工六角柱狀岩 ＆ 公路趕羊奇景  |  BASALT COLUMNS & SHEEP HERDING", 3.28),
    ),
    clip(
        ph("f13_skeidara_twisted_bridge.jpg"), 0.0, 3.6, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("斯凱達拉冰川洪災・扭曲鋼橋遺址  |  SKEIÐARÁ TWISTED BRIDGE", 3.08),
    ),
    clip(
        "00005.MTS", 4.0, 3.8, hdr=False, trans="fadeblack", trans_dur=0.40,
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("搭超級吉普顛簸深入・瓦特納冰川前緣  |  SUPER JEEP TO SKAFTAFELL", 3.18),
    ),
    clip(
        ph("40_skaftafell_glacier_overview.jpg"), 0.0, 3.4, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("歐洲最大瓦特納冰原・壯觀冰舌全景  |  VATNAJÖKULL GLACIER TONGUE", 3.28),
    ),
    clip(
        "GOPR0802.MP4", 7.0, 3.6, hdr=False, trans="none",
        mute=True, exposure=GOPRO_GRADE,
        caption=("穿上冰爪手握冰斧・踏上千年冰川健行  |  GLACIER HIKING, SKAFTAFELL", 3.48),
    ),
    clip(
        "GOPR0803.MP4", 10.0, 3.6, hdr=False, trans="none",
        mute=True, exposure=GOPRO_GRADE,
        caption=("魚眼第一視角・翻越起伏冰川稜線  |  CROSSING THE GLACIER CREST", 3.48),
    ),
    clip(
        "GOPR0813.MP4", 1.2, 3.6, hdr=False, trans="none",
        mute=True, exposure=GOPRO_GRADE,
        caption=("火山灰與白雪交織・行進在奇幻冰脊  |  TREKKING THE VOLCANIC ICE RIDGE", 3.48),
    ),
    clip(
        "00006.MTS", 4.0, 4.0, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("嚮導架設安全冰栓・全員攀冰準備就緒  |  SETTING ICE ANCHORS & GEAR", 3.38),
    ),
    clip(
        "00007.MTS", 58.0, 4.6, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("垂直藍冰壁攀冰挑戰（一）・穩步攀登  |  ICE CLIMBING — CLIMBER 1", 3.98),
    ),
    clip(
        "00008.MTS", 40.0, 4.6, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("垂直藍冰壁攀冰挑戰（二）・雙斧直上  |  ICE CLIMBING — CLIMBER 2", 3.98),
    ),
    clip(
        "00009.MTS", 30.0, 4.6, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("垂直藍冰壁攀冰挑戰（三）・突破冰稜  |  ICE CLIMBING — CLIMBER 3", 3.98),
    ),
    clip(
        "00010.MTS", 13.0, 4.6, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("垂直藍冰壁攀冰挑戰（四）・成功登頂  |  ICE CLIMBING — CLIMBER 4", 3.98),
    ),
    clip(
        "GP030801.MP4", 215.0, 4.2, hdr=False, trans="none",
        mute=True, exposure=GOPRO_GRADE,
        caption=("探訪冰壁裂隙深處・觸摸原始藍冰  |  EXPLORING THE BLUE ICE CAVITY", 4.08),
    ),
    clip(
        ph("41_skaftafell_blue_moulin.jpg"), 0.0, 3.6, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("俯探冰川豎井・純粹晶瑩的千年藍冰  |  ELECTRIC BLUE GLACIAL MOULIN", 3.48),
    ),
    clip(
        ph("42_skaftafell_crevasse_portrait.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("43_skaftafell_glacier_jump.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("深入藍冰裂縫探險 ＆ 冰原歡呼飛躍  |  ICE CREVASSE & GLACIER LEAP", 3.43),
    ),

    # ===== CHAPTER 2 — ACT VI：傑古沙龍冰河湖與東峽灣童話漁村（10/12–10/13）=====
    clip(
        "00011.MTS", 4.0, 5.4, hdr=False, trans="fadeblack", trans_dur=0.45,
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("傑古沙龍冰河湖・湛藍冰山靜靜漂向大海  |  JÖKULSÁRLÓN GLACIER LAGOON", 4.78),
    ),
    clip(
        ph("f14_jokulsarlon_amphibian_boat.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("44_jokulsarlon_blue_ice.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("搭乘水陸兩棲船・近距離穿梭浮冰陣  |  AMPHIBIAN BOAT & CYAN ICEBERGS", 3.88),
    ),
    clip(
        ph("45_jokulsarlon_ice_arch.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("46_jokulsarlon_hold_ice.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("天然冰雕拱門 ＆ 親手捧起千年冰川冰  |  ICE ARCH & THOUSAND-YEAR ICE", 3.88),
    ),
    clip(
        ph("47_jokulsarlon_push_pose.jpg"), 0.0, 3.6, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("冰河湖畔趣味借位合影・留下歡樂瞬間  |  PLAYFUL MOMENT AT JÖKULSÁRLÓN", 3.08),
    ),
    clip(
        ph("48_eastfjords_horses.jpg"), 0.0, 4.0, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("49_eastfjords_mirror_fjord.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("駛入東峽灣一號公路・冰島馬與鏡面海灣  |  EASTFJORDS SCENIC RING ROAD", 3.88),
    ),
    clip(
        ph("f15_almannaskard_tunnel.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("50_djupivogur_bulandstindur.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("阿爾曼納斯卡隧道 ＆ 都皮沃古爾聖山  |  ALMANNASKARÐ & BÚLANDSTINDUR", 3.88),
    ),
    clip(
        ph("51_seydisfjordur_snow_pass.jpg"), 0.0, 3.8, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("翻越初雪覆蓋的山嶺・蜿蜒駛向峽灣  |  FJARÐARHEIÐI SNOWY PASS", 3.28),
    ),
    clip(
        ph("52_seydisfjordur_harbor.jpg"), 0.0, 4.0, trans="fade", trans_dur=0.40,
        diptych_mate=ph("f17_tvisongur_sound_domes.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("塞濟斯菲厄澤俯瞰 ＆ 五聲道音場圓頂  |  SEYÐISFJÖRÐUR & TVÍSÖNGUR DOMES", 3.88),
    ),
    clip(
        ph("53_seydisfjordur_boats.jpg"), 0.0, 3.8, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("峽灣靜謐如鏡・彩色漁船停泊倒影  |  FJORD HARBOR REFLECTIONS", 3.68),
    ),
    clip(
        ph("f18_hotel_aldan_walter_mitty.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("f16_bistro_skaftfell_pizza.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("電影取景旅館 Hótel Aldan ＆ 港邊披薩晚餐  |  HÓTEL ALDAN & BISTRO SKAFTFELL", 3.88),
    ),
    clip(
        ph("55_seydisfjordur_blue_church.jpg"), 0.0, 4.2, trans="none",
        diptych_mate=ph("54_seydisfjordur_skateboard.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("藍教堂秋色倒影 ＆ 致敬白日夢冒險王滑板路  |  BLÁA KIRKJAN & WALTER MITTY ROAD", 3.58),
    ),

    # ===== 極光爆發亮點（塞濟斯菲厄澤加長版 9.0s・ECC 鎖定零抖動）=====
    clip(
        SEYDIS_AURORA_STAB, 1.0, 9.0, hdr=False, trans="fadeblack", trans_dur=0.50,
        speed=1.8, zoom=False, mute=True, exposure=AURORA_GRADE,
        caption=("塞濟斯菲厄澤・漁村夜空極光大爆發  |  AURORA BOREALIS, SEYÐISFJÖRÐUR", 8.38),
    ),
    clip(
        ph("56_seydisfjordur_aurora_corona.jpg"), 0.0, 4.0, trans="fade", trans_dur=0.50,
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=AURORA_GRADE,
        caption=("紫綠光芒交織・夢幻極光天幕傾瀉而下  |  PURPLE & GREEN AURORA CORONA", 3.88),
    ),
    clip(
        ph("57_seydisfjordur_aurora_village.jpg"), 0.0, 4.2, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=AURORA_GRADE,
        caption=("靜謐峽灣燈火上・綠色光簾永生難忘  |  AURORA CURTAINS OVER THE VILLAGE", 3.68),
    ),

    # ===== CHAPTER 2 — ACT VII：北冰島雪原、地熱、米湖溫泉與地下藍冰洞（10/14–10/15）=====
    clip(
        ph("58_snowy_ring_road.jpg"), 0.0, 3.8, trans="fadeblack", trans_dur=0.40,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("北上一號公路・瞬間駛入銀白初雪世界  |  WINTER RING ROAD NORTH", 3.68),
    ),
    clip(
        "00012.MTS", 2.5, 4.6, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("納馬菲亞爾地熱區・滾燙硫磺蒸氣噴發  |  NÁMAFJALL HVERIR GEOTHERMAL", 3.98),
    ),
    clip(
        "00013.MTS", 6.0, 4.2, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("濃煙籠罩赭紅大地・彷彿置身火星表面  |  STEAMING SULFUR FUMAROLES", 3.58),
    ),
    clip(
        ph("59_namafjall_mud_pool.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("f19_krafla_pipe_arch.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("沸騰泥漿池 ＆ 克拉夫拉地熱廠巨管拱門  |  HVERIR MUD POOL & KRAFLA PIPE", 3.88),
    ),
    clip(
        ph("f20_grjotagja_lava_cave.jpg"), 0.0, 4.2, trans="none",
        diptych_mate=ph("60_myvatn_nature_baths.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("格爾約塔焦藍洞溫泉 ＆ 飄雪中泡米湖溫泉  |  GRJÓTAGJÁ & MÝVATN NATURE BATHS", 4.08),
    ),
    clip(
        ph("f21_vogafjos_cowshed_cafe.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("f22_lofthellir_super_jeep.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("牛舍景觀餐廳 ＆ 超級吉普奔馳雪原  |  VOGAFJÓS CAFÉ & SUPER JEEP", 3.48),
    ),
    clip(
        ph("61_lofthellir_snow_trek.jpg"), 0.0, 4.0, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("62_lofthellir_cave_entry.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("徒步穿越雪原熔岩・垂降洛夫特赫利爾冰洞  |  LOFTHELLIR LAVA TUBE ICE CAVE", 3.88),
    ),
    clip(
        ph("63_lofthellir_ice_stalagmites.jpg"), 0.0, 4.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=CAVE_GRADE,
        caption=("深入熔岩地底・與千年冰筍奇觀合影  |  SUBTERRANEAN ICE STALAGMITES", 3.68),
    ),
    clip(
        ph("64_lofthellir_blue_cathedral.jpg"), 0.0, 4.4, trans="fade", trans_dur=0.40,
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=CAVE_GRADE,
        caption=("燈光穿透藍冰・彷彿地底冰晶聖殿  |  ELECTRIC BLUE FROZEN CAVERN", 4.28),
    ),
    clip(
        ph("65_dimmuborgir_snow.jpg"), 0.0, 3.8, trans="none",
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("黑色城堡熔岩迷宮・覆滿純白新雪  |  DIMMUBORGIR SNOWY LAVA FIELDS", 3.68),
    ),
    clip(
        ph("66_skutustadagigar_snow.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("67_snow_icecream.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("米湖偽火山口雪原 ＆ 零下戶外大口吃冰  |  LAKE MÝVATN · ICE CREAM IN SNOW", 3.48),
    ),

    # ===== CHAPTER 2 — ACT VIII：北部巨瀑、阿克雷里與環島落日歸途（10/16–10/17）=====
    clip(
        "00015.MTS", 3.5, 5.2, hdr=False, trans="fadeblack", trans_dur=0.40,
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("黛提瀑布・雷霆萬鈞的歐洲水量第一巨瀑  |  DETTIFOSS · EUROPE'S MIGHTIEST FALLS", 4.58),
    ),
    clip(
        ph("68_dettifoss_gorge.jpg"), 0.0, 3.8, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("冰雪玄武岩大峽谷・見證洪荒地貌  |  JÖKULSÁRGLJÚFUR BASALT CANYON", 3.68),
    ),
    clip(
        ph("69_selfoss_waterfall.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("70_krafla_viti_crater.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("塞爾福斯瀑布簾幕 ＆ 克拉夫拉雪白火山口湖  |  SELFOSS & KRAFLA VÍTI CRATER", 3.88),
    ),
    clip(
        "00014.MTS", 3.5, 5.2, hdr=False, trans="none",
        deinterlace="auto", mute=True, exposure=MTS_GRADE,
        caption=("眾神瀑布・氣勢磅礴的冰藍馬蹄瀑群  |  GOÐAFOSS · WATERFALL OF THE GODS", 4.58),
    ),
    clip(
        ph("71_godafoss_wide.jpg"), 0.0, 3.8, trans="none",
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("冰雪環繞的眾神瀑布・北冰島經典地標  |  GOÐAFOSS WINTER PANORAMA", 3.28),
    ),
    clip(
        ph("f25_akureyri_church_steps.jpg"), 0.0, 4.0, trans="fadeblack", trans_dur=0.40,
        diptych_mate=ph("74_akureyri_christmas_house.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("阿克雷里大教堂階梯 ＆ 童話聖誕屋  |  AKUREYRI CHURCH & JÓLAHÚSIÐ", 3.88),
    ),
    clip(
        ph("72_akureyri_brynja_cone.jpg"), 0.0, 3.8, trans="none",
        diptych_mate=ph("73_akureyri_brynja_sign.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("北國必訪・Brynja 百年巧克力脆皮霜淇淋  |  BRYNJA ICE CREAM, AKUREYRI", 3.68),
    ),
    clip(
        ph("f23_holtsel_farm_icecream.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("f24_holtsel_geese_portrait.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("Holtsel 農場手作莓果冰 ＆ 與可愛鵝群互動  |  HOLTSEL FARM ICE CREAM & GEESE", 3.88),
    ),
    clip(
        ph("74b_akureyri_icelandic_friend_chat.jpg"), 0.0, 4.2, trans="none",
        diptych_mate=ph("74c_akureyri_icelandic_friend_group_dehazed.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("阿克雷里・與冰島友人山坡暢談＆港邊合影  |  WITH OUR ICELANDIC FRIEND, AKUREYRI", 4.08),
    ),
    clip(
        ph("f27_petting_icelandic_horse.jpg"), 0.0, 4.0, trans="none",
        diptych_mate=ph("75_north_iceland_horses.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
        caption=("北西岸一號公路・溫柔撫摸可愛冰島馬  |  ICELANDIC HORSES ALONG ROUTE 1", 3.43),
    ),
    clip(
        ph("76_west_fjord_mirror.jpg"), 0.0, 5.2, trans="fade", trans_dur=0.45,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("西峽灣靜水無波・天空雲影完美映照  |  FJORD MIRROR REFLECTION", 4.58),
    ),
    clip(
        ph("77_ring_road_sunset_rays.jpg"), 0.0, 6.4, trans="fadeblack", trans_dur=0.50,
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("駛向光芒彼端・十四天冰島環島圓滿達成  |  ICELAND RING ROAD COMPLETE", 5.55),
    ),
]

PROJECT = ThemeProject(
    theme_id="iceland_aurora_2014",
    source_dir=DEFAULT_VIDEO_DIR,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="冰島・極光環島紀實",
    title_badge="ICELAND RING ROAD  ·  AURORA",
    title_accent_rgba=(72, 232, 168, 240),
    title_sub="TAIPEI · AMSTERDAM · ICELAND  |  OCT 2014",
    title_stats=[("ROUTE", "1,888 KM"), ("DURATION", "14 DAYS"), ("YEAR", "2014")],
    outro_text="",
    bar_h=0,
    caption_bg_alpha=240,
    caption_font_scale=1.30,
    intro_dim_alpha=0.42,
    fade_in_sec=0.90,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    outro_black_hold_sec=0.0,
    outro_dur_sec=0.0,
    fade_out_sec=0.0,
    color_grade=NORDIC_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.10:saturation=1.14,"
        "colorbalance=rs=-0.006:gs=0.014:bs=0.008"
    ),
    editions={
        "short": EditionSpec(
            name="2014 冰島極光環島紀實（4K 60fps 精華版＋環島軌跡動畫）",
            output_stem="iceland-aurora-ring-road-2014",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_MAIN],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=0.90,
            bgm_fade_out_sec=4.00,
            bgm_fade_out_curve="exp",
            custom_outro_video=MAP_OUTRO_VIDEO,
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
            youtube=YouTubePublishSpec(
                title="2014 冰島極光環島 14日紀實｜Iceland Ring Road & Aurora Borealis Documentary (4K)",
                description=(
                    "【正體中文】\n"
                    "依真實拍攝時間軸完整記錄 2014 年 10 月 4 日至 17 日，從台北出發、阿姆斯特丹轉機飛抵冰島的 14 天環島極光之旅！\n"
                    "全片結合 1080i .MTS 相機實拍（自動 bwdif 去交錯）、GoPro 60fps 冰川健行第一視角、三段經 OpenCV ECC 虛擬腳架鎖定穩定之經典縮時攝影（維京船日出、索斯莫克火山小屋極光、塞濟斯菲厄澤極光大爆發），"
                    "並從 1,747 張精選照片中挑出最具代表性的環島風景與團隊合影，全程搭配豐富中英雙語地點與情境字幕，片尾接上 4K 60fps 冰島一號公路 1,888 公里真實路網環島軌跡地圖動畫。\n"
                    "\n"
                    "---\n"
                    "\n"
                    "【English】\n"
                    "A chronological 4K documentary capturing our 14-day Iceland Ring Road & Aurora Borealis journey (Oct 4–17, 2014), "
                    "from Taipei via Amsterdam Schiphol to Reykjavík and all the way around Route 1.\n"
                    "Highlights include the Golden Circle (Þingvellir, Gullfoss, Strokkur Geysir, Kerið), Seljalandsfoss, Skógafoss rainbow, "
                    "Blue Lagoon sunset, 4x4 off-road highland bus river crossing into Þórsmörk & Volcano Huts Aurora, Vík & Reynisfjara black sand beach, "
                    "Vatnajökull glacier hiking & ice climbing, Jökulsárlón Glacier Lagoon, Eastfjords & Seyðisfjörður Aurora outburst, "
                    "Námafjall geothermal vents, Mývatn Nature Baths, Lofthellir underground ice cave, Dettifoss, Goðafoss, Akureyri & reuniting with our Icelandic friend, "
                    "and a custom 4K 60fps animated Ring Road map trajectory outro."
                ),
                tags=[
                    "冰島",
                    "極光",
                    "冰島環島",
                    "Iceland",
                    "Ring Road",
                    "Aurora Borealis",
                    "Northern Lights",
                    "旅遊紀錄片",
                    "Travel Documentary",
                    "縮時攝影",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2014冰島極光環島.jpg",
                recording_date="2014-10-04",
            ),
        ),
        "full": EditionSpec(
            name="2014 冰島極光環島紀實（4K 60fps 雙樂章完整珍藏版＋環島軌跡動畫）",
            output_stem="iceland-aurora-ring-road-2014-full",
            clips=FULL_CLIPS,
            bgm_tracks=[BGM_FULL_CH1, BGM_FULL_CH2],
            bgm_mode="chain",
            chapter2_keyword="傑古沙龍冰河湖",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=0.90,
            bgm_fade_out_sec=4.00,
            bgm_fade_out_curve="exp",
            custom_outro_video=MAP_OUTRO_VIDEO,
            custom_outro_trans="fadeblack",
            custom_outro_trans_dur=0.60,
            youtube=YouTubePublishSpec(
                title="2014 冰島極光環島 14日完整珍藏版｜Iceland Ring Road & Aurora Full Documentary (4K)",
                description=(
                    "【正體中文】\n"
                    "雙樂章逾 6 分鐘完整珍藏版！依真實拍攝時間軸收錄 2014 年 10 月 4 日至 17 日，從台北出發、阿姆斯特丹轉機飛抵冰島的 14 天環島極光之旅。\n"
                    "完整版額外收錄：雷克雅維克舊港彩繪與珍珠樓穹頂、黃金瀑布近景霧氣實拍、斯凱達拉洪災扭曲鋼橋、GoPro 冰川稜線大縱走與藍冰洞穴探訪、**四位旅伴全員垂直藍冰壁攀冰**、"
                    "傑古沙龍水陸兩棲船、Tvísöngur 音場圓頂、Hótel Aldan 與披薩晚餐、格爾約塔焦藍洞溫泉、牛舍餐廳、阿克雷里大教堂與 Holtsel 農場冰淇淋餵鵝、與冰島友人重逢合影，以及加長版塞濟斯菲厄澤極光大爆發縮時與片尾 4K 環島軌跡地圖動畫。\n"
                    "\n"
                    "---\n"
                    "\n"
                    "【English】\n"
                    "The ~6-minute two-chapter Extended Collector's Edition of our 14-day Iceland Ring Road & Aurora Borealis journey (Oct 4–17, 2014).\n"
                    "Includes extra moments from Reykjavík Old Harbour & Perlan dome, close-up Gullfoss live footage, the twisted Skeiðará bridge, "
                    "ALL FOUR teammates climbing the vertical blue ice wall on Vatnajökull, Jökulsárlón amphibian boat tour, Tvísöngur sound domes, "
                    "Hótel Aldan & Bistro Skaftfell, Grjótagjá blue lava cave, Vogafjós Cowshed Café, Akureyri Church & Holtsel farm ice cream, "
                    "extended Seyðisfjörður Aurora Borealis timelapse, reuniting with our Icelandic friend, petting Icelandic horses, and our custom 4K 60fps Ring Road animated map outro."
                ),
                tags=[
                    "冰島",
                    "極光",
                    "冰島環島",
                    "冰島完整版",
                    "Iceland",
                    "Ring Road",
                    "Aurora Borealis",
                    "Northern Lights",
                    "旅遊紀錄片",
                    "Travel Documentary",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2014冰島極光環島_完整版.jpg",
                recording_date="2014-10-04",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2014冰島極光環島.jpg",
            src_file=ph("57_seydisfjordur_aurora_village.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="ICELAND RING ROAD  ·  14 DAYS",
            main_title="冰島極光環島",
            sub_title="2014 冰與火十四日紀實",
            en_footer="ICELAND RING ROAD & AURORA  ·  OCT 2014",
            accent_rgba=(72, 232, 168, 255),
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2014冰島極光環島_完整版.jpg",
            src_file=ph("31_thorsmork_ridge_arms.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="ICELAND RING ROAD  ·  EXTENDED",
            main_title="冰島極光環島",
            sub_title="2014 十四日完整珍藏版",
            en_footer="ICELAND RING ROAD FULL DOCUMENTARY  ·  OCT 2014",
            accent_rgba=(72, 232, 168, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
