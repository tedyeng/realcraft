# ReelCraft — Apple Silicon 旅遊微電影與短影音自動剪輯引擎（v2.1.0）

**ReelCraft** 為 macOS Apple Silicon 專用的**主題驅動高召回挑片、縮圖聯絡表視覺排雷、電影感調色包裝與多格式版本（16:9 橫式電影／敘事／雙樂章／Slow TV 版 ＋ 9:16 直式 IG Reels / YouTube Shorts 短影音）自動生成框架**。

> 版本變更紀錄請見 **[CHANGELOG.md](./CHANGELOG.md)**（目前版本：`v2.1.0`）。

核心引擎與具體影片主題完全解耦：
- **通用核心引擎**：
  - `auto_highlight_edit.py`（階段一多路高召回分析 `--recall-pool`、橫／直向 HDR 三聯格聯絡表與一鍵 `--theme` 策展入口）
  - `theme_slot_curator.py`（階段 1B Gemini Vision 看菜開槽位策展與安全護欄 `_draft.py` 生成器）
  - `cinematic_render_engine.py`（階段二橫式 4K/720p 與直式 4K/1080p Reels 算圖及封面／YouTube 縮圖引擎）
  - `gpx_map_outro.py`（GPX 軌跡動態地圖片尾生成器）
- **獨立主題檔案**：每一趟旅程或影片主題各自擁有獨立的 `projects/<theme_id>.py` 設定檔與 `docs/themes/<theme_id>_timeline.md` 時間軸紀錄檔。

---

## 📚 完整技術與導演經驗文件庫（`docs/`）

1. **[docs/01-workflow-and-curation.md](./docs/01-workflow-and-curation.md) — 兩階段智慧挑片與視覺排雷標準流程**
   - VideoToolbox 480p 降採樣雙指標演算法（光流穩定度 60%＋清晰度/色彩 40%）、手機 vs. 相機跨時區 UTC `creation_time` 校準鐵律、縮圖聯絡表（Contact Sheet）視覺排雷法。
2. **[docs/02-ffmpeg9-apple-silicon-guide.md](./docs/02-ffmpeg9-apple-silicon-guide.md) — Apple Silicon 硬體加速與 FFmpeg 9.0 避坑指南**
   - Homebrew FFmpeg 9.0+ 三大差異解法（無 `zscale` 下 iPhone HLG 轉 Rec.709 最佳公式與實測數據、無 `drawtext` 下 Pillow 4K 透明圖卡架構、移除 `-filter_complex_script` 應對）、四大 Crash 防呆鐵律與「硬切場景區塊無損秒合」高速算圖架構。
3. **[docs/03-cinematic-design-and-editions.md](./docs/03-cinematic-design-and-editions.md) — 電影感視覺包裝、四種片長敘事架構與配樂混音設計**
   - 2.39:1 院線遮幅濾鏡順序鐵律、片頭前 5.5s 背景微壓暗 25% 漸回、底部黑邊內置中地點小標（`y=2002`）、定點 3% 緩慢數位推進、跨設備曝光平衡、4 種標準片長版本（`short` / `A` / `B` / `C`）與配樂混音架構。
4. **[docs/04-youtube-publishing-and-thumbnails.md](./docs/04-youtube-publishing-and-thumbnails.md) — YouTube 發布文案、自動章節與高點擊率縮圖製作指南**
   - 自動章節時間軸（Chapters）精準計算公式、`1920×1080` 滿版 16:9 縮圖排版規範與 OpenCV `cv2.inpaint` 天空反光點無痕修除技巧。
5. **[docs/05-prompt-templates.md](./docs/05-prompt-templates.md) — 未來新旅程「一鍵開工」萬用提示詞範本庫**
   - 收錄「新增主題並製作 80–95 秒終極電影版」、「一鍵擴充三種長片版本（A/B/C）」、「一鍵產出 YouTube 章節文案＋專屬縮圖」與「4 秒無損換配樂」四大即貼即用範本。
6. **[docs/06-v2-workflow-upgrade-plan.md](./docs/06-v2-workflow-upgrade-plan.md) — ReelCraft v2.0 六大工作流與引擎全面升級計劃書**
   - 詳述「首/中/尾三聯格膠卷排雷」、「鼓點錨點 `beat_anchor` 自動對拍与 `--detect-beats`」、「緊密字卡裁切 (Tight Bounding-Box Overlay) 與 `--preview` 秒級預覽」、「首尾文字區背景亮度自動感知壓暗」、「分鏡 ASMR 原音權重與 BGM 自動閃避 (Auto Ducking)」及「`pan_x`/`pan_y` 連續構圖與 `--sync-doc` 章節自動同步」。

