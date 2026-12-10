"""Synthetic handwritten letters, for examples and tests.

A "hand" is a set of style parameters (slant, width, pen width, crossbar
height, curvature of the strokes). Each sample of a hand adds small random
variations and a wobble along the strokes, then renders the strokes with a
round pen on a paper-like background.
"""
from dataclasses import dataclass, replace

import cv2
import numpy as np


@dataclass
class Hand:
    name: str
    slant: float = 0.0        # shear, positive leans right
    width: float = 0.7        # letter width relative to height
    pen: float = 0.07         # pen width relative to height
    bar: float = 0.4          # crossbar height (0 bottom, 1 top)
    bow: float = 0.0          # curvature of the long strokes
    wobble: float = 0.006     # amplitude of the hand tremor


HANDS = [
    Hand("hand_1", slant=0.25, width=0.62, pen=0.05, bar=0.32, bow=0.00, wobble=0.004),
    Hand("hand_2", slant=0.00, width=0.85, pen=0.11, bar=0.52, bow=0.00, wobble=0.006),
    Hand("hand_3", slant=-0.10, width=0.55, pen=0.07, bar=0.42, bow=0.10, wobble=0.010),
]


def _curve(p0, p1, bow, n=40):
    """Points from p0 to p1, bent sideways by `bow` (fraction of the length)."""
    t = np.linspace(0, 1, n)[:, None]
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    normal = np.array([-d[1], d[0]])
    return p0 + t * d + (4 * bow * t * (1 - t)) * normal


def _strokes(letter, h):
    w, b = h.width, h.bar
    if letter == "A":
        top = (0.5, 1.0)
        left, right = (0.5 - w / 2, 0.0), (0.5 + w / 2, 0.0)
        s1, s2 = _curve(left, top, h.bow), _curve(top, right, h.bow)
        # The crossbar joins the two (possibly curved) legs at height `bar`.
        xl = np.interp(b, s1[:, 1], s1[:, 0])
        xr = np.interp(b, s2[::-1, 1], s2[::-1, 0])
        return [s1, s2, _curve((xl, b), (xr, b), 0.02)]
    if letter == "N":
        x0, x1 = 0.5 - w / 2, 0.5 + w / 2
        return [_curve((x0, 0), (x0, 1), h.bow / 2), _curve((x0, 1), (x1, 0), h.bow),
                _curve((x1, 0), (x1, 1), h.bow / 2)]
    if letter == "H":
        x0, x1 = 0.5 - w / 2, 0.5 + w / 2
        return [_curve((x0, 0), (x0, 1), h.bow / 2), _curve((x1, 0), (x1, 1), h.bow / 2),
                _curve((x0, b), (x1, b), 0.02)]
    if letter == "O":
        t = np.linspace(0, 2 * np.pi, 120)
        return [np.column_stack([0.5 + w / 2 * np.cos(t) * (1 + h.bow * np.sin(2 * t)),
                                 0.5 + 0.5 * np.sin(t)])]
    raise ValueError("Unknown letter %s" % letter)


def render(letter, hand, rng=None, size=220, vary=0.04):
    """Render one sample of `letter` written by `hand` as a grayscale image."""
    rng = np.random.default_rng() if rng is None else rng
    h = replace(hand,
                slant=hand.slant + rng.normal(0, vary),
                width=hand.width * (1 + rng.normal(0, vary)),
                pen=hand.pen * (1 + rng.normal(0, 2 * vary)),
                bar=hand.bar + rng.normal(0, vary / 2),
                bow=hand.bow + rng.normal(0, vary / 2))
    img = np.full((size, size), 240, np.uint8)
    img = cv2.add(img, rng.normal(0, 6, img.shape).astype(np.int8), dtype=cv2.CV_8U)
    margin = 0.15 * size
    scale = size - 2 * margin
    pen = max(1, int(round(h.pen * scale)))
    for s in _strokes(letter, h):
        # Hand tremor: smooth random offsets along the stroke.
        noise = rng.normal(0, h.wobble, s.shape)
        noise = cv2.GaussianBlur(noise, (1, 9), 0)
        s = s + noise
        x = margin + scale * (s[:, 0] + h.slant * (s[:, 1] - 0.5))
        y = size - margin - scale * s[:, 1]
        pts = np.column_stack([x, y]).round().astype(np.int32)
        cv2.polylines(img, [pts], False, int(rng.integers(15, 45)), pen, cv2.LINE_AA)
    return cv2.GaussianBlur(img, (3, 3), 0)
