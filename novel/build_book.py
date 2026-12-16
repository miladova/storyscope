#!/usr/bin/env python3
"""Build the collected volume, the EPUB and the single-file reading edition.

Deterministic, dependency-free (Python standard library only). Run from anywhere:

    python3 novel/build_book.py

Inputs:  novel/front-matter.md, novel/chapters/*.md, novel/back-matter.md
Outputs: novel/ASH-AND-CLAY.md, novel/ASH-AND-CLAY.epub, novel/ASH-AND-CLAY.html
"""

from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHAPTERS = sorted((ROOT / "chapters").glob("*.md"))
assert len(CHAPTERS) == 20, f"expected 20 chapters, found {len(CHAPTERS)}"

ORDINALS = [
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen", "twenty",
]
TITLES = [
    "The Emperor's Brick", "The Stamp in the Clay", "In the Curia",
    "A House of Ancestors", "The Hour of Lamps", "The School of Informers",
    "Across the River", "The Dinner of the New Man",
    "The Weight in the Swaddling Cloth", "The Sale of Papers",
    "Diva Marciana", "The River in the Night", "The Night of the Kilns",
    "The Wife's Terms", "All Debts Called In", "The Queen of Clay",
    "The Cognitio", "Three Beads", "What Is Owed", "What the Clay Remembers",
]

# --------------------------------------------------------------------------- #
# Minimal Markdown -> HTML (headings, blockquotes, rules, lists, paragraphs)
# --------------------------------------------------------------------------- #

