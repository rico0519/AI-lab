# Intra 企業知識助理

給換班接手案件的客服使用。用客戶代號或工單編號查最新處理進度、下一步和原始紀錄，由客服主管核對並發布交接，由 IT 設定客服可查的客戶範圍。所有 DEMO 工單和帳號都是自編資料。

## 閱讀順序

1. [期末專題簡報](docs/Intra-企業知識助理-期末專題.pptx)　看客服使用情境、前後台與 RAG 資料流、驗證與落地。第 14 頁是單一課程的延伸應用。
2. [Colab DEMO](docs/Intra-企業知識助理-DEMO.ipynb)　下載筆記本，上傳到 Colab 並選「執行階段 → 全部執行」。第 3 格顯示網頁。瀏覽器無法顯示預覽時，第 4 格可直接操作同一個後端。瀏覽器版本的客服查詢、權限和發布流程都能在這裡示範。
3. [技術架構與地端 AI 交接](docs/技術架構與地端交接.md)　看 API、權限和版本設計，以及可交給地端 AI 的延續開發說明。

## 現場怎麼操作

1. 在 **客服前台**選「以客服 A 進入」，查「客戶 C-017 的確認信問題處理到哪了？」。點引用可讀 T-104 的 12/08 紀錄 v1，顯示「待重寄」。
2. 切成 **客服 B** 試問同一題。B 預設只有 C-023 的權限，回答不會包含 C-017 的來源或工單內容。
3. 到 **管理後台**以「客服主管」身分進入，打開 C-017 的 v2 草稿，按「預覽發布前後」，核對從「待重寄」變成「已重寄、待客戶確認收件」，再確認發布。
4. 回前台重新選客服 A，查同一題。現在會取用 v2 與 12/09 紀錄。IT 管理員也可在後台調整 A 或 B 的客戶查閱範圍，變更會套用到後續查詢及來源頁。
5. 準備一題缺乏原文依據的問題做驗證。例如「客戶 C-017 的確認信可以改用簡訊傳送嗎？」目前會找到確認信進度，但工單沒有回答傳送管道。

同一個瀏覽器的兩個入口共用登入狀態。展示不同身分時，可以選擇切換身分，或用獨立瀏覽器視窗維持客服和主管身分。Colab 完成一輪後，重設 Colab 執行階段再執行可還原示範資料。

## 前後台與伺服器

### Linux 離線 DEMO

從 [GitHub 下載 Linux 離線包](https://codeload.github.com/rico0519/AI-lab/tar.gz/refs/tags/linux-offline-v1)。在新的 Linux x86_64 電腦上解壓縮，進入 `AI-lab-linux-offline-v1` 後執行 `./start.sh --open`。壓縮檔含 Python、套件、中文檢索模型和編譯後的網頁。服務就緒後會嘗試開啟本機瀏覽器，前後台網址也會印在終端機。

按 Ctrl+C 結束。已完成一輪示範時，可執行 `./start.sh --open --fresh` 建立一份從初始狀態開始的自編資料庫。預設使用本機 3000 埠，有其他程式使用時會另外選一個本機埠並印出網址。

在 Linux x86_64 建置此壓縮檔時，先建好 `web/dist`，再使用有 `uv` 的建置環境執行 `python3 scripts/build_linux_demo.py`。成品會輸出到 `dist/`。

### 網址

| 入口 | 本機網址 | 功能 |
| --- | --- | --- |
| 客服前台 | [127.0.0.1:3000/](http://127.0.0.1:3000/) | 查工單、檢視來源、切換客服身分 |
| 管理後台 | [127.0.0.1:3000/admin](http://127.0.0.1:3000/admin) | 主管預覽與發布，IT 管理客戶查閱範圍 |

前後台由同一個 FastAPI 程序提供，資料存放在執行該程序的機器。Colab 會在當次 Google 執行階段開啟自己的服務，請用筆記本輸出的入口。Codex Cloud 中執行時，可讓服務監聽 `0.0.0.0:3000`，由環境的 HTTP Preview 提供帳號驗證後可開啟的網址。

### 從原始碼啟動

需要 Python 3.12、Node.js 22.12 以上及 npm。

```bash
git clone https://github.com/rico0519/AI-lab.git
cd AI-lab
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
python -m uvicorn intra.api:app --host 127.0.0.1 --port 3000
```

macOS 和 Linux 可用 `INTRA_DATA=./data/rehearsal-2 python -m uvicorn intra.api:app --port 3000` 測試新資料庫。Windows 可用 `py -3.12 -m venv .venv`，並以 `.\.venv\Scripts\python.exe` 取代各行的 `python`。

Colab 筆記本由 `python scripts/build_colab.py` 使用 `uv` 封裝已建置的網頁及 Linux x86_64 的 Python 3.10～3.14 所需網頁套件。執行時直接使用內附套件及 BM25 文字檢索。Linux 離線包另包含中文向量模型。

### 驗證現況

以自編工單為對照，人工讀取生效紀錄與原型查詢都掌握發布前後兩個狀態，兩組各 2/2。瀏覽器實際跑完客服查詢、拒絕跨客戶查閱、主管預覽與發布，以及 IT 調整權限。原型會保留來源與版本，也有相似問題錯配的例子。正式客服試用與意願仍待蒐集。

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

實測版使用 SQLite、中文 Embedding 和混合檢索，預設附可核對的工單摘錄。選配地端 Ollama 可加上生成。簡報裡的 PostgreSQL／pgvector、BGE-M3 與 Cross-Encoder 是規模化時的技術設計。DEMO 完成基本操作不會產生 LLM API 費，正式導入的運算、人力及維護成本需依環境估計。
