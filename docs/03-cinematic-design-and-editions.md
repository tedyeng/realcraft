# 03. 電影感視覺包裝、四種片長敘事架構與配樂混音設計（Cinematic Direction & Sound Design）

本文件記錄通用旅遊微電影引擎（`cinematic_render_engine.py`）的**電影感視覺五件套、濾鏡順序、曝光平衡、四種片長敘事架構（`short` / `A` / `B` / `C`）與專業混音規範**。

---

## 一、電影感視覺五件套與濾鏡順序鐵律

在最終合成階段，視訊濾鏡的**先後順序**直接決定畫面質感與黑邊純淨度：

```text
[v_merged]
  1. 電影感調色：eq=contrast=1.07:saturation=1.08,colorbalance=rs=-0.02:bs=0.03:rh=0.03:bh=-0.02
  2. 35mm 底片顆粒：noise=alls=3:allf=t+u
  3. 2.39:1 院線純黑遮幅：drawbox=x=0:y=0:w=3840:h=276:color=black:t=fill,drawbox=x=0:y=1884:w=3840:h=276:color=black:t=fill
  4. 首尾黑場漸變：fade=t=in:st=0:d=1.5,fade=t=out:st=<total-2.8>:d=2.8
[v_base]
  5. 片頭前 5.5s 背景壓暗 25% 圖層疊加 (0.0s~4.5s 壓暗，4.5s~5.5s 漸變恢復)
  6. 片頭雙語大標題疊加 (0.6s~1.6s 淡入，停留至 4.5s，4.5s~5.5s 淡出)
  7. 左下角黑邊內紀錄片地點小標疊加 (y=2002，置中於底部 276px 黑邊內)
  8. 片尾最後 2.8s 極簡置中 Outro 落款疊加 (疊在黑場淡出之上，確保白字不被提早壓暗)
[vout]
```

### 關鍵設計細節
1. **為什麼 2.39:1 遮幅（`drawbox`）必須放在所有縮放裁切與調色顆粒之後？**
   - 若先畫黑邊再做 `noise` 或 `colorbalance`，純黑遮幅會沾染底片噪點與色偏。
   - 若某段鏡頭（如隔窗拍攝的片尾縮時）為了避開右上角反光點而設定了 `base_scale=1.15, crop_down=True`（`crop=3840:2160:(iw-3840)/2:(ih-2160)`），必須在單段預處理完成裁切輸出 `3840×2160` 後，於總合成階段統一疊加上下 `276px` 黑邊，才能確保全片從頭到尾 2.39:1 遮幅 100% 鎖定不消失。
2. **片頭可讀性強化（背景微壓暗 25% ＋ 雙層黑影）**：
   - 第一鏡戶外陽光亮部通常較高，使用 `color=c=black@0.25:s=3840x2160:r=60:d=5.8,format=rgba,fade=t=out:st=4.5:d=1.0:alpha=1` 疊加在背景上，讓前 4.5 秒畫面自然壓暗 25%，使白色明朝主標（124px）與 `Helvetica Neue Bold` 副標（48px）清晰跳出，並於 4.5s～5.5s 標題淡出時同步恢復原本明亮色彩。
3. **左下角地點小標移入底部黑邊正中（`y = 2002`）**：
   - 戶外雪地、水面或亮部背景常會吃掉白色字幕；將紀錄片式地點小標垂直置中於下方 `y=1884～2160` 的純黑遮幅內（`x=150, y=2002`），白字對比度達到 100%，且完全不遮擋實景畫面。
4. **定點遠景／核心主景 `3%` 緩慢數位推進（`zoom=True`）**：
   - 針對定點拍攝的主景倒影或山脈遠景，套用逐幀雙三次插值微推進：
     ```text
     scale=w='trunc(3840*(1.00+0.03*t/DUR)/2)*2':h='trunc(2160*(1.00+0.03*t/DUR)/2)*2':eval=frame:flags=bicubic,crop=3840:2160:(iw-3840)/2:(ih-2160)/2,setsar=1
     ```
   - 賦予定點畫面猶如軌道推進的電影呼吸感，同時避免 FFmpeg `zoompan` 濾鏡常見的整數像素抖動問題。
5. **跨設備曝光落差平衡（`exposure` 參數）**：
   - 運動相機廣角手持片段在逆光時暗部常偏暗，可在分鏡中指定 `exposure="eq=gamma=1.12:brightness=0.03"` 提亮中間調。
   - 手機定點亮部高光較強時，可指定 `exposure="eq=brightness=-0.04"` 微收亮度，讓不同設備硬切或疊化時影調無縫銜接。

---

## 二、剪輯節奏：硬切（Hard Cut）與重大場景轉場混用

