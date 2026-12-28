# ReelCraft 主題專案總覽（`projects/`）

本目錄收錄所有 ReelCraft 獨立影片主題設定檔、GPX 軌跡片尾設定檔、2.5D 視差微網站專案設定與新主題起始範本，與核心算圖引擎完全解耦。

目前共收錄 **46 個檔案**：
- **36 支完成影片主題（`*.py`）**：21 支 **16:9 橫式** 4K 紀錄片／微電影 ＋ 15 支 **9:16 直式** Reels / YouTube Shorts
- **6 份 GPX 軌跡片尾設定檔（`*_gpx.json`）**：供 `gpx_map_outro.py` / `reelcraft gpx` 生成 4K 動態地圖片尾
- **3 份 2.5D 視差微網站設定檔（`*_parallax.json`）**：供 `reelcraft parallax` 建構 4K 視差互動展覽網站與錄製序章影片
- **1 份新主題起始範本（`theme_template.py`）**：複製即可建立新旅程專案

> 完整引擎架構與工作流說明請見根目錄 **[README.md](../README.md)**。

---

## 🇯🇵 日本 · 富山＆長野（北陸・信州）

| 專案檔案 | 標題與內容簡介 | 格式與片頭風格 | 版本・鏡數・片長 | 亮點與關聯文件 |
| --- | --- | --- | --- | --- |
| [asahi_funakawa_2026.py](./asahi_funakawa_2026.py) | **朝日町舟川 · 春之四重奏**（加長版紀錄片）<br>北陸新幹線出發、鬱金香×油菜花×舟川櫻並木×北阿爾卑斯雪山四重奏、櫻花隧道與新幹線歸途 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：37 鏡，約 `161.9s` (`02:42`) | 1 款 YouTube 縮圖；[時間軸](../docs/themes/asahi_funakawa_2026_timeline.md) |
| [asahi_funakawa_2026_reel.py](./asahi_funakawa_2026_reel.py) | **舟川 · 春之四重奏**（Reels / Shorts 精修版）<br>春日四重奏精華、三隻絨毛吊飾輕快跳切與舟川溪流櫻花峽谷 | 9:16 直式滿版<br>`classic_center` | `short`：22 鏡，約 `52.0s` | 清新原聲室內樂收束；1 款封面；[時間軸](../docs/themes/asahi_funakawa_2026_reel_timeline.md) |
| [hakuba_happo_2026.py](./hakuba_happo_2026.py) | **八方池 · 雲上秋色**<br>白馬八方尾根纜車登山、紅葉雪景交錯與八方池倒映白馬三山（含 15s / 29s 2.5D 視差序章） | 16:9 橫式 (2.39:1 院線遮幅)<br>2.5D 視差序章 | `short`：23 鏡＋15s 序章 (`~97.8s`)<br>`A`：46 鏡＋29s 序章 (`~3:38`)<br>`B`：64 鏡＋29s 序章 (`~5:42`)<br>`C`：71 鏡＋29s 序章 (`~8:44`) | 四種完整片長版本＋4 款 YouTube 縮圖；搭配 `hakuba_happo_parallax.json`；[個案文件](../docs/themes/hakuba_happo_2026.md) |
| [hakuba_ohashi_2026.py](./hakuba_ohashi_2026.py) | **白馬三山 · 晨光鎏金**<br>白馬大橋日出晨光灑落白馬三山雪峰的極簡晨景微電影 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：4 鏡，約 `48.0s` | 鋼琴管弦晨光精剪；1 款縮圖；[個案文件](../docs/themes/hakuba_ohashi_2026.md) |
| [togakushi_2026.py](./togakushi_2026.py) | **戶隱神社 · 霧雨神木與手打蕎麥**<br>霧雨千年杉並木參拜→`0.8s` 過黑轉場→「なおすけ」職人手打蕎麥雙樂章 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：12 鏡，約 `63.7s` | 穿門鼓點踩點＋雙樂章轉場；2 款縮圖；[個案文件](../docs/themes/togakushi_2026.md) |

---

## 🇯🇵 日本 · 東北＆關東（宮城・福島・埼玉・東京）

