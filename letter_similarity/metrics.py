"""Similarity measures between two normalised glyphs.

Every measure returns a value in [0, 1], where 1 means identical.
"""
from dataclasses import dataclass, field

import cv2
import numpy as np
from scipy import ndimage
from skimage.feature import hog

from .preprocess import SIZE, skeleton_of


# ------------------------------------------------------------------ alignment

def _warp(mask, angle, scale, size=SIZE):
    M = cv2.getRotationMatrix2D((size / 2, size / 2), angle, scale)
    out = cv2.warpAffine(mask, M, (size, size), flags=cv2.INTER_LINEAR)
    return np.where(out >= 128, 255, 0).astype(np.uint8)


def _iou(a, b):
    a, b = a > 0, b > 0
    union = np.count_nonzero(a | b)
    return np.count_nonzero(a & b) / union if union else 1.0


def align(ref, mov, max_angle=10, angle_step=1, scales=(0.9, 0.95, 1.0, 1.05, 1.1), max_shift=12):
    """Rotate, scale and shift `mov` to best overlap `ref` (highest IoU).

    The search is limited to small corrections, so that slant, which is a
    feature of the hand, is not removed: max_angle is 10 degrees by default.
    Returns the aligned mask and the parameters found.
    """
    best = (-1.0, None, None)
    for scale in scales:
        for angle in np.arange(-max_angle, max_angle + 1e-9, angle_step):
            w = _warp(mov, angle, scale)
            s = _iou(ref, w)
            if s > best[0]:
                best = (s, w, (float(angle), float(scale)))
    _, warped, (angle, scale) = best
    # Fine translation by cross-correlation.
    f = np.fft.fft2(ref > 0) * np.conj(np.fft.fft2(warped > 0))
    corr = np.real(np.fft.ifft2(f))
    dy, dx = np.unravel_index(np.argmax(corr), corr.shape)
    dy = dy - SIZE if dy > SIZE // 2 else dy
    dx = dx - SIZE if dx > SIZE // 2 else dx
    if abs(dx) <= max_shift and abs(dy) <= max_shift:
        warped = np.roll(warped, (dy, dx), axis=(0, 1))
    else:
        dx = dy = 0
    return warped, {"angle": angle, "scale": scale, "dx": int(dx), "dy": int(dy)}


# ----------------------------------------------------------------- measures

def overlap(a, b):
    """Dice coefficient of the aligned ink: 2|A∩B| / (|A| + |B|)."""
    a, b = a > 0, b > 0
    total = np.count_nonzero(a) + np.count_nonzero(b)
    return 2 * np.count_nonzero(a & b) / total if total else 1.0


def contour(skel_a, skel_b, tau=0.04 * SIZE):
    """Symmetric mean distance between the two skeletons (modified
    Hausdorff), mapped to exp(-d / tau). tau is 4% of the image side."""
    if not skel_a.any() or not skel_b.any():
        return 0.0
    dt_a = ndimage.distance_transform_edt(skel_a == 0)
    dt_b = ndimage.distance_transform_edt(skel_b == 0)
    d = max(dt_b[skel_a > 0].mean(), dt_a[skel_b > 0].mean())
    return float(np.exp(-d / tau))


def _hog(mask):
    return hog(mask.astype(float) / 255, orientations=12, pixels_per_cell=(32, 32),
               cells_per_block=(2, 2), feature_vector=True)


def orientation(a, b):
    """Cosine similarity of HOG descriptors: where strokes run, and in
    which direction."""
    ha, hb = _hog(a), _hog(b)
    na, nb = np.linalg.norm(ha), np.linalg.norm(hb)
    return float(ha @ hb / (na * nb)) if na and nb else 0.0


def moments(a, b, scale=0.02):
    """Hu moment distance (cv2.matchShapes, method I1) on the whole ink,
    mapped to exp(-I / scale). Invariant to position, scale and rotation.
    Distances between handwritten letters are small (0.001 to 0.05), hence
    the scale."""
    i = cv2.matchShapes(a, b, cv2.CONTOURS_MATCH_I1, 0.0)
    return float(np.exp(-i / scale)) if np.isfinite(i) else 0.0


def stroke_widths(mask, skel):
    """Stroke width at each skeleton pixel, relative to the image side."""
    dt = ndimage.distance_transform_edt(mask > 0)
    return 2 * dt[skel > 0] / SIZE


def stroke(a, b, skel_a=None, skel_b=None, bins=np.linspace(0, 0.12, 13)):
    """Histogram intersection of the stroke width distributions (pen width
    and pressure)."""
    skel_a = skeleton_of(a) if skel_a is None else skel_a
    skel_b = skeleton_of(b) if skel_b is None else skel_b
    wa, wb = stroke_widths(a, skel_a), stroke_widths(b, skel_b)
    if len(wa) == 0 or len(wb) == 0:
        return 0.0
    ha, _ = np.histogram(np.clip(wa, 0, bins[-1] - 1e-9), bins)
    hb, _ = np.histogram(np.clip(wb, 0, bins[-1] - 1e-9), bins)
    return float(np.minimum(ha / ha.sum(), hb / hb.sum()).sum())


MEASURES = {
    "overlap": "Dice of the aligned ink",
    "contour": "distance between the stroke centre lines",
    "orientation": "direction of the strokes (HOG)",
    "moments": "Hu moments of the ink",
    "stroke": "stroke width distribution",
}
DEFAULT_WEIGHTS = {k: 1.0 for k in MEASURES}


@dataclass
class Result:
    scores: dict
    weights: dict
    alignment: dict
    aligned: np.ndarray = field(repr=False)

    @property
    def total(self):
        w = sum(self.weights[k] for k in self.scores)
        return sum(self.scores[k] * self.weights[k] for k in self.scores) / w


def compare(g1, g2, weights=None, do_align=True):
    """Compare two Glyphs. Returns a Result with each measure and the
    weighted mean (`Result.total`)."""
    weights = dict(DEFAULT_WEIGHTS, **(weights or {}))
    if do_align:
        b, params = align(g1.norm, g2.norm)
    else:
        b, params = g2.norm, {"angle": 0.0, "scale": 1.0, "dx": 0, "dy": 0}
    a = g1.norm
    skel_b = skeleton_of(b)
    scores = {
        "overlap": overlap(a, b),
        "contour": contour(g1.skeleton, skel_b),
        "orientation": orientation(a, b),
        "moments": moments(a, g2.norm),
        "stroke": stroke(a, g2.norm, g1.skeleton, g2.skeleton),
    }
    return Result(scores, weights, params, b)
