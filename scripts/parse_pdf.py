"""Parse a PDF paper into blocks of sentences for the PaperProof page (comment-only mode).

A PDF cannot be edited back, so this mode is for reading and commenting: Claude turns the comments
into a revision list (or applies them to the source, if the author provides it later).

What it does: reads text in reading order (one or two columns); finds the title and headings from
font size, weight and numbering ("II. RELATED WORK", "A. Data", "3.1 Data"); drops running headers,
footers and page numbers; joins hyphenated line breaks and paragraphs split across columns or
pages; treats a paragraph starting with "Fig. 1", "Figure 1" or "Table 1" as a caption and renders
the page area of that figure or table as its picture; hides the text labels inside figures; stops
at the references. Sentence ids carry the page: ``p3.2.1`` is page 3, paragraph 2, sentence 1.

Usage (normally called through build_page.py):
    python3 parse_pdf.py paper.pdf out.json [figdir]
"""
import html
import json
import os
import re
import statistics
import sys

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz

from parse_latex import Parser

# "Fig. 3." / "Figure 3:" / "Table 2." or, IEEE style, "TABLE II" alone on the first line
CAPTION = re.compile(r"^\s*(Fig\.|Figure|FIGURE|Table|TABLE)\s*([0-9]+|[IVX]+)(?:\s*[.:|]\s*|\s*$|\s+(?=[A-Z]{2,}))")
HEAD = re.compile(r"^(?:[IVX]+\.|\d+(?:\.\d+)*\.?|[A-Z]\.)\s+[A-Z][^.]{1,80}$")
STOP = re.compile(r"^(?:[IVX]+\.|\d+\.?)?\s*(references|bibliography)\s*$", re.I)


class Blk:
    def __init__(self, bbox, lines, size, bold):
        self.x0, self.y0, self.x1, self.y1 = bbox
        self.lines, self.size, self.bold = lines, size, bold
        self.skip = False

    @property
    def text(self):
        out = ""
        for ln in self.lines:
            if out.endswith("-") and ln[:1].islower():
                out = out[:-1] + ln            # hyphenated line break
            else:
                out = (out + " " + ln) if out else ln
        return out.strip()