| 專案檔案 | 標題與內容簡介 | 格式與片頭風格 | 版本・鏡數・片長 | 亮點與關聯文件 |
| --- | --- | --- | --- | --- |
| [tohoku_tokyo_sakura_2024.py](./tohoku_tokyo_sakura_2024.py) | **東北・關東追櫻紀行**<br>宮城松島・埼玉大宮・福島花見山・上野・川越新河岸川・仙台西公園＆錦町公園（含 15s / 24s 4K 2.5D 視差序章與 Sony 全幅照片穿插） | 16:9 橫式 (2.0:1 遮幅)<br>2.5D 視差序章 | `short`：15s 序章＋24 鏡 (`01:37.5`)<br>`C`：24s 序章＋47 鏡 (`05:41.1`) | 含 OpenCV 次像素靜態照片運鏡、2-pass 光流防手震、純黑獨立片尾字卡、3 款 Sony 24MP 縮圖；搭配 `tohoku_tokyo_sakura_parallax.json`；[個案文件](../docs/themes/tohoku_tokyo_sakura_2024.md) / [時間軸](../docs/themes/tohoku_tokyo_sakura_2024_timeline.md) |
| [imperial_palace_run_2026.py](./imperial_palace_run_2026.py) | **東京皇居 · 5公里晨跑**<br>零紅綠燈江戶古城與丸之內摩天樓晨跑動感節奏路線 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：17 鏡，約 `70.9s` ＋ GPX 片尾 | 硬切對拍副歌爆發、串接 `imperial_palace_map_outro.mp4`；2 款縮圖；[個案文件](../docs/themes/imperial_palace_run_2026.md) / [時間軸](../docs/themes/imperial_palace_run_2026_timeline.md) |
| [showa_kinen_2026.py](./showa_kinen_2026.py) | **昭和記念公園 · 金秋銀杏**<br>運河噴水池、黃金銀杏隧道、盆栽紅楓與落葉大道微電影 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：11 鏡，約 `60.3s` | 同區俐落硬切＋4 處大景溶鏡；2 款縮圖；[個案文件](../docs/themes/showa_kinen_2026.md) |
| [showa_kinen_2026_reel.py](./showa_kinen_2026_reel.py) | **昭和記念公園 · 金秋銀杏**（直式短影音）<br>原生直拍銀杏隧道、運河噴水池紅蜻蜓點水與復古遊園小火車 | 9:16 直式滿版<br>`classic_center` | `reel`：12 鏡，約 `35.8s` | 3 款 1080×1920 IG 封面；[個案文件](../docs/themes/showa_kinen_2026_reel.md) |
| [jindaiji_2026_reel.py](./jindaiji_2026_reel.py) | **深大寺 · 東京秘境**<br>古剎山門、不動の滝、表參道古茶屋紅燈籠與玫瑰花手水餘韻收尾 | 9:16 直式滿版<br>`classic_center` | `reel`：11 鏡，約 `35.4s` | 112 BPM 木吉他踩點硬切；4 款 IG 封面；[個案文件](../docs/themes/jindaiji_2026_reel.md) |
| [jindai_botanical_2026_reel.py](./jindai_botanical_2026_reel.py) | **神代植物公園 · 秋日花海**<br>深大寺門入園→歐風噴水池與秋日玫瑰園→熱帶植物大溫室 | 9:16 直式滿版<br>`classic_center` | `reel`：14 鏡，約 `36.8s` | 與深大寺順遊動線一氣呵成；4 款 IG 封面；[個案文件](../docs/themes/jindai_botanical_2026_reel.md) |
| [jingu_gaien_2024_reel.py](./jingu_gaien_2024_reel.py) | **明治神宮外苑 · 金秋銀杏（日與夜）**<br>午後晴空銀杏大道、黃昏逆光剪影到藍調夜間點燈 | 9:16 直式滿版<br>`classic_center` | `short`：12 鏡，約 `42.5s` | 穿插 Sony 33MP 全幅照、`speed=0.72`＋防手震藍調夜景；2 款 IG 封面；[時間軸](../docs/themes/jingu_gaien_2024_reel_timeline.md) |
| [teamlab_planets_2024_reel.py](./teamlab_planets_2024_reel.py) | **豐洲 teamLab Planets · 光影花海**<br>水晶宇宙、變色光球、漂浮花之穹頂與蘭花鏡面空間 | 9:16 直式滿版<br>`classic_center` | `short`：14 鏡，約 `41.0s` | 沉浸光影與暗場曝光精修；2 款 IG 封面；[時間軸](../docs/themes/teamlab_planets_2024_reel_timeline.md) |
| [mt_takao_2024_reel.py](./mt_takao_2024_reel.py) | **高尾山 · 紅葉登山一日旅**<br>高尾山超陡纜車、吊椅賞楓互動到藥王院紅楓古剎 | 9:16 直式滿版<br>`classic_center` | `short`：14 鏡，約 `44.0s` | 吊椅人聲強化與 2 條繁中對話字幕；2 款 IG 封面；[時間軸](../docs/themes/mt_takao_2024_reel_timeline.md) |
| [imperial_inui_2024_reel.py](./imperial_inui_2024_reel.py) | **皇居乾通り · 金秋紅葉 × 日比谷公園**<br>富士見櫓紅楓開場、乾門銀杏與護城河倒影、日比谷百年大銀杏與大噴水池收尾 | 9:16 直式滿版<br>`classic_center` | `short`：14 鏡，約 `50.6s` | 實機驗證 `reelcraft publish` 4K Shorts 上傳＋自動封面；2 款 IG 封面；[時間軸](../docs/themes/imperial_inui_2024_reel_timeline.md) |

