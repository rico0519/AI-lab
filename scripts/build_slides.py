"""Generate the editable Traditional Chinese final project presentation."""

import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "docs/Intra-AI知識助理-期末專題.pptx"
FIGURES = ROOT / "docs/figures"
LEFT, RIGHT = .72, 12.61
SERIF, SANS = "Noto Serif CJK TC", "Noto Sans CJK TC"
PAPER, INK, MAIN, ACCENT, MUTED, RULE, FAINT = (
    "F8F7F2", "252722", "142F46", "94452F", "555F5B", "A9ADA2", "DADCD2"
)


def color(value):
    return RGBColor.from_string(value)


def text(page, value, x, y, w, h, size=16, ink=INK, *, font=SANS, bold=False,
         align=PP_ALIGN.LEFT, leading=1.27):
    shape = page.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_top = frame.margin_bottom = frame.margin_left = frame.margin_right = 0
    for index, line in enumerate(value.split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = Pt(size * leading)
        paragraph.space_after = Pt(0)
        run = paragraph.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.color.rgb = color(ink)
        run.font.bold = bold
        east_asian = OxmlElement("a:ea")
        east_asian.set("typeface", font)
        run._r.get_or_add_rPr().append(east_asian)
    return shape


def line(page, x1, y1, x2, y2, ink=RULE, width=.7, arrow=False):
    shape = page.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    shape.line.color.rgb = color(ink)
    shape.line.width = Pt(width)
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)
    if arrow:
        head = OxmlElement("a:tailEnd")
        head.set("type", "triangle")
        head.set("w", "sm")
        head.set("len", "sm")
        shape.line._get_or_add_ln().append(head)
    return shape


def slide(deck, chapter, footer):
    page = deck.slides.add_slide(deck.slide_layouts[6])
    page.background.fill.solid()
    page.background.fill.fore_color.rgb = color(PAPER)
    text(page, chapter, LEFT, .43, 11.89, .29, 11, MAIN, bold=True)
    line(page, LEFT, 7.05, RIGHT, 7.05)
    text(page, "INTRA  /  " + footer, LEFT, 7.14, 9.8, .24, 9, MUTED)
    text(page, f"{len(deck.slides):02}", 11.61, 7.12, 1, .24, 10, MAIN, align=PP_ALIGN.RIGHT)
    return page


def title(page, value, x=LEFT, y=.93, w=11.89, h=1, size=31):
    return text(page, value, x, y, w, h, size, MAIN, font=SERIF, bold=True, leading=1.17)


def label(page, value, x=LEFT, y=1.80, w=11.89):
    return text(page, value, x, y, w, .33, 11, ACCENT, bold=True)


def note(page, seconds, script):
    mm, ss = divmod(seconds, 60)
    page.notes_slide.notes_text_frame.text = f"{mm}:{ss:02d}｜本頁與操作時間\n\n{script}"


def photo(page, name, crop, x, y, w, description):
    with Image.open(FIGURES / (name + ".png")) as image:
        clipped = image.crop(crop)
        stream = BytesIO()
        clipped.save(stream, format="PNG")
        stream.seek(0)
        shape = page.shapes.add_picture(stream, Inches(x), Inches(y), width=Inches(w))
    shape._element.nvPicPr.cNvPr.set("descr", description)


def rows(page, entries, x, y, w, step=1.18, size=15):
    for index, (head, body) in enumerate(entries):
        yy = y + index * step
        line(page, x, yy, x + w, yy, RULE if index == 0 else FAINT)
        text(page, head, x, yy + .11, w, .36, 14.6, MAIN, bold=True)
        text(page, body, x, yy + .50, w, step - .47, size)


