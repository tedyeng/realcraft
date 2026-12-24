# Implementation Plan: YouTube Publishing Pipeline (`reelcraft publish`)

- **Target Version:** `v2.7.0`
- **Status:** Draft (Proposed)
- **Date:** 2026-12-24

---

## Overview

本計畫規劃將 **YouTube Data API v3 自動發布流程** 整合進 ReelCraft（新增 `reelcraft/youtube.py` 與統一 CLI 第 8 個子命令 `reelcraft publish`），同時支援 **16:9 4K 60fps 橫式微電影**（最高 2–6 GB）與 **9:16 直式 YouTube Shorts**。

**核心原則（Zero-Regression Contract）：**
1. **100% 向下相容既有 32 支 `projects/*.py`**：`EditionSpec.youtube` 與 `ThumbnailSpec.edition` 皆為選用欄位且預設 `None`，所有既有主題檔不需任何修改即可正常運作。
2. **零新增必要執行期依賴**：沿用 `reelcraft/curator.py` 與 `reelcraft/critic.py` 的純 Python 標準庫實作風格（`urllib.request` ＋ `http.server` 本機 PKCE loopback），不強制引入龐大的 Google SDK 相依鏈，並讓離線單元測試易於 mock（官方 SDK 選用方案列於「Open Decisions」）。
3. **安全預設與防呆優先**：預設隱私狀態一律為 `private`、正式上傳前強制執行發布預檢（Preflight）、提供 `--dry-run` 預覽 payload、上傳前顯示摘要供互動確認（可加 `--yes` 跳過），並透過本地發布紀錄檔防止重複上傳。
4. **每個 Task 皆附明確 Acceptance Criteria 與驗證指令**，適合依 Phase 逐項推進與驗收。

---

## Architecture Decisions

### 1. 純標準庫 OAuth 2.0（RFC 8252 PKCE Loopback）與憑證隔離
- YouTube Data API v3 的 `videos.insert` **不支援 API Key 或 Service Account**，必須使用頻道擁有者的 **OAuth 2.0（Desktop App）** 授權。
- 採用 RFC 8252 標準本機 loopback（臨時啟動 `127.0.0.1:0` HTTP Server 接收回呼）搭配 PKCE（`S256`）取得 `access_token` / `refresh_token`，並於過期時自動更新。
- **最小權限 Scope**：
  - `https://www.googleapis.com/auth/youtube.upload`（上傳影片與縮圖）
  - `https://www.googleapis.com/auth/youtube`（支援 `playlistItems.insert`、`videos.update` 與查詢 `videos.list(part=processingDetails)`）
- **憑證隔離與安全性**：
  - `client_secret.json` 與 `token.json` 預設存放於 repo 外部 `~/.config/reelcraft/youtube/`（目錄權限 `chmod 700`、檔案權限 `chmod 600`）。
  - 支援環境變數 `REELCRAFT_YT_CLIENT_SECRET` 與 `REELCRAFT_YT_TOKEN_PATH` 覆寫路徑。
  - 於 `.gitignore` 補上防誤傳規則（`client_secret*.json`、`*youtube_token*.json`）。
- **2026 YouTube API 政策備註**：
  - 自 2026 年 11 月起，未經 Compliance Audit 驗證的 GCP 專案在預設配額內（每日 `100` 次 `videos.insert`、其餘端點共用 `10,000` units/day）**不再強制鎖定為 `private`**，可直接設定 `private` / `unlisted` / `public` 或排程發布。
  - OAuth Consent Screen 若停留在 `Testing` 狀態，Refresh Token 會在 **7 天後自動過期**；個人自用建議切換為 `In production`（免提交驗證，首次授權點選「進階 → 繼續」即可長期續期）。

### 2. 16 MB 串流分塊續傳（Streaming Resumable Upload）與跨程序斷點持久化
- 4K 60fps 長片（如 8 分鐘 Slow TV）體積達 **2–6 GB**，嚴禁比照 `reelcraft/critic.py` 以 `read_bytes()` 一次讀入記憶體。
- 改以固定 **16 MB** 分塊（YouTube 規範要求的 `256 KB` 整數倍）透過 `PUT` ＋ `Content-Range` 串流上傳，終端機即時顯示已傳 MB、百分比、速率（MB/s）與預估剩餘時間（ETA）。
- 遇到暫時性 `5xx` 或網路中斷時，送出 `Content-Range: bytes */<total_size>` 查詢 `308 Resume Incomplete` 回傳的實際已接收偏移量，並以指數退避重試續傳。
- 將進行中的上傳狀態 `(upload_uri, file_fingerprint, video_path, metadata_hash)` 持久化寫入 `tmp/yt_upload_sessions/<hash>.json`；即使終端機關閉或休眠中斷，重跑同一指令仍可從斷點無縫續傳。

