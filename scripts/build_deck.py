"""Build the editable ListenLab presentation from demo data and measured results."""

import argparse
import json
import math
import subprocess
from array import array
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 13.333, 7.5
LEFT, RIGHT = 0.72, 12.61

SERIF = "Noto Serif CJK TC"
SANS = "Noto Sans CJK TC"
PAPER = "F8F7F1"
INK = "252722"
MUTED = "515651"
RULE = "A9ADA2"
FAINT = "DADCD2"
MAIN = "193F35"
ACCENT = "A23F2B"


def color(value):
    return RGBColor.from_string(value)


def remove_theme_effects(shape):
    style = shape._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style")
    if style is not None:
        shape._element.remove(style)


def text(slide, value, x, y, w, h, size=17, ink=INK, *, font=SANS, bold=False,
         align=PP_ALIGN.LEFT, leading=1.30):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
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


def line(slide, x1, y1, x2, y2, ink=RULE, thickness=0.7):
    shape = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2),
    )
    shape.line.color.rgb = color(ink)
    shape.line.width = Pt(thickness)
    remove_theme_effects(shape)
    return shape


def slide(deck, chapter, footer):
    page = deck.slides.add_slide(deck.slide_layouts[6])
    page.background.fill.solid()
    page.background.fill.fore_color.rgb = color(PAPER)
    if chapter:
        text(page, chapter, LEFT, 0.43, 11.85, 0.28, 11, MAIN, bold=True)
    line(page, LEFT, 7.035, RIGHT, 7.035)
    text(page, "回聲課堂  /  " + footer, LEFT, 7.14, 10.6, .23, 9, MUTED)
    text(page, f"{len(deck.slides):02}", 11.61, 7.12, 1.0, .23, 10, MAIN, align=PP_ALIGN.RIGHT)
    return page


def title(slide, value, *, x=LEFT, y=.91, w=11.88, h=1.24, size=32):
    return text(slide, value, x, y, w, h, size, MAIN, font=SERIF, bold=True, leading=1.23)


def notes(slide, time, value):
    slide.notes_slide.notes_text_frame.text = f"{time}\n\n{value}"


def label(slide, value, x, y, w=4.0, ink=MAIN):
    text(slide, value, x, y, w, .28, 11, ink, bold=True)


def paragraph(slide, value, x, y, w, h=0.92, size=16, ink=INK):
    text(slide, value, x, y, w, h, size, ink)


