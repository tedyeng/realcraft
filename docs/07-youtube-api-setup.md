# 07. YouTube Data API v3 設定與發布操作指南（`reelcraft publish`）

本文件說明如何一次性完成 Google Cloud OAuth 2.0 授權設定，並使用 `reelcraft publish` 安全上傳 4K 60fps 橫式微電影與 9:16 YouTube Shorts。

---

## 一、Google Cloud 一次性設定

1. **建立專案並啟用 API**：
   - 前往 [Google Cloud Console](https://console.cloud.google.com/) 建立新專案（例如 `reelcraft-uploader`）。
   - 前往 **APIs & Services → Library**，搜尋並啟用 **YouTube Data API v3**。
2. **設定 OAuth 同意畫面（重要：避免 7 天過期）**：
   - 前往 **APIs & Services → OAuth consent screen**（Google Auth Platform → Audience）。
   - 選擇 **External**，填寫應用程式名稱（如 `ReelCraft Uploader`）與聯絡 Email。
   - **建議將發布狀態從 `Testing` 切換為 `In production`**：個人自用無須提交 Google 驗證，首次授權時在瀏覽器點選「進階 → 前往 ReelCraft Uploader（不安全）」即可；若停留在 `Testing`，Refresh Token 會在 **7 天後自動過期**。
3. **建立 Desktop App OAuth 憑證**：
   - 前往 **APIs & Services → Credentials → Create Credentials → OAuth client ID**。
   - Application type **務必選擇 `Desktop app`（電腦版應用程式）**（切勿選 Web application）。
   - 下載 JSON 並存放在 repo **外部**：
     ```bash
     mkdir -p ~/.config/reelcraft/youtube && chmod 700 ~/.config/reelcraft/youtube
     mv ~/Downloads/client_secret_*.json ~/.config/reelcraft/youtube/client_secret.json
     chmod 600 ~/.config/reelcraft/youtube/client_secret.json
     ```
   - *(可透過環境變數或 `.env` 中的 `REELCRAFT_YT_CLIENT_SECRET`、`REELCRAFT_YT_TOKEN_PATH` 覆寫預設路徑。)*

---

## 二、執行一次性授權與頻道驗證

```bash
.venv/bin/reelcraft publish auth
```

執行後會開啟瀏覽器並於本機 `127.0.0.1` loopback 接收回呼（PKCE S256 ＋ `state` 防 CSRF），完成後會將 Token 以 `chmod 600` 儲存至 `~/.config/reelcraft/youtube/token.json`，並顯示授權對應的 YouTube 頻道名稱與 ID。

---

## 三、常用發布指令

```bash
# 1. 解析既有 docs/themes/<id>.md 與 _timeline.md 產出發布草稿 JSON（可選 --ai 呼叫 Gemini）
.venv/bin/reelcraft publish draft hakuba_happo_2026 --edition short
.venv/bin/reelcraft publish draft hakuba_happo_2026 --edition short --ai

# 2. 先以 --dry-run 執行預檢並檢視 API Payload（不會呼叫 OAuth 或上傳）
.venv/bin/reelcraft publish upload hakuba_happo_2026 --edition short \
  --draft tmp/publish_hakuba_happo_2026_short.json \
  --dry-run

# 3. 正式上傳（預設 privacy=private，採 16 MB 串流分塊續傳；支援 --playlist / --create-playlist / --force）
.venv/bin/reelcraft publish upload hakuba_happo_2026 --edition short \
  --draft tmp/publish_hakuba_happo_2026_short.json \
  --playlist "2026 日本賞楓" --create-playlist

# 4. 獨立上傳任意 MP4（免指定 <theme_id>，例如 2.5D 視差影片）
.venv/bin/reelcraft publish upload \
  --video ~/Movies/hakuba-happo-parallax-intro-29s-4k.mp4 \
  --title "白馬八方池 2.5D 視差導覽" \
  --privacy unlisted

# 5. 多版本批次錯開排程與說明欄自動互連（支援 --edition short,A 或 all）
.venv/bin/reelcraft publish upload hakuba_happo_2026 --edition short,A \
  --publish-at "2027-01-01T18:00:00+08:00" --schedule-interval 24 \
  --cross-link --playlist "2026 日本賞楓" --dry-run

# 6. 算圖＋縮圖＋章節同步＋發布一條龍（僅正式 4K 版，--preview --publish 預設阻擋）
.venv/bin/reelcraft render hakuba_happo_2026 --edition short,A \
  --thumbnails --sync-doc --publish \
  --publish-at "2027-01-01T18:00:00+08:00" --schedule-interval 24 \
  --cross-link --dry-run

# 7. 查詢轉檔進度與隱私狀態
.venv/bin/reelcraft publish status <VIDEO_ID>

# 8. 免重傳影片，更新標題／說明／縮圖／隱私或排程時間（Read-Modify-Write）
.venv/bin/reelcraft publish update <VIDEO_ID> --title "新標題"
.venv/bin/reelcraft publish update <VIDEO_ID> --thumbnail ~/Movies/new_thumb.jpg
.venv/bin/reelcraft publish update <VIDEO_ID> --publish-at "2026-12-30T20:00:00+08:00"
```

---

## 四、配額與常見問題

- **預設配額（2026 年制）**：每日 `100` 次 `videos.insert`，其餘端點共用每日 `10,000` units（太平洋時間午夜重置）。遇 `quotaExceeded` 時 CLI 會立即停止不盲目重試。
- **未驗證專案公開上傳**：自 2026 年 11 月起，未經 Compliance Audit 驗證的 GCP 專案在預設配額內即可直接上傳 `public` / `unlisted` / `private` 影片，不再強制鎖定私人模式。
- **Shorts 縮圖自動等待轉檔**：對 9:16 直式且 ≤ 180 秒的影片，CLI 會先輪詢 `processingDetails` 至 `succeeded` 後才呼叫 `thumbnails.set`；若遇 `failed`/`terminated` 則立即報錯中止。
- **斷點續傳位置**：進行中的 `upload_uri` 暫存於 repo 外部 `~/.cache/reelcraft/youtube/sessions/`（`chmod 700`/`600`）；若重跑時修改了標題或說明，系統會自動廢棄舊 session 並重新建立上傳。
- **防重複上傳紀錄（`publish_history.json`）**：成功取得 `video_id` 後，會立即在 `~/.config/reelcraft/youtube/publish_history.json` 以原子寫入記錄檔案指紋（大檔取大小＋首尾 1 MiB SHA-256，免掃描整支 4K 檔案）與各步驟狀態（`video_uploaded`、`thumbnail_set`、`playlist_added`）。即使後續縮圖或播放清單步驟失敗，二次執行 `upload` 仍會攔截防重傳並引導改用 `publish update <VIDEO_ID>` 補做（確定要重傳請加 `--force`）。
- **Token 出現 `invalid_grant`**：請重新執行 `.venv/bin/reelcraft publish auth`，並確認 GCP Consent Screen 已切換至 `In production`。