### 3. 四層中繼資料解析與 YouTube 章節合規驗證
- **Metadata 解析優先順序（高 → 低）**：
  1. CLI 參數覆寫（`--title`、`--description-file`、`--thumbnail`、`--privacy`、`--publish-at`、`--playlist`）
  2. 經人工微調的發布草稿檔 `tmp/publish_<theme_id>_<edition>.json`
  3. 專案檔內的 `EditionSpec.youtube`（`YouTubePublishSpec`）
  4. 自動解析既有 `docs/themes/<theme_id>.md`（`【標題】`／`【說明】` 區塊）＋ `docs/themes/<theme_id>_timeline.md` 最新章節（或搭配 `--ai` 由 Gemini 依 `docs/04-youtube-publishing-and-thumbnails.md` 範本生成 SEO 草稿）
- **擴充 `reelcraft/timeline.py` 新增 `validate_youtube_chapters()`**，嚴格驗證 YouTube 自動章節 3 大生效條件：
  1. 第一個章節必須為 `00:00`
  2. 至少包含 **3 個** 按時間遞增的章節
  3. 每個章節長度至少 **10 秒**
- **YouTube Data API 欄位預檢**：
  - `title` ≤ 100 字元且不含 `<` / `>`
  - `description` ≤ 5,000 字元
  - `tags` 總字元 ≤ 500
  - 一律明確送出 `status.privacyStatus`（不依賴 API 預設值）與 `status.selfDeclaredMadeForKids`（預設 `False`）
  - `snippet.categoryId` 預設 `"19"`（Travel & Events）；`snippet.defaultLanguage` 預設 `"zh-Hant"`
  - 若指定 `publishAt`，必須為未來時間的 RFC 3339 字串且 `privacyStatus` 強制設為 `"private"`

### 4. 16:9 橫式長片 vs. 9:16 YouTube Shorts 差異處理
- 當 `project.is_vertical`（或 `ffprobe` 偵測 `height > width`）且片長 ≤ 180 秒時，自動識別為 **YouTube Shorts** 模式：
  - 若片長介於 60–180 秒，主動提醒第三方 Content ID 版權宣告在 >60s Shorts 可能造成全球封鎖。
  - 可選擇自動確保包含 `#Shorts` 標籤。
- **Shorts 縮圖關鍵時序**：依 YouTube Data API v3 官方文件（2026-12），對 Shorts 呼叫 `thumbnails.set` **必須等待 `videos.list(part=processingDetails)` 回報 `processingStatus == "succeeded"` 後再送出**，否則自訂封面可能無法套用；上傳器需支援可設定逾時與輪詢間隔的等待機制。
- **防誤傳預覽版**：預檢階段檢查檔名與 `ffprobe` 解析度／音軌，若偵測到 `_PREVIEW.mp4` 或 720p 分享版則預設阻擋，需明確指定 `--allow-preview` 才放行。

### 5. 防重複上傳與免重傳更新機制
- 於 `~/.config/reelcraft/youtube/publish_history.json` 記錄上傳結果，以 `(theme_id, edition, file_fingerprint)` 對應 `video_id`、觀看網址、上傳時間與最後更新狀態。
- 重複對同一檔案執行 `upload` 時主動攔截提醒，並建議改用 `reelcraft publish update <video_id>`（除非明確指定 `--force`）。
- 上傳完成後輸出觀看連結 `https://youtu.be/<video_id>` 與後台編輯連結 `https://studio.youtube.com/video/<video_id>/edit`。

---

## CLI Interface Specification

統一註冊為 `reelcraft publish` 子命令（`reelcraft/cli.py`）：

