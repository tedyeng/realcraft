#!/usr/bin/env python3
"""
主題專案檔：2018 九州過新年旅遊紀錄片 (projects/kyushu_newyear_2018.py)

嚴格依據 2018/02/18–02/25 實際拍攝素材編排（474 張 Fujifilm X-T2 JPG ＋ 1 支 4K+ 金鱗湖縮時）：
  - 精選 76 張高品質照片穿插 4K 金鱗湖晨霧縮時（`02-24_金麟湖縮時.mp4`，已預轉為 Rec.709 中繼檔），
    共 77 段呼吸節奏分鏡（總長約 3m56s）。
  - 五幕真實旅程時間軸：
      - Act I（02/18–02/19）：福岡博多・三百步橫丁・太宰府天滿宮・隈研吾星巴克・運河城
      - Act II（02/20）：門司港懷舊・舊三井俱樂部・關門海峽・香蕉人與燒咖哩
      - Act III（02/21）：大分縣立美術館 OPAM・建築光影與空中迴廊
      - Act IV（02/22）：別府地獄巡禮（海地獄・睡蓮・鬼石坊主・かまど・白池・血の池・とよ常天丼）
      - Act V（02/23–02/25）：由布院之森特急・溫泉旅館・金鱗湖藍調夜景・晨霧縮時・湯の坪街道・凸面鏡合照終章
  - 全片啟用統一暖灰浮雕邊框與人物零裁切保護（`bar_h=0`, `person_safe=True`, `motion="floating_card"`）：
      所有人物照、雙人合照、直式照片與高聳鳥居均 100% 完整保留原圖，絕不裁切到人。
  - 雙樂章溫暖分段配樂（v3，由 `tools/build_kyushu_newyear_2018_score.py` 建置，零循環重播）：
      - Movement I（Act I–IV 博多・太宰府・門司港・OPAM・別府地獄）：`long-nights_MJXpfUS_.mp3`（溫暖冬日原聲木吉他）
      - Movement II（Act V 由布院之森・由布院・金鱗湖終章）：`audiojungle-27233304-emotional-elegant-inspiring-music/Emotional Elegant Piano and Strings Main.wav`
        （輕柔鋼琴與細膩弦樂，自然尾音收束）
      - 嚴格先執行 EQ 與 `loudnorm` 再做淡入淡出（避免動態補償拉高尾韻），並於 `02:15` 換曲處採 `fadeblack (1.10s)`＋`3.6s exp` 淡出＋`1.00s` 呼吸留白＋冬風／風鈴橋接＋`3.2s tri` 緩慢淡入。

執行方式：
  .venv/bin/python projects/kyushu_newyear_2018.py --preflight
  .venv/bin/python projects/kyushu_newyear_2018.py --edition short --preview --sync-doc --review
"""

from __future__ import annotations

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
        str(Path.home() / "Photos" / "2018" / "九州過新年"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_kyushu_newyear_2018"
TL_STAGE_DIR = PHOTO_STAGE_DIR / "timelapses"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "kyushu_newyear_2018_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))
DEFAULT_MUSIC_DIR = PHOTO_STAGE_DIR

TL_PREP_SCRIPT = REPO_ROOT / "tools" / "prepare_kyushu_newyear_2018_timelapse.py"
SCORE_BUILDER = REPO_ROOT / "tools" / "build_kyushu_newyear_2018_score.py"
CUSTOM_SCORE_PATH = PHOTO_STAGE_DIR / "kyushu_newyear_2018_score.wav"
BGM_MAIN = "kyushu_newyear_2018_score.wav"

# 溫潤通透的九州冬日電影調色（保留膚色自然與溫泉晨霧層次）
KYUSHU_GRADE = (
    "eq=gamma=1.01:contrast=1.04:saturation=1.05,"
    "colorbalance=rs=0.008:gs=0.002:bs=-0.004:rh=0.006:bh=-0.003"
)


def ph(name: str) -> str:
    return str(PHOTO_STAGE_DIR / name)


def tl(name: str) -> str:
    return str(TL_STAGE_DIR / name)


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "floating_card",
    trans: str = "fade",
    trans_dur: float = 0.40,
    card_theme: str = "warm_slate",
    motion_amount: float = 0.028,
) -> dict:
    """建立統一暖灰浮雕邊框、確保人物與建築零裁切的靜態照片分鏡。"""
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


