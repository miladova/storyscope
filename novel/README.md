# Ash and Clay — working manuscript

*A novel of Rome, AD 112, by the author of this branch.*

This directory contains the working files for a 20-chapter adult historical novel.

## Files

| Path | What it is |
|---|---|
| `ASH-AND-CLAY.md` | The complete novel in one Markdown volume (front matter, 20 chapters, historical note) |
| `ASH-AND-CLAY.epub` | The same novel as a standards-compliant EPUB 3 e-book, for reading on a device |
| `ASH-AND-CLAY.pdf` | Typeset 6 × 9 in print edition: 236 pages, running heads, roman-numeral front matter, clickable contents, PDF bookmarks |
| `ASH-AND-CLAY.html` | A single-file, self-contained reading edition with contents, font controls and a light/dark theme |
| `front-matter.md`, `back-matter.md` | Title page, blurb, cast, contents, and the historical Author's Note |
| `chapters/` | The twenty chapters as individual Markdown files |
| `_bible.md` | Continuity notes: characters, dates, places, plot spine |
| `build_book.py` | Deterministic build script: concatenates chapters into the volume and writes the EPUB and HTML editions |
| `build_pdf.py` | Two-pass typesetter for the PDF (requires `reportlab`) |
| `index.html` | Redirect used by the local reading preview |

## Content note

Adult historical fiction. Contains period-coarse language, violence and its aftermath,
psychological trauma, and mature sexual situations handled with literary candour.

## A note on the repository

This repository is the StoryScope research codebase (a pipeline for studying
discourse-level features of fiction). The novel is a self-contained creative
artefact placed under `novel/`; it does not touch the pipeline, data, or models.
