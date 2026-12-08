"""Сборка Word-версий документации: docs/*.md -> docs/word/*.docx.

Запуск: python3 docs/build_docx.py [имя.md ...]
Нужны pandoc (>= 2.11) и python-docx. Чертежи берутся из drawings/png/
(их рендерит node drawings/svg_to_png.js из drawings/*.svg).

Markdown остаётся исходником: правки вносятся в .md, затем документы
пересобираются. Оформление задаётся здесь же, в make_reference() и postprocess():
шрифты и стили, таблицы с рамками и подобранной шириной колонок,
альбомные страницы для чертежей и широких таблиц, колонтитулы с номерами страниц.
"""
import copy
import io
import os
import pathlib
import re
import subprocess
import sys
import tempfile

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt, RGBColor

DOCS = pathlib.Path(__file__).resolve().parent
OUT = DOCS / "word"
PROJECT = "Автономный курятник для несушек, 100 → 400 голов. Эскизная документация"
DATE = "08.12.2026"

FONT = "Arial"
MONO = "Consolas"
ACCENT = RGBColor(0x1F, 0x3A, 0x5F)
GREY = RGBColor(0x59, 0x59, 0x59)
HEADER_FILL = "DCE6F0"
BORDER = "8C8C8C"

# A4, поля в сантиметрах
PAGE_W, PAGE_H = Cm(21.0), Cm(29.7)
MARGIN_L, MARGIN_R, MARGIN_T, MARGIN_B = Cm(2.0), Cm(1.5), Cm(1.8), Cm(1.8)

WIDE_TABLE_COLS = 7               # таблицы с таким числом колонок и больше — на альбомный лист
LANDSCAPE_DOCS = {"05_"}          # документы целиком в альбомной ориентации (префикс имени)

ENV = dict(os.environ, LC_ALL="C.UTF-8", LANG="C.UTF-8")


# ---------------------------------------------------------------- шаблон стилей
def _set_font(style, name=FONT, size=None, bold=None, italic=None, color=None):
    f = style.font
    f.name = name
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(a), name)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rfonts.get(qn(a)) is not None:
            del rfonts.attrib[qn(a)]
    if size is not None:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic
    if color is not None:
        f.color.rgb = color


def _spacing(style, before=0, after=6, line=1.12, keep_next=None):
    pf = style.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    if keep_next is not None:
        pf.keep_with_next = keep_next


def _style(doc, name, kind=WD_STYLE_TYPE.PARAGRAPH):
    try:
        return doc.styles[name]
    except KeyError:
        return doc.styles.add_style(name, kind)


def _field(paragraph, instr):
    """Вставляет поле Word (PAGE, NUMPAGES) в абзац."""
    run = paragraph.add_run()
    for tag, attr in (("w:fldChar", "begin"), ("w:instrText", None), ("w:fldChar", "separate")):
        el = OxmlElement(tag)
        if attr:
            el.set(qn("w:fldCharType"), attr)
        else:
            el.set(qn("xml:space"), "preserve")
            el.text = f" {instr} "
        run._r.append(el)
    t = OxmlElement("w:t")
    t.text = "1"
    run._r.append(t)
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(end)
    return run


def _bottom_border(paragraph, color=BORDER, sz=4, top=False):
    ppr = paragraph._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    el = OxmlElement("w:top" if top else "w:bottom")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), "4")
    el.set(qn("w:color"), color)
    bdr.append(el)
    ps = ppr.find(qn("w:pStyle"))  # по схеме pBdr идёт сразу после pStyle/keepNext/keepLines, до spacing и jc
    anchor = ps
    for tag in ("w:keepNext", "w:keepLines", "w:pageBreakBefore", "w:framePr", "w:widowControl", "w:numPr"):
        el2 = ppr.find(qn(tag))
        if el2 is not None:
            anchor = el2
    if anchor is not None:
        anchor.addnext(bdr)
    else:
        ppr.insert(0, bdr)


