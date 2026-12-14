#!/usr/bin/env python3
"""Render the novel manuscript into a formatted PDF book.

Usage (from repo root, with fpdf2 installed):
    python3 tools/build_pdf.py

Produces: manuscript/all-that-was-buried.pdf
"""
from pathlib import Path
import re
import sys

from fpdf import FPDF
from fpdf.enums import XPos, YPos

ROOT = Path(__file__).resolve().parent.parent
MANUSCRIPT = ROOT / "manuscript"
OUT = MANUSCRIPT / "all-that-was-buried.pdf"

FONT_DIR = Path(sys.prefix) / "lib" / "python3.11" / "site-packages" / "matplotlib" / "mpl-data" / "fonts" / "ttf"
if not FONT_DIR.exists():  # tolerate other python versions
    import glob
    cands = glob.glob(str(Path(sys.prefix) / "lib" / "python*" / "site-packages" / "matplotlib" / "mpl-data" / "fonts" / "ttf"))
    if not cands:
        raise SystemExit("matplotlib fonts not found; pip install matplotlib")
    FONT_DIR = Path(cands[0])

# --- page geometry (6x9in trade paperback) ---
PW, PH = 152.4, 228.6          # mm
ML, MR, MT, MB = 17.0, 17.0, 18.0, 18.0
CONTENT_W = PW - ML - MR
BODY_PT = 10.5
LINE_H = 5.35                  # mm
INDENT = "\u00a0" * 4

ITAL_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", re.S)


def md_to_fpdf(text: str) -> str:
    """Convert standard *italic* emphasis to fpdf2's __italic__ dialect."""
    out = []
    pos = 0
    while True:
        m = ITAL_RE.search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos:m.start()])
        out.append("__" + m.group(1) + "__")
        pos = m.end()
    converted = "".join(out)
    # any remaining single '*' would be literal; ensure none are left unbalanced
    # (paired ones were all converted above)
    if converted.count("*") % 2:
        raise ValueError(f"unbalanced emphasis: {text[:80]!r}")
    return converted


def parse_chapters():
    """Return list of dicts: {part, heading, number, title, paragraphs}."""
    chapters = []
    files = sorted(MANUSCRIPT.glob("[0-9][0-9]-*.md")) + [MANUSCRIPT / "epilogue-the-room-with-windows.md"]
    for f in files:
        raw = f.read_text(encoding="utf-8")
        lines = raw.split("\n")
        part = None
        idx = 0
        if lines[0].startswith("*Part"):
            part = lines[0].strip().strip("*")
            idx = 1
        while idx < len(lines) and not lines[idx].startswith("# "):
            idx += 1
        assert lines[idx].startswith("# "), f
        heading = lines[idx][2:].strip()
        body = "\n".join(lines[idx + 1:])
        m = re.match(r"(Chapter [A-Za-z]+|Epilogue) — (.+)", heading)
        assert m, heading
        number, title = m.group(1), m.group(2)
        paras = []
        for p in re.split(r"\n\s*\n", body):
            p = p.strip()
            if not p:
                continue
            if p == "---":
                paras.append(("break", "* * *"))
            else:
                assert not p.startswith("#"), p[:40]
                paras.append(("p", p))
        chapters.append({"part": part, "heading": heading, "number": number, "title": title, "paras": paras})
    return chapters


class Book(FPDF):
    def __init__(self, chapter_pages=None):
        super().__init__(format=(PW, PH), unit="mm")
        self.chapter_pages = chapter_pages or {}
        self.recorded = {}
        self.set_margins(ML, MT, MB)
        self.set_auto_page_break(True, MB)
        self.add_font("serif", "", FONT_DIR / "DejaVuSerif.ttf")
        self.add_font("serif", "B", FONT_DIR / "DejaVuSerif-Bold.ttf")
        self.add_font("serif", "I", FONT_DIR / "DejaVuSerif-Italic.ttf")
        self.add_font("serif", "BI", FONT_DIR / "DejaVuSerif-BoldItalic.ttf")
        self.set_title("All That Was Buried")
        self.set_subject("A novel")

    def footer(self):
        if self.page_no() <= 1:
            return
        self.set_y(-13)
        self.set_font("serif", "", 8.5)
        self.set_text_color(90, 90, 90)
        self.cell(0, 8, str(self.page_no()), align="C")
        self.set_text_color(0, 0, 0)


