# Spec: Photo-First Documentary Engine & 2012 EBC Inaugural Film — V1 (Rev 2)

- **Status:** Approved
- **Source Idea:** [docs/ideas/photo-first-documentary.idea.md](../ideas/photo-first-documentary.idea.md)
- **Target Version:** V1

---

## Assumptions

以下為本規格採取之前置假設，均已納入核准範圍：

1. **零新增第三方 pip 套件依賴 & Ubuntu CI 相容**：`.venv` 維持既有極簡環境（`numpy`、`opencv-python-headless`、`pillow`，開發依賴 `ruff`）。macOS 本機優先透過系統內建 `/usr/bin/swift` 呼叫 Apple `Vision` 框架執行離線高召回人體＋人臉偵測（結果原子快取至 JSON）；Linux CI 或無 `swift` 環境自動退回 OpenCV Haar/HOG 偵測器與顯式 `safe_boxes` 覆寫。
2. **100% 向下相容既有專案與快取鍵**：`clip(...)` 新增參數全數具安全預設值（`motion=None`、`motion_ease="smoothstep"`、`motion_amount=None`、`person_safe=False`、`safe_boxes=None`、`diptych_mate=None`、`card_theme=None`、`deinterlace="auto"`）；既有 45+ 部未啟用新參數的專案與漸進式（`progressive`）影片不改變任何濾鏡字串或 MD5 快取雜湊。
3. **唯讀原始素材、本機快取隔離與可重現清單**：嚴禁寫入、移動或刪除 `/Volumes/photo/2012/EBC Trekking` 與 `/Volumes/video/Life/2012/EBC Trekking` 內任何檔案。因 SMB 網路碟逐檔掃描開銷高，禁止對數千檔案執行並行重度 `stat`；精選照片一律採單線程循序複製至 `tmp/selected_photos_ebc_trekking_2012/` 後再於本機高速執行偵測與算圖。另將精選照片清單持久化於 **`projects/ebc_trekking_2012_photos.json`**（記錄相對於 `/Volumes/photo/2012/EBC Trekking` 之原路徑、檔案位元組數與 EXIF 時間），即使 `tmp/` 被清空仍可一鍵循序補複製重現 `projects/ebc_trekking_2012.py`。
4. **2012 EBC 專案必收雙鏡頭與審核閘門**：
   - 目標規格為 **3.5～4.5 分鐘（`210s–270s`）、`16:9` 橫式、`bar_h=0`** 經典 EBC 主線紀錄片（`Lukla → Namche → Tengboche → Dingboche → Lobuche → Gorakshep / EBC / Kala Patthar` 往返）。
   - **必收兩張指定照片**（人物與牌面文字 100% 零裁切）：**(a) EBC 的黃色牌子**、**(b) Base Camp 的合照**。
   - **配樂排重與盲測**：背景音樂必須為跨全 repo **所有本機與遠端 git 分支** 100% 從未使用過的純器樂曲目，且經無提示音訊盲測確認零人聲、零浮水印。
   - **先出 Preview 審核**：V1 交付停在 `--edition short --preview --review` 預覽版與抽幀總覽報告，未經使用者核准前不執行耗時 4K 正式算圖。

---

## Objective

