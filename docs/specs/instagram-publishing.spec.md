# Spec: Unified Multi-Platform Publishing & Instagram Reels Direct Upload — V1

- **Status:** Approved
- **Source Idea:** [docs/ideas/instagram-publishing.idea.md](../ideas/instagram-publishing.idea.md)
- **Target Version:** V1

---

## Assumptions

以下為本規格採取之前置假設，請在核准前確認或修正：

1. **零新增第三方套件依賴**：維持 `.venv` 現有極簡環境（`numpy`、`opencv-python-headless`、`pillow`，開發依賴 `ruff`），透過 Python 標準庫 `urllib.request` 呼叫 Meta Instagram Graph API，不額外安裝 `requests` 或 Meta SDK。
2. **既有 YouTube CLI 100% 向下相容**：`reelcraft publish` 各子指令新增 `--platform {yt,ig,all}` 並預設為 `yt`；未帶 `--platform` 時行為與既有文件、`tests/test_youtube_publish.py` 完全一致，`reelcraft.youtube.__all__` 公開介面全數保留。
3. **授權模式與 `graph_base_url`（Phase 0 已實測確認 `facebook_login` SUAT）**：實測確認 Meta 新版統一登入預設核發 **`EAA...` 系統用戶永久權杖（SUAT）**，走 `auth_mode = "facebook_login"`、`graph_base_url = "https://graph.facebook.com"`、`expires_at = null`（永不過期），且已實測通過 `POST /v22.0/{user_id}/media`（`upload_type=resumable`）＋ `rupload.facebook.com` 完整上傳與轉檔。`token.json` 同時保留 `auth_mode`（`facebook_login` / `instagram_login`）與 `graph_base_url` 支援雙模式；僅在 `auth_mode == "instagram_login"`、`expires_at` 非 `null`、距離到期 `< 7 天` 且 `obtained_at` 已滿 `24 小時` 時自動呼叫 `refresh_access_token` 續期。另外 `facebook_login` 模式下 `/me` 回傳的是 System User 而非 IG 帳號，因此驗證帳號**必須呼叫 `GET /{user_id}?fields=id,username`**（`instagram_login` 則呼叫 `GET /me?fields=user_id,username`）。
4. **發布紀錄分檔保存**：維持 `~/.config/reelcraft/youtube/publish_history.json` 不變，新增獨立的 `~/.config/reelcraft/instagram/publish_history.json`（權限 `0600`），避免遷移既有歷史資料與破壞現有防重複測試。
5. **預設優先選用原生 1080p Reels 直傳版 ＋ 三階自適應輕量優化（Phase 0 與實測確認）**：
   - 2026-12-27 實測（同帳號、同 Token、同影片 `2024_東京井之頭恩賜公園_湖畔秋色_Reel`、`faststart=True`）：
     - `_4K.mp4`（`2160×3840`、`hevc hvc1`、`60fps`、`45.5 Mbps`、`126.8 MB`）→ 上傳 100% 後遭 Meta 回傳 **`HTTP 400 ProcessingFailedError`（`retriable: false`）拒收**。
     - **真實 `renderer.py` 產出之 `_1080p.mp4`**（`1080×1920`、`h264 avc1`、`60fps`、`18.0 Mbps`、`AAC 258k`、`48kHz`、`+faststart`、`50.6 MB`）→ `HTTP 200 Upload Successful.`（32.5s）並直達 **`status_code: FINISHED`**。
   - 後續批次發布實測進一步確認 Meta `rupload` 存在 30–35 秒逾時牆，因此正式上傳前預設啟用 **三階片長自適應輕量優化**（`<= 42s`: `1080p60` / `<= 24 MB` / `High@L4.2`；`42–48s`: `1080p30` / `<= 18 MB` / `High@L4.1`；`> 48s`: `720p30` / `<= 15 MB` / `High@L3.1`），輸出至確定性快取 `~/.cache/reelcraft/instagram/optimized/`（支援斷點續傳，發布成功後自動清除，可用 `--no-auto-optimize` 關閉，不更動原始檔）。
   - 因此主題模式下 **IG 預設優先選用 `{output_stem}_1080p.mp4`**；若本機缺少 `_1080p.mp4` 而有 `_4K.mp4`，則回退選用 `_4K.mp4` 並印出警告提示建議重新算圖產出 `_1080p.mp4`。保留 `--prefer-4k` 供未來 Meta 放寬時測試（與 `--prefer-1080p` 互斥）。
6. **封面採原生 `thumb_offset`（毫秒）**：捨棄需要公開 HTTPS 圖床的 `cover_url`。預設 `thumb_offset` 為 `3000` ms（自動夾限至 `min(3000, max(0, duration_ms - 500))`），同時避開 ReelCraft 片頭淡入（`FADE_IN_SEC = 1.5s`）與直式開場標題壓暗（約 `2.6s`）。支援 `--thumb-offset` 以秒（如 `4.5s`）或毫秒（如 `4500`）覆寫；執行 `--platform ig --dry-run`（以及 `--platform all --dry-run` 含直式 IG 分支時）**預設自動產出候選封面條 JPG**（尾端避開 `FADE_OUT_SEC = 2.8s`，可用 `--no-preview-thumbs` 關閉；非 dry-run 亦可顯式加 `--preview-thumbs` 產出）。
7. **部分失敗隔離（`--platform all`）**：YouTube 與 Instagram 兩條發布管線彼此獨立；任一平台成功即立刻寫入自身 `publish_history.json`，若另一平台失敗則回傳非零結束碼並印出該失敗平台的單一重試指令，不影響已成功平台。

