"""From a photo or scan of a letter to a normalised binary glyph."""
from dataclasses import dataclass

import cv2
import numpy as np
from skimage.morphology import skeletonize

SIZE = 256      # side of the normalised image in pixels
FILL = 0.8      # fraction of SIZE taken by the longer side of the glyph


@dataclass
class Glyph:
    """A letter after preprocessing. Masks are uint8, ink = 255."""
    name: str
    gray: np.ndarray        # input image (or the selected region), grayscale
    mask: np.ndarray        # binarised and cleaned, same size as gray
    bbox: tuple             # (x, y, w, h) of the ink in `mask`
    norm: np.ndarray        # SIZE x SIZE, ink centred and scaled
    skeleton: np.ndarray    # one-pixel-wide centre lines of `norm`


def load_gray(path):
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError("Could not read image %s" % path)
    return _to_gray(img)


def decode_gray(data):
    """Grayscale image from the bytes of an image file (PNG, JPEG, ...)."""
    img = cv2.imdecode(np.frombuffer(bytes(data), np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError("Could not decode the image.")
    return _to_gray(img)


def _to_gray(img):
    if img.dtype != np.uint8:
        img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    if img.ndim == 3 and img.shape[2] == 4:
        # Transparent background: put the image on white.
        alpha = img[:, :, 3:4].astype(float) / 255
        img = (img[:, :, :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
    if img.ndim == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def binarize(gray, blur=3):
    """Otsu threshold. The ink is taken to be the less frequent class, so
    dark-on-light and light-on-dark images both work."""
    g = cv2.GaussianBlur(gray, (blur, blur), 0) if blur > 1 else gray
    _, mask = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    if np.count_nonzero(mask) > mask.size / 2:
        mask = cv2.bitwise_not(mask)
    return mask


def clean(mask, min_area_frac=0.002, border=True):
    """Remove specks and, optionally, blobs touching the image border
    (rulings, page edges, watermarks along the margin)."""
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n <= 1:
        return mask
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = np.zeros(n, bool)
    keep[1:] = areas >= max(min_area_frac * mask.size, 0.02 * areas.max())
    if border:
        h, w = mask.shape
        x, y = stats[1:, cv2.CC_STAT_LEFT], stats[1:, cv2.CC_STAT_TOP]
        bw, bh = stats[1:, cv2.CC_STAT_WIDTH], stats[1:, cv2.CC_STAT_HEIGHT]
        touches = (x == 0) | (y == 0) | (x + bw == w) | (y + bh == h)
        # Drop border blobs that are not the main part of the letter, and
        # thin bands along a whole side (page edges, rulings, banners).
        small = areas < 0.5 * areas.max()
        band = (((bw >= 0.9 * w) & (bh < 0.15 * h)) | ((bh >= 0.9 * h) & (bw < 0.15 * w)))
        drop = touches & (small | band)
        if not np.all(drop | ~keep[1:]):
            keep[1:] &= ~drop
    return np.where(keep[labels], 255, 0).astype(np.uint8)


def normalize(mask, size=SIZE, fill=FILL):
    """Scale the ink so its longer side is fill*size, and put its centroid
    at the centre of a size x size image."""
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        raise ValueError("No ink found in the image.")
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    crop = mask[y0:y1, x0:x1]
    scale = fill * size / max(crop.shape)
    m = cv2.moments(crop, binaryImage=True)
    cx, cy = m["m10"] / m["m00"], m["m01"] / m["m00"]
    M = np.float32([[scale, 0, size / 2 - scale * cx],
                    [0, scale, size / 2 - scale * cy]])
    out = cv2.warpAffine(crop, M, (size, size), flags=cv2.INTER_AREA)
    return np.where(out >= 128, 255, 0).astype(np.uint8), (int(x0), int(y0), int(x1 - x0), int(y1 - y0))


def skeleton_of(mask):
    return (skeletonize(mask > 0) * 255).astype(np.uint8)


def prepare(gray, name="", roi=None, clean_border=True):
    """Full preprocessing. `roi` is an optional (x, y, w, h) region."""
    if roi is not None:
        x, y, w, h = roi
        if w <= 0 or h <= 0:
            raise ValueError("Empty region selected.")
        gray = gray[y:y + h, x:x + w]
    mask = clean(binarize(gray), border=clean_border)
    norm, bbox = normalize(mask)
    return Glyph(name, gray, mask, bbox, norm, skeleton_of(norm))


def select_roi(gray, title="Select the letter, then press ENTER (C to cancel)", grid=50):
    """Interactive rectangle selection with a visible grid (needs a display)."""
    img = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    h, w = gray.shape
    for y in range(0, h, grid):
        cv2.line(img, (0, y), (w, y), (0, 0, 255), 1)
    for x in range(0, w, grid):
        cv2.line(img, (x, 0), (x, h), (0, 0, 255), 1)
    roi = cv2.selectROI(title, img, fromCenter=False, showCrosshair=True)
    cv2.destroyWindow(title)
    if roi[2] == 0 or roi[3] == 0:
        return None
    return tuple(int(v) for v in roi)
