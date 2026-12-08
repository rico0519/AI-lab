"""Build the editable ListenLab presentation from demo data and measured results."""

import argparse
import json
import math
import subprocess
from array import array
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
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


def bar(slide, x, y, w, h, ink):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color(ink)
    shape.line.fill.background()
    remove_theme_effects(shape)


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


def waveform(slide, filepath, duration, start, end):
    # Display the RMS envelope of the shipped demo recording, with the cited range on the same axis.
    pcm = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(filepath),
         "-ar", "16000", "-ac", "1", "-f", "s16le", "pipe:1"],
        check=True, capture_output=True,
    ).stdout
    samples = array("h")
    samples.frombytes(pcm)
    bins = 176
    levels = []
    for index in range(bins):
        group = samples[index * len(samples) // bins:(index + 1) * len(samples) // bins]
        levels.append(math.sqrt(sum(sample * sample for sample in group) / len(group)))
    maximum = max(levels)
    center = 5.62
    for index, rms in enumerate(levels):
        time = duration * (index + 0.5) / bins
        x = LEFT + (RIGHT - LEFT) * time / duration
        height = max(.018, .60 * (rms / maximum))
        ink = ACCENT if start <= time <= end else MAIN
        line(slide, x, center - height / 2, x, center + height / 2, ink, 1.35)
    line(slide, LEFT, 6.04, RIGHT, 6.04)
    for time in (0, 15, 30, 45, 60):
        x = LEFT + (RIGHT - LEFT) * time / duration
        line(slide, x, 6.04, x, 6.14)
        text(slide, f"{time} s", min(x, RIGHT - .42), 6.21, .54, .28, 9.5, MUTED)
    for time in (start, end):
        x = LEFT + (RIGHT - LEFT) * time / duration
        line(slide, x, 5.22, x, 6.04, ACCENT, .85)
    text(slide, "第 06 週示範音檔的音量隨時間變化。磚紅範圍是此題引用的原音。",
         LEFT, 6.64, 10.65, .25, 10.5, MUTED)


def cover(deck, lecture, clip):
    page = slide(deck, "", "神經網路與應用 · 個人期末專題")
    label(page, "神經網路與應用  /  個人期末專題", LEFT, .55, 6)
    line(page, LEFT, 1.04, RIGHT, 1.04, MAIN)
    title(page, "回聲課堂", y=1.38, w=7.75, h=1.30, size=71)
    text(page, "從自然語言問題找到\n老師講解的原音位置", LEFT + .025, 2.91, 7.1, 1.35, 29,
         MAIN, font=SERIF, bold=True, leading=1.25)
    text(page, "給每週用課堂錄音補筆記或複習的學生", LEFT + .025, 4.41, 7.0, .38, 16, MUTED)
    label(page, "第 06 週 · 過擬合與正則化", 8.59, 2.28, 3.9)
    text(page, f"00:{clip['start_ms']/1000:06.3f}", 8.51, 2.81, 4.1, .93, 48, ACCENT, bold=True)
    text(page, "Dropout 示範的播放起點", 8.61, 3.89, 3.96, .32, 13, MUTED)
    waveform(page, ROOT / "demo" / lecture["file"], lecture["duration_ms"] / 1000,
             clip["start_ms"] / 1000, clip["end_ms"] / 1000)
    notes(page, "0:20  開場",
          "回聲課堂的任務是把一個複習問題對到課堂的原音。例如我想查 Dropout 推論時是否啟用，投影片上的磚紅區就是可以點回去聽的那段。下方波形由自編合成音檔計算，時間取自示範的參考逐字稿。")


def audience(deck):
    page = slide(deck, "01  /  WHO　服務對象與痛點", "需求")
    title(page, "學生每週回聽補筆記，\n最費工的是找出講解的起點", w=7.1, size=32)
    label(page, "具體使用者", LEFT, 2.55)
    paragraph(page, "同一門課裡，習慣用錄音補筆記、訂正或複習的學生。第一位試用者可以是自己或已有固定回聽習慣的同學。",
              LEFT, 2.96, 6.54, 1.05, 17)
    line(page, LEFT, 4.19, 7.12, 4.19, MAIN)
    steps = (
        ("01", "每週累積", "依各週存放錄音，筆記只寫術語。"),
        ("02", "複習卡住", "記得老師解釋過，忘了在哪一堂。"),
        ("03", "反覆試聽", "打開數個檔案，拖進度條確認位置。"),
    )
    for i, (index, head, body) in enumerate(steps):
        y = 4.43 + i * .63
        text(page, index, LEFT, y + .015, .41, .35, 12, ACCENT, bold=True)
        text(page, head, 1.30, y, 1.38, .36, 15, MAIN, bold=True)
        text(page, body, 2.84, y + .018, 4.3, .37, 14.5, INK)
        line(page, LEFT, y + .44, 7.12, y + .44, FAINT)
    line(page, 7.68, 2.33, 7.68, 6.36, RULE)
    label(page, "複習情境示例", 8.09, 2.57, ink=ACCENT)
    text(page, "「我記得老師用\n考卷打比方。\n這是哪一堂？」", 8.00, 3.02, 4.60, 1.96, 26, MAIN,
         font=SERIF, bold=True, leading=1.38)
    paragraph(page, "試用時記下學生最近的一次回聽、原做法和找到原音所需時間。",
              8.08, 5.46, 4.36, .81, 15, MUTED)
    notes(page, "0:45  說明使用者與日常需求",
          "對象先縮到同一門課中、已經有回聽習慣的同學。每週累積的檔案會讓找位置變成反覆的工作。例子是學生記得老師用考卷形容模型背答案，卻想不起來在哪一週。這是使用情境示例。上台時可用自己或一位同學的真實經驗替換，講出是哪一門課、要找什麼、平常怎麼找和最耗時的步驟。")


def alternatives(deck):
    page = slide(deck, "02  /  WHY　現行做法與上手成本", "同資料比較")
    title(page, "同一批課堂資料，哪個工具能更快帶學生回到原音？", size=29)
    paragraph(page, "對照任務從看到題目開始，直到學生聽見標註的講解為止。每種工具都可使用原本支援的操作。",
              LEFT, 1.77, 11.48, .64, 17, MUTED)
    x0, x1, x2 = LEFT, 3.47, 8.24
    line(page, x0, 2.51, RIGHT, 2.51, MAIN, 1.2)
    label(page, "現行工具", x0, 2.69, 2.5)
    label(page, "用同一題執行的操作", x1, 2.69, 4.55)
    label(page, "從找到答案到聽見原音", x2, 2.69, 4.37)
    line(page, x0, 3.05, RIGHT, 3.05)
    entries = (
        ("手動回聽", "用當前播放器和筆記，\n逐堂找講解。", "記錄試聽幾段、找的位置及耗時。"),
        ("GPT／Claude", "提供同一批帶時間戳的逐字稿，\n找出錄音與起訖。", "使用工具提供的引用或跳播功能，\n觀察還需要哪些操作。"),
        ("地端 Codex", "讓 Codex 讀同一批本機資料，\n查檔名與時間。", "記錄搜尋指令、開檔及定位步驟。"),
        ("回聲課堂", "在一門課中持續累積已發布錄音，\n直接點命中的段落。", "同頁核對逐字稿、播放來源。\n校訂後可以立即重查。"),
    )
    for i, (tool, action, check) in enumerate(entries):
        y = 3.09 + .72 * i
        text(page, tool, x0, y + .095, 2.62, .48, 17, ACCENT if i == 3 else MAIN, bold=True)
        text(page, action, x1, y + .03, 4.64, .65, 14.25, INK, leading=1.19)
        text(page, check, x2, y + .03, 4.36, .65, 14.25, INK, leading=1.19)
        line(page, x0, y + .68, RIGHT, y + .68, FAINT)
    text(page, "差異要用「首次是否找對」和「到達正確原音的秒數」驗證。現成工具比較待真人試跑。",
         LEFT, 6.33, 11.87, .44, 14.5, MUTED)
    notes(page, "0:45  交代為何做成應用",
          "GPT、Claude 或地端 Codex 也可能找到正確片段，所以把學生實際聽到正確原音設為計時終點。各工具用同一批可用的逐字稿、錄音和題目，並允許使用內建的引用和跳播能力。持續累積音檔、跨堂搜尋與校訂後重查是這個工作流程的差異。真人操作成本仍需實測，後面的數字是檢索比較。")


def student_demo(deck, clip):
    page = slide(deck, "03  /  HOW　學生端示範", "從查詢到跳播")
    title(page, "學生輸入問題，點搜尋結果就能回到那段課堂原音", size=29)
    line(page, LEFT, 1.86, RIGHT, 1.86, MAIN)
    label(page, "輸入", LEFT, 2.16)
    text(page, "「Dropout 在預測時\n也要開嗎？」", LEFT - .10, 2.58, 6.01, 1.27, 28, MAIN,
         font=SERIF, bold=True, leading=1.30)
    label(page, "回傳的逐字稿", LEFT, 4.17)
    paragraph(page, "「丟棄法叫 dropout。……推論時切換成評估模式，關閉隨機遮罩。」",
              LEFT, 4.56, 5.64, 1.02, 18)
    line(page, 6.90, 2.20, 6.90, 5.64, RULE)
    label(page, "點擊引用後的播放位置", 7.41, 2.16, 4.97)
    text(page, f"00:{clip['start_ms']/1000:06.3f}", 7.34, 2.63, 5.0, 1.07, 61, ACCENT, bold=True)
    paragraph(page, "第 06 週 · 過擬合與正則化\n介面顯示 00:31–00:41，可展開上下文。",
              7.42, 4.12, 5.01, .92, 16)
    text(page, "課堂搜尋  →  輸入問題  →  點「播放 00:31–00:41」  →  查看完整逐字稿",
         LEFT, 5.94, 11.81, .41, 14.5, MAIN, bold=True)
    text(page, "示範用合成錄音與參考逐字稿。老師可用相同錄音出一個事前未知的問題。",
         LEFT, 6.48, 11.81, .40, 13.5, MUTED)
    notes(page, "1:05  現場示範學生端",
          "打開學生端，用示例問題搜尋，指出講次、引用的原文和時間範圍。點播放 00:31–00:41，讓同學聽兩三秒，再打開完整逐字稿。實際開始點是 31.653 秒。請老師用三段短講問一題事前沒有設定過的問題。若它先找到預告、漏掉講解或找出一則不相關片段，保留畫面給後面的失敗案例。")


def admin_demo(deck):
    page = slide(deck, "03  /  HOW　管理員端示範", "上傳、校訂與發布")
    title(page, "管理員先校對 Whisper 逐字稿，再把音檔發布給學生", size=29)
    actions = (
        ("上傳與處理", "選課程、語言、音檔，進入 SQLite 任務佇列。"),
        ("核對和改字", "點時間回聽，修正專有名詞，儲存並查看校訂紀錄。"),
        ("確認發布", "核對分享範圍後手動發布。回學生頁用新詞重查。"),
    )
    line(page, LEFT, 2.11, 7.46, 2.11, MAIN)
    for index, (name, action) in enumerate(actions, start=1):
        y = 2.27 + (index - 1) * 1.13
        text(page, str(index).zfill(2), LEFT, y + .03, .59, .42, 17, ACCENT, bold=True)
        text(page, name, 1.47, y, 5.86, .43, 18, MAIN, bold=True)
        paragraph(page, action, 1.47, y + .43, 5.97, .58, 15)
        line(page, LEFT, y + .92, 7.46, y + .92, FAINT)

    line(page, 7.96, 2.11, 7.96, 5.86)
    label(page, "實測 ASR 的誤辨案例", 8.34, 2.31, 4.25, ACCENT)
    text(page, "DrawQuant", 8.30, 2.77, 4.28, .71, 36, MUTED, font=SERIF, bold=True)
    text(page, "以原音核對後校正為", 8.35, 3.64, 4.14, .33, 14, MUTED)
    text(page, "dropout", 8.29, 4.11, 4.28, .68, 38, MAIN, font=SERIF, bold=True)
    paragraph(page, "一起更新可搜尋文字及向量。\n原稿、段落 ID 和起訖位置仍可追溯。",
              8.35, 5.05, 4.19, .77, 14.5)
    text(page, "錄音管理  →  選「校訂」  →  儲存校正  →  確認發布  →  回學生端重查",
         LEFT, 6.36, 11.86, .40, 14, MUTED)
    notes(page, "0:55  現場示範管理端",
          "先備好一份由授權音檔轉錄的草稿。開啟逐字稿核對一個實際誤辨，像測試中 dropout 被辨識為 DrawQuant。儲存後查看校訂紀錄。向老師指出音訊時間和原始轉錄仍有保存，校訂後的文字與向量一起更新。確認具分享權後按發布，學生端用正確的詞重查。")


def arrow(slide, x, y, length=.41):
    tip = x + length
    line(slide, x, y, tip, y, MAIN)
    line(slide, tip - .085, y - .07, tip, y, MAIN)
    line(slide, tip - .085, y + .07, tip, y, MAIN)


def architecture(deck):
    page = slide(deck, "04  /  WHAT　前後端與資料流", "系統架構")
    title(page, "上傳路徑生成逐字稿，查詢路徑把它送回原音", size=30)
    paragraph(page, "React／TypeScript 負責介面，FastAPI 統一提供 API，轉錄由背景 Worker 處理。",
              LEFT, 1.70, 11.88, .51, 17, MUTED)
    lanes = (
        ("管理員寫入", 2.34, (
            ("上傳錄音", "React 管理頁\n接收課程、語言、音檔"),
            ("背景轉錄", "FastAPI 回 202\nWorker 取出排隊任務"),
            ("切段並建立索引", "FFmpeg、Whisper\n產生逐字稿和向量"),
            ("審核後發布", "SQLite 儲存階段與版本\n本機檔案供回放"),
        )),
        ("學生讀取", 4.53, (
            ("提問", "React 查詢頁\n送出問題和課程 ID"),
            ("篩選候選片段", "FastAPI 讀 SQLite\n限該課程的已發布段落"),
            ("檢索與排序", "BM25／Embedding／RRF\n回傳原文、ID、時間"),
            ("播放來源", "HTML Audio 跳播\nHTTP Range 讀 MP3"),
        )),
    )
    for name, y, stages in lanes:
        line(page, LEFT, y, RIGHT, y, MAIN)
        label(page, name, LEFT, y + .13, ink=ACCENT)
        for index, (heading, body) in enumerate(stages):
            x = (.72, 3.69, 6.67, 9.73)[index]
            text(page, heading, x, y + .55, 2.64, .40, 17, MAIN, bold=True)
            text(page, body, x, y + 1.08, 2.82, .67, 12.8, INK, leading=1.28)
            if index < 3:
                arrow(page, x + 2.49, y + .74)
    text(page, "兩條路徑共用資料。lecture_id 找播放檔，segment_id 找逐字稿與起訖毫秒。",
         LEFT, 6.56, 11.87, .36, 14, MUTED)
    notes(page, "0:45  兩條路徑",
          "先看上半條。管理頁送檔，FastAPI 收件就回 202，背景 Worker 負責把音檔變成可搜尋的資料庫紀錄，人工確認後才發布。再看下半條。學生介面送課程和問題，後端只從這門課公開的逐字稿排序，回傳片段 ID、播放檔和時間戳。播放器使用這個關係取得原音。SQLite 存結構化內容，MP3 實體檔留在本機。")


def transcription(deck):
    page = slide(deck, "04  /  WHAT　ASR 與時間對齊", "音訊處理")
    title(page, "先為音訊切段，再由 Whisper 轉成文字並寫入時間戳", size=29)
    stages = (
        ("正規化音訊", "FFmpeg 解碼為單聲道 16 kHz PCM，另輸出 48 kbps MP3 供瀏覽器播放。"),
        ("找低音量處切段", "每段從起點後 11–17 秒尋找低能量分界。保留原音的取樣起點與終點。"),
        ("在 CPU 上執行 ASR", "Sherpa-ONNX 執行多語 Whisper small INT8，逐段轉錄，再以 OpenCC 轉成繁體中文。"),
        ("寫入段落及搜尋資料", "將文字、向量、段落 ID、起訖毫秒一併存入 SQLite，供之後校訂和檢索。"),
    )
    line(page, LEFT, 2.03, 7.59, 2.03, MAIN)
    for i, (head, body) in enumerate(stages):
        y = 2.15 + i * 1.05
        text(page, f"{i + 1:02}", LEFT, y + .03, .49, .38, 13, ACCENT, bold=True)
        text(page, head, 1.40, y, 6.10, .41, 17, MAIN, bold=True)
        paragraph(page, body, 1.40, y + .39, 6.14, .58, 14.2)
        line(page, LEFT, y + .93, 7.59, y + .93, FAINT)
    line(page, 8.14, 2.03, 8.14, 6.28)
    label(page, "真實轉錄流程的一個切分點", 8.55, 2.38, 4.0, ACCENT)
    text(page, "451,200 ÷ 16,000", 8.52, 2.87, 4.08, .59, 23, MAIN, bold=True)
    text(page, "＝ 28.200 秒", 8.43, 3.64, 4.16, .67, 34, ACCENT, font=SERIF, bold=True)
    paragraph(page, "取樣位置除以取樣率，即為段落起點。時間戳指向段落起點，段內仍可能有數句話。",
              8.55, 4.57, 4.04, 1.17, 15)
    text(page, "此頁時間取自實跑的 Whisper 切段。示範查詢頁使用參考逐字稿，因此段落邊界不同。",
         LEFT, 6.54, 11.86, .35, 13.5, MUTED)
    notes(page, "0:40  轉錄和定位",
          "Automatic Speech Recognition 由預訓練的 Whisper 執行。FFmpeg 先整理成固定取樣率。這版用低能量找分段位置，再把音檔裡的樣本位置換算成絕對秒數。例如取樣位置 451200 對應 28.200 秒。後端另外備好瀏覽器可定位的 MP3。逐字稿是一段一段保存，這是段落級時間。金標切段與上傳後自動切段是兩件獨立驗證。")


def retrieval(deck):
    page = slide(deck, "04  /  WHAT　檢索與排名", "三種方法的設計")
    title(page, "BM25 找術語，向量找相近用詞，RRF 合併兩份排名", size=28.5)
    paragraph(page, "輸入是同一個自然語言問題。三種方法共用同一批已發布的逐字稿片段。",
              LEFT, 1.77, 11.87, .48, 16.7, MUTED)
    line(page, LEFT, 2.55, RIGHT, 2.55, MAIN, 1.1)
    methods = (
        ("BM25", "關鍵字檢索",
         "OpenCC 繁簡正規化。中文切相鄰雙字，英文保留 dropout 等完整術語。",
         "依詞頻、逆文件頻率及段長計分。"),
        ("Embedding", "語意檢索",
         "spaCy 中文 300 維詞向量，對段落的有效詞做正規化與平均。",
         "用 cosine 相似度排序，最低分 0.50。"),
        ("RRF", "混合檢索",
         "各自跑完 BM25 和語意排名。候選在每個榜單上的名次越前，貢獻越大。",
         "將兩榜的 1／(60 ＋ rank) 相加。"),
    )
    for i, (name, explanation, inputs, output) in enumerate(methods):
        y = 2.70 + i * 1.09
        text(page, name, LEFT, y, 2.55, .45, 22, MAIN, font=SERIF, bold=True)
        label(page, explanation, LEFT, y + .49, 2.65, ink=ACCENT)
        text(page, inputs, 3.53, y + .02, 4.47, .70, 15, INK)
        text(page, output, 8.47, y + .02, 4.07, .76, 15, INK)
        line(page, LEFT, y + .90, RIGHT, y + .90, FAINT)
    text(page, "算分示例", LEFT, 6.26, 2.57, .35, 14, MAIN, bold=True)
    text(page, "某段在兩個榜單分別為第 1 和第 4，融合分數為 1／61 ＋ 1／64 ≈ 0.0320。",
         3.53, 6.26, 9.02, .45, 13.7, MUTED)
    notes(page, "0:45  說明三條搜尋路徑",
          "BM25 保留中文相鄰雙字和完整英文字。詞頻加上逆文件頻率會浮出專有名詞，段長正規化的參數是 k1=1.2、b=0.75。語意路徑使用既有中文詞向量，先正規化各 token，平均為段落向量再做 L2 正規化，用餘弦比較。RRF 用名次融合兩個榜單，免去把 BM25 和 cosine 的原始異質分數直接相加。")


def citations(deck, lecture, clip):
    page = slide(deck, "04  /  WHAT　引用回放與選配 RAG", "API 回傳與播放")
    title(page, "段落 ID 對應資料庫時間，播放器用原值跳播", size=31)
    label(page, "POST /api/search 回傳的部分欄位", LEFT, 2.12, 6.67, ACCENT)
    line(page, LEFT, 2.50, 6.75, 2.50, MAIN)
    records = (
        ("id", f"{lecture['id']}:0004"),
        ("lecture_id", lecture["id"]),
        ("start_ms", f"{clip['start_ms']:,}"),
        ("end_ms", f"{clip['end_ms']:,}"),
        ("text", "逐字稿引用原文"),
    )
    for i, (key, value) in enumerate(records):
        y = 2.69 + i * .59
        text(page, key, LEFT, y, 1.81, .37, 14.5, MAIN, bold=True)
        text(page, value, 2.66, y, 4.03, .37, 14.5, INK)
        line(page, LEFT, y + .42, 6.75, y + .42, FAINT)
    text(page, "這是第 4 頁 Dropout 問題的示範結果。", LEFT, 5.92, 6.03, .47, 13, MUTED)

    line(page, 7.23, 2.12, 7.23, 6.24)
    label(page, "回放處理", 7.66, 2.14, 4.8)
    paragraph(page, "以 lecture_id 找音檔，等待 metadata，設定播放器目前時間。",
              7.66, 2.53, 4.80, .67, 15)
    text(page, "audio.currentTime = 31.653", 7.66, 3.23, 4.90, .41, 16.5, ACCENT, bold=True)
    paragraph(page, "經 HTTP Range 分段取得 MP3。", 7.66, 3.74, 4.80, .43, 14.7)
    line(page, 7.66, 4.31, RIGHT, 4.31)
    label(page, "選配 RAG 回答", 7.66, 4.47, 4.8)
    paragraph(page, "將候選段落的 ID 與文字送給本機 Ollama。後端驗證回傳的引用 ID，時間仍從段落取出。每週新錄音可納入索引。",
              7.66, 4.90, 4.81, 1.15, 15)
    text(page, "上面兩條流程共用原文片段。Ollama 生成品質有待實測。",
         LEFT, 6.58, 11.89, .34, 13.4, MUTED)
    notes(page, "0:40  說明檢索、生成與證據",
          "逐字稿原文、講次和時間是搜尋 API 的第一手結果。前端用資料庫的 start_ms 除以 1000，找到 MP3 可播放的時間，HTTP Range 支援部分讀取。若開啟 RAG，Retrieval-Augmented Generation 表示先檢索，再把候選片段當作本機 LLM 的上下文。因課程每週有新資料，用更新索引即可納入。後端可靠地檢查 ID 是否為候選，回答內容是否得到原文支持仍應人工檢查。")


def experiment(deck, result):
    page = slide(deck, "05  /  WHEN　實驗設計", "先標註，再量測")
    title(page, "三種方法使用同一份逐字稿，對照人工標註評分", size=30)
    question_count = result["answerable_count"] + result["absent_count"]
    text(page, str(question_count), LEFT - .03, 2.08, 1.76, 1.14, 72, ACCENT, bold=True)
    text(page, "個預先標註的問題", 2.50, 2.58, 3.42, .45, 18, MAIN, bold=True)
    line(page, LEFT, 3.48, 5.93, 3.48, MAIN)
    for i, (n, value) in enumerate((("09", "直接問術語"), ("09", "用自己的說法問"), ("04", "錄音未涵蓋"))):
        y = 3.64 + .69 * i
        text(page, n, LEFT, y, .62, .39, 17, MAIN, bold=True)
        text(page, value, 1.52, y, 4.41, .38, 16, INK)
        line(page, LEFT, y + .46, 5.93, y + .46, FAINT)
    text(page, "3 份自編合成錄音，18 個段落。", LEFT, 5.99, 5.22, .41, 14, MUTED)
    line(page, 6.43, 2.22, 6.43, 6.43)
    label(page, "目標片段與三個指標", 6.88, 2.28, 5.64, ACCENT)
    paragraph(page, "先為每道有答案的題標註一個錄音段落，固定資料和題目，再分別跑 BM25、語意與混合。",
              6.88, 2.68, 5.57, 1.05, 16)
    for i, (head, value) in enumerate((
        ("Hit@1", "第一個結果就是標註的段落。"),
        ("Hit@3", "前 3 個結果內至少有一個命中。"),
        ("無答案留空", "錄音未涵蓋時，回傳零候選。"),
    )):
        y = 3.94 + i * .68
        text(page, head, 6.88, y, 1.86, .41, 14.5, MAIN, bold=True)
        text(page, value, 8.76, y, 3.76, .45, 13.5, INK)
        line(page, 6.88, y + .48, RIGHT, y + .48, FAINT)
    text(page, "這一輪用參考逐字稿控制 ASR 變因。以找原音的任務計時與真人比較，須另外驗證。",
         LEFT, 6.61, 11.89, .34, 13.3, MUTED)
    notes(page, "0:40  對照組與公平條件",
          "使用三份自編合成音檔與參考逐字稿，固定 18 個片段和 22 個問題。因為三種搜尋使用相同逐字稿和切段，差異可歸在排序方法。另測沒講過的題，避免只評估事先有答案的例子。真人對照使用來自同一課程的題組，需記錄到原音的秒數、成功率與願不願意用。")


def measured_results(deck, result):
    page = slide(deck, "05  /  WHEN　實測結果", "合成樣本檢索比較")
    title(page, "BM25 更常把正確段落排第一，混合檢索前三覆蓋較廣", size=28.5)
    paragraph(page, "18 題有標註答案，另有 4 題錄音未涵蓋。橫條表示有答案題的命中數。",
              LEFT, 1.78, 11.8, .47, 16, MUTED)
    x0, plot_w = 2.92, 4.29
    bar(page, LEFT, 2.50, .30, .08, MAIN)
    label(page, "Hit@1", 1.13, 2.38, 1.1)
    bar(page, 2.11, 2.50, .30, .08, ACCENT)
    label(page, "Hit@3", 2.52, 2.38, 1.1, ACCENT)
    label(page, "口語改寫首位", 8.71, 2.38, 1.82)
    label(page, "無答案留空", 10.91, 2.38, 1.70)
    line(page, LEFT, 2.84, RIGHT, 2.84, MAIN)
    denominator = result["answerable_count"]
    for marker in (0, 6, 12, 18):
        x = x0 + plot_w * marker / denominator
        line(page, x, 3.08, x, 5.8, FAINT)
        text(page, str(marker), x - .18, 5.86, .36, .25, 9.5, MUTED, align=PP_ALIGN.CENTER)
    for i, (key, name) in enumerate((("keyword", "BM25"), ("semantic", "語意向量"), ("hybrid", "RRF 混合"))):
        measurements = result["modes"][key]
        y = 3.12 + i * .92
        text(page, name, LEFT, y + .15, 2.14, .40, 17, MAIN, bold=True)
        for j, (metric, ink) in enumerate((("hit_at_1", MAIN), ("hit_at_3", ACCENT))):
            score = measurements[metric]
            length = plot_w * score / denominator
            yy = y + .12 + j * .29
            bar(page, x0, yy, length, .10, ink)
            text(page, str(score), x0 + length + .10, yy - .081, .60, .31, 11, ink, bold=True)
        text(page, f"{measurements['paraphrase_hit_at_1']}／9", 8.74, y + .15, 1.75, .42, 16.2, INK)
        text(page, f"{measurements['miss_on_absent']}／4", 10.93, y + .15, 1.59, .42, 16.2, INK)
    line(page, LEFT, 6.22, RIGHT, 6.22, MAIN)
    text(page, "採用 BM25 為預設。找不到標註段落時可切混合補查，並留意無答案題的誤召回。",
         LEFT, 6.44, 11.88, .45, 14.4, MAIN, bold=True)
    notes(page, "0:45  讀圖與產品決策",
          "深綠條是第一名、磚紅條是前三名。BM25 首位 16／18，混合首位 14／18。混合把前三覆蓋從 16／18 提到 17／18，4 道無答案題有 1 題正確留空。由於學生往往先點一筆，我把 BM25 設為預設，混合提供補查。結果適用於這批合成樣本。逐題記錄在 evaluation/results.json。")


def failure(deck):
    page = slide(deck, "05  /  WHEN　失敗分析", "排名、無答案與語音誤辨")
    title(page, "混合排序把章節預告排在真正的講解前面", size=30)
    text(page, "提問　「老師怎麼解釋模型只記得考古題？」", LEFT, 1.77, 11.81, .47, 17, MAIN, bold=True)
    line(page, LEFT, 2.46, RIGHT, 2.46, MAIN)
    label(page, "混合檢索排名", LEFT, 2.63, 2.40)
    label(page, "定位", 3.45, 2.63, 2.35)
    label(page, "逐字稿內容與判定", 6.51, 2.63, 6.03)
    comparison = (
        ("第 1 名", "第 06 週  00:00", "列出章節，提到「過度擬合」。這段只是預告。", INK),
        ("第 3 名", "第 06 週  00:09", "「把去年考卷整份背下來」是目標解釋。", ACCENT),
    )
    for index, (rank, where, snippet, ink) in enumerate(comparison):
        y = 3.06 + index * .69
        text(page, rank, LEFT, y, 2.61, .45, 17, ink, bold=True)
        text(page, where, 3.45, y + .025, 2.86, .43, 15, ink)
        text(page, snippet, 6.51, y + .025, 6.09, .47, 15, ink)
        line(page, LEFT, y + .49, RIGHT, y + .49, FAINT)
    label(page, "同次實測的另外兩種錯誤", LEFT, 4.65, 7.2)
    paragraph(page, "錄音未涵蓋 Transformer 多頭注意力，語意和混合仍傳回 dropout 片段。\nWhisper 曾把 dropout 辨識成 DrawQuant，影響術語搜尋。",
              LEFT, 5.05, 11.8, .79, 15.3)
    text(page, "下一個可驗證的改進是用相鄰上下文重排，再測首位命中和拒答。",
         LEFT, 6.38, 11.87, .40, 14.5, MUTED)
    notes(page, "0:45  展示實際失敗",
          "這題 BM25 的前三筆沒抓到目標。混合有把它找回，但第一筆只是章節預告。播 00:00 和 00:09 可讓大家直接聽出差別。沒有講過的問題也會因關鍵字重疊或向量相近而出現候選。另一個真實錯誤是 ASR 把 dropout 看成 DrawQuant。後續可用鄰近片段重排，搭配保留題集評估真正的講解能否提到第一名。")


def deployment(deck):
    page = slide(deck, "06  /  落地條件　成本、隱私與人工確認", "可用範圍及真人試用")
    title(page, "開放給同學前，先確認錄音授權、容量和人工審核", size=29.5)
    line(page, LEFT, 2.15, RIGHT, 2.15, MAIN)
    label(page, "成本  /  單機 CPU 實測", LEFT, 2.39, 4.53, ACCENT)
    text(page, "約 34 秒", LEFT - .02, 2.88, 4.49, .85, 47, MAIN, font=SERIF, bold=True)
    paragraph(page, "用 Whisper small INT8、2 個 CPU 執行緒，處理 61.2 秒合成錄音。包含轉檔、轉錄及索引。",
              LEFT, 3.86, 4.56, 1.02, 15.5)
    text(page, "約 21.6 MB／小時", LEFT, 5.16, 4.82, .56, 22, MAIN, bold=True)
    paragraph(page, "48 kbps 播放副本，原檔與暫存另計。", LEFT, 5.76, 4.82, .68, 14.3, MUTED)

    line(page, 5.93, 2.15, 5.93, 6.19, RULE)
    practical = (
        ("授權及隱私", "先確認講者同意、遮蔽可識別個資。開放給多位同學前，補課程存取權限、保存期限和撤回方式。"),
        ("人工決策", "由管理員抽聽重要術語、確認分享範圍，再發布。下架也要確認。"),
        ("真人試用", "以有授權的小段錄音跑同題比較，記錄是否找到原音、耗時，以及同學再次使用的意願。"),
    )
    for index, (head, body) in enumerate(practical):
        y = 2.41 + index * 1.21
        text(page, head, 6.38, y, 2.38, .38, 16, MAIN, bold=True)
        text(page, body, 6.38, y + .42, 6.15, .68, 14.9, INK)
        if index < 2:
            line(page, 6.38, y + 1.04, RIGHT, y + 1.04, FAINT)
    text(page, "目前已驗證合成樣本的功能與排序。真人使用與現成工具的操作比較是下一步。",
         LEFT, 6.55, 11.88, .36, 13.5, MUTED)
    notes(page, "1:10  落地條件與收尾",
          "用一段 61.2 秒的自編合成音檔，在 2 執行緒 CPU 環境完成轉檔、Whisper 轉錄和向量索引約需 34 秒。另一輪約 37 秒，長錄音和真實教室收音要另外量。播放副本是 48 kbps，換算一小時約 21.6 MB，不含原始檔和處理暫存。"
          "分享前確認錄音使用同意和個資處理，管理員人工校對及發布。真人試用以至少一位真正回聽課堂的同學為例，保留對照時間、成功或失敗及下一次是否願意用。最後回到開場的情境，學生可以用一句問題到原音核對。")


def pilot_appendix(deck):
    page = slide(deck, "附錄 A  /  使用者試用", "真人比較程序")
    title(page, "讓一位有回聽習慣的同學測出真正的查找成本", size=30)
    text(page, "開始前", LEFT, 2.22, 2.05, .45, 17, MAIN, bold=True)
    text(page, "詢問他最近要找的講解、回聽頻率和原做法。準備已授權的音檔，先標註可接受的時間。",
         2.96, 2.24, 9.63, .62, 15.5, INK)
    line(page, LEFT, 3.04, RIGHT, 3.04, MAIN)
    text(page, "執行中", LEFT, 3.24, 2.05, .45, 17, MAIN, bold=True)
    text(page, "用難度相近的題組，交錯安排人工、GPT／Claude、地端 Codex 和平台的試用順序。",
         2.96, 3.24, 9.63, .61, 15.5, INK)
    line(page, LEFT, 4.08, RIGHT, 4.08, RULE)
    text(page, "完成後", LEFT, 4.28, 2.05, .45, 17, MAIN, bold=True)
    text(page, "每題記第一次定位、成功或失敗、聽到原音的秒數與操作步驟。再問他是否願意繼續用以及原因。",
         2.96, 4.28, 9.63, .73, 15.5, INK)
    line(page, LEFT, 5.24, RIGHT, 5.24, RULE)
    label(page, "紀錄欄位", LEFT, 5.52, 2.16, ACCENT)
    text(page, "工具／題號　 ·　 檔名／時間　 ·　 是否命中　 ·　 查找秒數　 ·　 願意使用的理由",
         LEFT, 5.97, 11.88, .49, 14.5, MUTED)
    notes(page, "備用  /  試用補證",
          "這張可用於上台前試跑。對同一個人做相似難度的平行題，交錯工具順序，降低學習效應。真正的調查結果用匿名代號補到需求和結果頁，同時說明自己的樣本數。外部模型僅使用經過允許可傳送的資料。課程要求來自老師《期末專題報告說明》的「投影片照這六個問題排」及評分講者備註。")


def technical_appendix(deck):
    page = slide(deck, "附錄 B  /  技術問答", "可編輯資料、API 與一致性")
    title(page, "四張資料表如何支援草稿、版本校訂及原音重播", size=30)
    line(page, LEFT, 2.03, 6.19, 2.03, MAIN)
    label(page, "SQLite 資料模型", LEFT, 2.18, 5.38, ACCENT)
    for i, (entity, description) in enumerate((
        ("courses", "課程名稱和 course_id"),
        ("lectures", "講次、音檔、status、published"),
        ("segments", "原稿、校稿文、向量與起訖毫秒"),
        ("edits", "版本、異動前後的逐字稿文字"),
    )):
        y = 2.66 + .63 * i
        text(page, entity, LEFT, y, 1.58, .38, 15, MAIN, bold=True)
        text(page, description, 2.35, y, 3.83, .42, 13.6, INK)
        line(page, LEFT, y + .42, 6.19, y + .42, FAINT)
    paragraph(page, "轉錄任務依序進入 queued → processing → ready。\n失敗為 failed，可由管理員重試。ready 音檔發布後才公開。",
              LEFT, 5.43, 5.46, .85, 13.5, MUTED)

    line(page, 6.70, 2.03, 6.70, 6.25)
    label(page, "HTTP 契約", 7.12, 2.18, 5.45, ACCENT)
    for i, (route, response) in enumerate((
        ("POST /api/admin/lectures", "202 收件，回傳錄音 ID。"),
        ("PATCH /api/admin/segments/{id}", "校訂帶 revision，版本衝突回 409。"),
        ("GET /api/lectures/{id}/audio", "已發布錄音支援 Range 206，下架回 404。"),
    )):
        y = 2.62 + 1.08 * i
        text(page, route, 7.12, y, 5.47, .35, 14.6, MAIN, bold=True)
        paragraph(page, response, 7.12, y + .42, 5.43, .52, 14)
        line(page, 7.12, y + .88, RIGHT, y + .88, FAINT)
    text(page, "校訂同一交易內更新 text、embedding、revision 和 edits，舊版無法覆寫新版。",
         LEFT, 6.54, 11.88, .37, 13.6, MUTED)
    notes(page, "備用  /  2 分鐘問答",
          "如果被問為何使用 SQLite，單機課堂與錄音量小，同一交易可以讓校訂內容、向量和歷史一致。若問可不可以讓模型自己算時間，引用 ID 可檢查，時間屬於音訊資料，直接查同一段的起訖即可。若問怎麼知道學生更省時，用已標註的原音任務交錯測試，量完成秒數，保留錯例。")


def build(output):
    result = json.loads((ROOT / "evaluation/results.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "demo/lectures.json").read_text(encoding="utf-8"))
    lecture = next(item for item in manifest["lectures"] if item["id"] == "demo-regularization")
    clip = next(item for item in lecture["segments"] if item["key"] == "dropout")
    deck = Presentation()
    deck.slide_width = Inches(WIDTH)
    deck.slide_height = Inches(HEIGHT)
    deck.core_properties.title = "回聲課堂｜從自然語言問題找到老師講解的原音位置"
    deck.core_properties.subject = "神經網路與應用 期末專題"
    deck.core_properties.keywords = "Whisper, ASR, BM25, RRF, RAG, timestamp, SQLite"
    cover(deck, lecture, clip)
    audience(deck)
    alternatives(deck)
    student_demo(deck, clip)
    admin_demo(deck)
    architecture(deck)
    transcription(deck)
    retrieval(deck)
    citations(deck, lecture, clip)
    experiment(deck, result)
    measured_results(deck, result)
    failure(deck)
    deployment(deck)
    pilot_appendix(deck)
    technical_appendix(deck)
    deck.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/期末專題報告-回聲課堂.pptx")
    build(parser.parse_args().output)
