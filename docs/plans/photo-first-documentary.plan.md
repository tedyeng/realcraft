# Implementation Plan: Photo-First Documentary Engine & 2012 EBC Inaugural Film (V1, Rev 2)

- **Source Spec:** [docs/specs/photo-first-documentary.spec.md](../specs/photo-first-documentary.spec.md)
- **Source Idea:** [docs/ideas/photo-first-documentary.idea.md](../ideas/photo-first-documentary.idea.md)
- **Branch:** `feat/ebc-trekking-2012`
- **Status:** Planned (Updated with Gemini Review — Awaiting Implementation Approval)

---

## Overview

本計畫將已核准的 [photo-first-documentary.spec.md](../specs/photo-first-documentary.spec.md)（Rev 2）拆解為 **3 個階段、共 8 個可獨立驗證的 S/M 規模垂直切片任務**（每個任務僅觸及 `1～5` 個檔案，無 L/XL 巨型任務）。整體設計維持零新增第三方 pip 套件依賴、100% 向下相容既有 45+ 部專案與 Ubuntu CI（`REELCRAFT_SOFTWARE_ENCODE=1`），並以 **2012 EBC 18 天經典主線紀錄片 Preview 審核閘門**（`--edition short --preview --review` ＋ 全鏡 `IN / MID / OUT` 抽幀與 `.MTS` 首幀解碼複核，明確核實必收「**EBC 黃色牌子**」與「**Base Camp 合照**」零裁切）作為 V1 終點；在獲得使用者核准前不啟動耗時 4K 正式算圖。

---

## Architecture Decisions

1. **AD-1：視窗邊界凸集合線性插值與 Box 相對留白（`reelcraft/photo_motion.py`）**
   將滿版運鏡抽象為滿足目標比例 $r = W_{\text{target}} / H_{\text{target}}$ 的像素空間視窗邊界 $W_0 = (x_{0,a}, y_{0,a}, x_{1,a}, y_{1,a})$ 與 $W_1 = (x_{0,b}, y_{0,b}, x_{1,b}, y_{1,b})$，兩者皆完整包覆保護聯集框 $B_{\text{safe}}$。**線性插值必須直接套用於視窗邊界 $W(\tau) = (1-\tau)W_0 + \tau W_1$（$\tau = \text{ease}(p)$），再反推 $s(\tau) = W_{\text{target}} / (x_1(\tau) - x_0(\tau))$**；嚴禁直接對縮放倍率 $s$ 線性插值，避免貼邊人物因雙曲線非線性收縮而被誤裁。解剖學留白**相對於各偵測框自身寬高**計算（人體框頂 `+10%`/底 `+5%`/左右 `+6%`；純人臉無重疊人體框擴大至頂 `+25%`/底 `+35%`/左右 `+18%`），並過濾 Apple Vision 低信心框（`< 0.45`）與遠景微小雜點（寬高皆 `< 2%`）。
2. **AD-2：Tier 1 → Tier 2 雙層懸浮畫框／敘事雙拼自動分流**
   凡指定 `diptych_mate`、`motion == "floating_card"`、`person_safe=True` 之直式人像（$W_{\text{src}} < H_{\text{src}}$），或 $B_{\text{safe}}$ 寬度 $> 0.94 \cdot w_{\max}$／高度 $> 0.92 \cdot h_{\max}$（常見於 `4:3` 頂天立地合照與攻頂合影），自動切換至解析度無關（基準比例 `target_w / 3840.0`）的雙層動態合成：底層柔焦暗岩背景反向微幅漂移（`1.00 → 1.04`），上層以 `ImageOps.contain` 完整嵌入原圖（0 像素裁切）搭配細邊框與投影做 `1.000 → 1.018` Smoothstep 懸浮微推進。
3. **AD-3：`renderer.py` 集中前處理批次偵測 ＋ 原子鎖保護快取 ＋ 純 OpenCV CI 備援**
   在 `renderer.render_edition()` 啟動 `ThreadPoolExecutor` **之前**（以及 `music.preflight_check_edition()` 中），統一呼叫 `prepare_edition_photo_clips()`：執行單次批次 `/usr/bin/swift` Apple `Vision` 偵測（Linux CI 自動退回 OpenCV Haar/HOG），再依序將所有 `motion="auto"` 解析為相鄰不重複的具體運鏡向量（寫入淺拷貝 dict，不原地修改 `ed.clips`）。`tmp/person_boxes_cache.json` 一律以 `threading.Lock` + `fcntl.flock` 鎖定、暫存檔 `flush() + os.fsync()` 與 `os.replace()` 原子寫入。