def _tl(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    trans: str = "fade",
    trans_dur: float = 0.45,
) -> dict:
    """定點縮時固定 zoom=False，杜絕整數像素裁切跳格。"""
    eff_td = trans_dur if trans != "none" else 0.0
    cap_dur = round(max(2.9, dur - eff_td - 0.14), 2) if caption else 0.0
    return clip(
        tl(filename),
        0.0,
        dur=dur,
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        zoom=False,
        ambient=0.0,
    )


def _build_clips() -> list[dict]:
    return [
        # ── Opening Hero：深藍晨霧金鱗湖（構圖乾淨，襯托片頭白字） ───────────
        _p("p00_hero_kinrin_dawn.jpg", 4.6, motion="push_in", caption=""),

        # ── Act I（02/18–02/19）：福岡博多與太宰府 ───────────────────────────
        _p("p01_0218_hakata_dinner.jpg", 3.3, caption="博多初夜・鐵板料理與微醺乾杯  |  HAKATA FIRST NIGHT DINNER"),
        _p("p02_0218_hakata_sign.jpg", 3.5, caption="博多車站・駅から三百歩横丁  |  HAKATA STATION YOKOCHO"),
        _p("p03_0219_dazaifu_main.jpg", 3.6, caption="太宰府天滿宮・古社御本殿  |  DAZAIFU TENMANGU MAIN HALL"),
        _p("p04_0219_dazaifu_bridge.jpg", 3.2, caption="太宰府・朱紅太鼓橋  |  CRIMSON TAIKOBASHI BRIDGE"),
        _p("p05_0219_dazaifu_cow.jpg", 3.5, caption="御神牛・輕撫祈求好運  |  SACRED BRONZE OX"),
        _p("p06_0219_dazaifu_gourds.jpg", 3.2, caption="祈福葫蘆牆・滿載心願  |  WISHING GOURDS WALL"),
        _p("p07_0219_dazaifu_plum.jpg", 3.3, caption="早春梅花・清香迎新年  |  EARLY SPRING PLUM BLOSSOMS"),
        _p("p08_0219_starbucks_kuma.jpg", 3.5, caption="隈研吾設計・太宰府表參道星巴克  |  KENGO KUMA STARBUCKS"),
        _p("p09_0219_starbucks_dogs.jpg", 3.2, caption="參道巧遇・兩隻可愛毛孩  |  FURRY FRIENDS BY THE CAFE"),
        _p("p10_0219_strawberry_snack.jpg", 3.3, caption="表參道散步・草莓抹茶甜品  |  STRAWBERRY MATCHA TREAT"),
        _p("p11_0219_totoro_sign.jpg", 3.2, caption="橡果共和國・龍貓紀念合照  |  TOTORO PHOTO SPOT"),
        _p("p12_0219_nishitetsu_train.jpg", 3.1, caption="西鐵太宰府線・薄荷綠列車  |  NISHITETSU DAIZAIFU LINE"),
        _p("p13_0219_motsunabe.jpg", 3.3, caption="博多晚餐・暖胃牛腸鍋  |  HAKATA MOTSUNABE HOTPOT"),
        _p("p14_0219_pancakes.jpg", 3.2, caption="福岡早午餐・蓬鬆香蕉鬆餅  |  FLUFFY BANANA PANCAKES"),
        _p("p15_0219_canal_city.jpg", 4.1, trans="fadeblack", trans_dur=1.10,
           caption="博多運河城・水舞中庭  |  CANAL CITY HAKATA FOUNTAIN"),

        # ── Act II（02/20）：門司港懷舊 ──────────────────────────────────────
        _p("p17_0220_mojiko_mitsui.jpg", 3.4, caption="門司港・舊門司三井俱樂部  |  OLD MOJI MITSUI CLUB"),
        _p("p18_0220_kanmon_bridge.jpg", 3.2, caption="關門海峽・遠眺跨海大橋  |  KANMON STRAIT & BRIDGE"),
        _p("p19_0220_mojiko_customs.jpg", 3.5, caption="門司港懷舊・紅磚舊海關  |  OLD MOJI CUSTOMS HOUSE"),
        _p("p20_0220_banana_man.jpg", 3.4, caption="海港地標・香蕉人搞笑合照  |  MOJIKO BANANA MAN"),
        _p("p21_0220_mojiko_harbor.jpg", 3.2, caption="門司港灣・冬日晴空倒影  |  MOJIKO RETRO HARBOR"),
        _p("p22_0220_yaki_curry.jpg", 3.4, caption="名物燒咖哩・金黃蛋液緩流  |  MOJIKO BAKED YAKI CURRY"),
        _p("p23_0220_snack_portrait.jpg", 4.0, trans="fadeblack", trans_dur=1.10,
           caption="午後點心・旅行中的小確幸  |  AFTERNOON SNACK BREAK"),

        # ── Act III（02/21）：大分縣立美術館 OPAM 光影 ───────────────────────
        _p("p24_0221_opam_exterior.jpg", 3.3, caption="大分縣立美術館・坂茂竹編建築  |  OITA PREFECTURAL ART MUSEUM"),
        _p("p25_0221_opam_o_portrait.jpg", 3.4, caption="OPAM 廣場・巨型字母鏡面  |  OPAM LETTER SCULPTURE"),
        _p("p26_0221_opam_mirror.jpg", 3.3, caption="鏡中雙重影像・俏皮留影  |  PLAYFUL MIRROR REFLECTION"),
        _p("p27_0221_opam_egg.jpg", 3.2, caption="彩繪巨蛋・館內藝術裝置  |  COLORFUL EGG INSTALLATION"),
        _p("p28_0221_opam_atrium.jpg", 3.4, caption="挑高中庭・光影與巨型燈籠  |  SUNLIT ATRIUM & LANTERNS"),
        _p("p29_0221_opam_sun_portrait.jpg", 3.3, caption="斜射日光・條紋光影走廊  |  GEOMETRIC SUNLIGHT GALLERY"),
        _p("p30_0221_opam_skybridge.jpg", 3.3, caption="白色桁架空橋・幾何結構之美  |  LATTICE SKYBRIDGE"),
        _p("p31_0221_opam_silhouette.jpg", 3.2, caption="靜謐剪影・木質長椅的午後  |  QUIET GALLERY SILHOUETTE"),
        _p("p32_0221_opam_stride.jpg", 3.2, caption="大步前行・追逐館內光影  |  MID-STRIDE IN THE LIGHT"),
        _p("p33_0221_opam_chairs_girl.jpg", 3.1, caption="極簡排椅・對稱構圖肖像 I  |  SYMMETRY PORTRAIT I"),
        _p("p34_0221_opam_chairs_guy.jpg", 3.9, trans="fadeblack", trans_dur=1.10,
           caption="極簡排椅・對稱構圖肖像 II  |  SYMMETRY PORTRAIT II"),

        # ── Act IV（02/22）：別府地獄巡禮 ────────────────────────────────────
        _p("p35_0222_sonic_train.jpg", 3.2, caption="藍色音速號・前往溫泉鄉別府  |  SONIC EXPRESS TO BEPPU"),
        _p("p36_0222_umi_jigoku.jpg", 3.6, caption="海地獄・蒸騰鈷藍溫泉池  |  UMI JIGOKU COBALT POOL"),
        _p("p37_0222_umi_torii_portrait.jpg", 3.3, caption="海地獄鳥居・霧氣中的紅衣  |  CRIMSON TORII IN THE STEAM"),
        _p("p38_0222_water_lilies.jpg", 3.3, caption="熱帶溫室・粉白睡蓮倒影  |  GREENHOUSE WATER LILIES"),
        _p("p39_0222_oniishibozu.jpg", 3.1, caption="鬼石坊主地獄・灰泥湧動波紋  |  ONIISHIBOZU MUD POOLS"),
        _p("p40_0222_kamado_jigoku.jpg", 3.4, caption="かまど地獄・夢幻天藍湯煙  |  KAMADO JIGOKU BLUE SPRING"),
        _p("p41_0222_onsen_eggs.jpg", 3.1, caption="溫泉蒸蛋・竹籃暖心小食  |  STEAMED ONSEN EGGS"),
        _p("p42_0222_crocodile.jpg", 3.0, caption="鬼山地獄・地熱溫室鱷魚  |  ONIYAMA CROCODILE FARM"),
        _p("p43_0222_shiraike.jpg", 3.3, caption="白池地獄・乳白翡翠溫泉庭園  |  SHIRAIKE MILKY JADE POND"),
        _p("p44_0222_chinoike.jpg", 3.4, caption="血の池地獄・赤紅地熱奇景  |  CHINOIKE CRIMSON HELL"),
        _p("p45_0222_couple_mist.jpg", 3.6, caption="蒸氣紅光・兩人的朦朧剪影  |  COUPLE SILHOUETTE IN MIST"),
        _p("p46_0222_toyotsune_tendon.jpg", 4.2, trans="fadeblack", trans_dur=1.10,
           caption="別府とよ常・酥脆炸蝦天丼  |  TOYOTSUNE GOLDEN TENDON"),

        # ── Act V（02/23–02/25）：由布院之森・金鱗湖晨霧縮時與溫泉終章 ───────
        _p("p16_0220_yufuin_mori_train.jpg", 3.3, caption="搭上由布院之森・駛向溫泉山城  |  YUFUIN NO MORI EXPRESS"),
        _p("p47_0223_yufuin_arrival.jpg", 3.3, caption="抵達由布院・藍天白雲車站  |  ARRIVING AT YUFUIN STATION"),
        _p("p48_0223_yufuin_bridge.jpg", 3.1, caption="由布院溪橋・遠望由布岳  |  YUFUIN STREAM & BRIDGE"),
        _p("p49_0223_kinrin_day.jpg", 3.2, caption="金鱗湖・冬日枯枝與鳥居  |  KINRIN LAKE DAYTIME VIEW"),
        _p("p50_0223_cafe_laruche.jpg", 3.1, caption="湖畔咖啡館・Café La Ruche  |  LAKESIDE CAFE LA RUCHE"),
        _p("p51_0223_cafe_dessert.jpg", 3.1, caption="午後甜點・布丁與手作泡芙  |  AFTERNOON SWEETS PLATE"),
        _p("p52_0223_mt_yufu.jpg", 3.2, caption="晴空下的由布岳・山城風光  |  MOUNT YUFU IN CLEAR SKY"),
        _p("p53_0223_matcha_welcome.jpg", 3.0, caption="溫泉旅館・迎賓抹茶與和菓子  |  RYOKAN WELCOME MATCHA"),
        _p("p54_0223_ryokan_tatami.jpg", 3.3, caption="和室榻榻米・障子窗的柔光  |  TATAMI ROOM & SHOJI LIGHT"),
        _p("p55_0223_yukata_tea.jpg", 3.3, caption="換上浴衣・窗邊靜享熱茶  |  YUKATA & WARM GREEN TEA"),
        _p("p56_0223_onsen_geta.jpg", 3.1, caption="露天石湯旁・木屐與湯泉時光  |  GETA SANDALS BY THE ONSEN"),
        _p("p57_0223_kinrin_bluehour.jpg", 3.9, caption="金鱗湖藍調・燈火倒映水面  |  KINRIN LAKE BLUE HOUR"),
        _p("p58_0223_kaiseki_spread.jpg", 3.1, caption="一泊二食・季節會席料理  |  RYOKAN KAISEKI DINNER"),
        _p("p59_0223_kaiseki_yukata.jpg", 3.3, caption="微醺笑容・旅館裡的暖夜  |  WARM EVENING IN YUKATA"),
        _tl("tl_kinrin_lake.mp4", 6.6, caption="金鱗湖晨霧・天祖神社鳥居縮時  |  KINRIN LAKE MIST TIMELAPSE"),
        _p("p60_0224_kinrin_mist_ducks.jpg", 3.6, caption="破曉薄霧・水鴨游過湖面  |  DAWN MIST & SWIMMING DUCKS"),
        _p("p61_0224_kinrin_steam_wide.jpg", 3.5, caption="溫泉水氣・群山如夢似幻  |  STEAMING LAKE & MOUNTAINS"),
        _p("p62_0224_ryokan_breakfast.jpg", 3.0, caption="晨光朝食・豐盛日式早餐  |  SUNLIT RYOKAN BREAKFAST"),
        _p("p63_0224_morning_tea_light.jpg", 3.2, caption="窗邊日光・暖心晨間熱茶  |  MORNING TEA IN SUNLIGHT"),
        _p("p64_0224_kinrin_clear.jpg", 3.3, caption="雲散天晴・如鏡般的金鱗湖  |  MIRROR-CALM KINRIN LAKE"),
        _p("p65_0224_floral_subaru.jpg", 3.0, caption="湯布院花卉村・鵝黃老車  |  YUFUIN FLORAL VILLAGE CAR"),
        _p("p66_0224_snoopy_chaya.jpg", 3.0, caption="湯の坪街道・史努比茶屋  |  SNOOPY CHA-YA YUFUIN"),
        _p("p67_0224_totoro_portrait.jpg", 3.1, caption="再遇龍貓・街道歡樂留影  |  TOTORO IN YUFUIN STREET"),
        _p("p68_0224_cheers_beer.jpg", 3.0, caption="冰涼生啤・乾杯慶新年  |  CHEERS TO LUNAR NEW YEAR"),
        _p("p69_0224_mabushi_kamameshi.jpg", 3.2, caption="由布まぶし心・炭火釜飯三吃  |  YUFUIN MABUSHI KAMAMESHI"),
        _p("p70_0225_water_reflection.jpg", 3.2, caption="清晨散步・石板水鏡紅衣影  |  RED COAT WATER REFLECTION"),
        _p("p71_0225_bamboo_spout.jpg", 3.0, caption="山間竹筧・清澈潺潺山泉  |  BAMBOO SPRING WATER SPOUT"),
        _p("p72_0225_grey_heron.jpg", 3.1, caption="湖畔蒼鷺・靜靜凝望水面  |  GREY HERON BY THE LAKE"),
        _p("p73_0225_torii_bird.jpg", 3.2, caption="鳥居倒影・冬日最後的寧靜  |  TORII & SOLITARY WATERBIRD"),
        _p("p74_0225_emerald_boathouse.jpg", 3.3, caption="翡翠湖岸・靜謐木造船屋  |  EMERALD LAKE BOATHOUSE"),
        _p("p75_0225_couple_mirror.jpg", 5.2, caption="凸面鏡合照・2018 九州新年快樂  |  KYUSHU NEW YEAR 2018"),
    ]


