#!/usr/bin/env python3
"""
主題專案檔：2026 白馬八方池賞楓／賞雪 (projects/hakuba_happo_2026.py)
收錄 4 種片長版本（short 83s 終極電影版 / A 3分10秒 / B 5分13秒雙樂章 / C 8分15秒 Slow TV）
與 4 張專屬 1920x1080 YouTube 縮圖設定。

執行方式：
  .venv/bin/python projects/hakuba_happo_2026.py --edition short
  .venv/bin/python projects/hakuba_happo_2026.py --edition all --thumbnails --clean-cache
  .venv/bin/python projects/hakuba_happo_2026.py --only-thumbnails
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from cinematic_render_engine import EditionSpec, ThemeProject, ThumbnailSpec, clip, run_theme_cli

DEFAULT_SSD = Path(os.environ.get("VIDEO_SOURCE_DIR", "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/10-29/八白馬方池影片素材"))
DEFAULT_OUTPUT_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", str(Path.home() / "Movies")))
PARALLAX_INTRO_15S = DEFAULT_OUTPUT_DIR / "hakuba-happo-parallax-intro-15s-4k.mp4"
PARALLAX_INTRO_29S = DEFAULT_OUTPUT_DIR / "hakuba-happo-parallax-intro-29s-4k.mp4"

# 1. 終極電影版 (83 秒導演精剪版，23 段分鏡)
SHORT_CLIPS = [
    clip("IMG_5212.MOV", 0.0, 5.5, hdr=True),
    clip("IMG_5223.MOV", 0.0, 3.5, hdr=True),
    clip("IMG_5225.MOV", 0.0, 3.5, hdr=True),

    clip("IMG_5227.MOV", 10.5, 3.5, hdr=True, trans="fade"),
    clip("IMG_5231.MOV", 0.0, 3.5, hdr=True),
    clip("IMG_5232.MOV", 0.0, 2.2, hdr=True),
    clip("IMG_5243.MOV", 15.5, 3.5, hdr=True, zoom=True),
    clip("IMG_5270.MOV", 16.5, 2.2, hdr=True),
    clip("IMG_5274.MOV", 10.5, 2.2, hdr=True),

    clip("IMG_5252.MOV", 2.5, 4.5, hdr=True, trans="fade", caption=("八方尾根  |  HAPPO-ONE RIDGE", 3.5)),
    clip("DJI_20261029075800_0003_D.MP4", 119.0, 4.0, zoom=True),
    clip("DJI_20261029080135_0004_D.MP4", 70.5, 4.0),
    clip("DJI_20261029080635_0005_D.MP4", 0.0, 3.5),
    clip("DJI_20261029080635_0005_D.MP4", 39.0, 3.5),
    clip("DJI_20261029081108_0006_D.MP4", 203.0, 3.5),  # 石塚前幫外國山友拍照
    clip("DJI_20261029081935_0007_D.MP4", 160.0, 4.0),

    clip("DJI_20261029084106_0009_D.MP4", 125.0, 3.5, trans="fadeblack", exposure="eq=gamma=1.12:brightness=0.03"),
    clip("IMG_5327.MOV", 0.0, 4.5, hdr=True, trans="fade", zoom=True, exposure="eq=brightness=-0.04", caption=("八方池  |  2,060M", 4.0)),
    clip("DJI_20261029084855_0010_D.MP4", 0.0, 4.5, trans="fade", zoom=True, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("IMG_5327.MOV", 8.5, 4.5, hdr=True, zoom=True, exposure="eq=brightness=-0.04"),
    clip("DJI_20261029084855_0010_D.MP4", 8.0, 3.5, exposure="eq=gamma=1.12:brightness=0.03"),

    clip("DJI_20261029093150_0011_D.MP4", 2.5, 2.2, trans="fadeblack"),
    clip("DJI_20261029111720_0013_D.MP4", 2.0, 8.0, trans="fade", zoom=True, base_scale=1.15, crop_down=True),
]

# 2. 方案 A：3 分鐘完整敘事微電影版 (46 段分鏡)
PLAN_A_CLIPS = [
    clip("IMG_5212.MOV", 0.0, 5.5, hdr=True),
    clip("IMG_5223.MOV", 0.0, 4.0, hdr=True),
    clip("IMG_5223.MOV", 11.0, 3.0, hdr=True),
    clip("IMG_5225.MOV", 0.0, 3.5, hdr=True),

    clip("IMG_5227.MOV", 10.5, 3.5, hdr=True, trans="fade", caption=("兎平・黒菱平  |  ALPINE LIFTS  1,680M", 3.5)),
    clip("IMG_5231.MOV", 0.0, 3.5, hdr=True),
    clip("IMG_5232.MOV", 0.0, 2.5, hdr=True),
    clip("IMG_5243.MOV", 3.0, 3.5, hdr=True),
    clip("IMG_5243.MOV", 14.5, 4.0, hdr=True, zoom=True),
    clip("IMG_5270.MOV", 16.5, 2.5, hdr=True),
    clip("IMG_5274.MOV", 10.5, 2.5, hdr=True),

    clip("IMG_5252.MOV", 2.0, 4.5, hdr=True, trans="fade", caption=("八方尾根自然研究路  |  HAPPO-ONE RIDGE  1,830M", 4.0)),
    clip("DJI_20261029075800_0003_D.MP4", 0.0, 4.0),
    clip("DJI_20261029075800_0003_D.MP4", 21.0, 4.5),
    clip("DJI_20261029075800_0003_D.MP4", 84.0, 4.0),
    clip("DJI_20261029075800_0003_D.MP4", 118.0, 4.5, zoom=True),
    clip("DJI_20261029080135_0004_D.MP4", 0.0, 4.0),
    clip("DJI_20261029080135_0004_D.MP4", 70.0, 4.5),
    clip("DJI_20261029080635_0005_D.MP4", 0.0, 3.5),
    clip("DJI_20261029080635_0005_D.MP4", 38.5, 4.0),
    clip("DJI_20261029080635_0005_D.MP4", 100.0, 4.0),
    clip("DJI_20261029081108_0006_D.MP4", 91.0, 4.0),
    clip("DJI_20261029081108_0006_D.MP4", 202.5, 4.0),
    clip("DJI_20261029081108_0006_D.MP4", 248.0, 4.5),
    clip("DJI_20261029081108_0006_D.MP4", 299.0, 4.5),
    clip("DJI_20261029081935_0007_D.MP4", 52.0, 4.0),
    clip("DJI_20261029081935_0007_D.MP4", 118.0, 4.5),
    clip("DJI_20261029081935_0007_D.MP4", 159.5, 4.5, zoom=True),
    clip("DJI_20261029082949_0008_D.MP4", 15.0, 4.0),
    clip("DJI_20261029082949_0008_D.MP4", 191.0, 4.5),
    clip("DJI_20261029082949_0008_D.MP4", 239.0, 4.0),
    clip("DJI_20261029082949_0008_D.MP4", 368.0, 4.5),

    clip("DJI_20261029084106_0009_D.MP4", 124.5, 4.0, trans="fadeblack", exposure="eq=gamma=1.12:brightness=0.03"),
    clip("IMG_5327.MOV", 0.0, 5.5, hdr=True, trans="fade", zoom=True, exposure="eq=brightness=-0.04", caption=("白馬八方池  |  HAPPO-IKE POND  2,060M", 4.5)),
    clip("DJI_20261029084855_0010_D.MP4", 0.0, 5.5, trans="fade", zoom=True, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("IMG_5327.MOV", 8.0, 5.5, hdr=True, zoom=True, exposure="eq=brightness=-0.04"),
    clip("DJI_20261029084855_0010_D.MP4", 8.0, 4.5, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("DJI_20261029084855_0010_D.MP4", 177.0, 4.5, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("DJI_20261029084855_0010_D.MP4", 256.0, 4.5, exposure="eq=gamma=1.12:brightness=0.03"),

    clip("DJI_20261029093150_0011_D.MP4", 2.0, 3.5, trans="fadeblack", caption=("北阿爾卑斯秋色歸途  |  AUTUMN DESCENT", 3.5)),
    clip("DJI_20261029093257_0012_D.MP4", 98.0, 4.0),
    clip("DJI_20261029093257_0012_D.MP4", 205.0, 4.5),
    clip("DJI_20261029131159_0014_D.MP4", 55.0, 4.0, trans="fade"),
    clip("DJI_20261029131159_0014_D.MP4", 153.0, 4.0),
    clip("DJI_20261029131159_0014_D.MP4", 393.0, 3.5),
    clip("DJI_20261029111720_0013_D.MP4", 2.0, 10.0, trans="fade", zoom=True, base_scale=1.15, crop_down=True),
]

# 3. 方案 B：5 分鐘雙樂章「動靜交織」紀實版 (64 段分鏡)
PLAN_B_CLIPS = [
    clip("IMG_5212.MOV", 0.0, 6.0, hdr=True),
    clip("IMG_5212.MOV", 6.5, 4.5, hdr=True),
    clip("IMG_5223.MOV", 0.0, 4.5, hdr=True),
    clip("IMG_5223.MOV", 11.0, 4.5, hdr=True),
    clip("IMG_5225.MOV", 0.0, 4.5, hdr=True),

    clip("IMG_5227.MOV", 0.0, 4.0, hdr=True, trans="fade", caption=("第一章 · 啟程白馬八方  |  CHAPTER I · THE ASCENT", 4.0)),
    clip("IMG_5227.MOV", 10.5, 4.5, hdr=True),
    clip("IMG_5231.MOV", 0.0, 4.5, hdr=True),
    clip("IMG_5232.MOV", 0.0, 3.5, hdr=True),
    clip("IMG_5238.MOV", 12.0, 3.5, hdr=True),
    clip("IMG_5243.MOV", 3.0, 4.5, hdr=True),
    clip("IMG_5243.MOV", 14.0, 5.0, hdr=True, zoom=True),
    clip("IMG_5270.MOV", 16.0, 3.5, hdr=True),
    clip("IMG_5274.MOV", 10.0, 3.5, hdr=True),

    clip("IMG_5252.MOV", 2.0, 5.5, hdr=True, trans="fade", caption=("八方尾根自然研究路  |  HAPPO-ONE RIDGE  1,830M", 4.0)),
    clip("IMG_5252.MOV", 14.0, 4.5, hdr=True),
    clip("DJI_20261029075800_0003_D.MP4", 0.0, 4.5),
    clip("DJI_20261029075800_0003_D.MP4", 21.0, 5.0),
    clip("DJI_20261029075800_0003_D.MP4", 84.0, 4.5),
    clip("DJI_20261029075800_0003_D.MP4", 117.5, 5.0, zoom=True),
    clip("DJI_20261029080135_0004_D.MP4", 0.0, 4.5),
    clip("DJI_20261029080135_0004_D.MP4", 34.0, 4.0),
    clip("DJI_20261029080135_0004_D.MP4", 69.5, 5.0),
    clip("DJI_20261029080635_0005_D.MP4", 0.0, 4.5),
    clip("DJI_20261029080635_0005_D.MP4", 9.0, 4.5),
    clip("DJI_20261029080635_0005_D.MP4", 38.0, 5.0),
    clip("DJI_20261029080635_0005_D.MP4", 75.0, 4.5),
    clip("DJI_20261029080635_0005_D.MP4", 100.0, 5.0),
    clip("DJI_20261029081108_0006_D.MP4", 33.0, 4.5),
    clip("DJI_20261029081108_0006_D.MP4", 91.0, 5.0),
    clip("DJI_20261029081108_0006_D.MP4", 202.0, 5.0),

    clip("DJI_20261029081108_0006_D.MP4", 248.0, 5.5, trans="fadeblack", caption=("第二章 · 雲上雪嶺與八方池  |  CHAPTER II · HAPPO-IKE 2,060M", 4.5)),
    clip("DJI_20261029081108_0006_D.MP4", 299.0, 5.5, zoom=True),
    clip("DJI_20261029081935_0007_D.MP4", 17.0, 4.5),
    clip("DJI_20261029081935_0007_D.MP4", 52.0, 5.0),
    clip("DJI_20261029081935_0007_D.MP4", 118.0, 5.5),
    clip("DJI_20261029081935_0007_D.MP4", 159.0, 5.5, zoom=True),
    clip("DJI_20261029081935_0007_D.MP4", 188.0, 4.5),
    clip("DJI_20261029081935_0007_D.MP4", 253.0, 5.0),
    clip("DJI_20261029082949_0008_D.MP4", 15.0, 4.5),
    clip("DJI_20261029082949_0008_D.MP4", 126.0, 4.5),
    clip("DJI_20261029082949_0008_D.MP4", 191.0, 5.0),
    clip("DJI_20261029082949_0008_D.MP4", 239.0, 5.0),
    clip("DJI_20261029082949_0008_D.MP4", 292.0, 5.0),
    clip("DJI_20261029082949_0008_D.MP4", 368.0, 5.5),
    clip("DJI_20261029082949_0008_D.MP4", 418.0, 4.5),

    clip("DJI_20261029084106_0009_D.MP4", 124.0, 5.5, trans="fadeblack", exposure="eq=gamma=1.12:brightness=0.03"),
    clip("IMG_5327.MOV", 0.0, 6.5, hdr=True, trans="fade", zoom=True, exposure="eq=brightness=-0.04", caption=("白馬八方池  |  HAPPO-IKE POND  2,060M", 4.5)),
    clip("DJI_20261029084855_0010_D.MP4", 0.0, 6.5, trans="fade", zoom=True, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("IMG_5327.MOV", 7.5, 6.5, hdr=True, zoom=True, exposure="eq=brightness=-0.04"),
    clip("DJI_20261029084855_0010_D.MP4", 8.0, 5.5, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("DJI_20261029084855_0010_D.MP4", 177.0, 5.0, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("DJI_20261029084855_0010_D.MP4", 256.0, 5.0, exposure="eq=gamma=1.12:brightness=0.03"),

    clip("DJI_20261029093150_0011_D.MP4", 1.5, 4.5, trans="fadeblack", caption=("北阿爾卑斯秋色歸途  |  AUTUMN VALLEY DESCENT", 4.0)),
    clip("DJI_20261029093257_0012_D.MP4", 19.0, 4.5),
    clip("DJI_20261029093257_0012_D.MP4", 98.0, 5.0),
    clip("DJI_20261029093257_0012_D.MP4", 125.0, 4.5),
    clip("DJI_20261029093257_0012_D.MP4", 204.0, 5.5),
    clip("DJI_20261029131159_0014_D.MP4", 55.0, 5.0, trans="fade"),
    clip("DJI_20261029131159_0014_D.MP4", 153.0, 5.0),
    clip("DJI_20261029131159_0014_D.MP4", 222.0, 4.5),
    clip("DJI_20261029131159_0014_D.MP4", 317.0, 4.5),
    clip("DJI_20261029131159_0014_D.MP4", 393.0, 4.5),
    clip("DJI_20261029111720_0013_D.MP4", 2.0, 14.0, trans="fade", zoom=True, base_scale=1.15, crop_down=True),
]

# 4. 方案 C：8 分鐘沉浸式家庭完整紀念版 Slow TV (71 段長鏡頭)
PLAN_C_CLIPS = [
    clip("IMG_5212.MOV", 0.0, 6.0, hdr=True),
    clip("IMG_5212.MOV", 6.0, 6.0, hdr=True, caption=("第一章 · 白馬八方駅  |  HAPPO GONDOLA  770M → 1,400M", 4.5)),
    clip("IMG_5223.MOV", 0.0, 7.0, hdr=True),
    clip("IMG_5223.MOV", 10.0, 7.5, hdr=True),
    clip("IMG_5225.MOV", 0.0, 8.0, hdr=True),

    clip("IMG_5227.MOV", 0.0, 7.0, hdr=True, trans="fade", caption=("第二章 · 兎平・黒菱平  |  ALPINE LIFTS  1,400M → 1,830M", 4.5)),
    clip("IMG_5227.MOV", 10.0, 8.5, hdr=True),
    clip("IMG_5231.MOV", 0.0, 6.5, hdr=True),
    clip("IMG_5231.MOV", 19.0, 6.5, hdr=True),
    clip("IMG_5232.MOV", 0.0, 6.5, hdr=True),
    clip("IMG_5238.MOV", 11.0, 7.5, hdr=True),
    clip("IMG_5243.MOV", 2.0, 7.0, hdr=True),
    clip("IMG_5243.MOV", 11.5, 7.5, hdr=True, zoom=True),
    clip("IMG_5270.MOV", 15.0, 6.5, hdr=True),
    clip("IMG_5274.MOV", 9.5, 6.5, hdr=True),

    clip("IMG_5252.MOV", 1.5, 7.5, hdr=True, trans="fade", caption=("第三章 · 八方尾根自然研究路  |  HAPPO-ONE TRAIL  1,830M", 4.5)),
    clip("IMG_5252.MOV", 12.5, 7.5, hdr=True),
    clip("DJI_20261029075800_0003_D.MP4", 0.0, 6.5),
    clip("DJI_20261029075800_0003_D.MP4", 20.0, 7.5),
    clip("DJI_20261029075800_0003_D.MP4", 83.0, 6.5),
    clip("DJI_20261029075800_0003_D.MP4", 114.5, 8.0, zoom=True),
    clip("DJI_20261029080135_0004_D.MP4", 0.0, 6.5),
    clip("DJI_20261029080135_0004_D.MP4", 33.0, 6.0),
    clip("DJI_20261029080135_0004_D.MP4", 52.0, 6.0),
    clip("DJI_20261029080135_0004_D.MP4", 68.0, 7.0),
    clip("DJI_20261029080635_0005_D.MP4", 0.0, 6.5),
    clip("DJI_20261029080635_0005_D.MP4", 8.0, 6.5),
    clip("DJI_20261029080635_0005_D.MP4", 37.0, 7.0),
    clip("DJI_20261029080635_0005_D.MP4", 74.0, 6.5),
    clip("DJI_20261029080635_0005_D.MP4", 99.0, 7.5),
    clip("DJI_20261029081108_0006_D.MP4", 32.0, 6.5),
    clip("DJI_20261029081108_0006_D.MP4", 59.0, 6.5),
    clip("DJI_20261029081108_0006_D.MP4", 90.0, 7.0),
    clip("DJI_20261029081108_0006_D.MP4", 200.5, 7.0),
    clip("DJI_20261029081108_0006_D.MP4", 246.5, 7.5),
    clip("DJI_20261029081108_0006_D.MP4", 297.5, 7.5, zoom=True),
    clip("DJI_20261029081935_0007_D.MP4", 16.0, 6.5),
    clip("DJI_20261029081935_0007_D.MP4", 51.0, 7.0),
    clip("DJI_20261029081935_0007_D.MP4", 116.5, 7.5),
    clip("DJI_20261029081935_0007_D.MP4", 157.5, 7.5, zoom=True),
    clip("DJI_20261029081935_0007_D.MP4", 187.0, 6.5),
    clip("DJI_20261029081935_0007_D.MP4", 252.0, 7.0),
    clip("DJI_20261029081935_0007_D.MP4", 275.0, 6.5),
    clip("DJI_20261029082949_0008_D.MP4", 14.0, 6.5),
    clip("DJI_20261029082949_0008_D.MP4", 125.0, 6.5),
    clip("DJI_20261029082949_0008_D.MP4", 190.0, 7.0),
    clip("DJI_20261029082949_0008_D.MP4", 238.0, 7.0),
    clip("DJI_20261029082949_0008_D.MP4", 291.0, 7.0),
    clip("DJI_20261029082949_0008_D.MP4", 367.0, 7.5),
    clip("DJI_20261029082949_0008_D.MP4", 417.0, 6.5),

    clip("DJI_20261029084106_0009_D.MP4", 122.5, 7.5, trans="fadeblack", exposure="eq=gamma=1.12:brightness=0.03"),
    clip("IMG_5327.MOV", 0.0, 7.0, hdr=True, trans="fade", zoom=True, exposure="eq=brightness=-0.04", caption=("第四章 · 白馬八方池  |  HAPPO-IKE POND  2,060M", 5.0)),
    clip("DJI_20261029084855_0010_D.MP4", 0.0, 7.5, trans="fade", zoom=True, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("IMG_5327.MOV", 7.0, 7.5, hdr=True, zoom=True, exposure="eq=brightness=-0.04"),
    clip("DJI_20261029084855_0010_D.MP4", 7.5, 7.0, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("DJI_20261029084855_0010_D.MP4", 176.0, 6.5, exposure="eq=gamma=1.12:brightness=0.03"),
    clip("DJI_20261029084855_0010_D.MP4", 255.0, 6.5, exposure="eq=gamma=1.12:brightness=0.03"),

    clip("DJI_20261029093150_0011_D.MP4", 0.5, 6.5, trans="fadeblack", caption=("終章 · 北阿爾卑斯秋色歸途  |  NORTHERN ALPS PANORAMA", 4.5)),
    clip("DJI_20261029093150_0011_D.MP4", 14.0, 6.5),
    clip("DJI_20261029093257_0012_D.MP4", 18.0, 6.5),
    clip("DJI_20261029093257_0012_D.MP4", 73.0, 6.5),
    clip("DJI_20261029093257_0012_D.MP4", 97.0, 7.0),
    clip("DJI_20261029093257_0012_D.MP4", 124.0, 6.5),
    clip("DJI_20261029093257_0012_D.MP4", 203.0, 7.0),
    clip("DJI_20261029131159_0014_D.MP4", 54.0, 6.5, trans="fade"),
    clip("DJI_20261029131159_0014_D.MP4", 113.0, 6.5),
    clip("DJI_20261029131159_0014_D.MP4", 152.0, 7.0),
    clip("DJI_20261029131159_0014_D.MP4", 221.0, 6.5),
    clip("DJI_20261029131159_0014_D.MP4", 316.0, 6.5),
    clip("DJI_20261029131159_0014_D.MP4", 392.0, 6.5),
    clip("DJI_20261029111720_0013_D.MP4", 2.0, 18.0, trans="fade", zoom=True, base_scale=1.15, crop_down=True),
]

ACOUSTIC_01 = "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/Inspiring and Uplifting Acoustic Travel Upbeat Background_01.WAV"
ACOUSTIC_02 = "audiojungle-19693768-inspiring-and-uplifting-acoustic-travel/Inspiring and Uplifting Acoustic Travel Upbeat Background_02.WAV"
THE_FOLK = "audiojungle-19194476-the-folk/The Folk.wav"
INDIE_FOLK = "audiojungle-26423410-inspiring-indie-folk/1. Inspiring Folk - Main version.mp3"
CELLO_PIANO = "Emotional Inspiring Cello & Piano/Emotional Inspiring Cello & Piano Full Version.wav"

PROJECT = ThemeProject(
    theme_id="hakuba_happo_2026",
    source_dir=DEFAULT_SSD,
    music_dir=Path.home() / "Music" / "audiojungle",
    output_dir=DEFAULT_OUTPUT_DIR,
    title_main="八方池 · 雲上秋色",
    title_sub="HAPPO-IKE, HAKUBA  |  2,060M",
    outro_text="HAKUBA, NAGANO  ·  OCTOBER 2026",
    editions={
        "short": EditionSpec(
            name="終極電影版 (83秒導演精剪 + 2.5D視差序章)",
            output_stem="2026_白馬八方池賞楓_終極電影版",
            clips=SHORT_CLIPS,
            bgm_mode="single",
            bgm_tracks=[ACOUSTIC_01],
            ambient_volume="0.08",
            custom_intro_video=PARALLAX_INTRO_15S,
            custom_intro_trans="fadeblack",
            custom_intro_trans_dur=0.60,
            custom_intro_skip_title=True,
        ),
        "A": EditionSpec(
            name="方案 A：3分鐘完整敘事微電影版 (+ 2.5D視差序章)",
            output_stem="2026_白馬八方池賞楓_方案A_3分鐘完整敘事版",
            clips=PLAN_A_CLIPS,
            bgm_mode="chain",
            bgm_tracks=[ACOUSTIC_01, ACOUSTIC_02, THE_FOLK],
            ambient_volume="0.08",
            custom_intro_video=PARALLAX_INTRO_29S,
            custom_intro_trans="fadeblack",
            custom_intro_trans_dur=0.60,
            custom_intro_skip_title=True,
        ),
        "B": EditionSpec(
            name="方案 B：5分鐘雙樂章紀實版 (+ 2.5D視差序章)",
            output_stem="2026_白馬八方池賞楓_方案B_5分鐘雙樂章紀實版",
            clips=PLAN_B_CLIPS,
            bgm_mode="two_chapter",
            bgm_tracks=[ACOUSTIC_01, THE_FOLK, CELLO_PIANO],
            ambient_volume="0.12",
            chapter2_keyword="第二章",
            custom_intro_video=PARALLAX_INTRO_29S,
            custom_intro_trans="fadeblack",
            custom_intro_trans_dur=0.60,
            custom_intro_skip_title=True,
        ),
        "C": EditionSpec(
            name="方案 C：8分鐘沉浸式家庭完整紀念版 (+ 2.5D視差序章)",
            output_stem="2026_白馬八方池賞楓_方案C_7分半完整紀念版",
            clips=PLAN_C_CLIPS,
            bgm_mode="chain",
            bgm_tracks=[ACOUSTIC_01, THE_FOLK, INDIE_FOLK, CELLO_PIANO],
            ambient_volume="0.16",
            custom_intro_video=PARALLAX_INTRO_29S,
            custom_intro_trans="fadeblack",
            custom_intro_trans_dur=0.60,
            custom_intro_skip_title=True,
        ),
    },
    thumbnails=[
        ThumbnailSpec(
            output_filename="YT縮圖_1_終極電影版.jpg",
            src_file="IMG_5327.MOV",
            timestamp=10.5,
            hdr=True,
            badge="4K 60P  ·  CINEMATIC EDITION",
            main_title="白馬八方池賞雪",
            sub_title="2,060M 北阿爾卑斯天空之鏡",
            en_footer="HAPPO-IKE, HAKUBA  |  FIRST SNOW 2026",
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_2_方案A_3分鐘完整敘事版.jpg",
            src_file="DJI_20261029084855_0010_D.MP4",
            timestamp=2.0,
            hdr=False,
            badge="4K 60P  ·  完整敘事微電影",
            main_title="白馬八方池賞雪",
            sub_title="從金黃秋谷走入雪白仙境",
            en_footer="EXTENDED STORY CUT  |  HAKUBA 2,060M",
            use_mincho=False,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_3_方案B_5分鐘雙樂章紀實版.jpg",
            src_file="DJI_20261029081935_0007_D.MP4",
            timestamp=161.5,
            hdr=False,
            badge="4K 60P  ·  雙樂章紀實電影",
            main_title="白馬八方池賞雪",
            sub_title="雲上雪嶺 · 初雪覆蓋的北阿爾卑斯",
            en_footer="TWO-CHAPTER DOCUMENTARY  |  HAPPO-ONE TRAIL",
            use_mincho=True,
        ),
        ThumbnailSpec(
            output_filename="YT縮圖_4_方案C_8分鐘完整紀念版.jpg",
            src_file="DJI_20261029111720_0013_D.MP4",
            timestamp=5.0,
            hdr=False,
            badge="4K 60P  ·  SLOW TV 完整全紀錄",
            main_title="白馬八方池賞雪全紀錄",
            sub_title="770M → 2,060M 沉浸式長鏡頭",
            en_footer="HAKUBA, NAGANO  ·  OCTOBER 2026",
            use_mincho=False,
            crop_sky=True,
            inpaint_spots=[(1130, 114, 22), (1195, 118, 22), (1415, 128, 20)],
        ),
    ],
)

if __name__ == "__main__":
    run_theme_cli(PROJECT)