def make_reference(path):
    """Берёт стандартный reference.docx pandoc и задаёт оформление пакета."""
    data = subprocess.run(["pandoc", "--print-default-data-file", "reference.docx"],
                          capture_output=True, check=True, env=ENV).stdout
    doc = Document(io.BytesIO(data))

    # язык и шрифт по умолчанию
    rpr_default = doc.styles.element.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
    lang = rpr_default.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr_default.append(lang)
    for a in ("w:val", "w:eastAsia", "w:bidi"):
        lang.set(qn(a), "ru-RU")

    by_name = {s.name.lower(): s for s in doc.styles}

    class _Styles:  # доступ к стилям без учёта регистра имени («heading 1» в шаблоне pandoc)
        def __getitem__(self, name):
            return by_name[name.lower()]
    st = _Styles()
    for name in ("Normal", "Body Text", "First Paragraph", "Compact", "Block Text"):
        _set_font(st[name], size=10.5)
    _spacing(st["Normal"], 0, 0, 1.12)
    _spacing(st["Body Text"], 0, 6, 1.12)
    _spacing(st["First Paragraph"], 0, 6, 1.12)
    _spacing(st["Compact"], 0, 2, 1.1)
    for name in ("Body Text", "First Paragraph"):
        st[name].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        st[name].paragraph_format.widow_control = True

    heads = {"Heading 1": (17, 0, 10), "Heading 2": (13, 14, 6), "Heading 3": (11.5, 10, 4), "Heading 4": (10.5, 8, 4)}
    for name, (size, before, after) in heads.items():
        s = st[name]
        _set_font(s, size=size, bold=True, italic=False, color=ACCENT)
        _spacing(s, before, after, 1.0, keep_next=True)
        s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    _set_font(st["Title"], size=20, bold=True, color=ACCENT)

    _set_font(st["Image Caption"], size=9, italic=True, color=GREY)
    st["Image Caption"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _spacing(st["Image Caption"], 4, 6, 1.0)
    for name in ("Figure", "Captioned Figure"):
        st[name].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _spacing(st[name], 0, 0, 1.0, keep_next=True)
    _set_font(st["Verbatim Char"], name=MONO, size=9.5, color=RGBColor(0x2B, 0x2B, 0x2B))
    _set_font(st["Hyperlink"], size=None, color=ACCENT)

    # стиль текста в ячейках таблиц
    cell = _style(doc, "Table Text")
    cell.base_style = st["Normal"]
    _set_font(cell, size=8.5)
    _spacing(cell, 0, 0, 1.0)
    head = _style(doc, "Table Head")
    head.base_style = cell
    _set_font(head, size=8.5, bold=True)
    head.paragraph_format.keep_with_next = True

    # колонтитулы и поля
    sec = doc.sections[0]
    sec.page_width, sec.page_height = PAGE_W, PAGE_H
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.left_margin, sec.right_margin = MARGIN_L, MARGIN_R
    sec.top_margin, sec.bottom_margin = MARGIN_T, MARGIN_B
    sec.header_distance = sec.footer_distance = Cm(0.9)

    hp = sec.header.paragraphs[0] if sec.header.paragraphs else sec.header.add_paragraph()
    hp.text = ""
    r = hp.add_run(PROJECT)
    r.font.size, r.font.color.rgb, r.font.name = Pt(8), GREY, FONT
    hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    _bottom_border(hp)

    fp = sec.footer.paragraphs[0] if sec.footer.paragraphs else sec.footer.add_paragraph()
    fp.text = ""
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for part in ("Стр. ", "PAGE", " из ", "NUMPAGES"):
        run = _field(fp, part) if part.isupper() else fp.add_run(part)
        run.font.size, run.font.color.rgb, run.font.name = Pt(8), GREY, FONT
    doc.save(path)


# ---------------------------------------------------------------- постобработка
def _tbl_cols(tbl):
    return len(tbl.findall(qn("w:tblGrid") + "/" + qn("w:gridCol")))


def _text(el):
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def _column_widths(rows, total):
    """Ширины колонок по содержимому: средняя длина текста с учётом самого длинного слова."""
    ncol = max(len(r) for r in rows)
    weights, minw = [], []
    for c in range(ncol):
        texts = [r[c] for r in rows if c < len(r)]
        avg = sum(len(t) for t in texts) / max(len(texts), 1)
        longest_word = max((len(w) for t in texts for w in t.split()), default=1)
        weights.append(max(avg, 0.9 * longest_word, 3.0) ** 0.85)
        minw.append(min(longest_word, 12) * 108 + 150)  # ~5,4 pt на символ (жирный шрифт 8,5 pt) + поля ячейки, в twips
    if sum(minw) > 0.8 * total:  # минимумы не должны съедать всю ширину
        k = 0.8 * total / sum(minw)
        minw = [m * k for m in minw]
    fixed = {}  # колонки, поднятые до минимальной ширины
    while True:
        free = [c for c in range(ncol) if c not in fixed]
        rest = total - sum(fixed.values())
        width = {c: rest * weights[c] / sum(weights[k] for k in free) for c in free}
        short = [c for c in free if width[c] < minw[c]]
        if not short:
            break
        for c in short:
            fixed[c] = minw[c]
    width.update(fixed)
    width = [width[c] for c in range(ncol)]
    width = [int(w) for w in width]
    width[-1] += total - sum(width)
    return width


def _set_borders(tblpr):
    old = tblpr.find(qn("w:tblBorders"))
    if old is not None:
        tblpr.remove(old)
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), BORDER)
        b.append(e)
    tblpr.append(b)
    mar = OxmlElement("w:tblCellMar")
    for side, w in (("top", 30), ("left", 70), ("bottom", 30), ("right", 70)):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:w"), str(w))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tblpr.append(mar)


