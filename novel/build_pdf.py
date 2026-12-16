#!/usr/bin/env python3
"""Typeset *Ash and Clay* as a formatted, print-ready PDF.

Requires reportlab (``pip install reportlab``). Deterministic: two build passes,
the first to collect chapter start pages, the second to print the contents page
with real page numbers, running heads and a clickable PDF outline.

    python3 novel/build_pdf.py

Output: novel/ASH-AND-CLAY.pdf  (6 x 9 in trade-paperback trim)
"""

from __future__ import annotations

import html
import re
from pathlib import Path

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
    from reportlab.lib.pagesizes import inch
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        BaseDocTemplate, Frame, HRFlowable, PageBreak, PageTemplate, Paragraph,
        Spacer, Table, TableStyle, Flowable,
    )
    from reportlab.pdfbase import pdfmetrics
except ImportError as exc:  # pragma: no cover
    raise SystemExit("build_pdf.py needs reportlab: pip install reportlab") from exc

ROOT = Path(__file__).resolve().parent
CHAPTERS = sorted((ROOT / "chapters").glob("*.md"))
assert len(CHAPTERS) == 20, f"expected 20 chapters, found {len(CHAPTERS)}"

TITLES = [
    "The Emperor's Brick", "The Stamp in the Clay", "In the Curia",
    "A House of Ancestors", "The Hour of Lamps", "The School of Informers",
    "Across the River", "The Dinner of the New Man",
    "The Weight in the Swaddling Cloth", "The Sale of Papers",
    "Diva Marciana", "The River in the Night", "The Night of the Kilns",
    "The Wife's Terms", "All Debts Called In", "The Queen of Clay",
    "The Cognitio", "Three Beads", "What Is Owed", "What the Clay Remembers",
]
ORDINALS = [
    "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen", "Twenty",
]

# --------------------------------------------------------------------------- #
# Page geometry and type
# --------------------------------------------------------------------------- #

PAGE_W, PAGE_H = 6 * inch, 9 * inch          # 432 x 648 pt
LM = RM = 0.84 * inch                        # 60.5 pt
TM = 0.86 * inch                              # 62 pt
BM = 0.80 * inch                              # 57.6 pt
FW = PAGE_W - LM - RM                        # ~311 pt text measure

INK = colors.HexColor("#241f1a")
RULE = colors.HexColor("#b9a88d")
FAINT = colors.HexColor("#6d6051")
ACCENT = colors.HexColor("#6b3a20")

SERIF = "Times-Roman"
SERIF_IT = "Times-Italic"
SERIF_BD = "Times-Bold"
SERIF_BI = "Times-BoldItalic"
pdfmetrics.registerFontFamily(
    SERIF, normal=SERIF, bold=SERIF_BD, italic=SERIF_IT, boldItalic=SERIF_BI
)

BODY = ParagraphStyle(
    "body", fontName=SERIF, fontSize=10.35, leading=14.35, textColor=INK,
    alignment=TA_JUSTIFY, firstLineIndent=13, spaceAfter=0,
    allowWidows=0, allowOrphans=0, splitLongWords=1,
)
BODY_FIRST = ParagraphStyle(
    "bodyfirst", parent=BODY, firstLineIndent=0,
)
BODY_FM = ParagraphStyle(
    "bodyfm", parent=BODY, firstLineIndent=0, spaceAfter=7, fontSize=9.9,
    leading=13.6,
)
QUOTE = ParagraphStyle(
    "quote", fontName=SERIF_IT, fontSize=9.15, leading=12.6, textColor=INK,
    alignment=TA_LEFT, spaceAfter=5,
)
QUOTE_FM = ParagraphStyle(
    "quotefm", parent=QUOTE, fontSize=10.2, leading=14.4, spaceAfter=9,
)
CHAP_NUM = ParagraphStyle(
    "chapnum", fontName=SERIF_BD, fontSize=9.6, leading=14, textColor=FAINT,
    alignment=TA_CENTER, spaceBefore=26, spaceAfter=9,
)
CHAP_TITLE = ParagraphStyle(
    "chaptitle", fontName=SERIF_IT, fontSize=21, leading=25, textColor=INK,
    alignment=TA_CENTER, spaceAfter=22,
)
SECTION = ParagraphStyle(
    "section", fontName=SERIF_BD, fontSize=10.5, leading=14, textColor=ACCENT,
    alignment=TA_LEFT, spaceBefore=17, spaceAfter=9,
)
ORNAMENT = ParagraphStyle(
    "ornament", fontName=SERIF, fontSize=10, leading=16, textColor=FAINT,
    alignment=TA_CENTER, spaceBefore=10, spaceAfter=16,
)
TOC_TITLE = ParagraphStyle(
    "toctitle", fontName=SERIF, fontSize=10.2, leading=16.4, textColor=INK,
)
TOC_NUM = ParagraphStyle(
    "tocnum", fontName=SERIF, fontSize=10.2, leading=16.4, textColor=FAINT,
    alignment=2,  # right
)
COLOPHON = ParagraphStyle(
    "colophon", fontName=SERIF_IT, fontSize=8.9, leading=12.4,
    textColor=FAINT, alignment=TA_LEFT, spaceBefore=6,
)


