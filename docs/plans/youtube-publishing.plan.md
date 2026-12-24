# Implementation Plan: YouTube Publishing Pipeline (`reelcraft publish`)
Target Version: v2.7.0
Status: Implemented (All 3 Phases — Pending Live Private Test)
Date: 2026-12-24

## Overview

本計畫規劃將 YouTube Data API v3 自動發布流程整合進 ReelCraft（新增 `reelcraft/youtube/` 子套件與統一 CLI 第 8 個子命令 `reelcraft publish`），同時支援 16:9 4K 60fps 橫式微電影（最高 2–6 GB）與 9:16 直式 YouTube Shorts。

核心原則（Zero-Regression Contract）：

- 100% 向下相容既有 32 支 `projects/*.py`：`EditionSpec.youtube` 與 `ThumbnailSpec.edition` 皆為選用欄位且預設 `None`，所有既有主題檔不需任何修改即可正常運作。
- 零新增必要執行期依賴：沿用 `reelcraft/curator.py` 與 `reelcraft/critic.py` 的純 Python 標準庫實作風格（`urllib.request` ＋ `http.server` 本機 PKCE loopback），不強制引入龐大的 Google SDK 相依鏈，並讓離線單元測試易於 mock。
- 安全預設與防呆優先：預設隱私狀態一律為 `private`、正式上傳前強制執行發布預檢（Preflight）、提供 `--dry-run` 預覽 payload、上傳前顯示摘要供互動確認（可加 `--yes` 跳過），並透過本地發布紀錄檔防止重複上傳。
- 依 Phase 分階段交付：每個 Phase 獨立開立 PR 並附明確 Acceptance Criteria 與驗證指令，先完成 Phase 1 MVP 並實機驗證後再推進 Phase 2 與 Phase 3。

## Architecture Decisions

### 1. 模組拆分（`reelcraft/youtube/` 子套件）
避免單一檔案膨脹至 1,500+ 行，採精簡子套件結構：
- `reelcraft/youtube/__init__.py`：公開介面與 `main()` 進入點
- `reelcraft/youtube/auth.py`：OAuth 2.0 PKCE Loopback、Token 持久化與自動刷新
- `reelcraft/youtube/uploader.py`：16 MB 串流分塊續傳、Session 斷點管理、縮圖上傳、Shorts 轉檔輪詢、`status` / `update`
- `reelcraft/youtube/metadata.py`：發布預檢、欄位與章節驗證、四層中繼資料合併
- `reelcraft/youtube/cli.py`：CLI 參數解析、摘要互動確認與輸出格式
- Phase 2 新增：`reelcraft/youtube/draft.py`（`docs/themes/<id>.md` ＋ `_timeline.md` 解析與 Gemini `--ai` 草稿）與 `reelcraft/youtube/history.py`（播放清單與 `publish_history.json` 防重複護欄）

### 2. 純標準庫 OAuth 2.0（RFC 8252 PKCE Loopback）與憑證隔離
- YouTube Data API v3 的 `videos.insert` 不支援 API Key 或 Service Account，必須使用頻道擁有者的 OAuth 2.0（Desktop App）授權。
- 採用 RFC 8252 標準本機 loopback（臨時啟動 `127.0.0.1:0` HTTP Server 接收回呼）搭配 PKCE（S256）與隨機 `state` 參數（防 CSRF）取得 `access_token` / `refresh_token`，並於過期時自動更新。
  - Token 交換與刷新 POST 請求需一併帶入 `client_secret.json` 中的 `installed.client_secret`（Google OAuth Desktop App 規範要求）。
  - Loopback server 需以迴圈處理請求直到收到指定 callback 路徑（略過瀏覽器自動發出的 `/favicon.ico` 等無關請求），並設定逾時（預設 120–180 秒）避免終端機無限卡住。
- 最小權限 Scope：
  - `https://www.googleapis.com/auth/youtube.upload`（上傳影片與縮圖）
  - `https://www.googleapis.com/auth/youtube`（支援 `playlistItems.insert`、`videos.update` 與查詢 `videos.list(part=processingDetails)`）
- 憑證隔離與安全性：
  - `client_secret.json` 與 `token.json` 預設存放於 repo 外部 `~/.config/reelcraft/youtube/`（目錄權限 `chmod 700`、檔案權限 `chmod 600`，原子寫入暫存檔後 `os.replace`）。
  - 支援環境變數 `REELCRAFT_YT_CLIENT_SECRET` 與 `REELCRAFT_YT_TOKEN_PATH` 覆寫路徑。
  - 於 `.gitignore` 補上防誤傳規則（`client_secret*.json`、`*youtube_token*.json`）。
