"""Parse a Word paper (.docx) into blocks of sentences for the PaperProof page.

Headings come from the paragraph styles (Title, Heading 1, Heading 2, ...); a paragraph that reads
just "Abstract" starts the abstract. Figure and table captions are recognised by the Caption style
or by text starting with "Figure 1", "Fig. 1" or "Table 1"; the picture or table next to a caption
becomes that float.

Every sentence keeps its plain text in ``tex`` (the field name is shared with the LaTeX parser) and
every block keeps ``para``, the index of its paragraph among the body paragraphs of the document,
so apply_docx.py can find the sentence again and write a tracked change.

Usage (normally called through build_page.py):
    python3 parse_docx.py paper.docx out.json [figdir]
"""
import html
import json
import os
import re
import sys

from docx import Document
from docx.oxml.ns import qn

from parse_latex import Parser

CAPTION = re.compile(r"^\s*(Figure|Fig\.?|Table|TABLE)\s*([0-9]+|[IVX]+)\s*([.:|–—-])?\s*", re.I)


def para_text(p):
    """Visible text of a paragraph, skipping deleted (tracked) text."""
    out = []
    for el in p.iter():
        if el.tag == qn("w:t") and not any(a.tag == qn("w:del") for a in el.iterancestors()):
            out.append(el.text or "")
        elif el.tag == qn("w:tab"):
            out.append("\t")
        elif el.tag in (qn("w:br"), qn("w:cr")):
            out.append(" ")
        elif el.tag == qn("m:t"):          # equation text (OMML)
            out.append(el.text or "")
    return "".join(out)


def style_of(p, styles):
    ps = p.find(qn("w:pPr"))
    sid = None
    if ps is not None and ps.find(qn("w:pStyle")) is not None:
        sid = ps.find(qn("w:pStyle")).get(qn("w:val"))
    return styles.get(sid, sid or "Normal")


def is_list(p):
    ps = p.find(qn("w:pPr"))
    return ps is not None and ps.find(qn("w:numPr")) is not None


def images_in(p, part):
    rels = []
    for blip in p.iter(qn("a:blip")):
        rid = blip.get(qn("r:embed"))
        if rid and rid in part.related_parts:
            rels.append(part.related_parts[rid])
    return rels


def build(path, figdir=None):
    doc = Document(path)
    styles = {s.style_id: s.name for s in doc.styles}
    P = Parser({}, {}, {}, numbering="arabic")
    body = doc.element.body
    paras = [el for el in body.iterchildren() if el.tag == qn("w:p")]
    pindex = {id(el): k for k, el in enumerate(paras)}

    secn = subn = 0
    figs = 0
    pending_img = None          # picture waiting for its caption
    pending_cap = None          # caption waiting for its picture or table
    last_float = None

    def add(text, kind, para, sec_id=None):
        P.add_prose(text, kind, sec_id)
        b = P.blocks[-1]
        b["para"] = para
        for s in b["sents"]:
            s["html"] = html.escape(s["tex"], quote=False)
        return b

    def save_img(part):
        nonlocal figs
        if not figdir:
            return None
        figs += 1
        ext = os.path.splitext(part.partname)[1] or ".png"
        name = f"docx_fig{figs}{ext}"
        os.makedirs(figdir, exist_ok=True)
        open(os.path.join(figdir, name), "wb").write(part.blob)
        return os.path.join(figdir, name)

    for el in body.iterchildren():
        if el.tag == qn("w:tbl"):
            rows = []
            for tr in el.iter(qn("w:tr")):
                cells = [{"t": html.escape(" ".join(para_text(p) for p in tc.iter(qn("w:p"))).strip()), "span": 1}
                         for tc in tr.iter(qn("w:tc"))]
                rows.append(cells)
            if pending_cap is not None and pending_cap["kind"] == "Table":
                pending_cap["table"] = rows
                pending_cap = None
            else:
                last_float = {"type": "float", "kind": "Table", "num": "", "id": f"T?{len(P.blocks)}",
                              "sents": [], "table": rows, "src": None}
                P.blocks.append(last_float)
                pending_cap = last_float      # a caption below the table may still come
            continue
        if el.tag != qn("w:p"):
            continue
        text = para_text(el).strip()
        style = style_of(el, styles)
        imgs = images_in(el, doc.part)
        k = pindex[id(el)]
        if imgs:
            src = save_img(imgs[0])
            if pending_cap is not None and pending_cap["kind"] == "Fig." and not pending_cap.get("src"):
                pending_cap["src"] = src
                pending_cap = None
            else:
                pending_img = src
            if not text:
                continue
        if not text:
            continue
        low = style.lower()
        if low == "title":
            P.blocks.append({"type": "title", "html": html.escape(text)})
            continue
        if re.fullmatch(r"abstract[.:]?", text, re.I) or low == "abstract":
            P.blocks.append({"type": "h2", "html": "Abstract", "num": ""})
            P.sec = "Abs"
            if low == "abstract" and not re.fullmatch(r"abstract[.:]?", text, re.I):
                add(text, "p", k)
            continue
        m = re.match(r"heading (\d)", low)
        if m:
            level = int(m.group(1))
            title = re.sub(r"^\s*(\d+(\.\d+)*|[IVX]+)\.?\s+", "", text)
            if level == 1:
                if re.match(r"(acknowledg|references|bibliography)", title, re.I):
                    P.sec = "Ack" if title.lower().startswith("acknowl") else "Ref"
                    P.blocks.append({"type": "h2", "num": "", "html": html.escape(title)})
                else:
                    secn += 1
                    subn = 0
                    P.sec = str(secn)
                    P.blocks.append({"type": "h2", "num": P.sec, "html": html.escape(title)})
            elif level == 2:
                subn += 1
                P.sec = f"{max(secn, 1)}.{subn}"
                P.blocks.append({"type": "h3", "num": P.sec, "html": html.escape(title)})
            else:
                P.blocks.append({"type": "h3", "num": "", "html": html.escape(title)})
            continue
        if P.sec == "Ref":
            continue
        cm = CAPTION.match(text)
        # a caption has the Caption style, or a separator right after the number ("Figure 1." / "Table 2:"),
        # which tells it apart from body text such as "Table 1 lists ..."
        if cm and ("caption" in low or cm.group(3)):
            kind = "Table" if cm.group(1).lower().startswith("tab") else "Fig."
            num = cm.group(2)
            caption = text[cm.end():]
            cid = f"{'F' if kind == 'Fig.' else 'T'}{num}"
            P.counters[cid] = 0
            if kind == "Table" and pending_cap is not None and pending_cap["kind"] == "Table" and not pending_cap["num"]:
                blk = pending_cap                      # caption below an already-seen table
                P.add_prose(caption, "cap", cid)
                b = P.blocks.pop()
                blk.update({"num": num, "id": b["id"], "sents": b["sents"], "para": k})
                for s in blk["sents"]:
                    s["html"] = html.escape(s["tex"], quote=False)
                pending_cap = None
                continue
            b = add(caption, "cap", k, cid)
            b.update({"type": "float", "kind": kind, "num": num, "src": None})
            if kind == "Fig." and pending_img:
                b["src"] = pending_img
                pending_img = None
            else:
                pending_cap = b
            continue
        add(text, "li" if is_list(el) or "list" in low else "p", k)
    return P.blocks


if __name__ == "__main__":
    blocks = build(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else None)
    json.dump(blocks, open(sys.argv[2], "w"), ensure_ascii=False)
    print("blocks", len(blocks), "sentences", sum(len(b.get("sents", [])) for b in blocks))
