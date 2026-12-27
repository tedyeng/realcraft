# 08. Instagram Reels API 設定與發布指南（`reelcraft publish --platform ig`）

本文件說明如何在 [Meta for Developers](https://developers.facebook.com/) 完成一次性個人自用設定，並使用 `reelcraft publish --platform {ig,all}` 直接發布 9:16 Instagram Reels。

---

## 一、Phase 0 實測結論（2026-12-27）

1. **授權與端點**：Meta 新版「統一登入（Unified Login）」核發的 **`EAA...` 系統用戶權杖（SUAT）為永不過期（`expires_at: null`）**，走 `auth_mode="facebook_login"`、`graph_base_url="https://graph.facebook.com"`，且 `/me` 回傳的是 System User 而非 IG 帳號——因此驗證 IG 帳號必須呼叫 `GET /{user_id}?fields=id,username`。
2. **4K vs 原生 `_1080p.mp4` 實測對照**（同帳號、同 Token、同影片 `2024_東京井之頭恩賜公園_湖畔秋色_Reel`、`faststart=True`、未呼叫 `media_publish`）：
   - `_4K.mp4`（`2160×3840`、`hevc hvc1`、`60fps`、`45.5 Mbps`、`126.8 MB`）→ 上傳 100% 後遭 Meta 回傳 **`HTTP 400 ProcessingFailedError`（`retriable: false`）**。
   - **原生 `_1080p.mp4`**（`1080×1920`、`h264 avc1`、`60fps`、`18.0 Mbps`、`AAC 258k`、`+faststart`、`50.6 MB`）→ `HTTP 200 Upload Successful.`（32.5s）並直達 **`status_code: FINISHED`**。
3. 因此主題模式下 `reelcraft publish --platform ig` **預設優先選用 `{output_stem}_1080p.mp4`**（零額外轉檔）；若缺少 `_1080p.mp4` 會警告並回退 `_4K.mp4`（亦保留 `--prefer-4k` 供未來測試）。
4. **實測 `rupload` 三階自適應輕量優化**（避開 Meta 30–35 秒單次解碼／上傳逾時牆；正式上傳前自動轉出暫存檔，不動原始檔，可用 `--no-auto-optimize` 關閉）：
   - `≤ 42s`：`1080p60` / 目標 `≤ 24 MB` / `H.264 High@L4.2`（`+faststart`）
   - `42–48s`：`1080p30` / 目標 `≤ 18 MB` / `H.264 High@L4.1`（`+faststart`，高尾山 `44.0s` 實證）
   - `> 48s`：`720p30` / 目標 `≤ 15 MB` / `H.264 High@L3.1`（`+faststart`，皇居乾通り `50.6s` 實證）

---

## 二、Meta for Developers 一次性設定

1. **切換 IG 帳號類型**：在 Instagram App 將帳號設為 **創作者（Creator）** 或 **商業（Business）** 專業帳號，並維持 **公開（Public）**。
2. **建立 Meta App**：前往 [developers.facebook.com](https://developers.facebook.com/) → **建立應用程式** → 選擇 **「管理 Instagram 的訊息和內容」** 使用案例（或 **其他 → 商業**）。
3. **新增 Instagram 測試人員（個人自用免審核）**：
   - App 維持 **尚未發布（開發模式）** 即可，無需提交 App Review。
   - 在 **應用程式角色 → 角色 → 新增人員** 中選擇 **Instagram 測試人員（Instagram Tester）**，輸入你的 IG 使用者名稱送出邀請。
   - 前往 [instagram.com](https://www.instagram.com/) → **設定 → 網站權限 → 應用程式和網站 → 測試人員邀請** 按 **接受**。
4. **設定統一登入與產生權杖**：
   - 前往左側 **使用案例 → 自訂「管理 Instagram 的訊息和內容」**。
   - **步驟 1（設定應用程式）**：點 **建立新設定**（保留預設 `instagram_basic`、`instagram_content_publish` 權限），於「註冊新的重新導向網址」填入 `https://localhost/` 後按 **儲存**。
   - **步驟 2（產生存取權杖）**：點擊你的 IG 帳號旁的 **產生權杖**（記下帳號下方的數字 **IG User ID**），複製產生的 `EAA...` 權杖並備份至密碼管理器。

---

## 三、匯入與驗證 Token（權限 `0600`）

```bash
# 匯入 EAA SUAT Token（會透過互動隱藏輸入，不寫入 shell 歷史）
.venv/bin/reelcraft publish auth --platform ig --user-id <YOUR_IG_USER_ID>

# 驗證既有 ~/.config/reelcraft/instagram/token.json
.venv/bin/reelcraft publish auth --platform ig --verify-only
```

*(可透過環境變數或 `.env` 中的 `REELCRAFT_IG_TOKEN_PATH`、`REELCRAFT_IG_HISTORY_PATH` 覆寫預設路徑。)*

---

## 四、常用發布指令

```bash
# 1. 產出 IG 專屬發布草稿 JSON（優先擷取 docs/themes/<id>.md 的 ### Instagram Reels 區塊；可選 --ai）
.venv/bin/reelcraft publish draft jindaiji_2026_reel --platform ig --edition short
.venv/bin/reelcraft publish draft jindaiji_2026_reel --platform ig --edition short --ai

# 2. 預檢 IG 上傳 Payload（--platform ig --dry-run 預設自動產出 6 幀候選封面條 JPG；加 --no-preview-thumbs 可略過）
.venv/bin/reelcraft publish upload inokashira_park_2024_reel --platform ig --edition short --dry-run

# 3. 正式發布 Reels（指定第 4.5 秒為封面；發布前會顯示不可逆公開警示並要求確認）
.venv/bin/reelcraft publish upload inokashira_park_2024_reel --platform ig --edition short --thumb-offset 4.5s

# 4. 跨平台批次發布（--platform all：9:16 自動送 YT+IG，16:9 僅送 YT 並略過 IG）
.venv/bin/reelcraft publish upload hakuba_happo_2026 --platform all --edition short,A --dry-run

# 5. 算圖＋縮圖＋跨平台發布一條龍
.venv/bin/reelcraft render jindaiji_2026_reel --edition short --thumbnails --sync-doc --publish --platform all --dry-run

# 6. 查詢容器轉檔狀態或已發布貼文 permalink
.venv/bin/reelcraft publish status <CONTAINER_OR_MEDIA_ID> --platform ig
```

> **⚠️ 安全提醒**：Instagram Graph API **無 `private` 草稿、無原生排程、亦不支援事後 API 編輯**。`reelcraft publish --platform ig` 會硬阻擋 `--privacy private/unlisted` 與 `--publish-at`，並在正式發布前印出完整文案與 `thumb_offset` 供確認。
