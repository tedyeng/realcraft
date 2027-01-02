#!/usr/bin/env python3
"""
主題專案檔：2011 蘭嶼放空打工換宿十八日紀實 (projects/lanyu_working_holiday_2011.py)

自動偵測為「靜態照片主導紀錄片」，套用 ReelCraft 雙層人物零裁切自適應運鏡引擎：
  - 素材盤點：18 天（09/20–10/07）共 1,429 張照片（Nikon DSLR 3:2 ＋ Lumix 4:3/直式）
    ＋ 2 支 1080i 59.94fps .MTS 實拍影片（自動啟用 bwdif 去交錯）
    ＋ 8 支蘭嶼夕陽縮時影片（~/Videos/Timelapse/2011，精選 4 段融入開場、轉場與片尾）。
  - 人物零裁切鐵律：全片人物照片啟用 `person_safe=True`，直式人像與緊湊 4:3 人物照自動／顯式
    採用 Tier 2 Living Floating Card 或 Narrative Diptych（原圖 100% 完整無裁切）。
  - 雙樂章全新未使用配樂（跨全 repo 所有本機與遠端 git ref 排重 0 次命中，經 Gemini 無提示盲測
    零人聲、零口哨、零浮水印，雙曲皆評分 9/10）：
      - Ch1（~89.0s，自然尾音 91.0s）：`fun-guitar-and-ukulele-full_fk4ltN4O.mp3`
      - Ch2（~126.4s，自然尾音 130.0s）：`live-the-moment_z1XWyUBO.mp3`
  - 可重現性：若 `tmp/selected_photos_lanyu_working_holiday_2011/` 被清空，載入時依
    `projects/lanyu_working_holiday_2011_photos.json` 自動從唯讀原始碟循序補複製。

執行方式：
  .venv/bin/python projects/lanyu_working_holiday_2011.py --preflight
  .venv/bin/python projects/lanyu_working_holiday_2011.py --edition short --preview --sync-doc --review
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
        str(Path.home() / "Videos" / "Life" / "2011" / "蘭嶼放空之旅"),
    )
)
PHOTO_SOURCE_ROOT = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2011" / "蘭嶼放空之旅"),
    )
)
TIMELAPSE_ROOT = Path(
    os.environ.get(
        "TIMELAPSE_SOURCE_DIR",
        str(Path.home() / "Videos" / "Timelapse" / "2011"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_lanyu_working_holiday_2011"
STAB_TL_DIR = REPO_ROOT / "tmp" / "stabilized_timelapses_lanyu_working_holiday_2011"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "lanyu_working_holiday_2011_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def ensure_staged_photos() -> None:
    """若本機暫存精選照缺檔，依清單 JSON 循序從唯讀原始碟補複製。"""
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


def tl_stab(stab_name: str, orig_name: str) -> str:
    """優先使用本機 OpenCV 靜止 ROI 鎖定＋去閃爍後之縮時中繼檔，若缺檔則回退原始檔。"""
    p = STAB_TL_DIR / stab_name
    return str(p) if p.is_file() else tl(orig_name)


# 蘭嶼暖海清透色調：統一 Nikon DSLR 與 Panasonic Lumix 之海藍層次與陽光膚色
ISLAND_GRADE = (
    "eq=contrast=1.04:saturation=1.06,"
    "colorbalance=rs=0.008:gs=0.003:bs=0.004:rh=0.012:bh=-0.004"
)
# 照片微調（保留膚色與藍天自然層次）
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.05"
# 夕陽縮時微提反差與暖金餘暉
TL_GRADE = "eq=contrast=1.08:brightness=0.01:saturation=1.09"
# 老式 1080i .MTS 對齊 DSLR 反差
MTS_GRADE = (
    "eq=contrast=1.07:brightness=0.00:saturation=1.07,"
    "colorbalance=rs=0.008:gs=0.002:bs=-0.004:rh=0.010:bh=-0.004"
)

# 統一從容線性緩動預設（避免過度加速帶來頭暈感）
CALM_EASE = "linear"
CALM_AMT = 0.038

# 雙樂章全新未使用純器樂配樂（~/Music/Instrumental Music）
BGM_CH1 = "fun-guitar-and-ukulele-full_fk4ltN4O.mp3"   # 91.4s, 自然尾音 91.0s
BGM_CH2 = "live-the-moment_z1XWyUBO.mp3"                # 133.5s, 自然尾音 130.0s

# ==============================================================================
# Edition "short"：2011 蘭嶼打工換宿十八日紀錄片（目標 ~215s / 03:35，雙樂章）
#   Ch1: ~89.0s (<= 91.0s) | Ch2: ~126.4s (<= 130.0s)
# ==============================================================================
SHORT_CLIPS = [
    # ===== OPENING HERO（00:00–00:05.2）：防波堤耶穌光夕陽縮時（虛擬腳架鎖定＋去閃爍＋微推進）=====
    clip(
        tl_stab("01_opening_0930_stable.mov", "09-30_蘭嶼放空之旅_TimelapseSunset15fps.mov"),
        1.0, 5.2, hdr=False, trans="none", speed=2.5, zoom=True, mute=True, exposure=TL_GRADE,
    ),

    # ===== ACT I（啟程入島・蔚藍初見）：09/20–09/23 =====
    clip(
        ph("01_taitung_station.jpg"), 0.0, 3.8, trans="fadeblack", trans_dur=0.45,
        diptych_mate=ph("02_bus_ticket.jpg"), card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("啟程前往蘭嶼  |  TAITUNG → LANYU", 3.0),
    ),
    clip(
        ph("04_daily_air_lanyu.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("07_old_man_rock.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("08_qingqing_trail.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
    ),
    clip(
        ph("09_day1_gazebo_scooter.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("11_snorkel_prep.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
        caption=("浮潛與跳港  |  SNORKELING & CLIFF JUMP", 2.5),
    ),
    clip(
        ph("13_clownfish_anemone.jpg"), 0.0, 2.8, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("14_harbor_backflip.jpg"), 0.0, 3.6, trans="none",
        diptych_mate=ph("15_harbor_splash.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
    ),
    # 實拍影片：蘭嶼山羊攀牆（1080i .MTS 自動 bwdif 去交錯）
    clip(
        "00002.MTS", 2.0, 5.0, hdr=False, trans="none",
        deinterlace="auto", ambient=0.35, mute=False, exposure=MTS_GRADE,
    ),
    clip(
        ph("17_yeyou_sign_scooter.jpg"), 0.0, 2.6, trans="none",
        person_safe=True, motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("19_warship_rock.jpg"), 0.0, 2.8, trans="none",
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("23_tianchi_lake.jpg"), 0.0, 2.8, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("26_lighthouse_cloudy.jpg"), 0.0, 2.8, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("27_portrait_coast_overlook.jpg"), 0.0, 3.6, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("28_muddy_pants.jpg"), 0.0, 2.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),

    # ===== ACT II（島嶼日常・山海漫遊）：09/24–09/28 =====
    clip(
        ph("29_weather_station_coast.jpg"), 0.0, 3.2, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("島嶼日常  |  ISLAND LIFE", 2.6),
    ),
    clip(
        ph("30_pig_and_piglets.jpg"), 0.0, 2.8, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("32_bear_pebble_beach.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("34_bear_schoolyard.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("35_ipod_mantou_rock.jpg"), 0.0, 3.0, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("38_school_cat_tao_corridor.jpg"), 0.0, 3.2, trans="none",
        diptych_mate=ph("39_tao_boat_school_wall.jpg"), card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("40_turquoise_coast_aerial.jpg"), 0.0, 3.4, trans="none",
        motion="pan_rl", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("42_yeyin_underground_houses.jpg"), 0.0, 3.0, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    # 縮時轉場：開元港燈塔夕陽（虛擬腳架鎖定＋強化去閃爍 size=7）
    clip(
        tl_stab("23_lighthouse_0926_stable.mov", "09-26_蘭嶼放空之旅_TimelapseSunset15fps.mov"),
        1.0, 4.8, hdr=False, trans="none", speed=2.5, mute=True, exposure=TL_GRADE,
    ),
    clip(
        ph("49_goat_pinnacle_vert.jpg"), 0.0, 3.0, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("50_goat_king_silhouette.jpg"), 0.0, 2.8, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("53_smelling_flying_fish.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("55_portrait_with_dog.jpg"), 0.0, 3.4, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),

    # ===== CHAPTER 2 / ACT III（打工換宿・汗水與溫度）：09/29–10/04 =====
    clip(
        ph("57_sweaty_rebar_portrait.jpg"), 0.0, 4.0, trans="fadeblack", trans_dur=0.50,
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("打工換宿的日常  |  WORKING HOLIDAY", 3.0),
    ),
    clip(
        ph("58_tao_bead_bracelet.jpg"), 0.0, 2.6, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("60_golden_sun_rays.jpg"), 0.0, 3.0, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("61_exploding_wave.jpg"), 0.0, 2.8, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("63_seaside_grass_cutting.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("64_red_steel_beams.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("65_excavator_clearing.jpg"), card_theme="warm_slate",
        person_safe=True, exposure=PHOTO_GRADE,
    ),
    # 實拍影片：揮汗切鋼筋火花四濺（1080i .MTS 自動 bwdif 去交錯，保留適中真實現場聲）
    clip(
        "00000.MTS", 20.0, 5.0, hdr=False, trans="none",
        deinterlace="auto", ambient=0.45, mute=False, exposure=MTS_GRADE,
    ),
    clip(
        ph("66_rebar_cutting_sparks.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("68_fiery_sunset_rays.jpg"), 0.0, 3.2, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("70_airport_standby.jpg"), 0.0, 2.6, trans="none",
        motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("71_selfie_tao_girl.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("島上的人情溫度  |  LOCAL FRIENDS", 2.8),
    ),
    clip(
        ph("72_girl_sketching.jpg"), 0.0, 3.6, trans="none",
        diptych_mate=ph("73_kid_peace_sign.jpg"), card_theme="warm_slate",
        person_safe=True, exposure=PHOTO_GRADE,
    ),
    clip(
        ph("77_rainy_black_dog.jpg"), 0.0, 2.6, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("78_rainy_chickens.jpg"), 0.0, 3.4, trans="none",
        diptych_mate=ph("80_ocean_cup_noodles.jpg"), card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    # 縮時轉場：芋頭田夕陽倒影（虛擬腳架鎖定＋去閃爍）
    clip(
        tl_stab("42_taro_1003_stable.mov", "10-03_蘭嶼放空之旅_TimelapseSunset15fps.mov"),
        1.0, 4.8, hdr=False, trans="none", speed=4.0, mute=True, exposure=TL_GRADE,
    ),
    clip(
        ph("83_portrait_taro_camera.jpg"), 0.0, 3.2, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("85_cargo_ship_arrival.jpg"), 0.0, 2.8, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
        caption=("貨輪補給日  |  SUPPLY SHIP", 2.4),
    ),
    clip(
        ph("86_dog_on_truck_roof.jpg"), 0.0, 2.6, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("87_unloading_scooters.jpg"), 0.0, 3.6, trans="none",
        diptych_mate=ph("88_crane_white_suv.jpg"), card_theme="alpine_slate",
        person_safe=True, exposure=PHOTO_GRADE,
    ),
    clip(
        ph("90_mixing_cement.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("97_night_floodlight_work.jpg"), 0.0, 2.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
    ),

    # ===== ACT IV（晴空環島・珍重再見）：10/05–10/07 =====
    clip(
        ph("92_love_iratay_wall.jpg"), 0.0, 3.2, trans="fadeblack", trans_dur=0.45,
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("晴空環島  |  SUNNY ISLAND", 2.6),
    ),
    clip(
        ph("93_tao_mosaic_road.jpg"), 0.0, 2.8, trans="none",
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("94_lighthouse_sunny.jpg"), 0.0, 3.0, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("95_mantou_turquoise_beach.jpg"), 0.0, 3.4, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("96_coral_cove_sunny.jpg"), 0.0, 2.8, trans="none",
        motion="pan_rl", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("98_bear_tianchi.jpg"), 0.0, 3.0, trans="none",
        person_safe=True, motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("99_twin_lions_sunny.jpg"), 0.0, 2.8, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("100_white_cross_sunny.jpg"), 0.0, 3.0, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("102_two_kittens_sunny.jpg"), 0.0, 2.6, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("103_weather_station_panorama.jpg"), 0.0, 3.4, trans="none",
        motion="pan_lr", motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("105_lovers_cave_arch.jpg"), 0.0, 3.0, trans="none",
        motion="floating_card", card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("106_painted_gazebo.jpg"), 0.0, 3.2, trans="none",
        motion="push_in", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("107_golden_tidepools.jpg"), 0.0, 3.0, trans="none",
        motion="pull_out", motion_ease=CALM_EASE, motion_amount=0.036,
        exposure=PHOTO_GRADE,
    ),
    # 縮時轉場：青青草原夕陽（去閃爍）
    clip(
        tl_stab("62_grassland_1006_stable.mov", "10-06_蘭嶼放空之旅_TimelapseSunset15fps.mov"),
        1.0, 4.8, hdr=False, trans="none", speed=3.0, mute=True, exposure=TL_GRADE,
    ),
    clip(
        ph("108_ferry_farewell_portrait.jpg"), 0.0, 3.8, trans="none",
        person_safe=True, motion="floating_card", card_theme="warm_slate",
        exposure=PHOTO_GRADE,
        caption=("珍重再見・蘭嶼  |  FAREWELL LANYU", 3.0),
    ),
    clip(
        ph("109_ferry_ticket.jpg"), 0.0, 3.6, trans="none",
        diptych_mate=ph("110_ferry_flag_departure.jpg"), card_theme="alpine_slate",
        exposure=PHOTO_GRADE,
    ),
    # 片尾終章：防波堤火燒雲與弦月暮藍縮時（ECC 岩石剪影鎖定＋去閃爍＋自然尾音收束）
    clip(
        tl_stab("65_finale_0930_stable.mov", "09-30_蘭嶼放空之旅_TimelapseSunset15fps.mov"),
        1.0, 6.2, hdr=False, trans="fadeblack", trans_dur=0.55,
        speed=2.5, mute=True, exposure=TL_GRADE,
    ),
]

PROJECT = ThemeProject(
    theme_id="lanyu_working_holiday_2011",
    source_dir=DEFAULT_VIDEO_DIR,
    music_dir=Path.home() / "Music" / "Instrumental Music",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="蘭嶼・放空打工換宿",
    title_badge="ORCHID ISLAND  ·  TAIWAN",
    title_accent_rgba=(24, 138, 178, 240),
    title_sub="LANYU WORKING HOLIDAY  |  SEP-OCT 2011",
    title_stats=[("DURATION", "18 DAYS"), ("ISLAND", "LANYU"), ("YEAR", "2011")],
    outro_text="LANYU WORKING HOLIDAY  ·  TAIWAN 2011",
    bar_h=0,
    caption_bg_alpha=232,
    caption_font_scale=1.08,
    intro_dim_alpha=0.42,
    fade_in_sec=0.90,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    outro_black_hold_sec=4.00,
    outro_dur_sec=3.00,
    outro_fade_in_sec=0.45,
    outro_fade_out_sec=1.20,
    fade_out_sec=1.80,
    color_grade=ISLAND_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.10,"
        "colorbalance=rs=0.008:gs=0.003:bs=0.004:rh=0.014:bh=-0.004"
    ),
    editions={
        "short": EditionSpec(
            name="2011 蘭嶼放空打工換宿十八日紀實（16:9 Preview / 4K 紀錄片）",
            output_stem="lanyu-working-holiday-2011",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_CH1, BGM_CH2],
            bgm_mode="chain",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.22",
            audio_ramp_sec=1.00,
            bgm_fade_out_sec=4.20,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2011 蘭嶼放空打工換宿 18日紀實｜Lanyu (Orchid Island) Working Holiday Documentary (4K)",
                description=(
                    "【正體中文】\n"
                    "依真實時間軸記錄 2011 年 9 月 20 日至 10 月 7 日，我在蘭嶼 18 天的放空打工換宿生活。\n"
                    "從 1,429 張照片中精選關鍵畫面（全片啟用人物零裁切雙層自適應運鏡、懸浮畫框與雙拼 diptych），"
                    "結合 2 支 1080i .MTS 實拍影片（自動 bwdif 去交錯）與 4 段經虛擬腳架鎖定與去閃爍處理的蘭嶼夕陽縮時，搭配雙樂章全新純器樂配樂。\n"
                    "旅程涵蓋台東啟程與德安航空小飛機抵島、浮潛小丑魚與跳港空翻、實拍山羊攀牆、氣象站與野銀地下屋、"
                    "海邊割草與揮汗切鋼筋火花四濺、紅丹漆鋼樑與拌水泥／挑燈夜戰、開元港貨輪吊車補給、"
                    "與在地達悟小朋友的溫馨互動、「藍・蘭小熊」吉祥物足跡、晴空環島與搭船告別。\n"
                    "\n"
                    "---\n"
                    "\n"
                    "【English】\n"
                    "A 4K chronological documentary capturing my 18-day working holiday on Lanyu (Orchid Island), Taiwan, from September 20 to October 7, 2011.\n"
                    "Curated from 1,429 photographs—with zero unintentional person-cropping via adaptive motion, floating frames, and diptychs—"
                    "blended with two deinterlaced 1080i .MTS live clips (climbing island goats and spark-flying rebar cutting), "
                    "stabilized and deflickered sunset timelapses, and a fresh two-chapter instrumental acoustic score.\n"
                    "Highlights include the Daily Air flight arrival, snorkeling and harbor cliff jumping, mowing grass by the sea, "
                    "painting steel beams, mixing cement and working under night floodlights, watching the supply ship crane unload scooters and an SUV at Kaiyuan Port, "
                    "warm moments with local Tao children, our blue teddy bear mascot's adventures, a sunny island loop, and our ferry farewell."
                ),
                tags=[
                    "蘭嶼",
                    "打工換宿",
                    "Lanyu",
                    "Orchid Island",
                    "Taiwan",
                    "Working Holiday",
                    "旅遊紀錄片",
                    "Travel Documentary",
                    "縮時攝影",
                    "Timelapse",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2011蘭嶼打工換宿.jpg",
                recording_date="2011-09-20",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2011蘭嶼打工換宿.jpg",
            src_file=ph("95_mantou_turquoise_beach.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="ORCHID ISLAND  ·  18 DAYS",
            main_title="蘭嶼放空日記",
            sub_title="2011 打工換宿十八日紀實",
            en_footer="LANYU WORKING HOLIDAY  ·  SEP-OCT 2011",
            accent_rgba=(248, 206, 98, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
