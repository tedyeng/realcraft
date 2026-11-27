# Spec: Theme-Driven Inventory-Aware Slot Curation — V1 (Rev 2)

- **Status:** Reviewed & Refined (Ready for Implementation)
- **Source Idea:** [docs/ideas/theme-driven-slot-curation.idea.md](../ideas/theme-driven-slot-curation.idea.md)
- **Target Version:** V1

---

## Assumptions

以下為本規格採取並經交叉審閱確認之前置假設：

1. **零新增第三方套件依賴**：維持 `.venv` 現有極簡環境（`numpy`、`opencv-python-headless`、`pillow`），透過 Python 標準庫 `urllib.request` 呼叫 Gemini REST API（`generativelanguage.googleapis.com`），不額外安裝 `google-genai` 或 PyTorch 等大型套件。
2. **API 金鑰安全傳遞**：由環境變數 `GEMINI_API_KEY` 讀取雲端 VLM 金鑰，且**一律透過 HTTP Header `x-goog-api-key` 傳遞**（嚴禁拼入 URL `?key=...` 查詢參數，防止 `urllib.error.HTTPError` 例外訊息洩漏金鑰）。未設定金鑰時，本地高召回初篩（Stage 1A）仍可獨立執行並產出聯絡表；若指定 `--theme` 則於啟動視訊解碼前即刻攔截報錯（Fail-fast）。
3. **100% 向下相容現有 CLI**：不帶 `--theme` 或 `--recall-pool` 執行 `auto_highlight_edit.py --phase 1` 時，維持既有單一評分公式與預設行為不變。
4. **支援「免重跑解碼」重複策展**：Stage 1A（硬體解碼抽樣＋產出聯絡表）與 Stage 1B（VLM 讀聯絡表開槽位＋生成草稿檔）可一鍵串聯執行，也可針對已產出的 JSON 與聯絡表單獨重跑 Stage 1B，讓調整主題描述只需約 10～15 秒。
5. **不修改 `cinematic_render_engine.py`**：V1 僅產出完全符合現有 `cinematic_render_engine.py` 時間軸、字幕與音量契約的 `projects/<theme_id>_draft.py`，算圖引擎本身零改動。

---

## Objective

### 解決什麼問題與為何而做
目前 `auto_highlight_edit.py` 在 Phase 1 採用固定權重（60% 全畫面靜止穩定度 + 20% 全圖平均清晰度 + 20% HSV 色彩飽和度），在任何人或 AI 看到縮圖前就將每支影片壓縮為 1～2 段。這導致旅遊／紀實素材中極具敘事價值的鏡頭——如**霧雨／雪景等低飽和氛圍、淺景深特寫（背景散景拉低全圖清晰度）、職人手作或旅伴互動（局部快速動作拉低光流穩定度）**——在初篩階段即遭淘汰（前置漏殺）。

本功能建立一套**「看菜點菜」式兩階段高召回槽位策展管線**：
1. **Stage 1A（本地多路高召回初篩）**：利用 Apple Silicon 硬體解碼串流逐幀提取特徵，將「鏡頭手震（外圍邊框高頻 `jerk`）」與「畫面中央局部運動」分離、改用局部高分位清晰度保護淺景深主體、移除低飽和度懲罰、遮罩頭尾 `0.5s` 開關機按鍵雜訊，並依啟動門檻從三條特徵通道（`scenic_stable` 空景穩定、`action_focus` 穩鏡局部動作、`audio_moment` 現場音突顯峰值）挑選 1～4 段不重疊候選，產出帶確定性 `#ID` 清單的 `filmstrip`（首／中／尾三聯格）縮圖聯絡表。
2. **Stage 1B（VLM 盤點素材與動態槽位策展）**：接收使用者輸入的一至兩句自然語言主題（如 `"霧雨戶隱神社、古杉神木與手打蕎麥職人，靜謐慢節奏"`）與聯絡表圖片，由 Gemini Vision **先盤點實際拍到的素材內容**，再動態歸納出 4～6 個「確保有片可填」的敘事分鏡槽位（Story Slots），選入精彩片段、標註淘汰穿幫／重複過場原因，套用時間軸字幕保護區與音量防呆夾限後，生成可執行的 `projects/<theme_id>_draft.py`。

