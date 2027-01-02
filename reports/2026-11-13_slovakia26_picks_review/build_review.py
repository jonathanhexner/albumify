"""Rebuild this folder's Gate 1 picks review page (Slovakia26 run 52776cc5).

Thin call into the shared builder (spec-125 R5, ``scripts/build_picks_review.py``). Usage, from the repo root:
    .venv/Scripts/python reports/2026-11-13_slovakia26_picks_review/build_review.py [--run 52776cc5]
"""
import logging
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO))  # run as a file, not a module: make ``scripts`` importable

from scripts import build_picks_review  # noqa: E402

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = sys.argv[1:] or ["--run", "52776cc5"]
    build_picks_review.main([*args, "--out", str(HERE), "--results-root", str(REPO)])
