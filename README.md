# ReelCraft — Apple Silicon 旅遊微電影與短影音自動剪輯引擎（v2.6.0）

**ReelCraft** 為 macOS Apple Silicon 專用的**主題驅動高召回挑片、縮圖聯絡表視覺排雷、配樂聲學體檢、Gemini 多模態成片審片、4K 2.5D 視差微網站與多格式版本（16:9 橫式電影／敘事／雙樂章／Slow TV 版 ＋ 9:16 直式 IG Reels / YouTube Shorts 短影音）自動生成框架**（並支援 Linux / CI 軟體編碼與字型回退）。

> 版本變更紀錄請見 **[CHANGELOG.md](./CHANGELOG.md)**（目前版本：`v2.6.0`）。

核心引擎與具體影片主題完全解耦：
- **通用核心引擎（`reelcraft/` 套件 ＋ 向下相容薄入口）**：
  - `reelcraft/`（完整模組化核心套件：`models`、`media`、`overlays`、`audio`、`cache`、`timeline`、`contrast`、`parallax_assets`、`parallax`、`parallax_template`、`thumbnails`、`renderer`、`scanner`、`curator`、`music`、`critic`、`gpx`、`youtube/`、`cli`，並提供統一 `reelcraft` CLI 命令）
  - `cinematic_render_engine.py` 與 5 支根目錄相容薄層（`auto_highlight_edit.py`、`theme_slot_curator.py`、`music_catalog.py`、`video_critic.py`、`gpx_map_outro.py`）：透過 `sys.modules` 別名指向 `reelcraft.*`，確保所有既有 `projects/*.py` 與直接呼叫腳本的方式 100% 向下相容。
- **獨立主題檔案**：每一趟旅程或影片主題各自擁有獨立的 `projects/<theme_id>.py` 設定檔與 `docs/themes/<theme_id>_timeline.md`（或 `<theme_id>.md`）時間軸與文案紀錄檔。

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
   - 詳述「首/中/尾三聯格膠卷排雷」、「鼓點錨點 `beat_anchor` 自動對拍與 `--detect-beats`」、「緊密字卡裁切 (Tight Bounding-Box Overlay) 與 `--preview` 秒級預覽」、「首尾文字區背景亮度自動感知壓暗」、「分鏡 ASMR 原音權重與 BGM 自動閃避 (Auto Ducking)」及「`pan_x`/`pan_y` 連續構圖與 `--sync-doc` 章節自動同步」。
7. **[docs/07-youtube-api-setup.md](./docs/07-youtube-api-setup.md) — YouTube Data API v3 授權與發布設定指南**
   - Desktop App OAuth 2.0 憑證建立步驟、新版 Google Auth Platform UI（`測試使用者` / `403: access_denied` 排解與 `In production` 切換說明）、實機驗證 `reelcraft publish` 發布流程與 2026 年 API 配額說明。
8. **[docs/08-instagram-api-setup.md](./docs/08-instagram-api-setup.md) — Instagram Reels Graph API 設定與發布指南**
   - Meta Unified Login（`EAA...` SUAT 永久權杖）、Instagram Tester 設定、Phase 0 4K vs 原生 `_1080p.mp4` 實測結論，以及 `--platform {ig,all}` 發布與候選封面條流程。

### 🗺 已完成之影片主題個案（`projects/` & `docs/themes/`）
- **完整主題專案總覽（35 支完成影片 ＋ 5 份 GPX 軌跡設定 ＋ 3 份 2.5D 視差微網站）**：請見 **[projects/README.md](./projects/README.md)**（依地區整理日本富山／長野／宮城／福島／埼玉／東京／岡山、台灣台北、澳洲雪梨＆黃金海岸之 16:9 紀錄片與 9:16 Reels / Shorts，並連結各主題之 `docs/themes/` 個案與時間軸文件）。
- **2.5D 視差微網站線上展覽（GitHub Pages）**：<https://tedyeng.github.io/realcraft/>（白馬三山：<https://tedyeng.github.io/realcraft/hakuba-sanzan-parallax/>｜白馬八方池：<https://tedyeng.github.io/realcraft/hakuba-happo-parallax/>｜東北追櫻紀：<https://tedyeng.github.io/realcraft/tohoku-tokyo-sakura-parallax/>）
- **新主題起始範本**：[projects/theme_template.py](./projects/theme_template.py)