取消全片無差別 `0.6s xfade`（避免相近構圖疊出重影與拖泥帶水），改採**紀錄片標準節奏**：
- **同場景相鄰鏡頭（`trans="none"`）**：一律使用 **`concat` 直接硬切（Hard Cut）**，並於單段音軌首尾加上 `0.025s` 微淡入淡出消除接縫爆音。
- **重大場景轉換處**（全片僅 6～8 處）：
  - 空間連續轉換（`trans="fade"`）：使用 **`0.5s fade`**。
  - 章節情緒大幅轉換（`trans="fadeblack"`）：使用 **`0.5s fadeblack`（過黑轉場）**，帶出明顯的章節呼吸感。

---

## 三、四種標準片長版本（Editions）設計規範

在每個主題檔 `projects/<theme_name>.py` 中，可定義最多 4 種不同片長與敘事定位的版本：

| 版本代號 | 建議片長 | 建議分鏡數 | 原音比例 (`ambient_volume`) | 配樂模式 (`bgm_mode`) | 核心定位與剪輯重點 |
|---|---:|---:|---:|---|---|
| **`short`**（終極電影版） | `80–95 秒` | 20–25 段 | **`0.08`** (8%) | `"single"`（單曲擷取） | 節奏最緊湊的預告／社群精華：過場鏡頭縮短至 2.2s，主景高光 4.5s×3，單一連續 8s 縮時收尾 |
| **`A`**（完整敘事版） | `3–3.5 分鐘` | 40–50 段 | **`0.08`** (8%) | `"chain"`（雙曲跨淡串接） | 解鎖長片素材中更多沿途風景與旅伴互動，適合 YouTube 主力觀看 |
| **`B`**（雙樂章紀實版） | `4.5–5.5 分鐘` | 55–65 段 | **`0.12`** (12%) | `"two_chapter"`（雙樂章＋中場 5s 原音留白） | 上半場輕快啟程 → 中場 5s 純現場環境音呼吸留白＋第二章字卡 → 下半場民謠與抒情管弦史詩收尾 |
| **`C`**（家庭完整紀念版） | `7.5–8.5 分鐘` | 65–75 段 | **`0.16`** (16%) | `"chain"`（三至四曲溫暖串接） | Slow TV 沉浸式長鏡頭（每段 6.0～8.5s）＋五大進度章節小標＋15～18 秒片尾大縮時 |

---

## 四、配樂靈活配置、無配樂純原音模式與雙規格輸出標準

- **可自訂配樂路徑與「無背景音樂」自動切換**：
  - 配樂庫目錄預設為 **`~/Music/audiojungle`**（可透過 CLI `--music-dir <路徑>` 自訂）。
  - **若未提供配樂**（例如傳入 `--no-music`、`--music-dir none`、主題檔中 `bgm_tracks=[]` 留空，或指定曲目不存在），系統會**自動停用背景音樂，100% 保留原始影片現場環境音**（含片段間 `acrossfade` 與首尾漸入漸出）。
- **視訊無損直拷換配樂（`-c:v copy`）**：
  當 4K 視訊畫面算圖完成後，若想更換配樂或調整原音比例，**絕對不需重新算圖視訊**。使用 `-map 0:v:0 -map "[aout]" -c:v copy -c:a aac -b:a 320k` 僅需 **3～4 秒** 即可產出全新配樂版且視訊畫質零損耗。
- **雙規格同步交付**：
  1. **4K 旗艦版**：`3840×2160 @ 60fps`、`hevc_videotoolbox -b:v 45M -tag:v hvc1 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709`、`AAC 320kbps 48kHz`、`-movflags +faststart`。
  2. **720p 分享／預覽版**：由 4K 成片透過 `-hwaccel videotoolbox` 硬體解碼與 `scale=1280:720:flags=lanczos` 搭配 `h264_videotoolbox -b:v 6M -profile:v high`、`AAC 192kbps` 轉出，約 8～15 秒即可完成，方便 LINE／手機隨時傳送預覽。

---

## 五、v2.2 實戰精修規範（轉場防疊影、人聲對白混音、雙機位中性銜接與尾音對齊）

1. **密集枝幹與跨特寫一律硬切（`trans="none"`）**：
   - 在櫻花林、樹林等線條極度密集的畫面間，或「人臉／美食特寫 ↔ 風景遠景」切換處，使用 `fade` 會產生半透明枝幹混濁感或人臉浮在風景上的殘影；此類鏡頭一律採用乾淨硬切，`fade` 僅保留給開闊水面／同空間平移或片尾收束。
2. **現場講話原音補強與配樂深度閃避（Reels / Vlog 對話必備）**：
   - iPhone 戶外／室內現場講話平均電平約 `-28～-32 dB`，遠低於商業配樂（`-10～-13 dB`）。需保留講話原音的分鏡應先以 `volumedetect` 量測並設定 `ambient=2.1～3.0`，搭配 `EditionSpec(bgm_duck_ratio=0.18)` 讓說話期間配樂自動退居背景，並務必將切出點收在完整句尾或笑聲尾巴避免「斷句」。
