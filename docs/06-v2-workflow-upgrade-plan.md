# 06. ReelCraft v2.0 工作流與算圖引擎全面升級計劃書（Workflow & Engine Upgrade Plan）

本文件規劃 **ReelCraft v2.0** 的六大核心升級項目，旨在解決實務剪輯與精修過程中最常發生的「頭尾穿幫漏網」、「改秒數後重新算對拍」、「亮背景吃字需二次重算」、「4K 透明大圖疊加耗時」、「ASMR 原音與雜音無法分鏡獨立控制」及「構圖與文件同步」等痛點。

所有升級均遵循 **100% 向下相容（Backward-Compatible）** 原則：既有的 7 個專案腳本（`projects/*.py`）無須修改即可直接受益於算圖提速、智慧對比度與三聯格排雷，同時在新專案或精修時可選用全新 v2.0 參數。

---

## 一、升級總覽與效益對照表

| 編號 | 升級模組 | 現況痛點（v1.0） | 升級方案（v2.0） | 預期效益 |
|---|---|---|---|---|
| **M1** | **階段一：三聯格膠卷排雷與頭尾防穿幫** | 聯絡表僅擷取單一「正中間幀」，無法發現片段開頭或結尾最後 1~2 秒的路人入鏡、手部穿幫或收鏡甩頭。 | 1. 聯絡表預設升級為**「首 (`+0.3s`) / 中 (`mid`) / 尾 (`-0.3s`)」三聯格膠卷（Filmstrip）**。<br>2. 評分視窗新增**頭尾穩定度下限與邊緣異動懲罰**，自動內縮避開頭尾晃動。 | 階段一排雷即可 100% 抓出頭尾路人與轉身空白，省去算完 4K 才重剪的來回時間。 |
| **M2** | **配樂對拍：鼓點錨點 (`beat_anchor`) 與 BPM 工具** | 前段分鏡只要增減 1~2 秒或調整 `xfade` 時間，後方高潮鏡頭就會錯失配樂鼓點，需人工重算 `bgm_start`。 | 1. `clip()` 新增 `beat_anchor=18.5` 參數，引擎自動依實際時間軸反推 `bgm_start`。<br>2. 新增 `beats(n, bpm)` 拍長輔助函式與 `--detect-beats` 配樂鼓點自動偵測。 | 前段任意修剪秒數，高潮鏡頭永遠 100% 自動咬合配樂主鼓點。 |
| **M3** | **算圖提速：緊密字卡裁切與 `--preview` 秒級預覽** | 標題與小標皆輸出全畫幅 `3840×2160` 透明 PNG 做全畫面 Alpha Blending；微調對拍時每次都得等 4K 60fps + 35mm 顆粒算完。 | 1. **Tight Bounding-Box Overlay**：字卡自動裁切至非透明文字最小偶數邊界框，以 `overlay=x:y` 局部貼合。<br>2. 新增 `--preview`（`720p 30fps` 免顆粒快速預覽模式）。 | 字卡合成像素量減少 **95%+**；微調分鏡與對拍預覽縮短至 **5～8 秒**。 |
| **M4** | **智慧對比：局部背景亮度感知壓暗** | 片頭背景若有亮空／樹梢、片尾若有淺色木砧板或雪地，預設壓暗不足會吃掉白字，需看片後手動調高 `intro_dim_alpha`。 | 合成前自動抽樣首尾鏡「文字落點區域」之亮度（Y 通道均值與 P85 高亮值），若背景偏亮則**自動動態調升片頭／片尾壓暗比例**。 | 雪景、逆光樹梢、淺色桌面第一次出片即保證白字清晰立體。 |
| **M5** | **聲音工程：分鏡 ASMR 原音、自動閃避與響度標準化** | 全片環境音固定單一音量（如 `0.14`），無法單獨凸顯「切蕎麥麵刀工、風鈴、溪流」等 ASMR 原音或單獨靜音路人雜音。 | 1. `clip()` 新增 `ambient`（單鏡原音音量）與 `mute=True`。<br>2. 原音突顯鏡頭自動觸發 **BGM Ducking（配樂柔和閃避壓低）**。<br>3. 支援 EBU R128 響度標準化。 | 職人刀工聲、風鈴聲、流水聲在配樂中自然浮現，且修改原音權重不影響 4K 片段快取。 |
| **M6** | **彈性構圖與章節時間軸自動同步** | `crop_left/right` 僅能置中或推到底；微調分鏡後需手動重算並更新 `docs/themes/<id>.md` 的 YouTube 章節時間碼。 | 1. `clip()` 新增 `pan_x` / `pan_y`（`-1.0 ~ +1.0` 連續無段構圖偏移）。<br>2. 算圖完成自動輸出精準 YouTube Chapters，並支援 `--sync-doc` 自動寫回文件。 | 裁切路人／器材更細膩；YouTube 章節時間碼與最終成片零誤差同步。 |

