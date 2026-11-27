# Implementation Plan: Theme-Driven Inventory-Aware Slot Curation (V1, Rev 2)

- **Source Spec:** [docs/specs/theme-driven-slot-curation.spec.md](../specs/theme-driven-slot-curation.spec.md)
- **Source Idea:** [docs/ideas/theme-driven-slot-curation.idea.md](../ideas/theme-driven-slot-curation.idea.md)
- **Status:** Reviewed & Refined (Ready for Implementation)

---

## Overview

本計畫將修訂後的 [theme-driven-slot-curation.spec.md](../specs/theme-driven-slot-curation.spec.md) 拆解為 5 個可獨立驗證的 S 規模垂直切片任務（單一任務觸及 2～4 個檔案）。目標是在零新增第三方套件、不囤積全片影格記憶體、且 100% 相容既有 `auto_highlight_edit.py` 與 `cinematic_render_engine.py` 的前提下，交付「Stage 1A 串流多路高召回初篩（含啟動門檻、頭尾 0.5s 遮罩、確定性 `#ID ↔ 聯絡表` 清單與直式防溢位排版）」與「Stage 1B Gemini Vision 單批／兩階段看菜開槽位策展 ＋ 時間軸／音量安全護欄 `_draft.py` 生成器」。

> **開工前 Git 基準線建議（Pre-Implementation Baseline）**：目前工作區尚有未提交之既有 v2.0 變更（`auto_highlight_edit.py`、`cinematic_render_engine.py`、`gpx_map_outro.py` 等）。建議於進入 Task 1 前先將既有變更建立一個獨立基準 Commit（或確認保留現狀），以確保本計畫 Task 1～5 的 `git diff` 乾淨聚焦。

---

## Architecture Decisions

1. **兩層式串流純函式邊界（保護多進程 RAM）**：
   拆分為 `(a) 單幀／單光流場純函式`（在 FFmpeg stdout 迴圈中逐幀計算標量特徵並立即釋放影格）與 `(b) 1D 時間序列視窗挑選純函式`（僅接收長度為 `duration * 4` 的一維 `float64` 陣列）。如此 4 個 `ProcessPoolExecutor` worker 同時處理 10 分鐘 4K 長片時記憶體佔用仍維持數十 MB，且單元測試可直接餵入合成幀或 1D 序列極速驗證。
2. **通道啟動門檻與頭尾 `0.5s` 遮罩（消除假陽性 `[ACT]` / `[AUD]`）**：
   `action_focus`（`foreground_activity >= 28.0` 且 `camera_stability >= 52.0`）與 `audio_moment`（`audio_prominence >= 30.0` 且 `camera_stability >= 52.0`）皆設硬性啟動門檻，未達標時將配額退回 `scenic_stable`，不在純靜景硬湊假標籤；同時遮罩原片最前與最後 `0.5s` 避開按錄影鍵喀噠聲與起收手晃動，並強制將 4Hz 音訊序列對齊至 `len(stability)`。
3. **確定性 `#ID ↔ 聯絡表` 清單與兩階段中間契約**：
   Stage 1A 直接於 JSON 寫入每個片段的 `candidate_id` 及頂層 `contact_sheets: [{"sheet_file": ..., "candidate_ids": [...]}]` 清單，並在產圖前清理舊 `contact_sheet_*.jpg`。當聯絡表 `> 4` 張時，Pass 1 逐批（每批 `<= 4` 張）產出標準化 `kept_candidates` 視覺摘要與 `rejected_candidates`，Pass 2 以純文字摘要全局開槽位，免去重複傳圖並確保 Mock 測試契約明確。
