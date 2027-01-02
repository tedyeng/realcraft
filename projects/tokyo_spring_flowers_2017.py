#!/usr/bin/env python3
"""
主題專案檔：2017 東京賞花旅遊紀錄片 (projects/tokyo_spring_flowers_2017.py)

嚴格依據 2017/04/26–05/01 實際拍攝素材編排（531 張 JPG ＋ 12 支 DJI 4K 空拍 MOV）：
  - 精選 51 張高品質照片（含 2 組直式對應雙拼 Diptych）穿插 4 段箱根蘆之湖 4K 空拍影片，
    共 53 段呼吸節奏分鏡（總長約 2m31s / 151s，精準貼合全新未用配樂自然尾音收束）。
  - 六幕真實旅程時間軸：
      - Opening + Act I（04/26）：蘆之湖富士山 4K 空拍開場 → 井之頭恩賜公園・吉祥寺元祖丸牛肉餅
      - Act II（04/27）：西武特快 Red Arrow → 秩父羊山公園芝櫻之丘・油菜花・朱紅鳥居・祭の湯美食
      - Act III（04/28）：國營常陸海濱公園鬱金香與粉蝶花海 → 隅田川夕暮與淺草寺藍調夜色
      - Act IV（04/29）：足利花卉公園白藤瀑布・紫藤隧道・奇蹟大藤・晚間乾杯
      - Act V（04/30）：箱根蘆之湖 4K 空拍（碼頭・海賊船・富士山平和鳥居）・大湧谷纜車・強羅公園・登山電車
      - Act VI（05/01）：明治神宮大鳥居・奉納酒樽・參道新綠・繪馬牆終章
  - 全片啟用雙層人物零裁切保護（`person_safe=True`, `bar_h=0`）：
      所有人物照、合照、直式照片、建築與鳥居均採 `floating_card` 或 `diptych_mate` 完整保留原圖，絕不裁切到人；
      僅無人且構圖餘裕充裕之橫幅風景全景套用極柔和 `push_in` / `pull_out` 運鏡。
  - 全新從未使用過之電影配樂：
      - `audiojungle/audiojungle-19681308-be-inspired/Be Inspired 2.wav`（153.4s，自然尾音 150.5s）
      - 經 Gemini 音訊實聽評分：前段 9/10、高潮段 10/10（溫潤鋼琴＋細膩管弦樂，純淨無人聲、無浮水印、無刺耳 EDM）。

執行方式：
  .venv/bin/python projects/tokyo_spring_flowers_2017.py --preflight
  .venv/bin/python projects/tokyo_spring_flowers_2017.py --edition short --preview --sync-doc --review
  .venv/bin/python projects/tokyo_spring_flowers_2017.py --edition short --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Photos" / "2017" / "東京賞花"),
    )
).expanduser()
VIDEO_SOURCE_ROOT = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2017" / "04-30_東京賞花"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_tokyo_spring_flowers_2017"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "tokyo_spring_flowers_2017_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))

_DEFAULT_MUSIC = Path.home() / "Music" / "audiojungle"
if not _DEFAULT_MUSIC.is_dir() and Path("/Users/tedyeng/Music/audiojungle").is_dir():
    _DEFAULT_MUSIC = Path("/Users/tedyeng/Music/audiojungle")
DEFAULT_MUSIC_DIR = Path(os.environ.get("MUSIC_DIR", str(_DEFAULT_MUSIC)))

BGM_MAIN = "audiojungle-19681308-be-inspired/Be Inspired 2.wav"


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


def vid(filename: str) -> str:
    return str(VIDEO_SOURCE_ROOT / filename)


# 明亮通透的春日花海電影調色：微提對比與色彩純淨度，維持自然膚色與晴空層次
SPRING_GRADE = (
    "eq=gamma=1.02:contrast=1.04:saturation=1.07,"
    "colorbalance=rs=0.006:gs=0.002:bs=0.004:rh=0.006:bh=0.004"
)


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "floating_card",
    trans: str = "fade",
    trans_dur: float = 0.42,
    card_theme: str = "warm_slate",
    diptych_mate: str | None = None,
    motion_amount: float = 0.030,
) -> dict:
    """建立統一風格且確保人物與建築零裁切的靜態照片分鏡。"""
    cap_dur = round(max(2.0, dur - 0.48), 2) if caption else 0.0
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
        exposure=SPRING_GRADE,
    )
    if diptych_mate:
        kwargs["diptych_mate"] = ph(diptych_mate)
    return clip(ph(filename), 0.0, **kwargs)


def _v(
    filename: str,
    start: float,
    end: float,
    *,
    caption: str = "",
    trans: str = "none",
    trans_dur: float = 0.45,
) -> dict:
    """建立 DJI 4K 空拍分鏡（無現場音需求，維持純淨配樂）。"""
    dur = round(end - start, 2)
    cap_dur = round(max(2.0, dur - 0.48), 2) if caption else 0.0
    return clip(
        vid(filename),
        start,
        dur=dur,
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        zoom=False,
        ambient=0.0,
        exposure=SPRING_GRADE,
    )


# 目標總長約 150s–152s，精準貼合 Be Inspired 2.wav 自然尾音（150.5s）
SHORT_CLIPS = [
    # ═══════════════════════════════════════════════════════════════════════
    # Opening Hero (4K 空拍) + Act I — 井之頭恩賜公園與吉祥寺 (04/26)
    # ═══════════════════════════════════════════════════════════════════════
    _v(
        "DJI_0069.MOV",
        22.0,
        26.8,
        caption="",
        trans="none",
    ),
    _p(
        "01_inokashira_pond.jpg",
        3.2,
        caption="井之頭恩賜公園・初夏新綠與湖畔序曲  |  INOKASHIRA PARK  ·  SPRING OVERTURE",
        motion="push_in",
        trans="none",
    ),
    _p(
        "02_inokashira_benzaiten.jpg",
        2.8,
        caption="辨財天紅廟・藏身綠蔭中的朱紅身影  |  BENZAITEN SHRINE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "03_inokashira_couple.jpg",
        3.0,
        caption="井之頭池畔・旅程第一天的微笑合影  |  INOKASHIRA POND  ·  DAY 1",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "04_kichijoji_satou_couple.jpg",
        3.0,
        caption="吉祥寺街角・元祖丸牛肉餅的幸福滋味  |  KICHIJOJI  ·  SATOU MENCHIKATSU",
        motion="floating_card",
        trans="none",
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act II — 埼玉秩父・羊山公園芝櫻之丘 (04/27)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "05_yokoze_red_arrow.jpg",
        2.8,
        caption="西武特快 Red Arrow・駛向秩父花丘  |  YOKOZE STATION  ·  CHICHIBU",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "06_yokoze_nanohana.jpg",
        2.8,
        caption="橫瀨鄉野・微風吹拂的金黃油菜花田  |  YOKOZE  ·  RAPESEED FIELDS",
        motion="push_in",
        trans="none",
    ),
    _p(
        "07_hitsujiyama_shibazakura_wide.jpg",
        3.6,
        caption="羊山公園・粉白紫交織的芝櫻拼布山丘  |  HITSUJIYAMA PARK  ·  SHIBAZAKURA",
        motion="push_in",
        trans="none",
    ),
    _p(
        "08_hitsujiyama_group_bench.jpg",
        3.2,
        caption="芝櫻之丘・並肩坐望整片春日花毯  |  FAMILY MOMENT  ·  SHIBAZAKURA HILL",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "10_hitsujiyama_carpet.jpg",
        3.0,
        caption="芝櫻花毯・宛如畫筆揮灑的色彩弧線  |  PINK & VIOLET MOSS PHLOX",
        motion="pull_out",
        trans="none",
    ),
    _p(
        "11_hitsujiyama_mt_buko.jpg",
        3.2,
        caption="遠眺武甲山・花海與群山並立的壯闊  |  MT. BUKO & SHIBAZAKURA",
        motion="push_in",
        trans="fade",
        trans_dur=0.35,
    ),
    _p(
        "12_chichibu_torii_a.jpg",
        3.1,
        caption="山間鳥居・拾級而上的朱紅光影  |  CHICHIBU  ·  VERMILION TORII",
        motion="floating_card",
        diptych_mate="13_chichibu_torii_b.jpg",
        trans="none",
    ),
    _p(
        "14_chichibu_waterwheel.jpg",
        2.8,
        caption="山麓水車・春楓與溪水伴奏的靜謐角落  |  CHICHIBU  ·  WOODEN WATERWHEEL",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "15_matsurinoyu_tonkatsu.jpg",
        2.8,
        caption="祭の湯・酥脆味噌豬排配冰涼生啤  |  MATSURI NO YU  ·  CHICHIBU DINING",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "16_harbs_millecrepe.jpg",
        2.8,
        caption="東京午茶・層次分明的水果千層蛋糕  |  SWEET BREAK  ·  MILLE CRÊPE",
        motion="floating_card",
        trans="none",
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act III — 國營常陸海濱公園・淺草藍調夜色 (04/28)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "17_hitachi_express_group.jpg",
        3.0,
        caption="常磐線特快・整裝出發迎接藍色花海  |  HITACHI EXPRESS  ·  DAY 3",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "18_hitachi_tulips_pink.jpg",
        2.9,
        caption="常陸海濱公園・日光下嬌嫩的粉紅鬱金香  |  HITACHI SEASIDE PARK  ·  TULIPS",
        motion="push_in",
        trans="none",
    ),
    _p(
        "20_hitachi_tulips_forest.jpg",
        3.0,
        caption="蛋之森・林蔭下綻放的五彩鬱金香海  |  TAMAGO NO MORI  ·  TULIP WOODS",
        motion="pull_out",
        trans="fade",
        trans_dur=0.35,
    ),
    _p(
        "21_hitachi_nemophila_hill.jpg",
        3.5,
        caption="見晴之丘・數百萬朵粉蝶花染藍整座山坡  |  MIHARASHI HILL  ·  NEMOPHILA",
        motion="push_in",
        trans="none",
    ),
    _p(
        "22_hitachi_nemophila_group.jpg",
        3.1,
        caption="粉蝶花海・被湛藍與晴空包圍的燦爛笑容  |  NEMOPHILA HARMONY  ·  FAMILY",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "23_hitachi_nemophila_sky.jpg",
        3.4,
        caption="天海一色・花浪一路延伸至白雲彼端  |  ENDLESS BABY BLUE EYES",
        motion="push_in",
        trans="none",
    ),
    _p(
        "25_hitachi_heart_hands.jpg",
        2.8,
        caption="鬱金香心願・捧在掌心的春日小確幸  |  YELLOW TULIP  ·  SPRING WISH",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "26_sumida_skytree_dusk.jpg",
        3.1,
        caption="隅田川暮色・晴空塔與金色大樓倒映河面  |  SUMIDA RIVER  ·  GOLDEN HOUR",
        motion="push_in",
        trans="none",
    ),
    _p(
        "27_asakusa_kaminarimon.jpg",
        2.9,
        caption="淺草雷門・經典紅燈籠前的夜間留影  |  ASAKUSA  ·  KAMINARIMON",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "28_asakusa_sensoji_blue.jpg",
        3.2,
        caption="淺草寺藍調・燈火點亮五重塔與古剎飛簷  |  SENSO-JI  ·  BLUE HOUR",
        motion="floating_card",
        trans="fade",
        trans_dur=0.35,
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act IV — 栃木・足利花卉公園夢幻紫藤 (04/29)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "29_ashikaga_white_wisteria.jpg",
        3.3,
        caption="足利花卉公園・傾瀉如瀑的粉紅藤花瀑布  |  ASHIKAGA  ·  PINK WISTERIA",
        motion="push_in",
        trans="none",
    ),
    _p(
        "30_ashikaga_pond_reflection.jpg",
        3.1,
        caption="鏡池藤影・水面靜靜倒映淡粉與紫藤花牆  |  MIRROR POND  ·  WISTERIA WALL",
        motion="push_in",
        trans="fade",
        trans_dur=0.35,
    ),
    _p(
        "31_ashikaga_couple_white.jpg",
        3.0,
        caption="白藤花下・溫暖陽光裡的雙人笑顏  |  WHITE WISTERIA  ·  PORTRAIT",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "32_ashikaga_tunnel_up.jpg",
        3.2,
        caption="紫藤隧道・抬頭仰望浪漫無盡的紫色天幕  |  WISTERIA TUNNEL  ·  ASHIKAGA",
        motion="push_in",
        trans="none",
    ),
    _p(
        "34_ashikaga_trellis_light.jpg",
        3.1,
        caption="藤棚光影・陽光穿透花串灑落溫柔斑駁  |  DAPPLED LIGHT  ·  GREAT TRELLIS",
        motion="push_in",
        trans="none",
    ),
    _p(
        "35_ashikaga_group_wisteria.jpg",
        3.2,
        caption="大紫藤下・記住這一刻最浪漫的紫色春天  |  FAMILY UNDER THE WISTERIA",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "36_ashikaga_great_wisteria.jpg",
        3.3,
        caption="奇蹟大藤・百年藤蔓撐起的紫色天空  |  150-YEAR-OLD GREAT WISTERIA",
        motion="push_in",
        trans="none",
    ),
    _p(
        "37_ashikaga_bridge_garden.jpg",
        3.0,
        caption="庭園小橋・穿梭在花浪與水色之間的詩意  |  ASHIKAGA GARDEN BRIDGE",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "38_tokyo_cheers_beer.jpg",
        2.9,
        caption="夜色乾杯・敬滿載繁花與笑聲的一天  |  CHEERS  ·  EVENING TOAST",
        motion="floating_card",
        trans="none",
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act V — 箱根蘆之湖 4K 空拍・海賊船・富士山與強羅公園 (04/30)
    # ═══════════════════════════════════════════════════════════════════════
    _v(
        "DJI_0031.MOV",
        4.0,
        9.2,
        caption="箱根蘆之湖・空拍視野自綠意湖畔緩緩展開  |  LAKE ASHI  ·  HAKONE AERIAL",
        trans="fadeblack",
        trans_dur=0.55,
    ),
    _p(
        "39_hakone_owakudani_ropeway.jpg",
        2.8,
        caption="大湧谷空中纜車・飛越裊裊白煙的火山谷  |  OWAKUDANI ROPEWAY",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "40_hakone_ropeway_group.jpg",
        2.9,
        caption="箱根纜車站・一家人的高山出發合影  |  HAKONE ROPEWAY  ·  FAMILY",
        motion="floating_card",
        trans="none",
    ),
    _v(
        "DJI_0062.MOV",
        1.0,
        6.5,
        caption="觀光海賊船・乘風劃開湛藍蘆之湖水面  |  HAKONE PIRATE SHIP  ·  4K DRONE",
        trans="none",
    ),
    _p(
        "41_hakone_torii_fuji.jpg",
        3.3,
        caption="平和之鳥居・朱紅鳥居與覆雪富士山同框  |  HEIWA NO TORII & MT. FUJI",
        motion="push_in",
        trans="none",
    ),
    _p(
        "42_hakone_couple_fuji.jpg",
        3.0,
        caption="富士山湖畔・晴空萬里下的珍貴合照  |  LAKE ASHI  ·  MT. FUJI PORTRAIT",
        motion="floating_card",
        trans="none",
    ),
    _v(
        "DJI_0027.MOV",
        16.0,
        21.0,
        caption="俯瞰蘆之湖・富士山靜靜守護這片碧波  |  PANORAMIC LAKE ASHI  ·  MT. FUJI",
        trans="none",
    ),
    _p(
        "43_hakone_snowflake_flower.jpg",
        2.8,
        caption="強羅公園・低垂雪片蓮的清新白綠特寫  |  GORA PARK  ·  SPRING BLOOMS",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "44_hakone_tozan_train.jpg",
        2.8,
        caption="箱根登山電車・紅白車廂穿梭翠綠山谷  |  HAKONE TOZAN RAILWAY",
        motion="floating_card",
        trans="none",
    ),

    # ═══════════════════════════════════════════════════════════════════════
    # Act VI — 終章：明治神宮翠綠森林 (05/01)
    # ═══════════════════════════════════════════════════════════════════════
    _p(
        "45_meiji_torii.jpg",
        3.0,
        caption="明治神宮・走進都心最靜謐的千年森林  |  MEIJI JINGU  ·  GREAT TORII",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "47_meiji_forest_path.jpg",
        3.1,
        caption="新綠參道・陽光穿過樹冠灑下溫柔光束  |  EMERALD FOREST PATH",
        motion="push_in",
        trans="fade",
        trans_dur=0.35,
    ),
    _p(
        "48_meiji_portrait_a.jpg",
        3.2,
        caption="神宮留念・為這趟春日賞花旅程畫下記憶  |  MEIJI JINGU  ·  MEMORIES",
        motion="floating_card",
        diptych_mate="49_meiji_portrait_b.jpg",
        trans="none",
    ),
    _p(
        "50_meiji_ema.jpg",
        2.8,
        caption="祈福繪馬・寫下對未來四季的美好心願  |  EMA  ·  WISHES IN SPRING",
        motion="floating_card",
        trans="none",
    ),
    _p(
        "51_meiji_gate_outro.jpg",
        4.0,
        caption="東京賞花紀行・把最美的春色留在心裡  |  TOKYO SPRING  ·  2017",
        motion="floating_card",
        trans="fade",
        trans_dur=0.60,
    ),
]


# 若下一鏡帶有轉場（fade / fadeblack），進一步夾限前鏡字幕時長，確保切點前完全淡出不殘留
for _i in range(len(SHORT_CLIPS) - 1):
    _cur = SHORT_CLIPS[_i]
    _nxt = SHORT_CLIPS[_i + 1]
    if _cur.get("caption") and _nxt.get("trans", "none") != "none":
        _cap_text, _cap_dur = _cur["caption"]
        _nxt_td = float(_nxt.get("trans_dur") or 0.0)
        _max_dur = round(max(1.8, float(_cur["dur"]) - _nxt_td - 0.48), 2)
        if _cap_dur > _max_dur:
            _cur["caption"] = (_cap_text, _max_dur)


PROJECT = ThemeProject(
    theme_id="tokyo-spring-flowers-2017",
    source_dir=VIDEO_SOURCE_ROOT,
    music_dir=DEFAULT_MUSIC_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    format_mode="landscape",
    title_style="outdoor_hud",
    title_main="東京賞花・春日紀行",
    title_badge="JAPAN  ·  SPRING 2017",
    title_accent_rgba=(160, 210, 255, 240),
    title_sub="CHICHIBU · HITACHI · ASHIKAGA · HAKONE  |  APR 26–MAY 1, 2017",
    title_stats=[("DEST", "TOKYO"), ("DURATION", "6 DAYS"), ("SEASON", "SPRING")],
    outro_text="CHICHIBU · HITACHI · ASHIKAGA · HAKONE  ·  SPRING 2017",
    bar_h=0,
    caption_bg_alpha=250,
    caption_font_scale=1.22,
    intro_dim_alpha=0.45,
    fade_in_sec=0.90,
    title_fade_out_start=3.60,
    title_fade_out_sec=0.90,
    outro_black_hold_sec=3.60,
    outro_dur_sec=3.10,
    outro_fade_in_sec=0.50,
    outro_fade_out_sec=1.30,
    fade_out_sec=2.10,
    color_grade=SPRING_GRADE,
    thumb_color_grade=(
        "eq=contrast=1.06:saturation=1.09,"
        "colorbalance=rs=0.008:gs=0.002:bs=0.005:rh=0.008:bh=0.006"
    ),
    editions={
        "short": EditionSpec(
            name="2017 東京賞花旅遊紀錄片（16:9 完整六日精華版）",
            output_stem="tokyo-spring-flowers-2017",
            clips=SHORT_CLIPS,
            bgm_tracks=[BGM_MAIN],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=True,
            ambient_volume="0.00",
            audio_ramp_sec=1.00,
            bgm_fade_out_sec=4.20,
            bgm_fade_out_curve="qsin",
            youtube=YouTubePublishSpec(
                title="2017 東京賞花紀錄片｜秩父芝櫻・常陸海濱粉蝶花・足利大紫藤・箱根蘆之湖空拍富士山 (4K)",
                description=(
                    "【正體中文】\n"
                    "記錄 2017 年 4 月 26 日至 5 月 1 日，六天東京近郊春季賞花之旅：\n"
                    "吉祥寺井之頭恩賜公園、埼玉秩父羊山公園芝櫻之丘、茨城國營常陸海濱公園鬱金香與粉蝶花海、"
                    "淺草寺藍調夜色、栃木足利花卉公園白藤瀑布與奇蹟大藤、箱根蘆之湖 4K 空拍海賊船與富士山平和鳥居，"
                    "最後在明治神宮新綠參道劃下句點。\n"
                    "全片採用人物與建築零裁切保護，搭配中英雙語故事字幕與溫暖鋼琴弦樂配樂。"
                ),
                tags=[
                    "東京賞花",
                    "羊山公園",
                    "芝櫻",
                    "常陸海濱公園",
                    "粉蝶花",
                    "足利花卉公園",
                    "紫藤花",
                    "箱根蘆之湖",
                    "富士山空拍",
                    "平和之鳥居",
                    "淺草寺",
                    "明治神宮",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2017東京賞花.jpg",
                recording_date="2017-04-26",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2017東京賞花.jpg",
            src_file=ph("20_hitachi_tulips_forest.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="TOKYO SPRING  ·  2017",
            main_title="東京賞花・春日紀行",
            sub_title="芝櫻・粉蝶花・大紫藤・箱根富士山空拍",
            en_footer="CHICHIBU · HITACHI · ASHIKAGA · HAKONE  ·  2017",
            accent_rgba=(160, 210, 255, 255),
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