### 目標使用者與核心流程
- **使用者**：使用 macOS Apple Silicon 剪輯個人旅遊／生活紀實微電影（16:9）與短影音（9:16 Reels / Shorts）的創作者。
- **使用體驗**：輸入一句主題詞 → 1 分鐘內完成本地高召回抽樣＋雲端分鏡槽位配對 → 直接執行 `--preview` 觀看無撞字、無爆音且具起承轉合的初剪預覽，再微調細節與音樂對拍。

---

## Tech Stack

- **OS / 硬體**：macOS（Apple Silicon，`videotoolbox` 硬體加速解碼／編碼）
- **Python**：`3.14.4`（專案 `.venv/bin/python`）
- **核心依賴（既有 `.venv`，不新增第三方套件）**：
  - `numpy==2.5.5`
  - `opencv-python-headless==5.1.0.95`
  - `pillow==13.0.0`
- **多媒體工具**：Homebrew `ffmpeg 9.0.2` / `ffprobe`
- **雲端多模態模型**：Google Gemini REST API（預設模型 `gemini-2.5-flash`，可透過 `--vlm-model` 覆寫，使用 HTTP Header `x-goog-api-key` 與 `responseMimeType="application/json"` 結構化輸出，透過標準庫 `urllib.request` 呼叫）

---

## Commands

```bash
# 1. 一鍵執行 Stage 1A（多路高召回初篩 + 三聯格聯絡表）+ Stage 1B（VLM 主題槽位策展 + 生成主題草稿檔）
#    --format 預設為 auto（依過半數影片寬高比自動判定 landscape 或 reel，亦可手動覆寫）
GEMINI_API_KEY="..." .venv/bin/python auto_highlight_edit.py --phase 1 \
  --source "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/10-30/戶隱神社影片素材" \
  --theme "霧雨戶隱神社、千年杉並木與手打蕎麥職人，靜謐慢節奏雙樂章" \
  --theme-id "togakushi_2026" \
  --format auto \
  --json "./recall_togakushi.json" \
  --contact-sheet "./contact_sheets_togakushi"

# 2. 僅執行本地 Stage 1A 多路高召回初篩（離線免 API Key，產出含 candidate_id 與 contact_sheets 清單之 JSON）
.venv/bin/python auto_highlight_edit.py --phase 1 \
  --source "/Volumes/Super SSD/Video/2026/長野白馬村賞楓/10-30/戶隱神社影片素材" \
  --recall-pool \
  --json "./recall_togakushi.json" \
  --contact-sheet "./contact_sheets_togakushi"

# 3. 僅重跑 Stage 1B VLM 主題策展（免重新解碼影片，10~15 秒內更換主題詞或目標片長）
GEMINI_API_KEY="..." .venv/bin/python theme_slot_curator.py \
  --json "./recall_togakushi.json" \
  --contact-sheet "./contact_sheets_togakushi" \
  --theme "霧雨古剎參拜與職人手打蕎麥刀工特寫" \
  --theme-id "togakushi_2026" \
  --format auto \
  --target-duration 70 \
  --out-json "./curated_togakushi.json" \
  --out-project "./projects/togakushi_2026_draft.py"

# 4. 針對自動產出的主題草稿檔執行 720p 秒級快速預覽（既有引擎能力）
.venv/bin/python projects/togakushi_2026_draft.py --edition short --preview --no-music

# 5. 執行單元測試與整合煙霧測試（Python 內建 unittest）
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

---

## Project Structure

```text
reelcraft/
├── auto_highlight_edit.py                  # [修改] 新增串流多路高召回特徵計算 (--recall-pool)、聯絡表安全排版與 --theme 串接
├── theme_slot_curator.py                   # [新增] Stage 1B：聯絡表清單對齊、Gemini 單批／兩階段策展、時間軸護欄與 _draft.py 生成器
├── cinematic_render_engine.py              # [不變] 階段二多版本電影感算圖引擎（消費生成的 ThemeProject）
├── projects/
│   ├── theme_template.py                   # [不變] 手動建立主題參考範本
│   └── <theme_id>_draft.py                 # [自動產出] Stage 1B 生成的可執行分鏡初稿（永不覆寫正式 <theme_id>.py）
├── tests/                                  # [新增] 自動化單元測試目錄
│   ├── test_recall_scoring.py              # 測試單幀光流分離、啟動門檻、頭尾 0.5s 遮罩、音訊長度對齊與多路挑選
│   └── test_theme_slot_curator.py          # 測試 Pass 1/Pass 2 分批契約、音量／字幕時間軸護欄與 _draft.py 編譯驗證
└── docs/
    ├── 01-workflow-and-curation.md         # [修改] 同步更新 v2.0 三聯格與主題驅動高召回挑片流程說明
    ├── ideas/
    │   └── theme-driven-slot-curation.idea.md  # 前置概念發散與收斂紀錄
    ├── specs/
    │   └── theme-driven-slot-curation.spec.md  # 本規格文件
    └── plans/
        └── theme-driven-slot-curation.plan.md  # 實作計畫與垂直任務拆解