- 2026 YouTube API 政策備註：
  - 自 2026 年 11 月起，未經 Compliance Audit 驗證的 GCP 專案在預設配額內（每日 100 次 `videos.insert`、其餘端點共用 10,000 units/day）不再強制鎖定為 `private`，可直接設定 `private` / `unlisted` / `public` 或排程發布。
  - OAuth Consent Screen 若停留在 Testing 狀態，Refresh Token 會在 7 天後自動過期；個人自用建議切換為 In production（免提交驗證，首次授權點選「進階 → 繼續」即可長期續期）。

### 3. 16 MB 串流分塊續傳（Streaming Resumable Upload）與跨程序斷點持久化
- 4K 60fps 長片（如 8 分鐘 Slow TV）體積達 2–6 GB，嚴禁比照 `reelcraft/critic.py` 以 `read_bytes()` 一次讀入記憶體。
- 改以固定 16 MB 分塊（YouTube 規範要求的 256 KB 整數倍）透過 `PUT` ＋ `Content-Range` 串流上傳，終端機即時顯示已傳 MB、百分比、速率（MB/s）與預估剩餘時間（ETA）。
- `urllib.request` 標準庫關鍵處理：
  - 自訂 `NoRedirectHandler`（繼承 `urllib.request.HTTPRedirectHandler`）停用自動轉址，避免 3xx 導致 16 MB body 或 Bearer token 被意外轉導。
  - 明確捕捉 `urllib.error.HTTPError` 且 `code == 308` 作為正常分塊回應：讀取 `Range: bytes=0-<end>` 取得下一偏移量 `end + 1`（若 `Range` header 缺省則視為 offset `0`），並確實關閉回應物件避免 socket 洩漏。
  - 長時間上傳或跨天續傳遇到 `401` 時，單一分塊最多刷新 `access_token` 並重試 1 次，刷新後先送 `Content-Range: bytes */<total_size>` 同步實際 offset 再續傳（避免 token 被撤銷時陷入無窮迴圈）；遇到 `404` / `410 Gone` 時，清除過期 session checkpoint 並自動重建上傳 session。
  - 遇到暫時性 5xx 或網路中斷時，送出 `Content-Range: bytes */<total_size>` 查詢 `308 Resume Incomplete` 回傳的實際已接收偏移量，並以指數退避重試續傳；若回傳 `403 quotaExceeded` 立即 fail-fast 停止。
- 進行中的上傳狀態 `(upload_uri, file_fingerprint, video_path, metadata_hash)` 持久化寫入 repo 外部的 `~/.cache/reelcraft/youtube/sessions/<hash>.json`（目錄 `chmod 700`、檔案 `chmod 600`），避免具上傳權限的 `upload_uri` 落入 repo 內的 `tmp/`；重跑續傳時若偵測到 `metadata_hash` 已變更（使用者修改過標題／說明等），必須廢棄並刪除舊 checkpoint 重建上傳 session（因舊 `upload_uri` 已綁定舊 metadata）。

### 4. 四層中繼資料解析、Read-Modify-Write 更新與章節合規驗證
- Metadata 解析優先順序（高 → 低）：
  1. CLI 參數覆寫（`--title`、`--description-file`、`--thumbnail`、`--privacy`、`--publish-at`、`--playlist`）
  2. 經人工微調的發布草稿檔 `tmp/publish_<theme_id>_<edition>.json`
  3. 專案檔內的 `EditionSpec.youtube`（`YouTubePublishSpec`，建議專責存放 `category_id`、`playlist`、`thumbnail_filename` 等結構化固定欄位）
  4. 自動解析既有 `docs/themes/<theme_id>.md`（【標題】／【說明】區塊）＋ `docs/themes/<theme_id>_timeline.md` 最新章節（Phase 2；Phase 1 在未傳 `--title` / `--draft` / `EditionSpec.youtube.title` 時，預設以 `f"{project.title_main} — {ed.name}"` 作為標題 fallback，並支援免 `<theme_id>` 的獨立 `--video <path>` 上傳）。
