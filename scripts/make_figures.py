#!/usr/bin/env python3
"""Regenerate the example images in examples/ and the figures in docs/.

    python3 scripts/make_figures.py
"""
import itertools
import subprocess
import sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from letter_similarity import compare, prepare, synth  # noqa: E402
from letter_similarity import preprocess as P  # noqa: E402
from letter_similarity.metrics import MEASURES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS, EX = ROOT / "docs", ROOT / "examples"
DOCS.mkdir(exist_ok=True)


def run(*args):
    subprocess.run([sys.executable, "-m", "letter_similarity.cli", *map(str, args)], check=True, cwd=ROOT)


# Example images: letter A by three hands, four samples each.
run("demo", "--letter", "A", "--samples", "4", "--out", EX / "A")

# Pairwise comparisons and the matrix.
tmp = ROOT / "results" / "figures"
run("compare", EX / "A/A_hand_1_1.png", EX / "A/A_hand_1_2.png", "--out", tmp)
run("compare", EX / "A/A_hand_1_1.png", EX / "A/A_hand_2_1.png", "--out", tmp)
run("matrix", EX / "A", "--clusters", "3", "--out", tmp)
for src, dst in [("A_hand_1_1_vs_A_hand_1_2.png", "compare_same_hand.png"),
                 ("A_hand_1_1_vs_A_hand_2_1.png", "compare_different_hands.png"),
                 ("matrix.png", "matrix.png")]:
    (DOCS / dst).write_bytes((tmp / src).read_bytes())

# Preprocessing steps on a sample with a dark band along the bottom edge.
img = synth.render("A", synth.HANDS[2], np.random.default_rng(11), size=260)
img[-16:, :] = 25
cv2.putText(img, "watermark", (60, 254), cv2.FONT_HERSHEY_SIMPLEX, 0.45, 230, 1, cv2.LINE_AA)
raw = P.binarize(img)
clean = P.clean(raw)
g = P.prepare(img)
steps = [(img, "input"), (255 - raw, "Otsu binarisation"), (255 - clean, "specks and border\nbands removed"),
         (255 - g.norm, "centred, scaled to\n80% of 256 px"), (255 - cv2.dilate(g.skeleton, np.ones((3, 3), np.uint8)), "skeleton")]
fig, axs = plt.subplots(1, len(steps), figsize=(13, 3))
for ax, (im, title) in zip(axs, steps):
    ax.imshow(im, cmap="gray", vmin=0, vmax=255)
    ax.set_title(title, fontsize=10)
    ax.axis("off")
fig.tight_layout()
fig.savefig(DOCS / "pipeline.png", dpi=150, bbox_inches="tight")

# Validation: same-hand vs different-hand scores on 3 letters x 3 hands x 5 samples.
same = {k: [] for k in list(MEASURES) + ["similarity"]}
diff = {k: [] for k in same}
for letter in "ANH":
    rng = np.random.default_rng(100)
    samples = [(i, prepare(synth.render(letter, h, rng))) for i, h in enumerate(synth.HANDS) for _ in range(5)]
    for (h1, g1), (h2, g2) in itertools.combinations(samples, 2):
        r = compare(g1, g2)
        t = same if h1 == h2 else diff
        for k, v in r.scores.items():
            t[k].append(v)
        t["similarity"].append(r.total)
fig, axs = plt.subplots(1, len(same), figsize=(15, 2.8), sharey=True)
bins = np.linspace(0, 1, 26)
lines = []
for ax, k in zip(axs, same):
    s, d = np.array(same[k]), np.array(diff[k])
    auc = np.mean(s[:, None] > d[None, :])
    ax.hist(d, bins, color="#d62728", alpha=0.6, label="different hands")
    ax.hist(s, bins, color="#1f77b4", alpha=0.6, label="same hand")
    ax.set_title("%s\nAUC %.2f" % (k, auc), fontsize=10)
    ax.set_xlim(0, 1)
    lines.append("| %s | %.2f | %.2f | %.2f |" % (k, s.mean(), d.mean(), auc))
axs[0].set_ylabel("pairs")
axs[0].legend(fontsize=8, loc="upper left")
fig.tight_layout()
fig.savefig(DOCS / "validation.png", dpi=150)
print("\n".join(lines))
print("%d same-hand and %d different-hand pairs" % (len(same["similarity"]), len(diff["similarity"])))