4. **AD-4：先探測後算鍵、`probe_interlace_mode` 記憶體快取、完整 `"pm"` 雜湊與 `.MTS` 兩段式 Seek**
   在 `get_cached_clip()` 中先解析 `src_path`（含相對路徑 `diptych_mate`），再透過帶 `(resolved_path, mtime_ns, size)` 記憶體快取的 `probe_interlace_mode()` 判定是否啟用 `bwdif`（僅實際啟用時於快取鍵附加 `"deint": True`，避免快取命中時重複呼叫 `ffprobe`）。啟用 `photo_motion` 時，`key_dict["pm"]` 完整納入解析後具體 `motion`、`motion_ease`、`motion_amount`、顯式 `safe_boxes`、合併保護框 `_resolved_safe_union`、偵測引擎識別 `_vision_engine`、`card_theme` 與 `diptych_mate` `(size, mtime_ns)` 指紋。MPEG-TS (`.MTS`/`.m2ts`) 或啟用 `bwdif` 且 `start > 0` 之影片採用 `pre_ss = max(0.0, start - 0.5)` / `post_ss = start - pre_ss` 兩段式定位，防止非 IDR 首幀解碼殘格。
5. **AD-5：SMB 安全循序本機落地、EXIF SubIFD `0x8769` 校準與可重現清單**
   單線程輕量讀取 JPEG EXIF SubIFD `0x8769` 的 `DateTimeOriginal`（tag `36867`，忽略頂層 tag `306`），校準 4 台相機台灣（`UTC+8`）與尼泊爾（`UTC+5:45`）時差；精選照片循序複製至 `tmp/selected_photos_ebc_trekking_2012/`（`/Volumes/...` 全程唯讀），並將對應原路徑持久化至 **`projects/ebc_trekking_2012_photos.json`**，確保 `tmp/` 清空後仍可一鍵循序補複製重現專案。

---

## Dependency Graph & Parallelization

```text
Phase 1 (核心引擎、整合與離線測試)
Task 1: photo_motion.py 視窗邊界插值求解器 + 留白/雜點濾除 + test_photo_motion.py
   │
   ▼
Task 2: photo_motion.py 雙引擎批次偵測/原子快取 + prepare_edition_photo_clips + Tier 1/2 算圖
   │
   ▼
Task 3: models.py + cache.py (探測快取/兩段式 bwdif/完整鍵) + renderer.py (pre-pass) + __init__.py
   │
   ▼
Task 4: music.py (preflight 零裁切 / bar_h / bwdif / 全 bgm_tracks 聲學體檢)
   │
   ▼
[Checkpoint 1: Foundation & Engine Verified]
   │
   ├──────────────────────────┐
   ▼                          ▼
Phase 2 (素材策展與配樂盲測 — 可平行)
Task 5: 18 天照片 EXIF 掃描   Task 6: 12 支 .MTS 檢視（含首幀檢查）
        必收雙照鎖定與清單化            + 全分支排重配樂盲測
   │                          │
   └────────────┬─────────────┘
                ▼
[Checkpoint 2: Curated Assets & Fresh BGM Locked]
                │
                ▼
Phase 3 (EBC 主題編排與 Preview 審核閉環)
Task 7: projects/ebc_trekking_2012.py + 清單補複製 + --preflight 通過
                │
                ▼
Task 8: --edition short --preview --review + 全鏡 IN/MID/OUT 與 .MTS 首幀複核
                │
                ▼
[Checkpoint 3: Complete — V1 Preview Review Gate]
```

- **可平行執行（Safe to Parallelize）**：
  - `Task 5`（18 天照片 EXIF 掃描、必收雙照定位、清單化）與 `Task 6`（12 支 `.MTS` 動態檢視與全分支未使用配樂盲測）檔案與 I/O 互不相依，可平行執行（在契約定案後亦可與 Phase 1 同步進行）。
- **必須依序執行（Sequential）**：
  - `Task 1 → Task 2 → Task 3 → Task 4 → Checkpoint 1`。
  - `{Checkpoint 1, Checkpoint 2} → Task 7 → Task 8 → Checkpoint 3`。

---

## Task List Summary

### Phase 1: Core Engine, Integration & Offline Tests
- [ ] **Task 1:** 實作 `SafeBox`、Box 相對／純人臉留白、微小雜點濾除與視窗邊界線性插值求解器（`reelcraft/photo_motion.py`）
- [ ] **Task 2:** 實作雙引擎批次偵測、鎖保護原子快取、`prepare_edition_photo_clips()` 與 Tier 1 / Tier 2 子像素算圖器
- [ ] **Task 3:** 整合 `models.py`、`renderer.py`（pre-worker pre-pass）、`cache.py`（探測快取 / `.MTS` 兩段式 `bwdif` / 完整 `"pm"` 快取鍵）與 `__init__.py`
- [ ] **Task 4:** 擴充 `music.py` `preflight_check_edition()`（`person_safe` 零裁切、`bar_h`、`bwdif` 與 `ed.bgm_tracks` 全曲目體檢）

### Checkpoint 1: Foundation & Engine Verified
- [ ] 全套 `unittest` 通過（含 `REELCRAFT_SOFTWARE_ENCODE=1` 模擬 Ubuntu CI）
- [ ] `ruff check reelcraft projects tests` 零錯誤

