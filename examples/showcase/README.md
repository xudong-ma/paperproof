# Showcase: one review round

A short, **fictional** paper (method, numbers and references are made up) is reviewed with
PaperProof in all three formats. The author leaves five comments; Claude revises the paper in one
round.

## The paper

| format | file |
|---|---|
| LaTeX | [`paper/main.tex`](paper/main.tex) (+ three figures) |
| PDF | [`paper/main.pdf`](paper/main.pdf) |
| Word | [`paper/main.docx`](paper/main.docx) |

All three are generated from one source by [`make_paper.py`](make_paper.py).

## The author's comments

| sentence | comment or edit |
|---|---|
| Abstract: *"Existing methods that achieve a high quality, … for real-time applications."* | Too long. Split it and say the problem plainly. |
| Abstract: *"… FastSmooth reaches a PSNR of 31.2 dB, which is close to the 31.6 dB of non-local means, while being 40 times faster."* | Edited the wording; *"Check the speed-up against Table 1."* |
| Introduction: *"Learned denoisers are accurate, but they need training data and a GPU."* | So what? Link this to why we need a fast classical filter. |
| Fig. 2 caption: *"Denoising a synthetic test image."* | Give the noise level used in this figure. |
| Conclusion: *"It is nearly as good as non-local means and much faster, …"* | Edited the wording. |

![Review page with comments](../../docs/page_comments.png)

## What came back

**The Resolved log** on the page: for every comment, the original sentence, the comment, what Claude
did and why, and the sentence as it is now. Note the second item: checking the speed-up against
Table 1 (31.5 s / 0.74 s = 42.6) changed "40 times" to "more than 40 times" in the abstract, in
Section 3 and in the Fig. 3 caption, so the paper stays consistent.

![Resolved log](../../docs/page_resolved.png)

**LaTeX** — the revised source [`output/latex/main_revised.tex`](output/latex/main_revised.tex), its
PDF, and a marked-up PDF of all changes made with latexdiff
([`output/latex/main_diff.pdf`](output/latex/main_diff.pdf)):

![latexdiff of the round](../../docs/latex_diff.png)

**Word** — [`output/word/main_revised_tracked.docx`](output/word/main_revised_tracked.docx): every
change is a tracked change, ready to accept or reject in Word:

![Tracked changes in Word](../../docs/word_tracked.png)

**PDF** — comment-only, so the round returns a revision list:
[`output/pdf/revision_list.md`](output/pdf/revision_list.md).

The review pages themselves are in [`output/pages/`](output/pages/) (open `index.html` in a browser):
`comments/` and `resolved/` for the LaTeX paper, `word/` and `pdf/` for the other two formats.

## Rebuild

```bash
pip install pymupdf pillow python-docx lxml matplotlib scipy
python3 make_paper.py
(cd paper && latexmk -pdf main.tex)
python3 run_example.py          # latexdiff is optional
```

The revisions are frozen in [`run_example.py`](run_example.py), so the example rebuilds without
Claude.