---

## 🇯🇵 日本 · 岡山（春日賞櫻系列）

| 專案檔案 | 標題與內容簡介 | 格式與片頭風格 | 版本・鏡數・片長 | 亮點與關聯文件 |
| --- | --- | --- | --- | --- |
| [kurashiki_2026.py](./kurashiki_2026.py) | **倉敷美觀地區 · 櫻花與白壁運河**<br>海參壁古街、阿智神社俯瞰瓦屋街景與倉敷川白無垢婚禮遊船 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：13 鏡，約 `60.2s` | 水聲微風環境音鋪底＋iPhone/DJI 統一調色；[時間軸](../docs/themes/kurashiki_2026_timeline.md) |
| [kurashiki_2026_reel.py](./kurashiki_2026_reel.py) | **倉敷美觀半日遊**（直式短影音）<br>白天鵝運河首尾呼應、米飛兔麵包、倉敷川遊船與白桃／草莓大福甜點 | 9:16 直式滿版<br>`classic_center` | `short`：13 鏡，約 `49.2s` | 保留可愛人聲互動＋BGM 自動閃避；[時間軸](../docs/themes/kurashiki_2026_reel_timeline.md) |
| [korakuen_2026.py](./korakuen_2026.py) | **岡山後樂園 · 日本三大名園賞櫻**<br>澤之池茅草茶屋、唯心山庭園、花見隧道、鶴見橋遠眺岡山城與路面電車 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：13 鏡，約 `59.3s` | 詩意鋼琴管弦 60s 精準收束；[時間軸](../docs/themes/korakuen_2026_timeline.md) |
| [handayama_2026.py](./handayama_2026.py) | **半田山植物園 · 滿山櫻花與市景展望**<br>歐風紅磚小屋、石階櫻花坡道、杜鵑花影與山頂俯瞰岡山市景 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：14 鏡，約 `58.5s` | 大提琴與鋼琴自然尾音收束；[時間軸](../docs/themes/handayama_2026_timeline.md) |
| [handayama_2026_reel.py](./handayama_2026_reel.py) | **半田山植物園賞櫻**（直式短影音）<br>藍天櫻花拱門、樹冠陽光星芒、櫻花樹下野餐與粉紅燈籠大道 | 9:16 直式滿版<br>`classic_center` | `short`：12 鏡，約 `38.5s` | 輕快 Indie Pop 節奏收束；[時間軸](../docs/themes/handayama_2026_reel_timeline.md) |
| [kibitsu_shrine_2026.py](./kibitsu_shrine_2026.py) | **吉備津神社 · 千年迴廊與春櫻**<br>深遠透視木造迴廊、石燈籠落櫻與古松參道春日參拜紀實 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：15 鏡，約 `52.8s` | 日系清新鋼琴室內弦樂配樂；[時間軸](../docs/themes/kibitsu_shrine_2026_timeline.md) |
| [tsuyama_castle_2026.py](./tsuyama_castle_2026.py) | **津山城 · 鶴山公園千本櫻**<br>JR 津山線朱紅列車啟程、百大名城層層石垣千本櫻花海與備中櫓 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：13 鏡，約 `56.5s` | 古典弦樂尾音對齊收束；[時間軸](../docs/themes/tsuyama_castle_2026_timeline.md) |

---

## 🇹🇼 台灣 · 台北（戶外健行・散步與美食）