4. **對齊 `cinematic_render_engine.py` 的時間軸／音量／轉場安全護欄**：
   - `recommend_ambient`：`<= 0` 轉 `mute=True`、`1 < x <= 100` 自動除以 `100`、夾限 `[0.05, 1.0]`，防 500 倍爆音與轉型崩潰。
   - 時間軸字幕保護區：模擬扣轉場後之 `timeline_cursor`，凡落入片頭標題保護區（橫式 `< 5.6s`、直式 `< 3.2s`）或片尾落款保護區（橫式最後 `3.0s`、直式最後 `2.8s` 及末鏡）一律抑制或順延 `caption`；短鏡 `< 2.6s` 不掛小標，其餘 `cap_dur = round(min(4.0, max(1.8, clip_dur - 0.8)), 1)`。
   - 確定性 `trans`：首鏡 `"none"`、跨槽位首鏡 `"fade"`（或 `"fadeblack"` `0.8s`）、同槽位連續 `action_focus` 硬切 `"none"`、其餘 `"fade"`。
5. **安全 Header 與 `--format auto` 自適應預設值**：
   Gemini REST 請求一律透過 HTTP Header `x-goog-api-key` 傳遞金鑰；`--format {auto,landscape,reel}` 預設 `auto`（依過半數素材寬高比自動判定），未指定 `--target-duration` 時自動採用橫式 `70.0s`／直式 `32.0s` 軟目標（不重複選取 `candidate_id` 優先）。

---

## Dependency Graph & Parallelization

```text
Task 1: 單幀特徵與 1D 多路高召回挑選純函式 (auto_highlight_edit.py + test_recall_scoring.py)
   │
   ▼
Task 2: 4Hz 音訊對齊、--recall-pool、聯絡表清單與直式防溢位排版 (auto_highlight_edit.py)
   │
   └───────────────────────────┐
                               ▼
Task 3: 策展契約校驗、時間軸／音量護欄與 _draft.py 生成器 ──► Task 4: Gemini 安全 Header 單批／兩階段策展 CLI ──► Task 5: --theme 一鍵串聯與雙文件更新
(theme_slot_curator.py + test_theme_slot_curator.py)       (theme_slot_curator.py + test_theme_slot_curator.py)   (auto_highlight_edit.py + README.md + docs/01)
```

- **可平行執行（Safe to Parallelize）**：**Task 1** 與 **Task 3** 無相依且檔案完全不重疊，可平行實作與測試；同理 **Task 2** 與 **Task 4** 亦可平行推進。
- **必須依序執行（Sequential）**：`Task 1 → Task 2`、`Task 3 → Task 4`，最後收斂於 `Task 5`（依賴 Task 2 與 Task 4）。

---

## Task List Summary

### Phase 1: High-Recall & Safe Codegen Foundations
- [ ] **Task 1:** 實作單幀光流／清晰度／曝光純函式與含啟動門檻、頭尾遮罩之 1D 多路挑選器
- [ ] **Task 2:** 串接 4Hz 抗風切音訊擷取對齊、`--recall-pool`、聯絡表舊圖清理／清單固化與直式精簡標題
- [ ] **Task 3:** 建立策展契約校驗器、音量／字幕時間軸／轉場護欄與 `projects/<theme_id>_draft.py` 生成器

### Checkpoint 1: Local Pipeline & Offline Codegen
- [ ] 單元測試全數通過（`test_recall_scoring.py` 與 `test_theme_slot_curator.py`）
- [ ] 直式 `484px` 與橫式聯絡表標題無溢位、舊 `contact_sheet_*.jpg` 自動清理且 JSON 含 `contact_sheets` 清單
- [ ] 生成之 `_draft.py` 通過時間軸碰撞與音量夾限檢查，並可執行 `--help` 正常載入

### Phase 2: VLM Slot Curation & End-to-End Integration
- [ ] **Task 4:** 實作 `x-goog-api-key` Gemini REST 客戶端（支援單批與 >4 張 Pass 1/Pass 2 分批契約）與獨立 CLI
- [ ] **Task 5:** 於 `auto_highlight_edit.py` 串聯 `--theme` / `--format` 一鍵流程並同步更新 `README.md` 與 `docs/01`