```bash
# 1. 一次性 OAuth 2.0 PKCE 授權與頻道身分驗證
reelcraft publish auth [--client-secret PATH] [--token-path PATH]

# 2. 彙整既有文案與時間軸（或呼叫 Gemini AI）產出可編輯發布草稿 JSON
reelcraft publish draft <theme_id> --edition <ed> [--ai] [--out PATH]

# 3. 執行預檢並串流上傳影片、自訂縮圖與播放清單
reelcraft publish upload <theme_id> --edition <ed> \
  [--video PATH] [--draft PATH] \
  [--title TEXT] [--description-file PATH] [--thumbnail PATH] \
  [--privacy {private,unlisted,public}] \
  [--publish-at RFC3339] [--playlist NAME] \
  [--allow-preview] [--dry-run] [--yes] [--force] \
  [--wait-processing-timeout SEC]

# 4. 查詢已上傳影片的轉檔進度（processingDetails）與發布狀態
reelcraft publish status <video_id>

# 5. 不重傳影片，僅更新標題、說明、章節、縮圖或隱私狀態
reelcraft publish update <video_id> \
  [--from-draft PATH] [--title TEXT] [--description-file PATH] \
  [--thumbnail PATH] [--privacy {private,unlisted,public}] [--yes]
```

---

## Dependency Graph & Parallelization

```text
Phase 1 — MVP（核心授權、串流續傳、縮圖、狀態與更新）
├── Task 1: 資料模型擴充 (models.py)、章節驗證 (timeline.py) 與 .gitignore/.env.example
│      │
│      ├──► Task 2: OAuth 2.0 PKCE Loopback 與 Token 管理 (reelcraft/youtube.py)
│      │       │
│      │       ▼
│      └──► Task 3: 發布前預檢、16 MB 分塊續傳、縮圖上傳、status/update (reelcraft/youtube.py)
│              │
│              ▼
│           Task 4: 註冊 reelcraft publish CLI、離線測試 tests/test_youtube_publish.py 與 GCP 設定文件

Phase 2 — 文案解析、AI 草稿、播放清單與防重複護欄
├── Task 5: docs/themes/<id>.md + _timeline.md 自動解析與 publish draft [--ai]
├── Task 6: --playlist 查詢／加入播放清單與 publish_history.json 防重複護欄  [可與 Task 5 平行]
│      │
│      ▼
└── Task 7: 草稿解析、AI 文案（mock）、播放清單與防重複紀錄整合測試

Phase 3 — 算圖工作流串接與多版本批次排程發布
├── Task 8: 於 run_theme_cli 接入選用 --publish 旗標
└── Task 9: 多版本 (short/A/B/C) 批次錯開排程與說明欄互連，更新 README / CHANGELOG
```

---

## Task List Summary

### Phase 1: MVP（授權、大檔續傳、縮圖與基礎 CLI）
- [ ] **Task 1:** 擴充 `reelcraft/models.py`、`reelcraft/timeline.py` 與 `.gitignore` / `.env.example`
- [ ] **Task 2:** 於 `reelcraft/youtube.py` 實作 OAuth 2.0 PKCE 本機 loopback 授權、Token 自動刷新與頻道驗證
- [ ] **Task 3:** 於 `reelcraft/youtube.py` 實作預檢、16 MB 串流續傳（含 `308` 斷點查詢與 checkpoint）、縮圖上傳（含 Shorts 輪詢）、`status` 與 `update`
- [ ] **Task 4:** 註冊 `reelcraft publish` 子命令、建立 `tests/test_youtube_publish.py` 與 GCP 設定指南

### Checkpoint 1: Phase 1 MVP 驗收
- [ ] `.venv/bin/ruff check .` 零錯誤且全部既有 89 項測試零回歸
- [ ] `tests/test_youtube_publish.py` 完整覆蓋 OAuth、分塊續傳、`308` 斷點復原、Shorts 縮圖等待與預檢攔截
- [ ] 實機完成一次 `--dry-run` 與一支 `private` 測試影片上傳（含自訂縮圖與 `status` 查詢）

### Phase 2: 文案整合、播放清單與防重複上傳
- [ ] **Task 5:** 實作 `docs/themes/<id>.md` ＋ `_timeline.md` 自動解析與 `reelcraft publish draft [--ai]`
- [ ] **Task 6:** 實作 `--playlist` 自動查找／加入播放清單與 `publish_history.json` 防重複護欄
- [ ] **Task 7:** 補齊 Phase 2 整合測試（文案解析、mocked Gemini SEO 草稿、播放清單與重複上傳攔截）

