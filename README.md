# 回聲課堂 · ListenLab

**可回溯原音的 AI 課堂複習平台。** 服務對象是每週用課堂錄音補筆記或複習、常要回頭找某段講解的學生。輸入術語或記得的例子，找到逐字稿片段，直接跳到對應時間。管理員可上傳、校稿、發布與下架錄音。

## 閱讀順序

1. [期末報告 PPT](docs/期末專題報告-回聲課堂.pptx) — 按老師的六個問題編排。講者備註含 10 分鐘講稿、現場操作與對照方法。
2. [架構與地端 AI 實作規格](docs/技術架構與地端交接.md) — 技術選型、資料流、API、資料表、測試與可直接貼給 Codex 或 Claude 的指令。
3. [實測與試用紀錄](docs/實驗與試用.md) — 已完成的合成樣本測試、逐題結果、失敗與可重現的真人比較流程。
4. [後端入口](listenlab/api.py) → [轉錄](listenlab/media.py) → [檢索](listenlab/search.py) → [前台](frontend/src/student.tsx) → [管理後台](frontend/src/admin.tsx)。

## 架構

```text
React / TypeScript  ── HTTP ── FastAPI ── SQLite / 本機音檔
                                    │
   管理員上傳 → 佇列 → FFmpeg → Whisper / ONNX → 時間戳逐字稿 → 待人工發布
   學生提問   → 限定已發布錄音 → BM25 / 向量 / 混合排序 → 段落引用 → 音訊跳播
                                    └─ 選用本機 Ollama 產生有引用的回答
```

## 在本機跑起來

需要 **Python 3.12、Node.js 22.12+、FFmpeg**（包含 `libmp3lame`，可在 PATH 找到）與數 GB 可用空間。第一次安裝需連線下載套件及模型。預設為官方多語 Whisper small INT8，壓縮檔約 639 MB。課堂音訊、搜尋與校稿可在本機離線操作。

### macOS / Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/download_models.py
python scripts/load_demo.py
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn listenlab.api:app --host 127.0.0.1 --port 8765
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/download_models.py
.\.venv\Scripts\python.exe scripts/load_demo.py
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn listenlab.api:app --host 127.0.0.1 --port 8765
```

瀏覽器開啟 `http://127.0.0.1:8765/`。點「Dropout 在預測時也要開嗎？」再點結果的時間，就會定位到第 06 週的原音。`/admin` 可上傳自己的授權音檔、選擇語言、校訂與發布。`/docs` 是 API 文件。開發時另起終端執行 `npm --prefix frontend run dev` 使用 Vite，FastAPI 仍使用 8765 埠。

`scripts/load_demo.py` 匯入三份自編短講與已對齊的參考逐字稿，方便先看 UI 與重現檢索實驗。它們是合成音訊。要驗證真實 ASR 流程，請把 [示範音檔](demo/regularization.mp3) 透過管理後台當成一筆新錄音上傳。

## 驗證

安裝測試工具後可重現 API 測試與受控檢索實驗。

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
LISTENLAB_TEST_ASR=1 python -m unittest discover -s tests -v
python scripts/benchmark.py
```

PowerShell 使用 `$env:LISTENLAB_TEST_ASR = "1"` 啟用 Whisper 整合測試。官方 Whisper 模型是額外下載資產，預設測試會跳過該項。完整測試的前提為模型、FFmpeg 與示範音檔可用。

## 本機回答與資料

- 預設顯示原文片段。若已裝 [Ollama](https://ollama.com/)，先在本機啟動服務並下載支援繁體中文的模型，例如 `ollama pull qwen2.5:3b`。啟動 FastAPI 前設定 `LISTENLAB_OLLAMA_MODEL=qwen2.5:3b`，學生頁就會顯示回答選項。這個流程選配。
- 請在本機單一程序啟動 FastAPI。開發版的管理金鑰可透過 `LISTENLAB_ADMIN_KEY` 設定。沒有金鑰時，後台僅接受本機連線。
- `data/` 是私人工作資料，`.models/` 是模型，均排除於 Git。課堂實際錄音需取得使用與分享同意。需要給多位同學長期使用時，先加上帳號、課程權限和保存期限。
- [Sherpa-ONNX 模型資源](https://github.com/k2-fsa/sherpa-onnx/releases) · [spaCy 中文模型](https://spacy.io/models/zh) · [MeloTTS](https://github.com/myshell-ai/MeloTTS)
