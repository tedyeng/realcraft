#!/usr/bin/env python3
"""
主題專案檔：2014 台東 I See U・熱氣球求婚紀錄片 (projects/taitung_proposal_2014.py)

敘事架構（非線性情緒鋪陳，將求婚現場作為全片高潮）：
  - 序幕｜破曉斜射光（鹿野高台藍調微光與相機取景）
  - 第一幕｜初鹿牧場與縱谷草坡（大樹、乳牛、盪鞦韆、草坡嬉戲與好友合影）
  - 第二幕｜BIG Ö 窯烤披薩與鐵花村（聚餐乾杯、手工披薩、彩繪小熱氣球）
  - 第三幕｜台東海濱公園・太平洋藍（海岸風車、相框地標、海邊合照與趣味錯位）
  - 高潮｜鹿野高台・熱氣球升空與求婚驚喜（日出星芒、熱氣球齊飛、朋友偷舉 Marry Me 布條
          ＋ 3 段精選實拍影片 `CM5C7438.MOV`，段間以不同景別照片過場，杜絕同檔跳剪）
  - 終章｜太平洋星空誓約（22:41 銀河橫跨海岸大橋，溫柔收束於自然尾音）

人物零裁切鐵律：
  - 所有含人物之照片皆設定 `person_safe=True`；
  - 直式人像照（`P3480862.jpg`）顯式採用 `motion="floating_card"` 完整呈現原圖。

全新未使用配樂：
  - `~/Music/Instrumental Music/happy-celebration-music_G11s9ENd.mp3`
    （197.2s，自然尾音 196.0s，BPM≈79，mean_db=-13.9dB，後半起伏 +0.1dB，sub_bass=0.127；
     已確認在所有本機與遠端 git 分支皆為 0 次使用。）

執行方式：
  .venv/bin/python projects/taitung_proposal_2014.py --preflight
  .venv/bin/python projects/taitung_proposal_2014.py --edition short --preview --sync-doc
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
        str(Path.home() / "Videos" / "Life" / "2014" / "台東 I See U"),
    )
)
PHOTO_SOURCE_ROOT = Path(
    os.environ.get(
        "PHOTO_SOURCE_DIR",
        str(Path.home() / "Photos" / "2014" / "台東 I See U" / "06-21" / "jpeg"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_taitung_proposal_2014"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "taitung_proposal_2014_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))


def ensure_staged_photos() -> None:
    """若本機暫存精選照缺檔，依清單 JSON 循序從唯讀原始碟補複製。"""
    if not PHOTO_MANIFEST_PATH.is_file():
        return
    manifest = json.loads(PHOTO_MANIFEST_PATH.read_text(encoding="utf-8"))
    PHOTO_STAGE_DIR.mkdir(parents=True, exist_ok=True)
    for name in manifest.get("photos", []):
        dst = PHOTO_STAGE_DIR / name
        if dst.is_file() and dst.stat().st_size > 0:
            continue
        src = PHOTO_SOURCE_ROOT / name
        if src.is_file():
            shutil.copy2(src, dst)


ensure_staged_photos()


def ph(name: str) -> str:
    return str(PHOTO_STAGE_DIR / name)


def vid(name: str = "CM5C7438.MOV") -> str:
    return str(DEFAULT_VIDEO_DIR / name)


# 台東晴空暖陽電影色調：溫潤膚色、清澈太平洋藍與微暖日出層次
WARM_GRADE = (
    "eq=contrast=1.04:saturation=1.06,"
    "colorbalance=rs=0.010:gs=0.004:bs=-0.002:rh=0.014:bh=-0.005"
)
PHOTO_GRADE = "eq=contrast=1.03:brightness=0.00:saturation=1.05"
VIDEO_GRADE = (
    "eq=contrast=1.05:brightness=0.00:saturation=1.07,"
    "colorbalance=rs=0.010:gs=0.003:bs=-0.004:rh=0.012:bh=-0.004"
)
NIGHT_GRADE = "eq=contrast=1.06:brightness=0.01:saturation=1.08"

# 統一從容緩動預設（100% -> 103% 極緩慢 Ken Burns 微動態呼吸感）
CALM_EASE = "linear"
CALM_AMT = 0.032

# 雙樂章全新未使用純器樂配樂（~/Music/Instrumental Music）
# - Ch1（由 clapping-ukulele-full_MyMztVV_.mp3 無縫延長至 106.0s，crossfade 3.0s 精準踩在 01:43 鹿野日出進場）
# - Ch2（happy-uplifting-piano_M1_JABS_.mp3，127.1s，溫暖抒情鋼琴漸強後，於銀河進場後緩慢淡出收尾）
BGM_CH1 = str(REPO_ROOT / "tmp" / "taitung_proposal_2014" / "ch1_ukulele_106s.wav")
BGM_CH2 = "happy-uplifting-piano_M1_JABS_.mp3"

# ==============================================================================
# Edition "short"：2014 台東 I See U・熱氣球求婚紀錄片（目標 ~176s / 02:56）
# ==============================================================================
SHORT_CLIPS = [
    # --- 序幕：破曉斜射光（標題卡停留 0.9s–4.5s）---
    clip(
        ph("P3480533.jpg"), 0.0, 5.2, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
    ),
    clip(
        ph("P3480538.jpg"), 0.0, 3.8, hdr=False,
        trans="fade", trans_dur=0.55, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("鹿野高台・破曉時分  |  DAWN OVER LUYE HIGHLAND", 3.45),
    ),

    # --- 第一幕：初鹿牧場與縱谷草坡 ---
    clip(
        ph("P3480858.jpg"), 0.0, 4.0, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("初鹿牧場・晴空下的大樹  |  CHULU RANCH · SUNNY HILL", 3.70),
    ),
    clip(
        ph("P3480878.jpg"), 0.0, 3.4, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("初鹿牧場・悠閒的乳牛  |  CHULU RANCH · DAIRY COWS", 3.15),
    ),
    # 直式人像照：顯式 floating_card 零裁切＋微動態呼吸感
    clip(
        ph("P3480862.jpg"), 0.0, 4.2, hdr=False,
        trans="none", motion="floating_card", person_safe=True,
        motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("初鹿牧場・微風與盪鞦韆  |  SWING IN THE SUMMER BREEZE", 3.90),
    ),
    clip(
        ph("P3480990.jpg"), 0.0, 3.6, hdr=False,
        trans="fade", trans_dur=0.45, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("縱谷草坡・通往藍天的牧草路  |  GREEN MEADOW TRAIL", 3.25),
    ),
    clip(
        ph("P3490002.jpg"), 0.0, 4.0, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("草坡上的笑聲・最棒的旅伴  |  LAUGHTER WITH FRIENDS", 3.70),
    ),
    clip(
        ph("P3490008.jpg"), 0.0, 4.2, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("花東縱谷・並肩坐著就很幸福  |  SIDE BY SIDE IN THE VALLEY", 3.90),
    ),
    clip(
        ph("P3490017.jpg"), 0.0, 4.0, hdr=False,
        trans="fade", trans_dur=0.45, person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("盛夏草地・枕著妳的午後  |  LAZY AFTERNOON ON THE GRASS", 3.65),
    ),
    clip(
        ph("P3490024.jpg"), 0.0, 3.8, hdr=False,
        trans="fade", trans_dur=0.40, person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("陽光太刺眼・用草帽藏住笑容  |  HIDING UNDER THE STRAW HAT", 3.45),
    ),
    clip(
        ph("P3490081.jpg"), 0.0, 3.5, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("初鹿牧場・噴水廣場  |  CHULU RANCH FOUNTAIN", 3.25),
    ),
    clip(
        ph("P3490091.jpg"), 0.0, 3.4, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("可愛的垂耳山羊  |  CURIOUS GOATS IN THE SUN", 3.15),
    ),
    clip(
        ph("P3490113.jpg"), 0.0, 3.4, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("初鹿牧場・經典草屋地標  |  CHULU RANCH, TAITUNG", 3.15),
    ),

    # --- 第二幕：BIG Ö 窯烤披薩與鐵花村 ---
    clip(
        ph("P3490117.jpg"), 0.0, 4.0, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("BIG Ö 窯烤披薩・舉杯慶祝  |  CHEERS TO TAITUNG", 3.70),
    ),
    clip(
        ph("P3490139.jpg"), 0.0, 3.5, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("手工現揉麵皮・香氣四溢  |  HAND-STRETCHED PIZZA DOUGH", 3.25),
    ),
    clip(
        ph("P3490162.jpg"), 0.0, 3.4, hdr=False,
        trans="fade", trans_dur=0.40, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("金黃酥脆的柴燒披薩  |  WOOD-FIRED PIZZA", 3.10),
    ),
    clip(
        ph("P3490212.jpg"), 0.0, 3.5, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("鐵花村旁・灑進窗格的陽光  |  SUNLIGHT THROUGH THE WINDOW", 3.25),
    ),
    clip(
        ph("P3490248.jpg"), 0.0, 3.4, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("TAITUNG · BIG Ö 招牌一隅  |  LOCAL FAVORITE SPOT", 3.15),
    ),
    clip(
        ph("P3490251.jpg"), 0.0, 3.6, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("鐵花村・樹影下的彩繪熱氣球  |  TIEHUA VILLAGE LANTERNS", 3.35),
    ),
    clip(
        ph("P3490257.jpg"), 0.0, 4.0, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("彩繪小熱氣球下・妳的笑容  |  SMILES BENEATH THE BALLOONS", 3.70),
    ),
    clip(
        ph("P3490249.jpg"), 0.0, 3.6, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("同行好友・記錄每一刻風景  |  CAPTURING EVERY MOMENT", 3.35),
    ),

    # --- 第三幕：台東海濱公園・太平洋藍 ---
    clip(
        ph("P3490279.jpg"), 0.0, 4.0, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("台東海濱公園・望向湛藍太平洋  |  OVERLOOKING THE PACIFIC", 3.70),
    ),
    clip(
        ph("P3490289.jpg"), 0.0, 3.6, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("海岸風車與無邊藍海  |  COASTAL WINDMILL & OCEAN", 3.35),
    ),
    clip(
        ph("P3490299.jpg"), 0.0, 4.5, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("海風輕拂・妳靠在我肩上  |  JUST YOU, ME & THE SEA", 4.20),
    ),
    clip(
        ph("P3490322.jpg"), 0.0, 3.8, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("紅色大相框・框住整片海天  |  FRAMED BY THE PACIFIC SKY", 3.50),
    ),
    clip(
        ph("P3490338.jpg"), 0.0, 3.6, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("國際地標・向海而生的圓頂  |  PAPOSOGAN SEASIDE LANDMARK", 3.35),
    ),
    clip(
        ph("P3490340.jpg"), 0.0, 3.4, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("海邊小劇場・一口吃掉地球  |  PLAYFUL SEASIDE MOMENT", 3.15),
    ),
    clip(
        ph("P3490345.jpg"), 0.0, 3.4, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("換我來一口・默契滿分  |  MATCHING SILLY POSES", 3.15),
    ),

    # --- 高潮：鹿野高台・熱氣球升空與求婚驚喜 ---
    clip(
        ph("P3480560.jpg"), 0.0, 4.4, hdr=False,
        trans="fadeblack", trans_dur=0.60, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("鹿野高台・日出星芒灑滿縱谷  |  GOLDEN SUNRISE IN LUYE", 3.90),
    ),
    clip(
        ph("P3480574.jpg"), 0.0, 3.8, hdr=False,
        trans="fade", trans_dur=0.45, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("熱氣球緩緩充氣・期待升空  |  BALLOONS WAKING UP AT DAWN", 3.45),
    ),
    clip(
        ph("P3480599.jpg"), 0.0, 4.2, hdr=False,
        trans="fade", trans_dur=0.45, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("色彩繽紛的熱氣球齊飛  |  HOT AIR BALLOONS LIFTING OFF", 3.85),
    ),
    clip(
        ph("P3480653.jpg"), 0.0, 3.6, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("湛藍天空裡最耀眼的彩虹  |  RAINBOW AGAINST THE BLUE SKY", 3.35),
    ),
    clip(
        ph("P3480678.jpg"), 0.0, 4.0, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("熱氣球嘉年華・好友同樂  |  FRIENDS AT THE FESTIVAL", 3.70),
    ),
    clip(
        ph("P3480824.jpg"), 0.0, 4.0, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("魚眼鏡頭下的晴空與熱氣球  |  FISHEYE SKY FULL OF DREAMS", 3.70),
    ),
    # 驚喜前奏：朋友在背後偷偷展開 Marry Me! 布條（拉長停留加強情緒）
    clip(
        ph("P3480769.jpg"), 0.0, 6.0, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=0.032,
        exposure=PHOTO_GRADE,
        caption=("驚喜悄悄展開・她還沒發現  |  THE SECRET BANNER UNFOLDS", 5.70),
    ),
    # 實拍高潮 1：單膝下跪求婚＋Marry Me! 布條＋熱氣球（配樂閃避約 -13dB，讓現場笑聲與互動成為主角）
    clip(
        vid("CM5C7438.MOV"), 90.0, 7.0, hdr=False,
        trans="none", ambient=1.05, duck_bgm=0.22,
        exposure=VIDEO_GRADE,
        caption=("鹿野高台・單膝下跪的這一刻  |  WILL YOU MARRY ME?", 6.65),
    ),
    # 過場照片（防同檔跳剪）：廣角熱氣球晴空
    clip(
        ph("P3480812.jpg"), 0.0, 3.6, hdr=False,
        trans="none", zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("熱氣球與整片藍天為我們見證  |  BALLOONS AS OUR WITNESS", 3.35),
    ),
    # 實拍高潮 2：甜蜜一吻與燦爛笑容（於 115.5s 前切出，避開 116s 攝影師入鏡）
    clip(
        vid("CM5C7438.MOV"), 108.0, 7.5, hdr=False,
        trans="none", ambient=1.05, duck_bgm=0.22,
        exposure=VIDEO_GRADE,
        caption=("幸福的親吻與笑容  |  A SWEET KISS & YES", 7.15),
    ),
    # 過場照片（防同檔跳剪）：蜜蜂熱氣球前好友合影
    clip(
        ph("P3480791.jpg"), 0.0, 3.8, hdr=False,
        trans="none", person_safe=True, zoom=True, motion_ease=CALM_EASE, motion_amount=CALM_AMT,
        exposure=PHOTO_GRADE,
        caption=("謝謝最棒的神隊友們  |  THANK YOU, AMAZING FRIENDS", 3.50),
    ),
    # 實拍高潮 3：並肩高舉 Marry Me! 布條合影（於 168.5s「OK，好」後的 -26.9dB 靜音谷底俐落切斷，避免殘留對話）
    clip(
        vid("CM5C7438.MOV"), 164.0, 4.5, hdr=False,
        trans="none", ambient=0.95, duck_bgm=0.24,
        exposure=VIDEO_GRADE,
        caption=("台東 I See U・我們要結婚了  |  SHE SAID YES · 2014.06.21", 4.15),
    ),

    # --- 終章：三仙台銀河誓約（無黑畫面空檔，直接平滑溶入銀河星空）---
    clip(
        ph("R0141479.jpg"), 0.0, 8.2, hdr=False,
        trans="fade", trans_dur=0.80, zoom=True, motion_ease=CALM_EASE, motion_amount=0.030,
        exposure=NIGHT_GRADE,
        caption=("三仙台・銀河見證這份約定  |  SANXIANTAI MILKY WAY", 7.20),
    ),
]

PROJECT = ThemeProject(
    theme_id="taitung_proposal_2014",
    source_dir=DEFAULT_VIDEO_DIR,
    music_dir=Path.home() / "Music" / "Instrumental Music",
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="classic_center",
    title_main="台東・I See U",
    title_badge="TAITUNG PROPOSAL  ·  2014.06.21",
    title_accent_rgba=(244, 186, 120, 240),
    title_sub="SHE SAID YES  |  LUYE HIGHLAND & PACIFIC COAST",
    outro_text="2014.06.21  ·  TAITUNG I SEE U  ·  FOREVER BEGINS",
    bar_h=0,
    caption_bg_alpha=245,
    caption_font_scale=1.32,
    intro_dim_alpha=0.40,
    fade_in_sec=0.90,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    outro_black_hold_sec=4.00,
    outro_dur_sec=3.00,
    outro_fade_in_sec=0.45,
    outro_fade_out_sec=1.20,
    fade_out_sec=2.00,
    color_grade=WARM_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.08:saturation=1.10,"
        "colorbalance=rs=0.012:gs=0.004:bs=-0.004:rh=0.016:bh=-0.005"
    ),
    editions={
        "short": EditionSpec(
            name="2014 台東 I See U・熱氣球求婚紀錄片（16:9 Preview）",
            output_stem="taitung-proposal-2014",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_CH1, BGM_CH2],
            bgm_mode="chain",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.22",
            audio_ramp_sec=0.45,
            bgm_fade_out_sec=9.50,
            bgm_fade_out_curve="exp",
            youtube=YouTubePublishSpec(
                title="2014 台東 I See U｜鹿野高台熱氣球求婚紀錄片 Taitung Proposal Documentary",
                description=(
                    "【正體中文】\n"
                    "2014 年 6 月 21 日，在台東鹿野高台的熱氣球下，完成了我們人生中最重要的一場驚喜求婚。\n"
                    "從初鹿牧場的晴空草坡、BIG Ö 窯烤披薩與鐵花村彩繪熱氣球，到台東海濱公園的太平洋藍，"
                    "最後在鹿野高台的日出與熱氣球齊飛之中，好友們悄悄展開「Marry Me!」布條——"
                    "以銀河橫跨太平洋的夜空畫下最溫柔的句點。\n"
                ),
                tags=[
                    "台東",
                    "求婚",
                    "鹿野高台",
                    "熱氣球",
                    "Taitung",
                    "Proposal",
                    "Taiwan",
                    "旅遊紀錄片",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2014台東求婚.jpg",
                recording_date="2014-06-21",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2014台東求婚.jpg",
            src_file=vid("CM5C7438.MOV"),
            timestamp=168.0,
            hdr=False,
            badge="TAITUNG  ·  2014.06.21",
            main_title="台東・I See U",
            sub_title="鹿野高台熱氣球求婚記",
            en_footer="SHE SAID YES  ·  LUYE HIGHLAND",
            accent_rgba=(248, 206, 128, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