| 專案檔案 | 標題與內容簡介 | 格式與片頭風格 | 版本・鏡數・片長 | 亮點與關聯文件 |
| --- | --- | --- | --- | --- |
| [neihu_heart_hike_2026.py](./neihu_heart_hike_2026.py) | **內湖大愛心縱走**<br>龍船岩懸岩登頂、好友健行談笑互動與愛心形狀路線健行紀實 | 16:9 橫式 (2.0:1)<br>`outdoor_hud` | `short`：23 鏡，約 `106.4s` ＋ GPX 片尾 | `outdoor_hud` 數據徽章（15.1 KM / +908 M / 516 M）、3 段人聲強化、串接 `neihu_heart_map_outro.mp4`；[時間軸](../docs/themes/neihu_heart_hike_2026_timeline.md) |
| [qilian_wujian_hike_2025.py](./qilian_wujian_hike_2025.py) | **唭哩岸烏尖連峰**<br>北投奇岩山→唭哩岸山→軍艦岩→烏尖連峰縱走與北投市場蔡元益紅茶 | 16:9 橫式 (2.0:1)<br>`outdoor_hud` | `short`：47 鏡，約 `225.4s` (`03:45`) ＋ GPX 片尾 | 29 條繁中對話字幕、7 段人聲強化＋白頭翁鳥鳴；搭配 `qilian_wujian_hike_2025_gpx.json` 產出 `qilian_wujian_map_outro.mp4`；[時間軸](../docs/themes/qilian_wujian_hike_2025_timeline.md) |
| [shuangxi_walk_2026.py](./shuangxi_walk_2026.py) | **雙溪河濱週末散步**<br>雙溪河濱公園樹影步道、水岸棧道漫步與士林大塊牛排午餐 | 16:9 橫式 (2.0:1)<br>`outdoor_hud` | `short`：12 鏡，約 `57.7s` ＋ GPX 片尾 | 3 條對話字幕、牛排淋醬高光；搭配 `shuangxi_walk_2026_gpx.json` 產出 `shuangxi_walk_map_outro.mp4`；[時間軸](../docs/themes/shuangxi_walk_2026_timeline.md) |
| [matcha_tiramisu_2026_reel.py](./matcha_tiramisu_2026_reel.py) | **抹茶提拉米蘇**<br>旋轉撒抹茶粉柔和疊化縮時感＋一鏡到底銀匙破層挖匙療癒特寫 | 9:16 直式滿版<br>`classic_center` | `short`：4 鏡，約 `21.9s` | 雙段原生 HDR 4K 直拍精準收在 `25s` 木吉他尾音；[時間軸](../docs/themes/matcha_tiramisu_2026_reel_timeline.md) |
| [qixingshan_snow_2024.py](./qixingshan_snow_2024.py) | **陽明山七星山追雪奇遇記**<br>苗圃→七星公園→東峰→主峰 1,120m→冷水坑，穿插 6 張 Sony 全幅雪景照片＋GPX 地圖片尾 | 16:9 橫式 (2.0:1)<br>`outdoor_hud` | `short`（含 2 段原音強化與字幕＋GPX 片尾） | 搭配 `qixingshan_snow_2024_gpx.json` 產出雪藍軌跡片尾；[時間軸](../docs/themes/qixingshan_snow_2024_timeline.md) |
| [neihu_three_peaks_2025.py](./neihu_three_peaks_2025.py) | **內湖三峰週末縱走**<br>白鷺鷥山→康樂山→明舉山連走＋琥珀金 GPX 軌跡片尾 | 16:9 橫式 (2.0:1)<br>`outdoor_hud` | `short`：`84.05s` 主片＋`7.50s` GPX 片尾 (`90.95s`) | 內嵌 Garmin GPX 數據徽章（6.97 KM / +403 M / 3 SUMMITS），搭配 `neihu_three_peaks_2025_gpx.json`；[時間軸](../docs/themes/neihu_three_peaks_2025_timeline.md) |
| [gouyinqin_pingjing_sakura_2025_reel.py](./gouyinqin_pingjing_sakura_2025_reel.py) | **台北狗殷勤古道・平菁街賞櫻**<br>原生直式 4K 60fps 寒櫻與水圳竹林步道 | 9:16 直式滿版<br>`classic_center` | `short`：22 鏡，約 `56.15s` | 水圳溪流原音疊入＋主標羽化漸層遮罩；[時間軸](../docs/themes/gouyinqin_pingjing_sakura_2025_reel_timeline.md) |
| [minquan_fusilli_bridge_2026_reel.py](./minquan_fusilli_bridge_2026_reel.py) | **民權大橋跨河景觀橋（螺旋麵橋）**<br>冬日高積雲綿羊雲、白色斜張塔柱與螺旋坡道單車跑者 | 9:16 直式滿版<br>`classic_center` | `short`：13 鏡，約 `39.4s` | 原生直式 4K 60fps 輕快節奏精剪；[時間軸](../docs/themes/minquan_fusilli_bridge_2026_reel_timeline.md) |
| [matcha_mochi_taro_basque_2026_reel.py](./matcha_mochi_taro_basque_2026_reel.py) | **抹茶麻糬芋頭巴斯克**<br>手作烘焙備料、焦香出爐到隔日切面拉絲三層高光 | 9:16 直式滿版<br>`classic_center` | `short`：17 鏡＋`2.0s` 純黑落款，約 `37.4s` | 沖茶與撕烘焙紙 ASMR 原音；[時間軸](../docs/themes/matcha_mochi_taro_basque_2026_reel_timeline.md) |
| [alishan_mianyue_2023.py](./alishan_mianyue_2023.py) | **阿里山眠月線**<br>日出晨光→姊妹潭→耶穌光森林鐵道→明隧道大崩壁攀行→高架鐵橋與暗黑隧道→石猴遊憩區→沼平小火車鳴笛發車＋GPX 地圖片尾 | 16:9 橫式滿版<br>`outdoor_hud` | `short`：40 鏡 (`199.1s`)＋GPX 片尾 (`10.4s`)，約 `209.5s` (`03:30`) | 穿插 17 張精選 Sony 全幅照片（含第 3 號隧道 16:9 擴圖合照）、9 段實聽現場對話強化＋統一字框 18 句繁中字幕與紅色小火車真實鳴笛；搭配 `alishan_mianyue_2023_gpx.json` 產出 `alishan_mianyue_map_outro.mp4`；2 款縮圖；[時間軸](../docs/themes/alishan_mianyue_2023_timeline.md) |

