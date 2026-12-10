#!/usr/bin/env python3
"""Compare two handwritten letters, selecting each letter with the mouse.

    python similarity.py image1.png image2.png

Kept for the old way of running the tool. It is the same as
`letter-similarity compare image1.png image2.png --select --show`; see
README.md for all the options.
"""
import sys

from letter_similarity.cli import main

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(["compare", sys.argv[1], sys.argv[2], "--select", "--show"])
