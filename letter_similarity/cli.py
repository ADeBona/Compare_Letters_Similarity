"""letter-similarity: compare handwritten letters.

  letter-similarity compare a.png b.png      one pair, with a report figure
  letter-similarity matrix folder/           every pair in a folder, clustered
  letter-similarity demo                     synthetic letters to try it out
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


def _weights(text):
    if not text:
        return None
    out = {}
    for item in text.split(","):
        k, v = item.split("=")
        out[k.strip()] = float(v)
    return out


def _load(path, select=False):
    from . import preprocess as P

    gray = P.load_gray(path)
    roi = P.select_roi(gray) if select else None
    if select and roi is None:
        sys.exit("No region selected for %s" % path)
    return P.prepare(gray, name=Path(path).stem, roi=roi)


def _images(paths):
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            files.extend(sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE_EXT))
        else:
            files.append(p)
    return files


def cmd_compare(args):
    import matplotlib
    if not args.show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from . import metrics, plots

    g1, g2 = _load(args.image1, args.select), _load(args.image2, args.select)
    res = metrics.compare(g1, g2, _weights(args.weights), do_align=not args.no_align)

    report = {"image1": str(args.image1), "image2": str(args.image2),
              "similarity": round(res.total, 4),
              "measures": {k: round(v, 4) for k, v in res.scores.items()},
              "alignment": res.alignment}
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("%s vs %s" % (g1.name, g2.name))
        for k, v in res.scores.items():
            print("  %-12s %.3f   %s" % (k, v, metrics.MEASURES[k]))
        print("  %-12s %.3f" % ("SIMILARITY", res.total))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    fig = plots.comparison(g1, g2, res)
    fig.savefig(out / ("%s_vs_%s.png" % (g1.name, g2.name)), dpi=args.dpi, bbox_inches="tight")
    with open(out / ("%s_vs_%s.json" % (g1.name, g2.name)), "w") as f:
        json.dump(report, f, indent=2)
    if args.show:
        plt.show()


def cmd_matrix(args):
    import matplotlib
    if not args.show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy.cluster.hierarchy import fcluster, linkage, leaves_list
    from scipy.spatial.distance import squareform
    from . import metrics, plots

    files = _images(args.paths)
    if len(files) < 2:
        sys.exit("Need at least two images.")
    glyphs = [_load(f) for f in files]
    names = [g.name for g in glyphs]
    n = len(glyphs)
    w = _weights(args.weights)
    sim = np.eye(n)
    per = {k: np.eye(n) for k in metrics.MEASURES}
    for i in range(n):
        for j in range(i + 1, n):
            r = metrics.compare(glyphs[i], glyphs[j], w)
            sim[i, j] = sim[j, i] = r.total
            for k, v in r.scores.items():
                per[k][i, j] = per[k][j, i] = v
        if sys.stderr.isatty():
            print("\rcomparing %d/%d" % (i + 1, n), end="", file=sys.stderr)
    if sys.stderr.isatty():
        print(file=sys.stderr)

    dist = squareform(np.clip(1 - (sim + sim.T) / 2, 0, None), checks=False)
    Z = linkage(dist, method="average")
    order = leaves_list(Z)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "similarity.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow([""] + names)
        for i in range(n):
            wr.writerow([names[i]] + ["%.4f" % v for v in sim[i]])
    with open(out / "pairs.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["image1", "image2", "similarity"] + list(metrics.MEASURES))
        for i in range(n):
            for j in range(i + 1, n):
                wr.writerow([names[i], names[j], "%.4f" % sim[i, j]] + ["%.4f" % per[k][i, j] for k in metrics.MEASURES])
    if args.clusters:
        labels = fcluster(Z, args.clusters, criterion="maxclust")
        with open(out / "clusters.csv", "w", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["image", "cluster"])
            for i in order:
                wr.writerow([names[i], int(labels[i])])
        print("Groups (%d):" % args.clusters)
        for c in sorted(set(labels)):
            print("  %d: %s" % (c, ", ".join(names[i] for i in order if labels[i] == c)))
    fig = plots.matrix(names, sim, glyphs, order, Z)
    fig.savefig(out / "matrix.png", dpi=args.dpi, bbox_inches="tight")
    print("Results in %s/" % out)
    if args.show:
        plt.show()


def cmd_demo(args):
    import cv2
    from . import synth

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    for hand in synth.HANDS:
        for i in range(args.samples):
            img = synth.render(args.letter, hand, rng)
            cv2.imwrite(str(out / ("%s_%s_%d.png" % (args.letter, hand.name, i + 1))), img)
    print("Wrote %d synthetic letters to %s/" % (len(synth.HANDS) * args.samples, out))


def main(argv=None):
    p = argparse.ArgumentParser(prog="letter-similarity", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compare", help="compare two images")
    c.add_argument("image1")
    c.add_argument("image2")
    c.add_argument("--select", action="store_true", help="choose the letter in each image with the mouse")
    c.add_argument("--no-align", action="store_true", help="do not rotate/scale/shift the second letter")
    c.add_argument("--weights", help="e.g. overlap=2,stroke=0 (default: all 1)")
    c.add_argument("--out", default="results")
    c.add_argument("--dpi", type=int, default=150)
    c.add_argument("--json", action="store_true", help="print the report as JSON")
    c.add_argument("--show", action="store_true")
    c.set_defaults(func=cmd_compare)

    m = sub.add_parser("matrix", help="compare every pair of images and group them")
    m.add_argument("paths", nargs="+", help="images or folders")
    m.add_argument("--clusters", type=int, help="number of groups to form")
    m.add_argument("--weights")
    m.add_argument("--out", default="results")
    m.add_argument("--dpi", type=int, default=150)
    m.add_argument("--show", action="store_true")
    m.set_defaults(func=cmd_matrix)

    d = sub.add_parser("demo", help="write synthetic handwritten letters from three hands")
    d.add_argument("--letter", default="A", choices=list("ANHO"))
    d.add_argument("--samples", type=int, default=4)
    d.add_argument("--seed", type=int, default=0)
    d.add_argument("--out", default="examples")
    d.set_defaults(func=cmd_demo)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