def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\((#[^)]+)\)", r'<a href="\2">\1</a>', s)
    return s


def md_to_html(text: str, chapter_anchor: str | None = None) -> str:
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)
    heading_seen = False
    first_para = False
    hr_seen = False

    def para_class() -> str:
        # First body paragraph of a chapter gets a drop cap.
        if chapter_anchor and hr_seen and not first_para:
            return ' class="opening"'
        return ""

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped == "---":
            out.append("<hr />")
            hr_seen = True
            i += 1
            continue

        # Blockquote (epigraphs, documents, letters)
        if stripped.startswith(">"):
            block: list[list[str]] = [[]]
            while i < n and lines[i].strip().startswith(">"):
                q = lines[i].strip()
                q = q[1:]
                if q.startswith(" "):
                    q = q[1:]
                if q.strip():
                    block[-1].append(q.strip())
                else:
                    if block[-1]:
                        block.append([])
                i += 1
            parts = "".join(
                f"<p>{inline(' '.join(grp))}</p>" for grp in block if grp
            )
            out.append(f"<blockquote>{parts}</blockquote>")
            continue

        # Numbered list (the contents page)
        if re.match(r"^\d+\.\s", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ol>")
            continue

        # Headings
        m = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            label = inline(m.group(2))
            if level == 2 and chapter_anchor and not heading_seen:
                out.append(f'<h2 id="{chapter_anchor}">{label}</h2>')
                heading_seen = True
            elif level == 2 and label == "Author's Note":
                out.append('<h2 id="authors-note">Author\'s Note</h2>')
            else:
                out.append(f"<h{level}>{label}</h{level}>")
            i += 1
            continue

        # Plain paragraph: join consecutive plain lines
        buf = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (not nxt or nxt == "---" or nxt.startswith(">")
                    or re.match(r"^#{1,3}\s", nxt)
                    or re.match(r"^\d+\.\s", nxt)):
                break
            buf.append(nxt)
            i += 1
        cls = para_class()
        out.append(f"<p{cls}>{inline(' '.join(buf))}</p>")
        if cls:
            first_para = True

    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Sources
# --------------------------------------------------------------------------- #

front_md = (ROOT / "front-matter.md").read_text(encoding="utf-8")
back_md = (ROOT / "back-matter.md").read_text(encoding="utf-8")
chapter_md = [p.read_text(encoding="utf-8") for p in CHAPTERS]

front_html = md_to_html(front_md)
back_html = md_to_html(back_md)
chapter_html = [
    md_to_html(txt, f"chapter-{ORDINAL}")
    for txt, ORDINAL in zip(chapter_md, ORDINALS)
]

# --------------------------------------------------------------------------- #
# 1. Collected Markdown volume
# --------------------------------------------------------------------------- #

md_parts = [front_md.rstrip(), "\n\n"]
for idx, (txt, ORDINAL) in enumerate(zip(chapter_md, ORDINALS), start=1):
    md_parts.append(f'<a id="chapter-{ORDINAL}"></a>\n\n')
    md_parts.append(txt.rstrip())
    md_parts.append("\n\n")
md_parts.append('<a id="authors-note"></a>\n\n')
md_parts.append(back_md.rstrip())
md_parts.append("\n")
(ROOT / "ASH-AND-CLAY.md").write_text("".join(md_parts), encoding="utf-8")

# --------------------------------------------------------------------------- #
# 2. EPUB 3
# --------------------------------------------------------------------------- #

EPUB_CSS = """
@page { margin: 5%; }
body { font-family: Georgia, 'Times New Roman', serif; line-height: 1.55;
       color: #241f1a; margin: 0 4%; text-align: justify; hyphens: auto; }
h1 { font-size: 2.1em; font-weight: normal; text-align: center;
     letter-spacing: .12em; margin: 2.4em 0 .2em; }
h2 { font-size: 1.15em; font-weight: normal; text-align: center;
     letter-spacing: .16em; text-transform: uppercase; margin: 2.2em 0 .3em;
     page-break-before: always; }
h3 { font-size: 1.5em; font-weight: normal; font-style: italic; text-align: center;
     margin: 0 0 1.8em; }
p { margin: 0 0 .85em; text-indent: 1.2em; }
p.opening { text-indent: 0; }
p.opening::first-letter { font-size: 3.1em; float: left; line-height: .85;
     padding: .06em .08em 0 0; font-weight: bold; }
blockquote { margin: 1.4em 8%; font-size: .9em; line-height: 1.45;
     border-left: 1px solid #b9a88d; padding-left: 1em; }
blockquote p { text-indent: 0; margin: 0 0 .6em; }
hr { border: 0; border-top: 1px solid #c9bda8; margin: 2em 30%; }
ol { margin: 1em 0 1em 1.4em; padding: 0; }
li { margin: .35em 0; }
a { color: #6a3a20; text-decoration: none; }
code { font-family: 'Courier New', monospace; font-size: .85em; }
.frontmatter p { text-indent: 0; }
"""


def xhtml(title: str, body: str, css: str = "style.css") -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">\n'
        f"<head><title>{html.escape(title)}</title>"
        '<meta charset="utf-8" />'
        f'<link rel="stylesheet" type="text/css" href="{css}" />'
        "</head><body>\n" + body + "\n</body></html>\n"
    )


def epub_write(path: Path) -> None:
    files: dict[str, str] = {}
    files["mimetype"] = "application/epub+zip"
    files["META-INF/container.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container version="1.0" '
        'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles></container>'
    )
    files["OEBPS/style.css"] = EPUB_CSS
    # In a multi-file EPUB the inline contents list must point at chapter files,
    # not at in-document anchors.
    front_html_epub = front_html
    for i, ORDINAL in enumerate(ORDINALS, start=1):
        front_html_epub = front_html_epub.replace(
            f'href="#chapter-{ORDINAL}"', f'href="ch{i:02d}.xhtml"'
        )
    front_html_epub = front_html_epub.replace(
        'href="#authors-note"', 'href="back.xhtml"'
    )
    files["OEBPS/front.xhtml"] = xhtml(
        "Ash and Clay — front matter",
        f'<div class="frontmatter">{front_html_epub}</div>'
    )
    for i, (body, title) in enumerate(zip(chapter_html, TITLES), start=1):
        files[f"OEBPS/ch{i:02d}.xhtml"] = xhtml(
            f"Chapter {ORDINALS[i-1].title()}: {title}", body
        )
    files["OEBPS/back.xhtml"] = xhtml("Author's Note", back_html)

    nav_items = ['<li><a href="front.xhtml">Front matter</a></li>']
    nav_items += [
        f'<li><a href="ch{i:02d}.xhtml">{i}. {html.escape(t)}</a></li>'
        for i, t in enumerate(TITLES, start=1)
    ]
    nav_items.append('<li><a href="back.xhtml">Author\'s Note</a></li>')
    files["OEBPS/nav.xhtml"] = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" '
        'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">'
        '<head><title>Contents</title><meta charset="utf-8" />'
        '<link rel="stylesheet" type="text/css" href="style.css"/></head>'
        '<body><nav epub:type="toc" id="toc"><h2>Contents</h2><ol>'
        + "".join(nav_items) + "</ol></nav></body></html>"
    )

    manifest = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="css" href="style.css" media-type="text/css"/>',
        '<item id="front" href="front.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine = ['<itemref idref="front"/>']
    for i in range(1, 21):
        manifest.append(
            f'<item id="ch{i:02d}" href="ch{i:02d}.xhtml" '
            'media-type="application/xhtml+xml"/>'
        )
        spine.append(f'<itemref idref="ch{i:02d}"/>')
    manifest.append(
        '<item id="back" href="back.xhtml" media-type="application/xhtml+xml"/>'
    )
    spine.append('<itemref idref="back"/>')
    manifest.append(
        '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
    )

    files["OEBPS/content.opf"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
        'unique-identifier="bookid">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        '<dc:identifier id="bookid">urn:uuid:ash-and-clay-0112</dc:identifier>'
        '<dc:title>Ash and Clay</dc:title>'
        '<dc:creator>Arena.ai</dc:creator>'
        '<dc:language>en</dc:language>'
        '<dc:description>A novel of Rome, AD 112.</dc:description>'
        '<meta property="dcterms:modified">2026-12-15T00:00:00Z</meta>'
        '</metadata><manifest>' + "".join(manifest) + '</manifest>'
        '<spine toc="ncx">' + "".join(spine) + "</spine></package>"
    )

    navpoints = []
    for i, t in enumerate(TITLES, start=1):
        navpoints.append(
            f'<navPoint id="np{i}" playOrder="{i+1}">'
            f'<navLabel><text>{i}. {html.escape(t)}</text></navLabel>'
            f'<content src="ch{i:02d}.xhtml"/></navPoint>'
        )
    files["OEBPS/toc.ncx"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
        '<head><meta name="dtb:uid" content="urn:uuid:ash-and-clay-0112"/></head>'
        '<docTitle><text>Ash and Clay</text></docTitle><navMap>'
        '<navPoint id="np0" playOrder="1"><navLabel><text>Front matter</text>'
        '</navLabel><content src="front.xhtml"/></navPoint>'
        + "".join(navpoints)
        + '<navPoint id="np21" playOrder="22"><navLabel><text>Author\'s Note'
        '</text></navLabel><content src="back.xhtml"/></navPoint>'
        '</navMap></ncx>'
    )

    with zipfile.ZipFile(path, "w") as z:
        # mimetype must be first and uncompressed
        z.writestr(
            zipfile.ZipInfo("mimetype"), files.pop("mimetype"),
            compress_type=zipfile.ZIP_STORED,
        )
        for name, data in files.items():
            z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)


