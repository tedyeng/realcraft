# 01. 兩階段智慧挑片與視覺排雷標準流程（Workflow & Visual Curation）

本文件詳述通用旅遊／紀實微電影的**兩階段智慧高光挑片、多設備時間軸校準、長片多段深度挖掘與縮圖聯絡表（Contact Sheet）視覺排雷**標準工作流。

---

## 一、為什麼需要「自動評分 ＋ 縮圖視覺排雷」雙重機制？

純靠演算法（光流穩定度＋清晰度／色彩飽和度）可以極快從數十分鐘、數十 GB 的 4K 60fps 原始素材中找出「畫面最穩、對焦最利、色彩最飽滿」的區間；但實務上旅遊素材常有以下**演算法高分、實際卻不該入鏡**的狀況：

1. **舉手機／相機穿幫鏡頭**：拍攝者停下腳步、單手拿運動相機同時雙手舉手機或單眼拍照時，畫面極度穩定（穩定度高達 90+ 分），背景又是大景（清晰度 90+ 分），演算法必挑，但畫面下方會有雙手與器材穿幫。
2. **高度重複的交通／移動過場鏡頭**：如纜車、吊椅、乘車或步道等速前進時運動極為平穩，若不加限制，成片中後段會出現十幾段構圖幾乎相同的空景畫面。
3. **具有故事性的人文互動鏡頭**：例如旅途中幫同伴或外國山友拍照留念的溫馨片段，雖然畫面中有手機，卻是整趟旅程珍貴的回憶，需要由人工／視覺檢視決定保留。

因此，標準工作流固定為：
> **階段一：`auto_highlight_edit.py --phase 1` 硬體加速降採樣自動評分與產出縮圖聯絡表 → 視覺巡檢排雷 → 建立或更新 `projects/<theme_name>.py` 分鏡清單 → 階段二：`cinematic_render_engine.py` 4K/720p 硬體加速算圖**

---

## 二、階段一：480p 降採樣與雙指標滑動視窗評分

### 1. Apple Silicon VideoToolbox 硬體解碼加速
直接用 OpenCV `cv2.VideoCapture` 在 CPU 解碼數十 GB 的 4K 60fps HEVC 素材會非常緩慢。`auto_highlight_edit.py` 改以 `ffmpeg -hwaccel videotoolbox` 搭配濾鏡降採樣至 **480p @ 4fps**，透過 `stdout` 管線直接將 `bgr24` 原始幀串流進 Python：
- 搭配多核心 `ProcessPoolExecutor` 平行處理，數十分鐘的 4K 60fps 素材僅需 **約 45～60 秒** 即可完成全片逐秒特徵分析。

### 2. 雙指標評分公式（0–100 分）
以**滑動視窗（視窗長度 3.5s～4.5s，步進 0.5s）**計算每個時間區間的綜合分數：

$$\text{Composite Score} = 0.60 \times \text{Stability} + 0.40 \times \text{Visual}$$

- **穩定度分數（Stability，權重 60%）**：
  - 將灰階畫面縮至 `160px` 寬，計算 Farneback 稠密光流（`cv2.calcOpticalFlowFarneback`）。
  - 同時提取**平移速度中位數（`mag`）**與**幀間運動向量變化率／抖動加速度（`jerk`）**：
    $$\text{shake} = 0.55 \times \text{mag} + 0.45 \times (1.8 \times \text{jerk})$$
    $$\text{stab}_i = 100 \times e^{-26 \cdot \text{shake}}$$
  - 視窗穩定度取 `62% 均值 + 23% 第 15 百分位數（P15）+ 15% 首尾防護（前後 20% 最低穩定度平均）`，只要視窗中間或切入／切出瞬間出現猛烈晃動，就會大幅拉低該視窗分數。
- **清晰度與色彩飽滿度（Visual，權重 40%）**：
  - **邊緣清晰度（50%）**：計算灰階 Laplacian 變異數（`cv2.Laplacian(gray, cv2.CV_64F).var()`），以對數映射 `min(100, log1p(lap_var) / log1p(1200) * 100)` 避免高反差邊緣過度支配。
  - **色彩飽滿度（50%）**：轉換至 HSV 色彩空間，取 S（飽和度）通道均值映射至 0–100 分。