def page_blocks(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        lines, sizes, bold, n = [], [], 0, 0
        last_y = None
        for ln in b["lines"]:
            t = "".join(s["text"] for s in ln["spans"]).strip()
            t = re.sub(r"^[\x80-\x9f\u2022\u25aa\u25cf\u2013]\s*", "", t)     # list bullets
            if not t:
                continue
            y = ln["bbox"][1]
            if lines and last_y is not None and abs(y - last_y) < 2:   # same row, e.g. "1" + "Introduction"
                lines[-1] += " " + t
            else:
                lines.append(t)
            last_y = y
            for s in ln["spans"]:
                if s["text"].strip():
                    sizes.append(s["size"])
                    n += len(s["text"])
                    bold += ("bold" in s["font"].lower() or s["flags"] & 16 > 0) * len(s["text"])
        if lines:
            out.append(Blk(b["bbox"], lines, statistics.median(sizes), bold / max(n, 1) > 0.6))
    return out


def reading_order(blks, width):
    """Full-width blocks cut the page into bands; in each band read the left column, then the right."""
    mid = width / 2
    full = lambda b: b.x0 < mid - 20 and b.x1 > mid + 20
    fulls = sorted([b for b in blks if full(b)], key=lambda b: b.y0)
    cuts = [-1] + [b.y0 for b in fulls] + [1e9]
    out = []
    for k, (lo, hi) in enumerate(zip(cuts[:-1], cuts[1:])):
        if k > 0:
            out.append(fulls[k - 1])
        band = [b for b in blks if lo < b.y0 < hi and not full(b)]
        out += sorted([b for b in band if b.x1 <= mid + 10], key=lambda b: b.y0)
        out += sorted([b for b in band if b.x1 > mid + 10], key=lambda b: b.y0)
    return out


def float_region(order, i, kind, page):
    """The page area of the figure above (or the table below) caption i."""
    c = order[i]
    w, h = page.rect.width, page.rect.height
    wide = (c.x1 - c.x0) > 0.6 * w
    lo, hi = (0.04 * w, 0.96 * w) if wide else (c.x0 - 4, c.x1 + 4)
    near = [b for b in order if b is not c and b.x1 > lo and b.x0 < hi]
    # a block of running text (not a table row or a label inside a figure): long, mostly letters
    prose = lambda b: (len(b.text) > 150 and sum(ch.islower() for ch in b.text) > 0.5 * len(b.text)) \
        or CAPTION.match(b.text)
    if kind == "Fig.":
        above = [b.y1 for b in near if b.y1 <= c.y0 - 2 and prose(b)]
        rect = fitz.Rect(lo, (max(above) if above else 0.05 * h) + 2, hi, c.y0 - 1)
    else:
        below = [b.y0 for b in near if b.y0 >= c.y1 + 2 and prose(b)]
        rect = fitz.Rect(lo, c.y1 + 1, hi, (min(below) if below else 0.95 * h) - 2)
    return rect if rect.height > 20 and rect.width > 20 else None


def build(path, figdir=None):
    doc = fitz.open(path)
    pages = [page_blocks(p) for p in doc]
    allsz = [round(b.size) for pg in pages for b in pg for _ in b.text]
    body = statistics.mode(allsz) if allsz else 10

    # running headers and footers: text repeated near the top or bottom of several pages
    seen = {}
    for pg, p in zip(pages, doc):
        for b in pg:
            if b.y0 < 0.07 * p.rect.height or b.y1 > 0.93 * p.rect.height:
                k = re.sub(r"\d+", "#", b.text)[:60]
                seen[k] = seen.get(k, 0) + 1

    items = []          # (kind, page, text, extra)
    in_refs = False     # after the reference list only captions are kept (floats often land there)
    figs = 0
    for pno, (pg, page) in enumerate(zip(pages, doc), start=1):
        h = page.rect.height
        order = reading_order(pg, page.rect.width)
        for b in order:
            edge = b.y0 < 0.07 * h or b.y1 > 0.93 * h
            if (edge and seen.get(re.sub(r"\d+", "#", b.text)[:60], 0) > 1) or \
                    (b.y0 > 0.85 * h and re.fullmatch(r"\d+", b.text)):
                b.skip = True
        # captions first, so the text labels inside their figures can be hidden
        regions = {}
        for i, b in enumerate(order):
            m = CAPTION.match(b.text)
            if m and not b.skip:
                kind = "Table" if m.group(1).lower().startswith("tab") else "Fig."
                r = float_region(order, i, kind, page)
                regions[i] = (kind, m, r)
                if r is not None:
                    for o in order:
                        if o is not b and fitz.Rect(o.x0, o.y0, o.x1, o.y1) in r + (-2, -2, 2, 2):
                            o.skip = True
        for i, b in enumerate(order):
            if b.skip:
                continue
            text = b.text
            if i in regions:
                kind, m, r = regions[i]
                src = None
                if figdir and r is not None:
                    figs += 1
                    os.makedirs(figdir, exist_ok=True)
                    src = os.path.join(figdir, f"pdf_fig{figs}.png")
                    page.get_pixmap(clip=r, dpi=200).save(src)
                items.append(("cap", pno, text[m.end():], {"kind": kind, "num": m.group(2), "src": src}))
                continue
            if in_refs:
                continue
            if pno == 1 and b.size > body * 1.4 and all(k == "title" for k, *_ in items):
                items.append(("title", pno, text, None))
                continue
            # before the abstract or the first section, short bold lines are names, affiliations, dates
            started = any(k in ("h2", "h3") for k, *_ in items) or pno > 1
            first = b.lines[0]
            if re.fullmatch(r"(abstract|a b s t r a c t)[.:—-]?", first.strip(), re.I) or \
                    re.match(r"^abstract\s*[—:.-]", text, re.I):
                items.append(("h2", pno, "Abstract", None))
                text = re.sub(r"^abstract\s*[—:.-]?\s*", "", text, flags=re.I)
                if not text:
                    continue
            # a heading on its own line at the start of a block ("II. RELATED WORK", "A. Data")
            if (HEAD.match(first) and (len(b.lines) > 1 or len(first) < 60) and not first.endswith(".")
                    and b.size >= body * 0.95 and not re.search(r"\b(is|are|was|with)\b", first)
                    and (started or re.match(r"^(I\.|1\.?)\s", first))):
                if STOP.match(first):
                    in_refs = True
                    continue
                caps = first.upper() == first
                level = "h2" if caps or re.match(r"^(\d+\.?\s)", first) else "h3"
                items.append((level, pno, first, None))
                text = Blk((0, 0, 0, 0), b.lines[1:], 0, 0).text if len(b.lines) > 1 else ""
                if not text:
                    continue
            elif len(text) < 90 and (b.size > body * 1.12 or (b.bold and not text.endswith("."))):
                if STOP.match(text):
                    in_refs = True
                    continue
                if not started:            # author names, affiliations and dates under the title
                    items.append(("p", pno, text, None))
                    continue
                items.append(("h2" if b.size > body * 1.12 else "h3", pno, text, None))
                continue
            items.append(("p", pno, text, None))
    return assemble(items)


def assemble(items):
    # merge consecutive title lines; join paragraphs split across columns or pages
    merged = []
    for it in items:
        if merged and it[0] == "title" and merged[-1][0] == "title":
            merged[-1] = ("title", it[1], merged[-1][2] + " " + it[2], None)
        elif merged and it[0] == "p" and merged[-1][0] == "p" and re.fullmatch(r"[A-Z]", merged[-1][2]):
            merged[-1] = ("p", merged[-1][1], merged[-1][2] + it[2], None)          # drop cap
        elif (merged and it[0] == "p" and merged[-1][0] == "p" and it[2][:1].islower()
              and not re.search(r"[.!?:]\)?$", merged[-1][2])):
            prev = merged[-1][2]
            merged[-1] = ("p", merged[-1][1], prev[:-1] + it[2] if prev.endswith("-") else prev + " " + it[2], None)
        else:
            merged.append(it)
    P = Parser({}, {}, {}, numbering="arabic")
    counters = {}
    for kind, pno, text, extra in merged:
        if kind == "title":
            P.blocks.append({"type": "title", "html": html.escape(text)})
        elif kind in ("h2", "h3"):
            P.blocks.append({"type": kind, "num": "", "html": html.escape(text)})
        else:
            if kind == "cap":
                cid = f"{'F' if extra['kind'] == 'Fig.' else 'T'}{extra['num']}"
                P.counters[cid] = 0
                P.add_prose(text, "cap", cid)
                P.blocks[-1].update({"type": "float", "kind": extra["kind"], "num": extra["num"], "src": extra["src"]})
            else:
                P.sec = f"p{pno}"
                P.add_prose(text, "p")
            P.blocks[-1]["page"] = pno
            for s in P.blocks[-1]["sents"]:
                s["html"] = html.escape(s["tex"], quote=False)
    return P.blocks


if __name__ == "__main__":
    blocks = build(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else None)
    json.dump(blocks, open(sys.argv[2], "w"), ensure_ascii=False)
    print("blocks", len(blocks), "sentences", sum(len(b.get("sents", [])) for b in blocks))
