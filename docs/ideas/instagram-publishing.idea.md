# 統一多平台發布介面與 Instagram Reels 直傳（`reelcraft publish --platform`）

## Problem Statement
我們如何（How Might We）在現有 `reelcraft publish` 統一介面下引入 `--platform {yt,ig,all}` 多平台發布架構，讓個人創作者能以「零外部圖床、預設直傳 4K 原檔、從影片挑選封面幀（`thumb_offset`）」的極簡流程把 9:16 Reels 安全發布至 Instagram，同時維持既有 YouTube 指令 100% 向下相容，並有效防範 IG API「無 `private` 草稿、一發即公開、不可事後編輯」與 4K 規格超標拒收的風險？

## Recommended Direction
採用 **「統一 `--platform` 發布層 ＋ 直傳優先＋超標警告 ＋ 零外部服務 `thumb_offset` 封面」** 架構。在 CLI 上擴充現有 `reelcraft publish`（不另開頂層 `reelcraft ig` 指令），預設 `--platform yt` 確保既有指令與文件完全相容；當指定 `--platform all` 時，自動依影片比例過濾，**僅將 `9:16` 直式 Reels 版本送往 Instagram**，而橫式與直式版本皆可照常送往 YouTube。

傳輸與封面策略以極簡零外部依賴為原則：透過 Meta 的 `upload_type=resumable` 將本地影片直接串流上傳至 `rupload.facebook.com`，並捨棄需要公開 HTTPS 圖床的 `cover_url`，改用原生 **`thumb_offset`（毫秒）** 從影片中指定封面幀。針對 ReelCraft 片頭淡入（`FADE_IN_SEC = 1.5s`），預設偏移會自動避開黑場（例如 `3000ms`），並支援 `--thumb-offset` 指定秒數／毫秒及可選產生「候選封面條 JPG」供肉眼快速挑幀。