### Checkpoint 2: Feature Complete & Ready for Review
- [ ] 全部自動化測試與合成端到端 `--preview` 煙霧測試通過且零回歸
- [ ] 滿足 Spec 全部 Success Criteria 與專案 Definition of Done
- [ ] 交由人工審閱與實機素材驗收

---

## Detailed Tasks

## Task 1: 實作單幀光流／清晰度／曝光純函式與含啟動門檻、頭尾遮罩之 1D 多路挑選器

**Description:** 在 `auto_highlight_edit.py` 新增兩層純計算函式（不在記憶體累積全片影格）：第一層單幀函式計算外圍 20% 邊框 `camera_jerk`（放寬平穩同向運鏡扣分）、中央 60% `foreground_activity`、`4×4` 網格前 25% 抗淺景深清晰度與過曝／全黑曝光安全度；第二層 1D 序列函式 `select_recall_highlights()` 實作頭尾 `0.5s` 遮罩、`action_focus` / `audio_moment` 啟動門檻（未達標自動將名額退回 `scenic_stable`）與最小間距 `2.0s` 不重疊挑選；為 `SegmentPick` 新增具預設值的 `candidate_id: int = 0`、`lane: str = "default"`、`audio_score: float = 0.0`。

**Acceptance criteria:**
- [ ] 外圍靜止但中央具運動之序列以 `lane="action_focus"` 入選；純靜態無聲序列不產生假陽性 `action_focus` / `audio_moment` 標籤（配額正確退回 `scenic_stable`）。
- [ ] 原片最前與最後 `0.5s` 注入之劇烈抖動與音訊尖峰被遮罩忽略；低飽和度灰冷色影格與淺景深局部清晰影格皆能高分入選。
- [ ] 既有 `select_highlights()` 在相同輸入下回傳與修改前完全一致的起訖秒數與分數（100% 向下相容）。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_recall_scoring.py -v`
- [ ] Syntax check: `.venv/bin/python -m py_compile auto_highlight_edit.py`
- [ ] Manual check: 確認 `decode_and_score_frames` 維持逐幀串流計算，無新增全片影格陣列暫存。

**Dependencies:** None

**Files likely touched:**
- `auto_highlight_edit.py`
- `tests/test_recall_scoring.py`

**Estimated scope:** Small (2 files)

---

## Task 2: 串接 4Hz 抗風切音訊擷取對齊、`--recall-pool`、聯絡表舊圖清理／清單固化與直式精簡標題

**Description:** 在 `auto_highlight_edit.py` 實作 `extract_audio_prominence_4hz()`（對有音軌影片以 `ffmpeg -vn -ac 1 -ar 8000 -f s16le` 計算相對於中位數基底之 4Hz 峰值突顯度，並透過 `align_series_length()` 對齊至 `len(stability)` 長度），接入 `--recall-pool` 旗標；於 `run_phase1()` 為所有入選片段編定連續 `candidate_id` (`1..N`)；更新 `generate_contact_sheets()` 在寫入前先刪除同目錄舊 `contact_sheet_*.jpg`、回傳每張聯絡表對應之 `candidate_ids` 清單寫入 JSON 頂層 `"contact_sheets"`，並針對 9:16 直式 `484px` 寬度採用精簡標題格式（`<= 46` 字元）避免右邊界溢位。

**Acceptance criteria:**
- [ ] 音訊序列與視訊序列差 `±2` 個取樣點時能無縫對齊；持續恆定高底噪（模擬風切聲）不會誤觸 `audio_moment` 門檻；無音軌影片安全回傳全零陣列。
- [ ] `generate_contact_sheets()` 執行前會清除目標資料夾殘留的舊 `contact_sheet_*.jpg`，且輸出 JSON 包含完整 `candidate_id` 與頂層 `contact_sheets` 對應清單。
- [ ] 9:16 直式與 16:9 橫式 `filmstrip` 聯絡表印上 `[STAB]` / `[ACT]` / `[AUD]` 標籤後，標題繪製像素寬度均嚴格小於 `tile_w - 8`。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_recall_scoring.py -v`
- [ ] Runtime check: 以 `ffmpeg -f lavfi` 生成橫式與 9:16 直式測試短片（含先產出 2 張假舊圖 `contact_sheet_99.jpg`），執行 `--phase 1 --recall-pool` 確認舊圖被清除、JSON 含 `contact_sheets` 清單且直式標題無截斷溢位。
- [ ] Manual check: 不帶 `--recall-pool` 執行時不啟動音訊解碼子程序。