def cover(deck):
    page = slide(deck, "神經網路與應用  /  個人期末專題", "課程問答與助教後台")
    line(page, LEFT, 1.02, RIGHT, 1.02, MAIN)
    title(page, "Intra", y=1.37, w=7.88, h=1.53, size=102)
    title(page, "AI知識助理", y=3.12, w=7.88, h=1.14, size=48)
    text(page, "讓助教把查不到的課務問題，\n整理成全班下次查得到的正式公告。",
         LEFT, 4.57, 7.56, 1.35, 21, MAIN)
    label(page, "現場示範", 9.02, 3.38, 3.59)
    line(page, 9.02, 3.76, RIGHT, 3.76)
    text(page, "PPT 要上傳\n到哪裡？", 9.02, 3.95, 3.59, 1.28, 26, MAIN, font=SERIF, bold=True)
    text(page, "學生查詢 · 助教草稿 · 老師發布", 9.02, 5.50, 3.59, .55, 12, MUTED)
    note(page, 20, "今天我用一個學生交作業會遇到的問題，展示 Intra。它有學生前台和教學後台。"
         "同一題在公告尚未寫明與老師正式發布後，會呈現不同結果。我會直接操作網頁。")


def agenda(deck):
    page = slide(deck, "報告順序", "老師要求的六個問題")
    title(page, "目錄", y=1.35, w=4.0, h=1, size=58)
    text(page, "沿著一題沒寫明的課務問題，\n從學生查詢走到老師發布。",
         LEFT, 2.79, 4.04, 1.44, 18, MAIN)
    text(page, "放映時可點選章節跳頁。\n10 分鐘含 DEMO，另有 2 分鐘問答。",
         LEFT, 4.77, 4.10, .74, 12, MUTED)
    chapters = (
        ("Who／需求", "學生和助教卡在哪裡？", "03", 3),
        ("Why／差異", "文件問答能做到哪一步？", "04", 4),
        ("How／創意", "同一題的兩個網頁操作", "05–08", 5),
        ("What／實作", "前後台、伺服器與 RAG", "09–10", 9),
        ("When／驗證", "發布前後與誤判案例", "11", 11),
        ("落地／試用", "成本、隱私與人工確認", "12", 12),
    )
    links = []
    line(page, 5.17, 1.41, RIGHT, 1.41, MAIN)
    for index, (chapter, description, pages, target) in enumerate(chapters):
        y = 1.58 + index * .74
        head = text(page, chapter, 5.19, y, 2.55, .43, 16.1, MAIN, bold=True)
        text(page, description, 7.93, y + .02, 3.75, .46, 14)
        number = text(page, pages, 11.72, y + .045, .89, .32, 10.5, MUTED, align=PP_ALIGN.RIGHT)
        links.extend(((head, target), (number, target)))
        line(page, 5.17, y + .56, RIGHT, y + .56, FAINT)
    note(page, 15, "這份報告依老師的六個問題展開。前半先講日常需求和示範，後半再講實作、看觀察到的失敗，以及讓一門課試用要補哪些條件。")
    return links


def users(deck):
    page = slide(deck, "01  /  WHO　服務對象與重複問題", "以本課的期末專題說明為起點")
    title(page, "學生找繳交入口，助教得重新確認再回覆", size=32)
    label(page, "這次在老師的《期末專題報告說明》看到的差異", LEFT, 1.95, 6.43)
    line(page, LEFT, 2.35, 7.20, 2.35, MAIN)
    text(page, "十分鐘含現場示範", LEFT, 2.57, 6.30, .58, 25, MAIN, font=SERIF, bold=True)
    text(page, "可直接從原始投影片確認。", LEFT, 3.18, 6.40, .48, 15)
    line(page, LEFT, 3.89, 7.20, 3.89, FAINT)
    text(page, "PPT 要上傳到哪裡？", LEFT, 4.14, 6.40, .59, 25, MAIN, font=SERIF, bold=True)
    text(page, "這一份說明未寫交件入口，學生還得找其他公告或問授課方。",
         LEFT, 4.84, 6.12, 1.03, 16)
    rows(page, (
        ("學生", "每逢作業或報告，要確認繳交位置、格式和截止時間。"),
        ("助教", "查文件、收同類問題，確認後還要通知其他同學。"),
        ("老師", "決定新的繳交規則，確認正式文字。"),
    ), 7.77, 2.36, 4.84, step=1.28, size=14.5)
    text(page, "需求依據為本課的原始簡報。助教實際收到的次數與意願，仍待試用訪談。",
         LEFT, 6.51, 11.89, .38, 12.2, MUTED)
    note(page, 55, "這是學生身邊每逢作業與報告會遇到的查核動作。老師的投影片明確寫 10 分鐘含現場示範，"
         "逐頁確認了這一份說明沒有附 PPT 繳交位置，所以原始材料本身就有適合問答與需要再確認的兩種資訊。"
         "其他課程公告可能另有規定。助教收到問題時，也得查過再答。頻率和助教是否願意採用，還得用訪談驗證。")