- **長片多段深度挖掘（`--multi-pool`）**：
  - 針對 2～10 分鐘以上的長片素材，加上 `--multi-pool` 參數即可依照影片長度自動挑選最多 5～12 段不重疊（最小間距 12～22 秒）的高分區間，供 3～8 分鐘長版微電影使用。

### 3. 主題驅動多路高召回與 VLM 槽位策展（`--recall-pool` & `--theme`）
為解決純靜止＋高飽和公式漏殺「霧雨／雪景低飽和、淺景深特寫、職人手作與人文互動」遺珠的問題，可改用兩階段「看菜點菜」策展管線：
1. **Stage 1A 本地多路高召回（`--recall-pool`）**：
   - 於 `160px` 光流場拆離外圍 20% 邊框抖動（`camera_jerk`）與中央 60% 主體活躍度（`foreground_activity`），並改用 `4×4` 網格前 25% 清晰度保護淺景深主體、移除低飽和懲罰、遮罩頭尾 `0.5s` 開關機按鍵雜音。
   - 依啟動門檻從 `scenic_stable`（`[STAB]`）、`action_focus`（`[ACT]`）與抗風切 4Hz `audio_moment`（`[AUD]`）三通道挑選 1～4 段不重疊候選，並於 JSON 寫入 `candidate_id` 與頂層 `contact_sheets` 清單。
2. **Stage 1B VLM 看菜開槽位（`--theme` 或獨立執行 `theme_slot_curator.py`）**：
   - 以 `x-goog-api-key` Header 呼叫 Gemini Vision（`<= 4` 張單批、`> 4` 張自動兩階段分批摘要），先盤點實際素材再動態建立 4～6 個敘事槽位，套用原音防爆音夾限與片頭／片尾時間軸字幕保護區後，自動生成可直接 `--preview` 的 `projects/<theme_id>_draft.py`。

---

## 三、多設備時間軸校準（手機 vs. 相機跨時區陷阱）

混剪手機（`.MOV`）與運動相機／空拍機（`.MP4`）時，**絕對不可只看檔名或檔案修改時間（`mtime`）**。

### 常見時區陷阱
出國旅遊時，手機連網會自動切換為當地時區（例如日本 `UTC+9`），但運動相機（如 DJI / GoPro）或單眼常忘記切換時區而停留在原居住地時區（例如 `UTC+8`）：
- 相機的**檔名時間**會比當地實際時間慢 1 小時（看起來比手機還早拍）。
- 但檢查 `ffprobe` 的 **`format.tags.creation_time`（UTC 時間，`...Z`）**，許多相機內部儲存的 UTC 時間戳其實**本來就是正確的絕對時間**！

### 校準鐵律
1. **一律以 `format.tags.creation_time`（UTC 絕對時間戳 `epoch`）作為主排序依據**。
2. 若發現相機檔名時間與 UTC 換算當地時間相差整數小時，**先透過縮圖聯絡表抽檢前幾支影片的畫面內容**（例如：是在起點車站？還是在半山腰？），確認 UTC 時間是否已經正確，切勿盲目對 `creation_epoch` 加減時區。

---

## 四、縮圖聯絡表（Contact Sheet）視覺排雷法

執行階段一時加上 `--contact-sheet ./contact_sheets`，腳本會先清理目錄舊 `contact_sheet_*.jpg`，並預設擷取所有入選片段的**首／中／尾三聯格（`filmstrip`）**（亦可 `--contact-mode single` 切回單張中間幀），於頂部壓上 `#編號 [通道] 檔名 起訖秒數`（直式 9:16 自動採用精簡防溢位排版），直接檢視圖片進行篩選：

| 巡檢項目 | 判斷標準 | 處理方式 |
|---|---|---|
| **手部／器材穿幫** | 畫面下方中央或角落出現雙手握持手機、鏡頭筒身 | 直接剔除，或改挑同一支影片其他無穿幫的高分區間 |
| **旅途人文互動** | 雖有拿手機，但畫面主體是幫旅伴或山友在地標前拍照留念 | **保留**（為影片增添溫度與故事感） |
| **重複交通過場** | 纜車、吊椅、乘車連續出現多段相似構圖 | 精簡版只留最具代表性的 3～4 段，每段縮短為 `2.2s～2.5s` |
| **核心高光大景** | 主景區無路人干擾的純淨大景或倒影 | 延長至 `4.5s～7.5s`，並標記套用 `zoom=True`（3% 緩慢數位推進） |
| **隔窗拍攝反光** | 隔著車窗或展望台玻璃拍攝的遠景／縮時，天空角落有微小室內燈光反光點 | 改為單一連續長鏡頭不切段（避免跳接），並套用 `base_scale=1.15, crop_down=True` 放大向下裁切把反光點藏出黑邊外 |