---

## 🇦🇺 澳洲 · 雪梨＆黃金海岸

| 專案檔案 | 標題與內容簡介 | 格式與片頭風格 | 版本・鏡數・片長 | 亮點與關聯文件 |
| --- | --- | --- | --- | --- |
| [sydney_city_2026.py](./sydney_city_2026.py) | **雪梨市區散步 · 港灣與百年建築**<br>雪梨歌劇院＆環形碼頭→海德公園＆聖瑪莉大教堂→雪梨塔 360°→QVB 夜色 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：16 鏡，約 `60.5s` | 午後晴空港灣轉折過黑進入 QVB 百年夜色；[時間軸](../docs/themes/sydney_city_2026_timeline.md) |
| [blue_mountains_2026.py](./blue_mountains_2026.py) | **藍山國家公園 · 峽谷與三姊妹岩**<br>傑米遜山谷藍霧、景觀世界礦坑鐵路、雨林棧道、高空纜車與回音谷 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：17 鏡，約 `60.0s` | 全球最陡紅色森林火車入谷瞬間＋史詩冒險配樂；[時間軸](../docs/themes/blue_mountains_2026_timeline.md) |
| [currumbin_wildlife_2026.py](./currumbin_wildlife_2026.py) | **庫倫賓野生動物園 · 黃金海岸**（橫式版）<br>無尾熊、塔斯馬尼亞惡魔、袋鼠草地、雨林紅色小火車與 WildSkies 猛禽飛行秀 | 16:9 橫式 (2.0:1)<br>`classic_center` | `short`：16 鏡，約 `60.9s` | 含雨林小火車第一視角與楔尾鷹／金剛鸚鵡收尾；[時間軸](../docs/themes/currumbin_wildlife_2026_timeline.md) |
| [currumbin_wildlife_2026_reel.py](./currumbin_wildlife_2026_reel.py) | **庫倫賓野生動物園**（直式短影音）<br>無尾熊近距離賣萌（含雙腳直立扶牆）、零距離餵袋鼠與雨林高空滑索 | 9:16 直式滿版<br>`classic_center` | `short`：13 鏡，約 `36.0s` | 輕快流行配樂搭配三位小朋友輪番滑索收尾；[時間軸](../docs/themes/currumbin_wildlife_2026_reel_timeline.md) |

