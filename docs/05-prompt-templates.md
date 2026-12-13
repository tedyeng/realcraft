# 05. 未來新旅程「一鍵開工」萬用提示詞範本庫（Reusable Prompt Templates）

當您結束下一趟旅程、將手機（iPhone `.MOV`）與相機（DJI / Sony / GoPro `.MP4`）素材放進外接 SSD 後，只需開啟本專案資料夾，直接複製以下對應範本（修改【括號】內資訊）貼上即可。

---

## 範本零（v2.2 推薦）：一句話全自動「挑片 → 雙重自審精修 → 4K 紀錄片 ＋ Reel」閉環開工

適用情境：已設定好專案 `.env` 的 `GEMINI_API_KEY`，希望 Agent 自動完成橫／直式素材分流、聲學曲庫挑歌（不與前作重複）、聯絡表排雷、`--preflight`、`--preview --review` 雲端與本地雙重自我審查修正，最後一次交付無穿幫的 4K 紀錄片、9:16 Reel、封面縮圖與 YouTube 章節。

```text
用這個【景點名稱】的素材：'【/Volumes/<ExternalSSD>/Video/<TripFolder>】'
幫我製作一部旅遊紀錄影片和一部 Reel（若無直式素材則僅做橫式紀錄片），配樂不要跟之前重複。
```

*(Agent 將自動執行 `travel-video-edit` 五階段閉環流程：先在 `5Mbps` 預覽版完成 Gemini API 連續影音審片 ＋ 全鏡首/中/尾抽幀複核，修除所有動態穿幫、斷句與疊影後，才輸出最終 4K 成品至 `~/Movies/`；若為戶外健行／跑步並附帶 `.gpx` 檔，亦可一併套用 `outdoor_hud` 片頭、對話字幕與 4K GPX 軌跡片尾。)*

---

## 範本一：新增影片主題並製作「80–95 秒終極電影版（Director's Cut）」（人工確認分鏡模式）

適用情境：剛匯入新旅程素材，想先進行智慧分析、縮圖排雷，建立專屬主題檔 `projects/<theme_name>.py` 與 `docs/themes/<theme_name>.md`，並產出節奏最緊湊的 4K + 720p 終極電影版。

```text
請套用我的 travel-video-edit 技能與 docs/ 內的標準流程，為這趟新旅程建立專屬主題檔 `projects/【theme_id】.py` 與 `docs/themes/【theme_id】.md`，並分兩階段製作「終極電影版」短片：

【主題基本設定】
- 主題代號（theme_id）：【例如：kamikochi_2026】
- 原始素材資料夾：【/Volumes/<ExternalSSD>/Video/<TripFolder>】
- 片頭主標（明朝體 124px）：【主標題，例如：上高地 · 梓川秋色】
- 片頭副標（Helvetica Neue Bold 48px）：【KAMIKOCHI, NAGANO  |  1,500M】
- 底部黑邊地點小標：【河童橋  |  KAPPA BRIDGE】、【大正池  |  TAISHO POND】
- 片尾落款 Outro：【KAMIKOCHI, NAGANO  ·  NOVEMBER 2026】
- 配樂設定：【預設從 ~/Music/audiojungle 挑選適合的輕快旅遊配樂（原音保留 8%）；若填「無」則不加背景音樂，100% 保留原始環境音】
- 輸出資料夾與檔名前綴：【預設輸出至 ~/Movies/（可透過 --output-dir 自訂），檔名前綴如：2026_上高地賞楓_終極電影版（同時輸出 4K 與 720p）】

【階段一要求（請先執行並停下來讓我確認）】
1. 執行 `auto_highlight_edit.py --phase 1` 唯讀掃描素材，以 UTC creation_time 排序（若相機未改時區請先抽檢畫面確認真實時間軸），並加上 `--contact-sheet` 產出縮圖聯絡表。
2. 檢視縮圖聯絡表：剔除手部舉手機／相機穿幫畫面、精簡重複交通過場鏡頭（保留具故事性的人物互動）。
3. 列出預計總長控制在 80～95 秒的精剪分鏡清單與時間軸讓我確認，等我確認後再寫入 `projects/【theme_id】.py` 並呼叫 `cinematic_render_engine.py` 算圖。
```

---

## 範本二：一鍵擴充該主題的「三種長片版本（3 分鐘 / 5 分鐘雙樂章 / 8 分鐘 Slow TV）」

適用情境：完成 80–95 秒精剪版後，想進一步深度挖掘長片素材，在同一主題檔 `projects/<theme_id>.py` 中擴充 `A`、`B`、`C` 三種長片版本。

```text
請參考 `cinematic_render_engine.py` 與 `docs/03-cinematic-design-and-editions.md`，對目前主題的素材執行 `auto_highlight_edit.py --phase 1 --multi-pool --contact-sheet` 進行多段深度高光掃描（產出縮圖聯絡表 100% 剔除手部穿幫鏡頭），將以下三個長片版本加入 `projects/【theme_id】.py`，並使用共用片段快取依序算圖輸出 4K 與 720p：

1. 【方案 A：約 3～3.5 分鐘完整敘事微電影版】（約 45 段分鏡，輕快雙曲無縫串接 + 8% 原音）
2. 【方案 B：約 5 分鐘雙樂章「動靜交織」紀實版】（約 60 段分鏡，上半場輕快啟程 → 中場 5 秒純現場環境音留白與第二章字卡 → 下半場民謠與大提琴鋼琴史詩收尾 + 12% 原音）
3. 【方案 C：約 7.5～8 分鐘沉浸式家庭完整紀念版 Slow TV】（約 70 段 6～8.5 秒舒展長鏡頭 + 5 大章節進度小標 + 四曲溫暖串接 + 16% 現場原音）
```