3. **雙機位（DJI 超廣角 vs. iPhone HLG HDR）中性黑階銜接**：
   - 為消除 iPhone 長焦／HDR 轉 SDR 後偶發的暗部偏灰霧感，同時避免過度加暖導致草皮綠意色偏，建議套用中性微調：
     `TELE_GRADE = "eq=contrast=1.04:brightness=-0.01:saturation=1.03"`
4. **成片片長對齊配樂自然收尾和弦（`natural_end_sec`）**：
   - 透過 `music_catalog.py` 查詢具備自然收束尾音（`has_natural_tail=True`）的曲目，將成片總長控制在 `natural_end_sec` 前後 `±1.0s`，讓片尾落款淡出時剛好落在鋼琴或吉他的最後一個延長和弦上，取代生硬的高潮強行淡出。

---

## 六、v2.3.0 多樣化片頭樣板與 `.cube` LUT 雙機位調色

1. **5 種橫式電影感片頭樣板（`ThemeProject.title_style`）**：
   - `classic_center`（預設）：經典中央明朝體雙行置中標題。
   - `outdoor_hud`：左下不對稱戶外探險數據徽章風，支援 `title_badge`、`title_stats=[("DIST", "14.8 KM"), ...]` 與左側漸層壓暗遮罩（保留中右完整人物與山景視野）。
   - `kinetic_watermark`：撞色大字雙層動感風，支援 `title_watermark` 背景巨型浮水印與 `title_accent_rgba` 色條。
   - `magazine_editorial`：日雜生活感邊框特輯風，支援左右刊頭標記與膠囊副標。
   - `vertical_stamp`：日式直書朱印電影風，支援右側直排標題、直書副標與 `title_seal` 紅色落款印章。
2. **`.cube` 3D LUT 雙機位色彩統一（`ThemeProject.lut` / `clip(..., lut=...)`）**：
   - 混剪 Sony 全片幅 Log（S-Log3 / S-Cinetone）與 iPhone HLG HDR 素材時，可於 `ThemeProject(lut="sony_slog3.cube")` 設定全域 LUT 或於單鏡 `clip(..., lut="...")` 指定專屬 `.cube` 檔（支援絕對路徑或相對 `luts/` 目錄）；單鏡傳入 `lut=""` 可覆蓋關閉全域 LUT。
   - 引擎於 `build_clip_vf()` 中固定將 `lut3d=file='...'` 置於 `format=yuv420p` **之前**以保留 10-bit Log 色階深度，並將解析後路徑納入快取鍵雜湊與算圖前 Fail-fast 路徑驗證。

---

## 七、v2.4.0 進階敘事功能（漸進閃避、對話字幕、自訂序章／GPX 片尾）

1. **平滑音量漸進閃避（`audio_ramp_sec`）與單鏡客製閃避比例（`clip(..., duck_bgm=...)`）**：
   - 於 `EditionSpec(audio_ramp_sec=0.50)` 設定配樂閃避與現場音進出之平滑斜坡時間，避免對話或環境聲前後音量突降突升。
   - 單一分鏡可透過 `clip(..., duck_bgm=0.35)` 指定浮點數比例（取代布林開關），為鳥鳴、溪水或輕聲對話微調合適的壓低深度（參考範例：[qilian_wujian_hike_2025.py](../projects/qilian_wujian_hike_2025.py)、[shuangxi_walk_2026.py](../projects/shuangxi_walk_2026.py)）。
2. **繁體中文對話字幕（`EditionSpec.subtitles`）**：
   - 以 `(text, start_sec, end_sec)` 元組清單宣告對白或旁白字幕，引擎會透過 Pillow RGBA 生成緊密透明字幕圖卡（`create_dialogue_subtitle_png`）並精準疊加於對應時間區間，適合健行談笑、街訪或美食心得片段。
3. **自訂序章與 GPX 軌跡片尾串接（`custom_intro_video` / `custom_outro_video`）**：
   - **`custom_intro_video`**：可將 `reelcraft parallax record --bgm none --clean-ui` 生成的 4K 60fps 純電影視差微電影或自訂片頭透過 `custom_intro_trans="fadeblack"`、`custom_intro_trans_dur=0.60` 前置串接至主片；引擎會自動執行等比填滿縮放裁切、為無音軌序章合成靜音流，並自動平移主片時間軸與 YouTube Chapters（可搭配 `custom_intro_skip_title=True` 略過重複的主片大標題）。
   - **`custom_outro_video`**：可串接由 `reelcraft gpx`（`gpx_map_outro.py`）生成之 4K Garmin GPX 動態軌跡地圖片尾（支援 `imperial_palace` / `neihu_heart` 內建 preset 或 `--config <route>_gpx.json` 外部路線設定，含 `hike` 與 `walk` 雙模式）。