- **`videos.update` 強制採用 Read-Modify-Write 與可寫白名單**：
  - YouTube Data API v3 的 `videos.update(part="snippet,status")` 屬全量覆蓋，遺漏 `categoryId` 會報 `400`，遺漏 `description` / `tags` 會清空既有內容，且回傳結果含唯讀欄位。
  - `update_video_metadata()` 必須先呼叫 `videos.list(part="snippet,status", id=video_id)` 讀回現值，僅保留可寫白名單欄位（`snippet`: `title`, `description`, `tags`, `categoryId`, `defaultLanguage`, `defaultAudioLanguage`；`status`: `privacyStatus`, `publishAt`, `selfDeclaredMadeForKids`, `embeddable`, `license`, `publicStatsViewable`），僅合併使用者明確提供的欄位並只送出有異動的 `part`。
  - 當明確將 `privacyStatus` 改為 `"public"` 或 `"unlisted"` 時，主動移除既有 `status.publishAt` 避免 API 回傳 `400`；若本次僅更新 `--thumbnail`，則完全跳過 `videos.list` 與 `videos.update` 直接呼叫 `thumbnails.set`。
- 擴充 `reelcraft/timeline.py` 新增 `validate_youtube_chapters()`，嚴格驗證 YouTube 自動章節條件：
  - 接受 `0:00` / `00:00` / `0:00:00` / `00:00:00` 格式，第一個章節必須為 `0` 秒起頭
  - 至少包含 3 個嚴格時間遞增且無重複的章節
  - 每個章節長度至少 10 秒（若提供 `total_dur`，一併檢查最後一段 ≥ 10 秒且無時間戳超過總片長）
- YouTube Data API 欄位預檢：
  - `title` ≤ 100 字元且不含 `<` / `>`
  - `description` ≤ 5,000 字元
  - `tags` 總字元 ≤ 500：比照 YouTube 實際計算規則（含逗號與多字標籤雙引號），以 `len(",".join(f'"{t}"' if " " in t else t for t in tags)) <= 500` 保守驗證
  - 一律明確送出 `status.privacyStatus`（不依賴 API 預設值）與 `status.selfDeclaredMadeForKids`（預設 `False`）
  - `snippet.categoryId` 預設 `"19"`（Travel & Events）；`snippet.defaultLanguage` 預設 `"zh-Hant"`
  - 若指定 `publishAt`，必須為未來時間的 RFC 3339 字串且 `privacyStatus` 強制設為 `"private"`

### 5. 16:9 橫式長片 vs. 9:16 YouTube Shorts 差異處理
- 當 `project.is_vertical`（或 `ffprobe` 偵測 `height > width`）且片長 ≤ 180 秒時，自動識別為 YouTube Shorts 模式：
  - 若片長介於 60–180 秒，主動提醒第三方 Content ID 版權宣告在 >60s Shorts 可能造成全球封鎖；若落在 179.5–180.5 秒邊界區間亦輸出提醒。
  - 可選擇自動確保包含 `#Shorts` 標籤。
- Shorts 縮圖關鍵時序：依 YouTube Data API v3 官方文件（2026-12），對 Shorts 呼叫 `thumbnails.set` 必須等待 `videos.list(part=processingDetails)` 回報 `processingStatus == "succeeded"` 後再送出，否則自訂封面可能無法套用：
  - 輪詢支援可設定逾時（預設 300 秒）與輪詢間隔（預設 5–10 秒）。
  - 遇到終止失敗狀態 `failed` 或 `terminated` 時立即 fail-fast 報錯，不無謂空等至逾時。
- 防誤傳預覽版：預檢階段檢查檔名與 `ffprobe` 解析度／音軌，若偵測到 `_PREVIEW.mp4` 或 720p 分享版則預設阻擋，需明確指定 `--allow-preview` 才放行。

### 6. 防重複上傳、部分成功紀錄與免重傳更新機制
- **Phase 1 即時防遺失輸出**：`upload_video_resumable()` 取得 `video_id` 後，在開始 Shorts 轉檔輪詢或上傳縮圖之前，立即輸出 `video_id`、`https://youtu.be/<video_id>` 與 `https://studio.youtube.com/video/<video_id>/edit`，確保即使後置步驟失敗也不會遺失已上傳影片的識別碼。
- **Phase 2 本地發布紀錄**：於 `~/.config/reelcraft/youtube/publish_history.json`（原子寫入暫存檔後 `os.replace`）記錄上傳結果，以 `(theme_id, edition, file_fingerprint)` 對應 `video_id`、觀看網址、上傳時間與各步驟狀態（`video_uploaded`、`thumbnail_set`、`playlist_added`）。
  - 在 `upload_video_resumable()` 取得 `video_id` 後即刻寫入 `publish_history.json`（早於縮圖輪詢／上傳與加入播放清單）；即使後續縮圖或播放清單步驟失敗，也不會導致下次重跑時重複上傳整支數 GB 影片，並明確引導改用 `reelcraft publish update <video_id>` 補做。
  - 重複對同一檔案執行 `upload` 時主動攔截提醒，建議改用 `reelcraft publish update <video_id>`（除非明確指定 `--force`）。