---

## 二、各模組詳細技術規格與架構設計

### M1. 階段一：三聯格膠卷聯絡表（3-Frame Filmstrip）與頭尾防穿幫演算法
- **檔案**：[auto_highlight_edit.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/auto_highlight_edit.py)
- **演算法升級（`decode_and_score_frames` & `select_highlights`）**：
  - 除了計算視窗整體的 `70% 均值 + 30% P15` 穩定度外，額外檢查視窗**前 20%（Head）與後 20%（Tail）**的局部最低穩定度與邊緣區域光流突變。
  - 若視窗尾端出現收鏡急甩或畫面劇烈變動，該候選視窗分數會被扣減，促使滑動視窗自動挑選「提早 0.5～1.5 秒結束」的純淨區間。
- **三聯格聯絡表（`generate_contact_sheets`）**：
  - 新增 `--contact-mode {filmstrip,single}`（預設為 `filmstrip`）。
  - 每個入選片段同步擷取 3 個時間點：
    - `IN`：`seg.start + min(0.35, seg.duration * 0.15)`（檢視切入瞬間是否穩定、有無穿幫）
    - `MID`：`(seg.start + seg.end) / 2.0`（檢視主構圖）
    - `OUT`：`seg.end - min(0.35, seg.duration * 0.15)`（檢視切出前是否有路人闖入或轉身空白）
  - 3 張縮圖水平拼接為一組膠卷卡，頂部標註 `#編號 檔名 起訖秒數 (片長) | 穩 / 清 / 綜`，底部小字標示 `IN` / `MID` / `OUT` 秒數。

---

### M2. 配樂對拍自動化：`beat_anchor`、`beats()` 與 `--detect-beats`
- **檔案**：[cinematic_render_engine.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/cinematic_render_engine.py)
- **API 設計**：
  1. `clip(..., beat_anchor: Optional[float] = None)`：
     - 當某鏡設定 `beat_anchor=18.5` 時，`render_edition()` 在計算完所有硬切區塊與 `xfade` 轉場重疊後的精準切入時間 `clip_timeline_start` 後，自動計算：
       $$\text{bgm\_start} = \text{beat\_anchor} - \text{clip\_timeline\_start}$$
     - 自動覆寫 `ed.bgm_start` 並於終端機印出校準資訊。
  2. `beats(n: float, bpm: float = 110.0) -> float`：
     - 提供直覺的拍數轉秒數輔助函式，例如 `dur=beats(5, bpm=110)` 自動換算為 `2.73` 秒。
  3. `--detect-beats` CLI 參數：
     - 對當前版本的配樂執行音訊能量包絡（Onset Energy Envelope）分析，自動列出前 30 秒至全曲的顯著鼓點／重拍時間戳（秒），方便快速挑選 `beat_anchor`。

---

### M3. 算圖速度大提速：Tight Bounding-Box Overlay 與 `--preview` 模式
- **檔案**：[cinematic_render_engine.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/cinematic_render_engine.py)
- **Tight Bounding-Box Overlay（`save_tight_overlay_png`）**：
  - 在 `create_main_title_png()`、`create_lower_left_caption_png()`、`create_outro_png()` 完成透明圖層繪製後，透過 `img.getbbox()` 取得非零 Alpha 像素邊界框。
  - 外擴 `8px` 安全邊距並對齊至**偶數像素座標**（`x0, y0, w, h` 均為 2 的倍數，避免 `yuv420p` 色度取樣邊緣偽影）。
  - 僅儲存裁切後的緊密 PNG，並回傳 `(x0, y0)` 供 FFmpeg `overlay=x0:y0` 使用。
- **`--preview`（或 `--draft`）快速預覽模式**：
  - 橫式以 `1280×720 @ 30fps`、直式以 `720×1280 @ 30fps` 算圖，略過 `noise` 35mm 底片顆粒，並使用獨立快取目錄 `.clip_cache/<theme_id>/preview`，輸出 `<output_stem>_PREVIEW.mp4`。
  - 所有字體大小、邊距、遮幅高度（`bar_h`）均按解析度比例自動縮放，預覽畫面排版與 4K 最終版 100% 一致。

---

### M4. 文字對比度智慧化：局部背景亮度自動感知（Auto Luma-Adaptive Dimming）
- **檔案**：[cinematic_render_engine.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/cinematic_render_engine.py)
- **實作機制（`measure_region_luma`）**：
  - `ThemeProject` 新增 `auto_contrast: bool = True`（預設啟用）。
  - 在合成字卡前，對**首鏡（片頭標題出現區間）**與**尾鏡（片尾落款出現區間）**擷取文字落點區域（中央標題區）的亮度統計（`Y_mean` 與 `Y_p85`）。
  - **片頭動態壓暗**：若 `Y_p85 > 155` 或 `Y_mean > 115`，自動將 `intro_dim_alpha` 依亮度線性提升至最高 `0.50`（不會低於使用者原本手動設定的 `intro_dim_alpha`）。
  - **片尾動態壓暗**：若尾鏡結尾背景偏亮（如淺色木砧板、雪地、晴空），自動在最後 `outro_dur_sec + 0.6s` 疊加柔和的片尾壓暗保護或提早淡出曲線，確保片尾白字落款不融入亮背景。