### 🗺 已完成之影片主題個案（`projects/` & `docs/themes/`）
- **2026 白馬八方池賞雪／賞楓**：
  - 腳本設定：[projects/hakuba_happo_2026.py](./projects/hakuba_happo_2026.py)
  - 個案文件與 YouTube 四版本文案：[docs/themes/hakuba_happo_2026.md](./docs/themes/hakuba_happo_2026.md)
- **2026 白馬大橋日出 · 白馬三山晨光鎏金**：
  - 腳本設定：[projects/hakuba_ohashi_2026.py](./projects/hakuba_ohashi_2026.py)
  - 個案文件與 YouTube 文案：[docs/themes/hakuba_ohashi_2026.md](./docs/themes/hakuba_ohashi_2026.md)
- **2026 東京深大寺 · 秋日古剎（9:16 直式 Reels / Shorts）**：
  - 腳本設定：[projects/jindaiji_2026_reel.py](./projects/jindaiji_2026_reel.py)
  - 個案文件與 Reels / Shorts 文案：[docs/themes/jindaiji_2026_reel.md](./docs/themes/jindaiji_2026_reel.md)
- **2026 東京神代植物公園 · 秋日玫瑰與熱帶大溫室（9:16 直式 Reels / Shorts）**：
  - 腳本設定：[projects/jindai_botanical_2026_reel.py](./projects/jindai_botanical_2026_reel.py)
  - 個案文件與 Reels / Shorts 文案：[docs/themes/jindai_botanical_2026_reel.md](./docs/themes/jindai_botanical_2026_reel.md)
- **2026 國營昭和記念公園 · 金秋銀杏微電影（16:9 橫式 4K 2.0:1）**：
  - 腳本設定：[projects/showa_kinen_2026.py](./projects/showa_kinen_2026.py)
  - 個案文件與 YouTube 文案：[docs/themes/showa_kinen_2026.md](./docs/themes/showa_kinen_2026.md)
- **2026 國營昭和記念公園 · 金秋銀杏（9:16 直式 Reels / Shorts）**：
  - 腳本設定：[projects/showa_kinen_2026_reel.py](./projects/showa_kinen_2026_reel.py)
  - 個案文件與 Reels / Shorts 文案：[docs/themes/showa_kinen_2026_reel.md](./docs/themes/showa_kinen_2026_reel.md)
- **2026 長野戶隱神社 · 霧雨神木與手打蕎麥職人（16:9 橫式 4K 2.0:1）**：
  - 腳本設定：[projects/togakushi_2026.py](./projects/togakushi_2026.py)
  - 個案文件與 YouTube 文案：[docs/themes/togakushi_2026.md](./docs/themes/togakushi_2026.md)
- **新主題起始範本**：
  - 範本腳本：[projects/theme_template.py](./projects/theme_template.py)

---

## 🗂 專案目錄結構

```text
reelcraft/
├── README.md                          # 專案總覽與快速導覽（本檔案）
├── CHANGELOG.md                       # 版本變更紀錄 (Semantic Versioning)
├── auto_highlight_edit.py             # 通用階段一多路高召回挑片、縮圖聯絡表生成與快速剪輯工具
├── theme_slot_curator.py              # 階段 1B：Gemini Vision 看菜開槽位策展與 _draft.py 生成器
├── cinematic_render_engine.py         # 通用階段二多版本電影感算圖與 YouTube 縮圖 / Reels 封面引擎
├── gpx_map_outro.py                   # GPX 運動軌跡動態地圖片尾生成器
├── tests/                             # Python unittest 自動化測試套件
├── tmp/                               # 中繼分析 JSON 與聯絡表輸出目錄（已加入 .gitignore）
├── .venv/                             # Python 虛擬環境 (opencv-python-headless, numpy, pillow)
├── projects/                          # 各影片主題獨立設定檔（含 theme_template.py）
└── docs/                              # 完整經驗知識庫、設計規格與計畫文件
    ├── 01-workflow-and-curation.md
    ├── 02-ffmpeg9-apple-silicon-guide.md
    ├── 03-cinematic-design-and-editions.md
    ├── 04-youtube-publishing-and-thumbnails.md
    ├── 05-prompt-templates.md
    ├── 06-v2-workflow-upgrade-plan.md
    ├── ideas/                         # 概念發散與收斂文件 (*.idea.md)
    ├── specs/                         # 技術規格文件 (*.spec.md)
    ├── plans/                         # 實作計畫與任務拆解 (*.plan.md)
    └── themes/                        # 各影片主題專屬文案與分鏡時間軸紀錄
```