## CLI Interface Specification

統一註冊為 `reelcraft publish` 子命令（`reelcraft/cli.py`）：

```bash
# 1. 一次性 OAuth 2.0 PKCE 授權與頻道身分驗證
reelcraft publish auth [--client-secret PATH] [--token-path PATH] [--timeout SEC]

# 2. 彙整既有文案與時間軸（或呼叫 Gemini AI）產出可編輯發布草稿 JSON（Phase 2）
reelcraft publish draft <theme_id> --edition <ed> [--ai] [--out PATH]

# 3. 執行預檢並串流上傳影片、自訂縮圖與播放清單（支援免 <theme_id> 之獨立 --video）
reelcraft publish upload [theme_id] [--edition <ed>] \
  [--video PATH] [--draft PATH] \
  [--title TEXT] [--description-file PATH] [--tags TAGS] [--thumbnail PATH] \
  [--category-id ID] [--privacy {private,unlisted,public}] \
  [--publish-at RFC3339] [--playlist NAME] \
  [--allow-preview] [--dry-run] [--yes] [--force] \
  [--wait-processing-timeout SEC] [--poll-interval SEC]

# 4. 查詢已上傳影片的轉檔進度（processingDetails）與發布狀態
reelcraft publish status <video_id>

# 5. 不重傳影片，採 Read-Modify-Write 更新標題、說明、章節、縮圖、隱私或排程時間
reelcraft publish update <video_id> \
  [--from-draft PATH] [--title TEXT] [--description-file PATH] [--tags TAGS] \
  [--thumbnail PATH] [--privacy {private,unlisted,public}] [--publish-at RFC3339] [--yes]
```

## Dependency Graph & Parallelization

```
Phase 1 — MVP（核心授權、串流續傳、縮圖、狀態與更新；獨立 PR）
├── Task 1: 資料模型擴充 (models.py)、章節驗證 (timeline.py) 與 .gitignore/.env.example
│      │
│      ├──► Task 2: OAuth 2.0 PKCE + state Loopback 與 Token 管理 (reelcraft/youtube/auth.py)
│      │       │
│      │       ▼
│      └──► Task 3: 發布預檢 (metadata.py)、16 MB 分塊續傳、縮圖上傳、status/update (uploader.py)
│              │
│              ▼
│           Task 4: 註冊 reelcraft publish CLI (youtube/cli.py + cli.py)、離線測試與 GCP 設定文件

Phase 2 — 文案解析、AI 草稿、播放清單與防重複護欄（獨立 PR）
├── Task 5: docs/themes/<id>.md + _timeline.md 自動解析與 publish draft [--ai] (youtube/draft.py)
├── Task 6: --playlist 查詢／加入播放清單與 publish_history.json 防重複護欄 (youtube/history.py)  [可與 Task 5 平行]
│      │
│      ▼
└── Task 7: 草稿解析、AI 文案（mock）、播放清單與防重複紀錄整合測試

Phase 3 — 算圖工作流串接與多版本批次排程發布（獨立 PR）
├── Task 8: 於 run_theme_cli 接入選用 --publish 旗標
└── Task 9: 多版本 (short/A/B/C) 批次錯開排程與說明欄互連，更新 README / CHANGELOG
```

## Task List Summary

### Phase 1: MVP（授權、大檔續傳、縮圖與基礎 CLI）
- [x] Task 1: 擴充 `reelcraft/models.py`、`reelcraft/timeline.py` 與 `.gitignore` / `.env.example`
- [x] Task 2: 於 `reelcraft/youtube/auth.py` 實作 OAuth 2.0 PKCE + `state` 本機 loopback 授權、Token 自動刷新與頻道驗證
- [x] Task 3: 於 `reelcraft/youtube/metadata.py` 與 `uploader.py` 實作預檢、16 MB 串流續傳（含 `NoRedirectHandler`、`308` offset 解析、`401`/`404`/`410` 復原與 `~/.cache` checkpoint）、縮圖上傳（含 Shorts 終止態輪詢）、`status` 與 Read-Modify-Write `update`
- [x] Task 4: 建立 `reelcraft/youtube/cli.py` 並註冊 `reelcraft publish` 子命令、建立跨平台 `tests/test_youtube_publish.py` 與 GCP 設定指南