---

### M5. 聲音層次與沉浸感：分鏡 ASMR 原音、BGM 自動閃避與響度標準化
- **檔案**：[cinematic_render_engine.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/cinematic_render_engine.py)
- **API 與混音管線設計**：
  1. `clip(..., ambient: Optional[float] = None, mute: bool = False, duck_bgm: Optional[bool] = None)`：
     - 未指定時，使用 `EditionSpec.ambient_volume`（如 `0.08` 或 `0.16`）。
     - 指定 `mute=True` 時，該鏡原音在最終混音階段完全靜音（`0.0`），徹底消除路人喧嘩或風切雜音。
     - 指定 `ambient=0.42` 時，該鏡時段內的環境原音平滑提升至 `0.42`（凸顯切蕎麥麵聲、風鈴聲、溪流聲）。
  2. **不破壞 4K 視訊快取的動態音訊曲線**：
     - 分鏡原音音量變化與 BGM 自動閃避（Ducking）全部在**最後 3 秒的音訊混音階段**透過時間區間表達式（`volume` 動態包絡）完成。因此調整任何鏡頭的 `ambient` 或 `mute`，**完全不需重新轉碼 4K 視訊片段**！
  3. **BGM 自動閃避（Auto Ducking）與響度校準**：
     - 當某鏡設定較高原音（`ambient >= 0.25` 或 `duck_bgm=True`）時，配樂在該鏡頭時間區間內自動平滑壓低（預設乘上 `0.68`，約 `-3.3dB`），讓現場原音清澈透出。
     - `EditionSpec` 新增 `bgm_loudnorm: bool = False`（可選啟用 EBU R128 `loudnorm=I=-16:TP=-1.5:LRA=11` 母帶響度統一）。

---

### M6. 彈性連續構圖偏移（`pan_x`, `pan_y`）與章節時間軸自動同步（`--sync-doc`）
- **檔案**：[cinematic_render_engine.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/cinematic_render_engine.py)
- **連續構圖偏移**：
  - `clip(..., pan_x: Optional[float] = None, pan_y: Optional[float] = None)`：
  - 接受 `-1.0`（最左／最上）至 `+1.0`（最右／最下）的連續浮點數（`0.0` 為正中央）。例如 `base_scale=1.15, pan_x=0.45` 可精準往右偏移 45% 避開左側小範圍穿幫，又不必推到最極端邊緣。
- **YouTube Chapters 自動輸出與 `--sync-doc`**：
  - 每次算圖完成時，自動根據實際 `caption_events` 與 `title_main` 在終端機輸出格式化的 **YouTube 自動章節（Chapters）清單**（含 `00:00` 序幕與各小標精準 `MM:SS`）。
  - 若加上 `--sync-doc` 參數，自動將最新分鏡時間軸與章節時間碼同步輸出至 `docs/themes/<theme_id>_timeline.md`（或更新既有主題文件）。

---

## 三、實作與驗證步驟

1. **升級 [auto_highlight_edit.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/auto_highlight_edit.py)**：
   - 實作頭尾穩定度與邊緣異動懲罰。
   - 實作 `filmstrip`（首／中／尾三聯格）縮圖聯絡表生成器與 `--contact-mode` CLI 選項。
2. **升級 [cinematic_render_engine.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/cinematic_render_engine.py)**：
   - 實作 `beats()`、`beat_anchor` 自動反推 `bgm_start` 與 `--detect-beats` 鼓點偵測。
   - 實作 `save_tight_overlay_png()` 緊密偶數邊界框字卡裁切與 `--preview` 秒級預覽模式。
   - 實作 `measure_region_luma()` 首尾文字區亮度自動感知與動態壓暗保護。
   - 實作分鏡 `ambient` / `mute` / `duck_bgm` 動態混音包絡與 `bgm_loudnorm`。
   - 實作 `pan_x` / `pan_y` 連續構圖偏移與 YouTube Chapters 自動輸出／`--sync-doc`。
3. **更新範本與文件**：
   - 更新 [projects/theme_template.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/projects/theme_template.py) 與 [README.md](file:///Users/tedyeng/VSCodeProjects/reelcraft/README.md) 展示 v2.0 新功能與 CLI 指令。
4. **整合測試與實證**：
   - 執行語法與功能驗證（測試 `--detect-beats`、Tight Bounding-Box 字卡生成、分鏡時間軸與自動章節計算），確保既有專案 100% 相容且新功能運作無誤。
