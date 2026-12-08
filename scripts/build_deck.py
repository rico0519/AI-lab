"""Build the editable final presentation. Optionally pass screenshots and ASR timing."""

import argparse
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 13.333, 7.5
FONT = "Noto Sans CJK TC"
INK = "1B342B"
DEEP = "163A30"
GREEN = "23634C"
MUTED = "53685E"
PAPER = "F7F6EF"
WHITE = "FFFEFA"
LINE = "D7DED0"
MINT = "E5EEE1"
GOLD = "F0CE74"
LIGHT_GOLD = "F7EAC5"
RED = "983E28"
LIGHT_RED = "F6E7DE"


def rgb(code):
    return RGBColor.from_string(code)


def rect(slide, x, y, w, h, color, line=None, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        shape.adjustments[0] = 0.12
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    if line:
        shape.line.color.rgb = rgb(line)
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    return shape


def text(slide, value, x, y, w, h, size=18, color=INK, bold=False,
         align=PP_ALIGN.LEFT, leading=1.16, anchor=MSO_ANCHOR.TOP):
    frame = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    frame.clear()
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_top = frame.margin_bottom = frame.margin_left = frame.margin_right = 0
    for i, line in enumerate(value.split("\n")):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = leading
        paragraph.space_after = Pt(0)
        run = paragraph.add_run()
        run.text = line
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.color.rgb = rgb(color)
        run.font.bold = bold
        east_asian = OxmlElement("a:ea")
        east_asian.set("typeface", FONT)
        run._r.get_or_add_rPr().append(east_asian)


def note(slide, timing, value):
    slide.notes_slide.notes_text_frame.text = f"{timing}\n\n{value}"


def page(deck, section, title, desc):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(PAPER)
    rect(slide, .58, .47, .11, .31, GREEN)
    text(slide, section, .8, .47, 11.2, .28, 12, GREEN, True)
    text(slide, title, .62, .94, 12.1, .67, 32, INK, True)
    text(slide, desc, .65, 1.69, 12.02, .51, 15, MUTED)
    rect(slide, .64, 7.14, 12.04, .015, LINE)
    text(slide, "回聲課堂  /  神經網路與應用", .65, 7.23, 7, .2, 9, MUTED)
    text(slide, f"{len(deck.slides):02}", 11.7, 7.19, .98, .24, 11, MUTED, True, PP_ALIGN.RIGHT)
    return slide


def card(slide, x, y, w, h, label, details, color=WHITE, header=INK, body_size=16):
    rect(slide, x, y, w, h, color, LINE, rounded=True)
    text(slide, label, x + .24, y + .19, w - .48, .5, 19, header, True)
    text(slide, details, x + .24, y + .82, w - .48, h - .87, body_size, MUTED)


def band(slide, label, y, fill=MINT, font_color=GREEN):
    rect(slide, .65, y, 12.03, .6, fill, rounded=True)
    text(slide, label, .86, y + .115, 11.58, .36, 15, font_color, True)


def screenshot(slide, path, caption):
    rect(slide, 5.05, 2.21, 7.62, 4.7, WHITE, LINE, rounded=True)
    if path and path.is_file():
        image = slide.shapes.add_picture(str(path), Inches(5.13), Inches(2.29), width=Inches(7.46))
        excess = (image.height - Inches(4.48)) / image.height
        if excess > 0:
            image.crop_bottom = excess
            image.height = Inches(4.48)
    else:
        text(slide, caption, 5.34, 3.3, 6.95, 1.3, 22, GREEN, True, PP_ALIGN.CENTER)


def table(slide, columns, rows, x=.65, y=2.31, h=.76):
    for ri, row in enumerate([tuple(label for label, _ in columns), *rows]):
        cursor = x
        for value, (_, w) in zip(row, columns, strict=True):
            color = DEEP if ri == 0 else (WHITE if ri % 2 else MINT)
            rect(slide, cursor, y + h * ri, w, h, color, PAPER)
            text(slide, str(value), cursor + .13, y + h * ri + .045, w - .26, h - .09,
                 14.5 if ri else 14, WHITE if ri == 0 else INK, ri == 0,
                 PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE)
            cursor += w


def build(args):
    measured = json.loads((ROOT / "evaluation/results.json").read_text(encoding="utf-8"))
    modes = measured["modes"]
    demo = args.screens or Path("")
    deck = Presentation()
    deck.slide_width = Inches(WIDTH)
    deck.slide_height = Inches(HEIGHT)
    deck.core_properties.title = "回聲課堂｜可回溯原音的 AI 課堂複習平台"
    deck.core_properties.subject = "神經網路與應用 期末專題"
    deck.core_properties.keywords = "Whisper, BM25, RRF, audio retrieval, timestamp"

    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(DEEP)
    rect(slide, .74, .65, .12, .3, GOLD)
    text(slide, "神經網路與應用  /  個人期末專題", .95, .63, 9, .36, 14, GOLD, True)
    for i, height in enumerate([.31, .58, .80, 1.08, 1.48, .85, 1.9, 2.52, 1.5, 2.02, 2.75, 1.7, 1.23, .71, .93, .45]):
        rect(slide, 8.72 + i * .239, 3.7 - height / 2, .105, height,
             "62866B" if i % 3 else "87A77D", rounded=True)
    text(slide, "回聲課堂", .72, 1.47, 8.05, 1.33, 70, WHITE, True)
    text(slide, "可回溯原音的 AI 課堂複習平台", .77, 3.03, 8.34, .67, 29, "DCE7D7", True)
    text(slide, "輸入你記得的概念或例子，\n在同一門課的錄音裡找到可直接播放的講解。", .8, 4.12, 8.9, 1.03, 20, WHITE)
    rect(slide, .8, 6.57, 11.76, .013, "698773")
    text(slide, "需求與現況  ·  操作示範  ·  技術與對照實驗  ·  導入條件", .83, 6.79, 11.65, .28, 12, "C0D3C0")
    note(slide, "0:25  開場", "這個專題服務每週會回聽課堂錄音的學生。假設學生記得老師曾用考卷比喻過擬合，卻忘了在哪一堂和哪個時間。這個平台把問題變成一個可點擊的原音位置。我會說明使用情境，再示範和報告實測。")

    slide = page(deck, "1  WHO  /  需求", "每週回聽，最花力氣的是找位置", "使用者是同一門課裡，每週用錄音補筆記、訂正或複習的學生。")
    card(slide, .65, 2.31, 3.83, 2.04, "每週收到錄音", "幾次課的檔案逐週累積，\n筆記可能只留下名詞或例子。")
    card(slide, 4.75, 2.31, 3.83, 2.04, "想找某段講解", "知道老師曾說過，卻不確定\n是哪一堂、哪一分鐘。")
    card(slide, 8.85, 2.31, 3.83, 2.04, "目前靠來回試聽", "先猜錄音、拖動進度條，再\n核對這段是否正是那個例子。", MINT)
    rect(slide, .65, 4.64, 12.03, 1.77, WHITE, LINE, rounded=True)
    text(slide, "報告要收集的真實證據", .89, 4.86, 5.5, .4, 18, INK, True)
    text(slide, "記錄一位同學最近一次回聽的目標、原做法、耗時與卡點。\n再請他用同一個課程的錄音試做並回饋是否願意繼續使用。", .89, 5.37, 11.42, .74, 16, MUTED)
    note(slide, "0:55  使用場景", "請以本人真實的複習情況開場。記錄哪門課、想找哪個觀念、手上有幾堂錄音、現行流程多久找到。再找一位具相同需要的同學做一次短試用。現有數據來自合成樣本，真人訪談與複習耗時留待實測。若本人沒有固定回聽，請用確有此習慣的同學作為第一位使用者。老師 PPT 的需求、應用和創新合計 65 分。")

    slide = page(deck, "2  WHY  /  現行工具", "同一段錄音，誰能最快帶你回去？", "重複使用的任務，是從多堂錄音找到講解並在正確位置聽見。")
    columns = (("工具", 3.0), ("同一項測試要做什麼", 5.03), ("比較重點", 4.0))
    table(slide, columns, [
        ("手動回聽", "用現行播放器、課堂筆記找原音。", "從讀題到聽到正確講解的時間"),
        ("GPT／Claude", "給同一批帶時間戳的逐字稿，請它回傳來源。", "引用是否正確，從答案回到原音需幾步"),
        ("地端 Codex", "讓它讀本機的同一批逐字稿，定位檔名與時間。", "定位準確度，反覆使用時的操作時間"),
        ("回聲課堂", "跨堂搜尋；結果直接連到播放器；校稿後可重查。", "查找、核對和回聽在同一個流程"),
    ])
    band(slide, "實測主張：找得到 + 能核對來源 + 跳到真正講解的位置。", 6.36)
    note(slide, "1:00  回答為何需要這個專題",
         "GPT、Claude、地端 Codex 都可能找對錄音與時間。把同一批有標註的逐字稿給它們，用相同問題，按各工具當前能用的操作跑一遍並計時。"
         "比較必須包含從答案走回播放器核對的時間。如果對照工具也能一鍵跳播，就照實記錄。Codex 用來寫本專題是開發方式，直接叫 Codex 找錄音則是對照組。現有成績只比較檢索演算法，這張是後續同人比較設計。")

    slide = page(deck, "3  HOW  /  學生端示範", "用一句話找到講解，再點時間回聽", "示範音訊由自編短講合成，包含三堂神經網路主題錄音。")
    card(slide, .65, 2.22, 4.15, 1.49, "① 問一個課堂問題", "「Dropout 在預測時也要開嗎？」", MINT, body_size=15)
    card(slide, .65, 3.78, 4.15, 1.35, "② 查看哪一堂、哪一段", "第 06 週 · 00:31–00:41", body_size=15)
    card(slide, .65, 5.20, 4.15, 1.42, "③ 點播並核對原文", "播放位置取自段落的毫秒時間戳。", body_size=15)
    screenshot(slide, demo / "student.png", "學生端\n搜尋 → 引用 → 跳播")
    note(slide, "1:20  現場操作",
         "先開啟學生端。點 Dropout 問題，說明結果引用第 06 週及起訖。點 00:31–00:41，讓觀眾聽幾秒，指出播放器是從該段起點開始。"
         "再開完整逐字稿展示可回查上下文。請老師或同學用這三份錄音出一題未準備過的問題。如果命中錯誤就保留錯例。若模型選配尚未啟動，可直接播放來源。")

    slide = page(deck, "3  HOW  /  管理後台示範", "校正逐字稿，核對後再發布", "錄音會先進入轉錄佇列。處理完成的內容由管理員確認是否可以共享。")
    card(slide, .65, 2.22, 4.15, 1.49, "上傳錄音 → 草稿", "選課程和語言，後端顯示轉錄進度。", MINT, body_size=15)
    card(slide, .65, 3.78, 4.15, 1.35, "對照原音校訂", "修正錯詞，保留時間戳及編輯紀錄。", body_size=15)
    card(slide, .65, 5.20, 4.15, 1.42, "找得到修正後的詞", "確認有權分享後發布，回學生頁重查。", body_size=15)
    screenshot(slide, demo / "admin.png", "管理後台\n上傳 → 校訂 → 發布")
    note(slide, "1:00  現場操作續",
         "準備一份轉錄好的「草稿」以保留現場時間。點校訂，在原音核對一個實際錯字，存檔後展開編輯歷史。確認有權分享；按發布並確認。"
         "回學生頁用校正後的術語再查。若問上傳速度，可使用上台前保留的處理紀錄，或在 Q&A 補演示。")

    slide = page(deck, "4  WHAT  /  系統架構", "從聲音到片段，再從片段到原音", "React／TypeScript 做操作介面，FastAPI 提供 API，SQLite 保留逐字稿與可回放位置。")
    for y, heading, labels in [
        (2.41, "後台  /  新增錄音", (("上傳與佇列", "FastAPI"), ("解碼與分段", "FFmpeg"),
                                  ("ASR 與時間戳", "Whisper ONNX"), ("校訂與發布", "SQLite + 交易"))),
        (4.45, "學生端  /  搜尋和回聽", (("限定課程", "已發布錄音"), ("比較三種檢索", "BM25／向量／RRF"),
                                    ("回傳片段引用", "ID + 起訖毫秒"), ("瀏覽器跳播", "HTML Audio + Range"))),
    ]:
        text(slide, heading, .66, y, 12, .36, 17, GREEN, True)
        for i, (head, subtitle) in enumerate(labels):
            left = .65 + i * 3.065
            rect(slide, left, y + .52, 2.79, 1.14, WHITE if i < 3 else MINT, LINE, rounded=True)
            text(slide, head, left + .14, y + .69, 2.51, .42, 18, INK, True, PP_ALIGN.CENTER)
            text(slide, subtitle, left + .12, y + 1.17, 2.55, .33, 12.5, MUTED, False, PP_ALIGN.CENTER)
            if i < 3:
                text(slide, "›", left + 2.83, y + .69, .2, .55, 24, GREEN, True, PP_ALIGN.CENTER)
    band(slide, "時間由音檔取樣位置計算；引用 ID 對應同一段錄音與播放起點。", 6.43)
    note(slide, "0:55  架構與資料流",
         "後端先把音檔解碼成 16 kHz 單聲道，在低音量處切片，保留 sample index，除以取樣率換成毫秒。Whisper 在 CPU 上轉錄。"
         "校訂用 revision 與交易同步更新文字、向量和歷史。搜尋只用已發布片段。瀏覽器等 metadata 到達，再用毫秒除以 1000 設定 currentTime。"
         "這版的時間對到段落起點，句子可以出現在段落中間。")

    slide = page(deck, "4  WHAT  /  方法選擇", "同一份逐字稿，比較三個排序方法", "提出的問題是：學生把老師的話改成自己的說法時，找到的片段有沒有更準？")
    card(slide, .65, 2.28, 3.83, 2.37, "BM25 關鍵字", "中文用相鄰雙字，英文保留完整術語。適合直接搜尋 dropout、AdamW 等名詞。", body_size=16)
    card(slide, 4.75, 2.28, 3.83, 2.37, "語意向量", "spaCy 中文 300 維詞向量池化。用 cosine 相似度比較問題與片段。", body_size=16)
    card(slide, 8.85, 2.28, 3.83, 2.37, "混合檢索", "以 RRF 融合兩種名次。每種方法對候選片段貢獻 1／(60 + 名次)。", MINT, body_size=16)
    rect(slide, .65, 4.95, 12.03, 1.72, WHITE, LINE, rounded=True)
    text(slide, "為什麼選 RAG 的檢索流程？", .89, 5.12, 11.5, .43, 18, INK, True)
    text(slide, "有新錄音或校稿時可更新索引。開啟選配 Ollama 後，LLM 可由命中片段生成有來源的回答。\n時間仍由已驗證的段落 ID 取得。直接回聽可獨立使用。", .89, 5.65, 11.5, .78, 14.5, MUTED)
    note(slide, "1:00  技術比較",
         "ASR 由預訓練 Whisper 產生候選文字。關鍵字排序以 BM25 加權詞頻、文件頻率和段落長度。語意向量是詞向量平均，因此會忽略詞序，中文口語和英文專有詞也可能不佳。"
         "RRF 合併名次，避免直接比較不同尺度的分數。新錄音上架或修正時更新資料與索引即可。若用 LLM，要求 JSON 並驗證引用 ID。這次簡報的對照結果測檢索。")

    slide = page(deck, "5  WHEN  /  實驗設計", "先標出正確原音，再比較三種方法", "已實測：同一批參考逐字稿和時間戳。保留含術語、口語改寫與錄音未涵蓋的問題。")
    card(slide, .65, 2.25, 5.86, 2.30, "固定測試資料", "3 份合成短講 · 18 個有起訖的片段\n22 題＝9 題術語＋9 題口語改寫＋4 題無答案\n每個有答案題標 1 個目標片段。", WHITE, body_size=16)
    card(slide, 6.80, 2.25, 5.88, 2.30, "可重現的指標", "Hit@1／Hit@3：目標是否在第一／前三名。\n無答案正確留空：錄音沒講到時有沒有回傳候選。", MINT, body_size=16)
    rect(slide, .65, 4.83, 12.03, 1.8, WHITE, LINE, rounded=True)
    text(slide, "另外驗證使用者任務", .9, 5.01, 11.5, .41, 18, INK, True)
    text(slide, "用已授權的錄音做真人試用，依序測手動回聽、直接問現成工具、使用平台。\n紀錄是否找到正確講解、查找秒數、操作步驟與下次願不願意使用。", .9, 5.52, 11.5, .76, 16, MUTED)
    note(slide, "0:55  說明驗證設計",
         "先人工標註各題的目標錄音與時間，讓所有檢索方法在相同文本與切分下跑。這批是自編的合成教材，能檢查方法差異，不能量化真實教室的噪音或學生節省多少時間。"
         "真人比較應用難度相近的平行題交錯測試順序，避免先做完同一題的人已知道答案。錄音和逐字稿應有使用授權。")

    slide = page(deck, "5  WHEN  /  實測結果", "混合檢索增加前三命中，首位仍需改善", "受控檢索結果 · 18 題有答案、4 題無答案 · 數字為成功題數")
    results = []
    for key, label in (("keyword", "BM25 關鍵字"), ("semantic", "純語意向量"), ("hybrid", "混合檢索 RRF")):
        m = modes[key]
        results.append((label, f"{m['hit_at_1']} / 18", f"{m['hit_at_3']} / 18",
                        f"{m['paraphrase_hit_at_1']} / 9", f"{m['miss_on_absent']} / 4"))
    table(slide, (("方法", 3.05), ("Hit@1", 1.8), ("Hit@3", 1.8),
                  ("口語改寫 Hit@1", 2.62), ("無答案正確留空", 2.76)), results, h=.81)
    card(slide, .65, 5.82, 12.03, 1.02, "目前預設 BM25，可切換混合檢索補查", "", MINT, body_size=13)
    note(slide, "0:55  結果與決策",
         "直接對照最強基準。關鍵字的首位是 16/18，混合首位是 14/18，混合前三是 17/18，高於關鍵字的 16/18。"
         "混合只對 1/4 本來沒答案的問題留空，顯示把不同候選合併後，容易帶出噪訊。先把 BM25 當預設，讓混合模式作為補查。測試集很小，不能推論每門課都如此。"
         "可在 evaluation/results.json 核對每題排名。在本地重跑 benchmark 可重現各比例。")

    slide = page(deck, "5  WHEN  /  失敗案例", "找到術語，還可能跳到錯的講解", "問題「老師怎麼解釋模型只記得考古題？」")
    card(slide, .65, 2.29, 5.86, 2.16, "混合搜尋第一名 · 00:00", "這段是章節預告，提到模型訓練和過度擬合。\n學生想找的是老師舉的考試例子。", LIGHT_RED, RED, 16)
    card(slide, 6.80, 2.29, 5.88, 2.16, "正確原音在第三名 · 00:09", "原文用「把去年考卷整份背下來」解釋。\n這批 BM25 的前三名沒有找到它。", MINT, GREEN, 16)
    rect(slide, .65, 4.75, 12.03, 1.82, WHITE, LINE, rounded=True)
    text(slide, "改進方向與驗收", .89, 4.94, 11.5, .43, 18, INK, True)
    text(slide, "結合相鄰上下文重新排序，測是否能把完整解釋排在術語預告之前。\n另用沒講過的題驗證是否應標「相關片段」或提示資料不足。", .89, 5.45, 11.5, .8, 15.5, MUTED)
    note(slide, "0:45  展示失敗",
         "對照榜單。混合找到目標但排第三，第一名是章節預告。BM25 前三都沒有去年考卷那段。"
         "這說明 Top-3 變好和第一名變好是兩回事。另一個實例是問 Transformer 多頭注意力，語意和混合會傳回 dropout 片段。"
         "只知道某段相關仍需要回聽，未來要測拒答和重排的效果。")

    slide = page(deck, "6  LANDING  /  實際使用", "要給同學用，需要成本、授權和審核", "第一階段在本機用一門課試跑，取得授權並做真人任務測試後再擴大。")
    card(slide, .65, 2.27, 3.83, 3.07, "成本與時間",
         f"{args.asr_text}\n\n播放副本約 21.6 MB／小時，原始檔另計。", WHITE, body_size=16)
    card(slide, 4.75, 2.27, 3.83, 3.07, "隱私與資料範圍",
         "取得講者同意，避免納入同學個資。只共享有權使用的課程內容，設定保存期限與撤回流程。", WHITE, body_size=16)
    card(slide, 8.85, 2.27, 3.83, 3.07, "保留人工確認",
         "校對術語和公開範圍。發布、下架要人工確認；提供給其他班級前加上帳號與課程權限。", MINT, body_size=16)
    band(slide, "試用成功條件：同學能從問題找到正確原音，並願意在下一次複習再用。", 6.09)
    note(slide, "0:50  落地與收尾",
         "目前 Whisper、Embedding 和搜尋都在 CPU 本機執行，合成音檔的處理時間只作容量參考。"
         "48 kbps 的播放副本每小時約 21.6 MB，還要加原檔、暫存與資料庫。給同學用之前需要錄音分享同意、存取授權、保存期限和撤回方式。"
         "結論是把回聽變成有位置的搜尋，現有證據證明這個流程可以跑，真人採用與長音訊品質要另外驗證。")

    slide = page(deck, "附錄  /  真人試用表", "記下願不願用，以及原因", "這張留給實際試用時記錄。請以有權使用的錄音和同學同意提供的資料執行。")
    table(slide, (("記錄項", 3.32), ("如何記錄", 8.71)), [
        ("需求", "每週回聽幾次？最近找哪一個例子？怎麼找、卡在哪裡？"),
        ("應用", "手動、直接用現成工具、平台依序完成難度相近的尋音任務。"),
        ("方法與驗證", "每組記錄成功或失敗、找到的檔名與時間、耗時與步驟。"),
        ("願意使用", "問下一次複習是否願意用及原因，例如更快確認原話或擔心誤辨。"),
        ("隱私", "填授權狀態與可以分享的範圍，報告用匿名代號與必要片段。"),
    ], h=.74)
    note(slide, "備用  /  問答或上台前補驗證",
         "將一次實際情境和試跑結果補入第 2、9、11 張。試用數小時也請以個案表示。若沒有相似度相當的題組，先用交叉順序減少學習效應。"
         "不把主觀願意使用換算成時間效益。")

    slide = page(deck, "附錄  /  Q&A", "三個常見技術問題", "用於 2 分鐘問答。")
    card(slide, .65, 2.25, 12.03, 1.36, "為什麼不一開始訓練自己的模型？",
         "現有 Whisper 能執行轉錄；專題要比較的是講解定位。先控制逐字稿一致，拆開看檢索效果。", body_size=15)
    card(slide, .65, 3.68, 12.03, 1.36, "如何避免把模型編的時間當真？",
         "模型只可引用候選的段落 ID。後端驗證 ID，由 SQLite 查時間，再由播放器 seek。", MINT, body_size=15)
    card(slide, .65, 5.11, 12.03, 1.36, "若同一術語出現很多次，下一步怎麼做？",
         "加鄰近片段上下文與重排，並用未參與調整的題集驗證首位命中、拒答和時間差。", body_size=15)
    note(slide, "備用  /  問答",
         "有同學問 LLM 引用可靠性，可說引用 ID 可檢查，但引用和回答的語意支援仍需驗證。"
         "若老師要求額外測試，在學生頁用新題查一個實際知識點，或展示管理端草稿在發布前無法公開取得。")

    deck.save(args.output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screens", type=Path)
    parser.add_argument("--asr-text", default="已在 CPU 實測一段中文合成音檔的上傳與轉錄。")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/期末專題報告-回聲課堂.pptx")
    build(parser.parse_args())