```

---

## Architecture & Data Contracts

### 1. Stage 1A 多路高召回評分與記憶體串流模型（`auto_highlight_edit.py`）
為避免多進程同時處理長片撐爆記憶體，嚴格採用**「單幀串流純函式 + 1D 時間序列視窗挑選純函式」**兩層設計（不在記憶體囤積整支 `480p` 影格）：

- **邊緣穩定度 vs. 中央前景活躍度（單幀光流拆解）**：
  - 於 `160px` 光流場切出外圍 20% 邊框區（Border Ring）與中央 60% 主體區（Center ROI）。
  - `camera_jerk` 僅由外圍邊框光流向量的幀間變化率計算；平穩橫搖（同向等速位移、低 `camera_jerk`）懲罰係數較原公式降低 65%。
  - `foreground_activity` = `max(0, median(center_mag) - median(border_mag))` 歸一化至 `0–100`，捕捉「相機穩持、畫面中央有手部動作／人物互動」的區間。
- **抗淺景深清晰度（Top-Quartile Sharpness）**：
  - 將單幀灰階畫面切為 `4×4` 網格計算各格 Laplacian 變異數，取前 25% 最清晰網格均值（70% 權重）與全圖均值（30% 權重）合成，避免淺景深散景鏡頭因背景模糊落選。
- **去飽和偏見與曝光安全度（Exposure Guard）**：
  - 高召回模式下**不將低飽和度視為扣分項**；改計算過曝死白（`Y > 248` 比例 `> 35%`）或全黑遮擋（`Y < 12` 比例 `> 65%`）作為曝光懲罰係數。
- **4Hz 音訊突顯包絡與長度對齊（Audio Prominence）**：
  - 若素材含音軌，以 `ffmpeg -vn -ac 1 -ar 8000 -f s16le` 串流計算 4Hz RMS 能量相對於全片中位數基底之突顯度（Prominence，抑制持續恆定高底噪如運動相機風切聲），並強制裁切／補齊長度至 `len(stability)`（消除編封裝 `±1~2` 取樣點誤差）。
- **頭尾 `0.5s` 操作雜訊遮罩（Start/Stop Guard）**：
  - 當原片長度 `>= max(2.5s, window_sec + 1.0s)` 時，滑動視窗掃描與音訊峰值偵測一律避開最前 `0.5s` 與最後 `0.5s`，消除按下／停止錄影鍵的手指喀噠聲與起收手晃動。
- **通道啟動門檻（Activation Thresholds）與回退機制**：
  - 每支素材依片長設定挑選上限 `max_k`（`< 15s`: 2 段、`15–60s`: 3 段、`> 60s`: 4 段，片段最小間距 `2.0s`；若 `--format reel` 且未手動指定 `--window-sec`，視窗預設縮短為 `2.5s`，橫式預設 `3.5s`）。
  - `action_focus` 啟動條件：視窗 `foreground_activity >= 28.0` 且 `camera_stability >= 52.0` 且曝光安全。
  - `audio_moment` 啟動條件：視窗 `audio_prominence >= 30.0` 且 `camera_stability >= 52.0` 且曝光安全。
  - **禁止硬湊假標籤**：純靜態無聲風景片若無任何視窗達 `action_focus` / `audio_moment` 門檻，絕不硬標 `[ACT]` / `[AUD]`，自動將名額退回 `scenic_stable`（且僅收錄 `scenic_stable >= 48.0` 之有效片段）。
- **確定性 `#ID ↔ 聯絡表` 清單與直式防溢位排版**：
  - `SegmentPick` 新增具預設值的 `candidate_id: int = 0`、`lane: str = "default"`、`audio_score: float = 0.0`。
  - `generate_contact_sheets()` 產圖前先清理目標目錄舊有的 `contact_sheet_*.jpg` 防止殘留誤讀，並回傳清單寫入 JSON 頂層 `"contact_sheets": [{"sheet_file": "contact_sheet_01.jpg", "candidate_ids": [1, ..., 16]}]`。
  - 針對 9:16 直式三聯格（寬度僅 `484px`），標題自動切換為精簡格式（如 `#01[ACT] IMG_5450.MOV 11.0-14.5s S:88 V:74`，控制在 `<= 46` 字元），確保絕不超出右邊界。