### Checkpoint 2: Phase 2 整合驗收
- [ ] 對既有橫式（如 `hakuba_happo_2026`）與直式（如 `matcha_mochi_taro_basque_2026_reel`）專案成功產出合法草稿 JSON 並通過章節／欄位預檢
- [ ] 重複上傳相同指紋檔案會正確攔截並引導改用 `publish update`

### Phase 3: 工作流串接與多版本排程
- [ ] **Task 8:** 於 `reelcraft/cli.py` 的 `run_theme_cli` 接入 `--publish` 選用旗標
- [ ] **Task 9:** 支援多版本（`short` / `A` / `B` / `C`）批次排程發布與說明欄互連，同步更新 `README.md` 與 `CHANGELOG.md`

### Checkpoint 3: Phase 3 驗收
- [ ] `reelcraft render <id> --edition short --thumbnails --publish --dry-run` 端到端通過
- [ ] CI 與全套測試通過，文件與 CLI `--help` 說明一致

---

## Detailed Tasks

## Task 1: 資料模型擴充、YouTube 章節驗證與安全規則

**Files:** `reelcraft/models.py`, `reelcraft/timeline.py`, `.gitignore`, `.env.example`

**Changes:**
- 在 `reelcraft/models.py` 新增 `YouTubePublishSpec` dataclass（`title`, `description`, `tags`, `category_id="19"`, `default_language="zh-Hant"`, `privacy_status="private"`, `made_for_kids=False`, `playlist=None`, `thumbnail_filename=None`, `recording_date=None`）。
- 在 `EditionSpec` 新增選用欄位 `youtube: Optional[YouTubePublishSpec] = None`。
- 在 `ThumbnailSpec` 新增選用欄位 `edition: Optional[str] = None`，讓各版本能精準對應專屬縮圖檔。
- 在 `reelcraft/timeline.py` 新增純函式 `validate_youtube_chapters(chapters: List[str], total_dur: Optional[float] = None) -> List[str]`，回傳違規訊息清單（檢查 `00:00` 起頭、≥ 3 章節、每段 ≥ 10 秒）。
- 在 `.gitignore` 加入 `client_secret*.json` 與 `*youtube_token*.json`；在 `.env.example` 註解補上 `REELCRAFT_YT_CLIENT_SECRET` / `REELCRAFT_YT_TOKEN_PATH` 選用說明。

**Acceptance Criteria:**
- 所有 32 支既有 `projects/*.py` 零修改即可通過載入驗證。
- `validate_youtube_chapters()` 正確攔截缺少 `00:00`、少於 3 段與間隔 < 10 秒的章節清單。

**Verification:**
- `REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest tests/test_render_engine.py -v`

---

## Task 2: OAuth 2.0 PKCE Loopback 授權與 Token 管理

**File:** `reelcraft/youtube.py`

**Changes:**
- 實作憑證路徑解析（優先序：CLI 參數 → 環境變數 `REELCRAFT_YT_CLIENT_SECRET` / `REELCRAFT_YT_TOKEN_PATH` → `~/.config/reelcraft/youtube/{client_secret,token}.json`）。
- 實作 RFC 8252 PKCE（`code_verifier` + `S256` `code_challenge`）本機 `127.0.0.1:0` loopback 授權流程，自動開啟瀏覽器並於取得授權碼後交換 `access_token` / `refresh_token`。
- 目錄與憑證寫入強制設定 `chmod 700` / `chmod 600`（原子寫入暫存檔後 `os.replace`）。
- 實作自動 Token 刷新與 `channels.list(part="snippet", mine=True)` 頻道身分驗證，明確提示授權對應的頻道名稱與 ID。

**Acceptance Criteria:**
- 憑證不會寫入 repo 目錄，且檔案權限符合 `0600`。
- Token 過期時會自動使用 `refresh_token` 更新並回存；若遭遇 `invalid_grant` 則輸出清楚的重新授權提示（含 Consent Screen Testing 7 天過期說明）。

**Verification:**
- 離線 mock `urllib.request.urlopen` 測試授權碼交換、PKCE 參數與 Token 自動刷新流程。

---

## Task 3: 發布預檢、16 MB 串流分塊續傳、縮圖上傳與狀態／更新

**File:** `reelcraft/youtube.py`

