"""Compare handwritten letters: preprocessing, alignment and similarity measures."""
from .metrics import MEASURES, Result, compare
from .preprocess import Glyph, load_gray, prepare

__all__ = ["MEASURES", "Result", "compare", "Glyph", "load_gray", "prepare", "compare_files"]
__version__ = "2.0.0"


def compare_files(path1, path2, **kwargs):
    """Compare two image files. Returns a Result (see Result.total and Result.scores)."""
    from pathlib import Path
    g1 = prepare(load_gray(path1), name=Path(path1).stem)
    g2 = prepare(load_gray(path2), name=Path(path2).stem)
    return compare(g1, g2, **kwargs)