def _child(parent, tag, first=False):
    el = parent.find(qn(tag))
    if el is None:
        el = OxmlElement(tag)
        if first:
            parent.insert(0, el)
        else:
            parent.append(el)
    return el


def style_table(tbl, total):
    """Рамки, заливка шапки, повтор шапки на каждой странице, фиксированные ширины колонок."""
    tblpr = tbl.find(qn("w:tblPr"))
    for tag in ("w:tblW", "w:tblLayout", "w:tblBorders", "w:tblCellMar", "w:jc", "w:tblInd"):
        el = tblpr.find(qn(tag))
        if el is not None:
            tblpr.remove(el)
    tw = OxmlElement("w:tblW")
    tw.set(qn("w:w"), str(total))
    tw.set(qn("w:type"), "dxa")
    tblpr.append(tw)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)
    _set_borders(tblpr)
    # порядок дочерних элементов tblPr задан схемой
    order = ["w:tblStyle", "w:tblpPr", "w:tblOverlap", "w:bidiVisual", "w:tblStyleRowBandSize",
             "w:tblStyleColBandSize", "w:tblW", "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders",
             "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription"]
    def rank(e):
        tag = "w:" + e.tag.split("}")[1]
        return order.index(tag) if tag in order else len(order)
    kids = sorted(tblpr, key=rank)
    for k in kids:
        tblpr.remove(k)
        tblpr.append(k)

    rows = tbl.findall(qn("w:tr"))
    matrix = [[_text(tc) for tc in tr.findall(qn("w:tc"))] for tr in rows]
    widths = _column_widths(matrix, total)
    grid = tbl.find(qn("w:tblGrid"))
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(w))

    for ri, tr in enumerate(rows):
        trpr = _child(tr, "w:trPr", first=True)
        if trpr.find(qn("w:cantSplit")) is None:
            trpr.append(OxmlElement("w:cantSplit"))
        if ri == 0:
            if trpr.find(qn("w:tblHeader")) is None:
                trpr.append(OxmlElement("w:tblHeader"))
        for ci, tc in enumerate(tr.findall(qn("w:tc"))):
            tcpr = _child(tc, "w:tcPr", first=True)
            tcw = tcpr.find(qn("w:tcW"))
            if tcw is None:
                tcw = OxmlElement("w:tcW")
                tcpr.insert(0, tcw)
            tcw.set(qn("w:w"), str(widths[ci] if ci < len(widths) else widths[-1]))
            tcw.set(qn("w:type"), "dxa")
            if ri == 0:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:color"), "auto")
                shd.set(qn("w:fill"), HEADER_FILL)
                tcpr.append(shd)
                va = OxmlElement("w:vAlign")
                va.set(qn("w:val"), "center")
                tcpr.append(va)
            for p in tc.findall(qn("w:p")):
                ppr = _child(p, "w:pPr", first=True)
                ps = _child(ppr, "w:pStyle", first=True)
                ps.set(qn("w:val"), "TableHead" if ri == 0 else "TableText")
                jc = ppr.find(qn("w:jc"))
                if jc is not None and ri > 0 and jc.get(qn("w:val")) in ("both",):
                    ppr.remove(jc)