def why(deck):
    page = slide(deck, "02  /  WHY　為什麼直接把 PPT 丟給 AI 還不夠", "共用、可更新的正式答案")
    title(page, "文件問答能整理現有內容，缺的規則需要老師確認", size=30)
    text(page, "以同一份課程文件與同一題來看", LEFT, 1.79, 11.89, .40, 15, MUTED)
    columns = (LEFT, 3.47, 8.11)
    line(page, LEFT, 2.40, RIGHT, 2.40, MAIN)
    for x, width, head in zip(columns, (2.44, 4.28, 4.50), ("學生的下一步", "直接使用 ChatGPT／Claude", "Intra 課程工作台"), strict=True):
        label(page, head, x, 2.61, width)
    matrix = (
        ("文件已說明", "上傳 PPT 就能整理：10 分鐘包含現場示範。", "按公告版本取回原文，可點開來源。"),
        ("文件缺項", "知道文件未寫，學生另外找公告或聯絡助教。", "學生將這一題送交助教，重複問題可合併。"),
        ("老師補充後", "學生取得新文件，再交給 AI 或自己查。", "老師發布共享公告，後續查詢立即用到新版本。"),
    )
    for i, cells in enumerate(matrix):
        y = 3.10 + i * .96
        line(page, LEFT, y, RIGHT, y, FAINT)
        text(page, cells[0], columns[0], y + .19, 2.49, .44, 16, MAIN, bold=True)
        text(page, cells[1], columns[1], y + .16, 4.13, .70, 15)
        text(page, cells[2], columns[2], y + .16, 4.45, .70, 15)
    line(page, LEFT, 5.98, RIGHT, 5.98, FAINT)
    text(page, "Codex、Claude 等工具也能協助做出這套網站。專題驗證的是課程發布流程和共享知識來源。",
         LEFT, 6.22, 11.89, .53, 13, MUTED)
    note(page, 55, "假如同學只想整理手上文件，用 ChatGPT 或 Claude 很合理。給它們更新過的公告，也可以整理答案。"
         "這裡的比較是一次文件問答與一套班級工作流程。遇到文件缺項，學生有入口求證，助教收到可合併的待答，老師核准後，"
         "其他同學不必取得新的上傳檔就能查到相同正式依據。Codex 能協助實作，這套應用的價值由使用流程決定。")