---

## Objective

### 解決什麼問題與為何而做
ReelCraft 已具備完整的 YouTube Data API v3 發布能力（[reelcraft/youtube/](file:///Users/tedyeng/VSCodeProjects/reelcraft/reelcraft/youtube/__init__.py)），但創作者每次產出 4K 9:16 Reels 後仍需手動傳回手機或網頁上傳 Instagram、重新輸入文案與挑選封面，流程中斷且容易重複發布或誤選片頭淡入黑畫面。

本功能目標是在不增加外部基礎設施（無圖床、無 HTTPS Tunnel、無新套件）的前提下，將發布工具升級為支援 `--platform {yt,ig,all}` 的多平台統一介面，讓個人創作者能直接從 Mac 端將 9:16 Reels 上傳並安全發布至 Instagram。

### 目標使用者與核心使用情境
- **目標使用者**：使用 macOS Apple Silicon 剪輯個人旅遊／生活紀實微電影（16:9）與短影音（9:16 Reels / Shorts）的創作者。
- **核心使用者故事（User Stories）**：
  1. **一次性憑證設定與驗證**：匯入 Meta 後台產生的 Long-Lived Token 至 `~/.config/reelcraft/instagram/token.json`，透過 `auth --platform ig` 驗證帳號資訊，後續由程式自動續期。
  2. **IG 文案草稿準備**：從既有 `docs/themes/<id>.md`（或 `--ai`）產生精簡、符合 2,200 字上限與 Hashtag 規範的 IG 發布草稿 JSON。
  3. **預檢與封面挑幀**：執行 `--dry-run` 時檢視 IG 規格警告、完整 caption 與 `thumb_offset`，並可透過 `--preview-thumbs` 輸出候選封面條 JPG 挑選最佳封面秒數。
  4. **預設 1080p＋三階自動優化與安全確認**：以 `upload_type=resumable` 分塊直傳（預設啟用三階自適應輕量優化並以確定性快取支援斷點續傳）；發布前摘要畫面明確警示「Instagram 無 `private` 草稿，確認後將立即公開且無法透過 API 編輯」，人工確認 `y` 後才呼叫 `media_publish`。
  5. **跨平台一鍵發布與自動分流**：使用 `--platform all` 批次發布多版本時，自動將 `9:16` 直式版本送往 YT + IG，橫式版本僅送往 YT（明確印出略過 IG 原因）。
  6. **狀態查詢**：透過 `status <id> --platform ig` 查詢容器轉檔狀態或已發布貼文資訊與 `permalink`。

---

## Tech Stack

- **OS / 硬體**：macOS（Apple Silicon，本機 CLI）
- **Python**：`>=3.11`（專案 `.venv/bin/python`）
- **既有依賴（零新增套件）**：
  - `numpy>=2.0.0`
  - `opencv-python-headless>=4.10.0`
  - `pillow>=10.0.0`（用於繪製候選封面條聯絡表 JPG 與時間戳標記）
  - dev: `ruff>=0.6.0`
- **多媒體工具**：Homebrew `ffmpeg` / `ffprobe`（影片編碼/寬高/碼率/faststart 探測與抽幀）
- **外部 API**：Meta Instagram Graph API（預設常數 `IG_GRAPH_API_VERSION = "v22.0"`，集中定義便於升級；Host 依 `token.json` 之 `graph_base_url` 動態選用）
  - `https://graph.instagram.com/v22.0/...`（`instagram_login` 模式：`/me`、`/media`、`/media_publish`、`/{id}`）
  - `https://graph.facebook.com/v22.0/...`（`facebook_login` 備援模式：若 Phase 0 實測確認 `upload_type=resumable` 僅支援 Facebook Login for Business）
  - `https://graph.instagram.com/refresh_access_token`（`instagram_login` Long-Lived Token 續期，需 query param `access_token` 且 token 滿 24h）
  - `https://rupload.facebook.com/ig-api-upload/v22.0/{container_id}`（Resumable 二進位直傳）
  - 全數以 Python 標準庫 `urllib.request` 實作

---

## Commands

```bash
# 1. Instagram 憑證匯入、驗證與手動觸發續期（預設路徑 ~/.config/reelcraft/instagram/token.json）
.venv/bin/reelcraft publish auth --platform ig --token "<LONG_LIVED_TOKEN>"
.venv/bin/reelcraft publish auth --platform ig --verify-only

# 2. 產出 IG 風格發布草稿 JSON（需選用直式 *_reel 主題，預設輸出 tmp/publish_<theme_id>_<ed>_ig.json）
.venv/bin/reelcraft publish draft jindaiji_2026_reel --platform ig --edition reel
.venv/bin/reelcraft publish draft kurashiki_2026_reel --platform ig --edition short --ai

# 3. 預檢 IG 上傳 Payload（--platform ig --dry-run 預設自動產出候選封面條 JPG；可加 --no-preview-thumbs 略過）
.venv/bin/reelcraft publish upload kurashiki_2026_reel --platform ig --edition short --dry-run

# 4. 正式發布 9:16 Reel（預設優先選用 _1080p.mp4 並啟用三階自動優化；可加 --no-auto-optimize 或 --prefer-4k）
.venv/bin/reelcraft publish upload kurashiki_2026_reel --platform ig --edition short \
  --draft tmp/publish_kurashiki_2026_reel_short_ig.json \
  --thumb-offset 4.5s

# 5. 跨平台批次發布（--platform all：直式 *_reel 送 YT+IG；純橫式專案如 hakuba_happo_2026 會全數送 YT 並乾淨略過 IG）
.venv/bin/reelcraft publish upload kurashiki_2026_reel --platform all --edition short \
  --thumb-offset 3000 --dry-run
.venv/bin/reelcraft publish upload hakuba_happo_2026 --platform all --edition short,A --dry-run

# 6. 算圖＋縮圖＋發布一條龍（透傳 --platform；--preview 預設阻擋；支援 --prefer-4k / --prefer-1080p / --no-auto-optimize）
.venv/bin/reelcraft render kurashiki_2026_reel --edition short \
  --thumbnails --sync-doc --publish --platform all --dry-run

# 7. 查詢 IG 容器轉檔狀態或已發布 Reels 狀態
.venv/bin/reelcraft publish status <CONTAINER_OR_MEDIA_ID> --platform ig

# 8. 執行測試與 Lint
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
.venv/bin/ruff check reelcraft tests
```

---

## Project Structure

```text
reelcraft/
├── cli.py                                  # [修改] render --publish 透傳 --platform；publish 路由交由多平台 dispatcher
├── publish_common.py                       # [新增] 跨平台共用工具：write_secure_json、_resolve_config_path、probe_video_details、compute_file_fingerprint、confirm_action、歷史檔讀寫/損毀備份、HTTPS 驗證
├── youtube/                                # [微調] 保留既有 __all__ 與全部行為，僅共用底層工具並掛接 platform router
│   ├── __init__.py
│   ├── auth.py
│   ├── cli.py                              # [修改] 支援 --platform {yt,ig,all}（預設 yt）與 --platform all 分流/部分失敗隔離
│   ├── draft.py
│   ├── history.py
│   ├── metadata.py
│   └── uploader.py
└── instagram/                              # [新增] Instagram Reels 發布子套件
    ├── __init__.py                         # 公開 API 匯出
    ├── auth.py                             # Token 讀取/0600 儲存、/me 驗證、到期前 <7 天自動 refresh
    ├── draft.py                            # 主題文件／時間軸轉 IG 短文案與 Hashtags（可選 --ai）
    ├── history.py                          # ~/.config/reelcraft/instagram/publish_history.json 防重複紀錄
    ├── metadata.py                         # IG 規格預檢（阻擋錯誤 vs 警告）、thumb_offset 解析夾限、候選封面條 JPG 生成
    ├── uploader.py                         # 4 步驟 Resumable Upload、checkpoint 斷點續傳、轉檔狀態輪詢、permalink 查詢
    └── cli.py                              # IG 子流程入口（auth / draft / upload / status）

tests/
├── test_youtube_publish.py                 # [不變/回歸] 確認 YT 既有所有測試零回歸
├── test_instagram_publish.py               # [新增] IG auth、refresh、預檢錯誤/警告、thumb_offset、封面條、4 步驟續傳、防重複測試
└── test_publish_platform_router.py         # [新增] --platform {yt,ig,all} 路由、9:16 自動過濾、部分失敗隔離與重試提示測試

docs/
├── 07-youtube-api-setup.md                 # [不變] 既有 YouTube API 設定指南
├── 08-instagram-api-setup.md               # [新增] Meta Developer + Instagram Login / FB Login 備援一次性設定指南
├── ideas/instagram-publishing.idea.md      # 前置構想文件
└── specs/instagram-publishing.spec.md      # 本規格文件

.env.example                                # [修改] 補上 REELCRAFT_IG_TOKEN_PATH / REELCRAFT_IG_HISTORY_PATH 範例
README.md                                   # [修改] 補充 --platform {yt,ig,all} 與 Instagram Reels 發布指令說明
```

---

## Architecture & Data Contracts

### 1. Platform Router 與 `--platform all` 9:16 自動分流
- `reelcraft publish {auth,draft,upload,status,update}` 新增 `--platform`（值域：`yt`、`ig`、`all`，預設：`yt`）。
  - `auth`、`draft`、`status`、`update`：不接受 `--platform all`（明確報錯提示請指定 `yt` 或 `ig`）。
  - `update` 目前僅支援 `yt`；若傳入 `--platform ig`，立即回傳明確錯誤說明 Instagram API 不支援事後修改已發布 Reels 文案或封面。
  - `upload`：接受 `yt`、`ig`、`all`。
- `--platform all` 分流規則：
  - 依序探測每個目標影片的旋轉校正後寬高（`probe_video_details`）。
  - `height > width`（直式，例如 `9:16`）：同時送入 YT 與 IG 佇列。
  - `width >= height`（橫式／方形）：送入 YT 佇列，IG 佇列**自動略過**並輸出資訊提示（例如：`ℹ️  版別 A（3840x2160）為橫式影片，--platform all 自動略過 Instagram 上傳。`）。
  - **純橫式全數略過行為**：因 `format_mode` 定義在 `ThemeProject` 層級，若 `--platform all` 過濾後 IG 佇列為空（0 支直式影片，例如執行 `hakuba_happo_2026 --edition short,A`），IG 視為乾淨的 **no-op**，若 YT 成功則整體回傳 `exit 0`。
  - 單一 `--platform ig` 若收到橫式影片，視為預檢阻擋錯誤並提示可用 `--platform yt`。
- **跨平台旗標防呆與預設值隔離**：
  - **防誤發公開**：單獨使用 `--platform ig` 時，若傳入 `--privacy`（且值非 `public`）、`--publish-at` 或 `--schedule-interval`，**立即阻擋報錯**（防止使用者習慣 YT 指令而以為會存成 `private` 草稿卻意外直接公開發文）。使用 `--platform all` 並帶上述旗標時，印出明確警示說明隱私／排程**僅套用至 YouTube，Instagram 將立即公開發布**。
  - **單檔覆寫衝突阻擋**：`--platform all` 時拒絕 `--draft`、`--token-path`、`--history-path`（因 YT 與 IG 的草稿 schema、憑證與歷史檔各自獨立），請分別使用各平台預設路徑或改用單平台指令覆寫。
  - **`--poll-interval` 預設值分離**：`argparse` 設為 `default=None`，再依平台套用預設值（YT：`8.0s`、IG：`5.0s`）。
- **部分失敗隔離**：
  - 執行順序固定為先 YT 後 IG（或依序獨立捕捉例外）。
  - 任一平台完成上傳並取得 ID 後，立即寫入自身 `publish_history.json`。
  - 若其中一個平台失敗，另一個平台仍照常完成；最後回傳 exit code `1`，並印出失敗原因與精準的單平台重試指令（例如：`reelcraft publish upload <theme_id> --platform ig --edition short`）。

### 2. Auth 與 Token 生命週期（`reelcraft/instagram/auth.py`）
- 預設憑證路徑：`~/.config/reelcraft/instagram/token.json`（權限 `0600`，目錄 `0700`）。
- 支援環境變數／`.env` 覆寫：`REELCRAFT_IG_TOKEN_PATH`、`REELCRAFT_IG_HISTORY_PATH`。
- `token.json` Schema（以已驗證之 `facebook_login` SUAT 為例；`instagram_login` 則填入 `expires_at` ISO 字串）：
  ```json
  {
    "access_token": "<redacted>",
    "token_type": "suat",
    "auth_mode": "facebook_login",
    "graph_base_url": "https://graph.facebook.com",
    "user_id": "17841400000000000",
    "username": "example_creator",
    "obtained_at": "2026-12-27T01:53:40.242360+00:00",
    "expires_at": null
  }
  ```
  - `auth_mode` 支援 `"facebook_login"`（`https://graph.facebook.com` + `EAA...` / SUAT，**Phase 0 已驗證**；`expires_at` 允許 `null` 代表永不過期，驗證帳號呼叫 `GET /{user_id}?fields=id,username`，`auth` 匯入時須提供 `--user-id`）與 `"instagram_login"`（`https://graph.instagram.com` + `IGAA...`，驗證帳號呼叫 `GET /me?fields=user_id,username`）。
- **自動續期與 `< 24h` 防護**：
  - 僅在 `auth_mode == "instagram_login"` 且 `expires_at` 非 `null` 時執行自動續期：呼叫 API 前檢查 `expires_at`；若剩餘效期 `< 7 天`（或明確指定 `--refresh`）：
    - 若距離 `obtained_at` **未滿 `24 小時`**，跳過呼叫（或於手動 `--refresh` 時輸出明確訊息說明 Meta 拒絕續期建立未滿 24h 的 Token），避免觸發無效錯誤。
    - 滿 24 小時則呼叫 `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token={token}`（**Meta 此端點強制要求 query parameter `access_token`**），更新 `access_token`、`obtained_at` 與 `expires_at` 後原子寫回 `token.json`。
  - `auth_mode == "facebook_login"`（如 System User 永久 Token 或長效 FB User Token）預設不呼叫 `refresh_access_token`，避免對錯誤端點送出請求；手動 `--refresh` 時回傳提示引導使用 `fb_exchange_token` 或 System User Token。
- **金鑰防外洩**：
  - 一般 Graph API 與 `rupload` 請求將 Token 置於 Header（`Authorization: Bearer {token}` 或 `rupload` 的 `Authorization: OAuth {token}`），避免 Token 出現於 URL。
  - 例外如 `refresh_access_token` 必須帶 query parameter 時，任何日誌、URL 記錄與例外訊息格式化前**必須**經過 `redact_secret()`（將原文 token 替換為 `***REDACTED***`）。
  - 強制 HTTPS URL 檢查（沿用 `validate_https_url`）。

### 3. 四步驟 Resumable Upload 狀態機（`reelcraft/instagram/uploader.py`）
1. **Init Container**：
   - `POST {graph_base_url}/v22.0/{user_id}/media`（`graph_base_url` 由 `token.json` 取得，如 `https://graph.instagram.com` 或 `https://graph.facebook.com`）。
   - 欄位：`media_type=REELS`、`upload_type=resumable`（必須全小寫）、`caption`、`thumb_offset`（整數毫秒字串）、`share_to_feed=true`。
   - 驗證回傳包含 `id`（`container_id`）與 HTTPS `uri`（`rupload.facebook.com/...`）。
   - 將 checkpoint 原子寫入 `~/.cache/reelcraft/instagram/sessions/upload_<key>.json`（綁定 `file_fingerprint`、`metadata_hash` 與 `created_at`）。
   - **20 小時 Container TTL 檢查**：因 Meta media container 效期為 24 小時，`load_session_checkpoint` 若偵測 checkpoint 建立超過 `20 小時`，即自動作廢並重新 Init；若 `rupload` 回傳容器過期／無效 4xx，最多自動清除 checkpoint 並重建容器重試 1 次。
2. **Binary Resumable Upload**：
   - 續傳前先以 `GET {uri}`（`Authorization: OAuth {token}`）查詢伺服器已接收的 `offset`（失敗或無回應則從 `0` 開始）。
   - `POST {uri}` 帶入 `Authorization: OAuth {token}`、`offset`、`file_size`、`Content-Length: str(file_size - offset)`、`Content-Type: application/octet-stream`。
   - **串流 Body 實作要求**：使用從 `offset` 起算的固定分塊（例如 `8 MiB`）可迭代 wrapper 搭配明確 `Content-Length: str(file_size - offset)` header（不可直接傳入 `seek()` 後的裸 file object 以免 `urllib.request` 錯算長度或退回 chunked transfer encoding 遭 `rupload` 拒收），並即時顯示上傳進度（已傳 MB / 總 MB / 百分比）。
3. **Poll Processing Status**：
   - 每 `poll_interval` 秒（IG 預設 `5s`）輪詢 `GET {graph_base_url}/v22.0/{container_id}?fields=status_code,status`。
   - `FINISHED` → 進入步驟 4；`ERROR` / `EXPIRED` → 清除 checkpoint 並立即拋出含 API 狀態細節的 `RuntimeError`；超過 `wait_processing_timeout`（預設 `300s`）→ 拋出 `TimeoutError`（保留 `container_id` 供後續 `status` 查詢）。
4. **Publish Media & Permalink**：
   - `POST {graph_base_url}/v22.0/{user_id}/media_publish`（`creation_id={container_id}`）取得 `media_id`。
   - 清除 upload checkpoint，**立即**將 `media_id` 寫入 `publish_history.json`。
   - 額外呼叫 `GET {graph_base_url}/v22.0/{media_id}?fields=permalink,shortcode`（Best-effort，失敗不視作發布失敗），印出 Reels 觀看連結。

### 4. 預檢驗證、`--prefer-1080p` 與 `thumb_offset` 封面挑選（`reelcraft/instagram/metadata.py`）
- 擴充共用 `probe_video_details()` 回傳欄位（向下相容原有 `width`/`height`/`duration`/`has_audio`）：
  - 新增 `video_codec`、`audio_codec`、`pix_fmt`、`bit_rate`（優先取 `v_st["bit_rate"]`，缺失時回退至 `format["bit_rate"]`）、`file_size`、`fps`（皆從既有一次 `ffprobe` 呼叫解析，無額外程序成本）。
  - 新增 `has_faststart: Optional[bool]`：以純 Python 掃描 MP4 頂層 box/atom header（`8-byte` 與 `64-bit largesize 16-byte` 跳躍讀取，`< 1ms` 不讀 payload），確認 `moov` offset 是否早於 `mdat`（非 MP4/MOV 容器回傳 `None`）。
- **`--prefer-1080p` 伴隨檔解析**：
  - 未帶 `--prefer-1080p` 時（預設方向 B）：沿用 `{output_stem}_4K.mp4`。
  - 帶 `--prefer-1080p` 且為主題模式（非顯式 `--video`）時：優先解析 `{output_stem}_1080p.mp4`（`renderer.py` 直式算圖已內建產出之 `1080×1920` H.264 `18M` `+faststart` 檔）；若不存在則發出明確錯誤提示重新算圖或移除 `--prefer-1080p`。
- **阻擋型錯誤（Blocking Errors — 中止上傳）**：
  - 檔案不存在或無視訊串流。
  - `--preview` 或檔名含 `_PREVIEW` 且未加 `--allow-preview`。
  - 非直式影片（`width >= height`）單獨對 `--platform ig` 上傳。
  - 片長 `< 3.0s` 或 `> 900.0s`。
  - `thumb_offset_ms < 0` 或 `thumb_offset_ms >= duration_ms`。
  - `caption` 長度 `> 2200` 字元。
- **非阻擋型警告（Warnings — 方向 B 放行並明確提示）**：
  - 水平寬度 `> 1920 px`（提示 Meta 文件上限為 1920 px；若 4K 直式 2160×3840 實測被拒收，建議改加 `--prefer-1080p`）。
  - 視訊碼率 `> 25 Mbps`（ReelCraft 預設 `45M` 會觸發此提醒）。
  - 檔案大小 `> 300 MB`。
  - `has_faststart is False`（提示 `moov` atom 位於 `mdat` 之後，易觸發 `rupload` `ProcessingFailedError`）。
  - 視訊編碼非 `h264`/`hevc`，或 `pix_fmt` 非 `yuv420p`，或音訊編碼非 `aac`。
  - Caption Hashtags 數量 `> 30`。
- **`thumb_offset` 解析與夾限**：
  - 未指定 `--thumb-offset`：預設 `min(3000, max(0, int(duration_ms) - 500))`，同時避開 `FADE_IN_SEC = 1.5s` 黑場淡入與直式開場標題壓暗（約 `2.6s`）。
  - 指定字串以 `s` 結尾（如 `4.5s`）：乘以 `1000` 轉為整數毫秒；以 `ms` 結尾或純整數（如 `4500ms`/`4500`）：直接視為毫秒。
- **候選封面條 JPG（IG `--dry-run` 預設自動產出）**：
  - 於 `--platform ig --dry-run`（以及 `--platform all --dry-run` 含直式 IG 目標時）**預設自動執行**；可加 `--no-preview-thumbs` 跳過，非 dry-run 模式亦可顯式加 `--preview-thumbs` 產出。
  - 取樣起點 `start = max(FADE_IN_SEC + 0.3, 0.5)`，取樣終點在 `duration > 8.0s` 時夾限為 `max(start + 0.5, duration - FADE_OUT_SEC - 0.3)`（避免第 6 幀落入 `2.8s` 尾段淡出黑場），短片則夾限為 `max(start, duration - 0.5)`。在此區間均勻抽取 6 幀（若片長極短則自動縮減幀數），以 Pillow 拼合成橫排縮圖條 `tmp/ig_cover_strip_<stem>.jpg`。
  - 每幀底部標記精確 `--thumb-offset`（例如 `4.5s (4500ms)`）並提示個人主頁 `4:5`／`1:1` 安全裁切框虛線，方便創作者肉眼挑幀後直接複製參數重跑。

### 5. IG 專屬文案草稿生成（`reelcraft/instagram/draft.py`）
- **規則式預設轉換（未加 `--ai`）**：
  1. **優先擷取既有 IG 專屬段落**：先掃描 `docs/themes/<id>.md` 是否包含 `### Instagram Reels...` fenced 區塊（例如 [jindaiji_2026_reel.md](file:///Users/tedyeng/VSCodeProjects/reelcraft/docs/themes/jindaiji_2026_reel.md#L44-L59)、`jindai_botanical_2026_reel.md`、`showa_kinen_2026_reel.md`），若有則直接使用該段原生 IG 文案與 Hashtags，避免被 `parse_theme_publish_doc()` 誤抓下方的 YouTube Shorts 文案與 `#Shorts`。
  2. **無專屬段落時回退轉換**：呼叫 `parse_theme_publish_doc()` 解析既有主題文件，自動移除 YouTube Chapters 時間戳、長網址（`http(s)://...`）與 `#Shorts`/YT 誘導語，保留標題 Hook 與精選摘要段落，並整理精選 Hashtags（保證 `caption <= 2200` 字元、hashtags `<= 30` 個）。
- **IG 專屬 `--ai` Prompt 模式**：使用獨立於 YouTube 的 **Instagram Reels 專屬 Gemini Prompt**（結構化 JSON 輸出）：
  - 以吸引停留的開場 Hook 句子開頭，搭配短段落、易掃讀的旅遊／電影感 Reels 語氣。
  - 明確禁止輸出 YouTube Chapters 時間戳、長網址與「按讚訂閱開啟小鈴鐺」等 YT 用語。
  - 產出精選 IG Hashtags（兼顧地點、氛圍與旅遊攝影標籤，控制在 30 個以內）與總字數 `<= 2200` 字元。

### 6. 發布前安全護欄與防重複紀錄（`reelcraft/instagram/history.py`）
- 摘要確認輸出**必須**包含明確警示：
  ```text
  ⚠️  Instagram 無 private 草稿或排程狀態；確認後將立即公開且無法透過 API 事後編輯！
  ```
  並完整顯示：檔案路徑與規格（解析度／編碼／碼率／大小／片長）、`thumb_offset` 秒數與毫秒、完整 `caption`（含換行與 hashtag）、以及所有預檢警告。
- 防重複 Key：`make_history_key(theme_id, edition, file_fingerprint)` 寫入 `~/.config/reelcraft/instagram/publish_history.json`；偵測重複時中止並印出前次 `media_id` 與 `permalink`（加 `--force` 可覆寫）。

---

## Code Style

沿用專案既有慣例（純標準庫 HTTP、明確型別標註、繁體中文使用者訊息、`ruff` 規則 `E,F,W`、行寬 140、原子安全寫檔）：

```python
import urllib.parse
from pathlib import Path
from typing import Optional

from reelcraft.models import FADE_IN_SEC

DEFAULT_THUMB_OFFSET_MS = 3000
MAX_CAPTION_LEN = 2200
IG_WARN_MAX_WIDTH = 1920
IG_WARN_MAX_BITRATE = 25_000_000
IG_WARN_MAX_BYTES = 300 * 1024 * 1024


def parse_thumb_offset_ms(raw: Optional[str], duration_sec: float) -> int:
    """Parse `--thumb-offset` (`4.5s` or `4500`) into integer milliseconds within video duration."""
    duration_ms = int(round(duration_sec * 1000))
    if duration_ms <= 0:
        raise ValueError(f"影片長度無效：{duration_sec}")

    if raw is None or not str(raw).strip():
        safe_default = int(round(max(DEFAULT_THUMB_OFFSET_MS, (FADE_IN_SEC + 0.5) * 1000)))
        return min(safe_default, max(0, duration_ms - 500))

    text = str(raw).strip().lower()
    if text.endswith("ms"):
        ms = int(round(float(text[:-2].strip())))
    elif text.endswith("s"):
        ms = int(round(float(text[:-1].strip()) * 1000.0))
    else:
        ms = int(text)

    if ms < 0 or ms >= duration_ms:
        raise ValueError(f"thumb_offset 必須介於 0 與 {duration_ms - 1} ms 之間（收到：{raw!r}）。")
    return ms
```

---

## Testing Strategy

- **測試框架**：Python 內建 `unittest`（`tests/test_instagram_publish.py`、`tests/test_publish_platform_router.py`），**100% 離線 Mock**（不呼叫真實 Meta/Google API、不依賴真實網路）。
- **必測範圍**：
  1. **Auth & Token (`test_instagram_publish.py`)**：Token 權限 `0600` 寫入、缺檔/損毀處理、`auth_mode` / `graph_base_url` 欄位、剩餘 `< 7 天` 且滿 `24h` 自動 refresh、未滿 `24h` 保護跳過、`facebook_login` 不誤呼叫 `refresh_access_token`、錯誤訊息與 query param token 遮蔽（絕不出現原文 token）。
  2. **Metadata & 預檢**：阻擋錯誤（`--preview`、非直式、片長超界、`thumb_offset` 越界、`caption > 2200`）與非阻擋警告（`width > 1920`、`bit_rate > 25M`、`size > 300 MB`、`has_faststart=False`、非 H.264/HEVC、hashtags `> 30`）、`format["bit_rate"]` fallback、`--prefer-1080p` 解析。
  3. **`thumb_offset` & 封面條**：預設避開 `FADE_IN_SEC`（`3000ms`）、短片夾限、`4.5s`/`4500ms`/`4500` 解析、長片尾端避開 `FADE_OUT_SEC`、Pillow 候選封面條 JPG 產出與尺寸檢查（使用合成測試圖或 mock `ffmpeg`）。
  4. **4 步驟 Resumable Upload**：init（`upload_type=resumable`、`graph_base_url` 可變）→ `rupload`（含 `offset` 斷點續傳、明確 `Content-Length` + 分塊串流 wrapper、checkpoint 20h TTL 失效與過期重建重試）→ status polling（`IN_PROGRESS` → `FINISHED`、`ERROR`/`EXPIRED` 立即失敗、timeout 保留 `container_id`）→ `media_publish` → best-effort `permalink`。
  5. **IG 草稿解析**：優先擷取 `### Instagram Reels 文案` 區塊、無專屬段落時回退 `parse_theme_publish_doc()` 並剔除 YT Chapters/URL/`#Shorts`。
  6. **防重複紀錄**：同 `(theme_id, edition, file_fingerprint)` 攔截、`--force` 放行、損毀 JSON `.bak` 備份。
  7. **Platform Router (`test_publish_platform_router.py`)**：預設 `--platform yt` 向下相容、`--platform all` 過濾橫式版別、純橫式專案全數略過 IG 時仍 `exit 0`、`--platform ig` 拒收 `--privacy private` 與 `--publish-at`、`--platform all` 拒收 `--draft`/`--token-path`/`--history-path`、`--poll-interval` 分平台預設（YT `8.0s` / IG `5.0s`）、YT 成功 IG 失敗時 exit code `1` 且保留 YT 紀錄並印出重試指令、`--platform ig` 拒絕 `update`。
  8. **回歸檢查**：`tests/test_youtube_publish.py` 全數通過、`ruff check reelcraft tests` 零錯誤。

---

## Boundaries

- **Always do（一律遵守）**：
  - 每次提交前執行完整 `unittest` 與 `ruff check reelcraft tests`。
  - 憑證、Token 與 `publish_history.json` 一律以原子寫入搭配 POSIX `0600` 權限儲存。
  - 維持既有 `reelcraft publish`（無 `--platform`）與 `reelcraft.youtube.__all__` 100% 向下相容。
  - 上傳前阻擋 `--preview` / `_PREVIEW`（除非明確加上 `--allow-preview`）。
- **Ask first（先詢問再做）**：
  - 新增任何第三方 pip 依賴。
  - 在完成單支真實 4K `9:16` Reel 實測前，加入自動轉檔（`--ig-transcode`）。
  - 修改既有 `~/.config/reelcraft/youtube/publish_history.json` 檔案結構。
  - 修改 `.github/workflows/ci.yml`。
- **Never do（絕對禁止）**：
  - 將任何 Token、Client Secret 或真實帳號憑證提交進 git。
  - 在 stdout、stderr、checkpoint 檔或例外訊息中印出未遮蔽的 `access_token`。
  - 未經使用者互動確認（且未明確指定 `--yes`）即呼叫 Instagram `media_publish` 直接公開發文。
  - 刪除或削弱既有 `tests/test_youtube_publish.py` 測試。

---

## Success Criteria

本規格於以下可驗證條件全數達成時視為完成：

- [ ] `reelcraft publish` 所有既有不帶 `--platform` 的指令行為不變，且 `tests/test_youtube_publish.py` 全數通過。
- [ ] `reelcraft publish upload --platform all` 對多版本（如 16:9 + 9:16）能正確把兩者送往 YT、僅把 `9:16` 送往 IG，並清楚印出橫式版本略過訊息。
- [ ] `reelcraft publish upload --platform ig` 針對 ReelCraft 預設 4K `9:16`（`2160×3840`、`hevc hvc1`、`45M`）不會誤阻擋，並能正確輸出寬度／碼率／檔案大小警告。
- [ ] `--thumb-offset` 支援預設避開片頭 `1.5s` 淡入、支援秒／毫秒格式且會擋下越界數值；`--preview-thumbs` 能產出帶時間戳標記的候選封面條 JPG。
- [ ] 四步驟 Resumable Upload 在離線 Mock 測試下完整涵蓋：正常發布、斷點續傳、轉檔輪詢失敗與逾時、以及成功後立即寫入 `publish_history.json`。
- [ ] `publish_history.json` 能攔截重複上傳，且在 `--platform all` 單邊失敗時完整保留已成功平台紀錄、回傳非零結束碼並輸出精準重試指令。
- [ ] 發布前互動摘要包含明確「無 `private` 草稿、確認後立即公開、不可 API 編輯」警示。
- [ ] 所有程式碼通過 `ruff check reelcraft tests` 與全套 `unittest`。
- [ ] 附齊 `docs/08-instagram-api-setup.md`（Creator 帳號切換、Meta App Instagram Login、Tester 邀請、Long-Lived Token 取得與匯入）。
- [x] **Phase 0 API 相容性驗證閘門（Pre-Coding Spike）**：已於 2026-12-27 實測完成——`facebook_login`（`https://graph.facebook.com` + `EAA...` SUAT，`expires_at: null`）可正常呼叫 `POST /v22.0/{user_id}/media`（`upload_type=resumable`）取得 `rupload.facebook.com/ig-api-upload/v27.0/{container_id}`，並通過 `GET offset`、`POST` 分塊串流上傳與 `status_code` 輪詢；`/me` 回傳 System User，故 IG 驗證必須走 `GET /{user_id}?fields=id,username`。
- [x] **前置實測閘門（Early Live 4K vs 1080p Validation Gate）**：已於 2026-12-27 以 `2024_東京井之頭恩賜公園_湖畔秋色_Reel_4K.mp4` 實測完成（未呼叫 `media_publish`）——**4K 原檔**（`2160×3840 / hevc hvc1 / 45.5 Mbps / 126.8 MB`）遭 Meta `HTTP 400 ProcessingFailedError` 拒收；**`renderer.py` 同款 1080p 檔**（`1080×1920 / h264_videotoolbox / 18M / AAC 256k / +faststart / 50.6 MB`）上傳 33.1s 後直達 `status_code: FINISHED`。

---

## Out of Scope (Deferred — V2 Backlog)

- **外部圖床／HTTPS Tunnel 上傳 `cover_url`** — V1 採原生 `thumb_offset` 達成零外部服務。
- **本機排程發布（`launchd` / `cron`）** — Instagram Graph API 不支援原生排程，V1 僅支援手動發布。
- **已發布 Reels 事後編輯（`update`）與自動刪文** — Instagram Graph API 不支援此能力。
- **Meta App Review 與多租戶 OAuth** — V1 鎖定個人自用 Development Mode + Instagram Tester。
- **Threads / TikTok 平台轉接器** — 待 `--platform` 介面於 V1 穩定後視需求擴充。

---

## Open Questions

目前無未決問題。原 3 項 Open Questions 均已確認並併入 V1 規格：
1. **真實 4K `9:16` 實測時機**：已列為 **Early Live Validation Gate**（完成最小 auth + upload 後優先實測，確認後再決定是否推進後續批次功能或啟動 V2 1080p 備案）。
2. **候選封面條預設行為**：IG `--dry-run`（含 `--platform all --dry-run` 的 IG 分支）預設自動產出，支援 `--no-preview-thumbs` 關閉。
3. **`draft --platform ig` 文案產生**：採 **IG 專屬**設計（規則轉換剔除 YT 時間戳/長網址，並搭配專屬 Gemini `--ai` Reels Prompt）。