def waveform(slide, filepath, duration, start, end, x, y, w):
    """Show where the result sits in the actual demo recording."""
    pcm = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(filepath),
         "-ar", "16000", "-ac", "1", "-f", "s16le", "pipe:1"],
        check=True, capture_output=True,
    ).stdout
    samples = array("h")
    samples.frombytes(pcm)
    bins = 100
    levels = []
    for index in range(bins):
        group = samples[index * len(samples) // bins:(index + 1) * len(samples) // bins]
        levels.append(math.sqrt(sum(sample * sample for sample in group) / len(group)))
    maximum = max(levels)
    for index, rms in enumerate(levels):
        time = duration * (index + 0.5) / bins
        point = x + w * time / duration
        height = max(.014, .42 * rms / maximum)
        ink = ACCENT if start <= time <= end else MAIN
        line(slide, point, y - height / 2, point, y + height / 2, ink, 1.25)
    axis_y = y + .29
    line(slide, x, axis_y, x + w, axis_y, RULE)
    for moment in (start, end):
        point = x + w * moment / duration
        line(slide, point, y - .24, point, axis_y, ACCENT)
    text(slide, "00:00", x, axis_y + .10, .67, .24, 10, MUTED)
    text(slide, "錄音結束", x + w - .74, axis_y + .10, .74, .24, 10, MUTED, align=PP_ALIGN.RIGHT)


def cover(deck):
    page = slide(deck, "神經網路與應用  /  個人期末專題", "課堂錄音搜尋")
    line(page, LEFT, 1.05, RIGHT, 1.05, MAIN)
    title(page, "回聲課堂", y=1.49, w=8.9, h=1.18, size=68)
    text(page, "問一句話，找到老師\n解釋那個觀念的原音", LEFT + .03, 2.94, 8.1, 1.50,
         33, MAIN, font=SERIF, bold=True)
    paragraph(page, "給每週用課堂錄音補筆記或複習的學生。", LEFT + .04, 4.86, 8.3, .56, 19, MUTED)
    label(page, "學生會怎麼用", 9.22, 3.18, 3.29, ACCENT)
    line(page, 9.22, 3.62, RIGHT, 3.62, RULE)
    paragraph(page, "打問題\n看老師說過的那段文字\n點一下，聽那段錄音",
              9.22, 3.88, 3.17, 1.33, 15)
    notes(page, "0:20  開場",
          "當同學記得老師說過一個觀念，但忘記在哪一堂，會打開好幾份錄音逐段找。回聲課堂把這個問題變成搜尋。你打一句話，看到老師說過的片段，點一下便能聽到那段原音。")


def contents(deck):
    page = slide(deck, "報告順序", "六個問題")
    title(page, "目錄", y=1.20, w=4.26, size=53)
    paragraph(page, "先看學生遇到的問題和我的設計，再看兩個畫面怎麼用、系統怎麼做。",
              LEFT, 2.70, 4.40, 1.43, 19, MUTED)
    text(page, "放映時可點選章節名稱跳頁。", LEFT, 4.36, 4.39, .42, 13, MUTED)
    chapters = (
        ("需求", "誰每週需要回聽，哪一步最麻煩？", "03", 3),
        ("創意", "為什麼讓逐字稿可以直接播放？", "04", 4),
        ("示範", "學生怎麼查，誰來整理和發布？", "05–06", 5),
        ("實作", "前端、後端和 AI 分別做什麼？", "07–09", 7),
        ("驗證", "找到的片段真的是老師的講解嗎？", "10", 10),
        ("落地", "要在一堂真正的課上使用，還缺什麼？", "11", 11),
    )
    links = []
    line(page, 5.38, 1.40, RIGHT, 1.40, MAIN)
    for i, (chapter, description, pages, target) in enumerate(chapters, 1):
        y = 1.55 + .77 * (i - 1)
        text(page, str(i).zfill(2), 5.39, y + .018, .45, .40, 12, ACCENT, bold=True)
        heading = text(page, chapter, 6.05, y, 1.22, .47, 17, MAIN, bold=True)
        text(page, description, 7.37, y + .029, 4.03, .52, 13.3, INK)
        number = text(page, pages, 11.50, y + .046, 1.11, .39, 11, MUTED, align=PP_ALIGN.RIGHT)
        links.extend(((heading, target), (number, target)))
        line(page, 5.38, y + .58, RIGHT, y + .58, FAINT)
    notes(page, "0:20  報告路線",
          "按老師的六個問題走。前半先講問題和點子，再給大家看學生怎麼查、整理者怎麼上傳和發布。後半用同一份錄音說明前後端，最後用一個成功和一個失敗片段檢查這個設計。")
    return links


def audience(deck):
    page = slide(deck, "01  /  需求", "服務對象與每週任務")
    title(page, "回聽課堂錄音時，學生知道要找什麼，卻不知道在哪一堂", size=28.5)
    paragraph(page, "對象是同一門課裡，每週借助錄音補筆記、訂正或複習的學生。",
              LEFT, 1.80, 11.8, .50, 18, MUTED)
    line(page, LEFT, 2.64, 6.25, 2.64, MAIN)
    milestones = (
        ("課後", "每週存下錄音，筆記通常只留重點。"),
        ("下次複習", "想確認 Dropout 在預測時是否還要開。"),
        ("現在的做法", "猜是哪一堂，打開幾個檔案，來回拖進度條。"),
    )
    for i, (step, detail) in enumerate(milestones):
        y = 2.85 + i * .91
        text(page, step, LEFT, y, 1.70, .48, 15.5, MAIN, bold=True)
        text(page, detail, 2.52, y, 3.73, .71, 14.6, INK)
        line(page, LEFT, y + .67, 6.25, y + .67, FAINT)
    line(page, 6.94, 2.64, 6.94, 5.73)
    label(page, "複習情境示例", 7.50, 2.74, ink=ACCENT)
    text(page, "「我記得老師講過。\n我想回去聽他怎麼解釋。」", 7.42, 3.24, 5.16, 1.27,
         24, MAIN, font=SERIF, bold=True)
    paragraph(page, "找得到講解，就可以核對自己的筆記，再聽老師舉的例子。",
              7.50, 4.84, 4.91, .88, 16)
    text(page, "需求確認可從一個真實例子開始。詢問有回聽習慣的同學，最近一次想找哪段、目前怎麼找。",
         LEFT, 6.45, 11.87, .43, 13.3, MUTED)
    notes(page, "0:50  問題與對象",
          "我選的是一門有固定提供錄音的課。具體的學生可能在補課堂筆記或複習時，想核對 Dropout 的用法。即使大概記得老師解釋過，仍要找哪一堂和哪一段。這頁是使用情境示例。上台前請用你或同學實際遇到過的例子確認需求，記下他想找的觀念和原本的找法。")


def idea(deck):
    page = slide(deck, "02  /  創意", "為什麼做成這個系統")
    title(page, "把每段逐字稿做成一條可以直接回聽的引用", y=1.02, size=35)
    paragraph(page, "錄音轉成文字後，每個搜尋結果都連著講次、原文和可以直接播放的位置。",
              LEFT, 1.98, 11.88, .51, 18, MUTED)
    line(page, LEFT, 2.83, RIGHT, 2.83, MAIN)
    labels = (
        ("哪一堂", "第 06 週", .72, 2.62),
        ("老師說了什麼", "「推論時切換成評估模式，\n關閉隨機遮罩。」", 4.06, 4.52),
        ("從哪裡聽", "播放 00:31–00:41", 9.10, 3.45),
    )
    for label_value, value, x, w in labels:
        label(page, label_value, x, 3.05, w, ACCENT)
        text(page, value, x, 3.51, w, .90, 20, MAIN, font=SERIF, bold=True, leading=1.27)
    line(page, LEFT, 4.61, RIGHT, 4.61, RULE)
    text(page, "為何需要這個設計", LEFT, 4.98, 2.98, .38, 16, MAIN, bold=True)
    paragraph(page, "ChatGPT 等工具可以解釋概念。這個點子把每週錄音和校訂後的文字整理在同一門課，學生下次複習時還能繼續查，並直接核對原音。",
              4.06, 4.96, 8.51, .98, 16)
    label(page, "整個使用流程", LEFT, 6.14, 2.4, ACCENT)
    text(page, "整理者上傳錄音  →  系統轉錄  →  整理者校對並發布  →  學生搜尋和回聽",
         LEFT, 6.49, 11.86, .39, 14.5, MAIN, bold=True)
    notes(page, "1:35  說清楚設計與創新",
          "把這頁當成整場的主張。學生查的是老師在這門課的講法。ChatGPT 可以幫忙解釋 Dropout，也能在取得適當資料時協助找內容。這個專題把課程材料持續整理成可複用的資料。每次看見搜尋結果都能知道出自哪一堂、引用原句、按下去到哪裡開始聽。過幾天有新錄音可以加進來，術語打錯可以校訂，定位仍指向同一段。這樣學生回到課上講過的內容，能把自己的筆記和原音對上。創意是這個有來源、可校訂和可播放的使用方式。")


def student(deck, lecture, clip):
    page = slide(deck, "03  /  操作示範", "學生如何查和聽")
    title(page, "學生只要選課、提問，再點一下播放", y=.97, size=35)
    text(page, "錄音已發布後，從「課堂搜尋」開始。", LEFT, 1.78, 11.88, .32, 13.8, MUTED)
    steps = (
        ("選", "開「課堂搜尋」，選神經網路與應用。"),
        ("問", "輸入「Dropout 在預測時也要開嗎？」"),
        ("聽", "點搜尋結果的播放時間，可以查看完整逐字稿。"),
    )
    line(page, LEFT, 2.09, 5.72, 2.09, MAIN)
    for i, (name, detail) in enumerate(steps, 1):
        y = 2.31 + .99 * (i - 1)
        text(page, f"0{i}", LEFT, y + .03, .42, .32, 11.5, ACCENT, bold=True)
        text(page, name, 1.29, y, .63, .50, 20, MAIN, font=SERIF, bold=True)
        text(page, detail, 2.04, y + .025, 3.59, .65, 15.25, INK)
        line(page, LEFT, y + .74, 5.72, y + .74, FAINT)
    line(page, 6.24, 2.09, 6.24, 5.88)
    label(page, "查到的課堂原句", 6.72, 2.29, 5.78, ACCENT)
    text(page, "「推論時切換成評估模式，\n關閉隨機遮罩。」", 6.62, 2.73, 5.97, 1.20, 22,
         MAIN, font=SERIF, bold=True)
    text(page, "第 06 週  /  點播放 00:31–00:41", 6.72, 4.08, 5.79, .36, 14.5, MAIN, bold=True)
    waveform(page, ROOT / "demo" / lecture["file"], lecture["duration_ms"] / 1000,
             clip["start_ms"] / 1000, clip["end_ms"] / 1000, 6.72, 4.93, 5.87)
    text(page, "磚紅區表示會跳到的講解片段。", 6.72, 5.74, 5.80, .34, 12, MUTED)
    text(page, "示範使用合成錄音。老師可以用相同內容臨場出一個新問題。",
         LEFT, 6.44, 11.88, .43, 14, MUTED)
    notes(page, "1:25  現場從學生畫面開始",
          "開啟首頁的課堂搜尋，選神經網路與應用，再點或輸入示例。Dropout 是訓練神經網路時會隨機丟掉部分神經元的一種作法。推論就是模型正式做預測。結果中有老師說的原句，點播放，讓大家聽幾個字核對。這三小段是示範用合成教材，方便作相同示範。可以讓老師臨場問一個新問題。若第一筆找錯，也讓大家看真正命中的片段。")


def organizer(deck):
    page = slide(deck, "03  /  操作示範", "誰整理錄音，以及如何管理")
    title(page, "「錄音管理」是給上傳、校對和發布錄音的人用的", size=29.5)
    paragraph(page, "個人使用時可以是學生自己。若是一堂全班共用的課，可由有分享權限的老師或助教整理。",
              LEFT, 1.80, 11.88, .55, 17, MUTED)
    line(page, LEFT, 2.56, RIGHT, 2.56, MAIN)
    actions = (
        ("01", "上傳", "選這門課和音檔，按「加入轉錄佇列」。", "系統轉成逐字稿，先列為草稿。"),
        ("02", "校訂", "按「校訂」聽原音，修正用詞後按「儲存校正」。", "例如核對後把 DrawQuant 改成 dropout。"),
        ("03", "發布", "確認可分享後，按「發布」並確認。", "學生才能在這門課搜到這份錄音。"),
    )
    for i, (number, name, action, outcome) in enumerate(actions):
        y = 2.80 + i * 1.03
        text(page, number, LEFT, y + .055, .59, .42, 13, ACCENT, bold=True)
        text(page, name, 1.50, y, 1.34, .46, 19, MAIN, bold=True)
        text(page, action, 3.06, y + .003, 4.55, .73, 15.5, INK)
        text(page, outcome, 8.09, y + .003, 4.47, .73, 14.8, MUTED)
        line(page, LEFT, y + .78, RIGHT, y + .78, FAINT)
    text(page, "錄音整理好之後，學生回「課堂搜尋」可以直接用修正後的詞查找。",
         LEFT, 6.35, 11.88, .47, 14.7, MAIN, bold=True)
    notes(page, "1:10  示範錄音管理",
          "管理員在這裡指負責整理錄音的人。個人版的使用者也可以自己上傳。演示時先放一份已轉錄的草稿，點「校訂」、聽原音，儲存術語修正，再確認發布。不用在台上等完整轉錄。轉回學生端，使用修正後的詞搜尋。這個流程讓同一份錄音整理一次，下次可以用不同的問題找到它。")


def architecture(deck):
    page = slide(deck, "04  /  技術實作", "先分清楚畫面和背後的工作")
    title(page, "前端是操作畫面，後端把操作變成資料和結果", size=33)
    line(page, LEFT, 2.05, RIGHT, 2.05, MAIN)
    label(page, "前端  /  你在瀏覽器看到的", LEFT, 2.26, 5.03, ACCENT)
    label(page, "後端  /  電腦在背後做的", 6.86, 2.26, 5.65, ACCENT)
    paragraph(page, "React／TypeScript 提供「課堂搜尋」和「錄音管理」兩個畫面，處理按鈕、輸入和播放器。",
              LEFT, 2.68, 5.28, 1.12, 16)
    paragraph(page, "FastAPI 接收請求並執行處理。SQLite 保存逐字稿和段落位置，音檔存於本機。",
              6.86, 2.68, 5.67, 1.12, 16)
    line(page, 6.35, 2.20, 6.35, 6.17, RULE)
    line(page, LEFT, 3.85, 5.98, 3.85, FAINT)
    line(page, 6.86, 3.85, RIGHT, 3.85, FAINT)
    for i, (on_screen, in_service) in enumerate((
        ("學生按「搜尋」\n畫面送出課程和問題。", "先找這門課已發布的片段。\n把引用原文和播放位置送回畫面。"),
        ("整理者上傳錄音\n畫面顯示轉錄進度，等草稿完成。", "背景處理把音檔切段、轉錄、存檔。\n等整理者確認再讓學生查到。"),
    )):
        y = 4.06 + i * 1.07
        text(page, on_screen, LEFT, y, 5.23, .80, 15.5, MAIN)
        text(page, in_service, 6.86, y, 5.66, .80, 15.5, INK)
    text(page, "同一個人可以操作兩個畫面。上傳和發布負責準備資料，搜尋和跳播負責使用資料。",
         LEFT, 6.51, 11.87, .41, 14, MUTED)
    notes(page, "0:55  用兩個按鈕解釋架構",
          "前端就是你剛才看見的兩個操作頁，學生的搜尋頁、整理者的錄音管理頁。後端是 FastAPI 和它在電腦裡做的工作。學生一按搜尋，前端送問題，後端去 SQLite 找資料，再把結果傳回前端。整理者一上傳，後端在背景把音檔變成逐字稿，前端顯示進度。學生和整理者指使用的人。前端和後端則指系統的分工。")


def prepare(deck):
    page = slide(deck, "04  /  技術實作", "錄音成為可以搜尋的材料")
    title(page, "後端把一整份錄音變成一段段有位置的文字", size=33)
    line(page, LEFT, 2.10, 7.26, 2.10, MAIN)
    process = (
        ("先切出許多小段", "FFmpeg 把音檔轉成固定取樣率的音訊，系統在音量較低處切段，記下每段的開始和結束。"),
        ("再把聲音變成文字", "Whisper 做語音辨識（ASR）。這版用 Sherpa-ONNX 執行本機量化模型，在 CPU 轉錄。"),
        ("保存草稿，等整理者發布", "SQLite 保存同一段的文字與時間。整理者校正後確認發布，學生就能搜尋。"),
    )
    for i, (head, body) in enumerate(process):
        y = 2.26 + 1.22 * i
        text(page, f"0{i + 1}", LEFT, y + .015, .52, .35, 12, ACCENT, bold=True)
        text(page, head, 1.41, y, 5.78, .44, 17.5, MAIN, bold=True)
        paragraph(page, body, 1.41, y + .49, 5.80, .67, 14.4)
        line(page, LEFT, y + 1.03, 7.26, y + 1.03, FAINT)
    line(page, 7.79, 2.10, 7.79, 5.81)
    label(page, "切出來的一段會保存三件事", 8.29, 2.37, 4.22, ACCENT)
    fields = (
        ("原音是哪一堂", "錄音識別碼"),
        ("聲音何時開始、結束", "片段起訖時間"),
        ("人在這段說了什麼", "逐字稿文字"),
    )
    for i, (question, answer) in enumerate(fields):
        y = 2.89 + i * .87
        text(page, question, 8.29, y, 4.22, .38, 15, MAIN, bold=True)
        text(page, answer, 8.29, y + .39, 4.22, .32, 13, MUTED)
    text(page, "校訂時文字更新，錄音與播放位置仍然連在同一段。",
         LEFT, 6.49, 11.87, .43, 14.5, MAIN, bold=True)
    notes(page, "0:50  錄音如何準備好",
          "我們先把很長的聲音切成小段。系統知道每段在原檔裡從哪裡開始，再把音訊交給 Whisper 轉成文字。Whisper 是預訓練模型，本專題用 Sherpa-ONNX 在 CPU 執行其小型量化版本。SQLite 把該段的原文、修改後文字和時間放在一起。這樣校正文字後，點原音仍回到同一個位置。")


def query(deck):
    page = slide(deck, "04  /  技術實作", "搜尋如何接到播放器")
    title(page, "搜尋先找相符的逐字稿，再用同一段的時間跳播", size=31.5)
    paragraph(page, "學生問「Dropout 在預測時也要開嗎？」", LEFT, 1.95, 11.87, .46, 18, MAIN)
    line(page, LEFT, 2.69, RIGHT, 2.69, MAIN)
    path = (
        ("先選範圍", "系統只看這一門課\n已發布的逐字稿。"),
        ("找相符文字", "BM25 先找含 dropout 等詞的段落。\n換個說法可用語意向量補查。"),
        ("回傳可播的引用", "把課程錄音、文字和時間一起回傳。\n點下去，播放器跳到該段起點。"),
    )
    for i, (head, body) in enumerate(path):
        x, width = ((LEFT, 2.80), (4.28, 3.23), (8.49, 4.10))[i]
        label(page, f"0{i + 1}", x, 2.87, width, ACCENT)
        text(page, head, x, 3.25, width, .46, 19, MAIN, font=SERIF, bold=True)
        text(page, body, x, 3.85, width, 1.19, 14.5, INK)
    line(page, LEFT, 5.28, RIGHT, 5.28, RULE)
    text(page, "播放和 AI 回答", LEFT, 5.53, 3.05, .43, 17, MAIN, bold=True)
    paragraph(page, "播放器讀已儲存的時間。選配的 RAG 回答會先找到原文，再讓本機模型據此整理答案。",
              4.28, 5.53, 8.30, .80, 15)
    notes(page, "0:50  問題如何連回原音",
          "系統先篩選課程，再在這批文字中找符合的段落。第一版預設 BM25，會讓明確的課堂術語比較容易找到。語意向量和混合檢索可作為補查。如果學生問問題而需要整句回答，可啟用選配 RAG，把候選段落交給本機 Ollama，並由後端檢查模型引用的 ID。這個專題的核心回放直接取資料庫已存的時間。")


def validation(deck, results):
    page = slide(deck, "05  /  驗證", "有沒有找到真正的講解")
    title(page, "搜尋有結果之後，還要點開確認那段真的有講解", size=30)
    line(page, LEFT, 2.25, RIGHT, 2.25, MAIN)
    label(page, "成功的例子", LEFT, 2.49, 5.59, ACCENT)
    text(page, "問 Dropout 在預測時要不要開", LEFT, 2.94, 5.64, .65, 19.5, MAIN, font=SERIF, bold=True)
    paragraph(page, "第一筆引用指向第 06 週。點播放，能聽見老師說推論時應切換評估模式。",
              LEFT, 3.75, 5.58, .98, 16)
    line(page, 6.42, 2.50, 6.42, 5.05)
    label(page, "找錯位置的例子", 6.89, 2.49, 5.66, ACCENT)
    text(page, "問老師怎麼用考試解釋過擬合", 6.89, 2.94, 5.65, .65, 19.5, MAIN, font=SERIF, bold=True)
    paragraph(page, "混合模式先找到章節預告，真正的考卷例子排第 3。遇到這種情況，學生還要聽候選片段核對。",
              6.89, 3.75, 5.66, 1.14, 16)
    line(page, LEFT, 5.30, RIGHT, 5.30, RULE)
    total = results["answerable_count"]
    hits = results["modes"]["keyword"]["hit_at_1"]
    paragraph(page, f"原做法要猜週次、逐段試聽。平台先顯示講次和候選原文，再讓學生點播核對。\n用合成錄音實測，預設搜尋有 {hits}／{total} 題把參考講解排在第一筆。",
              LEFT, 5.58, 11.88, .84, 15.3)
    notes(page, "0:50  用成功和錯例說明價值",
          "用現場點播讓大家看到成功的證據，再講一個會找錯的地方。學生不必逐堂猜，但輸入口語化時，搜尋結果可能先挑到只是預告的段落。這版在合成參考逐字稿測到 18 題中 16 題第一筆命中。這個數字評估定位，真人使用意願需要另做試用。對照的是原本手動拖播放器和新流程怎麼完成同一件事。")


def deployment(deck):
    page = slide(deck, "06  /  落地", "如何在一堂課使用")
    title(page, "先有一份能分享的錄音，再請常回聽的同學試用", size=32)
    steps = (
        ("資料與隱私", "取得錄音使用和分享同意，處理個資。正式開放給其他同學前，設定誰能看這門課的資料。"),
        ("整理成本", "本機需要存原音和播放用音檔、執行語音轉錄，也要有人抽聽並校對課程術語。"),
        ("需要人確認", "校對逐字稿、確認發布與撤回。讓有回聽習慣的同學試找一段，詢問下次是否願意再用。"),
    )
    line(page, LEFT, 2.22, RIGHT, 2.22, MAIN)
    for i, (head, body) in enumerate(steps):
        y = 2.45 + i * 1.02
        text(page, head, LEFT, y, 2.8, .49, 18, MAIN, bold=True)
        paragraph(page, body, 3.23, y + .024, 9.21, .69, 16)
        line(page, LEFT, y + .80, RIGHT, y + .80, FAINT)
    text(page, "是否值得保留這個點子，取決於同學下次想複習時，能不能用它找回原音。",
         LEFT, 6.22, 11.88, .49, 16, MAIN, bold=True)
    notes(page, "0:55  落地與收尾",
          "導入一門課先處理錄音使用同意和發布範圍。成本是轉錄運算、存原檔和播放副本，以及校稿時間。以 48 kbps 推算，播放用副本約 22 MB／小時，原檔另計。有可分享的錄音後，請一位本來就會回聽的同學完成尋音任務，問下次願不願意再用及原因。到目前已完成合成資料的功能測試與定位測試，真人結果尚待收集。")


def search_appendix(deck):
    page = slide(deck, "附錄 A  /  方法補充", "AI 如何參與")
    title(page, "為什麼把語音辨識、檢索和生成分開？", size=34)
    line(page, LEFT, 2.20, RIGHT, 2.20, MAIN)
    choices = (
        ("ASR", "Whisper small INT8 在本機把切段音訊轉成文字。起訖時間由音訊的取樣位置換算。"),
        ("BM25", "中英斷詞後以詞頻、逆文件頻率和段長計分，適合直接找 dropout 等課程術語。"),
        ("Embedding＋RRF", "用中文 300 維詞向量平均與 cosine 排序。RRF 把關鍵字與語意榜單的名次合併。"),
        ("RAG（選配）", "檢索先找逐字稿，再用 Ollama 的 LLM 生成。後端核對引用 ID，時間取自已有片段。"),
    )
    for i, (head, body) in enumerate(choices):
        y = 2.39 + i * .91
        text(page, head, LEFT, y, 3.03, .43, 17.3, MAIN, bold=True)
        paragraph(page, body, 3.80, y + .015, 8.76, .74, 15)
        line(page, LEFT, y + .69, RIGHT, y + .69, FAINT)
    text(page, "新錄音發布或校訂後，更新搜尋資料即可。如何選排序方法可看專案的實驗紀錄。",
         LEFT, 6.29, 11.88, .47, 14, MUTED)
    notes(page, "備用  /  回答技術方法",
          "語意向量是靜態中文詞向量的池化，忽略詞序與部分語境。RRF 每榜用 1／(60＋名次) 加權。有興趣可看實驗資料逐題比較。音訊轉成逐字稿後，課堂每週增加新內容時，更新可檢索材料即可。Ollama 是選配功能，實際生成品質仍待實測。")


def records_appendix(deck):
    page = slide(deck, "附錄 B  /  資料與管理", "原音位置如何保留")
    title(page, "校訂逐字稿之後，為什麼點擊還是找到同一段？", size=31.5)
    line(page, LEFT, 2.20, RIGHT, 2.20, MAIN)
    label(page, "每段保存資料", LEFT, 2.39, 5.30, ACCENT)
    for i, (key, desc) in enumerate((
        ("lecture_id", "這段屬於哪個錄音檔"),
        ("segment_id", "搜尋和校訂共用的片段編號"),
        ("start_ms／end_ms", "原音片段在音檔中的起訖"),
        ("text／revision", "最新文字和校訂版本"),
    )):
        y = 2.88 + i * .61
        text(page, key, LEFT, y, 2.34, .37, 13.5, MAIN, bold=True)
        text(page, desc, 3.02, y, 3.25, .41, 13.5, INK)
        line(page, LEFT, y + .40, 6.27, y + .40, FAINT)
    line(page, 6.75, 2.41, 6.75, 6.09)
    label(page, "實際動作", 7.25, 2.39, 5.28, ACCENT)
    paragraph(page, "搜尋用片段 ID 取得原文和起點。播放器把起點換成秒數，讀同一個 MP3。",
              7.25, 2.87, 5.30, .84, 15)
    paragraph(page, "校訂時同一筆 SQLite 交易更新文字、向量和歷史。舊版本會收到 HTTP 409。",
              7.25, 3.99, 5.31, .87, 15)
    paragraph(page, "原音以 HTTP Range 分段載入，未發布或下架後，學生端不能讀取。",
              7.25, 5.11, 5.30, .90, 15)
    text(page, "程式、逐題結果與真人試用紀錄表收在 GitHub 專案。",
         LEFT, 6.54, 11.88, .37, 13.5, MUTED)
    notes(page, "備用  /  回答資料架構",
          "被問到技術細節時，可從一筆紀錄講起。lecture_id 找原音，segment_id 知道是哪一段，start_ms 找跳播的實際位置。校訂保存 revision 避免覆寫別人的編輯，並留原稿、歷史和時間。課堂參考老師《期末專題報告說明》的六個問題與評分備註。")


def build(output):
    results = json.loads((ROOT / "evaluation/results.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "demo/lectures.json").read_text(encoding="utf-8"))
    lecture = next(item for item in manifest["lectures"] if item["id"] == "demo-regularization")
    clip = next(item for item in lecture["segments"] if item["key"] == "dropout")
    deck = Presentation()
    deck.slide_width = Inches(WIDTH)
    deck.slide_height = Inches(HEIGHT)
    deck.core_properties.title = "回聲課堂｜問一句話，找到老師解釋那個觀念的原音"
    deck.core_properties.subject = "神經網路與應用 期末專題"
    deck.core_properties.keywords = "課堂複習, 可回聽引用, Whisper, BM25, RAG"
    cover(deck)
    links = contents(deck)
    audience(deck)
    idea(deck)
    student(deck, lecture, clip)
    organizer(deck)
    architecture(deck)
    prepare(deck)
    query(deck)
    validation(deck, results)
    deployment(deck)
    search_appendix(deck)
    records_appendix(deck)
    for shape, page in links:
        shape.click_action.target_slide = deck.slides[page - 1]
    deck.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/期末專題報告-回聲課堂.pptx")
    build(parser.parse_args().output)