### Phase 2: 2012 EBC Asset Curation & Fresh BGM Selection
- [ ] **Task 5:** 循序掃描 18 天照片 EXIF `DateTimeOriginal`、鎖定必收「EBC 黃色牌子」與「Base Camp 合照」、產出可重現清單 `projects/ebc_trekking_2012_photos.json` 與 bbox Debug 聯絡表
- [ ] **Task 6:** 檢視 12 支 `1080i .MTS` 影片可用區間（抽檢兩段式 seek + `bwdif` 首 1～2 幀），並完成跨全分支 100% 未使用配樂盲測

### Checkpoint 2: Curated Assets & Fresh BGM Locked
- [ ] 必收「EBC 黃色牌子」與「Base Camp 合照」皆經 `read_file` 肉眼確認清晰與保護框完整
- [ ] `projects/ebc_trekking_2012_photos.json` 記錄完整原路徑且無漏檔
- [ ] 選定 100% 未使用純器樂配樂並留存盲測報告（零人聲、零浮水印、自然尾音）
- [ ] `/Volumes/photo` 與 `/Volumes/video` 維持 100% 未寫入狀態

### Phase 3: EBC Documentary Assembly & Preview Review Gate
- [ ] **Task 7:** 建立 `projects/ebc_trekking_2012.py`（3.5～4.5 分鐘 `16:9` `bar_h=0`，含缺檔自動循序補複製）並通過 `--preflight`
- [ ] **Task 8:** 執行 `--edition short --preview --review` 並完成全鏡 `IN / MID / OUT`、`.MTS` 首幀解碼與尾音曲線複核微調

### Checkpoint 3: Complete (V1 Preview Review Gate)
- [ ] 全數滿足 Spec Success Criteria；Preview 成片與審查報告備妥交付使用者審核
- [ ] 正式 `4K 60fps` 算圖維持暫緩，待使用者核准後再啟動

---

## Detailed Tasks

## Task 1: 實作 `SafeBox`、Box 相對／純人臉留白、微小雜點濾除與視窗邊界線性插值求解器

**Description:** 建立 `reelcraft/photo_motion.py` 核心幾何純函式層：定義 `SafeBox`、`DetectionBox`、`MotionPlan`、`smoothstep(p)` 與 `linear(p)`；實作**相對於各偵測框自身寬高**的解剖學留白擴張（人體框頂 `+10%`/底 `+5%`/左右 `+6%`；**無重疊人體框之純人臉框**套用頂 `+25%`/底 `+35%`/左右 `+18%`）、信心度門檻（`< 0.45`）與遠景微小雜點濾除（寬與高皆 `< 2%`）；實作 Tier 1 vs. Tier 2 幾何可行性判定；實作 7 種運鏡向量與避重確定性 `"auto"` 排程器（`4:3` 優先善用垂直餘裕指派 `tilt_up`/`tilt_down`）；實作 **`interpolate_window_bounds(w0, w1, tau)` 直接對像素視窗邊界做線性插值再反推 `s(tau)`**（嚴禁直接插值縮放倍率 $s$）。同步建立 `tests/test_photo_motion.py`。

