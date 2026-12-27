# Unmark（`unmark-web`）

[English](README.md) · [繁體中文](README.zh-TW.md)

**移除 AI 工具留在生成內容上的數位浮水印與來源標記**：藏在文字裡看不見的 Unicode 字元，以及圖片、音訊、影片檔案裡的 C2PA、EXIF、XMP、ID3 中繼資料。
它也會照實告訴你哪些浮水印移除不了：統計式浮水印藏在 token 的取樣方式裡，像素域浮水印藏在影像本身，清中繼資料碰不到它們。「檢測器」分頁會分別檢測這些。

**[guillaumemeyer/watermarks-remover](https://github.com/guillaumemeyer/watermarks-remover)** 的獨立瀏覽器優先網頁客戶端，靈感來自該專案，並相容於它的 HTTP API。與上游專案無隸屬關係。

- **完全在瀏覽器中執行**：文字（Layer A：隱形 Unicode／同形字空白）、PNG／JPEG／WebP／AVIF／HEIC／BMP／GIF／TIFF 與 MP4／MOV／M4A／WAV／MP3／FLAC 的中繼資料（C2PA、EXIF、XMP、文字區塊、ID3），以及 SVG／HTML／Markdown 容器（中繼資料區塊、`<meta generator>`、JSON-LD 來源標記、AI 來源註解、frontmatter 鍵、內嵌的 `data:` 圖片）。不上傳、不做分析追蹤、不載入網頁字型、不發送任何第三方請求。
- **可選擇驅動上游的 Python 服務**（`server.py`）處理其餘格式：PDF、DOCX、XLSX、PPTX、ODT、EPUB、LaTeX，以及像素域後端。
- JavaScript 引擎是上游 **`text_unicode.py`、`image_meta.py`、`av_meta.py`、`score_stylometry.py` 與 `detect_gumbel.py` 的逐行移植**，並有一套 parity 測試驗證輸出完全一致（保留／移除的字元相同，圖片與影音解析器輸出的位元組相同，文風統計的數字相同，keyed-Gumbel 的 p 值也相同）。
- **「檢測器」分頁**是一個偵測實驗室：對同一份輸入跑過每一個偵測器並分別回報，字元層、中繼資料層、統計層，還能在 Layer A 清理後重新檢測，讓你看清楚清理器*沒有*動到哪一層。Keyed-Gumbel（EXP）偵測直接在頁面裡跑；其餘統計型偵測器（Kirchenbauer、SynthID-Text）透過選用的本機 sidecar 執行。

線上示範：[https://ivanusto.github.io/unmark-web/](https://ivanusto.github.io/unmark-web/) · 本機執行：直接開啟 `index.html`，或執行 `python3 serve_local.py`。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshot-dark.png">
  <img alt="在瀏覽器中執行的「文字」分頁：左側是貼上的原文，右側是清洗後的版本，中間的「檢測結果」列出被移除的軟連字號、零寬字元與零寬不斷行空格，以及被正規化的全形空格；下方是選用的 AI 改寫面板，已啟用但尚未執行。" src="docs/screenshot-light.png">
</picture>

## 功能範圍（與不做的事）

| 輸入 | 瀏覽器引擎 | 伺服器引擎（`server.py`） |
| --- | --- | --- |
| 貼上的文字 / `.txt` | Layer A：零寬與 bidi 控制字元、變體選擇符、tag 字元、PUA、Unicode 非字元、保留的預設可忽略字元、其他 `Cf`；空白同形字；可選的 NFKC／拉丁易混字元處理。與上游一致地保留具功能性的隱形字元（emoji 的 ZWJ/VS16、波斯文／印度系文字的 ZWNJ、旗幟 tag、蒙古文 FVS、高棉文母音、諺文填充字元、阿拉伯文 `Cf`，以及緊鄰自身書寫系統的排版控制字元：埃及聖書體象限、Duployan 速記、音樂符號連桿），並提供「偏執模式」開關。 | 同左 |
| `.md` `.html` `.svg` | 完整容器清理，再對內容套用 Layer A。SVG：`<metadata>` 與 `<x:xmpmeta>` 區塊、XML 的 DOCTYPE／ENTITY 宣告、帶 AI 標記的註解、根元素上像生成器的屬性。HTML：指名生成器的 `<meta>` 標籤、JSON-LD 來源標記區塊、點名 AI 工具或寫著 AI-generated／C2PA／content credential 的 `<!-- -->` 註解、`data-ai*` 屬性。Markdown：AI frontmatter 鍵連同其下的巢狀行，但 Claude Code 的 agent 或 skill 定義例外，它的 `model` 與 `tools` 是設定不是來源標記；以及圍欄程式碼區塊以外的同類註解。三者共通：內嵌的 `data:image/…` 會被丟回圖片清除器。非 UTF-8 的檔案會逐位元原樣回來，只少掉刻意移除的部分。 | 同左，另加 ZIP 與 PDF 容器 |
| PNG / JPEG / WebP / AVIF / HEIC | 移除 `tEXt/zTXt/iTXt/eXIf/caBX/c2*` 區塊、`APPn`（JFIF 除外）與 `COM` 區段、`EXIF/XMP/ICCP/C2PA` RIFF 區塊並修正 VP8X 旗標，以及 ISOBMFF 的 `jumb/c2pa/uuid` 盒與其 `meta` 子盒，涵蓋 XMP 的 user type 與 C2PA 來源標記的 user type `d8fec3d6-…`。像素不動（不經 canvas 重新編碼）。「保留非 AI 中繼資料」模式只移除帶有 AI／C2PA 跡象的區塊。 | 同左，若有安裝則額外提供像素域後端 |
| BMP / GIF / TIFF | BMP：移除像素資料之後的尾端位元組（BMP 中繼資料唯一可能存在的位置）並改寫檔案大小欄位。GIF：移除註解與 XMP／未知的 application extension，保留 NETSCAPE2.0 循環與 ICC。TIFF（classic 與 BigTIFF）：走訪 IFD 鏈並移除 XMP／EXIF／GPS／IPTC／Photoshop／MakerNote 標籤，逐一原地修補 IFD，讓 strip 與 tile 的 offset 保持有效。 | 同左 |
| PDF / DOCX / XLSX / PPTX / ODT / EPUB | 不支援（需要伺服器） | 支援 |
| MP4／MOV／M4A／M4V／WAV／MP3／FLAC | 移除 MP4 與 AVIF／HEIC 共用的 `jumb`／`c2pa`／`uuid` ISOBMFF 盒，以及 `moov/udta` 的生成器標籤；WAV 的 `C2PA`、`LIST INFO`、`id3 ` chunk；MP3 的 ID3v2 frame；FLAC 裡 C2PA 的 `GEOB application/c2pa` frame。取樣與影格完全不動。透過 `File.slice()` 讀取，長片與短片耗用的記憶體一樣多。 | 同上 |
| 統計式文字浮水印（Kirchenbauer／KGW、SynthID-Text） | **只偵測**，透過選用的本機 [sidecar](sidecar/README.md)（需要模型與生成端的 key）；不移除，改寫請見上游 Layer B | 伺服器宣告文字偵測器時走上游 `/detect`（MarkLLM harness） |
| 像素式浮水印（SynthID image 等） | **不支援** | 僅能透過上游後端 |

容器處理有三個常讓人意外的結果：

* **清理後的 AVIF／HEIC 檔案大小不變。** 被移除的 ISOBMFF 盒是就地覆寫成等長的 `free` 盒，
  而不是抽掉。抽掉會讓檔案後段所有絕對 offset 位移，圖就壞了。中繼資料確實已經消失：
  `free` 盒的內容是全零。
* **被截斷的檔案會保留截斷的尾段。** 下載中斷時，最後一個 PNG chunk 或 ISOBMFF 盒宣告的
  長度會超出檔案實際內容。那段尾巴會原樣保留並列進動作清單，避免把一個還救得回來的圖
  變成打不開的空殼，還宣稱它本來就是乾淨的。
* **音訊與影片不會進到記憶體。** 清理分頁與檢測器分頁都只透過 `File.slice()` 讀 box 與
  chunk 的標頭，因此幾 GB 的錄影也能在不持有整個檔案的情況下處理，64 MiB 上限對它們不適用，
  只有中繼資料那幾段會被讀進來。圖片與文字在兩個分頁仍然整份讀入並維持上限：處理它們的
  解析器需要完整位元組。

## 連接伺服器

`server.py` 綁定在 `127.0.0.1:8765`、**不送出 CORS 標頭**，且可能需要 bearer token，這是刻意的設計。從這個 UI 使用它有三種方式：

1. **`serve_local.py`（推薦）**，純標準函式庫、只綁 loopback 的靜態伺服器，會把 `/api/*` 代理到 `server.py`，讓瀏覽器以同源方式溝通：
   ```bash
   # 終端機 1：上游服務
   python3 service/scripts/server.py                     # 於上游 checkout 目錄下執行（或使用其 Docker image）
   # 終端機 2：本 UI
   python3 serve_local.py --upstream http://127.0.0.1:8765 [--api-key "$WATERMARKS_SERVER_API_KEY"]
   # 開啟 http://127.0.0.1:8766/  → UI 會自動選用 /api
   ```
2. **任何 reverse proxy**：只要它能服務這個目錄，並把某個路徑轉發到 `server.py`；接著在 ⚙️ *伺服器連線* 中填入該路徑（例如 `/api`）或 URL。
3. **直接填 URL**（例如從 GitHub Pages 版本使用）：只有在伺服器前方有東西以 CORS 允許本頁的來源時才會成功。上游刻意在 `server.py` 中**不**提供 CORS 支援（該 API 的定位是伺服器對伺服器；參見 [issue #77](https://github.com/guillaumemeyer/watermarks-remover/issues/77) 與 [PR #78](https://github.com/guillaumemeyer/watermarks-remover/pull/78)），因此這代表你得自行在它前面架 reverse proxy。請**不要**在該 API 上掛萬用字元的 CORS 標頭。

API 金鑰只會以 `Authorization: Bearer …` 送往你所設定的 URL，而且只有在勾選 *記住於此瀏覽器* 時才會存入 `localStorage`。

連上伺服器後，「檔案與媒體」分頁有兩個選項會影響結果：

- **讓伺服器改寫 TXT 檔（Layer B）**：預設不勾選，只在使用伺服器時顯示。上游服務清理純文字時，除非另外指定，否則會用它設定的模型改寫內容。不勾選時，頁面會送出 `layer_b: false`，只移除隱形字元。上游 v0.7.0 與更早的版本沒有這個選項，頁面會改在本機清理並註明。勾選後用字會改變，文字也會送到該模型。
- **保留非 AI 中繼資料**：也適用於 DOCX、XLSX、PPTX。不勾選時，文件本身的標題、修訂次數、狀態與語言會一併清空（需要比 v0.7.0 新的服務）。作者欄位則不論是否勾選都會清除。

**Office 檔案與上游 v0.7.0**：文件同時含有空的文字元素（`<w:t/>`、`<t/>`、`<a:t/>`）與要移除的隱形字元時，這個版本可能寫出損壞的 DOCX、XLSX 或 PPTX。[#482](https://github.com/guillaumemeyer/watermarks-remover/pull/482) 已在上游 `main` 修正，時間在 v0.7.0 之後。在新版發行之前，處理 Office 檔案請從 `main` 執行服務，並保留原始檔。

## AI 改寫（選用，僅限本機）

清洗只處理記號，不會動到文句本身。如果你還想把文字從 AI 的腔調裡改寫出來，`serve_local.py` 可以代理**你自己的 OpenAI 相容對話端點**，本機模型或任何你自架的服務都行：

```bash
# --llm-upstream  base URL，不含 /v1 後綴
# --llm-model     選填；用來預填模型欄位
# --llm-api-key   選填；只留在伺服器端
python3 serve_local.py \
  --llm-upstream http://<your-llm-host>:<port> \
  --llm-model <model-id> \
  --llm-api-key "$YOUR_KEY"

# 也可以用環境變數：UNMARK_LLM_URL / UNMARK_LLM_MODEL / UNMARK_LLM_API_KEY
# （另有 UNMARK_HOST / UNMARK_ALLOW / UNMARK_LLM_EXTRA / UNMARK_LLM_TIMEOUT）
```

清洗結果下方會出現「AI 改寫」面板，附一個可編輯的指示 prompt。它以**同源**方式送出 `POST /llm/v1/chat/completions`，所以金鑰不會進到瀏覽器，watermarks 服務自己的 bearer token 也不會被一起帶上。

面板有兩種改寫強度與一個選用的複查迴圈：

- **輕度**保留句構，只刪套語。**深度**（預設）可以合併、拆分與重排句子和段落，只要論點、事實、數字與名稱不變。兩種強度各有預設 prompt；你手改過的 prompt 會在切換強度時保留，沒改過的則跟著強度與介面語言走。
- **複查**（預設開啟，只對中文，最多 2 輪）：頁面用下方的中文 AI 腔啟發式替回覆打分，點名仍有命中的句子，請模型只改那幾句。某一輪失敗時會保留上一版好的輸出。
- 結果下方有一行指標，顯示改寫前後的中文 AI 腔分數與命中數。它是量尺，不是判定。

在 24 篇模型撰寫的繁體中文文章上實測：平均分數 0.468（原稿）→ 0.347（輕度）→ 0.181（深度）→ 0.027（深度加複查）。阿拉伯數字與拉丁字母名稱 100% 保留，長度為原文的 0.92 倍。但要注意：複查針對的正是量尺所量的東西，所以這個下降不是「讀起來像真人寫的」的獨立證據。獨立的檢查 [Fast-DetectGPT](#fast-detectgpt零樣本在-sidecar-上) 幾乎沒有變化。

有三件事要講明白：

- **預設關閉。** 沒有給 `--llm-upstream` 時，`/llm/*` 一律回 404，面板根本不會出現。
- **線上版做不到這件事。** [Demo 站](https://ivanusto.github.io/unmark-web/)是 HTTPS，而瀏覽器會擋掉 HTTPS 頁面呼叫純 HTTP 的本機端點。這是 `serve_local.py` 專屬的功能，並非疏漏。
- **清洗仍然離線，改寫則否。** 送去改寫的文字會離開這台裝置，抵達你設定的端點。「文字」與「檔案」分頁的處理則照舊留在頁面內，除非你另外連了伺服器。

### 區域網路部署

`serve_local.py` 預設只監聽 `127.0.0.1`。若要提供給同一網路內的其他電腦使用：

```bash
python3 serve_local.py --host 0.0.0.0 --allow <lan-cidr>      # 例如 192.0.2.0/24
```

本服務**沒有登入機制**。凡是 `--allow` 放行的來源，都能消耗你的 LLM 端點額度，也能使用統計浮水印 sidecar。請將 `--allow` 限縮在你的區域網路網段，且不要對外做連接埠轉發。若 `--host` 不是 loopback 又未設定 `--allow`，啟動時會在 stderr 顯示警告。loopback 一律放行。在 Docker bridge 網路搭配 userland proxy 時，用戶端位址可能顯示為 bridge 閘道，因此要依賴 `--allow` 時請改用 host 網路。

另有兩個選項，適合多人共用或推理型模型：

- `--llm-extra '{"chat_template_kwargs":{"enable_thinking":false}}'` 會在伺服器端併入每個改寫請求（頂層鍵覆蓋瀏覽器送出的值，巢狀物件則合併一層）。適用於部分代理不轉送思考 token 的推理型模型。
- `--llm-timeout <秒數>`（預設 300）設定等待 LLM 端點的上限；頁面會依此調整自己的逾時。

GitHub Pages 線上版仍然無法使用以上功能。

## 檢測器（Watermark Inspector）

「檢測器」分頁是一個刻意與清理器分開的偵測實驗室。它對同一份輸入跑過每一個已註冊的偵測器，每個偵測器一列、依層分組：

| 層 | 偵測器 | 執行位置 | 命中的意義 |
| --- | --- | --- | --- |
| **字元層** | 隱形／格式 Unicode、雙向控制字元、同形字與特殊空白 | 瀏覽器（`js/layer_a.js`） | 確定性的，Layer A 能移除，重新檢測即可證明 |
| **中繼資料層** | C2PA／Content Credentials、XMP、EXIF／TIFF 標籤、AI 生成器標記、其他 | 瀏覽器（`js/image_meta.js`） | 容器裡存在來源或生成器中繼資料 |
| **統計層** | keyed-Gumbel／EXP、Kirchenbauer（KGW 綠名單）、SynthID-Text、上游 `/detect`、TextSeal（佔位）、文風統計（啟發式，英文）、中文 AI 腔（啟發式，中文） | 瀏覽器（`js/gumbel.js`）／本機 sidecar／上游伺服器 | token 序列帶有**你所測試那把 key** 的取樣浮水印，僅此而已 |

每個偵測器都回傳同一種形狀，「複製 JSON 報告」匯出的就是它：

```json
{ "detector": "synthid-text", "layer": "statistical",
  "status": "detected | clean | uncertain | unavailable | not_tested | not_applicable | error",
  "confidence": 0.97, "score": 0.97, "threshold": 0.93,
  "evidence": [{ "label": "posterior", "detail": "0.9712" }],
  "note": null, "requires_key": true, "requires_model": true, "local": true, "heuristic": false,
  "meta": { "model": "Qwen/Qwen3-4B-Instruct-2507", "key_profile": "a", "tokens": 412 } }
```

UI 強制三條規則，因為誠實本身就是功能：

- **偵測器與清理器分離。**「以 Layer A 清理並重新檢測」只跑一次清理器，然後把每個偵測器的清理前／後並排，附「有變化？」欄。統計層的列若完全相同，總結會直說：*Layer A 清理沒有影響統計型浮水印偵測器。*
- **啟發式永遠不能說「偵測到」。** 文風統計（burstiness、MATTR、AI 片語密度，移植自上游 `score_stylometry.py`）上限是「不確定」，列上標示「啟發式」。
- **「不可用」不等於「乾淨」。** 多數統計型偵測器需要生成端的 key、tokenizer 與模型。在線上的 HTTPS 頁面它們回報「不可用」，總結寫的是*這裡沒有測試統計型浮水印，無法排除*。回報「乾淨」同樣只限於你測的那把 key 與那個方案。

### 中文 AI 腔啟發式（zh-style）

`js/stylometry.js` 是上游純英文文體分析的忠實移植：片語表是英文，斷句規則是 `[.!?]`。拿它看中文沒有意義（教科書式的模型中文會得到「低」且零命中），所以遇到以中日韓字元為主的輸入，它現在回報「不適用」。[`js/zh_style.js`](js/zh_style.js) 是中文的對應物，是**本專案自製的啟發式，不是上游移植**，因此沒有 parity 測試，也沒有上游錨點。它尋找套語式轉折、營造情境的開場、總結與格言式收尾、浮誇詞彙、「不是……而是……」的反轉句、首先／其次／最後的骨架，以及句長過於均一，繁體與簡體都適用。和文風統計一樣，上限是「不確定」。

校準數字，照實際量測列出：

- 調校集：24 篇模型撰寫的繁體中文文章，對 23 段 2022 年以前的中文維基百科節錄，AUC 0.986。
- 保留集：16 篇較短、由模型撰寫的部落格、新聞與產品文字（其中一半被要求避開 AI 寫法），對同一組人類文字，AUC 0.745。
- 人類文字的最高分是 0.19，門檻是 0.35，所以人類文字沒有誤判（0 筆），但對短文或刻意寫得平實的文字，召回率偏低。
- 短段落：密度的分母至少以 500 字計，否則 150 字的段落只要一項結構特徵（例如句長均一）就會過門檻。把同一組人類文字切成 49 段 150 到 300 字的片段，未設下限時誤判 1 段（最高 0.53），設下限後 0 段（最高 0.22）；完整文章的分數不受影響。

結論：把它當成改寫的量尺，不要當成判定。

### Fast-DetectGPT（零樣本，在 sidecar 上）

[統計層 sidecar](#統計層-sidecar選用僅限本機) 有在跑時，檢測器會多一列 **Fast-DetectGPT**（[Bao 等，ICLR 2024](https://arxiv.org/abs/2310.05130)），改寫面板也會在中文 AI 腔量尺旁顯示它的前後分數。它不需要金鑰，也不限哪個模型產生：衡量這段文字對打分模型而言，比該模型自己取樣的文字「不意外」多少（解析式判準，取樣用 `Qwen/Qwen3-0.6B-Base`、打分用 `Qwen/Qwen3-0.6B`，只看前 1024 個 token）。它仍是啟發式，最多判到「不確定」，正式或制式的人寫文章也可能偏高。

以 46 篇人寫中文（23 篇 2022 年以前的中文維基節錄、23 篇 2026 年 10 月的通訊社新聞）對 40 篇模型撰寫的繁中文章實測：

| 取樣 → 打分 | AUC |
|---|---|
| `Qwen3-4B-Instruct-2507` → 自己（sidecar 原本的模型） | 0.54 |
| `Qwen3-0.6B` → 自己 | 0.75 |
| `Qwen3-0.6B-Base` → 自己 | 0.85 |
| **`Qwen3-0.6B-Base` → `Qwen3-0.6B`**（採用） | **0.955** |
| `Qwen3-1.7B-Base` → `Qwen3-1.7B` | 0.955 |

指令模型給自己打分幾乎等於隨機，所以 sidecar 另外載入一組 base／instruct 模型，不沿用 4B 模型。0.6B 這組能和 4B 模型一起放進 12 GB 的卡，1.7B 那組在低誤報率下也沒有比較好。門檻 1.9 高於這批人寫文章的最高分（1.85）：人寫 0/46 誤報，模型文章抓到 29/40。

對改寫的意義：原稿抓到 29/40，深度改寫後 28/40，深度加複查後 26/40；判準中位數從 2.18 變成 2.29。用 LLM 改寫能去掉中文 AI 腔量尺看的那些寫法，但對語言模型來說，文字一樣好預測。

### 瀏覽器裡的 Keyed-Gumbel（EXP）

唯一不需要 sidecar、不需要模型權重、也不需要連外的統計型偵測器：把上游的 `detect_gumbel.py` 移植成 [`js/gumbel.js`](js/gumbel.js)，並自帶 SHA-256 與 HMAC，因此它是同步的，用 `file://` 開檔或在線上版都能跑。在 Inspector 分頁展開 **Keyed-Gumbel（EXP）金鑰**，貼上這段文字生成時所用的金鑰（一段通關語，或以 `0x` 開頭的原始位元組）。金鑰只在這次執行期間存在於頁面裡：不會被儲存、不會送到任何地方，也不會寫進 JSON 報告。

它的原理是只憑文字重放取樣器的雜訊。每個位置算出 `seed = HMAC(key, 前 H 個 token)` 與 `u = HMAC(seed, token)`，把 `-log(1 - u)` 累加起來，再拿去和「沒有浮水印時應該服從的 `Gamma(counted, 1)` 分佈」比對。重複出現的脈絡視窗會跳過，因為生成端遇到視窗重複時就退回一般隨機取樣。

結果要照上游的原意讀：

- 這是**同金鑰重放**。只對生成時所用的金鑰、tokenizer 與 PRF 佈局有效，實務上代表你自己掌控的自架引擎。
- **負面結果什麼都不能證明。** 沒有浮水印的文字、別人金鑰生成的文字、人寫的文字，三者都落在隨機水準上，所以那一列的意思是「不是這把金鑰」，不是「沒有浮水印」。
- PRF 佈局是該方案的 **clean-room 實作**（HMAC-SHA256 套在打包後的 token id 上），可稽核，但與任何特定引擎的 kernel 並非位元相容。要對真實引擎精確重放，得用那個引擎的 tokenizer 與 PRF。

脈絡視窗預設 4 個 token，判定門檻預設 `p < 1e-6`，兩者都能在金鑰欄位旁邊調整。分數欄顯示的是 `-log10(p)` 對 `-log10(門檻)`，數字越大證據越強，確切的 p 值是證據清單的第一列。

### 統計層 sidecar（選用，僅限本機）

[`sidecar/unmark_stat.py`](sidecar/README.md) 是一支小型 Python 服務（PyTorch＋🤗 Transformers，建議有 GPU），用 `transformers` 內建的參考 Kirchenbauer 與 SynthID-Text 偵測器打分，採用**公開的實驗 key** 與 [`xlr8harder/synthid`](https://github.com/xlr8harder/synthid)（MIT）針對 `Qwen/Qwen3-4B-Instruct-2507` 獨立訓練的 SynthID Bayesian 偵測器。它也能用指定的 key *生成*帶浮水印的樣本，讓整個示範走得通：

```bash
# 終端機 1：sidecar（第一次執行會下載模型與偵測器）
python -m venv sidecar/.venv && sidecar/.venv/bin/pip install -r sidecar/requirements.txt
sidecar/.venv/bin/python sidecar/unmark_stat.py            # 127.0.0.1:8767

# 終端機 2：本 UI，把 /stat/* 代理過去
python3 serve_local.py --stat-upstream http://127.0.0.1:8767
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshot-inspector-dark.png">
  <img alt="檢測器分頁在「以 Layer A 清理並重新檢測」一段 SynthID 浮水印樣本之後：字元層從 30 個零寬空格變為乾淨，Kirchenbauer 維持乾淨、SynthID-Text 維持偵測到且判定相同；總結寫著 Layer A 清理沒有改變任何統計型判定。" src="docs/screenshot-inspector-light.png">
</picture>

接著在檢測器分頁：用 SynthID-Text、key **A** 生成 → 以 key A 檢測（偵測到）→ 切到 key **B**（乾淨／不確定）→「以 Layer A 清理並重新檢測」（分數不變）。兩個世界：字元層歸零，統計層紋風不動。

限制直說：偵測只對**同一方案、同一把 key、同一個 tokenizer** 有效；你手上沒有 key 的模型產生的文字無法判定，sidecar 回的是「對這把 key 而言乾淨」，而不是「沒有浮水印」。它跟改寫面板一樣是 `serve_local.py` 的功能，線上頁面連不到純 HTTP 的 loopback 服務。

## 開發

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
git clone https://github.com/guillaumemeyer/watermarks-remover ../watermarks-remover     # parity 測試需要
WATERMARKS_UPSTREAM_DIR=../watermarks-remover .venv/bin/pytest -q
node scripts/check-upstream.mjs                                                          # 檢查上游雜湊漂移
```

本專案沒有 `package.json`，執行期與測試都不需要 npm，因此上游檢查直接用 `node` 執行，與 [workflow](.github/workflows/upstream-check.yml) 的呼叫方式完全一致。退出碼：`0` 表示雜湊仍相符、`1` 表示偵測到漂移、`2` 表示根本無法檢查（網路、速率限制、manifest 有問題）。抓不到來源絕不會被當成漂移回報。

- `js/layer_a.js`，`text_unicode.py` 的移植（`clean`、`inspect`、`decide`）
- `js/image_meta.js`，`image_meta.py` 的移植（PNG/JPEG/WebP/AVIF/HEIC/BMP/GIF/TIFF 檢查與清除）
- `js/av_meta.js`，`av_meta.py` 的移植（MP4／MOV／M4A／M4V、WAV、MP3、FLAC 的檢查與清除；MP4 沿用 AVIF 與 HEIC 已經在用的 ISOBMFF box walker）
- `js/pyre.js`，Python `re` 與 `str` 的語意（`\w`、`\b`、`\s`、`\d`、`.`、`str.strip`、`str.splitlines`、`IGNORECASE`），給必須逐字對上 CPython 而不是「差不多」的移植使用
- `js/container_meta.js`，`container_meta.py` 文字標記那半的移植（SVG、HTML 與 Markdown frontmatter 的檢查與清除、把內嵌的 `data:image/…` URI 丟回圖片清除器、共用的生成器鍵名詞彙）。該檔的 ZIP 與 PDF 那半沒有移植，在瀏覽器裡也沒有對應物。
- `js/stylometry.js`，`score_stylometry.py` 的移植（burstiness／MATTR／AI 片語密度；啟發式，不是浮水印偵測器）
- `js/zh_style.js`，本專案自製的中文 AI 腔啟發式（不是上游移植；見上方 zh-style 一節）
- `js/gumbel.js`，`detect_gumbel.py` 的移植（keyed-Gumbel／EXP 同金鑰重放，自帶同步版 SHA-256 與 HMAC，因此不需要 `crypto.subtle`，也不需要 secure context）
- `js/engine.js`、`js/engine_ops.js`、`js/worker.js`，瀏覽器允許時，引擎的工作會跑在 Web Worker 裡。`engine_ops.js` 是不含 DOM 的操作表，兩邊都會載入它，所以 worker 與主執行緒跑的是同一份程式碼，不是兩份會各自漂移的副本。引擎完全不在頁面的 script 標籤裡：worker 自己載入一份，主執行緒因此從不抓取也不編譯它們。直接從檔案系統開啟的頁面起不了 worker，此時 `engine.js` 才把它們載進頁面並就地呼叫同一張表，呼叫端分辨不出差別。
- `js/detectors.js`，檢測器的偵測器註冊表：字元、中繼資料、統計三層共用一種結果契約，加上給總結與前後對照用的 `summarize()`／`compare()`
- `js/api.js`，`/health /capabilities /inspect /clean /detect` 的客戶端，以及選用的 `/llm-config`＋`/llm` 改寫呼叫與 `/stat-config`＋`/stat` sidecar 呼叫
- `js/i18n.js`、`js/app.js`、`css/app.css`、`index.html`，UI（英文／繁體中文／簡體中文、淺色／深色、支援鍵盤操作）。語系依 `navigator.languages` 判斷並記在 `localStorage`；新增語言只需在 `js/i18n.js` 的 `LANGS` 加一列、再加一本字典。
- `tests/test_layer_a_parity.py`、`tests/test_image_meta_parity.py`、`tests/test_av_meta_parity.py`、`tests/test_stylometry_parity.py`、`tests/test_gumbel_parity.py`、`tests/test_container_meta_parity.py`、`tests/test_contains_any_parity.py`、`tests/test_c2pa_prov_scan_parity.py`、`tests/test_finding_confidence_parity.py`，與上游 checkout 的跨引擎 parity 測試（缺少 `node` 或該 checkout 時會跳過，所以整套測試要用 `-rs` 跑）
- `tests/test_pyre_semantics.py`，直接拿 `js/pyre.js` 對 CPython 的 `re` 比對，而不是只透過用到它的移植去比。一條現行樣式剛好踩不到的轉譯規則，對每一套 parity 測試都是隱形的。
- `tests/test_i18n_keys.py`，三個語系必須有相同的字串鍵，且 `index.html` 裡每個 `data-i18n` 都解得開。這種缺口在執行期看不出來，因為 `t()` 會靜靜 fallback。
- `tests/test_av_exts_consistency.py`，`js/app.js` 自己那份音影副檔名清單必須與 `AvMeta.AV_EXTS` 相同。頁面在任何引擎載入之前就要用它來分流，所以讀不到引擎那一份。
- `serve_local.py`，同源靜態伺服器 + `/api` 代理、選用的 `/llm` 改寫代理，以及選用的 `/stat` sidecar 代理
- `sidecar/`，統計型偵測器 sidecar（有自己的 `requirements.txt`；永遠不是頁面的一部分）
- `scripts/check-upstream.mjs`，以 `node scripts/check-upstream.mjs` 執行；以 `scripts/upstream-sources.json` 記錄的雜湊比對上游 Python 模組（只移植了一部分的模組，可以在來源上加 `slice`，改成追蹤單一定義而非整個檔案）；`.github/workflows/upstream-check.yml` 每天執行它與 parity 測試，任一訊號觸發就開 issue。parity 抓行為改變，雜湊抓測試涵蓋不到的變動（例如上游新增了一種格式）。

沒有建置步驟，執行期零相依。CSP：`default-src 'self'; connect-src *`（後者是為了讓你能指向自己的伺服器）。

## 版本紀錄

各版完整說明見 [releases](https://github.com/ivanusto/unmark-web/releases)。

### [v0.14.1](https://github.com/ivanusto/unmark-web/releases/tag/v0.14.1)

- **XLSX 與 PPTX 比照其他需要伺服器的文件列出。** 上游服務原本就能清理這兩種格式，連上伺服器後把檔案拖進頁面也能處理。但檔案選擇器沒有列出它們，格式說明沒有提到，沒有伺服器時還會顯示「不支援的檔案類型」，而不是提示需要伺服器。舊的二進位格式 `.xls`、`.ppt` 上游同樣不支援，請先另存成 `.xlsx` 或 `.pptx`。
- 新增一組測試，比對頁面的格式分流、檔案選擇器、三個語系的格式說明與上游的清單，避免某個格式又在其中一處漏列。
- 已知問題在上游服務，不在本頁：Office 檔案同時含有空的文字元素與隱形字元時，上游 v0.7.0 可能把檔案寫壞。[#482](https://github.com/guillaumemeyer/watermarks-remover/pull/482) 已在上游 `main` 修正，見「連接伺服器」一節。
- 2246 個測試。

### [v0.14.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.14.0)

- **連接伺服器時，除非你要求，否則不再改寫 TXT 檔。** 上游的 `/clean` 預設會對純文字執行 Layer B 改寫，所以 `.txt` 拿回來時已被模型改過用字，沒有設定模型時則以 400 失敗。頁面現在會送出 `layer_b: false`（[#474](https://github.com/guillaumemeyer/watermarks-remover/pull/474)），只移除隱形字元。新的核取方塊「讓伺服器改寫 TXT 檔（Layer B）」可以重新開啟改寫。上游 v0.7.0 不認得這個選項，頁面會改在本機清理，並在結果卡片註明。
- **「保留非 AI 中繼資料」在伺服器上也適用於 Office 文件。** 預設不勾選，此時 DOCX、XLSX、PPTX 的標題、修訂次數、狀態與語言也會清空（[#476](https://github.com/guillaumemeyer/watermarks-remover/pull/476)），與上游自己的 `clean_file.py` 規則相同。要保留請勾選。上游 v0.7.0 對 Office 文件不理會這個設定，標題會保留。
- 2242 個測試。

### [v0.13.2](https://github.com/ivanusto/unmark-web/releases/tag/v0.13.2)

- **HTML 含自閉合的 script 標籤時，引擎不再卡死。** `<script src="app.js"/>`、`<script ... />` 或 `<script/type=...>` 後面若有 `</script>`，屬性掃描會進入無窮迴圈，檢查與清除都一樣，檔案永遠處理不完（從 `file://` 開啟的頁面則會整個凍結）。現在屬性之間的 `/` 依 HTML 規則視為分隔字元。移植自 [#481](https://github.com/guillaumemeyer/watermarks-remover/pull/481)。
- **SVG 裡的空元素 `<metadata/>` 不再連圖形一起刪掉。** 它原本被當成開始標籤，與後面的 `</metadata>` 配對，中間的內容全部遭到刪除。現在會略過空元素，屬性值引號內的 `>` 或 `/>` 也不再被當成標籤結尾。`<x:xmpmeta>` 同樣適用。移植自 [#482](https://github.com/guillaumemeyer/watermarks-remover/pull/482)。
- **保留 `claude:viewport-fit-sides`。** Claude Artifact 頁面用這個 `<meta>` 控制版面，它不是來源標記。同一個標籤裡的其他廠商名稱，以及 `content` 裡的 AI 標記，仍然會抓出來。移植自 [#462](https://github.com/guillaumemeyer/watermarks-remover/pull/462)。
- 掃描器若停止前進，parity 測試會在 30 秒後失敗，不再無限等待。
- 2217 個測試。

### [v0.13.1](https://github.com/ivanusto/unmark-web/releases/tag/v0.13.1)

- **字元類別在不分大小寫時比對 `İ`、`ı` 的方式與 CPython 一致。** CPython 在不分大小寫比對時，把 `i`、`I`、`İ`（U+0130）、`ı`（U+0131）視為同一類，字面字元與字元類別都一樣，所以 `[a-z]` 加上 `re.I` 也會比對到 `İ` 與 `ı`，`[^a-z]` 則不會。`js/pyre.js` 原本只展開單獨的 `i`，碰到含 `i` 的字元類別或範圍就漏掉這兩個字元，因為 JS 的 `/iu` 不會把它們折成 `i`。現在只要字元類別涵蓋到這一類（包括範圍與 `\xHH`、`\uHHHH` 端點），就會補上整組；類別外的 `ı`、`İ` 及其跳脫寫法也一併展開。目前移植的樣式都沒有用到這種寫法，所以清除與評分結果不變。新增的測試以 44 個樣式，對所有有大小寫行為的碼位與 CPython 逐一比對。
- 類別開頭的 `]` 與字面的 `-` 在產生的 JS 中改為跳脫，與 Python 的解讀一致。
- 仍有一個差異，已用測試釘住：U+0345（希臘文組合下標 iota）。CPython 的 `\w` 不會比對到它，但在 `/iu` 下它會折成 `ι`，沒有 regexp modifiers 就無法區分兩者，而目標引擎還不是每個都支援。
- 2155 個測試。

### [v0.13.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.13.0)

- **檔案開頭的 UTF-8 BOM 會保留。** [#456](https://github.com/guillaumemeyer/watermarks-remover/pull/456) 把開頭的 `EF BB BF` 視為編碼簽章（Windows PowerShell 5.1 與 Excel CSV 需要它），不是 Layer A 的 `U+FEFF` 載體。頁面現在處理 Markdown、HTML、SVG 與純文字時，先把它分離、清除後再補回；出現在其他位置的 `U+FEFF` 照樣移除。純文字也改用與上游相同的解碼方式，不合法的 UTF-8 位元組會原樣保留，不再變成 `U+FFFD`。
- **沒有刪掉任何 key 的 Markdown frontmatter 逐位元組保留。** 同一個 commit 讓沒有刪 key 的區塊不再重建，所以 CRLF 換行得以保留；有刪 key 的區塊用原本的換行重建，整個區塊被移除時也不再吃掉內文開頭的空行。
- **`data-ai*` 屬性只在真正的開始標籤內讀取。** [#416](https://github.com/guillaumemeyer/watermarks-remover/pull/416) 把全文比對換成理解引號的開始標籤掃描：值裡含另一種引號時會整段取出，寫在頁面內文裡的 `data-ai="..."` 也不再被回報或刪除。
- **只在句子開頭處切句。** [#418](https://github.com/guillaumemeyer/watermarks-remover/pull/418) 讓 `extract_sentences` 不再在「U.S.」、「2.0」、「e.g.」後面切開，並且在任何文字系統的大寫字母前都能切，這會改變文體分數所依賴的句長變異。
- **OGG、Opus、AAC 需要伺服器。** [#328](https://github.com/guillaumemeyer/watermarks-remover/pull/328) 讓音訊格式判斷認得 Ogg page 與 ADTS 標頭，並把這些檔案交給上游的 ffmpeg 流程。瀏覽器引擎為了對齊而照樣移植判斷邏輯，但頁面把這三種格式列為需要伺服器，不會把原封不動的檔案當成已清除的結果提供下載。
- **更快，輸出不變。** node 22、暖機後三次取中位數：Inspector 檢查 250 萬字元的 HTML 頁面 99 → 9 ms（沒有 `data-ai` 時 2 ms），1 MB 英文的文體分數 377 → 124 ms，清除 50 MB 以 ASCII 為主的純文字 7.9 → 2.2 秒，2000 萬字的中文 4.0 → 2.6 秒。成本原本集中在正規表示式的字詞邊界，`js/pyre.js` 現在在字面文字字元旁只輸出一個 lookaround；以及 Layer A 逐字元的記帳，現在改為整段複製沒有變動的部分，並讓 ASCII 略過分類。清除含 `data-ai` 屬性的 HTML 由 5 → 9 ms，這是上面開始標籤掃描的代價。
- 2153 個測試，十三個上游錨點（新增 `common.py#utf8-bom`），其中四個更新到上游 `43f0c34`。

### [v0.9.2](https://github.com/ivanusto/unmark-web/releases/tag/v0.9.2)

- **跨越多行的 Markdown frontmatter 值現在會整段掃描。** `key: >` 或 `key: |` 區塊純量、換行的一般值、`- item` 清單，值都在 key 之後的幾行，而兩個引擎只讀 key 所在那一行，所以放在後續行的 `generated by ChatGPT` 清除後仍然留著。[#402](https://github.com/guillaumemeyer/watermarks-remover/pull/402) 在值檢查前先把後續行接起來，`inspect_markdown` 與 `clean_markdown` 都一樣，命中時照舊整個 key 連同底下內容一併刪除。區塊內的空行與註解會略過，agent 定義的多行 `description` 仍會檢查。
- **引號內的 `>` 不再讓 `<meta>` 標籤提早結束。** [#401](https://github.com/guillaumemeyer/watermarks-remover/pull/401) 讓標籤比對跳過帶引號的屬性值，所以 `content="Compare Claude > GPT-4o"` 會被當成一個完整標籤：擁有者自己的描述不再被誤判，清除後也不會留下零碎文字，`>` 後面的標記也不再被藏起來。
- **`_meta_attrs` 改為單趟向前掃描。** [#407](https://github.com/guillaumemeyer/watermarks-remover/pull/407) 換掉含反向參照的正規表示式，CodeQL 認為它對上傳文件裡的標籤有多項式 ReDoS 風險。規則維持原樣：屬性名稱以子字串比對（`filename="x"` 仍得到 `name`）、`=` 前後可有空白、未加引號的值或沒有收尾的引號不讀取、後出現的屬性勝出。
- **`data-aid`、`data-airline` 不再被當成 AI 屬性。** [#400](https://github.com/guillaumemeyer/watermarks-remover/pull/400) 讓 `data-ai` 只在後面接 `-` 或 `_` 時才繼續比對，單純的 `data-ai`、`data-ai-*`、`data-ai_*` 照舊被找出並清除，一般應用程式屬性則不動。
- 加進 `classify_finding_confidence` 的 web-extension 字串照原樣移植。本移植不會產生這類發現，因為 OOXML 的 web-extension 掃描（[#380](https://github.com/guillaumemeyer/watermarks-remover/pull/380)、[#394](https://github.com/guillaumemeyer/watermarks-remover/pull/394)）並未移植。
- 1865 個測試，十二個上游錨點，其中三個更新到上游 `5c18093`。

### [v0.9.1](https://github.com/ivanusto/unmark-web/releases/tag/v0.9.1)

- **最後一個 box 之後的少量填充位元組不再讓整檔掃描回來。** v0.9.0 跟著 #371，只在 box 走訪提前停止時才對容器的原始位元組掃 C2PA 標記，但判斷條件是「停在檔尾之前」。走訪要 8 個位元組才讀得了一個 box 標頭，所以尾端有 1 到 7 個位元組填充的完整 MP4、AVIF、HEIC 也符合條件，媒體資料裡碰巧出現的 `c2pa` 就被報成 manifest。[guillaumemeyer/watermarks-remover#382](https://github.com/guillaumemeyer/watermarks-remover/pull/382) 改成至少剩 8 個位元組才算，與清除端判斷截斷檔案的門檻相同。兩個 driver 都已跟上。真正被截斷的檔案照樣抓得到，包括在任何 ASCII 標記出現前就被切斷的 content-provenance box。
- 1778 個測試，十二個上游錨點，其中一個更新到上游 `c5297e9`。

### [v0.9.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.9.0)

- **HTML 與 Markdown 會移除交代作者是誰的註解。** `<!-- generated by ChatGPT -->` 原本在這兩種格式裡清不掉，只有 SVG 會處理來源註解。[guillaumemeyer/watermarks-remover#366](https://github.com/guillaumemeyer/watermarks-remover/pull/366) 會回報並刪除點名 AI 工具、或寫著 AI-generated、C2PA、content credential 的 `<!-- -->` 註解，所以靜態網站產生器自己的註解與 `<!-- toc -->` 這類標記會留著。Markdown 裡位於圍欄程式碼區塊內的註解不動，而圍欄從哪裡開始、到哪裡結束依 CommonMark 規則判斷：`` ``` not a close `` 這種行不會結束區塊，info string 含反引號的反引號圍欄也不算圍欄。圍欄掃描是手寫的，沒有用多行模式的 regex，因為 JavaScript 的 `^` 與 `$` 在單獨的歸位字元與 U+2028 也成立，而 Python 只在換行字元成立。
- **一個撇號不再讓頁面描述被當成來源標記。** `<meta name="description" content="Bob's favorite Claude Code skills">` 原本會被回報為 AI 中繼資料並刪除：屬性樣式遇到*任一種*引號就結束取值，所以那個值從來沒被遮掉，「Claude」被當成名稱比對到。[#373](https://github.com/guillaumemeyer/watermarks-remover/pull/373) 改為讀到真正的結束引號為止。反方向也成立：`content="Bob's C2PA manifest"` 以前只讀到 `Bob`，現在會被標出。
- **完整影片或圖片裡碰巧出現的標記位元組不再算 C2PA。** 編碼後的媒體資料本來就會偶然出現 `jumb`、`c2pa` 這類短 ASCII 字串，而檢查即使每個 box 都解析成功，仍會退回整檔掃描。[#371](https://github.com/guillaumemeyer/watermarks-remover/pull/371) 只在 box 走訪提前停止時（也就是下載被截斷，這個掃描原本的用途）才保留它。兩個 driver 都已跟上，切片 driver 受益最多：檢查一個完整的 128 MiB MP4 原本要把檔案讀兩遍（256 MiB，Node 下 395 ms），現在只讀 176 位元組的 box 標頭，不到一毫秒。
- **U+0130 的分歧結束了。** 上游以 [#364](https://github.com/guillaumemeyer/watermarks-remover/pull/364) 修掉 [#354](https://github.com/guillaumemeyer/watermarks-remover/issues/354)，作法與本移植一直以來相同，只轉 ASCII 的小寫。原本在兩個方向斷言分歧的兩條測試，現在改為斷言雙方在那些曾經分歧的輸入上一致。
- **`js/pyre.js` 依 CPython 的讀法轉譯 `.` 與 `\d`。** Python 的 `.` 只排除換行字元，JavaScript 另外還排除歸位字元、U+2028 與 U+2029；Python 的 `\d` 匹配任何 Unicode 十進位數字，JavaScript 只認 ASCII。新樣式是第一批依賴這兩者的，少了這層轉譯，新 fixture 中有四個在檢查與清理兩邊都會失敗。
- 1691 個測試，十二個上游錨點，其中五個更新到上游 `258cf20`。

### [v0.8.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.8.0)

- **不再為了找兩個子字串，就把整份文件轉成小寫兩次。** 尋找 `<script` 與 `data:image/` 的掃描器原本會複製整份檔案、把其中的 ASCII 字母轉小寫，再去搜尋那份複本，這是上游在 Python 裡的作法。改成直接對原字串做不分大小寫的搜尋，得到完全相同的位移，卻不需要那份複本；用的仍是本移植原本就選擇的「只轉 ASCII」規則，不是上游那個會改變長度的 `str.lower()`。一份 3 MiB、內嵌 1.5 MB 圖片的頁面，瀏覽器裡的清理從 1874 ms 降到 1081 ms，純引擎那一趟從 1429 ms 降到 160 ms。
- **UTF-8 的進出在可行時交給平台的編解碼器。** `decodeUtf8` 先試 fatal 模式的 `TextDecoder`，它只在輸入完全合法時成功，而合法輸入根本碰不到 CPython 的兩個錯誤處理器，答案因此相同。`encodeUtf8` 除非字串帶有不成對的代理字元，否則走 `TextEncoder`，那正是兩者唯一會分歧的地方。手寫的掃描器留給其餘情況，因為 CPython 對壞序列的精確回報方式就寫在那裡。3 MiB 的解碼從 329 ms 降到 9 ms，編碼從 138 ms 降到 12 ms。`ignoreBOM` 有開，因為不開的話 `TextDecoder` 會吃掉開頭的 U+FEFF 而 Python 不會；現在也有一條測試會在它被拿掉時失敗。
- **base64 與百分號編碼不再逐位元組拼出結果。** 一份帶內嵌圖片的文件每次清理都會把那張圖完整解碼再編碼一次，所以 `b64decode` 與 `unquoteToBytes` 改成寫進一次配置好的緩衝區，而不是往陣列推；`b64encode` 與 `quoteFromBytes` 改讀預先算好的查表。
- **Inspector 不再在繪製頁面的那條執行緒上讀檔。** 它原本會把每張圖整份讀進來，然後那些位元組又被複製一份進 worker，而兩份對頁面都沒有用處：只有引擎要它們。現在傳過去的是 `File`，在用得到的地方才讀。把一份 24 MiB 的檔案送進 worker 從 43 ms 降到 28 ms，整趟檢查從約 360 ms 降到約 340 ms，而且只配置一次而不是兩次。
- **首屏不再下載清理引擎。** 它們是這個頁面 JavaScript 的大宗，而 worker 本來就會自己載一份，所以把它們也放進頁面的 script 標籤，除了 `file://` 這個沒有 worker 可用的情況以外毫無用處。`js/engine.js` 現在只在那一種情況下自己載入它們。首次載入從十三支腳本、103 KB 的 JavaScript 降到五支、41 KB（均為 gzip 後）。
- **區分大小寫的樣式不會再比對到 CPython 不會比對的土耳其文。** `js/pyre.js` 原本不論樣式有沒有要求 IGNORECASE，都把字面 `i` 擴寫成也能匹配 `ı` 與 `İ`。現行的樣式剛好都踩不到，這正是沒人發現的原因。`tests/test_pyre_semantics.py` 現在直接拿這層轉譯去對 CPython。
- 1532 個測試，十二個上游錨點未變。這一版沒有任何一處改動會改變輸出的位元組，而 parity 測試就是證據。

### [v0.7.1](https://github.com/ivanusto/unmark-web/releases/tag/v0.7.1)

- **清理 Claude Code 的 agent 定義檔不會再刪掉它的工具授權。** 一份 `.claude/agents/*.md` 或 `SKILL.md` 會在 frontmatter 裡帶 `tools:` 與 `model:`，而 `tools` 的值經常指名帶有 claude 字樣的 MCP 伺服器。Markdown 清理在值看起來像來源標記時會丟掉**整個鍵**，所以清這種檔案會把授權與模型一起移除：檔案照樣解析得了，agent 卻靜默失去設定。[guillaumemeyer/watermarks-remover#345](https://github.com/guillaumemeyer/watermarks-remover/pull/345) 的作法是在 frontmatter 呈現 agent 定義的形狀時豁免那些鍵，也就是同時有 `name`、`description`，以及 `tools` 或 `allowed-tools` 其中之一；這是在沒有路徑可看的情況下辨認檔案的方式。值一律照掃，所以 `description: Generated with Claude Code` 仍會被抓到、仍會被清掉；三個鍵只有兩個則是普通 frontmatter，不予豁免。
- **指名生成工具的鍵，現在認得更多寫法。** `generated-with:`、`generated_with:`、`made-with:`、`written-by:`、`produced_by:`、`authored-by:` 都算生成器命名鍵，所以它們的值裡出現純廠商名就是來源標記。在自由文字裡，`generated with`、`created by`、`written using` 這一族的措辭本身就是標記，而純廠商名不是：「Claude Monet painted this」仍然只是一句描述。
- 新的 parity 錨點：`container_meta.py` 的 `#ai-vocabulary` `10bfb05e2945`、`#markdown` `868ad8818b39`。1446 個測試。

### [v0.7.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.7.0)

- **SVG、HTML 與 Markdown 現在在本機清理，不必再交給伺服器。** 這三種格式從第一版就在接受清單裡，但只當成文字處理：對內容套用 Layer A，然後用一行 findings 說裡面的中繼資料要靠 Python 服務。上游 `container_meta.py` 的文字標記那半其實是純正則與字串處理，沒有 zipfile、沒有 PDF、沒有 subprocess、也沒有網路，原封不動就能在頁面裡跑。SVG 會失去 `<metadata>` 與 `<x:xmpmeta>` 區塊、XML 的 DOCTYPE 與 ENTITY 宣告（[#288](https://github.com/guillaumemeyer/watermarks-remover/pull/288)）、帶 AI 標記的註解，以及根元素上像生成器的屬性；HTML 會失去指名生成器的 `<meta>` 標籤、JSON-LD 來源標記區塊與 `data-ai*` 屬性，而單純的 CMS generator 標籤會留著；Markdown 會失去 AI frontmatter 鍵連同其下的巢狀行。三者共通：內嵌的 `data:image/…` 會被丟回本移植早就有的 PNG、JPEG、WebP、ISOBMFF 清除器，然後才對內容套用 Layer A，這個順序與上游 `clean_container` 一致。
- **不是有效 UTF-8 的檔案會逐位元原樣回來。** 上游對這些格式用 `surrogateescape` 解碼、最後再編碼回去；而本頁先前是用 `File.text()` 讀，遇到非法位元組會換成替換字元，於是檔案是被改寫而不是被清理。上游用到的兩種解碼模式都在 `js/container_meta.js` 裡手寫出來，因為 `TextDecoder` 兩種都不提供，而且是直接拿隨機位元組對 CPython 驗證。
- **有一個上游缺陷我們刻意不跟。** `_iter_script_blocks` 與 `_iter_data_uris` 會先把整份文件轉小寫來找 `<script` 與 `data:image/`，再拿結果的位移去切原字串。這只在轉小寫不改變長度時成立，而 `U+0130`（帶點的大寫 I）在 Python 與 JavaScript 裡都會變成兩個字元。只要檔案稍早處有一個這種字元，上游的 `inspect_html` 對一份 JSON-LD 寫著 `trainedAlgorithmicMedia` 的文件會回報「沒發現」、`clean_html` 也不會動它，而內嵌的 PNG 會被解析成 MIME 類型 `ng` 加一段被截斷的 payload。一個土耳其文或亞塞拜然文的字元就夠了。本移植只轉 ASCII 的小寫，長度不可能改變。已回報為 [guillaumemeyer/watermarks-remover#354](https://github.com/guillaumemeyer/watermarks-remover/issues/354)；這個分歧在兩個方向都有斷言，上游若修好會立刻失敗提醒。*上游已以 [#364](https://github.com/guillaumemeyer/watermarks-remover/pull/364) 用相同方式修好，自 v0.9.0 起雙方一致。*
- **引擎搬進 Web Worker。** 64 MiB 的圖片要在一趟同步流程裡掃描並重建，keyed-Gumbel 每個 token 要做四次純 JS 的 SHA-256 壓縮，文風統計的樣式表則是每條樣式都掃過全文一次（本機實測：1 MB 純 ASCII 為 383 ms，同一段文字帶零寬字元則是 1692 ms）。這些現在都不在繪製頁面的那條執行緒上。`File` 以參照傳遞，清理後的位元組以轉移方式傳回，兩個方向都不複製。直接從檔案系統開啟的頁面起不了 worker，此時同一張操作表就地執行，呼叫端分辨不出差別。
- **檢測器分頁不再拒絕清理分頁收得下的錄影。** 它先前整份讀入，對音訊與影片也套用 64 MiB 上限，而清理分頁自 v0.4.0 起就因為切片 driver 而豁免它們。偵測器的 input 契約現在可以帶位元組或帶 `File`，五個中繼資料偵測器共用同一趟標頭掃描。
- **本機上游 checkout 過舊會讓整輪測試中止。** `tests/test_contains_any_parity.py` 在自己的 `skipif` 之外、於 import 期讀取一個標記清單，那裡的 `AttributeError` 會終結所有檔案的收集：*965 collected, 1 error*。現在改用 `getattr` 讀取，缺少清單的那組會以 skip 回報，而不是無聲消失。
- dropzone 一行說 EPUB 需要伺服器、下一行又提供它；兩份 README 的逐行移植清單都漏了自 v0.4.0 就在的 `av_meta.py`；三個語系各有兩個沒人用的字串鍵。九支 script 移進 head 並加上 `defer`，讓下載與解析重疊而不是排在它後面。
- 新的 parity 錨點：`container_meta.py` 以六個切片追蹤，因為它有 4000 行，而其中大部分是本專案沒有對應物的 ZIP 與 PDF 處理。檢查現在涵蓋十二個來源。1403 個測試。

### [v0.6.2](https://github.com/ivanusto/unmark-web/releases/tag/v0.6.2)

- **PNG 文字區塊不再能無上限解壓**。[guillaumemeyer/watermarks-remover#308](https://github.com/guillaumemeyer/watermarks-remover/pull/308) 把解壓後的 `zTXt`／`iTXt` 內容上限訂在 1 MiB：PNG 的文字欄位是中繼資料，不是文件，而幾百 KB 精心構造的 deflate 可以膨脹成幾百 MB，接著標記掃描還會把它再複製一份。這種區塊現在由 `inspectPng` 回報為「未完整檢查」，而不是安靜地從檢測結果裡消失；`stripPng` 連「保留非 AI 中繼資料」模式都會把它移除，因為沒人讀得完的區塊，也沒人能替它背書。同一個改動也讓 deflate 串流中途斷掉的文字區塊被掃描到它解得出來的地方為止，而不是整塊丟掉。
- **截斷的 ID3v2 標籤會被回報，而且音訊留得住**。[guillaumemeyer/watermarks-remover#201](https://github.com/guillaumemeyer/watermarks-remover/pull/201)：MP3 的 ID3v2 標頭宣告的標籤長度超過檔案實際內容時，舊路徑會整個穿過去，把一個從頭到尾沒讀完的檔案回報成乾淨。現在它會被回報為截斷，連同殘存位元組裡找得到的標記；清理則把讀不懂的標籤丟到第一個有效的 MPEG frame 標頭為止（除了 sync word，還要檢查版本、layer、位元率、取樣率與 emphasis，因為看起來像 sync word 的兩個位元組不等於一個音訊 frame）。整個檔案裡找不到這種標頭時原封不動保留，而不是被清空。兩個 driver 都帶著它，slice driver 以重疊分塊掃描找出 frame 標頭，不把檔案讀進記憶體。
- 新的 parity 錨點：`image_meta.py` `bd5d9f19f370`、`av_meta.py` `f012ed17276c`。

### [v0.6.1](https://github.com/ivanusto/unmark-web/releases/tag/v0.6.1)

- **說明文字移到工具下方**。v0.6.0 把它放在上面，結果把輸入框擠出第一屏：來清檔案的人得先捲過一段描述這個檔案的文字，才碰得到它。現在它以「關於 Unmark」的形式放在分頁面板下方，中間隔一條分隔線，三張卡片與對警語的份量都不變。
- 三張卡片的圖示拿掉了。警語卡片上緣那條赭色線自己就撐得起強調。

### [v0.6.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.6.0)

- **頁面現在會說明自己是做什麼的**。以前來到示範頁的人只看到一行副標和一排分頁，其餘全靠自己推敲。現在第一屏有一段引言與三張卡片：它移除什麼、**它移除不了什麼**、以及為什麼輸出可以被信任。中間那張卡片的份量與另外兩張相同，不是附註，因為「中繼資料沒了」與「浮水印沒了」是兩種不同的主張，而這個差別正是「檢測器」分頁存在的全部理由。標題、meta 描述與副標都改成以移除浮水印開頭，而不是列出支援的檔案格式。
- **Morandi 配色，淺色與深色皆備**。低彩度、偏灰的色相落在暖中性底色上：尤加利綠作為主色，鼠尾草綠、赭黃與褪色赤陶負責狀態，頁面底色是未漂亞麻或暖炭黑。所有顏色現在都來自 token，包括原本散落在樣式表各處、直接寫死的十三個顏色。
- **配色的無障礙宣稱是測出來的，不是講出來的**。`tests/test_theme_contrast.py` 會從 `css/app.css` 解出 token，在兩種主題下檢查每一個文字與標籤顏色，對上它可能落在的每一種底色都要通過 WCAG AA（4.5:1），半透明的卡片底色會先疊在頁面底色上再算。淺色主題若漏了覆寫某個顏色 token 也會失敗，否則深色的值會安靜地留在淺色底上。
- 副標在 560px 以下隱藏，那裡它會折成五行，把頁首控制項擠出同一列。

### [v0.5.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.5.0)

- **AVIF、HEIC、MP4、MOV 裡的 C2PA manifest 改以 user type 辨識，不再靠字串比對**。C2PA 在 BMFF 容器裡是把 manifest 放進一個 user type 為 `d8fec3d6-1b0e-483c-9297-5828877ec481` 的頂層 `uuid` 盒，而不是放進 `c2pa` 盒。本移植原本只特判 XMP 的 user type，其餘靠在 payload 裡找 ASCII 的 `c2pa`／`jumb`，所以兩者都沒有的 manifest（附屬的 `merkle` 盒、二進位 manifest store）在全清模式下是碰運氣抓到，在「保留非 AI 中繼資料」模式下則完全漏掉。移植自上游 #264，等長 `free` 盒的取代方式不變，清理後的檔案長度與媒體 offset 依舊不動。
- **文風統計不再替量不到的樣本打分數**。低於 30 字的校準下限時，分數與信心等級是「沒有」，而不是 `0.0`／`CLEAN`，檢測器會說樣本太短，而不是顯示一個破折號。每份報告另外帶一個 `density_tier`，標記表也多了二十條樣式。移植自上游 #258。
- **Layer A 的空白同形字屬於資訊性，不是「可能」**（上游 #273），改在本移植從上游 `common.py` 鏡射的信心分級輔助函式裡。
- **漂移檢查現在能追蹤單一定義**。`common.py` 沒有整份移植，只有 `classify_finding_confidence`，所以對整個檔案取雜湊等於上游每動它一次就開一張 issue。`scripts/upstream-sources.json` 的來源現在可以帶 `slice`，`common.py` 就是這樣追蹤的。在此之前，#273 那次改動在這裡是看不見的。
- **CI 一直在替別人的測試打分數**。`pytest -q` 是從 repo 根目錄跑的，而 workflow 也會在那裡 checkout `upstream/`，所以本專案的結論裡混進了上游自己的測試。兩個 workflow 現在都跑 `pytest tests/ -q -rs`；加 `-rs` 是因為 parity 檔案在找不到上游模組時會自己跳過，否則那是一次無聲的通過。
- 新的 parity 錨點：`image_meta.py` `360da6bac49f`、`score_stylometry.py` `57dcbd2cb1ec`，以及以 slice 追蹤的 `common.py`。

### [v0.4.2](https://github.com/ivanusto/unmark-web/releases/tag/v0.4.2)

- **介面終於說出它會處理音訊與影片**。自 v0.4.0 起引擎就會清理與檢測 MP4／MOV／M4A／M4V、MP3、WAV、FLAC，檔案選擇器也一直接受，但品牌副標、「檔案」分頁標籤、兩行拖放說明、檢測器的按鈕與空狀態、頁面 meta 描述全都還在描述一個只處理圖片的工具。三語系共九條字串，另加 `index.html` 裡兩處過時的英文行內備援。
- **修正一句比音影更早就錯的說法**。伺服器引擎說明寫著圖片仍在本機處理。實際上只要連上伺服器，丟進來的每個檔案都會送出去；只有貼在「文字」分頁的內容留在本機。

### [v0.4.1](https://github.com/ivanusto/unmark-web/releases/tag/v0.4.1)

- **截斷 MP4 的分歧結束了，上游採用了同一個修法**。[guillaumemeyer/watermarks-remover#242](https://github.com/guillaumemeyer/watermarks-remover/pull/242) 合併了本移植早就有的保留尾段寫法，因此 `tests/test_av_meta_parity.py` 現在斷言兩邊一致，而不是斷言兩邊不同。#242 另外加了一個 `inspection_incomplete` 旗標，`clean_av` 會把它併進 `still_has_ai_metadata`；`cleanAv` 與 `cleanAvFile` 以 `inspectionIncomplete` 帶著它，截斷的檔案會被回報為無法確認，而不是乾淨。
- 新的 parity 錨點：`av_meta.py` `579b01cbac34`。

### [v0.4.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.4.0)

- **音訊與影片**（`js/av_meta.js`，移植自上游 `av_meta.py`）：MP4／MOV／M4A／M4V、WAV、MP3、FLAC，全部在瀏覽器裡完成。MP4 直接重用支撐 AVIF／HEIC 的那套 ISOBMFF box walker。
- **清理影片不等於得把它整個抱著**。引擎在同一組原語上提供兩個 driver：整檔緩衝那個由 parity 測試對上游把關，切片 driver 則透過 `File.slice()` 走標頭、回傳由原檔切片組成的 `Blob`。128 MB 的 MP4 只讀 0.32 KB，輸出逐位元相同。64 MiB 的瀏覽器上限對音訊與影片不再適用。
- **截斷的 MP4 會保住媒體**。上游的 `_strip_moov_udta` 從解析成功的 box 重建檔案、把其餘丟掉，動作清單卻寫著保留了尾段；本移植保留它，就像上游 #182 對 PNG 與 ISOBMFF 已經確立的做法。已報 [guillaumemeyer/watermarks-remover#240](https://github.com/guillaumemeyer/watermarks-remover/issues/240)，在它合併之前記錄於 `scripts/upstream-sources.json`。
- 檢測器分頁透過同一組中繼資料偵測器回報音訊與影片的發現，並且會拒絕超過自身上限的檔案，而不是照讀不誤。
- 新的 parity 錨點：`av_meta.py` `992981922d27`。

### [v0.3.1](https://github.com/ivanusto/unmark-web/releases/tag/v0.3.1)

- **另外五個字元後面的 emoji 呈現選擇器**（上游 #200）：`U+203C`、`U+2049`、`U+2139`、`U+2934`、`U+2935` 的 Emoji 屬性為是，但落在原本判斷式涵蓋的區塊範圍之外，因此它們後面的 VS16 會被移除，emoji 就退回文字字形。
- **保留非 AI 中繼資料時，良性的 JPEG 註解會留下**（上游 #216）：`COM` 區段是沒有鍵名的自由文字，所以現在只有在開啟*移除全部中繼資料*、或註解確實帶有來源標記時才移除。`Generated by ImageMagick` 與 `Claude Monet` 是註解文句，不是證據。
- **JPEG 的整檔 C2PA 位元組掃描收窄**（同一項變更）：`jumb` 與 XMP 的 InstanceID 命名空間在一般檔案裡本來就會出現，因此它們單獨出現不再讓一張 JPEG 被判定為 C2PA；出現在已解析的 APP 區段裡則仍然算數。
- **標記掃描不再把整個檔案組成字串**：`containsAny` 改為在首位元組分派表後面直接掃位元組。以 24 MB 的 HEIC 實測，應用程式那一輪 inspect、clean、再 inspect 從 2936 毫秒降到 121 毫秒，輸出完全相同。`tests/test_contains_any_parity.py` 把它釘在上游的 `_contains_any` 上。
- Parity 錨點更新為 `text_unicode.py` `ed86ed9715f4` 與 `image_meta.py` `3bde868717f5`。

### [v0.3.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.3.0)

- **瀏覽器端的 Keyed-Gumbel（EXP）偵測**（`js/gumbel.js`，移植自上游 `detect_gumbel.py`）。第一個不需要 sidecar、不需要模型權重、也不需要連外的統計型偵測器，所以線上版也能得出判定。它是同金鑰重放：判定為「乾淨」的意思是*不是這把金鑰*，不是*沒有浮水印*。
- **Layer A 強化**（上游 #133）：`U+180F`、`U+3164`、`U+FFA0` 緊鄰自身書寫系統時保留、漂浮時移除；Unicode 非字元與保留的預設可忽略字元改為移除類；緊鄰自身書寫系統的排版控制字元（埃及聖書體象限、Duployan 速記、音樂符號連桿）予以保留。
- **圖片容器**（上游 #176、#182、#183）：被移除的 ISOBMFF 盒改成就地覆寫為等長的 `free` 盒，因此清理後的 AVIF／HEIC 大小不變，檔案後段的媒體 offset 也仍然有效；被截斷的 PNG chunk 或 ISOBMFF 盒會保留尾段，不再一邊丟掉一邊宣稱檔案本來就是乾淨的。
- Parity 錨點更新為 `text_unicode.py` `ab0197b06263`、`image_meta.py` `78e5a67db243`，以及新增的 `detect_gumbel.py` `f908272084cd`。

### [v0.2.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.2.0)

- **檢測器（Watermark Inspector）**：第三個分頁，對同一份輸入跑過每個偵測器並分別回報，涵蓋字元、中繼資料、統計三層，共用同一種結果契約（`js/detectors.js`）。
- **文風統計**（`js/stylometry.js`，移植自 `score_stylometry.py`），上限是「不確定」，因為啟發式不是浮水印偵測器。
- **統計層 sidecar**（`sidecar/unmark_stat.py`）：以 `transformers` 內建的參考偵測器做 Kirchenbauer／KGW 與 SynthID-Text 偵測，由 `serve_local.py --stat-upstream` 同源代理。僅限本機，預設關閉。

### [v0.1.0](https://github.com/ivanusto/unmark-web/releases/tag/v0.1.0)

首個版本。瀏覽器端的 Layer A 文字清理與圖片容器清理、三個語系、`serve_local.py` 後面選用的本機 AI 改寫，以及把兩支引擎釘在上游的 parity 測試。

## 致謝與授權

MIT，見 [LICENSE](LICENSE)。字元表、判斷規則與容器解析器衍生自 watermarks-remover，© watermarks-remover contributors，MIT；上游聲明保留於 [NOTICE](NOTICE)。請僅用於你擁有或已獲授權修改的內容，參見上游的[倫理說明](https://github.com/guillaumemeyer/watermarks-remover/blob/main/skills/remove-ai-marks/references/ethics.md)。
