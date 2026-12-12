# 04. YouTube 發布文案、自動章節與高點擊率縮圖製作指南（YouTube Publishing & Thumbnails）

本文件彙整通用旅遊微電影的 **YouTube 標題結構、SEO 說明文案、自動章節時間軸（Chapters）計算公式**，以及透過 `cinematic_render_engine.py`（`ThumbnailSpec`）**自動生成 1920×1080 滿版 16:9 YouTube 縮圖並修除畫面瑕疵**的完整規範。

---

## 一、YouTube 高點擊率縮圖（1920×1080 滿版 16:9）設計規範

### 1. 為什麼 YouTube 縮圖不加 2.39:1 上下黑邊？
影片正片使用 2.39:1 上下黑邊能營造院線電影感，但在 YouTube 首頁與手機推薦列表中，縮圖若帶上下黑邊會浪費 25% 的視覺面積。因此 `cinematic_render_engine.py` 的 `render_thumbnails()` 一律從原始 4K 素材重新擷取 **1920×1080 全滿版 16:9** 畫面。

### 2. 視覺層次與安全區（Safe Zone）五原則
1. **色彩強化**：縮圖比正片需要更高一點的視覺衝擊力，擷取時自動套用 `eq=contrast=1.10:saturation=1.16,colorbalance=rs=-0.01:bs=0.02:rh=0.03:bh=-0.02`。
2. **左下對角暗角漸層（Gradient Scrim）**：在畫面下半部（`y > 42%`）與左側（`x < 62%`）疊加柔和深藍黑漸層（`rgba(8, 12, 18, alpha)`），既讓左下角大字 100% 清晰跳出，又完全保留右上角天空與主景的透亮感。
3. **左上角版本膠囊徽章（Pill Badge）**：於 `(x=76, y=68)` 繪製圓角半透明深色膠囊框（邊框 `3px` 採用主題強調色 `accent_rgba`，如初雪冰藍 `(145, 220, 255, 255)` 或秋葉暖金 `(255, 206, 92, 255)`），標示 `4K 60P · 版本定位`。
4. **左下角三層排版**：
   - 主標題（`114px`，明朝體 `use_mincho=True` 或冬青黑體 `use_mincho=False`，純白＋高斯模糊黑影）
   - 副標題（`50px`，冬青黑體，左側加 `10px` 寬主題色垂直飾條，文字採用主題強調色）
   - 英文落款（`30px`，`Helvetica Neue Bold`，寬字距 `6px`）
5. **避開右下角 YouTube 時間戳遮擋區**：所有重要文字控制在 `x < 1400`、`y < 970`，絕不放進右下角，避免被 YouTube 的片長黑底標籤蓋住。

### 3. OpenCV `cv2.inpaint` 自動修除縮圖天空反光點
針對隔著車窗或展望台玻璃拍攝的遠景鏡頭，滿版 16:9 縮圖未蓋上黑邊時，天空角落可能露出微小室內燈光反光點。只需在 `ThumbnailSpec` 中指定 `inpaint_spots=[(x, y, radius), ...]`，引擎即會自動透過 OpenCV Telea 演算法無痕修除：
```python
ThumbnailSpec(
    output_filename="YT縮圖_4_方案C_8分鐘完整紀念版.jpg",
    src_file="DJI_0013.MP4",
    timestamp=5.0,
    hdr=False,
    badge="4K 60P  ·  SLOW TV 完整全紀錄",
    main_title="主題全紀錄標題",
    sub_title="副標題描述",
    en_footer="LOCATION  ·  MONTH YEAR",
    use_mincho=False,
    crop_sky=True,
    inpaint_spots=[(1130, 114, 22), (1195, 118, 22), (1415, 128, 20)],
)
```
儲存時設定 `JPEG quality=94, optimize=True`，檔案大小約 `450 KB～650 KB`，遠低於 YouTube 的 **2 MB** 上限且畫質極致銳利。

### 4. WCAG 2.1 像素對比度自動預檢（v2.4.0 `reelcraft/contrast.py`）
為避免亮部天空、反光水面或高頻背景造成縮圖標題難以閱讀，`render_thumbnails()` 在產出橫式 YouTube 縮圖與直式 Reels 封面時，會自動對文字安全區執行**非阻塞像素級對比預檢**並於終端機輸出 `[對比預檢] PASS / WARN` 報告：
- **一般文字預設門檻**：整體中位數對比 `median >= 4.5`、3×2 網格最差區域 `cell_min >= 4.0`、第 15 百分位 `p15 >= 3.8`、末行底部 22% `last_line >= 4.0`、背景相對亮度標準差 `bg_std <= 0.20`。
- **大字體（`large_text=True`）門檻**：`median >= 3.0`、`cell_min >= 2.8`、`p15 >= 2.6`、`last_line >= 2.8`、`bg_std <= 0.24`。
- **獨立 CLI 抽檢**：亦可用以下指令檢查任意截圖或底圖之特定文字框：
  ```bash
  .venv/bin/reelcraft parallax contrast --image /path/to/frame.png --box 40,60,640,320 --text-rgb 244,240,232 --large-text
  ```

---

## 二、YouTube 自動章節時間軸（Chapters）精準計算規則

YouTube 規定說明欄內的章節時間軸必須符合以下條件，播放進度條才會自動分段：
1. 第一個章節必須是 **`00:00`**。
2. 全片至少要有 **3 個以上** 按時間遞增的章節。
3. 每個章節長度至少 **10 秒** 以上。

### 考慮 `0.5s` 場景轉場（`xfade`）的精準時間軸公式
在 `cinematic_render_engine.py` 中，同場景硬切（`trans="none"`）不會減少總秒數，但每經過一次跨場景轉場（`trans="fade"` 或 `"fadeblack"`），後續片段的起始時間會**往前平移 `0.5 秒`**（即 `SCENE_XFADE_SEC`）：

$$T_{\text{start}}(k) = \sum_{i < k} \text{dur}_i - 0.5 \times N_{\text{xfade}}(i \le k)$$

執行 `python projects/<theme_name>.py` 時，終端機會自動印出每個底部黑邊章節小標的精準出現秒數，可直接取整數秒填入 YouTube 說明欄。

---

## 三、通用 YouTube 標題與說明文案結構範本

```text
【標題結構】
【4K 60p <版本定位>】<主標題> · <意境副標>｜<國家/地區><主題關鍵字>：<核心視覺亮點> (<英文地名>)

【說明欄結構】
<第 1 段：季節、地點與視覺反差開場白（約 2–3 句）>
<第 2 段：路線爬升或敘事脈絡簡介，點出本版本（如 83秒精華 / 3分鐘敘事 / 5分鐘雙樂章 / 8分鐘 Slow TV）的剪輯與配樂特色>

⏱ 章節時間軸 (Chapters)
00:00 序幕：<起點場景>
00:XX <第一章／第一地標>
01:XX <第二章／核心主景>
...
XX:XX 終章：<片尾大景或縮時>

📍 拍攝地點：<完整地點與路線海拔資訊>
📅 拍攝時間：<YYYY 年 MM 月 DD 日>
🎬 畫質規格：4K UHD (3840×2160) 60fps | 2.39:1 Cinematic Letterbox

#<地點標籤1> #<主題標籤2> #<區域標籤3> #<英文標籤1> #<英文標籤2> #4K60fps
```

> 具體主題範例（如「2026 白馬八方池賞雪／賞楓」四版本完整 YouTube 文案與章節）請參考 **[docs/themes/hakuba_happo_2026.md](./themes/hakuba_happo_2026.md)**。