### 2. Stage 1B VLM 單批與兩階段策展契約（`theme_slot_curator.py`）

- **單批模式（聯絡表張數 `<= 4` 張）**：單次將壓縮後之聯絡表 JPEG（長邊 `<= 2048px`、JPEG quality `82`）與全域候選時間軸摘要表送入 Gemini Vision，直接回傳最終策展 JSON。
- **兩階段分批模式（聯絡表張數 `> 4` 張）**：
  1. **Pass 1（逐批視覺篩選與打標，每批最多 4 張圖片）**：僅傳送該批圖片與對應 `candidate_ids` 摘要表，回傳中間 Schema：
     ```json
     {
       "kept_candidates": [
         {
           "candidate_id": 5,
           "visual_summary": "朱紅隨神門正面對稱定鏡，雨霧森林背景乾淨無路人",
           "suggested_role": "opening|transit|main_scenic|craft_action|human_moment|closing",
           "recommend_zoom": true,
           "recommend_ambient": null,
           "caption_hint": "隨神門 · 奧社參道  |  ZUISHINMON GATE"
         }
       ],
       "rejected_candidates": [
         { "candidate_id": 1, "reason": "畫面下方雙手舉手機穿幫" }
       ]
     }
     ```
  2. **Pass 2（全局看菜開槽位彙整，純文字結構化呼叫）**：不重傳全部圖片，將使用者 `--theme`、目標片長與所有批次通過之 `kept_candidates` 視覺摘要與拍攝時間彙整送入模型，產出與單批模式完全一致的最終策展 JSON：

```json
{
  "title_main": "戶隱神社 · 霧雨神木與手打蕎麥",
  "title_sub": "TOGAKUSHI SHRINE  |  NAGANO, JAPAN",
  "outro_text": "TOGAKUSHI, NAGANO  ·  2026",
  "slots": [
    {
      "slot_id": "opening_atmosphere",
      "slot_name": "霧雨參道序幕",
      "slot_transition": "fade",
      "rationale": "以古木鳥居與雨霧步道建立靜謐冷調開場",
      "picks": [
        {
          "candidate_id": 2,
          "role_note": "步入奧社大鳥居，構圖對稱穩定",
          "recommend_zoom": true,
          "recommend_ambient": null,
          "caption": null
        },
        {
          "candidate_id": 5,
          "role_note": "隨神門正面定鏡",
          "recommend_zoom": true,
          "recommend_ambient": null,
          "caption": "隨神門 · 奧社參道  |  ZUISHINMON GATE"
        }
      ]
    }
  ],
  "rejected_notable": [
    {
      "candidate_id": 1,
      "reason": "畫面下方出現雙手舉手機拍照穿幫"
    }
  ]
}
```

