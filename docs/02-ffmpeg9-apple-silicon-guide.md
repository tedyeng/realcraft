# 02. Apple Silicon 硬體加速與 FFmpeg 9.0 避坑指南（Technical & Color Science Guide）

本文件彙整在 macOS Apple Silicon 環境下，使用 Homebrew 版 **FFmpeg 9.0+** 進行多設備 4K 60fps 混剪時的技術陷阱、色彩科學實測數據與最佳實踐方案。

---

## 一、Homebrew FFmpeg 9.0+ 三大相容性差異與替代方案

Homebrew 預設安裝的 `ffmpeg 9.0+` 屬於精簡核心編譯版本，與舊版（FFmpeg 5/6/7）或全功能編譯版有以下三項關鍵差異：

### 1. 已移除 `-filter_complex_script` 參數
- **現象**：使用 `-filter_complex_script filter.txt` 會直接報錯 `Unrecognized option 'filter_complex_script' (exit code 8)`。
- **解法**：直接透過 Python `subprocess.run` 將濾鏡字串傳給 `-filter_complex "<filter_string>"`。macOS 的 `ARG_MAX` 高達 262 KB，即使 70 段分鏡的濾鏡字串也僅約 4 KB，直接傳遞完全不會超限。

### 2. 未編譯 `zscale`（libzimg）→ iPhone HLG (HDR) 轉 Rec.709 最佳公式
iPhone 拍攝的 4K 60fps HDR 影片為 **10-bit BT.2020 HLG (`arib-std-b67`)**，而一般運動相機／單眼多為標準 **Rec.709 (`bt709`)**。
- **嚴重陷阱（切勿未線性化直接接 `tonemap`）**：
  在沒有 `zscale=t=linear` 將 HLG 轉換為線性光的狀況下，若直接執行 `format=gbrpf32le,tonemap=tonemap=hable,colorspace=all=bt709`，`tonemap` 會把非線性的 HLG 信號誤當成線性光壓縮，導致畫面**嚴重過暗**！
  - 實測戶外 HLG 畫面亮度（HSV V 通道 0–255）：
    - 未線性化直接 `tonemap`：`V mean = 57.3, P50 = 57.0, P95 = 76.0`（畫面死黑）
    - 使用 `colorspace` 直接轉換：`V mean = 169.5, P50 = 168.0, P95 = 236.0`（亮度自然）
    - 對照組相機 Rec.709 原片：`V mean = 130.2, P50 = 134.0, P95 = 235.0`
- **驗證最佳轉換公式**：
  由於 HLG（Hybrid Log-Gamma）本身即具備與 SDR gamma 相容的曲線特性，只需透過內建 `colorspace` 將色域與矩陣由 `bt2020` 精確轉換為 `bt709`，並以 `eq` 微收 gamma 與提升飽和度即可完美對齊相機的 Rec.709 影調：
  ```text
  colorspace=all=bt709:iall=bt2020:fast=0,eq=gamma=0.92:saturation=1.10,format=yuv420p
  ```

### 3. 未編譯 `drawtext`（libfreetype / libharfbuzz）→ Pillow 4K 透明圖卡疊加架構
- **現象**：精簡版 FFmpeg 無 `drawtext` 濾鏡，無法直接由 FFmpeg 渲染文字。
- **更優解法（Pillow RGBA 圖卡 + FFmpeg `overlay`）**：
  改用 Python `Pillow` 直接載入 macOS 系統字型繪製 `3840×2160` 透明背景 PNG，不僅完美支援**任意字距（Tracking）、多層高斯模糊黑影、垂直裝飾線與中日英混排**，字體邊緣抗鋸齒品質更遠勝 `drawtext`！
  - **主標字型**：`/System/Library/Fonts/ヒラギノ明朝 ProN.ttc`（日系明朝體，`124px`，字距 `28px`）
  - **副標／片尾落款字型**：`/System/Library/Fonts/HelveticaNeue.ttc`（`index=1` 為 **Helvetica Neue Bold**，副標 `48px`／片尾落款 `36px`）
  - **紀錄片地點小標字型**：`/System/Library/Fonts/Hiragino Sans GB.ttc`（冬青黑體，`38px`，字距 `7px`）
  - **FFmpeg 動態淡入淡出語法**：
    ```text
    [title_in:v]format=rgba,fade=t=in:st=0.6:d=1.0:alpha=1,fade=t=out:st=4.5:d=1.0:alpha=1[t_anim];
    [v_base][t_anim]overlay=0:0:shortest=0:eof_action=pass[v_out]
    ```