**Dependencies:** Task 1

**Files likely touched:**
- `auto_highlight_edit.py`
- `tests/test_recall_scoring.py`

**Estimated scope:** Small (2 files)

---

## Task 3: 建立策展契約校驗器、音量／字幕時間軸／轉場護欄與 `projects/<theme_id>_draft.py` 生成器

**Description:** 新增 `theme_slot_curator.py` 的離線核心層：讀取 Stage 1A JSON 候選索引與 `--format {auto,landscape,reel}` 自動畫幅判定；實作 `validate_and_normalize_curation()` 執行（1）越界與重複 `candidate_id` 過濾及空槽位剔除、（2）同槽位預設按 `creation_epoch` 與 `start` 升冪排序（支援 `allow_vlm_reorder` 覆寫）、（3）`recommend_ambient` 防爆音正規化（`<=0` 轉 `mute=True`、`1<x<=100` 除以 `100`、夾限 `[0.05, 1.0]`）、（4）確定性 `trans` 映射（首鏡 `"none"`、跨槽位 `"fade"`/`"fadeblack"`、同槽位連續 `action_focus` 硬切 `"none"`）、（5）模擬時間軸游標套用橫式（前 `5.6s`／尾 `3.0s`）與直式（前 `3.2s`／尾 `2.8s`）字幕保護區抑制／順延及動態 `cap_dur` 夾限；最後實作 `render_draft_project_py()` 與安全 `theme_id` slug 正規化。