---

## 🗂 專案目錄結構

```text
reelcraft/
├── README.md                          # 專案總覽與快速導覽（本檔案）
├── CHANGELOG.md                       # 版本變更紀錄 (Semantic Versioning)
├── pyproject.toml                     # Python 套件、ruff lint 與依賴設定（相容 uv / pip，註冊 `reelcraft` CLI）
├── .env.example                       # 金鑰設定檔範本（複製為 .env 填入 GEMINI_API_KEY，.env 已設 gitignore）
├── reelcraft/                         # 模組化算圖引擎與統一 CLI 核心套件
│   ├── models.py                      # EditionSpec, ThemeProject, ThumbnailSpec, clip(), beats(), 跨平台編碼參數
│   ├── media.py                       # 共用媒體副檔名常數、清晰度評分與影格抽樣工具
│   ├── overlays.py                    # 5 種片頭風格樣板、小標與片尾 Pillow RGBA 圖卡（含跨平台字型回退）
│   ├── audio.py                       # 鼓點分析、配樂串接與動態環境音/閃避濾鏡
│   ├── cache.py                       # 引用計數鎖、原子快取、.cube LUT、次像素靜態照片 Ken Burns 與 2-pass 防手震
│   ├── timeline.py                    # 純函式時間軸規劃、YouTube 章節與 Markdown 時間軸同步
│   ├── contrast.py                    # WCAG 2.1 像素對比度與背景標準差自動預檢（縮圖／UI）
│   ├── parallax_assets.py             # RAW 顯影、#FF00FF/純綠/藍天色鍵去背溢色修邊與無縫過場遮罩
│   ├── parallax.py                    # 資料驅動 2.5D 視差微網站建構與配樂對齊錄影管線
│   ├── parallax_template/             # 響應式 2.5D 視差網頁模板 (index.html.tmpl / styles.css / app.js)
│   ├── thumbnails.py                  # NumPy 向量化縮圖漸層遮罩與橫/直式封面輸出（含對比預檢）
│   ├── renderer.py                    # 4K/預覽/分享版多版本算圖管線（中繼無損 PCM、custom_intro / outro 串接）
│   ├── scanner.py                     # 階段一多路高召回挑片、記憶體管線三聯格聯絡表與 --theme 策展入口
│   ├── curator.py                     # 階段 1B：Gemini Vision 看菜開槽位策展與 _draft.py 生成器
│   ├── music.py                       # 配樂曲庫聲學體檢、自然尾音推薦與平行化 --preflight 算圖前預檢
│   ├── critic.py                      # 階段三：Gemini 成片多模態自動審片與本地抽幀防幻覺核實 (--review)
│   ├── gpx.py                         # 資料驅動 GPX 運動軌跡動態地圖片尾生成器（GpxOutroConfig）
│   ├── publish_common.py              # 跨平台發布共用工具（安全寫檔 / faststart 探測 / 指紋 / token 遮蔽）
│   ├── youtube/                       # YouTube Data API v3 發布子套件（auth / metadata / uploader / draft / history / cli）
│   ├── instagram/                     # Instagram Reels 發布子套件（auth / metadata / uploader / draft / history / cli）
│   └── cli.py                         # 統一 `reelcraft` CLI 與主題執行入口
├── .github/
│   └── workflows/
│       ├── ci.yml                     # Ubuntu 自動化 CI（ruff check / node --check / 113 項 unittest）
│       └── pages.yml                  # GitHub Pages 自動部署 workflow（僅發布 showcase/）
├── tools/
│   └── record_parallax.mjs            # Playwright + VideoToolbox 4K60/1080p/720p 自動捲動錄影器
├── showcase/                          # 獨立 2.5D 視差微網站成品展示區（hakuba-sanzan-parallax / hakuba-happo-parallax / tohoku-tokyo-sakura-parallax）
├── cinematic_render_engine.py         # 向下相容匯出層（re-export reelcraft.* 供既有 projects/*.py 使用）
├── auto_highlight_edit.py             # 向下相容薄層 -> reelcraft.scanner
├── theme_slot_curator.py              # 向下相容薄層 -> reelcraft.curator
├── music_catalog.py                   # 向下相容薄層 -> reelcraft.music
├── video_critic.py                    # 向下相容薄層 -> reelcraft.critic
├── gpx_map_outro.py                   # 向下相容薄層 -> reelcraft.gpx
├── tests/                             # Python unittest 自動化測試套件（113 項測試）
├── tmp/                               # 中繼分析 JSON 與聯絡表輸出目錄（已加入 .gitignore）
├── .venv/                             # Python 虛擬環境 (opencv-python-headless, numpy, pillow)
├── projects/                          # 各影片主題獨立設定檔與專案總覽（見 projects/README.md）
└── docs/                              # 完整經驗知識庫、設計規格與計畫文件
    ├── 01-workflow-and-curation.md
    ├── 02-ffmpeg9-apple-silicon-guide.md
    ├── 03-cinematic-design-and-editions.md
    ├── 04-youtube-publishing-and-thumbnails.md
    ├── 05-prompt-templates.md
    ├── 06-v2-workflow-upgrade-plan.md
    ├── 07-youtube-api-setup.md
    ├── ideas/                         # 概念發散與收斂文件 (*.idea.md)
    ├── specs/                         # 技術規格文件 (*.spec.md)
    ├── plans/                         # 實作計畫與任務拆解 (*.plan.md)
    └── themes/                        # 各影片主題專屬文案與分鏡時間軸紀錄
```