### 3. Stage 1B 生成 `_draft.py` 之安全轉譯護欄（與 `cinematic_render_engine.py` 契約對齊）

1. **原音倍率 `recommend_ambient` 防爆音正規化**：
   - `None` → 不輸出 `ambient`（沿用 `EditionSpec.ambient_volume`）。
   - 數值 `<= 0.0` → 轉為 `mute=True`、`ambient=None`。
   - 數值 `1.0 < val <= 100.0`（VLM 誤傳百分比整數如 `40`）→ 自動除以 `100.0` 轉為 `0.40` 並記錄警告。
   - 正值一律夾限於 `[0.05, 1.0]`；非數值或 `> 100.0` 異常值安全降級為 `None`。
2. **時間軸字幕保護區（Timeline Safe Zone）與動態 `cap_dur`**：
   - 依序模擬時間軸游標 `timeline_cursor`（扣除轉場重疊秒數：橫式預設 `0.50s`、直式 `0.30s`、`fadeblack` 為 `0.80s`）。
   - **片頭標題保護區**：橫式 `timeline_start < 5.6s`（避開 `title_end=5.5s` 大標題與壓暗層）、直式 `timeline_start < 3.2s`（避開 `3.05s` 大標題）之分鏡一律禁止掛載 `caption`（若該鏡原本有 `caption` 且同槽位下一鏡落在保護區外且無小標，可自動順延至下一鏡）。
   - **片尾落款保護區**：全片最後 1 鏡，或 `timeline_start + 0.25 + cap_dur > total_est_dur - outro_safe_sec`（橫式 `3.0s`、直式 `2.8s`）之分鏡一律禁止掛載 `caption`。
   - **動態秒數夾限**：`clip_dur < 2.6s` 之短鏡不掛小標；其餘動態計算 `cap_dur = round(min(4.0, max(1.8, clip_dur - 0.8)), 1)`，絕不溢入下一鏡。
3. **確定性轉場（`trans`）映射規則**：
   - 全片第 1 鏡固定 `trans="none"`。
   - 第 2 個槽位起之槽位首鏡：若 `slot_transition == "fadeblack"` 則輸出 `trans="fadeblack", trans_dur=0.8`，否則輸出 `trans="fade"`。
   - 同一槽位內：若前一鏡與當前鏡皆為 `lane == "action_focus"`（如連續手作刀工分鏡），預設硬切 `trans="none"` 保持動作俐落感；其餘預設 `trans="fade"`。
4. **預設片長與 `theme_id` 邊界**：
   - `--format {auto,landscape,reel}` 預設為 `auto`；當未指定 `--target-duration` 時，橫式預設軟目標為 `70.0s`（約 10～16 鏡）、直式 Reel 預設軟目標為 `32.0s`（約 8～13 鏡）。若不重複有效候選總長低於目標秒數，嚴格以「不重複選取 `candidate_id`」為優先，不強湊秒數。
   - 未指定 `--theme-id` 時，將來源資料夾名稱或主題詞安全正規化為合法檔名識別碼（移除 `/`, `..`, 空白與控制字元，空值退回 `"custom_theme"`）。

---

## Code Style

遵循專案既有模組風格：使用 `@dataclass`、完整型別標註、`pathlib.Path`、繁體中文 Docstring，生成的草稿檔格式須與 `projects/theme_template.py` 一致且可直接執行：

```python
@dataclass
class CuratedClipPick:
    candidate_id: int
    role_note: str
    recommend_zoom: bool = False
    recommend_ambient: Optional[float] = None
    mute: bool = False
    caption: Optional[str] = None


def render_draft_project_py(
    theme_id: str,
    source_dir: Path,
    format_mode: str,
    curation: dict,
    candidates_by_id: dict[int, tuple[dict, dict]],
) -> str:
    """將經驗證與時間軸護欄處理後的槽位策展結果，轉譯為可直接執行 --preview 的 _draft.py 原始碼。"""
    ...
```

