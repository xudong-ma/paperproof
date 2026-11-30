"""Build the PaperProof page for a paper: one page where every sentence can be commented on or edited.

    python3 build_page.py paper.tex|paper.docx|paper.pdf [--config config.json]
                          [--out paperproof_site] [--title "My paper"] [--aux paper.aux]

Output: <out>/index.html (one self-contained page), <out>/data.json and <out>/figs/*.jpg.
Publish index.html as a claude.ai artifact with the `db` capability and the figures as
supporting files (see SKILL.md).

- LaTeX: compile the paper once first, so the .aux file gives the numbers of figures, tables,
  equations, sections and citations.
- Word: headings come from the Heading styles; changes are written back as tracked changes
  (apply_docx.py).
- PDF: comment-only; the text cannot be written back.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from parse_latex import build  # noqa: E402

WEB = os.path.join(HERE, "..", "web")


def find_figure(name, tex_dir, tex):
    """Locate an \\includegraphics file, following \\graphicspath and the usual extensions."""
    m = re.search(r"\\graphicspath\{((?:\s*\{[^{}]*\})+)\s*\}", tex)
    dirs = [""] + (re.findall(r"\{([^{}]*)\}", m.group(1)) if m else [])
    exts = ["", ".pdf", ".png", ".jpg", ".jpeg", ".eps"]
    for d in dirs:
        for e in exts:
            p = os.path.join(tex_dir, d, name + e)
            if os.path.isfile(p):
                return p
    return None


def to_jpg(src, dst, width=2000):
    """Convert a figure (PDF, PNG or JPG) to a web JPEG of the given pixel width."""
    from PIL import Image
    if src.lower().endswith(".pdf"):
        try:
            try:
                import pymupdf as fitz
            except ImportError:
                import fitz  # older PyMuPDF
            doc = fitz.open(src)
            page = doc[0]
            zoom = width / page.rect.width
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            pix.save(dst.replace(".jpg", ".png"))
            im = Image.open(dst.replace(".jpg", ".png")).convert("RGB")
            os.remove(dst.replace(".jpg", ".png"))
        except ImportError:  # fall back to poppler
            tmp = dst[:-4]
            subprocess.run(["pdftoppm", "-singlefile", "-png", "-scale-to-x", str(width), "-scale-to-y", "-1",
                            src, tmp], check=True)
            im = Image.open(tmp + ".png").convert("RGB")
            os.remove(tmp + ".png")
    else:
        im = Image.open(src).convert("RGB")
        if im.width > width:
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(dst, quality=88)


def place_floats(blocks):
    """Put every figure/table right after the first paragraph that cites it, so the reader sees
    the figure next to the text that discusses it. Floats never cited stay at the end; floats
    without a number stay where they are."""
    floats = [b for b in blocks if b["type"] == "float" and b.get("num")]
    rest = [b for b in blocks if not (b["type"] == "float" and b.get("num"))]

    def pat(f):
        word = r"(?:Fig\.|Figs\.|Figure|Figures|FIGURE)" if f["kind"] == "Fig." else r"(?:Table|Tables|TABLE)"
        return re.compile(word + r"[\s\u00a0]+" + re.escape(f["num"]) + r"(?![0-9IVX])")
    place = {}
    for f in floats:
        idx = next((k for k, b in enumerate(rest) if b["type"] in ("p", "li")
                    and any(pat(f).search(s["html"]) for s in b["sents"])), None)
        place.setdefault(rest[idx]["id"] if idx is not None else None, []).append(f)
    out = []
    for b in rest:
        out.append(b)
        if b["type"] in ("p", "li") and b.get("id") in place:
            txt = " ".join(s["html"] for s in b["sents"])
            out += sorted(place[b["id"]], key=lambda f: pat(f).search(txt).start())
    return out + place.get(None, [])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paper", help="the paper: .tex, .docx or .pdf")
    ap.add_argument("--aux", help="LaTeX only; default: the .aux next to the .tex")
    ap.add_argument("--config", help="JSON with optional keys: title, macros, numbering")
    ap.add_argument("--out", default="paperproof_site")
    ap.add_argument("--title")
    ap.add_argument("--no-figs", action="store_true", help="skip figure conversion (text changed only)")
    ap.add_argument("--sample", help="JSON {notes, resolved, meta} shown when the page is opened without "
                                     "a shared store (for examples and screenshots)")
    a = ap.parse_args()

    cfg = json.load(open(a.config, encoding="utf-8")) if a.config else {}
    ext = os.path.splitext(a.paper)[1].lower()
    figdir = os.path.join(a.out, "figs")
    os.makedirs(figdir, exist_ok=True)
    raw = os.path.join(a.out, "_raw")              # pictures pulled out of a .docx or .pdf
    if ext == ".tex":
        aux = a.aux or os.path.splitext(a.paper)[0] + ".aux"
        if not os.path.exists(aux):
            print(f"warning: {aux} not found; figure, table and citation numbers will show as '?'. "
                  "Compile the paper first.", file=sys.stderr)
        blocks = build(a.paper, aux, cfg.get("macros"), cfg.get("numbering"))
        mode = "latex"
    elif ext == ".docx":
        from parse_docx import build as build_docx
        blocks = build_docx(a.paper, None if a.no_figs else raw)
        mode = "word"
    elif ext == ".pdf":
        from parse_pdf import build as build_pdf
        blocks = build_pdf(a.paper, None if a.no_figs else raw)
        mode = "pdf"
    else:
        sys.exit(f"unsupported file type {ext}: use .tex, .docx or .pdf")

    paper_dir = os.path.dirname(os.path.abspath(a.paper))
    tex = open(a.paper, encoding="utf-8").read() if mode == "latex" else ""
    missing = []
    for k, b in enumerate(blocks):
        if b["type"] != "float" or not b.get("src"):
            continue
        stem = os.path.splitext(os.path.basename(b["src"]))[0]
        b["img"] = f"figs/{stem}.jpg"
        if a.no_figs:
            continue
        src = b["src"] if mode != "latex" else (find_figure(b["src"], paper_dir, tex)
                                                or find_figure(os.path.splitext(b["src"])[0], paper_dir, tex))
        if src and os.path.exists(src):
            to_jpg(src, os.path.join(figdir, stem + ".jpg"))
        else:
            missing.append(b["src"])
            b["img"] = None
        if mode != "latex":
            b["src"] = os.path.basename(b["src"])
    shutil.rmtree(raw, ignore_errors=True)

    blocks = place_floats(blocks)
    json.dump(blocks, open(os.path.join(a.out, "data.json"), "w", encoding="utf-8"), ensure_ascii=False)

    title = a.title or cfg.get("title") or next((re.sub("<[^>]+>", "", b["html"]) for b in blocks
                                                 if b["type"] == "title"), "PaperProof")
    page = open(os.path.join(WEB, "template.html"), encoding="utf-8").read()
    js = open(os.path.join(WEB, "app.js"), encoding="utf-8").read()
    data = json.dumps(blocks, ensure_ascii=False).replace("<", "\\u003c")
    sample = (json.dumps(json.load(open(a.sample, encoding="utf-8")), ensure_ascii=False).replace("<", "\\u003c")
              if a.sample else "null")
    html = (page.replace("__TITLE__", title.replace("<", "&lt;")).replace("__MODE__", mode)
            .replace("__DATA__", data).replace("__SAMPLE__", sample).replace("__JS__", js))
    open(os.path.join(a.out, "index.html"), "w", encoding="utf-8").write(html)

    n = sum(len(b.get("sents", [])) for b in blocks)
    figs = sorted(os.listdir(figdir))
    print(f"built {a.out}/index.html from {mode}: {len(blocks)} blocks, {n} sentences, {len(figs)} figures")
    for m in missing:
        print("  figure not found:", m, file=sys.stderr)


if __name__ == "__main__":
    main()
