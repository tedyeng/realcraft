# Implementation Plan: Unified Multi-Platform Publishing & Instagram Reels Direct Upload (V1)

- **Source Spec:** [docs/specs/instagram-publishing.spec.md](../specs/instagram-publishing.spec.md)
- **Source Idea:** [docs/ideas/instagram-publishing.idea.md](../ideas/instagram-publishing.idea.md)
- **Status:** In Progress (Phase 1)

---

## Overview

本計畫將已核准的 [instagram-publishing.spec.md](../specs/instagram-publishing.spec.md) 拆解為 **Phase 0 前置驗證 + 7 個可獨立驗證的 S/M 規模任務**（每個任務觸及 2～5 個檔案），維持零新增第三方套件依賴、100% 向下相容既有 YouTube CLI 與 `tests/test_youtube_publish.py`。執行順序刻意設置兩道實測閘門：**Phase 0 `curl` Spike**（寫碼前驗證 `graph.instagram.com` vs. `graph.facebook.com` 對 `upload_type=resumable` / `rupload.facebook.com` 的實際相容性），以及 **Checkpoint 2 Early Live 4K Validation Gate**（拿 1 支真實 4K `9:16` Reel 實測 `rupload.facebook.com`，必要時改走既有 `_1080p.mp4` 伴隨檔 `--prefer-1080p`），以最低成本提早驗證最高技術風險。

---

## Architecture Decisions

1. **抽出跨平台共用層 `reelcraft/publish_common.py`（零破壞性重構）**：
   將 `write_secure_json`、`resolve_config_path`、`validate_https_url`、`redact_secret`、`compute_file_fingerprint`、`confirm_action`、歷史檔 JSON 讀寫／損毀 `.bak` 備份、`probe_mp4_faststart` 與擴充後之 `probe_video_details`（含 `format["bit_rate"]` fallback）抽至 `reelcraft/publish_common.py`；`reelcraft/youtube/` 原有模組改為匯入並保留所有 re-export，`reelcraft.youtube.__all__` 與既有測試零變動。
2. **雙模式可設定憑證與發布紀錄完全分檔隔離（`0600` + Header 傳遞 + 錯誤遮蔽）**：
   Instagram 使用 `~/.config/reelcraft/instagram/token.json` 與 `publish_history.json`（不改動 YouTube 歷史檔結構）。`token.json` 記錄 `auth_mode`（`instagram_login` / `facebook_login`）與 `graph_base_url`，讓 Phase 0 若發現需切換至 `graph.facebook.com` 也無須重寫程式碼。一般 API 與 `rupload` Token 一律置於 Header（`Bearer` / `OAuth`）；`refresh_access_token` 依 Meta 規範使用 query param `access_token`（含 `obtained_at < 24h` 防護，且僅限 `instagram_login`），所有 URL 與例外訊息輸出前皆通過 `redact_secret()` 遮蔽原文 Token。
3. **方向 B：預設直傳 4K 原檔＋非阻擋型警告（含 `faststart`）＋ `--prefer-1080p` 伴隨檔切換**：
   MVP 不新增 FFmpeg 轉檔。預檢針對水平寬度 `> 1920 px`、視訊碼率 `> 25 Mbps`、檔案 `> 300 MB` 或 `has_faststart=False` 僅發出警告而不阻擋；且因 `renderer.py` 直式算圖已自帶 `{output_stem}_1080p.mp4`（H.264 `18M` `+faststart`），V1 直接提供 `--prefer-1080p` 作為零轉檔備援。
4. **原生 `thumb_offset` 封面挑幀＋IG `--dry-run` 預設自動產出候選封面條**：
   預設 `thumb_offset` 為 `3000ms`（自動夾限 `< duration_ms - 500`），同時避開 `FADE_IN_SEC = 1.5s` 黑場淡入與開場標題壓暗（約 `2.6s`）；執行 `--platform ig --dry-run`（含 `--platform all --dry-run` 的 IG 分支）時預設自動呼叫 Pillow 產生 6 幀候選封面條 JPG（尾端夾限避開 `FADE_OUT_SEC = 2.8s`，含 `4:5`／`1:1` 安全框虛線與秒數/毫秒標記），可用 `--no-preview-thumbs` 關閉。
5. **IG 專屬文案草稿生成（`reelcraft/instagram/draft.py`）**：
   未加 `--ai` 時**優先讀取** `docs/themes/<id>.md` 內既有 `### Instagram Reels...` fenced 文案區塊；無專屬段落才回退 `parse_theme_publish_doc()` 並自動剔除 YouTube Chapters 時間戳、長網址與 `#Shorts`。加上 `--ai` 時使用獨立於 YouTube 的 **Instagram Reels 專屬 Gemini Prompt**（hook 開頭、短段落、旅遊／電影感語氣、零 YT 用語、≤30 Hashtags、≤2,200 字）。