面對 ReelCraft 正式 4K 預設輸出（[reelcraft/models.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/reelcraft/models.py#L69)：`hevc_videotoolbox` / `hvc1`、`45M` 碼率、直式 `2160×3840`）與 Meta 官方 Reels API 文件上限（最大水平寬度 `1920 px`、最大視訊碼率 `25 Mbps`、標準上限 `300 MB`）之間的落差，採取**「方向 B：預設直傳 4K 原檔＋預檢明確警告＋既有 1080p 伴隨檔一鍵切換」**。註：`reelcraft/renderer.py` 在正式算圖直式專案時**已會同時產出** `{output_stem}_1080p.mp4`（`1080×1920` H.264 `18M` AAC `256k` `+faststart`），因此 MVP 無需新增 FFmpeg 轉檔邏輯，只需提供 `--prefer-1080p` 切換開關即可零成本備援；對無伴隨 `_1080p.mp4` 的外部 `--video` 檔案才將自動轉檔（`--ig-transcode`）留待 V2。發布前則透過嚴格預檢（含 MP4 `faststart` atom 偵測）、完整顯示 caption 與封面時間點的摘要確認（明確警示將直接公開且不可 API 編輯）及跨平台防重複紀錄把關。

## Key Assumptions to Validate
- [ ] **【#0 寫碼前最高風險：Auth 模式與 `rupload.facebook.com` 相容性】** Meta 官方文件將 `upload_type=resumable`＋`rupload.facebook.com` 列於 **Instagram API with Facebook Login**（`graph.facebook.com`、需綁定 FB 粉絲專頁、`EAA...` / System User Token），而非免綁專頁的 **Instagram API with Instagram Login**（`graph.instagram.com`、`IG...` Token，文件僅記載 `video_url` 拉取）—— *驗證法：在全面實作 `auth.py` / `uploader.py` 前，先執行 Phase 0 最小 `curl` spike，確認 `graph.instagram.com`＋`IG...` Token 是否實際支援 `upload_type=resumable` 並通過 `rupload.facebook.com` 驗證；若否，立即切換（或保留可設定之 `graph_base_url` 支援）至 `graph.facebook.com` Facebook Login for Business 模式。*
- [ ] **【Meta 對 ReelCraft 4K HEVC 原檔的實際寬容度】** 直式 `2160×3840`、`hevc (hvc1)`、`45M` 碼率與 >300 MB 檔案是否能透過 `upload_type=resumable` 成功通過 IG 容器轉檔（不觸發 `ProcessingFailedError`）—— *驗證法：先拿 1 支既有正式 4K 9:16 Reel（如 `christmas_strawberry_cake_2026_reel` 或 `jindaiji_2026_reel`）透過 Meta 開發模式實測 init → rupload → poll 完整流程，紀錄實際接受上限；若被拒收可直接用 `--prefer-1080p` 改傳既有 `_1080p.mp4`。*
- [ ] **【`thumb_offset` 挑選與安全區體驗】** 自動避開片頭 `1.5s` 淡入與前約 `2.6s` 標題壓暗（`3000ms`）＋可選候選封面條 JPG（尾端亦避開 `FADE_OUT_SEC = 2.8s`），已能滿足多數旅行 Reels 的封面需求，且不致於在個人頁 4:5／1:1 格狀裁切下失去主體 —— *驗證法：針對 2～3 支既有 Reels 產出候選封面條與 `thumb_offset` 實發，於 IG App 檢視 Reels 頁與個人主頁格狀預覽效果。*
- [ ] **【開發模式 Token 維護成本】** 若採 Instagram Login，個人創作者帳號（Creator）搭配 Meta Development Mode（Instagram Tester）取得之 60 天 Long-Lived Token，透過程式到期前自動呼叫 `refresh_access_token`（注意須帶 query parameter `access_token` 且 token 須滿 24 小時）可長期免人工重新授權；若改採 Facebook Login for Business，則評估 System User 永久 Token 或 `fb_exchange_token` 維護方式 —— *驗證法：實測 Token 產生、`/me` 驗證與 refresh 端點回應格式與 `expires_in` 更新行為。*
- [ ] **【跨平台共用發布層不過度設計】** 將 `probe_video_details`（含 `faststart` 偵測）、`compute_file_fingerprint`、`write_secure_json`、防重複紀錄與互動確認抽出共用層後，能乾淨承載 `yt` 與 `ig` 差異而不破壞既有 `tests/test_youtube_publish.py` —— *驗證法：以既有測試全數通過為基準進行規劃。*

## MVP Scope
目標以個人自用為核心，打通「統一 `--platform` 指令 → IG Reels 4K 直傳優先（附 `--prefer-1080p` 切換既有伴隨檔）＋封面挑幀 → 安全公開＋防重複紀錄」最小閉環：

- **包含（In）**：
  - **統一 CLI 介面**：在 `reelcraft publish` 子指令擴充 `--platform {yt,ig,all}`（預設 `yt`，向下相容既有指令）；`reelcraft render <theme_id> --publish` 同步支援 `--platform`。
  - **跨平台分流**：`--platform all` 時自動偵測影片比例與 `is_vertical`，只將 `9:16` 版本送往 IG（橫式版本僅送 YT 並提示略過 IG；純橫式專案全數略過 IG 時視為正常 no-op）。
  - **IG 憑證管理（支援可設定 `graph_base_url`）**：支援個人自用 Development Mode，將 IG Token（含 `auth_mode` / `graph_host`）以 `chmod 600` 儲存於 `~/.config/reelcraft/instagram/token.json`，提供到期前自動續期（滿 24h 防護）與 `reelcraft publish auth --platform ig` 驗證。
  - **四步驟 Resumable Upload**：`init`（`media_type=REELS`、`upload_type=resumable`、`caption`、`thumb_offset`）→ `rupload.facebook.com` 串流續傳＋checkpoint（20h TTL）→ 轉檔狀態輪詢（`FINISHED` / `ERROR`）→ `media_publish`。
  - **規格預檢與超標警告**：檢查 `--preview` 阻擋、比例（`9:16`）、編碼（`H.264/HEVC`、`AAC`、`faststart` moov-before-mdat 掃描）、水平寬度（>1920 px 警告）、碼率（>25 Mbps 警告）、檔案大小（>300 MB 警告）、時長與 caption 上限（≤2,200 字）；並支援 `--prefer-1080p` 直接選用 `renderer.py` 已產出之 `_1080p.mp4`。
  - **`thumb_offset` 封面挑選**：預設避開 `FADE_IN_SEC`（`3000ms`），支援 `--thumb-offset` 覆寫（支援秒或毫秒）及候選封面條 JPG（尾端避開 `FADE_OUT_SEC = 2.8s`）協助肉眼選幀。
  - **安全確認與跨平台歷史紀錄**：發布前印出摘要並明確標示「Instagram 無 private 草稿，確認後將立即公開、無法透過 API 修改」；維持 YT 與 IG 各自獨立的 `publish_history.json` 防止重複發布。
  - **一次性設定文件**：比照 `docs/07-youtube-api-setup.md` 補齊 Meta Developer 後台設定與 Tester 授權指南。

- **不包含（Out — 留待後續評估）**：
  - 針對**外部任意 `--video` 檔案**的自動轉檔備案（`--ig-transcode` 1080×1920 H.264/AAC）：待實測確認 4K 直傳被拒收且無既有 `_1080p.mp4` 伴隨檔時再加。
  - IG 草稿文案 `--ai` 客製化調校（初版可先優先讀取 `docs/themes/<id>.md` 內既有 `### Instagram Reels 文案` 區塊，或由既有主題文件剔除 YT 章節／長網址後裁切；`spec` 已納入 IG 專屬 `--ai`）。

## Not Doing (and Why)
- **不做外部圖床／HTTPS Tunnel 上傳 `cover_url`** —— 已改用原生 `thumb_offset` 從影片挑幀，省下 R2/S3/cloudflared 的帳號設定、金鑰管理、清除排程與故障點。
- **不在 MVP 強制預轉 1080p** —— 優先尊重直傳 4K 原檔的期待，僅在預檢發出超標警告，且直式專案已自帶 `_1080p.mp4` 可透過 `--prefer-1080p` 零轉檔成本切換。
- **不做另開頂層 `reelcraft ig` 指令** —— 統一收斂在 `reelcraft publish --platform`，減少指令記憶負擔並利於未來擴充 `--platform all`。
- **不做排程發布（Schedule）與雲端背景 Daemon** —— Instagram Graph API 不支援原生排程參數；MVP 專注於手動觸發發布，不引入額外排程器或 `launchd` 複雜度。
- **不做事後編輯（`update`）與自動刪文** —— Instagram Graph API 不支援修改已發布 Reels 文案或封面，與其包裝不完整的 `update`，不如強化發布前摘要審閱。
- **不做 Meta App Review 與多租戶 OAuth 流程** —— MVP 明確鎖定個人創作者自用，走 Development Mode + Instagram Tester 即可立即使用，避免陷入漫長審核與公開隱私權網站架設。

## Open Questions
- 實測 ReelCraft 既有 4K `9:16` 成品（`2160×3840`、`hevc hvc1`、`45M`）直傳 `rupload.facebook.com` 的結果為何？若超過 1920px 或 25Mbps 被拒收，是否立刻開啟 VideoToolbox 1080p H.264 備案？
- `--thumb-offset` 的候選封面條 JPG 應在 `publish upload --dry-run` 時順便產出，還是提供獨立旗標（例如 `--preview-thumbs`）？
- 發布紀錄是要統一合併至同一份 `publish_history.json`（以 `platform` 作 key 前綴或嵌套欄位），還是維持 `youtube/publish_history.json` 與 `instagram/publish_history.json` 各自獨立以降低既有歷史檔案遷移風險？
- 若未來 `reelcraft publish --platform all` 同時發送 YT 與 IG，IG 成功但 YT 失敗（或反之）時，應如何清楚呈現部分成功狀態並支援只補發失敗平台？