def flow(deck):
    page = slide(deck, "03  /  HOW　創意與整體流程圖", "前台查詢、後台更新、再次查詢")
    title(page, "沒找到依據的問題，怎麼成為全班可查的公告？", size=31)
    label(page, "學生前台", LEFT, 2.04)
    line(page, LEFT, 2.39, RIGHT, 2.39, MAIN)
    top = (
        (.73, 2.64, 2.50, "學生輸入問題", "同時查時間與繳交位置"),
        (4.19, 2.64, 2.95, "只查已發布公告", "前台 API 選最相關條目"),
        (8.63, 2.64, 3.98, "顯示公告與版本", "報告時間可查到"),
    )
    for x, y, w, head, body in top:
        text(page, head, x, y, w, .47, 19, MAIN, bold=True)
        text(page, body, x, y + .50, w, .38, 13.4, MUTED)
    line(page, 3.05, 2.83, 3.96, 2.83, MAIN, 1.15, arrow=True)
    line(page, 7.10, 2.83, 8.39, 2.83, MAIN, 1.15, arrow=True)
    label(page, "有依據", 7.15, 2.48, 1.2)
    line(page, 5.28, 3.51, 5.28, 3.89, ACCENT, 1.07)
    line(page, 5.28, 3.89, 1.66, 3.89, ACCENT, 1.07)
    line(page, 1.66, 3.89, 1.66, 4.42, ACCENT, 1.07, arrow=True)
    label(page, "未找到依據，學生送助教確認", 2.13, 3.56, 3.10)
    label(page, "教學後台", LEFT, 4.43)
    line(page, LEFT, 4.76, RIGHT, 4.76, MAIN)
    bottom = (
        (.73, 2.43, "收到待答", "合併同一句"),
        (3.58, 2.65, "助教存草稿", "填公告內容與來源"),
        (6.65, 2.87, "老師預覽核准", "檢查內容和查詢結果"),
        (9.87, 2.75, "公開公告生效", "新版本加入正式語料"),
    )
    for x, w, head, body in bottom:
        text(page, head, x, 5.00, w, .51, 17.8, MAIN, bold=True)
        text(page, body, x, 5.52, w, .39, 13, MUTED)
    for a, b in ((2.60, 3.36), (5.76, 6.43), (9.00, 9.68)):
        line(page, a, 5.22, b, 5.22, MAIN, 1.1, arrow=True)
    text(page, "下一次提問  →  學生前台會讀到老師剛發布的版本", LEFT, 6.40, 11.89, .40, 16, ACCENT, bold=True)
    note(page, 55, "先看上半部，學生問話後只查學生可見的已發布公告。查得到就回原文與版本。查不到時，由學生按送助教確認，"
         "這是往下的分支。助教可以把同一句查不到的問題集中處理並寫一份草稿；老師先預覽再發布。發布成功後，新版本才進到學生可查詢的集合。")


def student(deck):
    page = slide(deck, "03  /  HOW　現場示範 1　學生前台", "學生從同一句查詢送出待答")
    title(page, "前台把兩個問題拆開，學生只送出缺資料的那題", size=30.7)
    line(page, LEFT, 1.86, RIGHT, 1.86, MAIN)
    label(page, "在學生前台輸入", LEFT, 2.06, 7.65)
    text(page, "10 分鐘報告有包含現場示範嗎？\nPPT 要上傳到哪裡？",
         LEFT, 2.48, 7.67, .98, 21, MAIN, font=SERIF, bold=True)
    photo(page, "student-before", (110, 535, 915, 833), LEFT, 3.58, 7.68,
          "學生查詢結果。第一題引用報告時間；第二題未找到依據，可送助教確認。")
    rows(page, (
        ("第一題有公告", "顯示原文和公告 v1。點引用可以核對。"),
        ("第二題需要確認", "畫面保留未找到依據的狀態。"),
        ("學生按「送助教確認」", "只有這一題進入後台待答清單。"),
    ), 8.96, 2.13, 3.65, step=1.30)
    note(page, 50, "切到學生前台。輸入畫面上的兩個問題，按查詢。第一題點引用就能核對報告時長。"
         "第二題找不到依據，按送助教確認，你會看到收件訊息。課程只有示範公告，沒有真實學生資料。")


def staff(deck):
    page = slide(deck, "03  /  HOW　現場示範 2　教學後台", "助教撰寫，老師決定何時生效")
    title(page, "助教把待答寫成草稿，老師預覽後才發布", size=32)
    line(page, LEFT, 1.81, RIGHT, 1.81, MAIN)
    photo(page, "teacher-preview", (116, 226, 1326, 945), LEFT, 1.99, 8.15,
          "教學後台。左側有待答問題和草稿，右側有公告欄位、預覽以及老師發布按鈕。")
    rows(page, (
        ("助教  /  整理一則公告", "讀待答，填標題、適用問題、搜尋詞、參考來源和正式內容。"),
        ("老師  /  查核與點發布", "比較同一題現在及發布後的結果。確認內容正確，再按「確認發布」。"),
        ("後台  /  管理版本", "發布新版本時封存同一公告的舊版，完成待答並記錄發布角色。"),
    ), 9.14, 1.99, 3.47, step=1.36, size=14.3)
    note(page, 65, "打開後台，以助教身分進入並開啟剛送出的問題。貼上準備好的示範公告文字，填上搜尋詞和來源再儲存。"
         "現在學生重問仍然查不到，因為草稿不是正式公告。切成老師，點草稿和預覽發布前後，先核對新說法和搜尋結果，"
         "再按發布正式公告、確認發布。這則繳交位置是自編示範。")