6. **統一 `--platform {yt,ig,all}` 路由、旗標防呆與部分失敗隔離**：
   預設 `--platform yt` 確保既有指令零學習成本；`--platform all` 自動依 `probe_video_details()` 旋轉校正後寬高分流（僅 `height > width` 送往 IG；純橫式全數略過 IG 視為 no-op `exit 0`）。`--platform ig` 硬阻擋 `--privacy != public` 與 `--publish-at`/`--schedule-interval`（防誤發公開）；`--platform all` 拒收單檔 `--draft`/`--token-path`/`--history-path`；`--poll-interval` 分平台預設（YT `8.0s` / IG `5.0s`）。任一平台失敗不回滾已成功平台紀錄，最後回傳 exit code `1` 並印出失敗平台的單獨重試指令。

---

## Dependency Graph & Parallelization

```text
Phase 0: Meta Auth × rupload.facebook.com 最小 curl Spike
   │     (確認 instagram_login vs facebook_login 與實際 graph_base_url)
   ▼
Task 1: 抽出 publish_common.py + 擴充 probe_video_details() (含 faststart / bit_rate fallback)
   │
   ├──► Task 2: instagram/auth.py (雙模式 graph_base_url / Token 0600 / /me / <7天+>=24h 自動續期)
   │         │
   ├──► Task 3: instagram/metadata.py (方向B預檢+faststart / --prefer-1080p / thumb_offset / 6幀封面條避開fadeout)
   │         │
   │         ▼
   │    Task 4: instagram/uploader.py + history.py (4步驟串流Content-Length續傳 / 20h TTL checkpoint / 輪詢 / 防重複)
   │         │
   │         ▼
   │    Task 5: 最小可用 instagram/cli.py + docs/08-instagram-api-setup.md + .env.example
   │         │
   │         ▼
   │    [Checkpoint 2: Early Live 4K Validation Gate]
   │         │
   └──► Task 6: instagram/draft.py (優先擷取 IG Reels 區塊 + 回退去YT章節 + IG專屬 Gemini --ai Prompt)
             │
             ▼
        Task 7: 統一 --platform {yt,ig,all} 路由 + 旗標防呆 + 9:16 分流 + render --publish + README.md
             │
             ▼
        [Checkpoint 3: Feature Complete & Ready for Review]
```

- **可平行執行（Safe to Parallelize）**：
  - `Task 2`（auth）、`Task 3`（metadata）與 `Task 6`（draft）在 `Task 1` 完成後檔案彼此獨立，可平行實作與測試。
- **必須依序執行（Sequential）**：
  - `Phase 0 → Task 1 → {Task 2, Task 3} → Task 4 → Task 5 → Checkpoint 2 (Live 4K Gate) → Task 7`。
  - `Task 6` 建議於 `Task 7` 前完成（亦可與 `Task 4`/`Task 5` 平行）。

---

## Task List Summary

### Phase 0: Pre-Coding API Compatibility Spike (Completed 2026-12-27)
- [x] **Phase 0 Spike:** 實測確認 Meta 新版統一登入核發 `EAA...` SUAT（`auth_mode="facebook_login"`、`graph_base_url="https://graph.facebook.com"`、`expires_at=null`），已成功通過 `POST /v22.0/{user_id}/media`（`upload_type=resumable`）→ `rupload.facebook.com`（回傳 `/ig-api-upload/v27.0/...`）→ `GET offset` → `POST` 8 MiB 分塊串流上傳 → `status_code` 輪詢；並確認 `/me` 回傳 System User，須改走 `GET /{user_id}?fields=id,username` 驗證。
- [x] **4K vs 原生 `_1080p.mp4` 實測：** `2024_東京井之頭恩賜公園_湖畔秋色_Reel_4K.mp4`（`2160×3840 / hevc hvc1 / 45.5 Mbps / 126.8 MB`）遭 Meta `HTTP 400 ProcessingFailedError (retriable: false)` 拒收；同片原生伴隨檔 `_1080p.mp4`（`1080×1920 / h264 avc1 / 18.0 Mbps / AAC 258k / +faststart / 50.6 MB`）上傳 32.5s 後直達 **`FINISHED`**。IG 主題模式已拍板**預設優先選用 `_1080p.mp4`**（缺檔時警告回退 `_4K.mp4`；保留 `--prefer-4k` 覆寫）。

