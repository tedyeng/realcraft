#!/usr/bin/env python3
"""
主題專案檔：2015 瑞士少女峰馬拉松紀實 (projects/jungfrau_marathon_2015.py)

嚴格依據實際拍攝素材（2015/09/04–09/16，貝林佐納 → 策馬特・馬特洪峰 → 伯恩 → 少女峰・菲斯特 → 少女峰馬拉松正賽 → 琉森・蘇黎世）真實時間軸編排：
  - 全片 53 段分鏡（50 張精選照片＋2 段 1080p 實拍影片＋1 段 4K 策馬特馬特洪峰縮時，總長約 4m05s）。
  - 亮點實拍原音保留：
      1. `DSCF6552.MOV`（伯恩天文鐘樓報時，ambient=0.65，溫柔閃避配樂）
      2. `R0674685.MOV`（少女峰馬拉松高山阿爾卑斯長號現場演奏，ambient=0.45，深度閃避配樂 duck_bgm=0.14）
  - 策馬特縮時 `09-07_策馬特縮時.mp4`（4096x2712）關閉數位縮放（`zoom=False`）杜絕整數像素跳格抖動。
  - 全片靜態照片啟用雙層人物零裁切保護（`person_safe=True`），直式照片採零裁切 `floating_card`（`alpine_slate`），6 張超寬全景採緩慢橫搖。
  - 全新未使用雙樂章配樂（`bgm_mode="chain"` 平滑 3.0s 交叉淡入淡出，零靜音斷層）：
      - Act I–II（貝林佐納・策馬特・伯恩・少女峰）：`Inspiring and Uplifting Acoustic Travel Upbeat Background_05.WAV`（131.1s）
      - Act III–IV（馬拉松正賽・阿爾卑斯長號・榮耀衝線・終章）：`Benzosonix - Epic Inspiration main long.wav`（159.3s）

執行方式：
  .venv/bin/python projects/jungfrau_marathon_2015.py --preflight
  .venv/bin/python projects/jungfrau_marathon_2015.py --edition short --preview --sync-doc --review
  .venv/bin/python projects/jungfrau_marathon_2015.py --edition short --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Photos" / "2015" / "少女峰馬拉松"),
    )
)
VIDEO_SOURCE_ROOT = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2015" / "少女峰馬拉松"),
    )
)
TIMELAPSE_ZERMATT = Path(
    os.environ.get(
        "TIMELAPSE_ZERMATT",
        str(Path.home() / "Videos" / "Timelapse" / "2015" / "09-07_策馬特縮時.mp4"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_jungfrau_marathon_2015"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "jungfrau_marathon_2015_photos.json"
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


def vid(name: str) -> str:
    return str(VIDEO_SOURCE_ROOT / name)


ALPINE_GRADE = (
    "eq=gamma=1.02:contrast=1.05:saturation=1.07,"
    "colorbalance=rs=-0.004:gs=0.002:bs=0.010:rh=0.008:bh=0.006"
)

BGM_CH1 = (
    "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/"
    "Inspiring and Uplifting Acoustic Travel Upbeat Background_05.WAV"
)
BGM_CH2 = (
    "audiojungle-18501606-inspiring-cinematic-trailer/"
    "Benzosonix - Epic Inspiration main long.wav"
)


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "push_in",
    trans: str = "fade",
    trans_dur: float = 0.50,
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
        motion_ease="linear",
        motion_amount=0.036,
        person_safe=True,
        card_theme=card_theme,
        ambient=0.0,
    )


SHORT_CLIPS = [
    # ═══════════════════════════════════════════════════════════════════════
    # Act I — 貝林佐納三城堡・策馬特馬特洪峰（09/04 – 09/09）
    # ═══════════════════════════════════════════════════════════════════════
    _p("01_bellinzona_twilight.jpg", 5.2, motion="push_in", trans="fade", trans_dur=0.65),
    _p(
        "02_bellinzona_couple_bench.jpg",
        3.9,
        caption="貝林佐納・踏上瑞士旅程的第一張微笑  |  BELLINZONA  ·  TICINO, SWITZERLAND",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "03_bellinzona_vineyard.jpg",
        3.6,
        caption="貝林佐納・中世紀石牆與滿山葡萄園  |  CASTLE WALLS & VINEYARDS",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "04_bellinzona_pano.jpg",
        4.6,
        caption="蒙特貝洛城堡・壯闊阿爾卑斯山城全景  |  MONTEBELLO CASTLE PANORAMA",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "05_bellinzona_brass_band.jpg",
        3.7,
        caption="貝林佐納・熱情洋溢的瑞士銅管樂隊遊行  |  SWISS BRASS BAND PARADE",
        motion="pull_out",
        trans="fadeblack",
        trans_dur=0.60,
    ),
    clip(
        str(TIMELAPSE_ZERMATT),
        2.0,
        dur=6.8,
        caption=("策馬特 縮時・馬特洪峰與翻湧雲海的午後  |  MATTERHORN TIMELAPSE  ·  ZERMATT", 6.0),
        trans="fade",
        trans_dur=0.55,
        zoom=False,
        ambient=0.0,
    ),
    _p(
        "06_matterhorn_cloud_sea.jpg",
        4.2,
        caption="馬特洪峰・突破雲海的王者山稜  |  MATTERHORN ABOVE THE CLOUDS",
        motion="push_in",
        trans="none",
    ),
    _p(
        "07_matterhorn_cloud_pano.jpg",
        4.8,
        caption="高納葛拉特・無邊際白色雲海與群峰全景  |  ALPINE SEA OF CLOUDS PANORAMA",
        motion="pan_rl",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "08_zermatt_cablecar.jpg",
        3.6,
        caption="策馬特・乘著纜車一路奔向雪線之上  |  ASCENDING OVER ZERMATT",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "09_riffelsee_reflection.jpg",
        4.3,
        caption="利菲爾湖・如鏡面般倒映的馬特洪峰  |  RIFFELSEE MIRROR REFLECTION",
        motion="push_in",
        trans="fade",
        trans_dur=0.55,
    ),
    _p(
        "10_matterhorn_heart.jpg",
        4.2,
        caption="洛特峰・雙手愛心框住心中的神山  |  FRAMING THE MATTERHORN  ·  ROTHORN",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "11_matterhorn_alpenglow.jpg",
        4.6,
        caption="馬特洪峰・第一道金色日照染紅尖峰  |  GOLDEN ALPENGLOW AT DAWN",
        motion="push_in",
        trans="none",
    ),
    _p(
        "12_matterhorn_piggyback.jpg",
        4.0,
        caption="策馬特・馬特洪峰前最開懷的笑聲  |  LAUGHTER BENEATH THE PEAK",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "13_matterhorn_startrails.jpg",
        4.4,
        caption="馬特洪峰 夜空・旋轉星軌守護的靜謐山巔  |  STAR TRAILS OVER MATTERHORN",
        motion="push_in",
        trans="fadeblack",
        trans_dur=0.45,
    ),
    _p(
        "14_zermatt_night_glow.jpg",
        4.1,
        caption="策馬特 夜景・萬家燈火溫暖的藍調山谷  |  ZERMATT BLUE HOUR VILLAGE",
        motion="pull_out",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "15_glacier_paradise_cross.jpg",
        3.9,
        caption="冰川天堂・海拔 3,883 公尺的雲端十字架  |  MATTERHORN GLACIER PARADISE",
        motion="push_in",
        trans="none",
    ),
    _p(
        "16_gornergrat_train.jpg",
        3.7,
        caption="高納葛拉特・橘紅登山列車穿越冰原  |  GORNERGRAT RAILWAY",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "17_gorner_glacier_pano.jpg",
        4.8,
        caption="高納冰河・萬年冰雪刻劃的壯闊谷地  |  GORNER GLACIER PANORAMA",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "18_glacier_couple_jump.jpg",
        3.9,
        caption="高納葛拉特・對著雪山大聲歡呼  |  CHEERING ABOVE THE GLACIER",
        motion="push_in",
        trans="none",
    ),
    _p(
        "19_snow_jump.jpg",
        3.7,
        caption="冰原雪地・縱身躍進銀白世界  |  LEAP INTO THE ALPINE SNOW",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "20_holding_sun.jpg",
        4.0,
        caption="阿爾卑斯・雙手高舉托起耀眼高山烈陽  |  HOLDING THE ALPINE SUN",
        motion="floating_card",
        trans="fadeblack",
        trans_dur=0.60,
    ),
    # ═══════════════════════════════════════════════════════════════════════
    # Act II — 伯恩古城・少女峰歐洲之巔・菲斯特懸崖（09/10 – 09/11）
    # ═══════════════════════════════════════════════════════════════════════
    clip(
        vid("DSCF6552.MOV"),
        14.0,
        dur=5.6,
        caption=("伯恩 天文鐘樓・走過百年的整點鐘聲  |  ZYTGLOGGE CLOCK TOWER  ·  BERN", 4.8),
        trans="none",
        ambient=0.85,
        duck_bgm=0.22,
    ),
    _p(
        "21_bern_fountain.jpg",
        3.8,
        caption="伯恩 古城・色彩繽紛的百年街頭噴泉  |  OLD TOWN FOUNTAIN  ·  BERN",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "22_bern_accordion.jpg",
        3.7,
        caption="伯恩・街角傳來的輕快手風琴樂音  |  STREET ACCORDION  ·  BERN",
        motion="push_in",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "23_jungfraujoch_arms.jpg",
        4.0,
        caption="少女峰・在歐洲之巔張開雙臂擁抱寒風  |  JUNGFRAUJOCH  ·  TOP OF EUROPE",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "24_jungfraujoch_couple.jpg",
        4.0,
        caption="少女峰・海拔三千四百五十公尺的合影  |  3,454M  ·  JUNGFRAUJOCH",
        motion="push_in",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "25_first_cliff_walk.jpg",
        3.9,
        caption="菲斯特・懸掛在絕壁上的天空步道  |  FIRST CLIFF WALK  ·  GRINDELWALD",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "26_grindelwald_valley.jpg",
        4.0,
        caption="格林德瓦・如畫般的翠綠草坡與木屋  |  GRINDELWALD VALLEY",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "27_eiger_meadow.jpg",
        4.1,
        caption="艾格峰北壁・靜待明日馬拉松的高山草甸  |  EIGER NORTH FACE  ·  ALPINE MEADOW",
        motion="push_in",
        trans="none",
    ),
    _p(
        "28_eiger_bench.jpg",
        4.3,
        caption="格林德瓦・坐看阿爾卑斯群峰的靜謐午後  |  FACING EIGER, MÖNCH & JUNGFRAU",
        motion="pull_out",
        trans="fadeblack",
        trans_dur=0.70,
    ),
    # ═══════════════════════════════════════════════════════════════════════
    # Act III — 2015 少女峰馬拉松正賽・阿爾卑斯長號・榮耀衝線（09/12）
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "29_race_team_taiwan.jpg",
        4.2,
        caption="少女峰馬拉松・起跑前披上 TAIWAN 戰袍  |  TEAM TAIWAN  ·  JUNGFRAU MARATHON",
        motion="push_in",
        trans="none",
    ),
    _p(
        "30_race_couple_start.jpg",
        4.0,
        caption="茵特拉肯・出發前最堅定的應援微笑  |  INTERLAKEN START  ·  42.195 KM",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "31_race_start_arch.jpg",
        3.9,
        caption="起跑拱門・瑞士國旗飄揚的熱血時刻  |  START ARCH  ·  JUNGFRAU MARATHON",
        motion="push_in",
        trans="none",
    ),
    _p(
        "32_race_interlaken_pack.jpg",
        3.9,
        caption="茵特拉肯・數千跑者迎著雪山齊聲出發  |  RACING THROUGH INTERLAKEN",
        motion="pan_lr",
        trans="none",
    ),
    _p(
        "33_race_river_train.jpg",
        4.0,
        caption="冰河溪畔・伴隨登山火車一路向上奔馳  |  BESIDE THE GLACIER RIVER",
        motion="push_in",
        trans="none",
    ),
    _p(
        "34_race_lauterbrunnen.jpg",
        4.9,
        caption="盧達本納谷地・壯麗峭壁下的跑者長龍  |  LAUTERBRUNNEN VALLEY",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "35_race_massif_pano.jpg",
        5.0,
        caption="艾格・僧侶・少女峰・抬頭即是雪白群巔  |  EIGER, MÖNCH & JUNGFRAU MASSIF",
        motion="pan_rl",
        trans="fade",
        trans_dur=0.55,
    ),
    clip(
        vid("R0674685.MOV"),
        8.0,
        dur=7.5,
        caption=("賽道現場・阿爾卑斯長號在雪山下迴盪  |  LIVE ALPHORN ENSEMBLE  ·  2,000M+", 6.6),
        trans="none",
        ambient=0.42,
        duck_bgm=0.18,
    ),
    _p(
        "36_race_ridge_pano.jpg",
        5.0,
        caption="爬升一千八百公尺・蜿蜒於高山稜線的人龍  |  +1,829M CLIMB ALONG THE RIDGE",
        motion="pan_lr",
        trans="none",
    ),
    _p(
        "37_race_arms_wide.jpg",
        4.1,
        caption="賽道現場・與阿爾卑斯長號團合影留念  |  WITH THE ALPHORN ENSEMBLE",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "38_race_km40.jpg",
        3.9,
        caption="KM 40・終點前的最後兩公里咬牙衝刺  |  KM 40  ·  FINAL PUSH",
        motion="push_in",
        trans="none",
    ),
    _p(
        "39_race_alphafoto.jpg",
        4.3,
        caption="官方賽道寫真・在最美的風景裡奔跑  |  OFFICIAL COURSE PHOTO  ·  KM 40+",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "40_race_km41_lake.jpg",
        3.9,
        caption="KM 41・倒映雪峰的高山湖畔最後彎道  |  KM 41  ·  ALPINE LAKE TURN",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "41_race_jungfrau_train.jpg",
        3.9,
        caption="少女峰鐵道・紅色列車呼嘯穿越山稜  |  JUNGFRAU RAILWAY PASSING BY",
        motion="pan_rl",
        trans="none",
    ),
    _p(
        "42_race_km42.jpg",
        3.9,
        caption="KM 42・只剩最後一百九十五公尺  |  KM 42  ·  FINISH IN SIGHT",
        motion="push_in",
        trans="fade",
        trans_dur=0.45,
    ),
    _p(
        "43_race_finish_arch.jpg",
        4.4,
        caption="小夏戴克・ZIEL / FINISH 榮耀終點拱門  |  FINISH LINE  ·  KLEINE SCHEIDEGG",
        motion="push_in",
        trans="none",
    ),
    _p(
        "44_race_finish_thumbsup.jpg",
        4.5,
        caption="完賽瞬間・在雪山下比出最驕傲的讚  |  FINISHER  ·  42.195 KM COMPLETE",
        motion="pull_out",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "45_race_finish_medal.jpg",
        4.8,
        caption="完賽榮耀・掛上屬於我們的少女峰獎牌  |  TEAM TAIWAN FINISHERS",
        motion="push_in",
        trans="fadeblack",
        trans_dur=0.70,
    ),
    # ═══════════════════════════════════════════════════════════════════════
    # Act IV — 琉森湖・蘇黎世・紀念威士忌與終章（09/14 – 09/16）
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "46_lucerne_lake.jpg",
        3.9,
        caption="琉森湖・賽後最愜意的湖畔散步時光  |  LAKE LUCERNE PROMENADE",
        motion="pan_lr",
        trans="fade",
        trans_dur=0.50,
    ),
    _p(
        "47_lucerne_chapel_bridge.jpg",
        4.0,
        caption="琉森・百年卡貝爾木橋前的溫柔微笑  |  CHAPEL BRIDGE  ·  LUCERNE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "48_zurich_grossmunster.jpg",
        3.9,
        caption="蘇黎世・雙塔大教堂前的陽光留影  |  GROSSMÜNSTER  ·  ZURICH",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "49_zurich_hb.jpg",
        3.8,
        caption="蘇黎世中央車站・帶著滿滿回憶踏上歸途  |  ZÜRICH HAUPTBAHNHOF",
        motion="push_in",
        trans="none",
    ),
    _p(
        "50_medal_whisky_finale.jpg",
        5.8,
        caption="2015 少女峰馬拉松・完賽獎牌與紀念佳釀  |  JUNGFRAU MARATHON 2015  ·  FINISHER",
        motion="push_in",
        trans="fadeblack",
        trans_dur=1.10,
    ),
]


PROJECT = ThemeProject(
    theme_id="jungfrau-marathon-2015",
    source_dir=PHOTO_STAGE_DIR,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="奔向歐洲之巔",
    title_badge="SWITZERLAND  ·  2015",
    title_accent_rgba=(218, 62, 56, 240),
    title_sub="JUNGFRAU MARATHON 42.195KM  |  SEP 2015",
    title_stats=[("DIST", "42.2 KM"), ("ELEV", "+1,829M"), ("YEAR", "2015")],
    outro_text="JUNGFRAU MARATHON 42.195KM  ·  SWITZERLAND 2015",
    bar_h=0,
    caption_bg_alpha=224,
    caption_font_scale=1.18,
    intro_dim_alpha=0.38,
    fade_in_sec=0.90,
    title_fade_out_start=4.00,
    title_fade_out_sec=0.95,
    outro_black_hold_sec=5.80,
    outro_dur_sec=4.20,
    outro_fade_in_sec=0.55,
    outro_fade_out_sec=1.50,
    fade_out_sec=2.20,
    color_grade=ALPINE_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.12,"
        "colorbalance=rs=0.008:gs=0.002:bs=0.004:rh=0.014:bh=0.002"
    ),
    editions={
        "short": EditionSpec(
            name="2015 瑞士少女峰馬拉松紀實（16:9 雙樂章精華版）",
            output_stem="jungfrau-marathon-2015",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_CH1, BGM_CH2],
            bgm_mode="chain",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=1.40,
            bgm_fade_out_sec=6.00,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2015 瑞士少女峰馬拉松 42.195km 紀實｜Jungfrau Marathon & Swiss Alps Documentary (4K)",
                description=(
                    "【正體中文】\n"
                    "記錄 2015 年 9 月 4 日至 16 日，橫跨貝林佐納三城堡、策馬特馬特洪峰（含 4K 縮時）、洛特峰、伯恩天文鐘樓整點報時、"
                    "少女峰歐洲之巔與格林德瓦菲斯特懸崖步道，並完整呈現 9 月 12 日「2015 少女峰馬拉松 42.195km / +1,829m」"
                    "正賽熱血歷程、現場阿爾卑斯長號演奏原音與完賽榮耀，最後漫步琉森湖與蘇黎世。\n"
                    "\n"
                    "---\n"
                    "\n"
                    "【English】\n"
                    "A 4K 60fps travel and race documentary capturing our 2015 journey across Switzerland (Sep 4–16, 2015), "
                    "culminating in the iconic Jungfrau Marathon (42.195 km, +1,829 m elevation gain).\n"
                    "From Bellinzona's medieval castles, Zermatt & the Matterhorn (featuring a 4K timelapse, Rothorn, Riffelsee reflection, "
                    "alpenglow dawn, and star trails), Bern's Zytglogge clock tower (live chime audio), Jungfraujoch (Top of Europe), "
                    "and Grindelwald First Cliff Walk — to race day starting with Team Taiwan in Interlaken, climbing past Lauterbrunnen, "
                    "live Swiss alphorn ensemble echoing beneath the glaciers, the official AlphaFoto course shot, and crossing the finish line "
                    "at Kleine Scheidegg, before unwinding in Lucerne and Zurich."
                ),
                tags=[
                    "少女峰馬拉松",
                    "Jungfrau Marathon",
                    "瑞士旅遊",
                    "Switzerland",
                    "馬特洪峰",
                    "Matterhorn",
                    "策馬特",
                    "Zermatt",
                    "阿爾卑斯長號",
                    "Alphorn",
                    "旅遊紀錄片",
                    "Travel Documentary",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2015少女峰馬拉松.jpg",
                recording_date="2015-09-12",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2015少女峰馬拉松.jpg",
            src_file=ph("11_matterhorn_alpenglow.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="JUNGFRAU MARATHON  ·  2015",
            main_title="奔向歐洲之巔",
            sub_title="2015 瑞士少女峰馬拉松・策馬特紀實",
            en_footer="42.195 KM  +1,829M  ·  SWITZERLAND 2015",
            accent_rgba=(232, 82, 72, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