def reask(deck):
    page = slide(deck, "03  /  HOW　現場示範 3　回到學生前台", "同一句問題，現在有新公告可查")
    title(page, "老師發布後，同一句問題就查得到繳交位置", size=32)
    label(page, "同一句　PPT 要上傳到哪裡？", LEFT, 2.03, 8.10)
    line(page, LEFT, 2.40, 8.58, 2.40, MAIN)
    text(page, "請到課程平台 → 作業 → 期末專題，\n上傳 PDF 或 PPTX。",
         LEFT, 2.65, 7.85, 1.25, 24, MAIN, font=SERIF, bold=True)
    text(page, "示範課程公告 §4 繳交方式 · v1", LEFT, 4.11, 7.87, .43, 15, ACCENT, bold=True)
    photo(page, "student-after", (124, 700, 908, 829), LEFT, 4.77, 7.85,
          "學生發布後查詢結果，顯示繳交方式與 v1 的引用。")
    rows(page, (
        ("學生可以核對", "點引用即可讀公告全文與版本。"),
        ("其他人也查得到", "正式公告進入班級共用的可查資料。"),
        ("助教完成這一題", "待答移到已處理清單。"),
    ), 9.03, 2.40, 3.58, step=1.12, size=14)
    text(page, "畫面中的繳交位置為自編 DEMO 資料。", LEFT, 6.60, 7.83, .30, 11.6, MUTED)
    note(page, 40, "回學生分頁查同一題，現在學生會看到示範的交件位置和來源 v1。點引文可以查看全文。"
         "這份公告是後來由老師正式發布才生效，其他同學查同一題也會拿到它。可以順便指一下後台的已處理清單。")


def architecture(deck):
    page = slide(deck, "04  /  WHAT　前後台的前端、後端與伺服器", "React、FastAPI、SQLite")
    title(page, "兩個網頁入口共用 FastAPI 與一份課程資料庫", size=31.5)
    text(page, "瀏覽器 → FastAPI／同源 API → SQLite／公告正文、向量、待答與版本",
         LEFT, 1.84, 11.89, .44, 15, MAIN, bold=True)
    lefts = (LEFT, 3.12, 7.39)
    widths = (2.11, 4.01, 5.22)
    line(page, LEFT, 2.48, RIGHT, 2.48, MAIN)
    for x, w, head in zip(lefts, widths, ("網站入口", "前端  React／TypeScript", "後端  FastAPI／Python"), strict=True):
        label(page, head, x, 2.67, w)
    matrix = (
        ("前台  /", "提問、看公告引用、把無依據的問題送給助教。", "拆題、檢索正式公告、回傳來源並合併待答。"),
        ("後台  /admin", "查看待答、填寫草稿、預覽答覆；老師確認發布。", "驗證 Session 與角色、算 Embedding、更新公告版本。"),
    )
    for index, cells in enumerate(matrix):
        y = 3.21 + index * .89
        line(page, LEFT, y, RIGHT, y, FAINT)
        for col, value in enumerate(cells):
            text(page, value, lefts[col], y + .16, widths[col], .66, 15,
                 MAIN if col == 0 else INK, bold=col == 0)
    line(page, LEFT, 5.10, RIGHT, 5.10, MAIN)
    text(page, "現場 DEMO", LEFT, 5.36, 2.14, .40, 14, MAIN, bold=True)
    text(page, "筆電本機 127.0.0.1:3000。兩個分頁分別開 / 和 /admin。", 3.12, 5.36, 9.49, .48, 15)
    text(page, "雲端開發", LEFT, 5.95, 2.14, .40, 14, MAIN, bold=True)
    text(page, "同一服務可跑在 Codex Cloud，開通 HTTP Preview 後用瀏覽器進入。",
         3.12, 5.95, 9.49, .67, 15)
    note(page, 55, "前台跟後台各有畫面與 API，四個部分不需要四台機器。這一版 React 頁面由同一個 FastAPI 提供，"
         "HTTP 請求用同一個主機、同一個埠。資料庫存在執行 FastAPI 的機器，入庫、不公開的草稿與公開版本全由 API 管理。"
         "建議上台在筆電開兩個分頁，GitHub 提供下載；雲端用私人 HTTP 預覽方式。")