### 解決什麼問題與為何而做
ReelCraft 現有的靜態照片算圖管線（[reelcraft/cache.py](file:///Users/tedyeng/VSCodeProjects/reelcraft/reelcraft/cache.py) `_render_still_image_clip`）僅支援「`zoom=False` 完全靜止」或「單一線性放大 `base_s + 0.035 * prog`」，且缺乏人物安全邊界求解、雙層動態畫框與老式 `1080i` 隔行掃描自動去交錯（`bwdif`）。在過去照片占比高的專案中（如 `hokuriku_snow_2025.py`、`austria_czechia_2025.py`），創作者被迫撰寫一次性 `tmp/build_*_assets.py` 手工合成靜態畫框卡，導致成片出現連續「定格投影片感」，也難以在不裁到人的前提下讓橫式人物照自然呼吸。

2012 EBC 健行素材將此痛點推至極端：
- **靜態照片**：18 天（`09-26`～`10-13`）共 **3,849 張 JPEG**（另有 808 `.NEF`、1,352 `.RW2`、5 `.CR2`），4 台相機混拍造成 `3:2`（`4288×2848`）、`4:3`（`4608×3456` / `4000×3000`）與 `3:4` / `2:3` 直式比例並存，且 **`10-10`～`10-13` 最高海拔關鍵日 100% 為 `4:3` / `3:4`**。
- **動態影片**：僅 **12 支 `1080i 50fps .MTS`**（總長 `1,570.4s`，約 26.2 分鐘），前 9 天（`09-26`～`10-04`）完全零影片。

本規格旨在升級 ReelCraft 通用引擎，使之具備 **雙層人物零裁切自適應運鏡** 與 **老式隔行掃描自動去交錯** 能力，並以 **2012 EBC 健行紀錄片 Preview 版** 作為首發實證。

### 目標使用者與核心使用者故事（User Stories）
1. **人物零裁切多向緩動運鏡**：系統自動偵測照片中的所有人臉與人體邊界框，於可滿版裁切的橫式照片上執行 `push_in`、`pull_out`、`pan_lr`/`pan_rl`、`tilt_up`/`tilt_down` 或 `drift_diag` Smoothstep 運鏡，並保證全時間軸 0 幀裁切到任何人或手動標記的 `safe_boxes`。
2. **緊湊合照與直式人像生動化**：對於 `4:3` 頂天立地全身合照或 `3:4` / `2:3` 直式人像（無法滿版塞進 `16:9` 而不切到頭腳或山峰），引擎自動切換至 **Living Floating Card** 或 **Narrative Diptych**（原圖 `100%` 完整無裁切，搭配逆向緩動柔焦背景與懸浮微推進），免除手動寫 `tmp/build_*_assets.py` 預合成腳本。
3. **老式 `1080i .MTS` 無縫混剪**：偵測到 `field_order` 為隔行掃描時自動插入 `bwdif` 去交錯（並對 `.MTS` 採用兩段式混合定位避免首幀殘格），確保 4K / 720p 輸出無水平鋸齒梳狀紋。
4. **算圖前幾何防呆與全曲目配樂稽核（`--preflight`）**：**偵測快取命中後 2 秒內回報**（首次冷啟動批次 Apple Vision 偵測約 10～25 秒）每張 `person_safe` 靜態照的 Tier 1 / Tier 2 分流結果、驗證 `t = 0.0 / 0.5 / 1.0` 零裁切不變量、檢查 `bar_h` 遮幅是否壓到人物、標記哪些影片啟用了 `bwdif`，並同步檢視 `ed.bgm_tracks` **全部曲目**（含 `two_chapter` / 多軌第二首曲目之尾音與能量暴衝）。
5. **2012 EBC 18 天經典紀錄片預覽**：產出包含 **EBC 黃色牌子** 與 **Base Camp 合照**、搭配全專案 100% 未使用純器樂配樂、節奏具三檔呼吸感（快切步態 × 敘事畫框／雙拼 × 大景凝視）的 Preview 影片與審查報告。

---

## Tech Stack

- **OS / 硬體**：macOS（Apple Silicon，`h264_videotoolbox` / `hevc_videotoolbox`、`/usr/bin/swift` + Apple `Vision` 框架）
- **Python**：`>=3.11`（專案 `.venv/bin/python`）
- **核心依賴（零新增 pip 套件）**：
  - `numpy>=2.0.0`
  - `opencv-python-headless>=4.10.0`（浮點子像素 `cv2.warpAffine`、Linux CI OpenCV 人物／人臉備援偵測）
  - `pillow>=10.0.0`（EXIF 旋轉校正、柔焦背景、細邊框與投影合成）
  - dev: `ruff>=0.6.0`
- **多媒體工具**：Homebrew `ffmpeg 9.0+` / `ffprobe`（支援 `bwdif` 去交錯；無 `zscale` / `drawtext` / `-filter_complex_script`）
- **CI 環境**：GitHub Actions Ubuntu `ubuntu-latest` + `REELCRAFT_SOFTWARE_ENCODE=1`

---

## Commands

```bash
# 1. 查詢全新未使用配樂候選（需額外以 git for-each-ref 跨全部分支排重）
.venv/bin/python music_catalog.py --music-dir ~/Music/'Instrumental Music' \
  --query-mood poetic_calm --target-duration 240
.venv/bin/python music_catalog.py --music-dir ~/Music/audiojungle \
  --query-mood epic_cinematic --target-duration 240

# 2. 算圖前預檢（偵測快取命中後 2 秒內完成；含 Tier 1/Tier 2 分流、零裁切、bar_h、bwdif 與全部 bgm_tracks 體檢）
.venv/bin/python projects/ebc_trekking_2012.py --preflight

# 3. 產出 2012 EBC 輕量預覽版並送 Gemini Files API 連續影音審片（本階段最終交付停於此）
.venv/bin/python projects/ebc_trekking_2012.py --edition short --preview --review

# 4. 執行單元測試與 Lint（含既有回歸測試與 CI 等價軟體編碼檢查）
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest tests.test_photo_motion -v
.venv/bin/ruff check reelcraft projects tests
```

---

## Project Structure

```text
reelcraft/
├── __init__.py                             # [修改] 匯出 photo_motion 公開輔助函式與型別
├── models.py                               # [修改] clip(...) 新增向後相容選填參數（預設皆不影響既有專案）
├── cache.py                                # [修改] 帶 (path, mtime_ns, size) 記憶體快取之 probe_interlace_mode、.MTS 兩段式 seek + 自動 bwdif、先探測後計算之完整 build_clip_cache_key（含具體 motion / 保護框 / 偵測引擎識別 / diptych_mate 指紋）、_render_still_image_clip 分派 photo_motion
├── renderer.py                             # [修改] 啟動 ThreadPoolExecutor 前執行 prepare_edition_photo_clips() 集中批次人物偵測，並依序解析 motion="auto" 為相鄰不重複具體運鏡向量後再交由 worker 快取算圖
├── music.py                                # [修改] preflight_check_edition 串接批次前處理、person_safe 零裁切與 bar_h 檢查、bwdif 清單與 ed.bgm_tracks 全曲目（含雙樂章第二首）聲學體檢
└── photo_motion.py                         # [新增] EXIF 校正人體/人臉偵測（macOS Vision Swift 批次 helper + 信心度/微小雜點濾除 + OpenCV fallback + 鎖保護原子 os.replace JSON 快取）、Box 相對解剖學與純人臉留白擴張、Tier 1 凸集合視窗邊界插值求解器、Tier 2 懸浮畫框/敘事雙拼子像素算圖器、prepare_edition_photo_clips()

projects/
├── ebc_trekking_2012.py                    # [新增] 2012 EBC 18 天經典主線 3.5~4.5m 16:9 紀錄片主題檔（含必收黃色牌子與 Base Camp 合照，缺少 tmp 精選照時支援清單補複製）
└── ebc_trekking_2012_photos.json           # [新增] 精選照片相對於 /Volumes/photo/2012/EBC Trekking 之原始路徑清單，支援 tmp 清空後一鍵循序補複製重現

tests/
└── test_photo_motion.py                    # [新增] 離線單元測試：視窗邊界線性插值不變量（對比縮放率插值迴歸）、Box 相對/純人臉留白、微小雜點濾除、原子快取與引擎區隔、renderer 集中前處理、probe_interlace_mode 記憶體快取、.MTS 兩段式 seek、bwdif 濾鏡注入、多軌 preflight 稽核

docs/
├── ideas/photo-first-documentary.idea.md   # 前置構想文件
├── specs/photo-first-documentary.spec.md   # 本規格文件（Rev 2）
└── plans/photo-first-documentary.plan.md   # 實作計畫與任務拆解（Rev 2）
```

---

## Architecture & Data Contracts

### 1. `clip(...)` 向後相容參數、集中前處理與完整快取鍵契約
以下新參數全數選填且具安全預設值；當均為預設值且影片為漸進式（`need_deinterlace=False`）時，`build_clip_cache_key` **不寫入任何新欄位**，確保既有 45+ 部專案快取雜湊零變動：

| 參數 | 型別 | 預設值 | 說明 |
|---|---|---|---|
| `motion` | `Optional[str]` | `None` | `None`（保留舊行為）、`"auto"`、`"push_in"`、`"pull_out"`、`"pan_lr"`、`"pan_rl"`、`"tilt_up"`、`"tilt_down"`、`"drift_diag"`、`"floating_card"` |
| `motion_ease` | `str` | `"smoothstep"` | 緩動曲線：`"smoothstep"`（$3p^2 - 2p^3$）或 `"linear"` |
| `motion_amount` | `Optional[float]` | `None` | 運鏡幅度倍率（預設依類型與安全走廊餘裕夾限，Tier 1 縮放 `3.5%～6.0%`，Tier 2 懸浮卡 `1.6%～2.0%`） |
| `person_safe` | `bool` | `False` | 啟用自動人物／人臉保護與 Tier 1 → Tier 2 安全分流 |
| `safe_boxes` | `Optional[List[Tuple[float, float, float, float]]]` | `None` | 歸一化保護框清單 `(x0, y0, x1, y1)`（值域 `[0, 1]`，相對 EXIF 校正後原圖），與自動偵測框取聯集；用於鎖定遠距剪影或**關鍵地標牌面**（如 EBC 黃色牌子） |
| `diptych_mate` | `Optional[str]` | `None` | 第二張照片路徑；指定後自動啟用 Tier 2 **敘事雙拼懸浮卡**（兩張原圖均 `100%` 零裁切並帶微差速進場） |
| `card_theme` | `Optional[str]` | `None` | Tier 2 畫框背景色盤預設（如 `"alpine_slate"` 喜馬拉雅冷岩、`"warm_slate"` 暖棕石板、`"snow_mist"` 雪霧），`None` 時自動採用 `"alpine_slate"` |
| `deinterlace` | `str` | `"auto"` | `"auto"`（`ffprobe` 偵測隔行掃描自動加 `bwdif`）、`"always"`、`"never"` |

- **集中前處理（`renderer.py` 與 `music.py` 呼叫 `prepare_edition_photo_clips`）**：
  - 啟動 `ThreadPoolExecutor` **之前**，集中解析 `src_path` 與相對路徑 `diptych_mate`（相對於 `source_dir`），蒐集全部 `person_safe=True` 的靜態照片執行**單次批次** `detect_person_boxes_batch()`。
  - 接著依時間軸順序（`clip_index = 1..N`）將所有 `motion="auto"` 解析為具體運鏡向量，確保**相鄰兩鏡不重複相同方向**，並把解析後的內部中繼欄位（`_resolved_motion`、`_resolved_safe_union`、`_vision_engine`、`_resolved_tier`、`_resolved_diptych_mate`）寫入淺拷貝之 clip dict（**不原地突變** `ed.clips`），再傳入 worker 呼叫 `get_cached_clip()`。（若單元測試直接獨立呼叫 `get_cached_clip()`，則保留單鏡惰性解析備援。）
- **完整 `photo_motion` 快取鍵（`build_clip_cache_key`）**：
  - 啟用 `photo_motion`（`motion`、`person_safe` 或 `diptych_mate` 非預設）時，`key_dict["pm"]` **必須完整納入**：
    1. 解析後的具體 `motion`（絕不寫入未解析之 `"auto"`）
    2. `motion_ease` 與實際 `motion_amount`
    3. `person_safe`、顯式 `safe_boxes`（4 位小數元組清單）
    4. 實際生效的合併保護框 `_resolved_safe_union`（4 位小數元組）
    5. 偵測引擎識別 `_vision_engine`（`"apple_vision"` / `"opencv_fallback"` / `"manual_only"`，防止 macOS Apple Vision 與 Linux OpenCV 共用錯誤快取）
    6. `card_theme`
    7. 若有 `diptych_mate`，納入其解析後路徑與 `(file_size, mtime_ns)` 指紋

### 2. Tier 1：滿版安全走廊凸集合數學模型（`reelcraft/photo_motion.py`）
1. **Box 相對解剖學留白與純人臉擴大留白（合成 $B_{\text{safe}}$）**：
   - 所有留白比例均**相對於各偵測框自身寬高 `(bw, bh)`**（非整張圖寬高）：
     - **完整人體框（或已與人臉配對之人體框）**：頂 `+10% * bh`（保護毛帽／頭頂空間）、底 `+5% * bh`、左／右各 `+6% * bw`。
     - **純人臉框（無對應重疊人體框，例如坐姿、半身被牌面／地形遮擋）**：套用較大肩頸／頭頂保護留白——頂 `+25% * fh`、底 `+35% * fh`、左／右各 `+18% * fw`，避免切到肩頸與頭頂。
     - **手動 `safe_boxes`**：依作者指定歸一化座標（不做過度外擴，僅夾限至 `[0.0, 1.0]`）直接加入聯集。
   - 所有有效留白框夾限至 `[0.0, 1.0]` 後取最小外接矩形聯集 $B_{\text{safe}} = (x_0, y_0, x_1, y_1)$（像素座標相對 EXIF 校正後 `(src_w, src_h)`）。
2. **可行性判定（Tier 1 vs. Tier 2）**：
   - 令目標比例 $r = W_{\text{target}} / H_{\text{target}}$（`16:9` 約 `1.7778`），原圖最大滿版視窗尺寸為：
     $$w_{\max} = \min(W_{\text{src}}, H_{\text{src}} \cdot r), \quad h_{\max} = \min(H_{\text{src}}, W_{\text{src}} / r)$$
   - 若指定 `diptych_mate`、或 `motion == "floating_card"`、或 $B_{\text{safe}}$ 寬度 $> 0.94 \cdot w_{\max}$、或高度 $> 0.92 \cdot h_{\max}$、或原圖為直式人像（$W_{\text{src}} < H_{\text{src}}$ 且 `person_safe=True`）→ **自動分流至 Tier 2 懸浮畫框／雙拼**。
   - 否則進入 Tier 1，求解起點與終點視窗 $W_0, W_1 \subseteq [0, W_{\text{src}}] \times [0, H_{\text{src}}]$，兩者皆滿足長寬比 $r$ 且完全包含 $B_{\text{safe}}$。
3. **視窗邊界線性插值不變量（嚴禁直接插值縮放倍率 $s$）**：
   - 對任意進度 $p \in [0, 1]$，令 $\tau = \text{ease}(p) \in [0, 1]$。線性插值**必須直接套用於原圖像素空間的視窗邊界** $W_0 = (x_{0,a}, y_{0,a}, x_{1,a}, y_{1,a})$ 與 $W_1 = (x_{0,b}, y_{0,b}, x_{1,b}, y_{1,b})$（等價於對中心 $(c_x, c_y)$ 與視窗寬高 $(w, h)$ 做線性插值）：
     $$W(\tau) = (1 - \tau)\,W_0 + \tau\,W_1 = \big(x_0(\tau),\, y_0(\tau),\, x_1(\tau),\, y_1(\tau)\big)$$
   - 每一幀的仿射變換縮放率再由插值後的視窗寬高**反推**：
     $$s(\tau) = \frac{W_{\text{target}}}{x_1(\tau) - x_0(\tau)} = \frac{H_{\text{target}}}{y_1(\tau) - y_0(\tau)}$$
   - **禁止**對縮放倍率 $s$ 做線性插值 $s(\tau) = (1-\tau)s_0 + \tau s_1$，因為 $w(\tau) = W_{\text{target}} / s(\tau)$ 呈雙曲線非線性變化，在貼邊人物處會破壞凸集合 $B_{\text{safe}} \subseteq W(\tau)$ 零裁切不變量。
4. **`motion="auto"` 確定性排程規則**：
   - 由 `prepare_edition_photo_clips()` 循序處理：若為 `4:3` 橫照且上下安全餘裕充足，優先穿插 `tilt_up` / `tilt_down`（善用原本會被裁掉的 25% 垂直畫幅揭示雪峰高度）；若左右餘裕充足則穿插 `pan_lr` / `pan_rl`；其餘在 `push_in`、`pull_out`、`drift_diag` 間輪替並避開前一鏡已用向量。

### 3. Tier 2：雙層懸浮畫框與敘事雙拼（Living Floating Card & Diptych）
- **解析度無關設計**：所有邊框厚度、投影半徑、間距均以 `target_w / 3840.0` 等比縮放，確保 `720p` Preview 與 `4K` 正式版構圖 100% 一致。
- **動態分離結構（零死板定格）**：
  - **底層背景（Background Layer）**：以原圖（雙拼取主圖）`ImageOps.fit` 鋪滿目標畫布、高斯模糊與冷岩壓暗調色，做極緩慢 `1.00 → 1.04` 縮放或水平微漂移（與前景反向）。
  - **前景相紙層（Foreground Layer）**：以 `ImageOps.contain` 完整嵌入原圖（0 像素裁切）搭配 `4px`（@4K）柔白細邊與柔和投影，做 `1.000 → 1.018` Smoothstep 懸浮微推進（雙拼模式帶極微差速進場），並維持全部邊界嚴格留在畫布安全區內不觸邊裁切。

### 4. 人體／人臉偵測雙引擎、雜訊過濾與原子快取契約
- **主引擎（macOS）**：批次呼叫一次極輕量 `/usr/bin/swift` 腳本，透過 Apple `Vision` 框架執行 `VNDetectHumanRectanglesRequest`（`upperBodyOnly = false`）與 `VNDetectFaceRectanglesRequest`，輸出歸一化左上角原點 `(x0, y0, x1, y1)` 與 `confidence`。
- **信心度門檻與遠景微小雜點濾除**：
  - Apple Vision 偵測結果先過濾低信心框（`confidence < 0.45`）。
  - 濾除遠景微小雜點：凡**寬與高同時小於畫面 `2%`**（`bw < 0.02 and bh < 0.02`）之極小偵測框，不自動納入聯集 $B_{\text{safe}}$，避免壯闊雪山大景因背景微小路人而被誤逼至 Tier 2；若遠距剪影確為欲保護主體，一律由 `safe_boxes` 顯式鎖定。
- **備援引擎（Linux CI / 無 `swift`）**：純 `opencv-python-headless` 之 `cv2.CascadeClassifier`（正面／側面人臉）＋ `cv2.HOGDescriptor` 行人偵測，確保 CI 零額外依賴全綠。
- **併發安全與原子寫入快取**：偵測結果依 `(abs_path, size, mtime_ns, engine)` 寫入 `tmp/person_boxes_cache.json`。讀寫一律以行程內 `threading.Lock` 搭配 POSIX 檔案鎖（`fcntl.flock` 於 `tmp/person_boxes_cache.lock`）保護，先寫入同目錄暫存檔並 `flush() + os.fsync()`，再透過 **`os.replace()` 原子替換**，杜絕併發損毀 JSON。

### 5. 老式 `1080i` `.MTS` 自動去交錯、快取時序與兩段式 Seek 防護（`reelcraft/cache.py`）
- **先解析與探測、後算快取鍵**：在 `get_cached_clip()` 中先解析 `src_path`（以及相對路徑 `diptych_mate`），若為影片則**在呼叫 `build_clip_cache_key()` 之前**透過帶 `(resolved_path, mtime_ns, size)` **記憶體快取**之 `probe_interlace_mode(src_path)` 判定是否實際啟用 `bwdif`（避免快取命中時重複啟動 `ffprobe`）。
- **濾鏡注入與條件鍵**：當 `deinterlace == "always"`，或 `deinterlace == "auto"` 且 `field_order in {"tt", "bb", "tb", "bt"}` 時，於 `build_clip_vf` 最前端（HDR/LUT/scale 之前）插入：
  ```text
  bwdif=mode=send_field:parity=auto:deint=all
  ```
  僅在實際啟用 `bwdif` 時，才於快取鍵附加 `"deint": True`；漸進式（`progressive` / `unknown`）素材維持原濾鏡鏈與雜湊 100% 不變。
- **MPEG-TS (`.MTS`) 兩段式混合定位防首幀殘格**：針對 `.mts`/`.m2ts`（或啟用 `bwdif` 且 `start > 0` 之素材），為避免快轉 `-ss <start> -i file.MTS` 搭配 `bwdif=mode=send_field` 在非 IDR 邊界造成首 1～2 幀解碼殘格，預設採用兩段式定位：`pre_ss = max(0.0, start - 0.5)`、`post_ss = start - pre_ss`（即 `-ss {pre_ss:.3f} -i {src} -ss {post_ss:.3f} -t {src_dur:.3f}`），先暖機解碼參考場再精準切入。

### 6. 2012 EBC 健行首發專案策展、可重現清單與多曲目 Preflight 契約
- **EXIF 精準還原時序**：一律解析 JPEG EXIF SubIFD `0x8769` 的 `DateTimeOriginal`（tag `36867`）而非頂層 `DateTime`（tag `306`，會誤讀返國後轉檔時間），並依相機機身序號／型號校準台灣（`UTC+8`）與尼泊爾（`UTC+5:45`）時鐘偏移。
- **精選照片可重現清單（`projects/ebc_trekking_2012_photos.json`）**：記錄每張精選檔名對應之 `/Volumes/photo/2012/EBC Trekking` 相對路徑、檔案大小、EXIF 時間與相機型號；`projects/ebc_trekking_2012.py` 支援在 `tmp/selected_photos_ebc_trekking_2012/` 缺失或被清空時，依清單循序補複製重現（不寫入 `/Volumes/...`）。
- **必收兩張指定照片驗證**：挑片與聯絡表目視確認階段，必須精準鎖定並以 `safe_boxes`（或 Tier 2 懸浮卡）完整保護：
  1. **EBC 的黃色牌子**（牌面文字與周圍人物零裁切）
  2. **Base Camp 的合照**（全員頭頂、腳步與招牌／雪山背景零裁切）
- **多曲目 `ed.bgm_tracks` Preflight 體檢**：`reelcraft/music.py` 的 `preflight_check_edition()` 遍歷 `ed.bgm_tracks` **全部曲目**（回傳 `bgm_profiles` 並保留 `bgm_profile` 向後相容欄位），逐首檢查曲風衝突，並針對收尾曲（單曲為第 1 首、`two_chapter` / 多軌為最後 1 首）檢查 `natural_end_sec` 與 `second_half_surge_db` 暴衝風險。

---

## Code Style

沿用專案既有風格（完整型別標註、繁體中文訊息、`ruff` 規則 `E,F,W`、行寬 140、純函式便於離線單元測試）：

```python
from dataclasses import dataclass
from typing import Tuple

Window = Tuple[float, float, float, float]  # (x0, y0, x1, y1) in source pixel space


@dataclass(frozen=True)
class SafeBox:
    """歸一化保護框 (0..1)，原點位於 EXIF 校正後圖片左上角。"""

    x0: float
    y0: float
    x1: float
    y1: float

    def clamped(self) -> "SafeBox":
        return SafeBox(
            max(0.0, min(1.0, self.x0)),
            max(0.0, min(1.0, self.y0)),
            max(0.0, min(1.0, self.x1)),
            max(0.0, min(1.0, self.y1)),
        )


def smoothstep(p: float) -> float:
    """標準三次 Hermite 緩動曲線，消除 Ken Burns 起停頓挫感。"""
    t = max(0.0, min(1.0, float(p)))
    return t * t * (3.0 - 2.0 * t)


def interpolate_window_bounds(w0: Window, w1: Window, tau: float) -> Window:
    """直接對像素視窗邊界做線性插值（禁止插值縮放率 s），維持凸集合零裁切不變量。"""
    t = max(0.0, min(1.0, float(tau)))
    return (
        w0[0] + (w1[0] - w0[0]) * t,
        w0[1] + (w1[1] - w0[1]) * t,
        w0[2] + (w1[2] - w0[2]) * t,
        w0[3] + (w1[3] - w0[3]) * t,
    )
```

---

## Testing Strategy

- **測試框架**：Python 內建 `unittest`（`tests/test_photo_motion.py`），**100% 離線執行**，兼容 Ubuntu CI `REELCRAFT_SOFTWARE_ENCODE=1`。
- **必測項目（`tests/test_photo_motion.py`）**：
  1. **Tier 1 視窗邊界線性插值不變量**：對多種 `3:2` 與 `4:3` 尺寸與貼邊 `SafeBox`，驗證所有 `motion` 模式經 `interpolate_window_bounds` 在 `p ∈ {0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0}` 皆完整包覆 `B_safe`（含對比測試證明「線性插值縮放率 $s$」會在邊界案例違反不變量）。
  2. **Box 相對留白、純人臉擴大留白與遠景雜點濾除**：驗證人體框套用 `+10%/+5%/+6%`（相對自身寬高）、純人臉無重疊人體框套用 `+25%/+35%/+18%`、`confidence < 0.45` 與 `bw < 0.02 and bh < 0.02` 微小雜點被濾除。
  3. **Smoothstep 端點與單調性**：`smoothstep(0) == 0`、`smoothstep(0.5) == 0.5`、`smoothstep(1) == 1` 且嚴格單調遞增。
  4. **Tier 1 → Tier 2 自動分流**：`4:3` 人物高度 $> 92\% \cdot h_{\max}$、直式 `3:4` 人像與指定 `diptych_mate` 皆路由至 Tier 2，首尾幀平均像素差 `> 0` 且四邊 0 裁切。
  5. **原子快取與 `renderer.py` 集中前處理**：測試 `person_boxes_cache.json` 經鎖與 `os.replace()` 原子寫入不損毀；測試 `prepare_edition_photo_clips()` 單次批次偵測並依序解析 `motion="auto"` 為相鄰不重複具體向量（不原地修改 `ed.clips`）。
  6. **完整快取鍵向下相容與引擎區隔**：未傳新參數且漸進式時雜湊 100% 一致；啟用 `photo_motion` 時雜湊隨具體 `motion`、合併保護框、`_vision_engine`、`diptych_mate` 指紋而變動。
  7. **`probe_interlace_mode` 記憶體快取、`.MTS` 兩段式 seek 與 `bwdif`**：合成 `tff` 隔行影片與 `progressive` 影片，驗證重複呼叫命中記憶體快取（`ffprobe` 僅執行一次）、`.MTS` / `bwdif` 產生 `pre_ss`/`post_ss` 兩段式 `-ss` 命令，且僅在隔行或 `deinterlace="always"` 時注入 `bwdif=mode=send_field:parity=auto:deint=all`。
  8. **`--preflight` 全曲目與零裁切稽核**：驗證 `person_safe` 分流統計、`bar_h` 壓迫保護框警告、`safe_boxes` 超界攔截，以及 `two_chapter` 雙曲目第二首能量暴衝／尾音檢查。
- **回歸檢查**：既有 `tests/test_render_engine.py`、`tests/test_music_and_critic.py`、`tests/test_youtube_publish.py` 等全套 `unittest` 與 `ruff check reelcraft projects tests` 零錯誤。

---

## Boundaries

- **Always do（一律遵守）**：
  - 提交前執行完整 `unittest` 與 `ruff check reelcraft projects tests`。
  - 所有含人物靜態照片與必收地標牌面一律開啟 `person_safe=True`（必要時附加 `safe_boxes`），並在 Preview 產出後逐鏡抽取 `IN / MID / OUT` 總覽圖肉眼複核 100% 零裁切。
  - 配樂使用前必經全 repo 全分支排重與無提示音訊盲測。
  - 精選原始照片一律循序複製至 `tmp/selected_photos_ebc_trekking_2012/` 並寫入可重現清單 `projects/ebc_trekking_2012_photos.json`；`/Volumes/...` 全程唯讀。
  - 先輸出 `--preview --review` 預覽版並等待使用者審核確認後，才執行 4K 正式算圖。
- **Ask first（先詢問再做）**：
  - 新增任何第三方 pip 依賴。
  - 在使用者審核核准 Preview 之前啟動耗時 `4K 60fps` 正式算圖。
  - 修改 `.github/workflows/ci.yml`。
  - 變更任何既有專案的預設 `clip(...)` 行為。
- **Never do（絕對禁止）**：
  - 寫入、重新命名或刪除 `/Volumes/photo/2012/EBC Trekking` 或 `/Volumes/video/Life/2012/EBC Trekking` 內任何檔案。
  - 裁切任何人物或必收的 **EBC 黃色牌子**／**Base Camp 合照** 主體。
  - 在無實測 Garmin `.gpx` 時偽造衛星軌跡動畫。
  - 刪除、跳過或削弱既有單元測試。

---

## Success Criteria

本規格於以下可驗證條件全數達成時視為完成：

- [ ] 既有 `clip(...)` 不帶新參數且影片漸進式時，快取鍵與濾鏡鏈 100% 不變，全套既有 `unittest` 與 `ruff check` 全數通過。
- [ ] `tests/test_photo_motion.py` 全數通過（包含 `REELCRAFT_SOFTWARE_ENCODE=1` 模擬 CI 環境），涵蓋視窗邊界線性插值零裁切、純人臉擴大留白、微小雜點濾除、原子快取、`renderer.py` 批次前處理、`probe_interlace_mode` 快取、兩段式 `.MTS` seek 與多曲目 preflight。
- [ ] Tier 2 `Living Floating Card` 與 `Narrative Diptych` 在 `4:3` 頂天立地合照與 `3:4` 直式人像上保留原圖 100% 內容（0 像素裁切）且首尾幀具備平滑微動態（非定格圖）。
- [ ] `reelcraft/cache.py` 能自動偵測 2012 `1080i 50fps .MTS` 並前置 `bwdif=mode=send_field:parity=auto:deint=all` 與兩段式 seek，首 1～2 幀無解碼殘格、無橫向梳狀紋且音畫同步。
- [ ] `projects/ebc_trekking_2012_photos.json` 完整記錄精選照片原路徑，支援 `tmp/` 清空後循序補複製重現。
- [ ] `projects/ebc_trekking_2012.py --preflight` 通過（快取命中 `< 2s`），回報 Tier 1 / Tier 2 分流、零裁切稽核、`bwdif` 清單與全部 `bgm_tracks` 聲學指標。
- [ ] `projects/ebc_trekking_2012.py --edition short --preview --review` 成功產出 3.5～4.5 分鐘 `16:9`（`bar_h=0`）預覽片與 `tmp/review_*.md` 審片報告：
  - 配樂確認為全 repo 跨全部分支 100% 未使用純器樂曲目並附盲測結果。
  - 成片明確包含且完整呈現 **(1) EBC 的黃色牌子** 與 **(2) Base Camp 的合照**，經 `IN / MID / OUT` 抽幀總覽圖核實零裁切。
  - 全片人物照片無任何誤裁切。
- [ ] 停留在 Preview 審核階段，待使用者回饋後再進行微調或 4K 正式算圖。

---

## Out of Scope (Deferred — V2 Backlog)

- **AI 摳圖 2.5D 圖層分離視差動畫** — 避免上千張 2012 老照片自動去背邊緣破綻與管線肥大。
- **人工飄雪／雲霧／漏光粒子特效** — 保持純粹紀實攝影風格，避免廉價電子相簿感。
- **無實測軌跡下的模擬 GPX 地圖動畫** — 2012 年無 Garmin `.gpx` 紀錄，僅以海拔章節小標建立爬升感。
- **2012 EBC `9:16` 直式 Reels 改編版** — 待 `16:9` 紀錄片 Preview 核准定案後再評估是否於 V2 推出。
- **正式 `4K 60fps` 算圖與 YouTube 發布** — 須待使用者審核核准 Preview 版後執行。

---

## Open Questions

目前無未決問題。配樂自由選曲授權、必收雙鏡頭與 Gemini Review 7 項架構與邊界補強皆已全數併入本 Rev 2 規格。