def _sect_pr(base, landscape):
    sp = copy.deepcopy(base)
    pgsz = sp.find(qn("w:pgSz"))
    pgmar = sp.find(qn("w:pgMar"))
    if pgmar is not None and pgmar.get(qn("w:gutter")) is None:
        pgmar.set(qn("w:gutter"), "0")
    w, h = int(PAGE_W / 635), int(PAGE_H / 635)  # EMU -> twips
    if landscape:
        pgsz.set(qn("w:w"), str(h))
        pgsz.set(qn("w:h"), str(w))
        pgsz.set(qn("w:orient"), "landscape")
    else:
        pgsz.set(qn("w:w"), str(w))
        pgsz.set(qn("w:h"), str(h))
        if pgsz.get(qn("w:orient")) is not None:
            del pgsz.attrib[qn("w:orient")]
    t = sp.find(qn("w:type"))
    if t is not None:
        sp.remove(t)
    return sp


def _is_heading(el):
    if el.tag != qn("w:p"):
        return False
    ps = el.find(qn("w:pPr") + "/" + qn("w:pStyle"))
    return ps is not None and ps.get(qn("w:val"), "").startswith("Heading")


def _is_figure(el):
    return el.tag == qn("w:p") and el.find(".//" + qn("w:drawing")) is not None


def _is_caption(el):
    ps = el.find(qn("w:pPr") + "/" + qn("w:pStyle")) if el.tag == qn("w:p") else None
    return ps is not None and ps.get(qn("w:val")) == "ImageCaption"


def add_captions(body):
    """Абзац с рисунком -> стиль «Captioned Figure» и подпись из alt-текста (pandoc 3.1 с gfm её не делает)."""
    for p in list(body.iter(qn("w:p"))):
        if not _is_figure(p):
            continue
        nxt = p.getnext()
        while nxt is not None and nxt.tag not in (qn("w:p"), qn("w:tbl")):
            nxt = nxt.getnext()
        if nxt is not None and _is_caption(nxt):
            continue
        doc_pr = p.find(".//" + qn("wp:docPr"))
        text = doc_pr.get("descr", "") if doc_pr is not None else ""
        ppr = _child(p, "w:pPr", first=True)
        _child(ppr, "w:pStyle", first=True).set(qn("w:val"), "CaptionedFigure")
        # из абзаца с рисунком оставляем только сам рисунок (pandoc кладёт его в обычный абзац)
        for r in p.findall(qn("w:r")):
            if r.find(".//" + qn("w:drawing")) is None and not _text(r).strip():
                p.remove(r)
        if not text:
            continue
        cap = OxmlElement("w:p")
        cppr = OxmlElement("w:pPr")
        cps = OxmlElement("w:pStyle")
        cps.set(qn("w:val"), "ImageCaption")
        cppr.append(cps)
        cap.append(cppr)
        r = OxmlElement("w:r")
        tx = OxmlElement("w:t")
        tx.set(qn("xml:space"), "preserve")
        tx.text = text
        r.append(tx)
        cap.append(r)
        p.addnext(cap)