def tracked_caps(s: str) -> str:
    return " ".join(s.upper())


def render(chapters, toc_pages, collect):
    pdf = Book(toc_pages)

    # ---- title page ----
    pdf.add_page()
    pdf.ln(72)
    pdf.set_font("serif", "B", 26)
    pdf.multi_cell(0, 12, "ALL THAT\nWAS BURIED", align="C")
    pdf.ln(6)
    pdf.set_draw_color(60, 60, 60)
    pdf.line(PW / 2 - 28, pdf.get_y(), PW / 2 + 28, pdf.get_y())
    pdf.ln(6)
    pdf.set_font("serif", "I", 12)
    pdf.multi_cell(0, 7, "A novel", align="C")

    # ---- contents ----
    pdf.add_page()
    pdf.set_font("serif", "B", 15)
    pdf.multi_cell(0, 9, "Contents", align="C")
    pdf.ln(4)
    entries = []  # (kind, label, key)
    for i, ch in enumerate(chapters):
        if ch["part"] and (i == 0 or chapters[i - 1]["part"] != ch["part"]):
            entries.append(("part", ch["part"], None))
        entries.append(("ch", f'{ch["number"]} — {ch["title"]}', i))
    for kind, label, key in entries:
        if kind == "part":
            pdf.ln(2.5)
            pdf.set_font("serif", "B", 10)
            pdf.multi_cell(0, 6, label.upper())
        else:
            pdf.set_font("serif", "", 10)
            num = "" if key not in toc_pages else str(toc_pages[key])
            y = pdf.get_y()
            pdf.set_x(ML + 6)
            pdf.multi_cell(CONTENT_W - 6 - 12, 5.6, label)
            y2 = pdf.get_y()
            pdf.set_xy(ML + CONTENT_W - 12, y)
            pdf.multi_cell(12, 5.6, num, align="R")
            pdf.set_y(y2)

    # ---- body ----
    for i, ch in enumerate(chapters):
        pdf.add_page()
        if collect is not None:
            collect[i] = pdf.page_no()
        if ch["part"] and (i == 0 or chapters[i - 1]["part"] != ch["part"]):
            pdf.set_font("serif", "I", 10)
            pdf.multi_cell(0, 6, ch["part"].upper(), align="C")
            pdf.ln(3)
        pdf.ln(4)
        pdf.set_font("serif", "", 8.5)
        pdf.set_text_color(110, 110, 110)
        pdf.multi_cell(0, 5, tracked_caps(ch["number"]), align="C")
        pdf.set_text_color(0, 0, 0)
        pdf.ln(1.5)
        pdf.set_font("serif", "B", 15)
        pdf.multi_cell(0, 7.5, ch["title"], align="C")
        pdf.ln(3)
        pdf.set_font("serif", "", 11)
        pdf.multi_cell(0, 5.5, "* * *", align="C", markdown=False)
        pdf.ln(4)
        pdf.set_font("serif", "", BODY_PT)
        first = True
        for kind, text in ch["paras"]:
            if kind == "break":
                pdf.ln(3)
                pdf.multi_cell(0, 6, text, align="C", markdown=False)
                pdf.ln(3)
                first = True
                continue
            body = md_to_fpdf(text)
            if not first:
                body = INDENT + body
            pdf.multi_cell(0, LINE_H, body, align="J", markdown=True,
                           new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            first = False
    return pdf


def main():
    chapters = parse_chapters()
    print(f"{len(chapters)} chapters parsed")

    # pass 1: collect chapter page numbers
    collect = {}
    render(chapters, {}, collect)
    print("pass 1 done:", len(collect), "chapters located")

    # pass 2: real TOC
    pdf = render(chapters, collect, None)
    out = OUT
    pdf.output(str(out))
    print(f"wrote {out} ({out.stat().st_size/1e6:.1f} MB, {pdf.page_no()} pages)")


if __name__ == "__main__":
    main()