自動生成的 `projects/<theme_id>_draft.py` 片段範例（注意前兩鏡時間軸保護區與動態 `cap_dur`）：

```python
SHORT_CLIPS = [
    # ===== Slot 1: 霧雨參道序幕 (以古木鳥居與雨霧步道建立靜謐冷調開場) =====
    # [#02] [STAB] 步入奧社大鳥居，構圖對稱穩定 (0.0s - 4.5s, 片頭保護區不掛小標)
    clip("IMG_5426.MOV", 5.50, 4.50, hdr=True, zoom=True),
    # [#04] [STAB] 參道石階推進 (4.0s - 7.5s, 仍在 5.6s 片頭保護區內，小標自動順延下一鏡)
    clip("DJI_20261030100822_0015_D.MP4", 5.00, 3.50, hdr=False, trans="fade"),
    # [#05] [STAB] 隨神門正面定鏡 (7.0s - 11.5s)
    clip("IMG_5427.MOV", 0.50, 4.50, hdr=True, trans="fade", zoom=True, caption=("隨神門 · 奧社參道  |  ZUISHINMON GATE", 3.7)),
]
```

---

## Testing Strategy

使用 Python 標準庫 `unittest`（存放於 `tests/`），分為三個測試層級：

1. **演算法與串流邊界單元測試（`tests/test_recall_scoring.py`）**：
   - 使用合成 `numpy` 影格與 1D 特徵序列驗證：
     - 外圍靜止但中央具運動之序列以 `lane="action_focus"` 入選；純靜態序列不會因微小雜訊假觸發 `action_focus` 或 `audio_moment`（驗證啟動門檻與回退 `scenic_stable`）。
     - 最前與最後 `0.5s` 的人造劇烈晃動／音訊尖峰被正確遮罩忽略。
     - 低飽和度灰冷色合成畫面在 `--recall-pool` 下不因色彩分數為 0 而落選；淺景深合成畫面的 Top-Quartile 清晰度高於全圖微糊畫面。
     - `align_series_length()` 正確處理音訊與視訊幀數差 `±2` 點之對齊；直式 `484px` 聯絡表標題長度不溢位且舊 `contact_sheet_*.jpg` 被正確清理。
2. **策展契約、護欄與程式碼生成測試（`tests/test_theme_slot_curator.py`）**：
   - Mock `urllib.request.urlopen` 驗證：
     - 請求使用 `x-goog-api-key` Header 且 URL 不含金鑰字串。
     - `<= 4` 張聯絡表走單批請求；`> 4` 張（如 6 張）走 Pass 1 逐批篩選 + Pass 2 純文字全局開槽位。
     - `recommend_ambient` 傳入 `40`、`-1`、`0`、`"loud"`、`0.35` 時分別正確轉為 `0.40`、`mute=True`、`mute=True`、`None`、`0.35`。
     - 橫式前 `5.6s` 與尾端 `3.0s` 時間軸保護區正確抑制／順延 `caption`，且短鏡 `cap_dur` 正確夾限。
     - 產出的 `<theme_id>_draft.py` 通過 `compile(..., "<draft>", "exec")` 且匯入後 `PROJECT` 為合法 `ThemeProject` 實例。
3. **真實素材與合成端到端驗收**：
   - 合成測試短片完整跑通 `--phase 1 --theme` 至 `--preview --no-music` 輸出預覽 MP4。

---

## Boundaries

- **Always do（必須遵守）：**
  - 在提交修改前執行 `.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v` 確認測試全數通過。
  - 自動生成的專案檔預設固定寫入 `projects/<theme_id>_draft.py`（若指定 `--out-project` 指向已存在的非 `_draft.py` 檔案且未帶 `--overwrite`，必須拒絕覆寫）。
  - 透過 HTTP Header `x-goog-api-key` 傳遞 API Key，並於錯誤處理中確保不印出敏感 Header。
  - 對 VLM 回傳的 `candidate_id`、`recommend_ambient`、字幕時間軸保護區與字串跳脫做嚴格防呆檢查。
  - 保留所有原始影片素材唯讀（Read-only），絕不修改 `--source` 目錄內任何檔案。