def methods(deck):
    page = slide(deck, "04  /  WHAT　方法選擇與本版實作", "Hybrid Retrieval、RRF 與可選的本地 LLM")
    title(page, "用混合檢索找公告，用來源和版本約束回答", size=31.5)
    line(page, LEFT, 1.88, RIGHT, 1.88, MAIN)
    entries = (
        ("01", "公告入庫", "每條公告存標題、正文、適用問題、搜尋詞與版本。存草稿時生成並保存 300 維中文 Embedding。"),
        ("02", "混合檢索", "問題字形標準化、依標點拆題。BM25 找文字重疊，cosine similarity 找語意相似，RRF 融合名次。"),
        ("03", "挑選依據", "只讀已發布資料。檢查搜尋詞是否命中，或是否符合標題詞項覆蓋率與語意門檻。"),
        ("04", "輸出與來源", "DEMO 回傳公告摘錄、來源和版本。接入地端 Ollama 時，可用擷取的公告當上下文交給 LLM。"),
    )
    for i, (number, heading, body) in enumerate(entries):
        y = 2.08 + .89 * i
        label(page, number, LEFT, y + .10, .42)
        text(page, heading, 1.43, y + .015, 2.16, .49, 17.5, MAIN, bold=True)
        text(page, body, 3.77, y + .02, 8.84, .66, 14.5)
        line(page, LEFT, y + .71, RIGHT, y + .71, FAINT)
    label(page, "為什麼選 RAG 架構", LEFT, 6.02, 3.04)
    text(page, "課務資料常更新，知識留在公告庫，發布後下次就能查。生成模組可在同一台機器選配。",
         3.16, 5.99, 9.45, .72, 14.6, MAIN)
    note(page, 55, "技術上這是課程知識檢索與可選生成的 RAG 架構。中文向量用 spaCy 的預訓練詞向量，聚合成 300 維。"
         "BM25 抓字詞和英數縮寫，cosine 看語意相近，RRF 把兩條榜單融合。門檻可以把查無依據的問題留給助教。"
         "現場 DEMO 已驗證檢索與摘錄。接本地 Ollama 時會再做生成，Cloud 目前尚未載入模型。"
         "這類變動快的規則適合存在可更新的來源，微調則可以用來調整回答風格。")