### Phase 1: Shared Foundation, IG Auth & Preflight
- [ ] **Task 1:** 抽出 `reelcraft/publish_common.py` 並向下相容擴充 `probe_video_details()`（含 `faststart` 與 `bit_rate` fallback）
- [ ] **Task 2:** 實作 `reelcraft/instagram/auth.py`（支援 `auth_mode`/`graph_base_url`、Token `0600`、`/me` 驗證與 `< 7 天` 且 `>= 24h` 自動續期）
- [ ] **Task 3:** 實作 `reelcraft/instagram/metadata.py`（方向 B 預檢含 `faststart`、`--prefer-1080p`、`thumb_offset` 與避開片尾淡出的 6 幀封面條 JPG）

### Checkpoint 1: Foundation & Offline Preflight
- [ ] `tests/test_youtube_publish.py` 全數通過（零回歸）
- [ ] `tests/test_instagram_publish.py` 涵蓋 auth/refresh（含 `< 24h` 與 `facebook_login`）、預檢阻擋與警告（含 `faststart`）、`--prefer-1080p`、`thumb_offset` 解析與封面條 JPG 產出
- [ ] `ruff check reelcraft tests` 零錯誤

### Phase 2: 4-Step Resumable Upload, History & Early Live 4K Gate
- [ ] **Task 4:** 實作 `reelcraft/instagram/uploader.py` 與 `history.py`（4 步驟分塊 `Content-Length` 續傳、20h TTL checkpoint、狀態輪詢與防重複紀錄）
- [ ] **Task 5:** 實作最小可用 `reelcraft/instagram/cli.py`（`auth` / `upload` / `status`）、`docs/08-instagram-api-setup.md` 與 `.env.example`

### Checkpoint 2: Early Live 4K Validation Gate
- [ ] 所有離線單元測試與 `ruff check` 通過
- [ ] 依 `docs/08-instagram-api-setup.md` 完成個人 Meta Development Mode 設定，**實測 1 支真實 4K `9:16` Reel（`2160×3840 / hevc hvc1 / 45M`）走 `rupload.facebook.com`**，確認結果為「放行」或「改用 `--prefer-1080p` 上傳既有 `_1080p.mp4`」
- [ ] 與使用者確認實測結果後再進入 Phase 3

### Phase 3: IG Dedicated Draft (`--ai`) & Unified `--platform` Router
- [ ] **Task 6:** 實作 `reelcraft/instagram/draft.py`（優先擷取 `### Instagram Reels` 區塊＋回退去 YT 章節＋IG 專屬 Gemini `--ai` Reels Prompt）
- [ ] **Task 7:** 整合統一 `--platform {yt,ig,all}` 路由、旗標防呆、`--platform all` 9:16 自動分流、`render --publish` 串接與 `README.md` 更新

### Checkpoint 3: Feature Complete & Ready for Review
- [ ] 全套 `unittest`（`test_youtube_publish.py`、`test_instagram_publish.py`、`test_publish_platform_router.py`）全數通過
- [ ] `ruff check reelcraft tests` 零錯誤
- [ ] 滿足 Spec 全部 Success Criteria，準備交由人工 Code Review 與建立 PR

---

## Detailed Tasks

## Phase 0 Spike: Meta Auth × `rupload.facebook.com` 相容性與 4K 實測（已完成 2026-12-27）

**Description:** 使用 `~/.config/reelcraft/instagram/token.json`（`EAA...` SUAT，`facebook_login`）執行不呼叫 `media_publish` 的端到端驗證（Init → `GET offset` → `POST` 8 MiB 分塊串流 → Poll `status_code`），同時對比 `4K` 原檔與 `renderer.py` 同款 `1080p` 轉檔。

**Acceptance criteria:**
- [x] 明確紀錄 Auth 模式：**`facebook_login` (`https://graph.facebook.com` + `EAA...` SUAT, `expires_at: null`) 可直接走 `rupload.facebook.com`**（Meta 回傳 `/ig-api-upload/v27.0/{container_id}`，可直接 trust `validate_https_url` 通過之 `uri`）；且 `verify_ig_account()` 在 `facebook_login` 必須呼叫 `GET /{user_id}?fields=id,username`（因 `/me` 回傳 System User）。
- [x] 4K vs 1080p 實測結果：**4K 原檔（`2160×3840 / hevc hvc1 / 45.5 Mbps / 126.8 MB`）遭 `HTTP 400 ProcessingFailedError` 拒收**；**`1080p`（`1080×1920 / h264_videotoolbox / 18M / AAC 256k / +faststart / 50.6 MB`）33.1s 上傳成功並直達 `FINISHED`**。

**Dependencies:** None

**Estimated scope:** Tiny (live non-publishing spike, completed)

---

## Task 1: 抽出 `reelcraft/publish_common.py` 並向下相容擴充 `probe_video_details()`