def compute_chapter_boundaries(clips: list[dict]) -> dict[str, float]:
    """依實際 clips 長度與轉場重疊，動態偵測 4 處 fadeblack 章節切換點與總片長。"""
    t = 0.0
    fb_points: list[float] = []
    for c in clips:
        dur = float(c["dur"])
        td = float(c.get("trans_dur") or 0.0) if c.get("trans", "none") != "none" else 0.0
        end_t = t + dur
        if c.get("trans") == "fadeblack":
            fb_points.append(round(end_t - td / 2.0, 2))
        t = end_t - td
    assert len(fb_points) == 4, f"Expected 4 fadeblack chapter cuts, got {len(fb_points)}"
    return {
        "t_act1_2": fb_points[0],
        "t_act2_3": fb_points[1],
        "t_act3_4": fb_points[2],
        "t_act4_5": fb_points[3],
        "total_dur": round(t + 4.5, 2),
    }


def ensure_staged_photos() -> None:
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


def ensure_timelapse() -> None:
    target = TL_STAGE_DIR / "tl_kinrin_lake.mp4"
    if target.is_file() and target.stat().st_size > 100_000:
        return
    if TL_PREP_SCRIPT.is_file():
        subprocess.run([sys.executable, str(TL_PREP_SCRIPT)], check=True)