---

## 五、v2.2 五階段雙重自審閉環架構（`--preflight` ＋ `--preview --review`）

僅看靜態縮圖聯絡表無法發現「配樂後半段變電音重拍」、「現場講話在句中硬切斷句」、「中間某秒舉起單眼鏡筒穿幫」或「鏡頭前 0.7 秒拉焦模糊」。v2.2 建立完整的預覽自審閉環，讓所有微調都在 10～15 秒的 `5Mbps` 輕量預覽階段完成，**4K 旗艦母帶只需算圖一次**：

1. **專案 `.env` 私密金鑰管理與常青模型備援鏈**：
   - 於專案根目錄建立 `.env`（複製自 `.env.example`，已由 `.gitignore` 保護排除），填入 `GEMINI_API_KEY="..."` 後，`video_critic.py`、`theme_slot_curator.py`、`cinematic_render_engine.py` 與 `auto_highlight_edit.py` 皆會零依賴自動讀取。
   - 預設採用常青模型別名 `gemini-flash-latest`，並內建多模型自動備援鏈（`gemini-flash-lite-latest`、`gemini-pro-latest`、`gemini-3.8-flash` 等），遇單一模型停用（404）或尖峰負載（503/429）時自動無縫切換。
2. **配樂曲庫聲學體檢（`music_catalog.py`）**：
   - 以 8kHz 單聲道快速掃描曲庫，計算低頻鼓點佔比（`sub_bass_ratio`）、P97 瞬態衝擊度（`percussive_flux`）、後半段能量暴衝（`second_half_surge_db`）與自然尾音結束秒數（`natural_end_sec`），自動分類為 `poetic_calm` / `acoustic_folk` / `epic_cinematic` / `energetic_beat`，讓成片片長直接對齊自然收尾和弦。
3. **算圖前秒級預檢（`projects/<id>.py --preflight`）**：
   - 自動抽檢每段分鏡頭尾 `0.15s` vs 中段清晰度（抓出拉焦失焦）、量測保留人聲片段之增益後電平與尾端 `0.30s` 斷句風險、檢查人聲特寫與風景之間是否誤用 `fade` 造成殘影。
4. **雙重自我審查：雲端 Gemini API 連續審片 ＋ 本地防幻覺核實與全鏡首/中/尾複核**：
   - **第一層（雲端 `video_critic.py` 連續影音把關）**：透過 Gemini Files API 暫存上傳輕量預覽片（審畢於 `finally` 強制自動刪除雲端暫存檔），發揮獨立視角（Fresh-Context Review）優勢：直接**聽懂整條音軌的語意斷句與配樂情緒契合度**，並捕捉靜態抽樣容易漏掉的**連續動態穿幫**（如鏡頭尾端最後 1 秒舉起單眼遮光罩或邊緣掠過半張人臉）。
   - **第二層（本地確定性核實 ＋ Agent 全鏡 IN/MID/OUT 總覽圖複核）**：針對雲端模型回報的每個時間點自動核對引擎 `caption_y_ratio` / `bar_h` 安全區座標（過濾模型偶發的像素位置幻覺）、以 `0.35s` 步進掃描清晰度定位精準失焦秒數，並檢視全片每鏡實際算圖後的首／中／尾畫面與最後 5 秒尾音衰減曲線，將所有修正一次寫回腳本後才執行最終 4K 算圖。

> **統一 `reelcraft` CLI 捷徑（v2.3+）**：上述步驟亦可直接透過統一命令列執行：`reelcraft scan --phase 1 ...`、`reelcraft music ...`、`reelcraft preflight <theme_id>`、`reelcraft render <theme_id> --edition short --preview --review`，以及獨立審片 `reelcraft review --video <path>`。
