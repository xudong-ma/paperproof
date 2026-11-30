"""Write sentence changes into a Word document as tracked changes (Track Changes).

    python3 apply_docx.py paper.docx changes.json out.docx [--author "PaperProof"]

changes.json is a list of
    {"para": 12, "old": "the sentence as it is now", "new": "the revised sentence"}
where ``para`` is the paragraph index from the page data (block field ``para``). Only the words
that differ are marked: deleted words as deletions, new words as insertions, so the author can
accept or reject each change in Word. The formatting of the surrounding text is kept.

Changes that cannot be located (the sentence was edited by hand meanwhile) are reported and
skipped; nothing else is touched.
"""
import argparse
import copy
import datetime
import difflib
import json
import re
import sys

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_id = [9000]


def next_id():
    _id[0] += 1
    return str(_id[0])


def text_runs(p):
    """Runs of the paragraph that carry visible text, in order, with their start offsets."""
    runs, pos = [], 0
    for r in p.iter(qn("w:r")):
        if any(a.tag in (qn("w:del"), qn("w:moveFrom")) for a in r.iterancestors()):
            continue
        ts = r.findall(qn("w:t"))
        if not ts:
            continue
        if len(ts) > 1:                       # merge several w:t into one, keeping the text
            ts[0].text = "".join(t.text or "" for t in ts)
            for t in ts[1:]:
                r.remove(t)
        t = ts[0]
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        runs.append([r, pos, len(t.text or "")])
        pos += len(t.text or "")
    return runs


def split_at(p, k):
    """Make sure a run boundary exists at character offset k of the paragraph."""
    for r, start, n in text_runs(p):
        if start < k < start + n:
            t = r.find(qn("w:t"))
            right = copy.deepcopy(r)
            right.find(qn("w:t")).text = t.text[k - start:]
            t.text = t.text[:k - start]
            r.addnext(right)
            return


def stamp(el, author, date):
    el.set(qn("w:id"), next_id())
    el.set(qn("w:author"), author)
    el.set(qn("w:date"), date)


def delete_range(p, a, b, author, date):
    """Mark characters [a, b) as a tracked deletion; return the last deleted wrapper (or None)."""
    split_at(p, a)
    split_at(p, b)
    last = None
    for r, start, n in text_runs(p):
        if start >= a and start + n <= b and n:
            d = etree.Element(qn("w:del"))
            stamp(d, author, date)
            r.addprevious(d)
            d.append(r)
            t = r.find(qn("w:t"))
            t.tag = qn("w:delText")
            last = d
    return last


def insert_at(p, k, text, author, date, after=None):
    """Insert text as a tracked insertion at offset k (or right after the element `after`)."""
    runs = text_runs(p)
    if not runs:
        return
    split_at(p, k)
    runs = text_runs(p)
    # formatting: copy the run that ends at k, else the one that starts there
    src = next((r for r, s, n in runs if s < k <= s + n), None)
    if src is None:
        src = next((r for r, s, n in runs if s >= k), runs[-1][0])
    new = copy.deepcopy(src)
    for child in list(new):
        if child.tag != qn("w:rPr"):
            new.remove(child)
    t = etree.SubElement(new, qn("w:t"))
    t.text = text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    ins = etree.Element(qn("w:ins"))
    stamp(ins, author, date)
    ins.append(new)
    if after is not None:
        after.addnext(ins)
        return
    nxt = next((r for r, s, n in runs if s >= k), None)
    if nxt is not None:
        anchor = nxt
        while anchor.getparent() is not p and anchor.getparent().tag in (qn("w:del"), qn("w:ins")):
            anchor = anchor.getparent()
        anchor.addprevious(ins)
    else:
        last = runs[-1][0]
        while last.getparent() is not p and last.getparent().tag in (qn("w:del"), qn("w:ins")):
            last = last.getparent()
        last.addnext(ins)


def tokens(s):
    return re.findall(r"\s+|[\w'’-]+|[^\w\s]", s)


def apply_change(p, old, new, author, date):
    full = "".join((r.find(qn("w:t")).text or "") for r, _, _ in text_runs(p))
    base = full.find(old)
    if base < 0:
        # tolerate differences in white space
        norm = lambda s: re.sub(r"\s+", " ", s)
        if norm(old) in norm(full) and norm(full) == full:
            base = full.find(norm(old))
            old = norm(old)
        if base < 0:
            return False
    A, B = tokens(old), tokens(new)
    offs = [0]
    for t in A:
        offs.append(offs[-1] + len(t))
    ops = difflib.SequenceMatcher(a=A, b=B, autojunk=False).get_opcodes()
    for tag, i1, i2, j1, j2 in reversed(ops):          # right to left keeps offsets valid
        if tag == "equal":
            continue
        a, b = base + offs[i1], base + offs[i2]
        ins_text = "".join(B[j1:j2])
        last = delete_range(p, a, b, author, date) if b > a else None
        if ins_text:
            insert_at(p, a, ins_text, author, date, after=last)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docx")
    ap.add_argument("changes")
    ap.add_argument("out")
    ap.add_argument("--author", default="PaperProof")
    a = ap.parse_args()
    doc = Document(a.docx)
    paras = [el for el in doc.element.body.iterchildren() if el.tag == qn("w:p")]
    date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    failed = 0
    for c in json.load(open(a.changes, encoding="utf-8")):
        p = paras[c["para"]] if 0 <= c["para"] < len(paras) else None
        if p is None or not apply_change(p, c["old"], c["new"], a.author, date):
            failed += 1
            print(f"not applied (paragraph {c['para']}): {c['old'][:70]!r}", file=sys.stderr)
    doc.save(a.out)
    print(f"wrote {a.out}: {len(json.load(open(a.changes))) - failed} changes tracked, {failed} not applied")


if __name__ == "__main__":
    main()
