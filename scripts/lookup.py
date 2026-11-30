"""Print the current text of sentences by id, e.g. to fill the `after` field of a resolved note.

    python3 lookup.py paperproof_site/data.json I.5.3 I.5.4
    python3 lookup.py paperproof_site/data.json I.5        # every sentence of paragraph I.5

For a Word paper the paragraph index (`para`, used by apply_docx.py) is printed too; for a PDF,
the page.
"""
import json
import sys

blocks = json.load(open(sys.argv[1], encoding="utf-8"))
for q in sys.argv[2:]:
    hit = False
    for b in blocks:
        for s in b.get("sents", []):
            if s["id"] == q or s["id"].startswith(q + "."):
                hit = True
                where = f"\tpara={b['para']}" if "para" in b else (f"\tpage={b['page']}" if "page" in b else "")
                print(f"{s['id']}{where}\t{s['html']}")
    if not hit:
        print(f"{q}: not found", file=sys.stderr)
