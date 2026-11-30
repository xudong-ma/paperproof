"""Reproduce the showcase: one review round on the example paper, in all three formats.

The comments below are what an author might write on the page; the revisions are what Claude
returned in that round (written by Claude following SKILL.md, then frozen here so the example can be
rebuilt without Claude). Everything about the paper is fictional.

    python3 make_paper.py && (cd paper && latexmk -pdf main.tex)
    python3 run_example.py

Outputs (in output/):
    pages/comments/   the review page with the author's comments           (LaTeX paper)
    pages/resolved/   the page after the round, with the Resolved log      (LaTeX paper)
    pages/word/, pages/pdf/   the same comments on the Word and PDF versions
    latex/main_revised.tex, main_revised.pdf, main_diff.pdf (latexdiff)
    word/main_revised_tracked.docx  (every change is a tracked change)
    pdf/revision_list.md            (PDF is comment-only)
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from make_paper import tex_sentence  # noqa: E402

PAPER, OUT = os.path.join(HERE, "paper"), os.path.join(HERE, "output")
BUILD = [sys.executable, os.path.join(ROOT, "scripts", "build_page.py")]
NOW = "2026-11-29T21:00:00Z"

# ------------------------------------------------------------------ the author's comments
COMMENTS = [
    {"sentence": "Existing methods that achieve a high quality, such as non-local means, are very slow, because they compare every patch with many other patches in a large search window, which makes them unsuitable for large images and for real-time applications.",
     "text": "Too long. Split it and say the problem plainly.", "edit": ""},
    {"sentence": "On a benchmark of 120 images, FastSmooth reaches a PSNR of 31.2 dB, which is close to the 31.6 dB of non-local means, while being 40 times faster.",
     "text": "Check the speed-up against Table 1.",
     "edit": "On a benchmark of 120 images, FastSmooth reaches a PSNR of 31.2 dB, close to the 31.6 dB of non-local means, and is 40 times faster."},
    {"sentence": "Learned denoisers are accurate, but they need training data and a GPU.",
     "text": "So what? Link this to why we need a fast classical filter.", "edit": ""},
    {"sentence": "Denoising a synthetic test image.",
     "text": "Give the noise level used in this figure.", "edit": ""},
    {"sentence": "It is nearly as good as non-local means and much faster, which makes it useful for large images and for real-time use.",
     "text": "",
     "edit": "It is almost as accurate as non-local means and much faster, so it suits large images and real-time use."},
]

# ------------------------------------------------------------------ Claude's revisions for this round
# (old sentence, new sentence); several comments led to more than one change, for consistency
REVISIONS = [
    {"for": 0, "section": "Abstract",
     "changes": [(COMMENTS[0]["sentence"],
                  "High-quality methods such as non-local means are slow. They compare every patch with many others in a large search window, so they are impractical for large images and real-time use.")],
     "reply": "Split into two sentences: the first states the problem (slow), the second gives the reason and the consequence."},
    {"for": 1, "section": "Abstract",
     "changes": [(COMMENTS[1]["sentence"],
                  "On a benchmark of 120 images, FastSmooth reaches a PSNR of 31.2 dB, close to the 31.6 dB of non-local means, and is more than 40 times faster."),
                 ("FastSmooth reaches 31.2 dB, close to non-local means, and is 40 times faster.",
                  "FastSmooth reaches 31.2 dB, 0.4 dB below non-local means, and is more than 40 times faster."),
                 ("FastSmooth is about 40 times faster than non-local means at every size.",
                  "FastSmooth is more than 40 times faster than non-local means at every size.")],
     "reply": "Adopted your edit. Table 1 gives 31.5 s / 0.74 s = 42.6 times (Fig. 3: 42-43 times at every size), so \"40 times\" became \"more than 40 times\" here, in Section 3 and in the Fig. 3 caption."},
    {"for": 2, "section": "1. Introduction",
     "changes": [(COMMENTS[2]["sentence"],
                  "Learned denoisers are accurate, but they need training data and a GPU, which are often not available where the images are taken.")],
     "reply": "Added the consequence, which leads to the next paragraph (a fast filter without training). Check that this matches your intent."},
    {"for": 3, "section": "Fig. 2 caption",
     "changes": [(COMMENTS[3]["sentence"],
                  "Denoising a synthetic test image (Gaussian noise with a standard deviation of 0.18 on a 0-1 intensity scale).")],
     "reply": "Added the noise level used to make the figure (0.18 on a 0-1 scale)."},
    {"for": 4, "section": "4. Conclusion",
     "changes": [(COMMENTS[4]["sentence"],
                  "It is almost as accurate as non-local means (0.4 dB lower) and more than 40 times faster, so it suits large images and real-time use.")],
     "reply": "Adopted your edit and gave the numbers, consistent with the abstract (0.4 dB lower, more than 40 times faster)."},
]


def run(cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def sid_map(site):
    """sentence text -> (sid, block) in a built page"""
    blocks = json.load(open(os.path.join(site, "data.json"), encoding="utf-8"))
    m = {}
    for b in blocks:
        for s in b.get("sents", []):
            m.setdefault(s["tex"], (s["id"], b))
            m.setdefault(s["html"], (s["id"], b))
    return m


def notes_for(site):
    m = sid_map(site)
    notes = {}
    for c in COMMENTS:
        sid, _ = m[c["sentence"]] if c["sentence"] in m else m[tex_sentence(c["sentence"])]
        notes[sid] = {"sid": sid, "sentence": c["sentence"], "tex": c["sentence"], "text": c["text"],
                      "edit": c["edit"], "updatedAt": NOW}
    return notes


def build(paper, out, sample=None, figs=True):
    cmd = BUILD + [paper, "--out", out]
    if sample is not None:
        p = os.path.join(OUT, "_sample.json")
        json.dump(sample, open(p, "w"), ensure_ascii=False)
        cmd += ["--sample", p]
    run(cmd, stdout=subprocess.DEVNULL)


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    for d in ("pages", "latex", "word", "pdf"):
        os.makedirs(os.path.join(OUT, d))
    tex, docx, pdf = (os.path.join(PAPER, f) for f in ("main.tex", "main.docx", "main.pdf"))

    # 1. the review pages with the author's comments, for the three formats
    pages = {"comments": tex, "word": docx, "pdf": pdf}
    for name, paper in pages.items():
        site = os.path.join(OUT, "pages", name)
        build(paper, site)
        build(paper, site, {"notes": notes_for(site), "resolved": [], "meta": {}})

    # 2. LaTeX: apply the revisions to the source, compile, and make a latexdiff PDF
    src = open(tex, encoding="utf-8").read()
    for r in REVISIONS:
        for old, new in r["changes"]:
            o, n = tex_sentence(old), tex_sentence(new)
            assert src.count(o) == 1, o
            src = src.replace(o, n)
    lat = os.path.join(OUT, "latex")
    open(os.path.join(lat, "main_revised.tex"), "w", encoding="utf-8").write(src)
    for f in os.listdir(PAPER):
        if f.endswith(".png"):
            shutil.copy(os.path.join(PAPER, f), lat)
    for tool in ("latexdiff", "latexdiff-so"):            # a marked-up PDF of the changes, if available
        if shutil.which(tool):
            with open(os.path.join(lat, "main_diff.tex"), "w") as fh:
                if subprocess.run([tool, tex, os.path.join(lat, "main_revised.tex")], stdout=fh,
                                  stderr=subprocess.DEVNULL).returncode == 0:
                    break
            os.remove(os.path.join(lat, "main_diff.tex"))
    for f in ("main_revised.tex", "main_diff.tex"):
        if os.path.exists(os.path.join(lat, f)):
            subprocess.run(["latexmk", "-pdf", "-interaction=nonstopmode", f], cwd=lat, stdout=subprocess.DEVNULL)
    run(["latexmk", "-c"], cwd=lat, stdout=subprocess.DEVNULL)
    for f in os.listdir(lat):
        if f.endswith(".png") or f == "main_diff.tex":
            os.remove(os.path.join(lat, f))

    # 3. the page after the round: rebuilt from the revised source, with the Resolved log
    site = os.path.join(OUT, "pages", "resolved")
    shutil.copy(os.path.join(lat, "main_revised.tex"), os.path.join(PAPER, "_revised.tex"))
    shutil.copy(os.path.join(PAPER, "main.aux"), os.path.join(PAPER, "_revised.aux"))
    build(os.path.join(PAPER, "_revised.tex"), site)
    before = notes_for(os.path.join(OUT, "pages", "comments"))
    after_map = {v: k for k, (v, _) in sid_map(site).items()}
    resolved = []
    for r in REVISIONS:
        c = COMMENTS[r["for"]]
        sid = next(k for k, v in before.items() if v["sentence"] == c["sentence"])
        new_first = r["changes"][0][1]
        resolved.append({"sid": sid, "section": r["section"], "sentence": c["sentence"], "text": c["text"],
                         "edit": c["edit"], "reply": r["reply"],
                         "after": " ".join(n for _, n in r["changes"]) if len(r["changes"]) > 1 else new_first,
                         "resolvedAt": NOW})
    build(os.path.join(PAPER, "_revised.tex"), site, {"notes": {}, "resolved": resolved, "meta": {}})
    for f in ("_revised.tex", "_revised.aux"):
        os.remove(os.path.join(PAPER, f))

    # 4. Word: the same revisions as tracked changes
    m = sid_map(os.path.join(OUT, "pages", "word"))
    changes = []
    for r in REVISIONS:
        for old, new in r["changes"]:
            changes.append({"para": m[old][1]["para"], "old": old, "new": new})
    cj = os.path.join(OUT, "word", "changes.json")
    json.dump(changes, open(cj, "w"), indent=1, ensure_ascii=False)
    run([sys.executable, os.path.join(ROOT, "scripts", "apply_docx.py"), docx, cj,
         os.path.join(OUT, "word", "main_revised_tracked.docx"), "--author", "Claude"])

    # 5. PDF: comment-only, so the round produces a revision list
    m = sid_map(os.path.join(OUT, "pages", "pdf"))
    L = ["# Revision list", "",
         "PDF papers are comment-only, so PaperProof returns the revisions as a list to apply to the source.", "",
         "| id | page | original | revised | why |", "|---|---|---|---|---|"]
    for r in REVISIONS:
        for k, (old, new) in enumerate(r["changes"]):
            sid, b = m[old]
            why = r["reply"] if k == 0 else "Consistency with the change above."
            L.append(f"| {sid} | {b.get('page', '')} | {old} | {new} | {why} |")
    open(os.path.join(OUT, "pdf", "revision_list.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    os.remove(os.path.join(OUT, "_sample.json"))
    print("done:", OUT)


if __name__ == "__main__":
    main()