def ensure_custom_score(clips: list[dict]) -> None:
    if CUSTOM_SCORE_PATH.is_file() and CUSTOM_SCORE_PATH.stat().st_size > 0:
        return
    if SCORE_BUILDER.is_file():
        b = compute_chapter_boundaries(clips)
        subprocess.run(
            [
                sys.executable, str(SCORE_BUILDER),
                "--out", str(CUSTOM_SCORE_PATH),
                "--t-act1-2", str(b["t_act1_2"]),
                "--t-act2-3", str(b["t_act2_3"]),
                "--t-act3-4", str(b["t_act3_4"]),
                "--t-act4-5", str(b["t_act4_5"]),
                "--total-dur", str(b["total_dur"]),
            ],
            check=True,
        )


def build_project() -> ThemeProject:
    clips = _build_clips()
    return ThemeProject(
        theme_id="kyushu-newyear-2018",
        source_dir=PHOTO_STAGE_DIR,
        music_dir=DEFAULT_MUSIC_DIR,
        output_dir=DEFAULT_OUTPUT_DIR,
        format_mode="landscape",
        title_style="outdoor_hud",
        title_main="2018 九州過新年",
        title_badge="JAPAN  ·  WINTER 2018",
        title_accent_rgba=(224, 146, 86, 240),
        title_sub="HAKATA · DAZAIFU · MOJIKO · OPAM · BEPPU · YUFUIN  |  FEB 18–25, 2018",
        title_stats=[("DEST", "KYUSHU"), ("DURATION", "8 DAYS"), ("SEASON", "WINTER")],
        outro_text="HAKATA · DAZAIFU · MOJIKO · OPAM · BEPPU · YUFUIN  ·  FEB 2018",
        bar_h=0,
        caption_bg_alpha=250,
        caption_font_scale=1.28,
        intro_dim_alpha=0.48,
        fade_in_sec=1.00,
        title_fade_out_start=3.60,
        title_fade_out_sec=0.90,
        outro_black_hold_sec=4.50,
        outro_dur_sec=3.80,
        outro_fade_in_sec=0.55,
        outro_fade_out_sec=1.50,
        fade_out_sec=2.40,
        color_grade=KYUSHU_GRADE,
        thumb_color_grade=(
            "eq=contrast=1.05:saturation=1.07,"
            "colorbalance=rs=0.010:gs=0.002:bs=-0.005:rh=0.007:bh=-0.004"
        ),
        editions={
            "short": EditionSpec(
                name="2018 九州過新年旅遊紀錄片（16:9 八日精華版）",
                output_stem="kyushu-newyear-2018",
                clips=clips,
                bgm_tracks=[BGM_MAIN],
                bgm_mode="single",
                bgm_start=0.0,
                bgm_loudnorm=False,
                ambient_volume="0.00",
                audio_ramp_sec=1.20,
                bgm_fade_out_sec=4.20,
                bgm_fade_out_curve="qsin",
                youtube=YouTubePublishSpec(
                    title="2018 九州過新年｜九州の冬旅・太宰府・別府・由布院金鱗湖｜Kyushu Winter Travel 4K",
                    description=(
                        "【正體中文】\n"
                        "2018 年農曆春節八日九州鐵道旅行（02/18–02/25）。\n"
                        "從福岡博多出發，造訪太宰府天滿宮與隈研吾星巴克、門司港懷舊、"
                        "大分縣立美術館 OPAM、別府地獄巡禮，搭乘「由布院之森」抵達溫泉山城，"
                        "最後在由布院溫泉旅館迎來金鱗湖夢幻晨霧縮時與雙人合照終章。\n"
                        "全片採用人物與建築零裁切保護，搭配中英雙語故事字幕與溫暖雙樂章配樂。\n\n"
                        "【日本語】\n"
                        "2018年旧正月に巡った8日間の九州鉄道の冬旅（2月18日〜25日）。\n"
                        "福岡・博多から出発し、太宰府天満宮や隈研吾氏デザインのスターバックス、"
                        "門司港レトロ、大分県立美術館（OPAM）、別府地獄めぐりを経て、"
                        "観光特急「ゆふいんの森」で湯布院へ。朝霧に包まれる金鱗湖のタイムラプスと"
                        "心温まる温泉旅館のひとときを4Kでお届けします。\n\n"
                        "[English]\n"
                        "An 8-day Lunar New Year rail journey across Kyushu, Japan (Feb 18–25, 2018).\n"
                        "Starting in Hakata (Fukuoka), the film visits Dazaifu Tenmangu Shrine & Kengo Kuma's Starbucks, "
                        "Mojiko Retro, Oita Prefectural Art Museum (OPAM), and the Beppu Hells before boarding the "
                        "Yufuin no Mori Express to Yufuin—culminating in a serene 4K morning mist timelapse of Kinrin Lake.\n"
                        "Crafted with zero-crop portrait framing, bilingual story captions, and a warm two-movement winter soundtrack."
                    ),
                    tags=[
                        "九州",
                        "由布院",
                        "金鱗湖",
                        "別府",
                        "太宰府",
                        "門司港",
                        "OPAM",
                        "旅遊紀錄片",
                        "縮時攝影",
                        "九州旅行",
                        "別府地獄めぐり",
                        "太宰府天満宮",
                        "門司港レトロ",
                        "ゆふいんの森",
                        "Kyushu Travel",
                        "Yufuin",
                        "Kinrin Lake",
                        "Beppu Hells",
                        "Japan 4K",
                    ],
                    category_id="19",
                    default_language="zh-Hant",
                    privacy_status="private",
                    thumbnail_filename="YT縮圖_2018九州過新年.jpg",
                    recording_date="2018-02-18",
                ),
            ),
        },
        thumbnails=[
            ThumbnailSpec(
                output_filename="YT縮圖_2018九州過新年.jpg",
                src_file=ph("p60_0224_kinrin_mist_ducks.jpg"),
                timestamp=0.0,
                hdr=False,
                badge="KYUSHU NEW YEAR  ·  2018",
                main_title="2018 九州過新年",
                sub_title="金鱗湖晨霧・由布院・別府・太宰府・門司港",
                en_footer="HAKATA · DAZAIFU · MOJIKO · OPAM · BEPPU · YUFUIN  ·  2018",
                accent_rgba=(248, 178, 118, 255),
                use_mincho=True,
            ),
        ],
    )


PROJECT = build_project()


if __name__ == "__main__":
    ensure_staged_photos()
    ensure_timelapse()
    ensure_custom_score(PROJECT.editions["short"].clips)
    run_theme_cli(PROJECT)
