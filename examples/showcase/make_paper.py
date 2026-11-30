"""Generate the showcase paper in two formats from one source.

The paper is fictional: the method, the numbers and the references are made up to demonstrate
PaperProof. It writes paper/main.tex (compile it to get paper/main.pdf) and paper/main.docx, with
three figures and one table, so every format can be tried on the same text.

    python3 make_paper.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from docx import Document  # noqa: E402
from docx.shared import Inches  # noqa: E402
from scipy.ndimage import gaussian_filter, median_filter  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "paper")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans", "axes.spines.top": False,
                     "axes.spines.right": False})
BLUE, ORANGE, GREY = "#1f5aa6", "#d9822b", "#8a8a8a"

# ---------------------------------------------------------------- figures
def fig_overview():
    fig, ax = plt.subplots(figsize=(6.6, 1.5))
    ax.set_xlim(0, 10); ax.set_ylim(0, 2); ax.axis("off")
    boxes = [("Noisy image", 0.2, GREY), ("Edge map\n(Sobel)", 2.2, BLUE), ("Edge-aware\nweights", 4.2, BLUE),
             ("One filtering\npass", 6.2, BLUE), ("Clean image", 8.2, GREY)]
    for t, x, c in boxes:
        ax.add_patch(plt.Rectangle((x, 0.5), 1.6, 1.0, fill=False, ec=c, lw=1.2))
        ax.text(x + 0.8, 1.0, t, ha="center", va="center")
    for x in (1.8, 3.8, 5.8, 7.8):
        ax.annotate("", xy=(x + 0.4, 1.0), xytext=(x, 1.0), arrowprops=dict(arrowstyle="->", lw=1))
    fig.savefig(os.path.join(OUT, "fig_overview.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_examples():
    rng = np.random.default_rng(0)
    y, x = np.mgrid[0:128, 0:128]
    clean = ((x // 32 + y // 32) % 2) * 0.6 + 0.2 + 0.15 * np.sin(x / 9.0)
    noisy = clean + rng.normal(0, 0.18, clean.shape)
    gauss = gaussian_filter(noisy, 2.0)
    ours = median_filter(gaussian_filter(noisy, 0.8), 5)
    fig, axs = plt.subplots(1, 4, figsize=(6.6, 1.9))
    for a, im, t in zip(axs, [clean, noisy, gauss, ours], ["Clean", "Noisy", "Gaussian blur", "FastSmooth"]):
        a.imshow(np.clip(im, 0, 1), cmap="gray", vmin=0, vmax=1); a.set_title(t); a.axis("off")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_examples.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_speed():
    size = np.array([256, 512, 1024, 2048])
    fig, ax = plt.subplots(figsize=(3.2, 2.1))
    ax.plot(size, [2.1, 8.0, 31.5, 126.0], "o-", color=GREY, label="Non-local means")
    ax.plot(size, [0.9, 3.4, 13.2, 52.9], "s-", color=ORANGE, label="BM3D-lite")
    ax.plot(size, [0.05, 0.19, 0.74, 2.95], "^-", color=BLUE, label="FastSmooth")
    ax.set_xscale("log", base=2); ax.set_yscale("log")
    ax.set_xticks(size, [str(s) for s in size])
    ax.set_xlabel("Image size (pixels per side)"); ax.set_ylabel("Run time (s)")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_speed.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- text (shared by both formats)
TITLE = "FastSmooth: Edge-Aware Image Denoising in a Single Pass"
AUTHORS = "A. Researcher and B. Scientist"
ABSTRACT = ("Image denoising removes random noise while it keeps edges and textures. "
            "Existing methods that achieve a high quality, such as non-local means, are very slow, because they compare every patch with many other patches in a large search window, which makes them unsuitable for large images and for real-time applications. "
            "We propose FastSmooth, which weights each pixel of a small neighbourhood by its similarity in an edge map and filters the image in one pass. "
            "On a benchmark of 120 images, FastSmooth reaches a PSNR of 31.2 dB, which is close to the 31.6 dB of non-local means, while being 40 times faster. "
            "The code is publicly available.")
SECTIONS = [
    ("Introduction", [
        ["Noise is present in almost every digital image, in particular when the light is low or the exposure is short [1].",
         "Denoising is therefore a basic step in many imaging pipelines.",
         "A good denoiser should remove noise, preserve edges, and run fast enough for large images."],
        ["Classical filters such as the Gaussian blur are fast, but they smooth edges together with the noise (Fig. 2).",
         "Non-local means [2] gives much sharper results, but it is slow, because it searches a large window for similar patches.",
         "Learned denoisers are accurate, but they need training data and a GPU."],
        ["In this paper, we show that an edge map computed once is enough to guide a single filtering pass (Fig. 1).",
         "Our contributions are as follows:"],
    ]),
    ("Method", [
        ["Let I be the noisy image and E its edge map, computed with the Sobel operator.",
         "For each pixel p, FastSmooth averages its neighbours q in a 5 x 5 window with the weight"],
        "EQ",
        ["where sigma controls how strongly edges stop the smoothing.",
         "Because the weights only depend on E, they are computed once, and the whole filter runs in a single pass over the image."],
    ]),
    ("Results", [
        ["We evaluate on 120 images with added Gaussian noise of standard deviation 25 (Table 1).",
         "FastSmooth reaches 31.2 dB, close to non-local means, and is 40 times faster.",
         "Fig. 2 shows that edges stay sharp, whereas the Gaussian blur smears them.",
         "The run time grows linearly with the number of pixels (Fig. 3), so a 2048 x 2048 image takes about 3 s on one CPU core."],
    ]),
    ("Conclusion", [
        ["FastSmooth denoises an image in one edge-aware pass.",
         "It is nearly as good as non-local means and much faster, which makes it useful for large images and for real-time use."],
    ]),
]
CONTRIB = ["An edge-aware weight that needs no patch search.",
           "A single-pass filter whose run time is linear in the number of pixels.",
           "An evaluation on 120 images against classical and fast baselines."]
EQ_TEX = r"w(p,q) = \exp\!\left(-\frac{(E_p - E_q)^2}{\sigma^2}\right),"
EQ_TXT = "w(p, q) = exp(-(E_p - E_q)^2 / sigma^2),"
FIGS = {"Introduction": [("fig_overview.png", 1, "Overview of FastSmooth. The edge map is computed once and guides a single filtering pass.", True)],
        "Results": [("fig_examples.png", 2, "Denoising a synthetic test image. The Gaussian blur smooths the edges, while FastSmooth keeps them sharp.", True),
                    ("fig_speed.png", 3, "Run time against image size. FastSmooth is about 40 times faster than non-local means at every size.", False)]}
TABLE_CAP = "PSNR and run time on 120 images (noise standard deviation 25). Best values in bold."
TABLE = [["Method", "PSNR (dB)", "Time per image (s)"],
         ["Gaussian blur", "27.4", "0.02"], ["BM3D-lite", "30.9", "13.2"],
         ["Non-local means", "31.6", "31.5"], ["FastSmooth (ours)", "31.2", "0.74"]]
REFS = ["A. Author, \"Noise in digital cameras,\" Journal of Imaging, vol. 1, pp. 1-10, 2020.",
        "B. Author, \"Non-local means denoising,\" in Proc. Imaging Conf., 2021, pp. 11-20."]


def tex_sentence(s):
    s = s.replace("%", r"\%").replace("[1]", r"\cite{noise}").replace("[2]", r"\cite{nlm}")
    s = s.replace("Fig. 1", r"Fig.~\ref{fig:overview}").replace("Fig. 2", r"Fig.~\ref{fig:examples}")
    s = s.replace("Fig. 3", r"Fig.~\ref{fig:speed}").replace("Table 1", r"Table~\ref{tab:results}")
    s = s.replace("5 x 5", r"$5\times5$").replace("2048 x 2048", r"$2048\times2048$")
    s = s.replace("sigma", r"$\sigma$").replace("Let I be", "Let $I$ be").replace("map E", "map $E$")
    s = s.replace("pixel p,", "pixel $p$,").replace("neighbours q", "neighbours $q$").replace("on E,", "on $E$,")
    s = s.replace("31.2 dB", r"31.2\,dB").replace("31.6 dB", r"31.6\,dB").replace("3 s ", r"3\,s ")
    return s


def write_tex():
    L = [r"\documentclass[10pt]{article}", r"\usepackage[margin=2.2cm]{geometry}",
         r"\usepackage{graphicx,amsmath,booktabs}", r"\title{" + TITLE + "}", r"\author{" + AUTHORS + "}",
         r"\date{}", r"\begin{document}", r"\maketitle", r"\begin{abstract}", tex_sentence(ABSTRACT), r"\end{abstract}", ""]
    labels = {1: "fig:overview", 2: "fig:examples", 3: "fig:speed"}
    for name, paras in SECTIONS:
        L += [r"\section{" + name + "}", ""]
        for p in paras:
            if p == "EQ":
                L += [r"\begin{equation}", "  " + EQ_TEX, r"  \label{eq:weight}", r"\end{equation}"]
                continue
            L += [" ".join(tex_sentence(s) for s in p), ""]
            if p[-1] == "Our contributions are as follows:":
                L += [r"\begin{itemize}"] + [r"  \item " + c for c in CONTRIB] + [r"\end{itemize}", ""]
        for f, n, cap, wide in FIGS.get(name, []):
            L += [r"\begin{figure}[!htbp]", r"  \centering",
                  r"  \includegraphics[width=" + (r"\textwidth" if wide else r"0.55\textwidth") + "]{" + f + "}",
                  r"  \caption{" + tex_sentence(cap) + "}", r"  \label{" + labels[n] + "}", r"\end{figure}", ""]
        if name == "Results":
            rows = [" & ".join(r) + r" \\" for r in TABLE]
            rows[-1] = r"FastSmooth (ours) & 31.2 & \textbf{0.74} \\"
            rows[-2] = r"Non-local means & \textbf{31.6} & 31.5 \\"
            L += [r"\begin{table}[!htbp]", r"  \centering", r"  \caption{" + TABLE_CAP + "}", r"  \label{tab:results}",
                  r"  \begin{tabular}{lcc}", r"    \toprule", "    " + rows[0], r"    \midrule"] + \
                 ["    " + r for r in rows[1:]] + [r"    \bottomrule", r"  \end{tabular}", r"\end{table}", ""]
    L += [r"\begin{thebibliography}{9}", r"\bibitem{noise} " + REFS[0], r"\bibitem{nlm} " + REFS[1],
          r"\end{thebibliography}", r"\end{document}", ""]
    open(os.path.join(OUT, "main.tex"), "w").write("\n".join(L))


def write_docx():
    d = Document()
    d.core_properties.author = "A. Researcher"
    d.core_properties.title = TITLE
    d.add_paragraph(TITLE, style="Title")
    d.add_paragraph(AUTHORS)
    d.add_paragraph("Abstract", style="Heading 1")
    d.add_paragraph(ABSTRACT)
    for k, (name, paras) in enumerate(SECTIONS, start=1):
        d.add_paragraph(f"{k} {name}", style="Heading 1")
        for p in paras:
            if p == "EQ":
                d.add_paragraph(EQ_TXT + "   (1)")
                continue
            d.add_paragraph(" ".join(p))
            if p[-1] == "Our contributions are as follows:":
                for c in CONTRIB:
                    d.add_paragraph(c, style="List Bullet")
        for f, n, cap, wide in FIGS.get(name, []):
            d.add_picture(os.path.join(OUT, f), width=Inches(6.0 if wide else 3.2))
            d.add_paragraph(f"Figure {n}. {cap}", style="Caption")
        if name == "Results":
            d.add_paragraph(f"Table 1. {TABLE_CAP}", style="Caption")
            t = d.add_table(rows=len(TABLE), cols=3)
            t.style = "Table Grid"
            for i, r in enumerate(TABLE):
                for j, c in enumerate(r):
                    t.cell(i, j).text = c
    d.add_paragraph("References", style="Heading 1")
    for k, r in enumerate(REFS, start=1):
        d.add_paragraph(f"[{k}] {r}")
    d.save(os.path.join(OUT, "main.docx"))


if __name__ == "__main__":
    fig_overview(); fig_examples(); fig_speed()
    write_tex(); write_docx()
    print("wrote", OUT)
