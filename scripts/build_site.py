#!/usr/bin/env python3
"""Assemble the website in _site/: the page, the Python package it runs in
the browser and the example images.

    python3 scripts/build_site.py
    python3 -m http.server -d _site 8000     # then open http://localhost:8000
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"

if SITE.exists():
    shutil.rmtree(SITE)
shutil.copytree(ROOT / "web", SITE)
(SITE / "letter_similarity").mkdir()
for f in (ROOT / "letter_similarity").glob("*.py"):
    shutil.copy(f, SITE / "letter_similarity" / f.name)
shutil.copytree(ROOT / "examples", SITE / "examples")
(SITE / ".nojekyll").touch()
print("Site in %s" % SITE)