- **Ask first（須先詢問）：**
  - 新增任何 `.venv` 第三方套件依賴。
  - 修改 `cinematic_render_engine.py` 的公開介面或預設算圖行為。
  - 變更既有 `phase1_analysis.json` 既有欄位的語意或型別（新增具預設值之欄位與頂層 `contact_sheets` 清單則允許）。
- **Never do（嚴格禁止）：**
  - 將 `GEMINI_API_KEY` 硬編碼於程式碼、拼入 URL Query String 或寫入紀錄檔／Git。
  - 在未收到使用者指定 `--theme` 時擅自發送任何雲端網路請求。
  - 在記憶體內一次囤積整支長片的解碼影格陣列，或將原始影片上傳至外部 API。

---

## Success Criteria

當滿足以下全部可驗證條件時，V1 視為完成：

1. **高召回遺珠捕獲且零假標籤**：在包含「低飽和霧雨／雪景」與「手持穩拍職人手作／互動」的測試集上，`--recall-pool` 正確收錄 `[ACT]` 與低飽和 `[STAB]` 片段；在純靜態無聲測試片上不產生假陽性 `[ACT]` / `[AUD]` 標籤，且頭尾 `0.5s` 按鍵音不誤觸。
2. **確定性對齊與零幻想空槽位**：Stage 1A JSON 內含精準 `candidate_id` 與 `contact_sheets` 對應清單；`theme_slot_curator.py`（含單批與 >4 張兩階段模式）產出的每個槽位皆包含有效且全域不重複的 `candidate_id`。
3. **視覺與音訊契約零碰撞**：生成的 `_draft.py` 嚴格遵守橫／直式片頭大標題與片尾落款字幕保護區、`cap_dur` 動態夾限與 `ambient` `[0.05, 1.0]` 安全範圍，無疊字與爆音風險。
4. **一鍵可算圖銜接**：生成的 `projects/<theme_id>_draft.py` 無須人工改碼即可直接執行 `.venv/bin/python projects/<theme_id>_draft.py --edition short --preview --no-music` 並成功輸出預覽影片。
5. **執行效率與成本**：Stage 1B（針對 ≤ 4 張聯絡表）單次執行時間 `< 25 秒`，上傳圖片總大小 `< 6 MB`，支援免重跑解碼更換 `--theme` 重生初稿。
6. **測試與相容性**：`tests/` 下所有單元測試通過，直式／橫式聯絡表標題無溢位、舊圖自動清理，且舊版不帶 `--recall-pool` / `--theme` 的 CLI 行為完全不變。

---

## Out of Scope (Deferred)

- **360p 代理影片（Proxy Video）上傳 VLM 動態切點** —— 轉檔與長影音 Token 成本高，待 V1 驗證三聯格靜態縮圖極限後再評估二階段秒數精修。
- **自動配樂挑選與 `beat_anchor` 自動對拍填入** —— 選曲與節奏踩點維持交由既有 `--detect-beats` 與人工微調。
- **自動多版本（Edition A / B / C 長片版）同時生成** —— V1 專注產出 `short` 版本分鏡初稿。
- **自動裁切穿幫區域（Auto `base_scale` + `pan_x/pan_y` 修圖）** —— V1 遇到穿幫以剔除或換段為主。
- **本地端離線 VLM / CLIP 模型整合** —— 避免引入數 GB 模型權重與複雜依賴。

---

## Resolved Design Decisions

1. **預設初稿片長（`--target-duration`）**：依 `--format`（預設 `auto`）自動設定軟目標——橫式 `landscape` 預設 `70.0s`（約 10～16 鏡）、直式 `reel` 預設 `32.0s`（約 8～13 鏡），不重複有效候選不足時不強湊秒數。
2. **同一槽位內排序**：預設強制依拍攝時間 `creation_epoch`（同檔依 `start`）升冪排列；提供 `--allow-vlm-reorder` 選用開關。
3. **預設 VLM 模型**：預設採用 `gemini-2.5-flash`，可透過 `--vlm-model` 切換。