Checkpoint 1: Phase 1 MVP 驗收
- [x] `.venv/bin/ruff check .` 零錯誤且全部既有測試零回歸
- [x] `tests/test_youtube_publish.py` 完整覆蓋 OAuth（含 `state` 與 `/favicon.ico` 略過）、分塊續傳、308 斷點復原、401/410 復原、Shorts 終止態輪詢、Read-Modify-Write `update` 與預檢攔截
- [ ] 實機完成一次 `--dry-run` 與一支 `private` 測試影片上傳（含自訂縮圖、`status` 查詢與 `update`）

### Phase 2: 文案整合、播放清單與防重複上傳
- [x] Task 5: 於 `reelcraft/youtube/draft.py` 實作 `docs/themes/<id>.md` ＋ `_timeline.md` 自動解析與 `reelcraft publish draft [--ai]`
- [x] Task 6: 於 `reelcraft/youtube/history.py` 實作 `--playlist` 自動查找／加入播放清單與 `publish_history.json`（含即時原子寫入與步驟狀態追蹤）
- [x] Task 7: 補齊 Phase 2 整合測試（文案解析、mocked Gemini SEO 草稿、播放清單、部分成功狀態與重複上傳攔截）

Checkpoint 2: Phase 2 整合驗收
- [x] 對既有橫式（如 `hakuba_happo_2026`）與直式（如 `matcha_mochi_taro_basque_2026_reel`）專案成功產出合法草稿 JSON 並通過章節／欄位預檢
- [x] 重複上傳相同指紋檔案（或前次僅完成影片上傳但縮圖失敗）會正確攔截並引導改用 `publish update`

### Phase 3: 工作流串接與多版本排程
- [x] Task 8: 於 `reelcraft/cli.py` 的 `run_theme_cli` 接入 `--publish` 選用旗標
- [x] Task 9: 支援多版本（`short` / `A` / `B` / `C`）批次排程發布與說明欄互連，同步更新 `README.md` 與 `CHANGELOG.md`

Checkpoint 3: Phase 3 驗收
- [x] `reelcraft render <id> --edition short --thumbnails --publish --dry-run` 端到端通過
- [x] CI 與全套測試通過，文件與 CLI `--help` 說明一致

## Detailed Tasks

### Task 1: 資料模型擴充、YouTube 章節驗證與安全規則
Files: `reelcraft/models.py`, `reelcraft/timeline.py`, `.gitignore`, `.env.example`

Changes:
- 在 `reelcraft/models.py` 新增 `YouTubePublishSpec` dataclass（`title`, `description`, `tags`, `category_id="19"`, `default_language="zh-Hant"`, `privacy_status="private"`, `made_for_kids=False`, `playlist=None`, `thumbnail_filename=None`, `recording_date=None`）。
- 在 `EditionSpec` 新增選用欄位 `youtube: Optional[YouTubePublishSpec] = None`。
- 在 `ThumbnailSpec` 新增選用欄位 `edition: Optional[str] = None`，讓各版本能精準對應專屬縮圖檔。
- 在 `reelcraft/timeline.py` 新增純函式 `validate_youtube_chapters(chapters: List[str], total_dur: Optional[float] = None) -> List[str]`，回傳違規訊息清單（支援 `0:00` / `00:00` / `0:00:00` / `00:00:00`、檢查 `0` 秒起頭、≥ 3 段嚴格遞增且無重複、每段 ≥ 10 秒；提供 `total_dur` 時亦檢查最後一段 ≥ 10 秒且不超過總片長）。
- 在 `.gitignore` 加入 `client_secret*.json` 與 `*youtube_token*.json`；在 `.env.example` 註解補上 `REELCRAFT_YT_CLIENT_SECRET` / `REELCRAFT_YT_TOKEN_PATH` 選用說明。

Acceptance Criteria:
- 所有 32 支既有 `projects/*.py` 零修改即可通過載入驗證。
- `validate_youtube_chapters()` 正確攔截缺少 `00:00`、少於 3 段、重複／倒序時間戳、間隔 < 10 秒與超過總片長的章節清單。

Verification:
`REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest tests/test_render_engine.py -v`

### Task 2: OAuth 2.0 PKCE + `state` Loopback 授權與 Token 管理
File: `reelcraft/youtube/auth.py`

Changes:
- 實作憑證路徑解析（優先序：CLI 參數 → 環境變數 `REELCRAFT_YT_CLIENT_SECRET` / `REELCRAFT_YT_TOKEN_PATH` → `~/.config/reelcraft/youtube/{client_secret,token}.json`）。
- 明確檢查 `client_secret.json` 含 `"installed"` 鍵（若偵測到 `"web"` 立即報錯提醒須建立 Desktop App OAuth 憑證）。
- 實作 RFC 8252 PKCE（`code_verifier` + S256 `code_challenge`）＋隨機 `state` 參數的本機 `127.0.0.1:0` loopback 授權流程（授權 URL 必帶 `access_type=offline&prompt=consent`，單一 scope `https://www.googleapis.com/auth/youtube`）：
  - 迴圈處理請求直到匹配 callback 路徑（略過 `/favicon.ico` 等無關請求）或逾時（預設 180 秒）。
  - 驗證回傳 `state` 一致後，於 token 交換與刷新 POST body 一併帶入 `installed.client_secret` 換取 `access_token` / `refresh_token`。
