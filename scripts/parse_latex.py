"""Parse a LaTeX paper into blocks of sentences for the PaperProof page.

Each prose block is split into sentences with stable ids (e.g. ``Abs.1.4``, ``I.4.3``,
``III-C.1.1``, ``F2.1.7`` for the 7th sentence of the Fig. 2 caption).  The original LaTeX of
every sentence is kept, so a comment on the page can be mapped back to the source.

Label and citation numbers are read from the ``.aux`` file of a compiled run, so compile the
paper once before building the page.

Usage (normally called through build_page.py):
    python3 parse_latex.py paper.tex paper.aux out.json [config.json]
"""
import json
import os
import re
import sys

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
LETTERS = "ABCDEFGHIJKLMNOP"
# abbreviations that end with a full stop but do not end a sentence
ABBR = ("e.g.", "i.e.", "Fig.", "Figs.", "et al.", "Eq.", "Eqs.", "vs.", "approx.", "cf.", "resp.",
        "Ref.", "Refs.", "Sec.", "No.", "Vol.", "etc.)")
UNNUMBERED = ("Acknowledgment", "Acknowledgments", "Acknowledgement", "Acknowledgements",
              "Appendix", "Declaration of competing interest", "Data availability",
              "CRediT authorship contribution statement")


def read_aux(path):
    labels, cites = {}, {}
    if not path or not os.path.exists(path):
        return labels, cites
    aux = open(path, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r"\\newlabel\{([^}]*)\}\{\{(.*?)\}\{", aux):
        labels[m.group(1)] = m.group(2).replace("\\mbox  {", "").replace("}", "").strip()
    for m in re.finditer(r"\\bibcite\{([^}]*)\}\{([^}]*)\}", aux):
        v = m.group(2)
        # natbib writes {num}{year}{{short}}{{long}}; keep the first field
        cites[m.group(1)] = re.sub(r"^\{?([^{}]*)\}?.*$", r"\1", v)
    return labels, cites


def protect_math(s):
    store = []

    def keep(m):
        store.append(m.group(0))
        return f"\u0000{len(store) - 1}\u0000"
    s = re.sub(r"\$[^$]+\$", keep, s)
    return s, store