epub_write(ROOT / "ASH-AND-CLAY.epub")

# --------------------------------------------------------------------------- #
# 3. Single-file HTML reading edition
# --------------------------------------------------------------------------- #

READ_CSS = """
:root { --bg:#f5f0e6; --ink:#2b2620; --muted:#7a6a55; --rule:#d8cdb8;
        --accent:#7c3d21; --panel:#efe7d7; --size:19px; }
* { box-sizing:border-box; }
html { scroll-behavior:smooth; }
body { margin:0; background:var(--bg); color:var(--ink);
       font-family:'Iowan Old Style','Palatino Linotype',Palatino,Georgia,serif;
       font-size:var(--size); line-height:1.68; }
#bar { position:fixed; top:0; left:0; right:0; height:46px; z-index:10;
       background:rgba(245,240,230,.94); border-bottom:1px solid var(--rule);
       display:flex; align-items:center; gap:14px; padding:0 18px;
       backdrop-filter:blur(6px); font-family:system-ui,sans-serif; font-size:13px; }
#bar strong { font-family:'Iowan Old Style',Georgia,serif; font-size:16px;
              letter-spacing:.14em; font-weight:normal; margin-right:auto; }
button { font-family:system-ui,sans-serif; font-size:12px; color:var(--ink);
         background:transparent; border:1px solid var(--rule); border-radius:3px;
         padding:5px 9px; cursor:pointer; }
button:hover { border-color:var(--accent); color:var(--accent); }
#bar a.dl { font-family:system-ui,sans-serif; font-size:12px; color:var(--accent);
            text-decoration:none; border:1px solid var(--accent); border-radius:3px;
            padding:5px 9px; }
#progress { position:fixed; top:0; left:0; height:2px; width:0;
            background:var(--accent); z-index:11; }
#toc { position:fixed; top:46px; bottom:0; left:0; width:290px; overflow:auto;
       background:var(--panel); border-right:1px solid var(--rule); padding:26px 22px;
       font-family:system-ui,sans-serif; font-size:13px; z-index:9; }
#toc h4 { font-family:'Iowan Old Style',Georgia,serif; font-size:15px;
          letter-spacing:.16em; text-transform:uppercase; font-weight:normal;
          color:var(--muted); margin:0 0 16px; }
#toc a { display:block; color:var(--ink); text-decoration:none;
         padding:5px 6px; border-radius:3px; }
#toc a:hover { background:rgba(124,61,33,.08); color:var(--accent); }
#toc small { color:var(--muted); }
main { margin-left:290px; padding:74px 0 120px; }
.wrap { max-width:700px; margin:0 auto; padding:0 30px; }
h1 { font-size:2.6em; font-weight:normal; text-align:center;
     letter-spacing:.14em; margin:1.2em 0 .1em; }
h2 { font-size:1.05em; font-weight:normal; letter-spacing:.2em;
     text-transform:uppercase; text-align:center; color:var(--muted);
     margin:4.5em 0 .25em; }
h3 { font-size:1.9em; font-style:italic; font-weight:normal; text-align:center;
     margin:0 0 2.2em; }
p { margin:0 0 1.05em; text-indent:1.3em; }
p.opening { text-indent:0; }
p.opening::first-letter { font-size:3.3em; float:left; line-height:.82;
     padding:.08em .1em 0 0; color:var(--accent); }
blockquote { margin:2em 7%; padding-left:1.2em; border-left:2px solid var(--rule);
             font-size:.9em; color:#4a4034; line-height:1.5; }
blockquote p { text-indent:0; margin:0 0 .7em; }
hr { border:0; border-top:1px solid var(--rule); margin:3em 32%; }
ol { margin:1em 0; padding-left:1.6em; }
li { padding:2px 0; }
a { color:var(--accent); }
code { font-family:'Courier New',monospace; font-size:.82em;
       background:rgba(0,0,0,.04); padding:1px 4px; }
.frontmatter p { text-indent:0; }
.frontmatter h1 { margin-top:1.6em; }
.frontmatter > p:first-of-type { text-align:center; letter-spacing:.1em; }
.chapter { margin-top:3em; }
body.dark { --bg:#1c1a17; --ink:#ded4c2; --muted:#96876f; --rule:#3d382f;
            --accent:#d28d5f; --panel:#232019; }
body.dark #bar { background:rgba(28,26,23,.94); }
body.dark code { background:rgba(255,255,255,.07); }
body.hide-toc #toc { display:none; }
body.hide-toc main { margin-left:0; }
@media (max-width:900px) { #toc { display:none; } main { margin-left:0; } }
@media print { #bar,#toc,#progress { display:none; } main { margin:0; padding:0; }
                .wrap { max-width:none; } body { background:#fff; } }
"""