- 目錄與憑證寫入強制設定 `chmod 700` / `chmod 600`（原子寫入暫存檔後 `os.replace`）。
- 實作自動 Token 刷新與 `channels.list(part="snippet", mine=True)` 頻道身分驗證，明確提示授權對應的頻道名稱與 ID。

Acceptance Criteria:
- 憑證不會寫入 repo 目錄，且 POSIX 環境下檔案權限符合 `0600`。
- Token 過期時會自動使用 `refresh_token` 更新並回存；若遭遇 `invalid_grant` 則輸出清楚的重新授權提示（含 Consent Screen Testing 7 天過期說明）。
- 回呼遇到 `/favicon.ico` 不會中斷流程；`state` 不符或誤用 Web Client JSON 時直接拒絕。

Verification:
離線 mock `urllib.request.urlopen` 測試授權碼交換、PKCE + `state` 驗證、`access_type=offline&prompt=consent`、`client_secret` 傳遞與 Token 自動刷新流程。

### Task 3: 發布預檢、16 MB 串流分塊續傳、縮圖上傳與狀態／Read-Modify-Write 更新
Files: `reelcraft/youtube/metadata.py`, `reelcraft/youtube/uploader.py`

Changes:
- 發布前預檢 `validate_upload_request()`（`metadata.py`）：
  - 支援 `<theme_id>` 模式（預設標題 fallback 為 `f"{project.title_main} — {ed.name}"`）及免 `<theme_id>` 的獨立 `--video <path>` 模式。
  - 檢查影片存在性與 `ffprobe` 串流資訊（阻擋 `_PREVIEW.mp4` 與 720p 檔，除非 `--allow-preview`）。
  - 檢查 `title`（≤100、無 `</>`）、`description`（≤5,000）、`tags`（以 `len(",".join(f'"{t}"' if " " in t else t for t in tags)) <= 500` 保守計算）、`publishAt`（未來 RFC 3339 且 `privacyStatus == "private"`）、縮圖大小（≤ 2 MB，且為 JPEG/PNG）。
  - 呼叫 `validate_youtube_chapters()` 驗證說明欄章節並輸出警告。
  - 偵測 9:16 直式且 ≤180s 的 Shorts（若 >60s 提示 Content ID 封鎖風險；179.5–180.5s 邊界輸出提醒）。
- 16 MB 串流分塊續傳 `upload_video_resumable()`（`uploader.py`）：
  - 使用自訂 `NoRedirectHandler` 建立 `OpenerDirector`，停用 3xx 自動轉址。
  - 以 `16 * 1024 * 1024` bytes 分塊串流讀取並送出 `PUT` ＋ `Content-Range`（記憶體佔用固定 O(1)），即時輸出已上傳 MB、%、平均速率與 ETA。
  - 捕捉 `HTTPError(code=308)` 作為正常續傳回應，解析 `Range: bytes=0-<end>` 取得下一 offset（無 `Range` 視為 `0`）並關閉回應物件。
  - 遇 `401` 單一分塊最多刷新 token 並重試 1 次（刷新後先查 `Content-Range: bytes */<size>` 同步 offset）；遇 `404` / `410 Gone` 清除過期 checkpoint 並重建上傳 session；遇 5xx 或連線中斷查詢 `Content-Range: bytes */<size>` 以指數退避續傳；遇 `403 quotaExceeded` 立即 fail-fast 停止。
  - 斷點狀態原子寫入 `~/.cache/reelcraft/youtube/sessions/<hash>.json`（`chmod 700` / `600`）；重跑若 `metadata_hash` 變更則刪除舊 checkpoint 並重建上傳 session，完成後自動清除 session 檔。
- 縮圖上傳 `upload_thumbnail()` 與 Shorts 輪詢（`uploader.py`）：
  - 取得 `video_id` 後即刻輸出 `video_id`、觀看連結與 Studio 編輯連結（早於縮圖輪詢／上傳）。
  - 呼叫 `/upload/youtube/v3/thumbnails/set` 上傳二進位縮圖。
  - 若為 Shorts，依 `--poll-interval`（預設 5–10 秒）與 `--wait-processing-timeout`（預設 300 秒）輪詢 `videos.list(part="processingDetails")` 至 `processingStatus == "succeeded"` 再呼叫 `thumbnails.set`；若回傳 `failed` / `terminated` 立即 fail-fast 報錯。