---

## 🔄 v2.2 五階段雙重自審閉環工作流（Preview → Dual Review → Single 4K Render）

將 `GEMINI_API_KEY` 填入專案根目錄 `.env`（可複製自 `.env.example`，已被 `.gitignore` 保護不會進入版控）後，所有問題皆在輕量預覽階段攔截修正，**4K 旗艦版只需算圖一次**：

1. **階段 1 — 多路高召回挑片 ＋ 三聯格視覺排雷**：`reelcraft scan --recall-pool` 掃描穩定度、局部動作與聲響；檢視聯絡表剔除舉手機／單眼鏡筒穿幫、工程車與售票亭雜景。
2. **階段 2 — 聲學曲庫配樂匹配 ＋ 分鏡編排**：`reelcraft music` 分析 BPM、低頻鼓點、後半段有無 EDM 暴衝與自然收尾和弦秒數（`natural_end_sec`），讓成片總長精準收在柔和尾音和弦。
3. **階段 3 — `--preflight` 秒級預檢（約 2 秒）**：平行抽檢每鏡頭尾拉焦失焦、說話電平不足與句尾斷句風險、跨場人臉疊影、同檔硬剪 (`same_file_jump_cut`) 與高相似構圖跳剪 (`similar_framing_jump_cut`)。
4. **階段 4 — `--preview --review` 雙重自我審查（約 20～60 秒）**：
   - **雲端 Gemini API 連續影音審片（`reelcraft.critic`）**：將 `5Mbps` 輕量預覽片暫存上傳（審畢於 `finally` 自動刪除雲端檔），完整聆聽配樂情緒、語意斷句並捕捉中間秒數的動態穿幫；
   - **本地防幻覺核實 ＋ Agent 全鏡首/中/尾（IN/MID/OUT）複核**：自動驗證固定字卡安全區座標（過濾模型空間幻覺）、量測失焦與尾音分貝曲線，並檢視全片每鏡首中尾畫面微調切點。
5. **階段 5 — 一次定稿輸出 4K 旗艦版 ＋ 分享版 ＋ 封面縮圖**：產出 4K 60fps 母帶、720p/1080p 分享版、YouTube/Reels 縮圖與精準章節時間軸。

---

## 🚀 系統前置需求、安裝與 CLI 指令參考

