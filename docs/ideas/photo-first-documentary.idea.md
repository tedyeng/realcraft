# 靜態照片主導紀錄片之雙層人物零裁切自適應運鏡引擎（Photo-First Documentary & Person-Safe Adaptive Motion）

## Problem Statement
我們如何（How Might We）讓 ReelCraft 在面對「90% 以上為多比例靜態老照片（`4:3` `4608×3456` / `4000×3000`、`3:2` `4288×2848`、`3:4` / `2:3` 直式人像）、長達數日零影片、且夾雜少數老式 `1080i` `.MTS` 攝影機片段」的旅遊紀實專案時（以 2012 EBC 健行 18 天為首發實證：**3,849 張 JPEG vs. 12 支 `1080i 50fps .MTS` 影片，且前 9 天完全零影片**），在**數學上 100% 保證人物與關鍵地標零誤裁切**的前提下，徹底消除 `zoom=False` 靜態投影片定格感，並維持 Apple Silicon 輕量極速與紀錄片純粹質感？

## Recommended Direction
採用 **「雙層人物零裁切自適應運鏡引擎（Two-Tier Person-Safe Adaptive Motion Engine）」**（通用核心模組 `reelcraft/photo_motion.py` ＋ `reelcraft/cache.py` 自動整合），讓每一張靜態照片都依據其真實長寬比與人物安全框自動決定最佳運鏡層級，不再靠人工逐張寫死 `zoom=False` 與每案複製 `tmp/build_*_assets.py`：

1. **Tier 1：滿版「人物安全走廊」多向緩動運鏡（Full-Bleed Safe-Corridor Multi-Vector Rig）**
   - 針對純風景照或人物垂直佔比仍有裁切餘裕的橫式照片（典型 `3:2` 或 `4:3` 寬景），自動偵測畫面中所有人臉＋人體邊界框（macOS 本機優先使用系統內建 `/usr/bin/swift` 呼叫 Apple `Vision` 框架 `VNDetectHumanRectanglesRequest` + `VNDetectFaceRectanglesRequest`，跨平台 Linux CI 自動退回純 OpenCV Haar/HOG，並保留人工 `safe_boxes` 覆寫供遠距剪影或**關鍵地標牌面**鎖定），外擴解剖學安全留白後合成聯集保護框 $B_{\text{safe}}$。
   - 在起點視窗 $W_0$ 與終點視窗 $W_1$ **皆 100% 包覆 $B_{\text{safe}}$** 的凸集合約束下，求解 Smoothstep（$\tau(p) = 3p^2 - 2p^3$）子像素 `cv2.warpAffine` 運鏡，支援 5 大變化向量（`push_in` 緩推、`pull_out` 由人物拉遠揭示雪山全貌、`pan_lr` / `pan_rl` 橫向山脊搖鏡、`tilt_up` / `tilt_down` 善用 `4:3` 的 25% 垂直餘裕仰搖至峰頂、`drift_diag` 斜向漂移）。因凸視窗線性插值性質，中間每一幀**數學上必然零裁切任何人物**。

2. **Tier 2：「會呼吸的懸浮畫框／敘事雙拼」（Living Floating Card & Narrative Diptych）**
   - 在 `4:3` 頂天立地全身合照（例如人物佔滿畫面 72% 以上高度且頭頂緊貼雪峰或牌面）或 `3:4` / `2:3` 直式人像中，`16:9` 滿版裁切天生會切掉 25%～55% 高度，數學上**不存在任何滿版視窗能不裁切主體**。
   - 此類照片自動分流至內建的雙層動態畫框：前景以 `ImageOps.contain` **100% 完整保留原圖（0 像素裁切）**，加上精緻細邊框與柔和陰影，在逆向極慢漂移的柔焦暗岩背景上方以 `1.6%～2.0%` Smoothstep 微幅懸浮推進（或雙拼卡左右微差速進場）。既嚴守「絕不裁到人與必收地標牌面」，又徹底消滅舊版 `zoom=False` 的死板結凍感。

3. **三大配套紀錄片生動化支柱**
   - **三檔呼吸節奏（Three-Gear Pacing）**：打破固定 3.0 秒輪播節奏——同場景連續步態／吊橋／犛牛隊以 `1.3～1.8s` 硬切推進；標準人物畫框與雙拼停留 `2.6～3.4s`；日照金山、冰川與必收代表大景拉長至 `4.5～5.8s` 凝視。全面採用 `bar_h=0` 保留完整 `16:9` 垂直視野。
   - **老式 `1080i` AVCHD 自動去交錯（`bwdif`）**：在 `reelcraft/cache.py` 自動偵測隔行掃描 `field_order`（`tt` / `bb` / `tb` / `bt`），於縮放至 4K 前置入 `bwdif=mode=send_field:parity=auto:deint=all`，消除鋸齒梳狀紋，讓後段高海拔攻頂日 12 支 `.MTS` 真實動態與風聲／腳步環境音自然接棒前 9 天純照片敘事。
   - **多機位色調統一與 100% 全新未使用配樂**：對齊 2012 年 Nikon `3:2` 與雙台 Lumix `4:3` 在高海拔強紫外線下的色偏與反差，並透過 `music_catalog.py` 跨全 repo 所有 git 分支排重與無提示盲測（blind audition），選定與 3.5～4.5 分鐘海拔爬升弧線契合的純器樂配樂。