def landscape_blocks(body, base_sect):
    """Выносит чертежи и широкие таблицы на альбомные листы (отдельные разделы документа)."""
    elems = [e for e in body if e.tag in (qn("w:p"), qn("w:tbl"))]  # закладки и sectPr не считаем
    marks = []
    for i, e in enumerate(elems):
        if _is_figure(e) or (e.tag == qn("w:tbl") and _tbl_cols(e) >= WIDE_TABLE_COLS):
            marks.append(i)
    if not marks:
        return
    # блоки: подряд идущие отмеченные элементы (+ подписи и заголовки перед ними)
    blocks = []
    for i in marks:
        start, end = i, i
        if _is_figure(elems[i]) and i + 1 < len(elems) and _is_caption(elems[i + 1]):
            end = i + 1
        # короткий вводный абзац сразу после заголовка переносим на лист вместе с таблицей
        if (elems[i].tag == qn("w:tbl") and start > 1 and elems[start - 1].tag == qn("w:p")
                and len(_text(elems[start - 1])) < 400 and _is_heading(elems[start - 2])):
            start -= 1
        while start > 0 and _is_heading(elems[start - 1]):
            start -= 1
        if blocks and start <= blocks[-1][1] + 1:
            blocks[-1][1] = end
        else:
            blocks.append([start, end])
    for start, end in blocks:
        # конец предыдущего (книжного) раздела — в абзаце перед блоком
        if start > 0:
            prev = elems[start - 1]
            if prev.tag != qn("w:p"):
                prev = OxmlElement("w:p")
                elems[start].addprevious(prev)
            ppr = _child(prev, "w:pPr", first=True)
            if ppr.find(qn("w:sectPr")) is None:
                ppr.append(_sect_pr(base_sect, landscape=False))
        # блок в конце документа: альбомным делаем последний раздел, без лишней пустой страницы
        if end == len(elems) - 1:
            final = body.find(qn("w:sectPr"))
            body.replace(final, _sect_pr(final, landscape=True))
            continue
        # конец альбомного раздела — в последнем абзаце блока
        last = elems[end]
        if last.tag != qn("w:p"):
            p = OxmlElement("w:p")
            ppr = OxmlElement("w:pPr")
            sp = OxmlElement("w:spacing")
            sp.set(qn("w:before"), "0")
            sp.set(qn("w:after"), "0")
            ppr.append(sp)
            p.append(ppr)
            last.addnext(p)
            last = p
        ppr = _child(last, "w:pPr", first=True)
        old = ppr.find(qn("w:sectPr"))
        if old is not None:
            ppr.remove(old)
        ppr.append(_sect_pr(base_sect, landscape=True))


def fit_images(body, max_w, max_h):
    """Масштабирует рисунки под ширину и высоту альбомного листа, сохраняя пропорции."""
    for ext_el in body.iter(qn("wp:extent")):
        cx, cy = int(ext_el.get("cx")), int(ext_el.get("cy"))
        k = min(max_w / cx, max_h / cy)
        nx, ny = int(cx * k), int(cy * k)
        ext_el.set("cx", str(nx))
        ext_el.set("cy", str(ny))
        inline = ext_el.getparent()
        for a in inline.iter(qn("a:ext")):
            a.set("cx", str(nx))
            a.set("cy", str(ny))


PPR_ORDER = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
             "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
             "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
             "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
             "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
             "sectPr", "pPrChange"]
STYLE_ORDER = ["name", "aliases", "basedOn", "next", "link", "autoRedefine", "hidden", "uiPriority",
               "semiHidden", "unhideWhenUsed", "qFormat", "locked", "personal", "personalCompose",
               "personalReply", "rsid", "pPr", "rPr", "tblPr", "trPr", "tcPr", "tblStylePr"]