**Description:** 建立 `reelcraft/publish_common.py`，集中跨平台共用的低階工具函式：`write_secure_json`、`resolve_config_path`、`validate_https_url`、`redact_secret`、`compute_file_fingerprint`、`confirm_action`、`load_json_history`（含損毀 `.bak` 備份）、純 Python `probe_mp4_faststart(video_path)`（掃描頂層 `8-byte`/`16-byte` MP4 box header 檢查 `moov` 是否早於 `mdat`，`< 1ms`），以及一次 `ffprobe` 呼叫即同時回傳 `width`/`height`/`duration`/`has_audio` 與新增欄位 `video_codec`/`audio_codec`/`pix_fmt`/`bit_rate`（優先 `v_st["bit_rate"]`、缺失回退 `format["bit_rate"]`）/`file_size`/`fps`/`has_faststart` 的 `probe_video_details()`。同步讓 `reelcraft/youtube/` 改為匯入並保留原有公開名稱。

**Acceptance criteria:**
- [ ] `reelcraft/youtube/__init__.py` 的 `__all__` 公開介面與行為 100% 不變。
- [ ] `probe_video_details()` 維持原有 4 個 key，並額外正確解析 `video_codec`、`audio_codec`、`pix_fmt`、`bit_rate`、`file_size`、`fps`、`has_faststart`（缺失欄位以 `None` 或 `0` 安全回退，不拋例外；`has_faststart` 能區分 faststart `True`、moov-after-mdat `False` 與非 MP4 `None`）。
- [ ] `redact_secret(text, secret)` 能確實將字串中出現的原文 token 替換為 `***REDACTED***`（空字串安全略過）。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_youtube_publish.py -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft tests`
- [ ] Manual check: 確認 `reelcraft/youtube/auth.py`、`history.py`、`metadata.py`、`uploader.py` 無循環匯入。

**Dependencies:** Phase 0 Spike

**Files likely touched:**
- `reelcraft/publish_common.py`
- `reelcraft/youtube/auth.py`
- `reelcraft/youtube/history.py`
- `reelcraft/youtube/metadata.py`
- `reelcraft/youtube/uploader.py`

**Estimated scope:** Medium (5 files，最小重構)

---

## Task 2: 實作 `reelcraft/instagram/auth.py`（雙模式 Token `0600`、`/me` 驗證與 `< 7 天` / `>= 24h` 自動續期）

**Description:** 建立 `reelcraft/instagram/` 子套件骨架（`__init__.py` 與 `auth.py`），實作可支援雙模式（預設 `facebook_login` / `https://graph.facebook.com`）之憑證管理：`resolve_ig_token_path`（支援 CLI → `REELCRAFT_IG_TOKEN_PATH` → `.env` → `~/.config/reelcraft/instagram/token.json`）、`save_ig_token`（原子 `0600` 寫入，記錄 `auth_mode`、`graph_base_url`、`user_id`、`username`、`obtained_at`、`expires_at`，其中 SUAT 允許 `expires_at: null`）、`verify_ig_account`（`facebook_login` 呼叫 `GET {graph_base_url}/v22.0/{user_id}?fields=id,username`；`instagram_login` 呼叫 `GET {graph_base_url}/v22.0/me?fields=user_id,username`）、`refresh_ig_token`（`instagram_login` 模式下呼叫 `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token={token}`，更新 `access_token`、`obtained_at` 與 `expires_at`），以及 `get_valid_ig_session`（僅在 `auth_mode == "instagram_login"`、`expires_at` 非 `null`、剩餘效期 `< 7 天` 且距離 `obtained_at >= 24 小時` 時自動續期；未滿 `24h` 時跳過並輸出提示；`facebook_login` 或 `expires_at: null` 不誤呼叫 IG refresh 端點）。一般 API 使用 Header `Authorization: Bearer {token}`，所有 URL／錯誤訊息皆經 `redact_secret()` 清洗。