- `get_video_status()` 與 `update_video_metadata()`（`uploader.py`）：
  - `get_video_status()` 查詢轉檔狀態、畫質處理結果與隱私設定。
  - `update_video_metadata()` 採 Read-Modify-Write（先 `videos.list(part="snippet,status")`，僅保留可寫白名單欄位並覆寫顯式傳入欄位，支援 `--publish-at`；切換為 `public`/`unlisted` 時主動移除既有 `status.publishAt`）；若僅傳入 `--thumbnail` 則跳過 `videos.list` 與 `videos.update`。

Acceptance Criteria:
- 上傳 4K 大檔過程不呼叫 `read_bytes()`，單次緩衝上限 16 MB。
- 模擬第 2 塊 503 中斷、401 單次刷新重試（連續 401 立即中止）、410 session 失效、`metadata_hash` 變更重建與跨程序斷點復原皆可正確處理至完成。
- Shorts 必先觀察到 `processingStatus == "succeeded"` 才送出 `thumbnails.set`，且遇 `failed`/`terminated` 立即中止。
- `update_video_metadata()` 只改 `--title` 時不會清空既有 `description`/`tags` 或遺失 `categoryId`，且過濾唯讀欄位與過期 `publishAt`。

Verification:
`tests/test_youtube_publish.py` 全數通過。

### Task 4: CLI 子命令註冊、跨平台離線測試套件與 GCP 設定文件
Files: `reelcraft/youtube/__init__.py`, `reelcraft/youtube/cli.py`, `reelcraft/cli.py`, `tests/test_youtube_publish.py`, `docs/07-youtube-api-setup.md`（或補充於 `docs/04-youtube-publishing-and-thumbnails.md`）

Changes:
- 在 `reelcraft/cli.py` 註冊第 8 個子命令 `publish`，轉導至 `reelcraft.youtube.main(rest)`。
- 撰寫 `tests/test_youtube_publish.py`，涵蓋：
  - `validate_youtube_chapters()` 與所有欄位／`tags` 引號逗號上限／預覽檔／排程時間／`#Shorts` 預檢
  - OAuth PKCE + `state`、`/favicon.ico` 略過、`client_secret` 傳遞、Token 刷新與 `0600` 檔案權限（POSIX 權限斷言加上 `if os.name != "nt"` 確保 Windows 測試相容）
  - 16 MB 分塊續傳、`NoRedirectHandler`、`308 Resume Incomplete` offset 復原、`401` 刷新重試、`410` session 重建、跨程序 checkpoint 續傳與 `403 quotaExceeded` fail-fast
  - Shorts 輪詢 `processingDetails`（`succeeded` 放行、`failed`/`terminated` fail-fast）
  - Read-Modify-Write `update`（含純縮圖更新跳過 `videos.update`）、`status` 與 `--dry-run` 不發送任何 HTTP 請求
- 新增 GCP 設定指南（建立專案、啟用 YouTube Data API v3、建立 Desktop OAuth Client ID、將 Consent Screen 切換為 In production 避免 7 天過期、放置 `client_secret.json`）。

Acceptance Criteria:
- `.venv/bin/reelcraft publish --help` 與 `python -m reelcraft publish --help`（於 repo 外部 `/tmp` 執行）正常運作。
- `.venv/bin/ruff check .` 與全套 `unittest` 零錯誤通過。

### Task 5: 既有主題文案解析與 `reelcraft publish draft [--ai]`
File: `reelcraft/youtube/draft.py`

Changes:
- 實作 `parse_theme_publish_doc(theme_id, ed_key)`，自動解析 `docs/themes/<theme_id>.md` 的【標題】／【說明】區塊，並以 `docs/themes/<theme_id>_timeline.md` 的最新自動章節替換或補齊 ⏱ 章節時間軸。
- 實作 `reelcraft publish draft <theme_id> --edition <ed> [--ai]`，輸出可編輯的 `tmp/publish_<theme_id>_<ed>.json`。
- `--ai` 選用參數呼叫既有 Gemini API helper（`reelcraft.curator.resolve_gemini_api_key` / `call_gemini_json`），依 `docs/04-youtube-publishing-and-thumbnails.md` 規範產出標題、說明文案、標籤與章節草稿。

