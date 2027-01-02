"""The album service's contract for the website (spec-122 T1.3, R4): two generated files the web tests read.

    python -m scripts.export_web_contract          write web/contract/openapi.json and web/contract/limits.json
    python -m scripts.export_web_contract --check  exit 1 if either file differs from what the service says now

``openapi.json`` is the public API's OpenAPI document (routes and schemas, ``sim_bench/public_api``), made without a
database, sign-in keys or storage. ``limits.json`` is the part of ``configs/public.yaml`` an upload is checked
against before anything is sent (what ``GET /v1/me`` returns once spec-122 W0 T0.1 lands); the recorded feed serves
it to the tester app. Both are generated: never edit them by hand. ``tests/public_api/test_web_contract.py`` runs
``--check`` so a service change that the website has not seen fails the suite.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

from sim_bench.public_api.limits import CONTENT_TYPES, Limits, load_limits

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "web" / "contract"

__all__ = ["openapi", "upload_limits", "render", "main"]


def openapi() -> Dict[str, Any]:
    """The OpenAPI document of the public API; the app is built with placeholders (no route is called)."""
    from sim_bench.public_api.app import create_app

    accounts = SimpleNamespace(db=SimpleNamespace(session=None, read_session=None))
    return create_app(verifier=object(), accounts=accounts, deleter=object(), reports=object()).openapi()


def upload_limits(limits: Limits) -> Dict[str, Any]:
    """What the upload screen checks first: per-upload bounds, the accepted types and their content types."""
    content_types: Dict[str, str] = {}
    for kind in limits.types:
        content_types.update(CONTENT_TYPES[kind])
    return {"max_photos": limits.max_photos, "max_file_mb": limits.max_file_mb, "max_total_gb": limits.max_total_gb,
            "types": list(limits.types), "content_types": content_types, "restore_days": limits.restore_days,
            "upload_url_minutes": limits.upload_url_minutes}


def render() -> Dict[str, str]:
    """File name -> its text, stable (sorted keys, one trailing newline)."""
    docs = {"openapi.json": openapi(), "limits.json": upload_limits(load_limits())}
    return {name: json.dumps(doc, indent=1, sort_keys=True) + "\n" for name, doc in docs.items()}


def stale(out: Path) -> List[str]:
    """The generated files that are missing or differ from the service."""
    return [name for name, text in render().items()
            if not (out / name).exists() or (out / name).read_text(encoding="utf-8") != text]


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 when a generated file is out of date")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.check:
        behind = stale(args.out)
        if behind:
            logger.error("out of date in %s: %s (run: python -m scripts.export_web_contract)", args.out,
                         ", ".join(behind))
            return 1
        logger.info("web contract up to date in %s", args.out)
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in render().items():
        (args.out / name).write_text(text, encoding="utf-8", newline="\n")
        logger.info("wrote %s", args.out / name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