**Acceptance criteria:**
- [ ] Token JSON 檔案建立後 POSIX 權限為 `0600`（目錄為 `0700`），且包含 `access_token`、`auth_mode`、`graph_base_url`、`user_id`、`username`、`obtained_at`、`expires_at`（允許 `null` 代表永不過期 SUAT）。
- [ ] `facebook_login` 驗證呼叫 `/{user_id}?fields=id,username`（不呼叫 `/me`）且不觸發 `refresh_access_token`；`instagram_login` 驗證呼叫 `/me?fields=user_id,username`，且僅在 `expires_at` 非 `null`、剩餘 `< 7 天` 且 `obtained_at >= 24h` 時自動續期並回寫。
- [ ] 模擬 HTTP 錯誤訊息或 URL 內含原始 token（含 query param）時，拋出之例外訊息必須被替換為 `***REDACTED***`，絕不外洩原文。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_instagram_publish.py -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft/instagram tests/test_instagram_publish.py`
- [ ] Manual check: 確認 `auth.py` 全數使用 `urllib.request` 且 URL 皆經 `validate_https_url()` 檢查。

**Dependencies:** Task 1

**Files likely touched:**
- `reelcraft/instagram/__init__.py`
- `reelcraft/instagram/auth.py`
- `tests/test_instagram_publish.py`

**Estimated scope:** Small (3 files)

---

## Task 3: 實作 `reelcraft/instagram/metadata.py`（方向 B 預檢、`faststart`、`--prefer-1080p`、`thumb_offset` 與 6 幀候選封面條 JPG）

**Description:** 實作 Instagram Reels 規格預檢、伴隨檔解析、封面偏移解析與候選封面條生成器：
1. `resolve_ig_video_path(project, ed_key, *, video_path=None, prefer_1080p=False)`：預設 `{output_stem}_4K.mp4`；帶 `prefer_1080p=True`（主題模式）時解析 `renderer.py` 既已產出之 `{output_stem}_1080p.mp4`，缺檔時報錯。
2. `parse_thumb_offset_ms(raw, duration_sec)`：未指定時預設 `min(3000, max(0, duration_ms - 500))` 同時避開 `FADE_IN_SEC = 1.5s` 與直式標題壓暗（約 `2.6s`）；支援 `4.5s`、`4500ms`、`4500` 格式與越界報錯。
3. `validate_ig_upload_request(meta, *, allow_preview=False)`：區分**阻擋錯誤**（缺檔、`_PREVIEW`/preview、`width >= height`、片長 `< 3s` 或 `> 900s`、`thumb_offset` 越界、`caption > 2200` 字）與**方向 B 非阻擋警告**（`width > 1920` 提示可加 `--prefer-1080p`、`bit_rate > 25 Mbps`、`file_size > 300 MB`、`has_faststart is False`、非 `h264`/`hevc`、非 `yuv420p`、非 `aac`、hashtags `> 30`）。
4. `generate_cover_strip(video_path, duration_sec, output_path=None, count=6)`：從 `start = max(FADE_IN_SEC + 0.3, 0.5)` 到 `end = max(start + 0.5, duration - FADE_OUT_SEC - 0.3)`（`duration > 8.0s` 時避開片尾淡出黑場；短片則 `max(start, duration - 0.5)`）均勻抽幀，以 Pillow 拼合成橫排縮圖條 `tmp/ig_cover_strip_<stem>.jpg`，標註秒數/毫秒與個人頁 `4:5`／`1:1` 安全框虛線。

**Acceptance criteria:**
- [ ] ReelCraft 預設 4K `9:16` 規格（`2160×3840`、`hevc`、`yuv420p`、`45M`、`350 MB`）通過預檢（`errors == []`）且正確產生寬度、碼率、檔案大小三項警告；`has_faststart=False` 時額外發出 moov atom 警告。
- [ ] 橫式影片（`3840×2160`）、`_PREVIEW`（未帶 `--allow-preview`）、超長 caption（`2201` 字）與越界 `thumb_offset` 皆回傳明確阻擋錯誤。
- [ ] `--prefer-1080p` 正確選取 `{output_stem}_1080p.mp4`，且 `generate_cover_strip()`（搭配 mock 抽幀圖）能正確輸出合法 JPG、避開 `FADE_OUT_SEC` 並涵蓋極短片縮減幀數的邊界條件。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_instagram_publish.py -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft/instagram tests/test_instagram_publish.py`
- [ ] Manual check: 確認 `metadata.py` 重用 `reelcraft.models.FADE_IN_SEC`、`FADE_OUT_SEC` 與 `reelcraft.publish_common.probe_video_details`。

**Dependencies:** Task 1

**Files likely touched:**
- `reelcraft/instagram/metadata.py`
- `tests/test_instagram_publish.py`

**Estimated scope:** Small (2 files)

---

## Task 4: 實作 `reelcraft/instagram/uploader.py` 與 `history.py`（4 步驟分塊續傳、20h TTL checkpoint、狀態輪詢與防重複紀錄）