def evaluation(deck):
    page = slide(deck, "05  /  WHEN　效果、比較與失敗案例", "同一份資料觀察到的差異")
    title(page, "流程走通了，相關公告仍可能沒有回答那一題", size=31.5)
    label(page, "同題比較  /  PPT 要上傳到哪裡？", LEFT, 1.92, 7.04)
    rows(page, (
        ("原本查法", "原簡報沒交件入口，需要另外詢問授課方。"),
        ("Intra  /  老師發布前", "前台顯示未找到依據，問題送入待答。助教儲存草稿後仍維持。"),
        ("Intra  /  老師發布後", "前台同題查到示範繳交位置，附公告 v1。"),
    ), LEFT, 2.35, 6.43, step=1.08, size=14.5)
    line(page, 7.53, 1.95, 7.53, 5.91)
    label(page, "已重現的失敗", 8.03, 1.95, 4.58)
    text(page, "「現場示範\n可以用手機嗎？」", 8.03, 2.44, 4.58, 1.01, 25, MAIN, font=SERIF, bold=True)
    text(page, "實測命中「現場示範」，回了報告時間。來源沒有手機使用規定，無法回答設備限制。",
         8.03, 3.79, 4.58, 1.15, 15)
    text(page, "需再做問題意圖與公告範圍的比對，讓這類問題也能進待答。",
         8.03, 5.16, 4.58, .93, 14.5, ACCENT)
    text(page, "完成瀏覽器自測與 5 個 API 測試。課堂試用和實際回覆成效仍待蒐集。",
         LEFT, 6.54, 11.89, .38, 12.2, MUTED)
    note(page, 70, "效果這裡比較是否拿得到可採取行動的正式依據。原來找不到就得問人。用 Intra，老師知道該補什麼，"
         "核准前學生看到未找到依據，核准後即拿到版本與可核對文字。接著展示一個實測失敗，問可不可以用手機示範，"
         "因為『現場示範』這個搜尋詞重疊，系統誤把報告時間條目當相關答案。門檻和 RRF 不能保證理解提問意圖。"
         "下一版要讓試用者標記這類結果，針對設備、時長和繳交方式分辨意圖。這裡只有自測，不把它當班級試用實績。")


def rollout(deck):
    page = slide(deck, "06  /  落地　真的給一門課使用還缺什麼？", "一門課、小範圍試用")
    title(page, "先跟一位助教確認需求，再讓一門課小範圍試用", size=31)
    line(page, LEFT, 1.88, RIGHT, 1.88, MAIN)
    constraints = (
        ("試用", "找一位學生和一位助教，用同一份公告完成一輪。詢問他們是否願意繼續用、哪種問題還得另找人。"),
        ("成本", "現場以現有筆電執行，基本查詢無模型 API 費。估正式導入成本時，要記助教維護時間、主機和備份。"),
        ("隱私", "示範只用不含個資的課務公告。正式版接校務登入、依課程授權，待答有保留期限。"),
        ("人工確認", "助教核對來源，老師保留發布權。繳交、評分與截止時間仍由授課方決定。"),
    )
    for i, (head, body) in enumerate(constraints):
        y = 2.107 + i * .97
        text(page, head, LEFT, y + .02, 2.54, .54, 20, MAIN, font=SERIF, bold=True)
        text(page, body, 3.36, y + .035, 9.25, .74, 15.6)
        line(page, LEFT, y + .77, RIGHT, y + .77, FAINT)
    text(page, "Q&A", LEFT, 6.34, 3.14, .49, 23, MAIN, font=SERIF, bold=True)
    text(page, "GitHub　rico0519/AI-lab", 7.89, 6.50, 4.72, .40, 13.4, MUTED, align=PP_ALIGN.RIGHT)
    note(page, 65, "落地先把本課的一份公告與一個真實問題交給一位助教和一位學生試用，詢問願不願意長期使用及原因。"
         "部署成本主要是主機與助教維護工時；預設摘錄的查詢不收模型 API 費。正式使用再接學校帳號和課程角色，"
         "處理學生問題裡可能出現的個資並訂保存政策。任何公告都要由授課方確認。最後進入兩分鐘問答。"
         "老師原始需求參照《期末專題報告說明》的「投影片照這六個問題排」及「拿高分和拿低分的樣子」。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DESTINATION)
    args = parser.parse_args()
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    deck.core_properties.title = "Intra AI知識助理"
    deck.core_properties.subject = "神經網路與應用期末專題"
    cover(deck)
    links = agenda(deck)
    for make_slide in (users, why, flow, student, staff, reask, architecture, methods, evaluation, rollout):
        make_slide(deck)
    for shape, target in links:
        shape.click_action.target_slide = deck.slides[target - 1]
        shape_link = shape._element.find(".//" + qn("a:hlinkClick"))
        run_link = shape.text_frame.paragraphs[0].runs[0]._r.get_or_add_rPr().get_or_add_hlinkClick()
        run_link.set(qn("r:id"), shape_link.get(qn("r:id")))
        run_link.set("action", "ppaction://hlinksldjump")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    deck.save(args.output)


if __name__ == "__main__":
    main()