**Acceptance criteria:**
- [ ] 對 `3:2` 與 `4:3` 尺寸及多組隨機／貼邊 `SafeBox`，所有 Tier 1 運鏡在 `p ∈ {0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0}` 經 `interpolate_window_bounds()` 皆滿足 `window_contains(W(p), B_safe) == True`（並含對比測試證明線性插值 $s$ 會在貼邊案例裁切到邊界框）。
- [ ] 人體框正確套用相對自身寬高之 `+10%/+5%/+6%` 留白；純人臉無重疊人體框正確套用 `+25%/+35%/+18%`；`confidence < 0.45` 與 `bw < 0.02 and bh < 0.02` 微小雜點被正確濾除。
- [ ] `4:3` 頂天立地人物（高度 $> 92\% \cdot h_{\max}$）、直式 `3:4` 人像與指定 `diptych_mate` 皆正確分流至 Tier 2；無效 `safe_boxes` 拋出 `ValueError`。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests.test_photo_motion -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft/photo_motion.py tests/test_photo_motion.py`
- [ ] Manual check: 檢視 `auto` 排程對連續 10 鏡 `4:3` + `3:2` 序列無相鄰同方向運鏡。

**Dependencies:** None

**Files likely touched:**
- `reelcraft/photo_motion.py`
- `tests/test_photo_motion.py`

**Estimated scope:** Small (2 files)

---

## Task 2: 實作雙引擎批次偵測、鎖保護原子快取、`prepare_edition_photo_clips()` 與 Tier 1 / Tier 2 子像素算圖器

**Description:** 在 `reelcraft/photo_motion.py` 補齊：
1. `detect_person_boxes_batch()`：macOS 透過單次 `/usr/bin/swift` 呼叫 Apple `Vision` 框架（`VNDetectHumanRectanglesRequest(upperBodyOnly=false)` + `VNDetectFaceRectanglesRequest`，回傳左上原點座標與 `confidence`）；Linux CI 或無 `swift` 環境自動退回 `opencv-python-headless` Haar/HOG 偵測器。
2. 併發安全原子快取（`tmp/person_boxes_cache.json`）：讀寫以 `threading.Lock` + `fcntl.flock`（`tmp/person_boxes_cache.lock`）保護，寫入同目錄暫存檔後 `flush() + os.fsync()` 並以 `os.replace()` 原子替換。
3. `prepare_edition_photo_clips(clips, source_dir, target_w, target_h)`：集中解析 `src_path` 與相對 `diptych_mate`、執行單次批次偵測、依序解析 `motion="auto"` 為相鄰不重複具體向量，回傳淺拷貝之已解析 clip dict 清單（絕不原地突變 `ed.clips`）。
4. Tier 1 滿版（以 `interpolate_window_bounds()` 反推 `s(tau)`）與 Tier 2 雙層懸浮畫框／敘事雙拼（基準 `target_w / 3840.0`，色盤 `alpine_slate` / `warm_slate` / `snow_mist`，底層背景反向微動 `1.00 → 1.04`，上層 `ImageOps.contain` 零裁切懸浮 `1.000 → 1.018`）之 `cv2.warpAffine` 子像素算圖器。

**Acceptance criteria:**
- [ ] 合成測試圖（四周繪製標記色條）經 Tier 2 `Living Floating Card` 與 `Narrative Diptych` 算圖後，首尾幀完整保留四邊標記（0 像素裁切）且平均像素差 `> 0`。
- [ ] `person_boxes_cache.json` 經多次併發／重覆呼叫後仍為合法 JSON、直接命中快取且寫入採 `os.replace()` 原子替換。
- [ ] `prepare_edition_photo_clips()` 僅觸發一次批次偵測、解析出相鄰不重複具體 `motion`、回傳 `_vision_engine` 識別欄位且不修改原始 `clips` 列表元素。

**Verification:**
- [ ] Tests pass: `REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest tests.test_photo_motion -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft/photo_motion.py tests/test_photo_motion.py`
- [ ] Manual check: 在 macOS 實機以單張 EBC 人物樣本確認 Swift Vision 輸出合理座標與 `confidence` 且原子寫入 `tmp/person_boxes_cache.json`。

**Dependencies:** Task 1

**Files likely touched:**
- `reelcraft/photo_motion.py`
- `tests/test_photo_motion.py`

**Estimated scope:** Small (2 files)

---

## Task 3: 整合 `models.py`、`renderer.py`（pre-worker pre-pass）、`cache.py`（探測快取／兩段式 `bwdif`／完整 `"pm"` 快取鍵）與 `__init__.py`

**Description:** 將 `photo_motion` 與老式隔行掃描自動去交錯完整接入核心算圖管線：
1. `reelcraft/models.py`：`clip(...)` 新增向後相容選填參數 `motion`、`motion_ease`、`motion_amount`、`person_safe`、`safe_boxes`、`diptych_mate`、`card_theme`、`deinterlace`。
2. `reelcraft/renderer.py`：在 `render_edition()` 啟動 `ThreadPoolExecutor` **之前**呼叫 `prepare_edition_photo_clips()`，將已解析之具體向量與保護框資訊傳給 worker（同時維持 `ed.clips` 不被原地修改）。
3. `reelcraft/cache.py`：
   - 新增帶 `(resolved_path, mtime_ns, size)` 記憶體快取之 `probe_interlace_mode(path)`；
   - 在 `get_cached_clip()` 中**先**解析 `src_path`（含相對 `diptych_mate`）並判定 `need_deinterlace`，**再**呼叫 `build_clip_cache_key()`（僅實際啟用 `bwdif` 時附加 `"deint": True`）；
   - 啟用 `photo_motion` 時，`key_dict["pm"]` 完整納入解析後具體 `motion`、`motion_ease`、`motion_amount`、`person_safe`、顯式 `safe_boxes`、合併保護框 `_resolved_safe_union`、`_vision_engine`、`card_theme` 與 `diptych_mate` `(size, mtime_ns)` 指紋；
   - 當影片為 `.mts`/`.m2ts`（或啟用 `bwdif`）且 `start > 0` 時，改採 `pre_ss = max(0.0, start - 0.5)` / `post_ss = start - pre_ss` 兩段式 `-ss` 定位；
   - `_render_still_image_clip()` 於啟用 `photo_motion` 時分派至 `photo_motion`。
4. `reelcraft/__init__.py`：匯出 `SafeBox`、`MotionPlan`、`smoothstep`、`interpolate_window_bounds`、`prepare_edition_photo_clips` 等公開符號。

**Acceptance criteria:**
- [ ] 未傳入新參數且影片為漸進式時，`build_clip_cache_key()` 與既有規格雜湊 100% 相同（零快取失效）。
- [ ] 啟用 `photo_motion` 時，變更 `_vision_engine`、`_resolved_motion`、`safe_boxes`、`_resolved_safe_union` 或 `diptych_mate` 檔案 mtime/size 皆會產生不同快取雜湊。
- [ ] `probe_interlace_mode()` 重複查詢同一影片僅執行一次 `ffprobe`；合成 `tff` 隔行影片與 `.mts` 在 `start > 0` 時正確組裝兩段式 `-ss` 命令並注入 `bwdif=mode=send_field:parity=auto:deint=all`；漸進式影片不注入 `bwdif`。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v`
- [ ] CI parity check: `REELCRAFT_SOFTWARE_ENCODE=1 .venv/bin/python -m unittest tests.test_photo_motion -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft projects tests`