---

## 二、四大常見算圖崩潰（Exit Code 234 / -22）與防呆鐵律

### 1. iPhone 空間音訊（`apple_apac`）映射失敗
- **原因**：新款 iPhone `.MOV` 內含兩條音軌：`0:a:0`（標準 AAC 立體聲）與 `0:a:1`（`apple_apac` 4.0 聲道空間音訊）。若未指定音軌，FFmpeg 處理 `apple_apac` 容易報錯。
- **鐵律**：預處理有聲影片時，一律明確指定 `-map 0:v:0 -map 0:a:0`。

### 2. 縮時攝影／慢動作素材無音軌崩潰
- **原因**：機內縮時攝影（Hyperlapse / Timelapse）檔案**只有視訊軌、沒有音訊軌**。若直接執行 `-map 0:a:0` 會立即報錯 `Failed to set value '0:a:0' for option 'map'`。
- **鐵律**：預處理前先用 `ffprobe` 檢查 `any(s["codec_type"] == "audio" for s in streams)`；若無音軌，自動注入 `anullsrc` 虛擬靜音軌以確保後續 `concat` 與 `acrossfade` 結構一致：
  ```bash
  -f lavfi -t <dur> -i "anullsrc=channel_layout=stereo:sample_rate=48000" -map 0:v:0 -map 1:a:0
  ```

### 3. `concat` 硬切區塊與 `xfade` 時間基準（Timebase）不匹配
- **原因**：`concat` 濾鏡輸出的視訊 timebase 固定為 `1/1000000`（`AV_TIME_BASE`），而單一片段（`-video_track_timescale 60000`）的 timebase 為 `1/60000`。兩者接入 `xfade` 時會報錯：
  `First input link main timebase (1/1000000) do not match the corresponding second input link xfade timebase (1/60000)`。
- **鐵律**：所有進入 `xfade` 的視訊流，必須先統一加上 `settb=1/60000,fps=60`。

### 4. 動態縮放（Zoom-in）或放大裁切後 SAR（像素長寬比）漂移
- **原因**：使用 `scale=w='trunc(...)':h='trunc(...)':eval=frame,crop=3840:2160` 進行 3% 緩慢推進或 `1.15×` 放大裁切時，FFmpeg 會自動重新計算分數型 SAR（如 `SAR 18656:18657` 或 `SAR 9328:9333`）。當兩個不同 SAR 的片段進入 `concat` 時會立即崩潰：
  `Input link in0:v0 parameters (size 3840x2160, SAR 18656:18657) do not match...`
- **鐵律**：在任何 `crop=3840:2160` 之後，**必須緊接著加上 `,setsar=1`**！

---

## 三、長片高速算圖架構：場景區塊無損預合併（Scene Block Stream-Copy）

當分鏡數量達到 45～75 段時，若將 75 個 4K HEVC 檔案同時作為最終 `ffmpeg` 的 `-i` 輸入，會同時開啟 75 個 4K 硬體解碼器，耗用大量統一記憶體並拖慢幀率。

**最佳架構（實作於 `cinematic_render_engine.py`）**：
1. **第一層（單段預處理快取 `./.clip_cache/<theme_id>/`）**：將每段分鏡依據 `(檔名, 起點, 長度, HDR, Zoom, 裁切, 曝光)` 計算 MD5 雜湊，平行轉為統一規格（`3840x2160@60fps`、`hvc1 65M`、`pcm_s16le 48kHz`、`SAR 1:1`、`timescale 60000`）的中繼檔。同一主題跨版本（short / A / B / C）共用時完全免重複解碼。
2. **第二層（硬切區塊無損秒合）**：將連續硬切（Hard Cut）的多個中繼檔，透過 `ffmpeg -f concat -safe 0 -i list.txt -c copy block_XX.mov` **在 0.5 秒內無損直拷合併為單一場景區塊檔**。
3. **第三層（最終合成）**：最終 `filter_complex` 只需讀取 **6～9 個場景區塊檔** 進行 `0.5s` `xfade`、全片電影調色、2.39:1 遮幅與標題疊加，算圖速度穩定維持在 **20+ fps**！