**Changes:**
- **發布前預檢 `validate_upload_request()`**：
  - 檢查影片存在性與 `ffprobe` 串流資訊（阻擋 `_PREVIEW.mp4` 與 720p 檔，除非 `--allow-preview`）。
  - 檢查 `title`（≤100、無 `<`/`>`）、`description`（≤5,000）、`tags` 總字元（≤500）、`publishAt`（未來 RFC 3339 且 `privacyStatus == "private"`）、縮圖大小（≤ 2 MB，且為 JPEG/PNG）。
  - 呼叫 `validate_youtube_chapters()` 驗證說明欄章節並輸出警告。
  - 偵測 9:16 直式且 ≤180s 的 Shorts（若 >60s 提示 Content ID 封鎖風險）。
- **16 MB 串流分塊續傳 `upload_video_resumable()`**：
  - 以 `16 * 1024 * 1024` bytes 分塊串流讀取並送出 `PUT` ＋ `Content-Range`（記憶體佔用固定 O(1)）。
  - 即時輸出已上傳 MB、%、平均速率與 ETA。
  - `5xx` 或連線中斷時查詢 `Content-Range: bytes */<size>` 取得 `308` offset，以指數退避續傳；若回傳 `403 quotaExceeded` 立即停止不盲目重試。
  - 斷點狀態寫入 `tmp/yt_upload_sessions/<hash>.json`，重跑可自動續傳，完成後自動清除 session 檔。
- **縮圖上傳 `upload_thumbnail()` 與 Shorts 輪詢**：
  - 呼叫 `/upload/youtube/v3/thumbnails/set` 上傳二進位縮圖。
  - 若為 Shorts，先輪詢 `videos.list(part="processingDetails")` 至 `processingStatus == "succeeded"` 再呼叫 `thumbnails.set`。
- **`get_video_status()` 與 `update_video_metadata()`**：
  - 查詢轉檔狀態、畫質處理結果與隱私設定；支援在不重傳影片的情況下更新標題、說明、章節、縮圖與隱私狀態。

**Acceptance Criteria:**
- 上傳 4K 大檔過程不呼叫 `read_bytes()`，單次緩衝上限 16 MB。
- 模擬第 2 塊 503 中斷與跨程序斷點復原皆可精準從伺服器回報 offset 續傳至完成。
- Shorts 必先觀察到 `processingStatus == "succeeded"` 才送出 `thumbnails.set`。

**Verification:**
- `tests/test_youtube_publish.py` 全數通過。

---

## Task 4: CLI 子命令註冊、離線測試套件與 GCP 設定文件

**Files:** `reelcraft/cli.py`, `tests/test_youtube_publish.py`, `docs/07-youtube-api-setup.md`（或補充於 `docs/04-youtube-publishing-and-thumbnails.md`）

**Changes:**
- 在 `reelcraft/cli.py` 註冊第 8 個子命令 `publish`，轉導至 `reelcraft.youtube.main(rest)`。
- 撰寫 `tests/test_youtube_publish.py`，涵蓋：
  - `validate_youtube_chapters()` 與所有欄位／預覽檔／排程時間／`#Shorts` 預檢
  - OAuth PKCE 參數產生、Token 刷新與 `0600` 檔案權限
  - 16 MB 分塊續傳、`308 Resume Incomplete` offset 復原、跨程序 checkpoint 續傳與 `403 quotaExceeded` fail-fast
  - Shorts 輪詢 `processingDetails` 後才呼叫 `thumbnails.set`
  - `status`、`update` 與 `--dry-run` 不發送任何 HTTP 請求
- 新增 GCP 設定指南（建立專案、啟用 YouTube Data API v3、建立 Desktop OAuth Client ID、將 Consent Screen 切換為 `In production` 避免 7 天過期、放置 `client_secret.json`）。

**Acceptance Criteria:**
- `.venv/bin/reelcraft publish --help` 與 `python -m reelcraft publish --help`（於 repo 外部 `/tmp` 執行）正常運作。
- `.venv/bin/ruff check .` 與全套 `unittest` 零錯誤通過。

---

## Task 5: 既有主題文案解析與 `reelcraft publish draft [--ai]`

**Files:** `reelcraft/youtube.py`

**Changes:**
- 實作 `parse_theme_publish_doc(theme_id, ed_key)`，自動解析 `docs/themes/<theme_id>.md` 的 `【標題】`／`【說明】` 區塊，並以 `docs/themes/<theme_id>_timeline.md` 的最新自動章節替換或補齊 `⏱ 章節時間軸`。
- 實作 `reelcraft publish draft <theme_id> --edition <ed> [--ai]`，輸出可編輯的 `tmp/publish_<theme_id>_<ed>.json`。
- `--ai` 選用參數呼叫既有 Gemini API helper（`reelcraft.curator.resolve_gemini_api_key` / `call_gemini_json`），依 `docs/04-youtube-publishing-and-thumbnails.md` 規範產出標題、說明文案、標籤與章節草稿。