**Dependencies:** Task 2

**Files likely touched:**
- `reelcraft/models.py`
- `reelcraft/renderer.py`
- `reelcraft/cache.py`
- `reelcraft/__init__.py`
- `tests/test_photo_motion.py`

**Estimated scope:** Medium (5 files)

---

## Task 4: 擴充 `music.py` `preflight_check_edition()`（零裁切、`bar_h`、`bwdif` 與 `ed.bgm_tracks` 全曲目體檢）

**Description:** 在 `reelcraft/music.py` 的 `preflight_check_edition()` 整合：
1. 呼叫 `prepare_edition_photo_clips()`（偵測快取命中後 `< 2s` 完成），輸出 Tier 1 / Tier 2 分流統計、驗證每個 `person_safe` 靜態照在 `t = 0.0 / 0.5 / 1.0` 之零裁切不變量、警告 `bar_h > 0` 壓迫 `B_safe`、攔截無效 `safe_boxes`。
2. 複用 `probe_interlace_mode()` 記憶體快取，於預檢摘要列出啟用 `bwdif` 去交錯之影片清單。
3. 遍歷 `ed.bgm_tracks` **全部曲目**（回傳 `bgm_profiles` 並保留 `bgm_profile` 相容欄位），逐首檢查曲風衝突，並針對收尾曲（`two_chapter` / 多軌之最後一首）檢查 `natural_end_sec` 與 `second_half_surge_db` 暴衝風險。