### 系統前置需求
- **macOS Apple Silicon**（推薦，支援 VideoToolbox 硬體加速）或 **Linux**（自動回退至 `libx264` 軟體編碼與 Noto/DejaVu 字型），搭配 **Python `>= 3.11`**
- **Homebrew `ffmpeg` 9.0+**（macOS）或系統 **`ffmpeg`**（Linux / CI）
- **Node.js ＋ Playwright Chromium**（選用）：僅 `reelcraft parallax record` 錄製 2.5D 視差網站時需要
- **`GEMINI_API_KEY`**（選用）：填入專案 `.env` 後，可啟用 `--theme` AI 槽位策展與 `--review` Gemini 多模態審片

### 首次環境安裝（相容 `uv` / `pip`）
```bash
# 建議使用 uv 建立虛擬環境並以可編輯模式安裝 reelcraft（含統一 `reelcraft` CLI）
uv sync
# 或使用既有的 .venv 安裝可編輯套件（含 dev 工具 ruff）：
uv pip install --python .venv/bin/python -e ".[dev]"
# 或標準 pip：
pip install -e ".[dev]"

# 複製環境變數範本並填入 GEMINI_API_KEY（之後所有指令自動讀取）
cp .env.example .env && chmod 600 .env
```

### 統一 `reelcraft` CLI 速查（8 大子命令）

```bash
# 查看總覽（亦可直接使用 .venv/bin/python -m reelcraft --help）
.venv/bin/reelcraft --help

# 1. scan：階段一多路高召回挑片＋聯絡表＋主題驅動槽位策展（產出 projects/<theme_id>_draft.py）
.venv/bin/reelcraft scan --phase 1 \
  --source "/Volumes/<ExternalSSD>/Video/<TripFolder>" \
  --theme "霧雨古剎與職人手打蕎麥" \
  --theme-id "my_trip" \
  --format auto \
  --contact-sheet "./tmp/contact_sheets_trip"

# 2. music：掃描配樂庫並依氛圍與目標秒數挑選具自然尾音和弦之曲目
.venv/bin/reelcraft music --query-mood poetic_calm --target-duration 60

# 3. preflight：算圖前約 2 秒預檢（拉焦失焦、人聲電平與斷句、跨場疊影、同檔／高相似構圖跳剪、配樂衝突）
.venv/bin/reelcraft preflight togakushi_2026

# 4. render：預覽並交由 Gemini 審片，確認無誤後正式算圖 4K + 分享版 + 縮圖 + 同步章節（可加 --publish 串接發布）
.venv/bin/reelcraft render togakushi_2026 --edition short --preview --review
.venv/bin/reelcraft render togakushi_2026 --edition short --thumbnails --sync-doc --clean-cache
.venv/bin/reelcraft render togakushi_2026 --edition short,A --thumbnails --publish --publish-at "2027-01-01T18:00:00+08:00" --schedule-interval 24 --cross-link --dry-run

# 5. review：獨立對既有 MP4 預覽片執行 Gemini 多模態審片與本地抽幀核實
.venv/bin/reelcraft review --video ~/Movies/<preview>.mp4 --title "主題名稱"

# 6. gpx：依內建 preset 或外部 JSON 設定產出 4K GPX 軌跡地圖片尾
.venv/bin/reelcraft gpx --gpx /path/to/activity.gpx --preset imperial_palace --output ~/Movies/map_outro.mp4
.venv/bin/reelcraft gpx --gpx /path/to/activity.gpx --config projects/qilian_wujian_hike_2025_gpx.json --output ~/Movies/qilian_outro.mp4

# 7. parallax：2.5D 視差微網站建構、4K60 配樂錄影（預設輸出至 ~/Movies，支援 --clean-ui 純電影模式）、色鍵去背與 WCAG 對比預檢
.venv/bin/reelcraft parallax build projects/hakuba_sanzan_parallax.json --out ./showcase/hakuba-sanzan-parallax --symlink-assets
.venv/bin/reelcraft parallax record --site ./showcase/hakuba-sanzan-parallax --config projects/hakuba_sanzan_parallax.json --bgm auto
.venv/bin/reelcraft parallax record --site ./showcase/hakuba-happo-parallax --config projects/hakuba_happo_parallax.json --bgm none --clean-ui --out ~/Movies/hakuba-happo-parallax-intro-29s-4k.mp4
.venv/bin/reelcraft parallax key --src /path/to/layer.png --out ./showcase/hakuba-sanzan-parallax/assets/layers/s1-near-3840.webp --mode magenta
.venv/bin/reelcraft parallax contrast --image /path/to/frame.png --box 40,60,640,320 --text-rgb 244,240,232

# 8. publish：統一多平台發布（YouTube / Instagram Reels；--platform {yt,ig,all}，預設 yt；詳見 docs/07 & docs/08）
.venv/bin/reelcraft publish auth [--platform yt|ig]
.venv/bin/reelcraft publish draft hakuba_happo_2026 --edition short [--ai]
.venv/bin/reelcraft publish draft jindaiji_2026_reel --platform ig --edition short [--ai]
.venv/bin/reelcraft publish upload hakuba_happo_2026 --edition short,A --publish-at "2027-01-01T18:00:00+08:00" --schedule-interval 24 --cross-link --dry-run
.venv/bin/reelcraft publish upload inokashira_park_2024_reel --platform ig --edition short --dry-run
.venv/bin/reelcraft publish upload hakuba_happo_2026 --platform all --edition short,A --dry-run
.venv/bin/reelcraft publish upload --video ~/Movies/my_film_4K.mp4 --title "標題" --privacy private
.venv/bin/reelcraft publish status <video_or_ig_id> [--platform yt|ig]
.venv/bin/reelcraft publish update <video_id> --title "新標題" --thumbnail ~/Movies/cover.jpg
```