SETTINGS_ORDER = """writeProtection view zoom removePersonalInformation removeDateAndTime
    doNotDisplayPageBoundaries displayBackgroundShape printPostScriptOverText printFractionalCharacterWidth
    printFormsData embedTrueTypeFonts embedSystemFonts saveSubsetFonts saveFormsData mirrorMargins
    alignBordersAndEdges bordersDoNotSurroundHeader bordersDoNotSurroundFooter gutterAtTop hideSpellingErrors
    hideGrammaticalErrors activeWritingStyle proofState formsDesign attachedTemplate linkStyles
    stylePaneFormatFilter stylePaneSortMethod documentType mailMerge revisionView trackRevisions
    doNotTrackMoves doNotTrackFormatting documentProtection autoFormatOverride styleLockTheme styleLockQFSet
    defaultTabStop autoHyphenation consecutiveHyphenLimit hyphenationZone doNotHyphenateCaps showEnvelope
    summaryLength clickAndTypeStyle defaultTableStyle evenAndOddHeaders bookFoldRevPrinting bookFoldPrinting
    bookFoldPrintingSheets drawingGridHorizontalSpacing drawingGridVerticalSpacing
    displayHorizontalDrawingGridEvery displayVerticalDrawingGridEvery doNotUseMarginsForDrawingGridOrigin
    drawingGridHorizontalOrigin drawingGridVerticalOrigin doNotShadeFormData noPunctuationKerning
    characterSpacingControl printTwoOnOne strictFirstAndLastChars noLineBreaksAfter noLineBreaksBefore
    savePreviewPicture doNotValidateAgainstSchema saveInvalidXml ignoreMixedContent alwaysShowPlaceholderText
    doNotDemarcateInvalidXml saveXmlDataOnly useXSLTWhenSaving saveThroughXslt showXMLTags
    alwaysMergeEmptyNamespace updateFields hdrShapeDefaults footnotePr endnotePr compat docVars rsids mathPr
    attachedSchema themeFontLang clrSchemeMapping doNotIncludeSubdocsInStats doNotAutoCompressPictures
    forceUpgrade captions readModeInkLockDown smartTagType schemaLibrary shapeDefaults doNotEmbedSmartTags
    decimalSymbol listSeparator""".split()
TCPR_ORDER = ["cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap", "tcMar",
              "textDirection", "tcFitText", "vAlign", "hideMark"]


def _reorder(el, order):
    def rank(e):
        name = e.tag.split("}")[-1] if isinstance(e.tag, str) else ""
        return order.index(name) if name in order else len(order)
    kids = sorted(el, key=rank)  # sorted устойчив: одинаковые теги сохраняют порядок
    for k in kids:
        el.remove(k)
        el.append(k)


def fix_schema_order(root):
    """Порядок дочерних элементов по схеме OOXML (pandoc 3.1 пишет numPr перед pStyle и т. п.)."""
    for ppr in root.iter(qn("w:pPr")):
        _reorder(ppr, PPR_ORDER)
    for st in root.iter(qn("w:style")):
        _reorder(st, STYLE_ORDER)
    for tcpr in root.iter(qn("w:tcPr")):
        _reorder(tcpr, TCPR_ORDER)
    for rpr in root.iter(qn("w:rPr")):
        rpr.text = None
        for k in rpr:
            k.tail = None