**Description:** 實作 Instagram Reels 四步驟 Resumable Upload 引擎與獨立發布紀錄：
- `reelcraft/instagram/history.py`：管理 `~/.config/reelcraft/instagram/publish_history.json`（支援 `REELCRAFT_IG_HISTORY_PATH`），沿用 `load_json_history`（損毀 `.bak` 備份）、`make_history_key(theme_id, edition, file_fingerprint)`、`find_duplicate_upload` 與原子 `record_upload_step`。
- `reelcraft/instagram/uploader.py`：
  1. `init_reels_container()`：`POST {graph_base_url}/v22.0/{user_id}/media`（`media_type=REELS`、`upload_type=resumable` 全小寫、`caption`、`thumb_offset`、`share_to_feed=true`），寫入 session checkpoint 至 `~/.cache/reelcraft/instagram/sessions/upload_<key>.json`（綁定 `file_fingerprint`、`metadata_hash` 與 `created_at`）。若 checkpoint 超過 **20 小時**（低於 Meta 24h 容器效期）自動作廢並重新 Init。
  2. `upload_video_to_rupload()`：先以 `GET {uri}` 查詢已接收 `offset`，再以 `POST {uri}` 帶 `Authorization: OAuth {token}`、`offset`、`file_size`、明確 `Content-Length: str(file_size - offset)`，透過固定分塊（如 `8 MiB`）可迭代 wrapper 串流上傳（避免裸 `seek()` file object 導致 `urllib.request` 長度錯算或 chunked transfer encoding 遭拒）並顯示即時進度；遇容器過期 4xx 最多自動清 checkpoint 重建 1 次。
  3. `wait_for_container_processing()`：輪詢 `GET {graph_base_url}/v22.0/{container_id}?fields=status_code,status` 直到 `FINISHED`；遇 `ERROR`/`EXPIRED` 立即清除 checkpoint 並失敗；逾時拋出 `TimeoutError`（保留 `container_id`）。
  4. `publish_reels_container()` + best-effort `fetch_media_permalink()`：取得 `media_id` 後立即清除 checkpoint 並寫入 `publish_history.json`。

**Acceptance criteria:**
- [ ] 完整離線 Mock 測試驗證 4 步驟依序呼叫、Header 與 `Content-Length` 正確（`offset > 0` 時為 `file_size - offset`）、中途斷線重試會從回報的 `offset` 續傳、`metadata_hash` 變更或超過 20h TTL 時自動棄用舊 checkpoint。
- [ ] 輪詢遇 `IN_PROGRESS → FINISHED` 成功發布；遇 `ERROR`/`EXPIRED` 立刻 fail-fast；逾時拋出含 `container_id` 的錯誤訊息。
- [ ] 取得 `media_id` 後即使 `permalink` 查詢失敗仍視作發布成功且已寫入 `publish_history.json`；重複上傳同 `(theme_id, edition, file_fingerprint)` 會被攔截。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_instagram_publish.py -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft/instagram tests/test_instagram_publish.py`
- [ ] Manual check: 確認 `uploader.py` 與 `history.py` 皆經 `redact_secret()` 保護且不將整支 4K 影片一次讀入 RAM。

**Dependencies:** Task 2, Task 3

**Files likely touched:**
- `reelcraft/instagram/history.py`
- `reelcraft/instagram/uploader.py`
- `reelcraft/instagram/__init__.py`
- `tests/test_instagram_publish.py`

**Estimated scope:** Medium (4 files)

---

## Task 5: 實作最小可用 `reelcraft/instagram/cli.py`（`auth` / `upload` / `status`）、`docs/08-instagram-api-setup.md` 與 `.env.example`

**Description:** 完成可獨立運行的 Instagram CLI 核心入口 `reelcraft/instagram/cli.py`（供 Phase 2 Early Live 4K Gate 立即實測）、一次設定教學文件 `docs/08-instagram-api-setup.md` 並更新 `.env.example`。CLI 須涵蓋：
- `auth`（支援 `--token` 匯入、`--auth-mode`、`--graph-base-url`、互動輸入、`--verify-only`、`--refresh`）
- `upload`（支援 `--video` / `theme_id` + `--edition`、`--prefer-1080p`、`--draft`、`--description-file`、`--thumb-offset`、`--preview-thumbs`/`--no-preview-thumbs`、`--dry-run` 預設自動產出候選封面條、`--allow-preview`、`--force`、`--yes`；並硬性阻擋 `--privacy != public` 與 `--publish-at`/`--schedule-interval`）
- 摘要互動確認強制印出：`⚠️  Instagram 無 private 草稿或排程狀態；確認後將立即公開且無法透過 API 事後編輯！`
- `status`（查詢 container `status_code` 或已發布 media `permalink`）

**Acceptance criteria:**
- [ ] `--dry-run` 預設自動呼叫 `generate_cover_strip()` 並印出 Payload 與封面條路徑；加 `--no-preview-thumbs` 時略過抽幀；傳入 `--privacy private` 或 `--publish-at` 時立即報錯退出。
- [ ] 非 `--dry-run` 且未帶 `--yes` 時，拒絕確認（輸入 `n` 或 EOF）絕不呼叫 `media_publish`；確認輸出必含 IG 不可逆公開警示。
- [ ] `docs/08-instagram-api-setup.md` 清楚記錄 Phase 0 結論、Creator/Business 帳號設定、Meta App（Instagram Login / FB Login 備援）、Tester 邀請、Long-Lived Token 取得與匯入指令；`.env.example` 補上 `REELCRAFT_IG_TOKEN_PATH` / `REELCRAFT_IG_HISTORY_PATH`。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_instagram_publish.py -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft/instagram tests/test_instagram_publish.py`
- [ ] Manual check（**Checkpoint 2 Early Live 4K Gate**）: 依 `docs/08-instagram-api-setup.md` 匯入真實 Token 後，執行 `.venv/bin/python -m reelcraft.instagram.cli upload --video <真實4K_9x16.mp4>` 驗證 Meta 實際接受度（若拒收同步測試 `--prefer-1080p` 伴隨檔）。