#### 常用進階參數與腳本直呼
```bash
# 離線高召回快取（免重複解碼，可於 10 秒內更換主題詞重跑策展）
.venv/bin/reelcraft scan --phase 1 --source "/Volumes/<ExternalSSD>/Video/<TripFolder>" --recall-pool --json "./tmp/recall_trip.json" --contact-sheet "./tmp/contact_sheets_trip"
.venv/bin/python theme_slot_curator.py --json "./tmp/recall_trip.json" --contact-sheet "./tmp/contact_sheets_trip" --theme "霧雨古剎參拜與職人手打蕎麥" --theme-id "my_trip" --format auto

# 長片多段高光掃描（供 3–8 分鐘 A/B/C 版本使用）
.venv/bin/reelcraft scan --phase 1 --source "/Volumes/<ExternalSSD>/Video/<TripFolder>" --multi-pool --json "./tmp/multi_pool_trip.json" --contact-sheet "./tmp/contact_sheets_multi"

# 鼓點偵測、無配樂純環境音、全版本一次算圖、僅重出縮圖
.venv/bin/reelcraft render <theme_id> --detect-beats
.venv/bin/reelcraft render <theme_id> --edition short --no-music
.venv/bin/reelcraft render <theme_id> --edition all --thumbnails --clean-cache
.venv/bin/reelcraft render <theme_id> --only-thumbnails
```
*(各主題檔亦可直接以 `.venv/bin/python projects/<theme_id>.py ...` 執行；雙機位混剪可在 `ThemeProject` 或 `clip(..., lut="sony_slog3.cube")` 指定 `luts/` 或絕對路徑之 `.cube` LUT。)*

### 執行 Lint 與自動化測試
```bash
# 靜態檢查（Python ruff + Node.js 語法驗證）
.venv/bin/ruff check .
node --check tools/record_parallax.mjs && node --check reelcraft/parallax_template/app.js

# 離線 unittest 測試套件（共 113 項測試，涵蓋時間軸、算圖引擎、GPX、配樂／審片、WCAG 對比、2.5D 視差、YouTube 發布與全部專案檔驗證）
.venv/bin/python -m unittest discover -s tests -v
# Linux / CI 軟體編碼模式：
REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest discover -s tests -v
```

下次開始剪輯新旅程時，請直接開啟 **[docs/05-prompt-templates.md](./docs/05-prompt-templates.md)** 複製萬用提示詞即可！