## Key Assumptions to Validate
- [ ] **【幾何可行性與 Tier 1 / Tier 2 分流比例】** 在 EBC 含人物橫式照片中，約 50%～65% 可走 Tier 1 滿版安全走廊運鏡，其餘緊湊全身合照與直式人像（包含必收的 **Base Camp 合照** 與 **EBC 黃色牌子** 若構圖貼邊）皆能自動且乾淨地路由至 Tier 2 懸浮畫框／雙拼或 `safe_boxes` 鎖定滿版，零誤裁任何人物或牌面文字 —— *驗證法：執行 `--preflight` 邊界框稽核並於 Preview 成片抽取所有含人鏡頭的 `IN / MID / OUT` 總覽圖覆核。*
- [ ] **【Apple Vision 在高山裝備下的人體與人臉召回率】** 登山客普遍配戴毛帽、遮陽帽與墨鏡，僅靠 Haar 正面人臉易漏檢；macOS `VNDetectHumanRectanglesRequest(upperBodyOnly=false)` 搭配 `VNDetectFaceRectanglesRequest` 預期可捕捉絕大多數含裝備全身／半身人物，其餘遠距背影剪影與必收黃色牌子由 `safe_boxes` 人工覆寫補強 —— *驗證法：在 `tmp/` 輸出選定人物照的偵測框 Debug 聯絡表逐張目視核對。*
- [ ] **【EXIF `DateTimeOriginal` 與多機時鐘偏移校準】** 必須讀取 EXIF SubIFD `0x8769` 的 `DateTimeOriginal`（tag `36867`）而非頂層 `DateTime`（tag `306`，會混入返國轉檔日期），並校準 4 台相機在台灣（`UTC+8`）與尼泊爾（`UTC+5:45`）的時差，方能正確還原每日行程時序 —— *驗證法：抽查 `09-26`～`10-13` 跨相機同場景照片之時間軸排序。*
- [ ] **【`bwdif` 對 `1080i 50fps .MTS` 升頻 4K 60fps 之畫質與同步】** 加入 `bwdif` 去交錯可徹底消除橫向梳狀紋且不影響音畫同步與快取效率 —— *驗證法：對 `00008.MTS` / `00011.MTS` 抽幀放大檢視邊緣與動作流暢度。*

## MVP Scope
- **包含（In）**：
  - 通用引擎新增 `reelcraft/photo_motion.py`（人物／人臉偵測＋快取、安全框聯集擴張、Tier 1 凸集合安全走廊多向緩動求解器、Tier 2 雙層懸浮畫框與敘事雙拼子像素算圖器）。
  - `reelcraft/models.py` 擴充向後相容的 `clip(...)` 選填參數；`reelcraft/cache.py` 支援自動 `bwdif` 去交錯與分派靜態照片至 `photo_motion`；`reelcraft/music.py` 在 `--preflight` 新增人物零裁切與 `bar_h` 遮擋稽核。
  - 完整單元測試 `tests/test_photo_motion.py`（純離線、兼容 Ubuntu CI）。
  - 首發實證專案 `projects/ebc_trekking_2012.py`：3.5～4.5 分鐘 `16:9`（`bar_h=0`）經典 EBC 主線（`Lukla → Namche → Tengboche → Dingboche → Lobuche → Gorakshep / EBC / Kala Patthar` 往返），**必收「EBC 黃色牌子」與「Base Camp 合照」兩張指定照片**，採用全 repo 100% 未使用純器樂配樂，並**先交付 `--preview --review` 預覽版供使用者審核**。
- **不包含（Out — 留待 V2）**：
  - `2012 EBC` 的 `9:16` 直式 Reels 改編版（待 `16:9` 紀錄片審核定案後視需求擴充）。
  - 正式 `4K 60fps` 算圖（必須在使用者審核通過 Preview 後才啟動）。

## Not Doing (and Why)
- **不做 AI 摳圖 2.5D 圖層分離與人工雲霧／飄雪粒子特效** —— 面對上千張 2012 年高海拔老照片，自動摳圖邊緣易出現白邊破綻且合成粒子易顯廉價，維持純粹紀實攝影質感更耐看。
- **不在無實測軌跡檔時偽造 Garmin GPX 衛星地圖動畫** —— 2012 年旅程無原始 `.gpx` 紀錄，不人工杜撰假軌跡；改以精準的「地點 ＋ 海拔高度（如 `NAMCHE BAZAAR · 3,440M`）」章節小標傳達爬升弧線。
- **不新增第三方重型視覺套件（PyTorch / Ultralytics / MediaPipe）** —— 維持 `.venv` 極簡純淨（僅 `numpy`、`opencv-python-headless`、`pillow`）與 GitHub Actions CI 高速通過。
- **不修改 `/Volumes/photo` 與 `/Volumes/video` 內任何原始檔案** —— 嚴格遵守外接素材唯讀原則，所有精選照片快取、聯絡表與預覽產物一律寫入 `tmp/` 與 `~/Movies/`。

## Open Questions
- 針對 3.5～4.5 分鐘的 EBC 海拔爬升敘事弧線，在 `~/Music` 全 repo 未使用曲目經無提示盲測後，應採用「單首長曲一氣呵成」還是「兩首曲目雙樂章（`two_chapter` / `acrossfade`：健行啟程爬升 → EBC 攻頂高潮與返程）」？（預設原則：依盲測聽感與自然終止和弦品質決定最佳方案，並在提交 Preview 時一併附上候選比較報告。）
