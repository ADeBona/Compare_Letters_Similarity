import itertools

import cv2
import numpy as np
import pytest

from letter_similarity import compare, prepare
from letter_similarity import synth
from letter_similarity.cli import main


def glyph(letter="A", hand=0, seed=0):
    return prepare(synth.render(letter, synth.HANDS[hand], np.random.default_rng(seed)))


def test_identical_is_one():
    g = glyph()
    r = compare(g, g)
    assert r.total == pytest.approx(1.0, abs=1e-6)


def test_score_range():
    r = compare(glyph(hand=0), glyph(hand=1))
    assert all(0.0 <= v <= 1.0 for v in r.scores.values())
    assert 0.0 <= r.total <= 1.0


def test_symmetric_enough():
    a, b = glyph(hand=0, seed=1), glyph(hand=2, seed=2)
    assert abs(compare(a, b).total - compare(b, a).total) < 0.1


def test_invariant_to_position_scale_and_polarity():
    img = synth.render("A", synth.HANDS[1], np.random.default_rng(3))
    big = cv2.resize(img, None, fx=1.7, fy=1.7, interpolation=cv2.INTER_CUBIC)
    shifted = np.full((400, 400), 240, np.uint8)
    shifted[120:120 + img.shape[0], 60:60 + img.shape[1]] = img
    g = prepare(img)
    assert compare(g, prepare(big)).total > 0.9
    assert compare(g, prepare(shifted)).total > 0.9
    assert compare(g, prepare(255 - img)).total > 0.95


def test_small_rotation_is_corrected():
    img = synth.render("N", synth.HANDS[0], np.random.default_rng(4))
    h, w = img.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), 6, 1.0)
    rot = cv2.warpAffine(img, M, (w, h), borderValue=240)
    r = compare(prepare(img), prepare(rot))
    assert abs(r.alignment["angle"] + 6) <= 2
    assert r.scores["overlap"] > 0.75


@pytest.mark.parametrize("letter", ["A", "N", "H"])
def test_same_hand_scores_higher(letter):
    rng = np.random.default_rng(5)
    samples = [(i, prepare(synth.render(letter, h, rng))) for i, h in enumerate(synth.HANDS) for _ in range(3)]
    same, diff = [], []
    for (h1, g1), (h2, g2) in itertools.combinations(samples, 2):
        (same if h1 == h2 else diff).append(compare(g1, g2).total)
    assert min(same) > max(diff)


def test_border_band_is_removed():
    img = synth.render("A", synth.HANDS[0], np.random.default_rng(6))
    img[-14:, :] = 0  # dark banner along the bottom edge, like a watermark
    g = prepare(img)
    assert g.bbox[1] + g.bbox[3] < img.shape[0] - 14


def test_empty_image_raises():
    with pytest.raises(ValueError):
        prepare(np.full((100, 100), 255, np.uint8))


def test_empty_roi_raises():
    with pytest.raises(ValueError):
        prepare(synth.render("A", synth.HANDS[0]), roi=(0, 0, 0, 0))


def test_cli(tmp_path):
    main(["demo", "--out", str(tmp_path / "ex"), "--samples", "2"])
    files = sorted((tmp_path / "ex").glob("*.png"))
    assert len(files) == 6
    main(["compare", str(files[0]), str(files[1]), "--out", str(tmp_path / "r")])
    assert len(list((tmp_path / "r").glob("*.png"))) == 1
    main(["matrix", str(tmp_path / "ex"), "--clusters", "3", "--out", str(tmp_path / "m")])
    clusters = (tmp_path / "m" / "clusters.csv").read_text().splitlines()[1:]
    groups = {}
    for line in clusters:
        name, c = line.split(",")
        groups.setdefault(c, set()).add(name.rsplit("_", 1)[0])
    # Each group holds the samples of exactly one hand.
    assert all(len(v) == 1 for v in groups.values())
    assert (tmp_path / "m" / "matrix.png").exists()


def test_web_entry_points():
    from pathlib import Path
    from letter_similarity import web

    class JsBuffer:  # stands in for a Pyodide proxy of a Uint8Array
        def __init__(self, data):
            self.data = data

        def to_bytes(self):
            return self.data

    ex = sorted((Path(__file__).resolve().parents[1] / "examples" / "A").glob("*.png"))
    r = web.compare_pair(JsBuffer(ex[0].read_bytes()), ex[0].stem, ex[1].read_bytes(), ex[1].stem,
                         roi1=[10.4, 10, 200, 200])
    assert 0 <= r["similarity"] <= 1 and r["figure"]
    done = []
    s = web.compare_set([(f.stem, f.read_bytes()) for f in ex[:6]], clusters=2,
                        progress=lambda d, t: done.append(d))
    assert done[-1] == 6 and len(s["groups"]) == 2
    assert len(s["pairs_csv"].splitlines()) == 1 + 15