---

## 🗺️ GPX 軌跡片尾設定檔（`*_gpx.json`）

搭配根目錄 `gpx_map_outro.py` 與 `reelcraft gpx` 使用，讀取 Garmin/運動紀錄 `.gpx` 產生帶地標標註、速度／里程／爬升 HUD 的 4K 動態軌跡片尾影片（註：[imperial_palace_run_2026.py](./imperial_palace_run_2026.py) 與 [neihu_heart_hike_2026.py](./neihu_heart_hike_2026.py) 直接使用 `gpx_map_outro.py` 內建的 `--preset imperial_palace`／`neihu_heart`，因此無需額外 `*_gpx.json` 檔案）：

| 設定檔 | 對應影片主題 | Preset ID / 模式 | 路線起終點與標註地標 |
| --- | --- | --- | --- |
| [alishan_mianyue_2023_gpx.json](./alishan_mianyue_2023_gpx.json) | [alishan_mianyue_2023.py](./alishan_mianyue_2023.py) | `alishan_mianyue_2023` / `hike` | **沼平車站 往返**（5 地標：十字分道 2,330m、明隧道大崩壁 2,345m、塔山車站 2,368m、高架鐵橋群 2,322m、石猴車站 2,320m） |
| [hakuba_happo_2026_gpx.json](./hakuba_happo_2026_gpx.json) | [hakuba_happo_2026.py](./hakuba_happo_2026.py) | `hakuba_happo_2026` / `hike` | **八方池山莊 往返**（4 地標：石神井ケルン 1,974m、第 2 ケルン 2,005m、八方ケルン 2,035m、白馬八方池 2,060m） |
| [neihu_three_peaks_2025_gpx.json](./neihu_three_peaks_2025_gpx.json) | [neihu_three_peaks_2025.py](./neihu_three_peaks_2025.py) | `neihu_three_peaks_2025` / `hike` | **捷運大湖公園站 → 內溝溪 · 東湖**（3 地標：白鷺鷥山 143m、康樂山 121m、明舉山 101m） |
| [qilian_wujian_hike_2025_gpx.json](./qilian_wujian_hike_2025_gpx.json) | [qilian_wujian_hike_2025.py](./qilian_wujian_hike_2025.py) | `qilian_wujian_hike` / `hike` | **捷運唭哩岸站 → 中和禪寺 · 奇岩**（6 地標：奇岩山 91m、唭哩岸山 164m、軍艦岩 188m、照明淨寺、烏尖連峰 243m、丹鳳山 117m） |
| [qixingshan_snow_2024_gpx.json](./qixingshan_snow_2024_gpx.json) | [qixingshan_snow_2024.py](./qixingshan_snow_2024.py) | `qixingshan_snow_2024` / `hike` | **苗圃登山口 → 冷水坑遊客服務站**（3 地標：七星公園 960m、七星山東峰 1,107m、七星山主峰 1,120m） |
| [shuangxi_walk_2026_gpx.json](./shuangxi_walk_2026_gpx.json) | [shuangxi_walk_2026.py](./shuangxi_walk_2026.py) | `shuangxi_walk` / `walk` | **雙溪河濱公園 → 士林大塊牛排**（4 地標：復興橋、雨農橋、福林橋、捷運士林站） |

---

## 🏔️ 2.5D 視差微網站設定檔（`*_parallax.json`）