class Parser:
    def __init__(self, labels, cites, macros, numbering="roman"):
        self.labels, self.cites = labels, cites
        # section numbering shown on the page and used in sentence ids:
        # "roman" (IEEE: I, II-A) or "arabic" (Elsevier, Springer: 1, 2.1)
        if numbering == "roman":
            self.secnum = lambda n: ROMAN[n - 1]
            self.subnum = lambda n, k: f"{ROMAN[n - 1]}-{LETTERS[k - 1]}"
        else:
            self.secnum = lambda n: str(n)
            self.subnum = lambda n, k: f"{n}.{k}"
        # user macros, e.g. {"ours": "MyNet"} turns \ours{} and \ours into MyNet
        self.macros = []
        for k, v in (macros or {}).items():
            self.macros.append((r"\\" + re.escape(k) + r"\{\}", v))
            self.macros.append((r"\\" + re.escape(k) + r"(?![A-Za-z])", v))
        self.blocks, self.counters, self.sec = [], {}, "0"

    # ---------- LaTeX prose -> HTML text, with $math$ kept for MathJax ----------
    def inline(self, s):
        L, C = self.labels, self.cites
        for a, b in self.macros:
            s = re.sub(a, lambda m, b=b: b, s)
        s = re.sub(r"\\IEEEPARstart\{(.)\}\{([^}]*)\}", lambda m: m.group(1) + m.group(2).lower(), s)
        s = re.sub(r"\\cite[pt]?\*?(?:\[[^]]*\])?\{([^}]*)\}",
                   lambda m: "[" + ", ".join(C.get(k.strip(), "?") for k in m.group(1).split(",")) + "]", s)
        s = re.sub(r"(Fig\.|Figs\.|Table|Section|Sec\.|Eq\.|Algorithm|Appendix)~\\(?:eq)?ref\{([^}]*)\}",
                   lambda m: m.group(1) + " " + L.get(m.group(2), "?"), s)
        s = re.sub(r"\\eqref\{([^}]*)\}", lambda m: "(" + L.get(m.group(1), "?") + ")", s)
        s = re.sub(r"\\(?:c|auto)?ref\{([^}]*)\}", lambda m: L.get(m.group(1), "?"), s)
        s = re.sub(r"\\ding\{1(\d\d)\}", lambda m: "①②③④⑤⑥⑦⑧⑨⑩"[int(m.group(1)) - 72]
                   if 72 <= int(m.group(1)) <= 81 else "", s)
        s = re.sub(r"\\url\{([^}]*)\}", r"\1", s)
        s = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", s)
        s = re.sub(r"\\footnote\{[^{}]*\}", "", s)
        s, store = protect_math(s)
        s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        for cmd, tag in [("emph", "em"), ("textit", "em"), ("textbf", "b"), ("texttt", "code")]:
            s = re.sub(r"\\" + cmd + r"\{([^{}]*)\}", rf"<{tag}>\1</{tag}>", s)
        # \ph{...}: placeholder text the authors still have to fill in, shown highlighted
        s = re.sub(r"\\ph\{([^{}]*)\}", r'<span class="ph">\1</span>', s)
        s = re.sub(r"\\texorpdfstring\{([^{}]*)\}\{[^{}]*\}", r"\1", s)
        s = (s.replace("\\,", "\u2009").replace("~", "\u00a0").replace("---", "—").replace("--", "–")
              .replace("\\%", "%").replace("\\&amp;", "&amp;").replace("``", "“").replace("''", "”")
              .replace("\\ ", " ").replace("\\textmu", "µ").replace("\\_", "_").replace("\\#", "#"))
        s = re.sub(r"\\textsuperscript\{([^}]*)\}", r"<sup>\1</sup>", s)
        s = re.sub(r"\\textsubscript\{([^}]*)\}", r"<sub>\1</sub>", s)
        s = re.sub(r"\\[a-zA-Z]+\*?", "", s).replace("{", "").replace("}", "")
        s = re.sub(r"\s+", " ", s).strip()
        s = re.sub("\u0000(\\d+)\u0000", lambda m: store[int(m.group(1))].replace("&", "&amp;")
                   .replace("<", "&lt;").replace(">", "&gt;"), s)
        return s

    @staticmethod
    def split_sentences(raw):
        """Split LaTeX prose into sentences, keeping the raw LaTeX of each."""
        s, store = protect_math(raw)
        parts, start = [], 0
        for m in re.finditer(r"(?<=[.?!])(\)?)\s+(?=[A-Z\\(\[]|\u0000)", s):
            cut = m.start() + len(m.group(1))
            prev = s[start:cut]
            if any(prev.rstrip().endswith(a) for a in ABBR):
                continue
            parts.append(s[start:cut])
            start = m.end()
        parts.append(s[start:])
        back = lambda t: re.sub("\u0000(\\d+)\u0000", lambda m: store[int(m.group(1))], t)
        return [back(p).strip() for p in parts if p.strip()]

    def add_prose(self, raw, kind="p", sec_id=None):
        key = sec_id or self.sec
        self.counters[key] = self.counters.get(key, 0) + 1
        pid = f"{key}.{self.counters[key]}"
        sents = [{"id": f"{pid}.{k + 1}", "html": self.inline(x), "tex": x}
                 for k, x in enumerate(self.split_sentences(raw))]
        self.blocks.append({"type": kind, "id": pid, "sents": sents})

    @staticmethod
    def braced(text, start):
        """Return the content of the brace group whose opening brace is at text[start-1]."""
        d, out = 0, ""
        for ch in text[start:]:
            if ch == "{":
                d += 1
            if ch == "}":
                if d == 0:
                    break
                d -= 1
            out += ch
        return out

    # ---------- whole document ----------
    def parse(self, tex):
        b0 = tex.index("\\begin{document}")
        ends = [tex.find(k, b0) for k in ("\\bibliographystyle", "\\bibliography{", "\\printbibliography",
                                          "\\begin{thebibliography}", "\\end{document}")]
        body = tex[b0:min(e for e in ends if e > 0)]
        body = re.sub(r"(?<!\\)%.*", "", body)

        # the title may be set in the preamble (article) or after \begin{document} (IEEEtran)
        src = body if re.search(r"\\title(?:\[[^]]*\])?\{", body) else re.sub(r"(?<!\\)%.*", "", tex[:b0])
        t = re.search(r"\\title(?:\[[^]]*\])?\{", src)
        if t:
            self.blocks.append({"type": "title", "html": self.inline(self.braced(src, t.end()))})
        ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", body, re.S)
        if ab:
            self.blocks.append({"type": "h2", "html": "Abstract", "num": ""})
            self.sec = "Abs"
            self.add_prose(ab.group(1))
            main = body[ab.end():]
        else:
            main = body[body.find("\\maketitle") + 10 if "\\maketitle" in body else 0:]
        main = re.sub(r"\\begin\{(IEEEkeywords|keyword|keywords|highlights)\}.*?\\end\{\1\}", "", main, flags=re.S)
        main = re.sub(r"\\begin\{frontmatter\}|\\end\{frontmatter\}|\\maketitle", "", main)

        tok = re.compile(r"\\((?:sub){0,2})section\*?(?:\[[^]]*\])?\{"
                         r"|\\begin\{(figure\*?|table\*?|equation\*?|align\*?|itemize|enumerate)\}(.*?)\\end\{\2\}"
                         r"|\n\s*\n", re.S)
        secn = subn = 0
        pos = 0
        for m in tok.finditer(main):
            if m.start() < pos:          # inside a section title already consumed
                continue
            self.flush(main[pos:m.start()])
            pos = m.end()
            if m.group(1) is not None:
                title = self.braced(main, m.end())
                pos = m.end() + len(title) + 1
                depth = len(m.group(1)) // 3
                if depth == 0:
                    if title.strip() in UNNUMBERED:
                        lab = ""
                        self.sec = "Ack" if title.startswith("Acknowl") else re.sub(r"[^A-Za-z]", "", title)[:6]
                    else:
                        secn += 1
                        lab = self.sec = self.secnum(secn)
                    subn = 0
                    self.blocks.append({"type": "h2", "num": lab, "html": self.inline(title)})
                elif depth == 1:
                    subn += 1
                    self.sec = self.subnum(max(secn, 1), subn)
                    self.blocks.append({"type": "h3", "num": self.sec, "html": self.inline(title)})
                else:
                    self.blocks.append({"type": "h3", "num": "", "html": self.inline(title)})
            elif m.group(2):
                self.environment(m.group(2), m.group(3))
        self.flush(main[pos:])
        return self.blocks

    def flush(self, chunk):
        chunk = re.sub(r"\\label\{[^}]*\}", "", chunk).strip()
        if chunk and re.search(r"[A-Za-z]", chunk):
            self.add_prose(chunk)

    def environment(self, env, inner):
        L = self.labels
        if env.startswith(("equation", "align")):
            lab = re.search(r"\\label\{([^}]*)\}", inner)
            eq = re.sub(r"\\label\{[^}]*\}", "", inner).strip()
            if env.startswith("align"):
                eq = "\\begin{aligned}" + eq + "\\end{aligned}"
            num = L.get(lab.group(1), "") if lab else ""
            self.blocks.append({"type": "eq", "id": f"{self.sec}.eq{num}", "tex": eq, "num": num})
        elif env in ("itemize", "enumerate"):
            for it in [i.strip() for i in re.split(r"\\item", inner) if i.strip()]:
                self.add_prose(it, "li")
        else:
            lab = re.search(r"\\label\{([^}]*)\}", inner)
            num = L.get(lab.group(1), "") if lab else ""
            img = re.search(r"\\includegraphics(?:\[[^]]*\])?\{([^}]*)\}", inner)
            cap = re.search(r"\\caption(?:\[[^]]*\])?\{", inner)
            capraw = self.braced(inner, cap.end()) if cap else ""
            kind = "Fig." if env.startswith("figure") else "Table"
            cid = f"{'F' if kind == 'Fig.' else 'T'}{num}"
            self.counters[cid] = 0
            self.add_prose(capraw, "cap", cid)
            blk = self.blocks.pop()
            blk.update({"type": "float", "kind": kind, "num": num, "src": img.group(1) if img else None})
            if env.startswith("table"):
                tab = re.search(r"\\begin\{tabular[x*]?\}(?:\{[^}]*\})?\{[^}]*\}(.*?)\\end\{tabular[x*]?\}", inner, re.S)
                if tab:
                    blk["table"] = self.table(tab.group(1))
            self.blocks.append(blk)

    def table(self, tab):
        rows = []
        for r in re.split(r"\\\\", tab):
            r = re.sub(r"\\(toprule|midrule|bottomrule|hline)|\\cmidrule(\([^)]*\))?\{[^}]*\}|\\cline\{[^}]*\}", "", r).strip()
            if not r:
                continue
            cells = []
            for c in r.split("&"):
                mc = re.match(r"\s*\\multicolumn\{(\d+)\}\{[^}]*\}\{(.*)\}\s*$", c, re.S)
                if mc:
                    cells.append({"t": self.inline(mc.group(2)), "span": int(mc.group(1))})
                else:
                    cells.append({"t": self.inline(c.replace("{\\scriptsize", "{")), "span": 1})
            rows.append(cells)
        return rows


def build(tex_path, aux_path, macros=None, numbering=None):
    labels, cites = read_aux(aux_path)
    tex = open(tex_path, encoding="utf-8").read()
    if numbering is None:     # IEEE papers use roman section numbers, most other classes arabic
        numbering = "roman" if re.search(r"\\documentclass(\[[^]]*\])?\{IEEEtran\}", tex) else "arabic"
    return Parser(labels, cites, macros, numbering).parse(tex)


if __name__ == "__main__":
    cfg = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else {}
    blocks = build(sys.argv[1], sys.argv[2], cfg.get("macros"), cfg.get("numbering"))
    json.dump(blocks, open(sys.argv[3], "w"), ensure_ascii=False)
    print("blocks", len(blocks), "sentences", sum(len(b.get("sents", [])) for b in blocks))