**Acceptance criteria:**
- [ ] `recommend_ambient` 輸入 `40`、`0`、`-0.5`、`999`、`"invalid"`、`0.35` 時分別正規化為 `0.40`、`mute=True`、`mute=True`、`None`、`None`、`0.35`，絕不產生爆音倍率或轉型例外。
- [ ] 橫式模式下，即使第 1 鏡僅 `3.5s` 導致第 2 鏡於 `3.0s` 切入，時間軸保護區仍能正確攔截 `< 5.6s` 的小標（並順延至同槽位下一合規鏡或抑制），且末鏡與 `< 2.6s` 短鏡不掛小標、`cap_dur` 夾限於 `[1.8, min(4.0, dur - 0.8)]`。
- [ ] 生成之 `<theme_id>_draft.py` 面對特殊字元標題仍通過 `compile()`，且匯入之 `PROJECT` 具備正確的 `format_mode`、確定性 `trans` 與不重複分鏡清單。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_theme_slot_curator.py -v`
- [ ] Runtime check: 對測試生成的暫存 `<theme_id>_draft.py` 執行 `.venv/bin/python <draft_path> --help` 確認 `cinematic_render_engine` 正常解析載入。
- [ ] Manual check: 檢查生成程式碼的槽位註解、時間軸時間碼註解與縮排風格。

**Dependencies:** None（可與 Task 1 平行）

**Files likely touched:**
- `theme_slot_curator.py`
- `tests/test_theme_slot_curator.py`

**Estimated scope:** Small (2 files)

---

## Checkpoint 1: After Tasks 1–3 (Local Pipeline & Safe Codegen)
- [ ] `.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v` 全數通過
- [ ] 直式／橫式聯絡表排版、舊圖清理與 JSON `contact_sheets` 清單驗證無誤
- [ ] 離線模擬策展 JSON 轉出的 `_draft.py` 通過所有時間軸碰撞、音量夾限與編譯檢查

---

## Task 4: 實作 `x-goog-api-key` Gemini REST 客戶端（單批與兩階段分批契約）與獨立 CLI

**Description:** 在 `theme_slot_curator.py` 實作 `urllib.request` Gemini Vision 客戶端與獨立 CLI：一律使用 HTTP Header `x-goog-api-key` 傳遞金鑰（URL 不含敏感資訊）；嚴格依據 Stage 1A JSON 的 `contact_sheets` 清單載入圖片並於記憶體縮放壓縮（長邊 `<= 2048px`、JPEG quality `82`）附上時間軸摘要表；當聯絡表 `<= 4` 張時單次呼叫產出最終 JSON，當 `> 4` 張時自動走「Pass 1 逐批視覺篩選打標（回傳 `kept_candidates` / `rejected_candidates`）→ Pass 2 純文字摘要全局開槽位」兩階段呼叫；支援 `--format {auto,landscape,reel}`（自動對應 `70.0s` / `32.0s` 預設軟目標片長）與正式檔防覆寫保護。

**Acceptance criteria:**
- [ ] Mock 檢查確認 HTTP 請求 Header 含 `x-goog-api-key` 且請求 URL 不含 API Key 字串；未設定 `GEMINI_API_KEY` 時立即報錯退出。
- [ ] 聯絡表 `<= 4` 張發送 1 次請求；`> 4` 張（例如 6 張，分 4+2 兩批）發送 2 次 Pass 1 圖片篩選請求 ＋ 1 次 Pass 2 純文字全局槽位彙整請求，且目錄中若有不在 JSON 清單內的額外 `.jpg` 不會被誤讀。
- [ ] 當有效不重複候選總秒數低於 `--target-duration` 時，正常輸出全部合規不重複片段而不強湊重複 ID；目標路徑若為既有非 `_draft.py` 檔案且無 `--overwrite` 時拒絕寫入。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest tests/test_theme_slot_curator.py -v`（涵蓋 Header 檢查、單批、6 張兩階段分批、HTTP `429`/`503` 退避重試、Markdown code fence 剝除與防覆寫保護）
- [ ] CLI check: `.venv/bin/python theme_slot_curator.py --help` 完整列出 `--json`、`--contact-sheet`、`--theme`、`--theme-id`、`--format`、`--target-duration`、`--vlm-model`、`--allow-vlm-reorder`、`--overwrite`。
- [ ] Manual check: 審閱 Pass 1 與 Pass 2 System Prompt 確保「僅依實際素材建立槽位」與穿幫排雷條件明確。

**Dependencies:** Task 3

**Files likely touched:**
- `theme_slot_curator.py`
- `tests/test_theme_slot_curator.py`

**Estimated scope:** Small (2 files)

---

## Task 5: 於 `auto_highlight_edit.py` 串聯 `--theme` / `--format` 一鍵流程並同步更新雙文件

**Description:** 在 `auto_highlight_edit.py` 擴充 `--theme`、`--theme-id`、`--target-duration`、`--vlm-model` 並讓 `--format {auto,landscape,reel}` 同時支援 `--phase 1`（預設 `auto`，若明確指定 `reel` 且未傳 `--window-sec` 則自動採用 `2.5s` 視窗）：當 `--phase 1` 傳入 `--theme` 時，於第 0 秒預檢 `GEMINI_API_KEY`（缺漏即刻報錯中止），自動開啟 `--recall-pool` 並產出聯絡表（未傳 `--contact-sheet` 時預設 `./contact_sheets_<safe_theme_id>`），隨後呼叫 `theme_slot_curator` 產出 `curated_<safe_theme_id>.json` 與 `projects/<safe_theme_id>_draft.py`；同步更新 `README.md` 與 `docs/01-workflow-and-curation.md`（修正過時 v1.0 公式描述並補入三聯格與主題驅動高召回槽位策展流程）。