def postprocess(path, title, landscape_doc):
    doc = Document(path)
    body = doc.element.body
    base_sect = body.find(qn("w:sectPr"))

    portrait_text = int((PAGE_W - MARGIN_L - MARGIN_R) / 635)
    landscape_text = int((PAGE_H - MARGIN_L - MARGIN_R) / 635)

    for pgmar in body.iter(qn("w:pgMar")):
        if pgmar.get(qn("w:gutter")) is None:
            pgmar.set(qn("w:gutter"), "0")

    if landscape_doc:
        sec = doc.sections[-1]
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = PAGE_H, PAGE_W
        for tbl in body.iter(qn("w:tbl")):
            style_table(tbl, landscape_text)
    else:
        for tbl in body.iter(qn("w:tbl")):
            wide = _tbl_cols(tbl) >= WIDE_TABLE_COLS
            style_table(tbl, landscape_text if wide else portrait_text)
        add_captions(body)
        landscape_blocks(body, base_sect)

    # рисунки: на всю ширину альбомного листа, с запасом по высоте под подпись
    fit_images(body, Emu(PAGE_H - MARGIN_L - MARGIN_R), Emu(PAGE_W - MARGIN_T - MARGIN_B - Cm(2.6)))

    # воздух между таблицей и следующим абзацем
    for tbl in body.iter(qn("w:tbl")):
        nxt = tbl.getnext()
        if nxt is not None and nxt.tag == qn("w:p") and not _is_heading(nxt):
            ppr = _child(nxt, "w:pPr", first=True)
            sp = ppr.find(qn("w:spacing"))
            if sp is None:
                sp = OxmlElement("w:spacing")
                ps = ppr.find(qn("w:pStyle"))
                (ps.addnext(sp) if ps is not None else ppr.insert(0, sp))
            sp.set(qn("w:before"), "120")

    # первый заголовок — название документа, отделённое линией
    first = next((p for p in doc.paragraphs if p.style.name.startswith("Heading")), None)
    if first is not None:
        _bottom_border(first, color="1F3A5F", sz=8)

    fix_schema_order(body)
    fix_schema_order(doc.styles.element)
    for sec in doc.sections:
        for part in (sec.header, sec.footer):
            fix_schema_order(part._element)

    _reorder(doc.settings.element, SETTINGS_ORDER)
    try:
        numbering = doc.part.numbering_part.element
    except (KeyError, NotImplementedError):
        numbering = None
    if numbering is not None:  # nsid — ровно 8 шестнадцатеричных знаков
        for nsid in numbering.iter(qn("w:nsid")):
            nsid.set(qn("w:val"), nsid.get(qn("w:val")).zfill(8)[-8:].upper())

    cp = doc.core_properties
    cp.title = title
    cp.subject = PROJECT
    cp.author = ""
    cp.last_modified_by = ""
    cp.comments = ""
    cp.keywords = "курятник; несушки; эскизная документация"
    cp.language = "ru-RU"
    cp.revision = 1
    doc.save(path)


# ---------------------------------------------------------------- сборка
def build(md, reference):
    text = md.read_text(encoding="utf-8")
    m = re.search(r"^#\s+(.+)$", text, re.M)
    title = m.group(1).strip() if m else md.stem
    out = OUT / (md.stem + ".docx")
    res = subprocess.run(
        ["pandoc", "-f", "gfm+implicit_figures", "-t", "docx", "--reference-doc", str(reference),
         "--resource-path", str(DOCS), "-o", "-"],
        input=text.encode("utf-8"), capture_output=True, cwd=DOCS, env=ENV)
    if res.returncode != 0 or b"Could not fetch" in res.stderr:
        sys.exit(f"{md.name}: pandoc: {res.stderr.decode('utf-8', 'replace')}")
    out.write_bytes(res.stdout)
    postprocess(out, title, any(md.name.startswith(p) for p in LANDSCAPE_DOCS))
    return out


def main():
    OUT.mkdir(exist_ok=True)
    names = sys.argv[1:]
    mds = sorted(DOCS.glob("*.md")) if not names else [DOCS / n for n in names]
    with tempfile.TemporaryDirectory() as tmp:
        ref = pathlib.Path(tmp) / "reference.docx"
        make_reference(ref)
        for md in mds:
            print(f"{md.name} -> word/{build(md, ref).name}")


if __name__ == "__main__":
    main()