---

## 🚀 通用執行指令參考

```bash
# 步驟 1：針對新旅程素材執行階段一智慧挑片，預設產出「首/中/尾三聯格膠卷 (filmstrip)」縮圖聯絡表供視覺排雷
.venv/bin/python auto_highlight_edit.py --phase 1 \
  --source "/Volumes/<ExternalSSD>/Video/<TripFolder>" \
  --json "./tmp/analysis_trip.json" \
  --contact-sheet "./tmp/contact_sheets"

# 步驟 1（主題驅動高召回槽位策展）：輸入一句主題，自動分離邊框手震與局部手作動作、救回低飽和遺珠並生成 projects/<theme_id>_draft.py
GEMINI_API_KEY="..." .venv/bin/python auto_highlight_edit.py --phase 1 \
  --source "/Volumes/<ExternalSSD>/Video/<TripFolder>" \
  --theme "霧雨古剎、千年杉並木與手打蕎麥職人，靜謐慢節奏" \
  --theme-id "my_trip" \
  --format auto \
  --json "./tmp/recall_trip.json" \
  --contact-sheet "./tmp/contact_sheets_trip"

# （或僅離線執行 --recall-pool 本地高召回，之後免重跑解碼、10 秒內更換主題詞重跑槽位策展）
.venv/bin/python auto_highlight_edit.py --phase 1 \
  --source "/Volumes/<ExternalSSD>/Video/<TripFolder>" \
  --recall-pool --json "./tmp/recall_trip.json" \
  --contact-sheet "./tmp/contact_sheets_trip"

GEMINI_API_KEY="..." .venv/bin/python theme_slot_curator.py \
  --json "./tmp/recall_trip.json" \
  --contact-sheet "./tmp/contact_sheets_trip" \
  --theme "霧雨古剎參拜與職人手打蕎麥刀工特寫" \
  --theme-id "my_trip" \
  --format auto

# （若需挖掘長片多段精華供 3~8 分鐘長版使用，加上 --multi-pool）
.venv/bin/python auto_highlight_edit.py --phase 1 \
  --source "/Volumes/<ExternalSSD>/Video/<TripFolder>" \
  --multi-pool --json "./tmp/multi_pool_trip.json" \
  --contact-sheet "./tmp/contact_sheets_multi"

# 步驟 2（v2.0 新增）：自動分析配樂顯著鼓點與重拍秒數（供 clip(..., beat_anchor=秒數) 自動對拍使用）
.venv/bin/python projects/<theme_id>.py --detect-beats

# 步驟 3（v2.0 新增）：微調分鏡與對拍時，使用 --preview (720p 30fps 免顆粒) 極速預覽
.venv/bin/python projects/<theme_id>.py --edition short --preview

# 步驟 4：正式算圖指定版本 (4K + 720p/1080p)，並加上 --sync-doc 自動輸出精準 YouTube Chapters 時間軸文件
.venv/bin/python projects/<theme_id>.py --edition short --thumbnails --sync-doc
.venv/bin/python projects/<theme_id>.py --edition A --output-dir "~/Movies" --music-dir "~/Music/audiojungle"

# 若不提供背景音樂（加上 --no-music、--music-dir none 或在主題檔中留空 bgm_tracks），則自動不使用背景音樂，100% 保留原始現場環境音：
.venv/bin/python projects/<theme_id>.py --edition short --no-music

# 一次算圖該主題全部版本 + 1920x1080 YouTube 縮圖（預設輸出至 ~/Movies/），並在完成後清除快取
.venv/bin/python projects/<theme_id>.py --edition all --thumbnails --clean-cache

# 僅重新生成該主題的所有 YouTube 縮圖（約 8 秒）
.venv/bin/python projects/<theme_id>.py --only-thumbnails
```

下次開始剪輯新旅程時，請直接開啟 **[docs/05-prompt-templates.md](./docs/05-prompt-templates.md)** 複製萬用提示詞即可！
