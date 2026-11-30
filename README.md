# PaperProof

**Proofread and revise your paper sentence by sentence with Claude.**

PaperProof turns a paper — LaTeX, Word or PDF — into one web page. You click any sentence to comment
on it or rewrite it; Claude reads your notes, revises the paper, and logs every change it made,
section by section, for you to check at the end.

![PaperProof page with comments](docs/page_comments.png)

**See it on a real round:** [`examples/showcase`](examples/showcase) reviews a short (fictional) paper
in LaTeX, Word and PDF, with the author's comments and everything that came back: the Resolved log,
the revised LaTeX with a latexdiff PDF, a Word file with tracked changes, and a revision list.

## Why

Revising a paper with an AI assistant usually means copying paragraphs into a chat, explaining
which sentence you mean, and pasting the answer back. PaperProof keeps the paper itself as the place
where you work:

- **Every sentence is addressable.** Each one has a short id (`I.5.3` = Section I, paragraph 5,
  sentence 3; `F2.1.3` = Fig. 2 caption, sentence 3), so comments never get lost or misplaced.
- **Comment or edit in place.** Write a note, pick a quick tag ("Unclear", "Simplify",
  "Check numbers/facts"), or just rewrite the sentence; edits are shown as a word-level diff.
- **Figures sit next to the text.** Each figure and table appears right after the paragraph that
  first cites it, not where the layout happened to float it.
- **Pick up where you left off.** Bookmark a sentence; the page also remembers where you last read.
- **A log of every change.** Handled comments move to a *Resolved* list, grouped by section, showing
  the original sentence, your note, what Claude did, and the sentence as it is now.

## Formats

| your paper | what you get back |
|---|---|
| **LaTeX** (`.tex`) | the revised `.tex`, recompiled and checked against your page limit; citations, cross-references and equations show with their real numbers |
| **Word** (`.docx`) | a `.docx` with every change as a **tracked change** (Track Changes), so you accept or reject each one in Word |
| **PDF** | comment-only: a list of revisions (original sentence, revised sentence, reason), to apply yourself or to the source later |

## How to use it with Claude

PaperProof is also a Claude skill ([`SKILL.md`](SKILL.md)).

**Install the skill.** Download `paperproof-skill.zip` from the
[latest release](../../releases/latest) (or build it, below). In Claude, open **Customize > Skills**,
click **+**, choose **Create skill > Upload a skill**, and upload the zip. Make sure the skill is
turned on.

To build the zip yourself, from the folder that contains `paperproof/`:

```bash
zip -r paperproof-skill.zip paperproof/SKILL.md paperproof/LICENSE paperproof/scripts paperproof/web -x "*/__pycache__/*"
```

**Use it.** In a new chat, say:

> Use paperproof to make a review page for my paper.

and give Claude the paper (upload it, or point Claude to a folder on a linked computer). Then:

1. Claude publishes the page on claude.ai, private to you.
2. You comment, edit and bookmark on the page, at your own pace.
3. Back in the chat, say the comments are ready.
4. Claude revises the paper, logs each change in the Resolved list, and updates the page.
5. Repeat until you are happy.

Comments are stored in the page's own database, visible only to you and anyone you share the page
with.

## Build the page locally

```bash
pip install pymupdf pillow python-docx lxml
latexmk -pdf paper.tex                      # LaTeX only: compile once, the .aux gives the numbers
python3 scripts/build_page.py paper.tex     # or paper.docx, or paper.pdf
open paperproof_site/index.html
```

Opened locally, comments are kept in your browser only. To revise the paper with Claude, publish the
page on claude.ai (see `SKILL.md`).

Options: `--out DIR`, `--title "My paper"`, and `--config paperproof.json` with

```json
{
  "title": "My paper",
  "macros": {"ours": "MyNet"},
  "numbering": "roman"
}
```

`macros` (your own LaTeX text macros, so `\ours{}` shows as `MyNet`) and `numbering` (`"roman"`:
I, II-A as in IEEE papers; `"arabic"`: 1, 2.1) apply to LaTeX only.

Write changes into a Word file as tracked changes:

```bash
python3 scripts/apply_docx.py paper.docx changes.json paper_revised.docx --author "Claude"
```

with `changes.json` a list of `{"para": 4, "old": "current sentence", "new": "revised sentence"}`
(`para` is printed by `scripts/lookup.py`).

Try it on the showcase paper:

```bash
python3 scripts/build_page.py examples/showcase/paper/main.docx --out demo_docx
python3 scripts/build_page.py examples/showcase/paper/main.pdf --out demo_pdf
(cd examples/showcase/paper && latexmk -pdf main.tex)
python3 scripts/build_page.py examples/showcase/paper/main.tex --out demo_tex
```

## Files

| file | purpose |
|---|---|
| `scripts/build_page.py` | builds the page from a `.tex`, `.docx` or `.pdf` |
| `scripts/parse_latex.py` | LaTeX: sentences, sections, figures, tables, equations, citations (with the `.aux`) |
| `scripts/parse_docx.py` | Word: headings from styles, captions, pictures and tables |
| `scripts/parse_pdf.py` | PDF: reading order for one or two columns, headings, captions, figure snapshots |
| `scripts/apply_docx.py` | writes sentence changes into a `.docx` as tracked changes |
| `scripts/lookup.py` | prints the current text of a sentence or paragraph by id |
| `web/template.html`, `web/app.js` | the page: comments, in-place edits, diffs, bookmarks, Resolved list |
| `SKILL.md` | the workflow Claude follows |
| `examples/showcase/` | a fictional paper in three formats and one full review round |

## Limitations

- Sentences are split with English punctuation rules; common abbreviations (e.g., i.e., Fig., et al.)
  are handled, rarer ones may cause a wrong split.
- LaTeX: merge `\input` files into one `.tex` first; list your own text macros in the config.
- Word: headings need Word's Heading styles; equations are shown as plain text.
- PDF: text extraction is best effort; equations and tables may come out garbled, and nothing is
  written back to the file.

## License

MIT