Acceptance Criteria:
- 可正確解析 `docs/themes/hakuba_happo_2026.md`（多版本區塊）與 `_timeline.md` 章節。
- `--ai` 模式共用既有 `GEMINI_API_KEY` 與 JSON dict 驗證，缺金鑰時 fail-fast 報錯。

### Task 6: 播放清單整合與防重複上傳護欄
File: `reelcraft/youtube/history.py`

Changes:
- 實作 `--playlist <name>`：透過 `playlists.list(mine=True)` 依名稱匹配既有播放清單（找不到時清楚提示，不擅自建立或提供確認選項後呼叫 `playlists.insert`），並透過 `playlistItems.insert` 加入剛上傳的影片。
- 實作 `~/.config/reelcraft/youtube/publish_history.json`（原子寫入暫存檔後 `os.replace`）：
  - 以 `(theme_id, edition, file_fingerprint)` 為鍵記錄 `video_id`、標題、隱私狀態、URL、時間戳與步驟狀態（`video_uploaded`、`thumbnail_set`、`playlist_added`）。
  - 檔案指紋結合 size 與首尾 1 MB SHA-256（小於 2 MB 檔案直接全文雜湊），避免掃描整個 6 GB 檔。
  - `upload_video_resumable()` 拿到 `video_id` 後即刻寫入紀錄，再依序更新縮圖與播放清單狀態。
- 重複執行 `upload` 時輸出既有影片連結與尚未完成步驟並中止，提示改用 `reelcraft publish update <video_id>` 或加上 `--force` 重新上傳。

Acceptance Criteria:
- 計算 4K 大檔指紋只需讀取首尾 1 MB（< 10ms），且小於 2 MB 檔案無 seek 邊界錯誤。
- 影片上傳成功但後續縮圖失敗時，`video_id` 已保存於 `publish_history.json`，二次執行 `upload` 會正確攔截防重傳。

### Task 7: Phase 2 整合測試
File: `tests/test_youtube_publish.py`

Changes:
- 補齊 `docs/themes/hakuba_happo_2026.md` 真實格式解析測試、直式 `_reel` 草稿測試、mocked Gemini `--ai` 生成測試、播放清單查詢／加入測試、部分成功狀態紀錄與防重複上傳攔截／`--force` 放行測試。

Verification:
`REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest tests/test_youtube_publish.py -v`

### Task 8: 串接 `reelcraft render --publish`
File: `reelcraft/cli.py`

Changes:
- 在 `run_theme_cli` 新增選用 `--publish`（與 `--dry-run` / `--privacy` / `--publish-at` 透傳）旗標；僅在正式 4K 算圖完成後（禁止搭配 `--preview` 除非加 `--allow-preview`）自動呼叫發布流程。

Acceptance Criteria:
- 不帶 `--publish` 時現有 `render` 行為 100% 不變。
- `--preview --publish` 預設會被阻擋提醒。

### Task 9: 多版本批次錯開排程與文件收尾
Files: `reelcraft/youtube/cli.py`, `reelcraft/youtube/uploader.py`, `reelcraft/cli.py`, `README.md`, `CHANGELOG.md`

Changes:
- 支援指定多個版本（如 `--edition short,A,B,C` 或 `--edition all`）搭配 `--schedule-interval` 批次計算錯開 `publishAt` 排程時間，並於上傳完畢後支援以 Read-Modify-Write `videos.update` 在各版本說明欄自動互連其他版本連結。
- 更新 `README.md` CLI 速查表（8 大子命令）與 `CHANGELOG.md`（v2.7.0）。

Verification:
- `.venv/bin/ruff check .`
- `node --check tools/record_parallax.mjs && node --check reelcraft/parallax_template/app.js`
- `REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest discover -s tests -v`

## Resolved Decisions（已定案預設方向）
- **相依套件**：採用 **純 Python 標準庫**（零新增依賴，搭配 `NoRedirectHandler` 與 `308` / `401` / `410` 完整處理支援跨程序斷點續傳）。
- **主力文案維護方式**：主力維持 **`docs/themes/<id>.md` ＋ `_timeline.md` 自動解析 → `tmp/publish_*.json` 草稿確認**；`EditionSpec.youtube` 專責放結構化固定欄位（`category_id`、`playlist`、`thumbnail_filename`），避免長篇文案造成 Python 檔 diff 雜訊。
- **交付節奏**：**先交付 Phase 1 MVP（獨立 PR）並以 `private` 測試片實機驗證**，確認 GCP Consent Screen、16 MB 續傳、Shorts 輪詢與 `update` 無誤後，再依序推進 Phase 2 與 Phase 3 PR。