---

## 範本三：一鍵產出該主題的「YouTube 標題說明 ＋ 自動章節 ＋ 1920×1080 專屬縮圖」

適用情境：影片算圖完成後，準備上傳 YouTube，需要整套文案、精準到秒的進度條章節與高點擊率封面縮圖，並歸檔至 `docs/themes/<theme_id>.md`。

```text
請參考 `docs/04-youtube-publishing-and-thumbnails.md`，針對 `projects/【theme_id】.py` 已完成的各個版本：

1. 分別撰寫可直接複製的 YouTube 標題建議、影片說明文案、Hashtags，並根據實際分鏡秒數計算精準的 YouTube 自動章節時間軸（00:00 起），同時將文案歸檔至 `docs/themes/【theme_id】.md`。
2. 在 `projects/【theme_id】.py` 的 `thumbnails` 清單中為每個版本定義一張 1920×1080 滿版 16:9（無上下黑邊、檔案小於 2MB）的 YouTube 高畫質縮圖並執行 `--only-thumbnails` 輸出至預設輸出目錄（`~/Movies/`，或透過 `--output-dir` 指定）：
   - 套用左下暗角漸層（Gradient Scrim）、左上版本膠囊徽章、主副標題與英文落款（避開右下角時間標籤區）。
   - 主題文字統一為：【在此填寫縮圖主標題】。
   - 生成後請務必實際檢視縮圖，若天空或背景有隔窗反光點等微小瑕疵，請在 `ThumbnailSpec` 的 `inpaint_spots` 加入座標自動修除。
```

---

## 範本四：4 秒極速無損更換配樂或調整原音比例

適用情境：對畫面剪輯很滿意，只想試聽另一首配樂或調大／調小現場環境音。

```text
畫面完全不用重算，請直接用 ffmpeg -c:v copy 視訊無損直拷的方式，幫我把 `~/Movies/【某支已完成的 4K 影片】` 換成 `~/Music/audiojungle` 裡的【指定配樂名稱或曲風】，原始環境音比例設為【8% / 15% / 0%】，並同步轉出一份 720p 版本。
```

---

## 範本五：戶外健行／跑步紀實（`outdoor_hud` 片頭 ＋ 對話字幕 ＋ 4K GPX 軌跡片尾）

適用情境：登山縱走、城市路跑或河濱散步影片，擁有 Garmin `.gpx` 軌跡檔與現場好友對話，想套用戶外數據 HUD 片頭、繁中對話字幕與動態軌跡地圖結尾。

```text
請用這趟戶外活動的影音素材：'【/Volumes/<ExternalSSD>/Video/<TripFolder>】'
與 Garmin GPX 軌跡檔：'【/path/to/activity.gpx】'
幫我建立專案 `projects/【theme_id】.py` 與片尾設定檔 `projects/【theme_id】_gpx.json`：

1. 片頭採用 `title_style="outdoor_hud"`，並填入距離、總爬升與最高海拔等 `title_stats`。
2. 保留精彩現場對話與自然鳥鳴（設定 `audio_ramp_sec=0.50` 與適當 `bgm_duck_ratio`／單鏡 `duck_bgm`），並在 `EditionSpec.subtitles` 補上繁體中文對話字幕。
3. 使用 `reelcraft gpx --gpx ... --config projects/【theme_id】_gpx.json` 產出 4K GPX 地圖片尾，串接至 `custom_outro_video`。
4. 走完 `--preflight` 與 `--preview --review` 雙重自審確認無穿幫與斷句後，輸出最終 4K 成片與縮圖。
```

---

## 範本六：4K 2.5D 視差微網站 Showcase ＋ 序章片頭錄影（`reelcraft parallax`）

適用情境：針對具備明顯前／中／遠景層次的攝影照片或 RAW 素材（`.ARW` / `.DNG`），建立可捲動互動的 2.5D 視差微網站並錄製成 4K60 影片，獨立發布或作為正片的 `custom_intro_video`。

```text
請參考 `projects/hakuba_sanzan_parallax.json` 與 `reelcraft parallax` 指令，為以下素材建立 2.5D 視差微網站並錄製 4K60 影片：
- 素材資料夾：'【/path/to/photos_or_layers】'
- 專案設定檔：`projects/【theme_id】_parallax.json`
- 輸出展覽目錄：`./showcase/【slug】`

請執行：
1. 若有前景去背圖層需求，使用 `reelcraft parallax key`（`magenta` 或 `bluesky` 模式）去背修邊。
2. 撰寫 `projects/【theme_id】_parallax.json`，並以 `reelcraft parallax build` 建置網站，再用 `reelcraft parallax contrast` 確認文字框符合 WCAG 2.1 對比標準。
3. 使用 `reelcraft parallax record --bgm auto --resolution 4k` 錄製對齊配樂自然尾音的 4K60 視差展示影片（預設輸出至 `~/Movies/`，支援 `--output-dir` 或 `--out` 自訂路徑）；若要串接至主片 `EditionSpec.custom_intro_video`，請改用 `--clean-ui --bgm none` 錄製潔淨靜音序章避免重複疊加按鈕與配樂。
```