| 設定檔 | 標題與內容簡介 | 場景與規格 | 成品連結 |
| --- | --- | --- | --- |
| [hakuba_sanzan_parallax.json](./hakuba_sanzan_parallax.json) | **白馬三山・十月晨光與三段紅葉**<br>記錄北阿爾卑斯白馬三山雪峰、紅葉與村落晨霧的 4K 捲動視差互動攝影故事 | 5 大視差場景（松川大橋遠眺、三段紅葉、白馬稜線岩壁、岩岳秋林斜坡、白馬村晨霧水田），內建 `29.0s` 錄影關鍵幀與鋼琴管弦配樂提示 | 本地：[showcase/hakuba-sanzan-parallax/index.html](../showcase/hakuba-sanzan-parallax/index.html)<br>線上：[GitHub Pages](https://tedyeng.github.io/realcraft/hakuba-sanzan-parallax/) |
| [hakuba_happo_parallax.json](./hakuba_happo_parallax.json) | **白馬八方池・從金黃秋谷走入 2,060M 天空之鏡**<br>記錄八方雲海、尾根初雪、石塚稜線、2,060M 八方池鏡面與木棧道歸途之 4K 視差故事 | 5 大視差場景（雲海層巒、八方尾根初雪、雪嶺石塚、八方池倒影、木棧道歸途），已輸出 `15s` / `29s` `--clean-ui` 序章供 `hakuba_happo_2026.py` 串接 | 本地：[showcase/hakuba-happo-parallax/index.html](../showcase/hakuba-happo-parallax/index.html)<br>線上：[GitHub Pages](https://tedyeng.github.io/realcraft/hakuba-happo-parallax/) |
| [tohoku_tokyo_sakura_parallax.json](./tohoku_tokyo_sakura_parallax.json) | **東北追櫻紀・從松島福浦橋走入六日春櫻**<br>記錄宮城松島灣福浦橋、埼玉大宮公園、福島花見山、川越新河岸川櫻花舟與仙台西公園＆錦町公園之 4K 視差故事 | 5 大視差場景柔和疊化轉場，已輸出 `15s` / `24s` `--clean-ui` 4K60 序章供 `tohoku_tokyo_sakura_2024.py` 串接 | 本地：[showcase/tohoku-tokyo-sakura-parallax/index.html](../showcase/tohoku-tokyo-sakura-parallax/index.html)<br>線上：[GitHub Pages](https://tedyeng.github.io/realcraft/tohoku-tokyo-sakura-parallax/) |

---

## 📄 新主題起始範本

| 檔案 | 說明 |
| --- | --- |
| [theme_template.py](./theme_template.py) | **新影片主題專案範本**：示範 `ThemeProject`、`EditionSpec`、`ThumbnailSpec` 與 `clip()` 宣告方式，複製為 `projects/<new_theme>.py` 並填入素材目錄、標題與分鏡即可運作。 |

---

## 🚀 常用執行指令速查

### 1. 算圖、預檢與縮圖（Python 主題專案）
> 注意：各主題預設版別名稱多為 `--edition short`，但 **`jindaiji_2026_reel.py`、`jindai_botanical_2026_reel.py`、`showa_kinen_2026_reel.py`** 使用 `--edition reel`；**`hakuba_happo_2026.py`** 另提供 `A`、`B`、`C` 與 `all`；**`tohoku_tokyo_sakura_2024.py`** 提供 `short`、`C` 與 `all`。

```bash
# 偵測配樂鼓點秒數（供 clip(..., beat_anchor=...) 對拍）
.venv/bin/reelcraft render <theme_id> --detect-beats

# 算圖前 2 秒預檢（檢查失焦、人聲電平、斷句與疊影）
.venv/bin/reelcraft preflight <theme_id>

# 快速輕量預覽並交由 Gemini 多模態審片
.venv/bin/reelcraft render <theme_id> --edition short --preview --review

# 正式算圖 4K + 分享版 + 縮圖 + 自動同步章節時間軸（直式專案請將 short 改為 reel）
.venv/bin/reelcraft render <theme_id> --edition short --thumbnails --sync-doc --clean-cache
# （亦可直接執行 .venv/bin/python projects/<theme_id>.py ...）
```

### 2. 生成 GPX 軌跡片尾動畫
```bash
.venv/bin/reelcraft gpx --gpx /path/to/activity.gpx \
  --config projects/qilian_wujian_hike_2025_gpx.json \
  --output ~/Movies/qilian_wujian_map_outro.mp4
```

### 3. 建構與錄製 2.5D 視差微網站
```bash
# 建構靜態視差網頁
.venv/bin/reelcraft parallax build projects/hakuba_sanzan_parallax.json \
  --out ./showcase/hakuba-sanzan-parallax --symlink-assets

# 4K60 自動捲動錄製並對齊配樂（省略 --out 預設輸出至 ~/Movies；加 --clean-ui 可隱藏網頁按鈕供電影序章使用）
.venv/bin/reelcraft parallax record --site ./showcase/hakuba-sanzan-parallax \
  --config projects/hakuba_sanzan_parallax.json --bgm auto
.venv/bin/reelcraft parallax record --site ./showcase/hakuba-happo-parallax \
  --config projects/hakuba_happo_parallax.json --bgm none --clean-ui --out ~/Movies/hakuba-happo-parallax-intro-29s-4k.mp4
```