# --------------------------------------------------------------------------- #
# Markdown -> blocks
# --------------------------------------------------------------------------- #

def inline(s: str) -> str:
    """Convert the small inline subset used in the manuscript to reportlab XML."""
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`([^`]+)`", r'<font face="Courier" size="8.6">\1</font>', s)
    s = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", s)
    s = re.sub(r"\[([^\]]+)\]\((#[^)]+)\)", r"\1", s)  # links: keep label only
    return s


def blocks(md: str) -> list[tuple[str, object]]:
    """Yield ('h1'|'h2'|'h3'|'p'|'quote'|'ol'|'rule', payload)."""
    lines = md.splitlines()
    out: list[tuple[str, object]] = []
    i, n = 0, len(lines)
    while i < n:
        t = lines[i].strip()
        if not t:
            i += 1
            continue
        if t == "---":
            out.append(("rule", None))
            i += 1
            continue
        if t.startswith(">"):
            groups: list[list[str]] = [[]]
            while i < n and lines[i].strip().startswith(">"):
                q = lines[i].strip()[1:]
                if q.startswith(" "):
                    q = q[1:]
                if q.strip():
                    groups[-1].append(q.strip())
                elif groups[-1]:
                    groups.append([])
                i += 1
            out.append(("quote", [" ".join(g) for g in groups if g]))
            continue
        if re.match(r"^\d+\.\s", t):
            items = []
            while i < n and re.match(r"^\d+\.\s", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            out.append(("ol", items))
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", t)
        if m:
            out.append((f"h{len(m.group(1))}", m.group(2)))
            i += 1
            continue
        buf = [t]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (not nxt or nxt == "---" or nxt.startswith(">")
                    or re.match(r"^#{1,3}\s", nxt)
                    or re.match(r"^\d+\.\s", nxt)):
                break
            buf.append(nxt)
            i += 1
        out.append(("p", " ".join(buf)))
    return out


# --------------------------------------------------------------------------- #
# Custom flowables
# --------------------------------------------------------------------------- #

def draw_spaced(c, x, y, text, font, size, tracking, align="center"):
    """Letterspaced text (reportlab 5.x has no Canvas.setCharSpace)."""
    c.setFont(font, size)
    widths = [pdfmetrics.stringWidth(ch, font, size) for ch in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    if align == "center":
        x -= total / 2
    elif align == "right":
        x -= total
    for ch, w in zip(text, widths):
        c.drawString(x, y, ch)
        x += w + tracking


class TitlePage(Flowable):
    """A deliberately spare title page drawn directly on the canvas."""

    def __init__(self):
        super().__init__()
        self.width = FW
        self.height = PAGE_H - TM - BM

    def draw(self):
        c = self.canv
        y = self.height - 96
        c.setStrokeColor(RULE)
        c.setLineWidth(0.6)
        c.line(LM + 62, y, PAGE_W - RM - 62, y)
        y -= 68
        c.setFillColor(INK)
        draw_spaced(c, PAGE_W / 2, y, "ASH AND CLAY", SERIF_BD, 31, 3.2)
        y -= 34
        draw_spaced(c, PAGE_W / 2, y, "A NOVEL OF ROME", SERIF, 11.5, 2.1)
        y -= 25
        c.setFont(SERIF_IT, 11.5)
        c.drawCentredString(PAGE_W / 2, y, "AD 112")
        y -= 42
        c.setStrokeColor(RULE)
        c.line(LM + 128, y, PAGE_W - RM - 128, y)
        y -= 40
        c.setFillColor(FAINT)
        draw_spaced(c, PAGE_W / 2, y, "TWENTY CHAPTERS", SERIF, 9.6, 1.4)
        c.setFont(SERIF_IT, 10)
        c.drawCentredString(PAGE_W / 2, 74, "Arena.ai")


class ChapterMarker(Paragraph):
    """A paragraph that the doc template notices to build the outline / contents."""

    def __init__(self, text, style, index, title):
        super().__init__(text, style)
        self._book = (index, title)


def epigraph(paras: list[str], front: bool = False) -> Table:
    style = QUOTE_FM if front else QUOTE
    cell = [Paragraph(inline(p), style) for p in paras]
    t = Table([[cell]], colWidths=[FW - 24], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("LINEBEFORE", (0, 0), (0, 0), 0.7, RULE),
        ("LEFTPADDING", (0, 0), (0, 0), 14),
        ("RIGHTPADDING", (0, 0), (0, 0), 8),
        ("TOPPADDING", (0, 0), (0, 0), 3),
        ("BOTTOMPADDING", (0, 0), (0, 0), 3),
        ("VALIGN", (0, 0), (0, 0), "TOP"),
    ]))
    return t


def short_rule(width="24%", before=6, after=12):
    return HRFlowable(
        width=width, thickness=0.5, color=RULE, hAlign="CENTER",
        spaceBefore=before, spaceAfter=after,
    )


def toc_table(pages: list[int | None]) -> Table:
    rows = []
    front_end = (pages[0] - 1) if pages and pages[0] else None
    for i, (title, page) in enumerate(zip(TITLES, pages), start=1):
        label = f'<a href="#ch{i}" color="#6b3a20">{i}.&nbsp; {html.escape(title)}</a>'
        rows.append([
            Paragraph(label, TOC_TITLE),
            Paragraph(str(page - front_end) if page and front_end else "", TOC_NUM),
        ])
    author_page = pages[20] if len(pages) > 20 else None
    rows.append([
        Paragraph('<a href="#ch21" color="#6b3a20">Author\'s Note</a>', TOC_TITLE),
        Paragraph(
            str(author_page - front_end) if author_page and front_end else "",
            TOC_NUM,
        ),
    ])
    t = Table(rows, colWidths=[FW - 42, 42], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]))
    return t


# --------------------------------------------------------------------------- #
# Front / back matter
# --------------------------------------------------------------------------- #

front_blocks = blocks((ROOT / "front-matter.md").read_text(encoding="utf-8"))
back_blocks = blocks((ROOT / "back-matter.md").read_text(encoding="utf-8"))
chapter_blocks = [blocks(p.read_text(encoding="utf-8")) for p in CHAPTERS]

# Split the front matter into named sections; skip the raw title / subtitle.
sections: dict[str, list[tuple[str, object]]] = {}
current = "lead"
for b in front_blocks:
    if b[0] == "h2":
        current = b[1]
        sections[current] = []
    else:
        sections.setdefault(current, []).append(b)
BLURB = next(b[1] for b in sections["lead"] if b[0] == "quote")


def fm_section(name: str, story: list) -> None:
    story.append(Paragraph(name.upper(), SECTION))
    for kind, payload in sections[name]:
        if kind == "p":
            story.append(Paragraph(inline(payload), BODY_FM))
        elif kind == "quote":
            story.append(epigraph(payload, front=True))
        elif kind == "rule":
            story.append(short_rule())
        elif kind == "ol":
            for item in payload:
                story.append(Paragraph("•&nbsp;&nbsp;" + inline(item), BODY_FM))


def build_story(pages: list[int | None]) -> list:
    story: list = []
    # --- title page ---------------------------------------------------
    story.append(TitlePage())
    story.append(PageBreak())
    # --- blurb --------------------------------------------------------
    story.append(Spacer(1, 74))
    story.append(epigraph(BLURB, front=True))
    story.append(PageBreak())
    # --- front matter sections ---------------------------------------
    for name in ("A Note on This Edition", "Dramatis Personae", "A Note on the History"):
        fm_section(name, story)
    story.append(PageBreak())
    story.append(Paragraph("CONTENTS", SECTION))
    story.append(Spacer(1, 6))
    story.append(toc_table(pages))
    # --- chapters -----------------------------------------------------
    for i, ch in enumerate(chapter_blocks):
        story.append(PageBreak())
        body_started = False
        for kind, payload in ch:
            if kind == "h2":
                story.append(ChapterMarker(
                    f"CHAPTER {ORDINALS[i].upper()}", CHAP_NUM, i, TITLES[i]
                ))
            elif kind == "h3":
                story.append(Paragraph(inline(payload), CHAP_TITLE))
            elif kind == "quote":
                story.append(Spacer(1, 6))
                story.append(epigraph(payload))
                story.append(Paragraph("·&nbsp;&nbsp;·&nbsp;&nbsp;·", ORNAMENT))
            elif kind == "rule":
                continue  # the ornament above serves as the chapter divider
            elif kind == "p":
                story.append(Paragraph(
                    inline(payload), BODY_FIRST if not body_started else BODY
                ))
                body_started = True
            elif kind == "ol":
                for item in payload:
                    story.append(Paragraph(inline(item), BODY))
    # --- author's note ------------------------------------------------
    story.append(PageBreak())
    for kind, payload in back_blocks:
        if kind == "h2":
            story.append(ChapterMarker(payload.upper(), SECTION, 20, "Author's Note"))
        elif kind == "p":
            story.append(Paragraph(inline(payload), BODY_FM))
        elif kind == "rule":
            story.append(short_rule())
        elif kind == "quote":
            story.append(epigraph(payload, front=True))
    story.append(Spacer(1, 18))
    story.append(Paragraph("·&nbsp;&nbsp;·&nbsp;&nbsp;·", ORNAMENT))
    return story


# --------------------------------------------------------------------------- #
# Document template: running heads, folios, outline
# --------------------------------------------------------------------------- #

ROMAN = [
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
    (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
]


def roman(n: int) -> str:
    out = ""
    for v, s in ROMAN:
        while n >= v:
            out += s
            n -= v
    return out.lower()


class BookDoc(BaseDocTemplate):
    def __init__(self, filename, chapter_pages=None, **kw):
        super().__init__(filename, **kw)
        self.chapter_pages: list[int] = []
        self.front_end: int = chapter_pages[0] - 1 if chapter_pages else 10**6
        frame = Frame(LM, BM, FW, PAGE_H - TM - BM, id="text",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate(
            id="book", frames=[frame], onPage=self.decorate,
            onPageEnd=self.decorate_end,
        )])

    def afterFlowable(self, flowable):
        if isinstance(flowable, ChapterMarker):
            index, title = flowable._book
            self.chapter_pages.append(self.page)
            key = f"ch{index + 1}"
            try:
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(
                    f"{index + 1}. {title}" if index < 20 else title,
                    key, level=0,
                )
            except Exception:
                pass

    def decorate(self, canv, doc):
        pass  # headers are drawn at page end, when the chapter is known

    def decorate_end(self, canv, doc):
        page = doc.page
        if page == 1:
            return
        canv.saveState()
        front_end = self.front_end
        if page <= front_end:
            folio = roman(page)
            head = None
        else:
            folio = str(page - front_end)
            idx = max(
                (i for i, p in enumerate(self.chapter_pages) if p and p <= page),
                default=0,
            )
            chapter_start = self.chapter_pages[idx] if self.chapter_pages else None
            if page == chapter_start:
                head = None
            elif (page - front_end) % 2 == 1:
                head = ("right", TITLES[min(idx, 19)].upper() if idx < 20 else "AUTHOR'S NOTE")
            else:
                head = ("left", "ASH AND CLAY")
        if head:
            canv.setFillColor(FAINT)
            if head[0] == "right":
                draw_spaced(canv, PAGE_W - RM, PAGE_H - 40, head[1],
                            SERIF, 7.8, 1.15, align="right")
            else:
                draw_spaced(canv, LM, PAGE_H - 40, head[1],
                            SERIF, 7.8, 1.15, align="left")
            canv.setStrokeColor(RULE)
            canv.setLineWidth(0.35)
            canv.line(LM, PAGE_H - 46, PAGE_W - RM, PAGE_H - 46)
        canv.setFont(SERIF, 9)
        canv.setFillColor(FAINT)
        canv.drawCentredString(PAGE_W / 2, 34, folio)
        canv.restoreState()


def build_once(path: Path, chapter_pages=None) -> list[int]:
    doc = BookDoc(
        str(path), chapter_pages=chapter_pages,
        pagesize=(PAGE_W, PAGE_H),
        leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM,
        title="Ash and Clay", author="Arena.ai",
        subject="A novel of Rome, AD 112",
        keywords="historical fiction, Rome, Trajan, AD 112",
        pageCompression=1,
    )
    doc.build(build_story(chapter_pages or [None] * 21))
    return doc.chapter_pages


def main():
    tmp = ROOT / ".ash-and-clay-pass1.pdf"
    first_pass = build_once(tmp)             # discover chapter start pages
    assert len(first_pass) == 21, f"expected 21 outline entries, got {len(first_pass)}"
    out = ROOT / "ASH-AND-CLAY.pdf"
    second_pass = build_once(out, first_pass)
    tmp.unlink(missing_ok=True)
    if second_pass[:20] != first_pass[:20]:
        raise SystemExit(
            f"pagination shifted between passes: {first_pass[:20]} vs {second_pass[:20]}"
        )
    print(f"Wrote {out.name}: {out.stat().st_size:,} bytes")
    print(f"  front matter: {first_pass[0] - 1} pages")
    print(f"  chapter 1 begins on printed page 1 (physical page {first_pass[0]})")
    print(f"  chapter 20 begins on printed page {first_pass[19] - first_pass[0] + 1}")
    print(f"  author's note on physical page {first_pass[20]}")
    print(f"  outline entries: {len(first_pass)}")


if __name__ == "__main__":
    main()