**Dependencies:** Task 4

**Files likely touched:**
- `reelcraft/instagram/cli.py`
- `reelcraft/instagram/__init__.py`
- `docs/08-instagram-api-setup.md`
- `.env.example`
- `tests/test_instagram_publish.py`

**Estimated scope:** Medium (5 files)

---

## Task 6: 實作 `reelcraft/instagram/draft.py`（優先擷取 IG 區塊＋回退去 YT 章節＋IG 專屬 Gemini `--ai` Reels Prompt）

**Description:** 建立 Instagram 專屬發布文案草稿模組 `reelcraft/instagram/draft.py`：
- 預設草稿路徑：`tmp/publish_<theme_id>_<ed>_ig.json`（含 `platform: "ig"`、`caption`、`hashtags`、`video_path`、`thumb_offset` 欄位）。
- 規則式轉換（未加 `--ai`）：**先掃描** `docs/themes/<id>.md` 是否已有 `### Instagram Reels...` fenced 區塊（如 `jindaiji_2026_reel.md`、`jindai_botanical_2026_reel.md`、`showa_kinen_2026_reel.md`）並優先採用；僅在不存在專屬 IG 段落時，才複用 `parse_theme_publish_doc()` 並自動剔除 YouTube Chapters 時間戳行、長網址（`http(s)://...`）與 `#Shorts`/常見 YT 用語，重組簡潔標題 Hook、摘要段落與精選 Hashtags（保證 `<= 2200` 字、`<= 30` 個 Hashtags）。
- `--ai` 模式：使用獨立的 **Instagram Reels 專屬 Gemini Prompt**，透過既有 `call_gemini_json` 要求輸出 hook 開頭、短段落旅遊／電影感文案、精選 IG Hashtags、零 YT 時間戳／網址，並對 AI 回傳內容再次執行長度與 Hashtag 上限防護裁切。