**Acceptance Criteria:**
- 可正確解析 `docs/themes/hakuba_happo_2026.md`（多版本區塊）與 `_timeline.md` 章節。
- `--ai` 模式共用既有 `GEMINI_API_KEY` 與 JSON dict 驗證，缺金鑰時 fail-fast 報錯。

---

## Task 6: 播放清單整合與防重複上傳護欄

**Files:** `reelcraft/youtube.py`

**Changes:**
- 實作 `--playlist <name>`：透過 `playlists.list(mine=True)` 依名稱匹配既有播放清單（找不到時清楚提示，不擅自建立或提供確認選項後呼叫 `playlists.insert`），並透過 `playlistItems.insert` 加入剛上傳的影片。
- 實作 `~/.config/reelcraft/youtube/publish_history.json`（以 `(theme_id, edition, file_fingerprint)` 為鍵記錄 `video_id`、標題、隱私狀態、URL 與時間戳；檔案指紋結合 `size` 與首尾 1 MB SHA-256 避免掃描整個 6 GB 檔）。
- 重複執行 `upload` 時輸出既有影片連結並中止，提示改用 `reelcraft publish update <video_id>` 或加上 `--force` 重新上傳。

**Acceptance Criteria:**
- 計算 4K 大檔指紋只需讀取首尾 1 MB（< 10ms）。
- 同 `(theme_id, edition, fingerprint)` 第二次上傳會被攔截。

---

## Task 7: Phase 2 整合測試

**File:** `tests/test_youtube_publish.py`

**Changes:**
- 補齊 `docs/themes/hakuba_happo_2026.md` 真實格式解析測試、直式 `_reel` 草稿測試、mocked Gemini `--ai` 生成測試、播放清單查詢／加入測試與防重複上傳攔截／`--force` 放行測試。

**Verification:**
- `REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest tests/test_youtube_publish.py -v`

---

## Task 8: 串接 `reelcraft render --publish`

**File:** `reelcraft/cli.py`

**Changes:**
- 在 `run_theme_cli` 新增選用 `--publish`（與 `--dry-run` / `--privacy` / `--publish-at` 透傳）旗標；僅在正式 4K 算圖完成後（禁止搭配 `--preview` 除非加 `--allow-preview`）自動呼叫發布流程。

**Acceptance Criteria:**
- 不帶 `--publish` 時現有 `render` 行為 100% 不變。
- `--preview --publish` 預設會被阻擋提醒。

---

## Task 9: 多版本批次錯開排程與文件收尾

**Files:** `reelcraft/youtube.py`, `reelcraft/cli.py`, `README.md`, `CHANGELOG.md`

**Changes:**
- 支援指定多個版本（如 `--edition short,A,B,C` 或 `--edition all`）搭配 `--schedule-interval` 批次計算錯開 `publishAt` 排程時間，並於上傳完畢後支援以 `videos.update` 在各版本說明欄自動互連其他版本連結。
- 更新 `README.md` CLI 速查表（8 大子命令）與 `CHANGELOG.md`（`v2.7.0`）。

**Verification:**
- `.venv/bin/ruff check .`
- `node --check tools/record_parallax.mjs && node --check reelcraft/parallax_template/app.js`
- `REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest discover -s tests -v`

---

## Open Decisions（實作前待確認）

1. **相依套件取捨**：確認採用 **純 Python 標準庫（零新增依賴，支援跨程序斷點續傳）**，或改用 Google 官方套件（`google-api-python-client` ＋ `google-auth-oauthlib` 作為 `pyproject.toml` 選用 extra `[youtube]`）。
2. **主力文案維護方式**：確認日常主力流程偏好將文案寫在 `projects/<theme_id>.py`（`EditionSpec.youtube`）、維持在 `docs/themes/<theme_id>.md` 自動解析，或以 `reelcraft publish draft --ai` 生成 JSON 後微調上傳（三者皆已納入四層優先序設計）。
3. **實作範圍**：確認先交付 **Phase 1 MVP** 並以 `private` 測試片實測，或一次實作 **Phase 1 ＋ Phase 2**。
