"""Entry points for the web page, which runs this package in the browser
with Pyodide. Inputs are image bytes; outputs are plain dicts that convert to
JavaScript objects, with figures as base64 PNG."""
import base64
import csv
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from . import metrics, plots  # noqa: E402
from .preprocess import decode_gray, prepare  # noqa: E402


def _png(fig, dpi=130):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def _bytes(data):
    """Bytes from a Python bytes-like object or a JavaScript buffer proxy."""
    return data.to_bytes() if hasattr(data, "to_bytes") else bytes(data)


def _glyph(data, name, roi=None):
    roi = None if roi is None else tuple(int(round(v)) for v in roi)
    return prepare(decode_gray(_bytes(data)), name=str(name), roi=roi)


def _weights(w):
    return None if w is None else {k: float(v) for k, v in dict(w).items()}


def compare_pair(data1, name1, data2, name2, roi1=None, roi2=None, weights=None, align=True):
    g1, g2 = _glyph(data1, name1, roi1), _glyph(data2, name2, roi2)
    res = metrics.compare(g1, g2, _weights(weights), do_align=bool(align))
    return {
        "similarity": float(res.total),
        "scores": {k: float(v) for k, v in res.scores.items()},
        "descriptions": dict(metrics.MEASURES),
        "alignment": res.alignment,
        "figure": _png(plots.comparison(g1, g2, res)),
    }


def compare_set(items, clusters=None, weights=None, progress=None):
    """items: list of (name, bytes). progress(done, total) is called after
    each image row."""
    from scipy.cluster.hierarchy import fcluster, leaves_list, linkage
    from scipy.spatial.distance import squareform

    glyphs = [_glyph(data, name) for name, data in list(items)]
    names = [g.name for g in glyphs]
    n = len(glyphs)
    if n < 2:
        raise ValueError("Upload at least two images.")
    w = _weights(weights)
    sim = np.eye(n)
    rows = []
    for i in range(n):
        for j in range(i + 1, n):
            r = metrics.compare(glyphs[i], glyphs[j], w)
            sim[i, j] = sim[j, i] = r.total
            rows.append([names[i], names[j], r.total] + [r.scores[k] for k in metrics.MEASURES])
        if progress is not None:
            progress(i + 1, n)

    Z = linkage(squareform(np.clip(1 - sim, 0, None), checks=False), method="average")
    order = [int(i) for i in leaves_list(Z)]
    groups = None
    if clusters:
        k = max(1, min(int(clusters), n))
        labels = fcluster(Z, k, criterion="maxclust")
        groups = {}
        for i in order:
            groups.setdefault(int(labels[i]), []).append(names[i])
        groups = [groups[c] for c in sorted(groups)]

    out = io.StringIO()
    wr = csv.writer(out)
    wr.writerow([""] + names)
    for i in range(n):
        wr.writerow([names[i]] + ["%.4f" % v for v in sim[i]])
    matrix_csv = out.getvalue()
    out = io.StringIO()
    wr = csv.writer(out)
    wr.writerow(["image1", "image2", "similarity"] + list(metrics.MEASURES))
    for row in rows:
        wr.writerow(row[:2] + ["%.4f" % v for v in row[2:]])

    rows.sort(key=lambda r: -r[2])
    return {
        "names": names,
        "matrix": sim.tolist(),
        "order": order,
        "groups": groups,
        "top_pairs": [{"a": r[0], "b": r[1], "similarity": float(r[2])} for r in rows[:10]],
        "figure": _png(plots.matrix(names, sim, glyphs, order, Z)),
        "matrix_csv": matrix_csv,
        "pairs_csv": out.getvalue(),
    }