toc_links = ['<a href="#top">Front matter</a>']
for i, (t, o) in enumerate(zip(TITLES, ORDINALS), start=1):
    toc_links.append(f'<a href="#chapter-{o}"><small>{i:02d}</small> &nbsp;{html.escape(t)}</a>')
toc_links.append('<a href="#authors-note">Author\'s Note</a>')

sections = [f'<section class="frontmatter" id="top">{front_html}</section>']
for i, (body, o) in enumerate(zip(chapter_html, ORDINALS), start=1):
    sections.append(f'<section class="chapter" id="chapter-{o}-section">{body}</section>')
sections.append(f'<section class="frontmatter">{back_html}</section>')

html_doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Ash and Clay — A Novel of Rome, AD 112</title>
<style>{READ_CSS}</style></head>
<body>
<div id="progress"></div>
<div id="bar">
  <strong>ASH &amp; CLAY</strong>
  <a class="dl" href="ASH-AND-CLAY.pdf" title="Download the formatted PDF edition">PDF &darr;</a>
  <button id="tocBtn" title="Show or hide contents">Contents</button>
  <button id="smaller" title="Smaller text">A−</button>
  <button id="bigger" title="Larger text">A+</button>
  <button id="theme" title="Toggle light and dark">☾</button>
  <span style="color:var(--muted)">Rome, AD 112 · 20 chapters</span>
</div>
<nav id="toc"><h4>Contents</h4>{''.join(toc_links)}</nav>
<main><div class="wrap">{''.join(sections)}</div></main>
<script>
var size = 19;
function setSize() {{ document.documentElement.style.setProperty('--size', size + 'px'); }}
document.getElementById('bigger').onclick = function() {{ size = Math.min(26, size + 1); setSize(); }};
document.getElementById('smaller').onclick = function() {{ size = Math.max(14, size - 1); setSize(); }};
document.getElementById('theme').onclick = function() {{ document.body.classList.toggle('dark'); }};
document.getElementById('tocBtn').onclick = function() {{ document.body.classList.toggle('hide-toc'); }};
window.addEventListener('scroll', function() {{
  var h = document.documentElement.scrollHeight - window.innerHeight;
  document.getElementById('progress').style.width = (h > 0 ? (window.scrollY / h * 100) : 0) + '%';
}}, {{passive:true}});
</script>
</body></html>
"""
(ROOT / "ASH-AND-CLAY.html").write_text(html_doc, encoding="utf-8")

# --------------------------------------------------------------------------- #
print("Built:")
for p in ["ASH-AND-CLAY.md", "ASH-AND-CLAY.epub", "ASH-AND-CLAY.html"]:
    f = ROOT / p
    print(f"  {p:<24} {f.stat().st_size:>9,} bytes")
print(f"  {'chapters':<24} {len(CHAPTERS):>9} files")
print(f"  {'chapter words':<24} {sum(len(t.split()) for t in chapter_md):>9,}")
