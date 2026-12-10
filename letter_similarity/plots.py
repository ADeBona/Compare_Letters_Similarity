"""Figures for a pairwise comparison and for a similarity matrix."""
import cv2
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

from .metrics import MEASURES

REF = np.array([31, 119, 180]) / 255     # blue
MOV = np.array([255, 127, 14]) / 255     # orange
BOTH = np.array([40, 40, 40]) / 255


def _overlay(a, b):
    img = np.ones(a.shape + (3,))
    a, b = a > 0, b > 0
    img[a & ~b] = REF
    img[b & ~a] = MOV
    img[a & b] = BOTH
    return img


def comparison(g1, g2, result):
    fig = plt.figure(figsize=(14, 7.2))
    gs = fig.add_gridspec(2, 3, left=0.01, right=0.56, top=0.92, bottom=0.1,
                          hspace=0.28, wspace=0.08)

    for col, g, color in ((0, g1, REF), (1, g2, MOV)):
        ax = fig.add_subplot(gs[0, col])
        ax.imshow(g.gray, cmap="gray", vmin=0, vmax=255)
        x, y, w, h = g.bbox
        ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=color, lw=2))
        ax.set_title(g.name or "image %d" % (col + 1), fontsize=10)
        ax.axis("off")
        ax = fig.add_subplot(gs[1, col])
        ax.imshow(255 - g.norm, cmap="gray", vmin=0, vmax=255)
        ax.set_title("binarised and normalised", fontsize=9)
        ax.axis("off")

    ax = fig.add_subplot(gs[0, 2])
    ax.imshow(_overlay(g1.norm, result.aligned))
    p = result.alignment
    ax.set_title("overlap after alignment\nrot %+.0f°, scale %.2f" % (p["angle"], p["scale"]), fontsize=9)
    ax.axis("off")

    ax = fig.add_subplot(gs[1, 2])
    from .preprocess import skeleton_of
    sk2 = skeleton_of(result.aligned)
    k = np.ones((3, 3), np.uint8)
    ax.imshow(_overlay(cv2.dilate(g1.skeleton, k), cv2.dilate(sk2, k)))
    ax.set_title("stroke centre lines", fontsize=9)
    ax.axis("off")

    ax = fig.add_axes([0.74, 0.12, 0.22, 0.78])
    names = list(result.scores)
    vals = [result.scores[n] for n in names]
    y = np.arange(len(names))[::-1]
    ax.barh(y, vals, color="0.65", height=0.6)
    ax.barh(-1.3, result.total, color="#2a7ab0", height=0.8)
    for yy, v in zip(list(y) + [-1.3], vals + [result.total]):
        ax.text(v + 0.02, yy, "%.2f" % v, va="center", fontsize=10)
    ax.set_yticks(list(y) + [-1.3])
    ax.set_yticklabels(["%s\n%s" % (n, MEASURES[n]) for n in names] + ["SIMILARITY"], fontsize=8.5)
    ax.set_xlim(0, 1.12)
    ax.axvline(1, color="0.85", lw=0.8)
    ax.set_title("Similarity %.0f%%" % (100 * result.total), fontsize=13, fontweight="bold")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

    handles = [Rectangle((0, 0), 1, 1, color=c) for c in (REF, MOV, BOTH)]
    fig.legend(handles, ["only image 1", "only image 2", "both"], loc="lower center",
               ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(0.38, 0.0))
    return fig


def matrix(names, sim, glyphs=None, order=None, linkage=None):
    """Heatmap of the pairwise similarities, sorted by the clustering, with
    the dendrogram on the left and the glyphs along the top."""
    from scipy.cluster.hierarchy import dendrogram

    n = len(names)
    order = np.arange(n) if order is None else np.asarray(order)
    s = sim[np.ix_(order, order)]
    fig = plt.figure(figsize=(3 + 0.55 * n, 2.6 + 0.55 * n))
    left, top = 0.18, 0.80
    w = 0.72 * 1.0
    ax_h = fig.add_axes([left, 0.08, w, top - 0.08])
    im = ax_h.imshow(s, cmap="viridis", vmin=max(0, s.min() - 0.05), vmax=1)
    ax_h.set_xticks(range(n))
    ax_h.set_yticks(range(n))
    ax_h.set_xticklabels([names[i] for i in order], rotation=90, fontsize=8)
    ax_h.set_yticklabels([names[i] for i in order], fontsize=8)
    if n <= 16:
        for i in range(n):
            for j in range(n):
                ax_h.text(j, i, "%.2f" % s[i, j], ha="center", va="center", fontsize=6.5,
                          color="white" if s[i, j] < 0.7 else "black")
    if linkage is not None:
        ax_d = fig.add_axes([0.01, 0.08, left - 0.11, top - 0.08])
        dendrogram(linkage, orientation="left", ax=ax_d, no_labels=True,
                   color_threshold=None, above_threshold_color="0.3")
        ax_d.invert_yaxis()
        ax_d.axis("off")
    if glyphs is not None:
        pos = ax_h.get_position()
        cw = pos.width / n
        for k, i in enumerate(order):
            ax_g = fig.add_axes([pos.x0 + k * cw, top + 0.01, cw, min(cw * fig.get_figwidth() / fig.get_figheight(), 0.12)])
            ax_g.imshow(255 - glyphs[i].norm, cmap="gray")
            ax_g.axis("off")
    cax = fig.add_axes([left + w + 0.015, 0.08, 0.02, top - 0.08])
    fig.colorbar(im, cax=cax, label="similarity")
    return fig
