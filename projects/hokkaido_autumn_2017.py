#!/usr/bin/env python3
"""
主題專案檔：2017 北海道賞楓・道央銀杏與道東三湖秋色紀實 (projects/hokkaido_autumn_2017.py)

嚴格依據 2017/10/15–10/21 實際拍攝素材（Fujifilm X-T2 / Ricoh GR 照片、DJI 4K 空拍、阿寒湖 4K 縮時）編排，
採「雙樂章」敘事架構，並全面啟用 `person_safe=True` 與 `bar_h=0` 確保人物照片零裁切：
  - 第一樂章｜道央秋韻：札幌銀杏・豐平峽 4K 空拍・支笏湖紅葉（10/15–10/17，約 104s）：
      豐平峽拱壩 4K 空拍氣勢開場 → 北海道大學金黃銀杏並木與直式雙拼人像 → 大通公園、中島公園紅葉、
      藻岩山金色雲海夕陽、海鮮丼與帝王蟹懷石 → 豐平峽水庫多角度 4K 空拍與壩頂合照、窗邊甜點 →
      支笏湖落葉愛心、湖畔足湯合照、逆光楓葉星芒與湯咖哩。
  - 第二樂章｜道東三湖：阿寒湖縮時日出・摩周湖・屈斜路湖空拍・濃霧終章（10/18–10/21，約 126s）：
      阿寒湖接駁巴士、夕陽紅橋與碼頭小貓、溫泉浴衣合影、4K 藍調阿寒湖縮時（bt2020c 已預轉 Rec.709）→
      10/19 阿寒湖金色日出與雄阿寒岳薄霧 4K 空拍、鏡面紅葉倒影與全景 → 霧散見晴的「摩周藍」與斜里岳、
      神の子池湧泉、熊出沒趣味合影、秘境オンネトー → 屈斜路湖與和琴半島 4K 空拍、美幌峠俯瞰全貌與湖畔小屋空拍 →
      10/20 阿寒湖濃霧紅衣詩意木棧道、霧散鏡面晴空與貓咪 → 10/21 四人舉杯生啤酒乾杯收尾。

全新未曾使用過之雙樂章電影配樂（`bgm_mode="chain"` 平滑串接）：
  - Act I:  `Creativity.wav` (113.0s，自然尾音 109.0s)
  - Act II: `audiojungle-20019353-history/History.wav` (138.5s，自然尾音 136.5s)

執行方式：
  .venv/bin/python projects/hokkaido_autumn_2017.py --preflight
  .venv/bin/python projects/hokkaido_autumn_2017.py --edition full --preview --sync-doc
  .venv/bin/python projects/hokkaido_autumn_2017.py --edition full --thumbnails --sync-doc --clean-cache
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
        str(Path.home() / "Photos" / "2017" / "北海道賞楓"),
    )
)
VIDEO_SOURCE_ROOT = Path(
    os.environ.get(
        "VIDEO_SOURCE_DIR",
        str(Path.home() / "Videos" / "Life" / "2017" / "北海道賞楓"),
    )
)
PHOTO_STAGE_DIR = REPO_ROOT / "tmp" / "selected_photos_hokkaido_2017"
PHOTO_MANIFEST_PATH = Path(__file__).resolve().parent / "hokkaido_autumn_2017_photos.json"
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))

_DEFAULT_MUSIC = Path.home() / "Music" / "audiojungle"
if not _DEFAULT_MUSIC.is_dir() and Path("/Users/tedyeng/Music/audiojungle").is_dir():
    _DEFAULT_MUSIC = Path("/Users/tedyeng/Music/audiojungle")
DEFAULT_MUSIC_DIR = Path(os.environ.get("MUSIC_DIR", str(_DEFAULT_MUSIC)))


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


def vid(rel: str) -> str:
    return str(VIDEO_SOURCE_ROOT / rel)


# 北海道深秋暖金調色：微提對比與楓紅銀杏飽和度，保留清澈湖藍與自然膚色
AUTUMN_GRADE = (
    "eq=gamma=1.01:contrast=1.05:saturation=1.07,"
    "colorbalance=rs=0.006:gs=0.002:bs=-0.005:rh=0.008:bh=-0.003"
)

BGM_ACT1 = "Creativity.wav"
BGM_ACT2 = "audiojungle-20019353-history/History.wav"


def _p(
    filename: str,
    dur: float,
    *,
    caption: str = "",
    motion: str = "auto",
    trans: str = "fade",
    trans_dur: float = 0.45,
    card_theme: str = "warm_slate",
    diptych_mate: str | None = None,
) -> dict:
    eff_td = trans_dur if trans != "none" else 0.0
    cap_dur = round(max(2.6, dur - eff_td - 0.14), 2) if caption else 0.0
    kwargs = dict(
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        motion=motion,
        person_safe=True,
        card_theme=card_theme,
        exposure=AUTUMN_GRADE,
    )
    if diptych_mate:
        kwargs["diptych_mate"] = ph(diptych_mate)
    return clip(ph(filename), 0.0, dur=dur, **kwargs)


def _v(
    rel_or_abs: str,
    start: float,
    end: float,
    *,
    caption: str = "",
    trans: str = "none",
    trans_dur: float = 0.45,
    zoom: bool = False,
    ambient: float = 0.0,
    exposure: str = AUTUMN_GRADE,
) -> dict:
    dur = end - start
    eff_td = trans_dur if trans != "none" else 0.0
    cap_dur = round(max(2.6, dur - eff_td - 0.14), 2) if caption else 0.0
    return clip(
        rel_or_abs,
        start,
        dur=round(dur, 2),
        caption=(caption, cap_dur) if caption else None,
        trans=trans,
        trans_dur=trans_dur if trans != "none" else None,
        zoom=zoom,
        ambient=ambient,
        exposure=exposure,
    )


FULL_CLIPS = [
    # ════════════════════════════════════════════════════════════════════════
    # ACT I — 道央秋韻：札幌銀杏・豐平峽 4K 空拍・支笏湖紅葉 (10/15 – 10/17)
    # ════════════════════════════════════════════════════════════════════════
    _v(
        vid("10-16_空拍豐平峽/DJI_0128.MOV"), 2.0, 8.2,
        trans="none",
        caption="",  # 片頭主標佔位
    ),
    _p(
        "10-15_hokudai_ginkgo_ave.jpg", 3.8,
        caption="北海道大學・金黃銀杏並木  |  HOKKAIDO UNIV. GINKGO AVENUE",
        motion="push_in", trans="fade", trans_dur=0.55,
    ),
    _p(
        "10-15_ginkgo_portrait_1.jpg", 4.0,
        caption="漫步秋日金黃隧道  |  AUTUMN WALK UNDER GOLDEN GINKGO",
        motion="floating_card", trans="none",
        diptych_mate="10-15_ginkgo_portrait_2.jpg",
    ),
    _p(
        "10-15_ginkgo_trio_up.jpg", 3.8,
        caption="銀杏樹下・三人燦笑仰拍  |  SMILING UNDER GOLDEN LEAVES",
        trans="none",
    ),
    _p(
        "10-15_ginkgo_couple.jpg", 3.6,
        caption="10/15 札幌・與秋色同框  |  SAPPORO AUTUMN MEMORIES",
        trans="fade",
    ),
    _p(
        "10-15_tv_tower_maple.jpg", 3.5,
        caption="大通公園・楓紅映札幌電視塔  |  SAPPORO TV TOWER & MAPLE",
        motion="floating_card", trans="none",
    ),
    _p(
        "10-15_odori_fountain.jpg", 3.2,
        caption="晴空下的大通公園噴泉  |  ODORI PARK · SAPPORO",
        trans="fade",
    ),
    _p(
        "10-15_nakajima_pond.jpg", 3.8,
        caption="中島公園・池畔層疊紅葉倒影  |  NAKAJIMA PARK REFLECTION",
        trans="none",
    ),
    _p(
        "10-15_moiwa_sunset.jpg", 4.0,
        caption="藻岩山展望台・金色雲海夕陽  |  MT. MOIWA · GOLDEN SUNSET",
        trans="fade", trans_dur=0.55,
    ),
    _p(
        "10-15_moiwa_twilight.jpg", 3.8,
        caption="暮色霞光灑落札幌群山  |  TWILIGHT OVER SAPPORO",
        trans="fade",
    ),
    _p(
        "10-15_kaisendon.jpg", 3.2,
        caption="北海道海味・滿滿海膽鮭魚卵丼  |  FRESH HOKKAIDO KAISENDON",
        trans="none",
    ),
    _p(
        "10-15_kani_feast.jpg", 3.4,
        caption="かに家・鮮甜帝王蟹懷石饗宴  |  KANIYA · CRAB KAISEKI",
        trans="fade",
    ),

    # 10/16 豐平峽水庫 4K 空拍與紅葉
    _p(
        "10-16_hoheikyo_sign.jpg", 3.4,
        caption="10/16 豐平峽水庫・滿山紅葉盛放  |  HOHEIKYO DAM · AUTUMN PEAK",
        trans="fadeblack", trans_dur=0.55,
    ),
    _v(
        vid("10-16_空拍豐平峽/DJI_0143.MOV"), 8.0, 13.8,
        caption="上帝視角・俯瞰拱壩與火紅楓谷  |  TOP-DOWN OVER HOHEIKYO DAM",
        trans="none",
    ),
    _p(
        "10-16_hoheikyo_maple_portrait.jpg", 3.6,
        caption="緋紅楓葉簇擁的秋日笑容  |  FRAMED BY CRIMSON MAPLES",
        trans="none",
    ),
    _p(
        "10-16_hoheikyo_pano.jpg", 4.6,
        caption="豐平峽 V 型峽谷・金紅秋色全景  |  HOHEIKYO GORGE PANORAMA",
        motion="pan_lr", trans="fade",
    ),
    _p(
        "10-16_hoheikyo_dam_trio.jpg", 3.8,
        caption="水庫壩頂・張開雙臂擁抱秋谷  |  EMBRACING THE AUTUMN VALLEY",
        trans="none",
    ),
    _v(
        vid("10-16_空拍豐平峽/DJI_0172.MOV"), 5.0, 10.6,
        caption="4K 空拍・滑過翡翠湖面與彩林  |  GLIDING OVER EMERALD RESERVOIR",
        trans="fade",
    ),
    _v(
        vid("10-16_空拍豐平峽/DJI_0175.MOV"), 6.0, 11.4,
        caption="紅黃交織的湖畔楓紅半島  |  AUTUMN PENINSULA FROM ABOVE",
        trans="none",
    ),
    _v(
        vid("10-16_空拍豐平峽/DJI_0204.MOV"), 8.0, 13.8,
        caption="壯闊群山環抱的豐平峽全景  |  GRAND REVEAL OF HOHEIKYO",
        trans="fade",
    ),
    _p(
        "10-16_cafe_dessert.jpg", 3.2,
        caption="定山溪畔・窗邊光影與午後甜點  |  COZY AFTERNOON CAFE",
        trans="none",
    ),

    # 10/17 支笏湖紅葉與溫泉足湯
    _p(
        "10-17_shikotsu_heart.jpg", 3.6,
        caption="10/17 支笏湖・楓葉排成的浪漫愛心  |  LAKE SHIKOTSU · MAPLE HEART",
        trans="fadeblack", trans_dur=0.55,
    ),
    _p(
        "10-17_shikotsu_maple_walk.jpg", 3.6,
        caption="漫步落葉鋪滿的金紅湖畔公園  |  WALKING AMONG AUTUMN LEAVES",
        trans="none",
    ),
    _p(
        "10-17_shikotsu_blue_lake.jpg", 3.6,
        caption="澄澈湛藍的支笏湖與群山  |  CRYSTAL BLUE LAKE SHIKOTSU",
        trans="fade",
    ),
    _p(
        "10-17_shikotsu_sunlit_path.jpg", 3.6,
        caption="陽光灑落支笏湖紅葉木棧道  |  SUNLIT AUTUMN BOARDWALK",
        trans="none",
    ),
    _p(
        "10-17_shikotsu_footbath_trio.jpg", 3.8,
        caption="湖邊露天足湯・暖心三人合影  |  LAKESIDE ONSEN FOOTBATH",
        trans="fade",
    ),
    _p(
        "10-17_shikotsu_sunburst.jpg", 4.2,
        caption="楓葉逆光星芒映照靜謐湖面  |  SUNBURST THROUGH MAPLE LEAVES",
        trans="fade",
    ),
    _p(
        "10-17_soup_curry.jpg", 3.2,
        caption="暖胃道地北海道湯咖哩  |  HOKKAIDO SOUP CURRY",
        trans="none",
    ),

    # ════════════════════════════════════════════════════════════════════════
    # ACT II — 道東三湖：阿寒湖縮時日出・摩周湖・屈斜路湖空拍 (10/18 – 10/21)
    # ════════════════════════════════════════════════════════════════════════
    _p(
        "10-18_akan_bus.jpg", 3.2,
        caption="10/18 搭上阿寒湖巴士・深入道東  |  BOUND FOR EASTERN HOKKAIDO",
        trans="fadeblack", trans_dur=0.60,
    ),
    _p(
        "10-18_akan_dusk_pier.jpg", 4.0,
        caption="阿寒湖暮色・紅橋遙望雄阿寒岳  |  LAKE AKAN PIER AT DUSK",
        trans="fade",
    ),
    _p(
        "10-18_akan_pier_cats.jpg", 3.6,
        caption="碼頭木棧道上悠閒伸懶腰的貓咪  |  PIER CATS AT LAKE AKAN",
        trans="none",
    ),
    _p(
        "10-18_akan_yukata_duo.jpg", 3.6,
        caption="換上溫泉浴衣・阿寒湖畔的夜晚  |  ONSEN YUKATA EVENING",
        trans="fade",
    ),
    _v(
        ph("akan_timelapse_rec709.mp4"), 0.0, 6.9,
        caption="4K 縮時・阿寒湖藍調暮色與雲影  |  LAKE AKAN BLUE HOUR TIMELAPSE",
        zoom=False, trans="fade", trans_dur=0.60,
    ),

    # 10/19 阿寒湖日出空拍・道東三湖巡禮
    _v(
        vid("10-19_空拍屈斜路湖/DJI_0215.MOV"), 45.0, 52.0,
        caption="10/19 晨曦空拍・金色日出映阿寒湖  |  GOLDEN DAWN OVER LAKE AKAN",
        trans="fade", trans_dur=0.65,
    ),
    _p(
        "10-19_akan_morning_mist.jpg", 3.8,
        caption="湖面輕霧繚繞的雄阿寒岳晨景  |  MORNING MIST & MT. OAKAN",
        trans="fade",
    ),
    _p(
        "10-19_akan_sunrise_boat.jpg", 3.8,
        caption="金色朝陽灑落阿寒湖遊覽船  |  SUNRISE GLOW ON LAKE AKAN",
        trans="none",
    ),
    _v(
        vid("10-19_空拍屈斜路湖/DJI_0217.MOV"), 20.0, 26.0,
        caption="4K 空拍・飛越阿寒湖溫泉街與秋山  |  AERIAL OVER AKAN ONSEN TOWN",
        trans="fade",
    ),
    _p(
        "10-19_akan_mirror_maple.jpg", 3.8,
        caption="鏡面湖水倒映火紅楓葉與雪山  |  MIRROR REFLECTION & RED MAPLE",
        trans="none",
    ),
    _p(
        "10-19_akan_mirror_pano.jpg", 4.8,
        caption="阿寒湖晨曦鏡面全景橫掃  |  LAKE AKAN MORNING PANORAMA",
        motion="pan_lr", trans="fade",
    ),

    # 摩周湖・神の子池・オンネトー
    _p(
        "10-19_mashu_blue.jpg", 3.8,
        caption="霧散見晴・深邃神秘的「摩周藍」  |  LAKE MASHU · MASHU BLUE",
        trans="fadeblack", trans_dur=0.55,
    ),
    _p(
        "10-19_mashu_shari_peak.jpg", 3.8,
        caption="摩周湖湛藍水色與白雪斜里岳  |  LAKE MASHU & SNOWY MT. SHARI",
        trans="fade",
    ),
    _p(
        "10-19_mashu_cutout_duo.jpg", 3.5,
        caption="摩周湖立牌前俏皮合影  |  PLAYFUL MOMENT AT LAKE MASHU",
        trans="none",
    ),
    _p(
        "10-19_kaminoko_pond.jpg", 3.8,
        caption="神の子池・清澈見底的秘境藍泉  |  KAMINOKO POND · EMERALD SPRING",
        trans="fade",
    ),
    _p(
        "10-19_bear_sign_fun.jpg", 3.5,
        caption="道東林間・「熊出沒注意」趣味留念  |  BEAR WARNING SIGN FUN",
        trans="none",
    ),
    _p(
        "10-19_onneto_trio.jpg", 3.6,
        caption="秘境五色沼・オンネトー湖畔合影  |  ONNETO LAKE · HIDDEN GEM",
        trans="fade",
    ),

    # 屈斜路湖 & 美幌峠 4K 空拍
    _v(
        vid("10-19_空拍屈斜路湖/DJI_0240.MOV"), 30.0, 36.5,
        caption="4K 空拍・日本最大火口湖屈斜路湖  |  LAKE KUSSHARO & WAKOTO PENINSULA",
        trans="fade",
    ),
    _v(
        vid("10-19_空拍屈斜路湖/DJI_0255.MOV"), 5.0, 10.8,
        caption="俯瞰金色秋林緊鄰碧藍湖岸  |  AUTUMN FOREST MEETS TURQUOISE SHORE",
        trans="none",
    ),
    _p(
        "10-19_kussharo_red_maple.jpg", 3.6,
        caption="晴空陽光下的熾熱北海道楓紅  |  FIERY HOKKAIDO MAPLE FOLIAGE",
        trans="fade",
    ),
    _p(
        "10-19_bihoro_pass_duo.jpg", 3.8,
        caption="美幌峠制高點・歡呼擁抱屈斜路湖  |  BIHORO PASS · JOYFUL OVERLOOK",
        trans="none",
    ),
    _p(
        "10-19_bihoro_pass_view.jpg", 4.0,
        caption="美幌峠絕景・俯瞰屈斜路湖與中島  |  SWEEPING VIEW FROM BIHORO PASS",
        trans="fade",
    ),
    _v(
        vid("10-19_空拍屈斜路湖/DJI_0241.MOV"), 25.0, 31.0,
        caption="上帝視角・童話般的湖畔小屋與秋林  |  LAKESIDE CABINS FROM ABOVE",
        trans="fade",
    ),

    # 10/20 阿寒湖濃霧詩意早晨 & 10/21 乾杯終章
    _p(
        "10-20_akan_fog_red_coat.jpg", 4.4,
        caption="10/20 阿寒湖濃霧紅橋・詩意晨光  |  MISTY PIER IN RED · LAKE AKAN",
        trans="fadeblack", trans_dur=0.60,
    ),
    _p(
        "10-20_akan_fog_surprise.jpg", 3.4,
        caption="白霧迷濛中的趣味驚喜瞬間  |  PLAYFUL MOMENT IN THE MIST",
        trans="none",
    ),
    _p(
        "10-20_akan_clear_mirror.jpg", 4.4,
        caption="霧散見晴・純淨鏡面阿寒湖  |  CLEAR MIRROR · LAKE AKAN",
        trans="fade",
    ),
    _p(
        "10-20_akan_lakeside_cats.jpg", 3.5,
        caption="湖畔再度巧遇兩隻可愛小貓  |  LAKESIDE CATS SAYING GOODBYE",
        trans="fade",
    ),
    clip(
        ph("10-21_farewell_cheers.jpg"),
        0.0,
        dur=10.8,
        caption=("2017 北海道賞楓・敬這趟金紅秋色旅程  |  CHEERS TO HOKKAIDO AUTUMN", 3.6),
        trans="fadeblack",
        trans_dur=0.75,
        motion="push_in",
        person_safe=True,
        card_theme="warm_slate",
        exposure=AUTUMN_GRADE,
    ),
]


PROJECT = ThemeProject(
    theme_id="hokkaido_autumn_2017",
    title_main="北海道・秋色巡禮",
    title_sub="SAPPORO · HOHEIKYO · EASTERN LAKES  ·  OCT 2017",
    outro_text="HOKKAIDO AUTUMN  ·  OCTOBER 2017",
    intro_dim_alpha=0.40,
    intro_dim_fade_out_start=3.6,
    title_fade_out_start=3.6,
    bar_h=0,
    caption_bg_alpha=225,
    caption_font_scale=1.26,
    outro_dur_sec=6.8,
    fade_out_sec=2.6,
    source_dir=PHOTO_STAGE_DIR,
    music_dir=DEFAULT_MUSIC_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    editions={
        "full": EditionSpec(
            name="2017 北海道賞楓・道央銀杏與道東三湖紀實（完整雙樂章版）",
            output_stem="hokkaido-autumn-2017-full",
            clips=FULL_CLIPS,
            bgm_tracks=[ph("hokkaido_2act_score.wav")],
            bgm_mode="single",
            bgm_start=0.0,
            bgm_loudnorm=False,
            ambient_volume="0.00",
            bgm_fade_out_sec=3.50,
            bgm_fade_out_curve="log",
            youtube=YouTubePublishSpec(
                title="2017 北海道賞楓紀實｜Hokkaido Autumn 4K｜北海道紅葉の旅（豐平峽・支笏湖・阿寒湖・摩周湖・屈斜路湖）",
                description=(
                    "【正體中文】\n"
                    "2017 年 10 月 15 日至 21 日，從道央一路深入道東三湖的北海道深秋賞楓紀實。\n"
                    "• 第一樂章｜道央秋韻：北海道大學金黃銀杏並木、大通公園與中島公園紅葉、藻岩山金色雲海夕陽、豐平峽水庫 4K 空拍與支笏湖足湯楓紅。\n"
                    "• 第二樂章｜道東三湖：阿寒湖暮色碼頭小貓與 4K 藍調縮時、金色日出空拍與晨霧倒影、摩周湖「摩周藍」、神の子池、オンネトー、屈斜路湖與美幌峠 4K 空拍，以及濃霧紅橋與乾杯終章。\n"
                    "\n---\n\n"
                    "【English】\n"
                    "October 15–21, 2017: A 4K autumn foliage travel documentary across Hokkaido, from Sapporo's golden ginkgo avenue, Odori & Nakajima Park, Mt. Moiwa sunset, Hoheikyo Dam 4K aerials, and Lake Shikotsu to Eastern Hokkaido's iconic caldera lakes—Lake Akan (4K blue-hour timelapse & golden sunrise aerials), Lake Mashu ('Mashu Blue'), Kaminoko Pond, Onneto, Lake Kussharo, and Bihoro Pass.\n"
                    "\n---\n\n"
                    "【日本語】\n"
                    "2017年10月15日〜21日、道央から道東三湖へと巡る北海道の紅葉紀行（4Kドローン空撮・タイムラプス・写真記録）。\n"
                    "• 第一楽章｜道央の秋：北海道大学の黄金のイチョウ並木、大通公園・中島公園の紅葉、藻岩山の夕景、豊平峡ダムの4K空撮、支笏湖の紅葉と足湯。\n"
                    "• 第二楽章｜道東三湖：阿寒湖の夕暮れと4Kブルーアワー・タイムラプス、朝霧とご来光の空撮、神秘の「摩周ブルー」摩周湖、神の子池、オンネトー、屈斜路湖と美幌峠の絶景空撮、そして朝霧の阿寒湖から旅の乾杯へ。"
                ),
                tags=[
                    "北海道賞楓",
                    "Hokkaido Autumn",
                    "北海道紅葉",
                    "豐平峽",
                    "豊平峡ダム",
                    "支笏湖",
                    "阿寒湖",
                    "摩周湖",
                    "屈斜路湖",
                    "美幌峠",
                    "神の子池",
                    "北海道大學銀杏",
                    "4K空拍",
                    "旅遊紀錄片",
                    "4K Travel Documentary",
                ],
                category_id="19",
                default_language="zh-Hant",
                privacy_status="private",
                thumbnail_filename="YT縮圖_2017北海道賞楓紀實.jpg",
                recording_date="2017-10-19",
            ),
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_2017北海道賞楓紀實.jpg",
            src_file=ph("10-19_akan_mirror_maple.jpg"),
            timestamp=0.0,
            hdr=False,
            badge="HOKKAIDO AUTUMN  ·  4K AERIAL",
            main_title="北海道秋色巡禮",
            sub_title="2017 豐平峽・支笏湖・道東三湖賞楓紀實",
            en_footer="SAPPORO · HOHEIKYO · AKAN · KUSSHARO  ·  2017",
            accent_rgba=(232, 92, 58, 255),  # 楓葉緋紅配色
            use_mincho=True,
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