**Acceptance criteria:**
- [ ] 傳入 `--phase 1 --theme "..."` 但未設 `GEMINI_API_KEY` 時，在啟動任何 `ffprobe` / `ffmpeg` 子程序前即報錯結束（Fail-fast）；設定金鑰時一鍵產出高召回 JSON、聯絡表、`curated_*.json` 與 `projects/<safe_theme_id>_draft.py`。
- [ ] 未傳 `--theme-id` 時能將包含空白、斜線或符號之主題／資料夾名安全轉為合法檔名識別碼。
- [ ] `README.md` 與 `docs/01-workflow-and-curation.md` 完整反映現行 v2.0 視窗公式、三聯格聯絡表與主題驅動兩階段槽位策展工作流。

**Verification:**
- [ ] Tests pass: `.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v`
- [ ] End-to-end smoke test: 以 `ffmpeg -f lavfi` 合成短片搭配測試流程跑完 `--phase 1 --theme` 產出 `_draft.py`，並實際執行 `.venv/bin/python projects/<test_id>_draft.py --edition short --preview --no-music` 成功產出 720p 預覽 MP4（驗證後清除暫存檔）。
- [ ] Backward-compatibility check: 執行不帶 `--theme` / `--recall-pool` 的舊版 `--phase 1` 指令，確認行為零回歸。

**Dependencies:** Task 2, Task 4

**Files likely touched:**
- `auto_highlight_edit.py`
- `theme_slot_curator.py`
- `README.md`
- `docs/01-workflow-and-curation.md`

**Estimated scope:** Medium (4 files)

---

## Checkpoint 2: Complete & Definition of Done Gate
- [ ] 全部單元測試與合成端到端 `--preview` 煙霧測試通過（`.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v`）
- [ ] 無遺留測試暫存檔、除錯 `print` 或無用程式碼；`git status` 與 `git diff` 乾淨聚焦
- [ ] 所有 Spec Success Criteria 與 Boundaries（`x-goog-api-key` Header、唯讀原始素材、不覆寫正式專案檔、時間軸與音量護欄、零新增 pip 套件）逐條核對無誤
- [ ] 人工審閱通過

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| VLM 回傳異常 `recommend_ambient`（如整數 `40` 或非數值）導致 500 倍爆音或崩潰 | High | Task 3 強制正規化：`<=0` 轉 `mute=True`、`1<x<=100` 自動除以 `100`、夾限 `[0.05, 1.0]`，異常值降級為 `None`。 |
| 前段短鏡（如 `3.5s`）掛載 `caption` 撞上橫式 `5.5s` 片頭大標題或片尾落款 | High | Task 3 模擬扣轉場時間軸游標，對橫式 `<5.6s`／尾 `3.0s`（直式 `<3.2s`／尾 `2.8s`）強制套用保護區抑制或順延，並動態夾限 `cap_dur`。 |
| 純靜景硬湊 `[ACT]`/`[AUD]` 假標籤或開關錄影 `0.5s` 按鍵聲誤觸峰值 | Med | Task 1/2 實作啟動門檻（未達標退回 `scenic_stable`）並遮罩頭尾 `0.5s` 區間，搭配相對於中位數基底之 Prominence 抗風切計算。 |
| 9:16 直式三聯格（`484px` 寬）加上通道標籤導致文字溢位或讀到舊殘留聯絡表 | Med | Task 2 產圖前清除舊 `contact_sheet_*.jpg`、於 JSON 固化 `contact_sheets` 清單，並為直式設計 `<=46` 字元精簡標題。 |
| `urllib.error.HTTPError` 例外訊息連帶印出 URL 內含之 API Key | Med | Task 4 嚴格改用 `x-goog-api-key` HTTP Header，URL 保持純淨無金鑰。 |
| 長片解碼累積 `480p` 影格撐爆多進程記憶體 | Med | Task 1 維持單幀串流純函式提取標量，記憶體僅保留 4Hz 1D `float64` 時間序列。 |