**Acceptance criteria:**
- [ ] 輸入同時包含 `### Instagram Reels 文案` 與 `### YouTube Shorts 標題與說明` 的主題文件時，優先擷取 IG 區塊而非 YT Shorts 文案（不含 `#Shorts`）。
- [ ] 無專屬 IG 區塊時，規則式轉換輸入含 `00:00 開場`、`https://...` 與 35 個 Hashtags 的主題文件後，輸出完全不含時間戳與網址，且 `len(caption) <= 2200`、`hashtags <= 30`。
- [ ] `--ai` 模式送出的 prompt 明確包含 IG Reels hook、短段落與禁止 YT 章節／長網址指示，且回傳超過 2,200 字或 30 個 Hashtags 時能安全裁切；未設定 `GEMINI_API_KEY` 時立即 fail-fast 報錯。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_instagram_publish.py -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft/instagram tests/test_instagram_publish.py`
- [ ] Manual check: 檢視草稿 JSON 格式可直接被 `reelcraft/instagram/cli.py upload --draft` 讀取。

**Dependencies:** Task 1

**Files likely touched:**
- `reelcraft/instagram/draft.py`
- `reelcraft/instagram/__init__.py`
- `tests/test_instagram_publish.py`

**Estimated scope:** Small (3 files)

---

## Task 7: 整合統一 `--platform {yt,ig,all}` 路由、旗標防呆、`--platform all` 9:16 分流、`render --publish` 與 `README.md`

**Description:** 在現有 `reelcraft/youtube/cli.py` 與 `reelcraft/cli.py` 掛接統一多平台路由層（預設 `--platform yt`，確保 100% 向下相容），並同步更新 `README.md` 發布指令說明：
- `publish {auth,draft,upload,status,update}` 全部支援 `--platform`；`auth`/`draft`/`status`/`update` 拒絕 `--platform all`；`update --platform ig` 明確報錯說明 IG API 不支援事後修改。
- **跨平台旗標防呆**：`--platform ig` 拒絕 `--privacy != public` 與 `--publish-at`/`--schedule-interval`；`--platform all` 帶上述旗標時印出「僅套用至 YouTube，IG 將立即公開」警示，並拒收單檔 `--draft`/`--token-path`/`--history-path`；`--poll-interval` 設 `default=None` 並依平台解析預設值（YT `8.0s` / IG `5.0s`）。
- `publish upload --platform all` 針對單片或逗號分隔多版本，先以 `probe_video_details()` 分流：橫式／方形僅送 YT 並清楚提示略過 IG（若 0 支直式影片，IG 視為乾淨 no-op，YT 成功即 `exit 0`），`height > width` 直式同時送 YT 與 IG（IG `--dry-run` 預設自動產出候選封面條）。
- 部分失敗隔離：YT 與 IG 各自捕捉例外並保存已成功紀錄；任一失敗則最後 `sys.exit(1)` 並印出失敗平台的精準重試指令。
- `reelcraft render <theme_id> --publish` 新增透傳 `--platform {yt,ig,all}`、`--prefer-1080p`、`--thumb-offset`、`--preview-thumbs`、`--no-preview-thumbs`。

**Acceptance criteria:**
- [ ] 不帶 `--platform` 的所有既有 `reelcraft publish` 指令與 `tests/test_youtube_publish.py` 100% 不變並通過。
- [ ] `--platform all` 對 `[16:9, 9:16]` 兩版本：YT 收到 2 支、IG 僅收到 1 支 `9:16` 並印出橫式略過訊息；對純 `[16:9]` 專案（如 `hakuba_happo_2026 --edition short,A`）：IG 為 no-op，YT 成功時整體 `exit 0`。
- [ ] `--platform ig --privacy private`、`--platform ig --publish-at ...` 與 `--platform all --draft ...` 皆立即報錯；模擬 `--platform all` 下 YT 成功、IG 失敗時：YT 紀錄已保存、exit code 為 `1`、stderr 印出單獨重試 IG 的指令（反之亦然）。
- [ ] `publish draft <theme_id> --platform ig` 呼叫 IG 專屬草稿產生器；`publish update <id> --platform ig` 立即報錯退出；`README.md` 已補充 `--platform` 與 IG 發布範例。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft tests`
- [ ] Manual check: 執行 `.venv/bin/reelcraft publish upload --help` 與 `.venv/bin/reelcraft render --help` 確認參數說明完整清晰。

**Dependencies:** Task 5, Task 6

**Files likely touched:**
- `reelcraft/youtube/cli.py`
- `reelcraft/instagram/cli.py`
- `reelcraft/cli.py`
- `README.md`
- `tests/test_publish_platform_router.py`

**Estimated scope:** Medium (5 files)

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **`instagram_login` (`graph.instagram.com`) 不支援 `upload_type=resumable` / `rupload.facebook.com`** | High | 設為 **Phase 0 `curl` Spike**（寫碼前驗證）；`token.json` 內建 `auth_mode` / `graph_base_url`，可無痛切換至 `facebook_login`（`graph.facebook.com` + FB Page-linked / System User Token）。 |
| **Meta 拒收 ReelCraft 4K 原檔**（`2160×3840` 寬度 > `1920 px`、`45M` > `25 Mbps` 或 > `300 MB`） | High | 設為 **Checkpoint 2 Early Live 4K Validation Gate**，在 Task 5 後立即拿 1 支真實 4K `9:16` 實測；若拒收可直接加 `--prefer-1080p` 改傳 `renderer.py` 已內建產出之 `{output_stem}_1080p.mp4`（H.264 `18M` `+faststart`）。 |
| **誤發公開貼文且無法透過 API 修改/撤回** | High | 預檢強制攔截 `_PREVIEW`、`--platform ig` 拒收 `--privacy != public` 與 `--publish-at`、摘要確認印出醒目不可逆公開警示、顯示完整 caption 與 `thumb_offset`，預設要求人工輸入 `y`。 |
| **Token 出現於例外訊息或 URL logs 外洩** | Med | 一般 API 走 Header（`Bearer` / `OAuth`）；`refresh_access_token` 等強制 query param 端點與所有例外訊息統一經過 `redact_secret()` 清洗；檔案強制 `chmod 0600` 存於 repo 外 `~/.config/reelcraft/instagram/`。 |
| **重構共用層意外破壞既有 YouTube 發布** | Med | 採最小抽取並在 `reelcraft/youtube/` 保留所有 re-export；每個 Task 都以 `tests/test_youtube_publish.py` 回歸驗證。 |
| **大檔上傳至 `rupload.facebook.com` 中途中斷或容器過期** | Low | `upload_video_to_rupload()` 使用固定分塊可迭代 wrapper＋明確 `Content-Length`、checkpoint 持久化（`20h` TTL 檢查）＋查詢伺服器 `offset` 斷點續傳，遇容器過期 4xx 自動重建 1 次。 |