**Acceptance criteria:**
- [ ] `preflight_check_edition()` 對 `bar_h > 0` 壓迫人物產生明確警告並正確統計 Tier 1/Tier 2 分流數量。
- [ ] 雙曲目（`two_chapter`）設定下，若第二首曲目存在後半段能量暴衝（`>= +5.5 dB`）或曲風不符，`findings` 正確發出告警且 `bgm_profiles` 包含兩首完整體檢資料。
- [ ] 既有專案 `--preflight` 行為與 `tests/test_music_and_critic.py` 全數零回歸。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v`
- [ ] Lint passes: `.venv/bin/ruff check reelcraft/music.py tests/test_photo_motion.py`

**Dependencies:** Task 3

**Files likely touched:**
- `reelcraft/music.py`
- `tests/test_photo_motion.py`

**Estimated scope:** Small (2 files)

---

## Checkpoint 1: After Tasks 1–4 (Foundation & Engine Verified)
- [ ] 全套 `unittest` 通過（含 `REELCRAFT_SOFTWARE_ENCODE=1` 模擬 Ubuntu CI）
- [ ] `ruff check reelcraft projects tests` 零錯誤
- [ ] 既有 `clip(...)` 向下相容快取雜湊、視窗邊界插值、原子快取與多軌 preflight 測試皆通過

---

## Task 5: 循序掃描 18 天照片 EXIF、鎖定必收雙照、可重現清單化與偵測框覆核

**Description:** 在 `tmp/` 建立輕量 SMB 安全循序掃描腳本，走訪 `/Volumes/photo/2012/EBC Trekking` 全部 18 個日期資料夾（`09-26`～`10-13`，共 3,849 張 JPEG），讀取 EXIF SubIFD `0x8769` tag `36867`（`DateTimeOriginal`，忽略頂層 tag `306`）與相機型號，校準 4 台相機（Nikon `DSC_*`、Canon `IMG_*`、Lumix `P105*` / `P113*` / `P114*`）的尼泊爾時差並產出每日縮圖聯絡表至 `tmp/contact_sheets_ebc_2012/`。透過 `read_file` 逐日檢視聯絡表，精準鎖定兩張必收指定照片——**(1) EBC 的黃色牌子**與 **(2) Base Camp 的合照**——以及各日代表景觀、步道人文、犛牛隊、吊橋、寺廟與日照金山候選共約 80～110 張，單線程循序複製至 `tmp/selected_photos_ebc_trekking_2012/`；同時輸出可重現清單 **`projects/ebc_trekking_2012_photos.json`**（記錄每張精選檔名對應之 `/Volumes/photo/2012/EBC Trekking` 相對路徑、檔案大小、EXIF 時間與相機），確保 `tmp/` 清空後可一鍵循序補複製重現。最後執行 `photo_motion` 批次偵測並輸出 bbox Debug 聯絡表逐張核對人物與牌面保護框。

**Acceptance criteria:**
- [ ] 18 天每日皆產出可讀縮圖聯絡表，EXIF 時間軸已修正 tag `306` 誤讀與跨機時差。
- [ ] 精準找到並複製 **(1) EBC 的黃色牌子** 與 **(2) Base Camp 的合照**，並以 `read_file` 肉眼確認清晰無模糊、記錄對應的原始檔名與 `safe_boxes`（若需補強牌面文字或遠距剪影保護）。
- [ ] `projects/ebc_trekking_2012_photos.json` 與 `tmp/selected_photos_ebc_trekking_2012/` 一一對應且無 0-byte 壞檔。
- [ ] 輸出之 bbox Debug 聯絡表經肉眼覆核，確認所有含人物候選照無漏檢風險、微小背景路人未被誤納入，`/Volumes/photo/2012/EBC Trekking` 全程零寫入。

**Verification:**
- [ ] Visual check: 以 `read_file` 檢視兩張必收照片、精選聯絡表與 bbox Debug 圖。
- [ ] Reproducibility check: 驗證清單 JSON 每筆 `source_relpath` 皆可對映到本機精選檔與大小相符之唯讀來源。

**Dependencies:** None（可與 Phase 1 平行，但 bbox 驗證需待 Task 2 完成）

**Files likely touched:**
- `projects/ebc_trekking_2012_photos.json`
- `tmp/scan_ebc_2012_photos.py`（暫存工作腳本，不進 git）
- `tmp/contact_sheets_ebc_2012/*`（暫存聯絡表，不進 git）
- `tmp/selected_photos_ebc_trekking_2012/*`（精選照片本機副本，不進 git）

**Estimated scope:** Small (1 manifest JSON + `tmp/` 策展作業)

---

## Task 6: 檢視 12 支 `1080i .MTS` 影片（含首幀解碼檢查）與全分支 100% 未使用配樂盲測

**Description:** 對 `/Volumes/video/Life/2012/EBC Trekking` 的 12 支 `1080i 50fps .MTS` 檔案（共 26.2 分鐘）產出抽樣聯絡表與音軌 RMS 摘要，過濾劇烈手震與爆裂風切區段；對預計採用的 `.MTS` 候選切入點，特別以 **兩段式 `-ss` 定位 ＋ `bwdif=mode=send_field:parity=auto:deint=all`** 抽出首 1～2 幀確認無 MPEG-TS 解碼殘格。同時以 `git for-each-ref` 盤點全部本機與遠端分支 `projects/*.py` 曾引用過的所有音檔與 AudioJungle 資料夾，從 `~/Music/Instrumental Music` 與 `~/Music/audiojungle` 篩選 **100% 從未使用**、總長契合 3.5～4.5 分鐘弧線的候選純器樂曲目（單首長曲或 `two_chapter` / `acrossfade` 雙曲組合），執行 `music_catalog.py` 聲學檢測與無提示 Gemini 音訊盲測，結果紀錄於 `tmp/ebc_2012_bgm_audition.json`。

**Acceptance criteria:**
- [ ] 確認 12 支 `.MTS` 各自的拍攝日期、內容主題、可用區間與音軌可用性，選出 4～8 段具代表性的動態鏡頭穿插後段攻頂／返程章節，且兩段式 seek + `bwdif` 首 1～2 幀經檢視無解碼殘格。
- [ ] 選定配樂（單曲或雙曲組合）在 `git for-each-ref` 全部分支中 **0 次命中**，且無提示盲測確認**零主唱人聲、零 AudioJungle 浮水印**、情緒弧線契合喜馬拉雅爬升至 EBC 攻頂與返程收束。
- [ ] 完整記錄候選比較摘要至 `tmp/ebc_2012_bgm_audition.json`。

**Verification:**
- [ ] Automated check: 全分支排重腳本確認選定檔名與所屬資料夾命中數為 `0`。
- [ ] Visual/audio check: 以 `read_file` 檢視 `.MTS` 聯絡表／首幀測試圖並確認盲測 JSON 欄位完整。

**Dependencies:** None（可與 Task 1–5 平行）

**Files likely touched:**
- `tmp/scan_ebc_2012_videos.py`（暫存工作腳本，不進 git）
- `tmp/ebc_2012_bgm_audition.json`（盲測報告，不進 git）

**Estimated scope:** Small (本機 `tmp/` 分析作業，零 repo 程式碼改動)

---

## Checkpoint 2: After Tasks 5–6 (Curated Assets & Fresh BGM Locked)
- [ ] 必收「EBC 黃色牌子」與「Base Camp 合照」檔案確認與清晰度複核完成
- [ ] `projects/ebc_trekking_2012_photos.json` 可重現清單建立完成
- [ ] 全人物候選照偵測框無漏檢／已補齊 `safe_boxes`
- [ ] `.MTS` 首 1～2 幀解碼檢查無殘格且 100% 未使用純器樂配樂與盲測紀錄鎖定

---

## Task 7: 建立 `projects/ebc_trekking_2012.py`（含清單補複製）並通過 `--preflight`

**Description:** 依據核准之 V1 Rev 2 規格撰寫首發主題檔 `projects/ebc_trekking_2012.py`：
- 若 `tmp/selected_photos_ebc_trekking_2012/` 缺檔，內建輔助函式可依 `projects/ebc_trekking_2012_photos.json` 循序從 `/Volumes/photo/2012/EBC Trekking` 補複製至 `tmp/`（唯讀來源）。
- 畫幅與時長：`format_mode="landscape"`、`bar_h=0`、`target_fps=60`、總長落於 **`210s–270s`（3.5～4.5 分鐘）**。
- 經典四幕海拔爬升敘事弧線（搭配精準地點與海拔小標，不偽造 GPX）：
  - **Act I（啟程入山）**：`Lukla (2,860m) → Phakding → Namche Bazaar (3,440m)`
  - **Act II（聖山初現與適應）**：`Tengboche Monastery (3,867m) → Dingboche (4,410m)`
  - **Act III（冰河高潮與必收雙照）**：`Lobuche (4,940m) → Gorakshep (5,164m) → Everest Base Camp (5,364m)`（**隆重呈現必收「EBC 黃色牌子」與「Base Camp 合照」**）＋ `Kala Patthar (5,550m)` 日出／群峰，無縫銜接 `bwdif` 去交錯後之高海拔 `.MTS` 動態鏡頭。
  - **Act IV（溫暖下撤與收尾）**：沿途犛牛隊、經幡、回望聖母峰與自然尾音收束。
- 三檔呼吸節奏（步態／吊橋 `1.3～1.8s` 快切 × 敘事懸浮卡／雙拼 `2.6～3.4s` × 群峰大景／必收雙照 `4.2～5.8s` 凝視）、跨機喜馬拉雅清透色調對齊、控制 `.MTS` 現場風聲／環境音音量防破音，並設定全鏡 `person_safe=True`。

**Acceptance criteria:**
- [ ] `projects/ebc_trekking_2012.py --preflight` 執行成功（偵測快取命中後 `< 2s`）且零阻擋錯誤、零人物裁切警告、`bwdif` 明確顯示套用於 `.MTS` 片段、所有 `bgm_tracks` 均完成聲學體檢。
- [ ] 時間軸確實包含 **(1) EBC 的黃色牌子** 與 **(2) Base Camp 的合照**，且兩者停留秒數充足（各 `4.0～5.5s`）。
- [ ] 總片長介於 `210s` 與 `270s` 之間，配樂尾音與 `bgm_fade_out_sec` 對齊自然終止和弦。

**Verification:**
- [ ] Preflight: `.venv/bin/python projects/ebc_trekking_2012.py --preflight`
- [ ] Lint passes: `.venv/bin/ruff check projects/ebc_trekking_2012.py`

**Dependencies:** Checkpoint 1, Checkpoint 2

**Files likely touched:**
- `projects/ebc_trekking_2012.py`
- `projects/ebc_trekking_2012_photos.json`
- `docs/themes/ebc_trekking_2012_timeline.md`

**Estimated scope:** Small (3 files)

---

## Task 8: 產出 `--preview --review` 並完成全鏡 `IN / MID / OUT`、`.MTS` 首幀與尾音複核

**Description:** 執行輕量預覽算圖與 Gemini Files API 多模態自動審片（`--edition short --preview --review`），同步在本機抽取預覽片中**每一顆鏡頭**的 `IN / MID / OUT` 三幀組成總覽圖（落地於 `tmp/audit_ebc_2012_preview/`），並特別抽出每段 `.MTS` 片段的 `frame 0 / frame 1` 核實兩段式 seek + `bwdif=mode=send_field` 無解碼殘格與橫向梳狀紋，同時量測片頭／轉場／片尾音訊分貝曲線。透過 `read_file` 逐張檢視總覽圖與 `tmp/review_ebc-trekking-2012_PREVIEW.md`，若有微調點則修正腳本並重跑 `--preview` 複核，確認無誤即**停留在 Preview 階段**提交使用者審核。

**Acceptance criteria:**
- [ ] 成功產出 `~/Movies/ebc-trekking-2012_PREVIEW.mp4` 與 `tmp/review_ebc-trekking-2012_PREVIEW.md`（雲端暫存檔已自動清除）。
- [ ] 經 `read_file` 逐張目視核實全鏡 `IN / MID / OUT` 總覽圖：0% 人物誤裁切、必收兩張照片完整呈現、`.MTS` 首 1～2 幀無解碼殘格且無交錯鋸齒、無字幕撞臉或豆腐字。
- [ ] 音訊尾端平順衰減至自然尾音，無爆音、截斷或過強風切雜音。
- [ ] **未擅自啟動正式 4K 算圖**，將 Preview 路徑、配樂盲測結果與必收雙鏡頭抽幀確認回報使用者等待審核。

**Verification:**
- [ ] Render & Critic: `.venv/bin/python projects/ebc_trekking_2012.py --edition short --preview --review`
- [ ] Visual & audio audit: `read_file` 檢視 `tmp/audit_ebc_2012_preview/*.jpg` 與 `tmp/review_ebc-trekking-2012_PREVIEW.md`。

**Dependencies:** Task 7

**Files likely touched:**
- `projects/ebc_trekking_2012.py`（視審片結果微調）
- `docs/themes/ebc_trekking_2012_timeline.md`（同步時間軸）
- `tmp/audit_ebc_2012_preview/*`（暫存抽幀，不進 git）

**Estimated scope:** Small (1–2 files + docs/tmp outputs)

---

## Checkpoint 3: Complete (V1 Preview Review Gate)
- [ ] 滿足 Spec Rev 2 全部 Success Criteria
- [ ] 完整 `unittest` 與 `ruff check reelcraft projects tests` 全綠
- [ ] 呈現 Preview 成果與候選配樂盲測摘要，靜候使用者審核決定微調或正式 4K 算圖

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| SMB 網路碟逐檔掃描 3,849 張照片耗時或卡頓 | High | 禁止並行重度 `stat`；單線程僅讀檔頭 EXIF 並循序複製精選約 80～110 張至 `tmp/`，後續偵測與算圖全部在本機 SSD 執行。 |
| `tmp/selected_photos_ebc_trekking_2012/` 清空後無法重現專案 | Medium | 新增並提交輕量清單 `projects/ebc_trekking_2012_photos.json` 記錄相對原路徑，缺檔時支援一鍵循序補複製重現。 |
| EXIF 頂層 tag `306` 誤讀返國轉檔日期，且 4 台相機時區混亂（`UTC+8` vs `UTC+5:45`） | Medium | 強制解析 EXIF SubIFD `0x8769` 的 tag `36867`（`DateTimeOriginal`），再依相機型號校準各機時鐘偏移量後統一排序。 |
| `10-10`～`10-13` 關鍵日 100% 為 `4:3` / `3:4`，滿版 `16:9` 裁切天生損失 25%～55% 高度 | High | 由 AD-2 自動將無法完整包覆 $B_{\text{safe}}$ 的緊湊合照與直式人像分流至 Tier 2 懸浮畫框／雙拼（0 像素裁切＋微推進呼吸感），並強制 `bar_h=0`。 |
| 縮放倍率 $s$ 線性插值造成貼邊人物在運鏡中段被裁切 | High | AD-1 明確強制直接對像素視窗邊界 $(x_0, y_0, x_1, y_1)$ 做線性插值再反推 $s(\tau)$，並以迴歸單元測試鎖死。 |
| 背景微小路人拉大聯集框或純人臉無身體框切到肩頸 | High | 加入信心度門檻（`< 0.45`）與微小雜點濾除（寬高皆 `< 2%`）；純人臉無重疊人體框套用擴大留白（頂 `+25%`/底 `+35%`/左右 `+18%`），遠距剪影與必收黃色牌子改以 `safe_boxes` 顯式鎖定。 |
| `.MTS` MPEG-TS 前置 `-ss` 搭配 `bwdif=mode=send_field` 造成首 1～2 幀解碼殘格 | Medium | 採用 `pre_ss = max(0.0, start - 0.5)` / `post_ss = start - pre_ss` 兩段式混合定位，並於 Task 6 / Task 8 抽檢每段 `.MTS` 之 `frame 0 / frame 1`。 |
| macOS Apple Vision 與 Linux OpenCV 快取衝突或併發寫壞 JSON | Medium | 快取檔 `tmp/person_boxes_cache.json` 采 `threading.Lock` + `fcntl.flock` + `os.replace()` 原子寫入；`key_dict["pm"]` 明確寫入 `_vision_engine` 識別欄位區隔。 |
| 找不到單一 4 分鐘且 100% 未使用、零人聲又契合喜馬拉雅情緒的曲目 | Medium | 使用者已授權自由選曲：允許採 `two_chapter` 或 `acrossfade` 雙曲組合，`preflight_check_edition()` 同步體檢 `ed.bgm_tracks` 全部曲目，並一律經全分支排重與盲測把關。 |
| Ubuntu CI 無 macOS `swift` / Apple `Vision` 與 VideoToolbox | Medium | 偵測層提供純 OpenCV 備援，所有編解碼測試支援 `REELCRAFT_SOFTWARE_ENCODE=1`，並在 Checkpoint 1 實機驗證雙模式通過。 |

---

## Open Questions

None — 配樂自由選曲授權、必收雙鏡頭與全部 7 項 Gemini Review 修正皆已完整融入本 Rev 2 計畫。
