"""SIGHTING-090 prevention: in-process Alembic must not reconfigure logging.

``alembic/env.py`` runs ``logging.config.fileConfig(alembic.ini)`` unless the caller sets
``cfg.attributes["configure_logger"] = False``; ``fileConfig`` disables every logger that already exists, and in a
pytest run that is every logger (all test modules are imported first). Later ``caplog`` tests then see nothing and
fail only in the full suite. Every file that calls ``alembic.command`` must opt out.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CALLS = re.compile(r"\bcommand\.(upgrade|downgrade|stamp|check|current|history|revision)\(")


def _callers():
    for base in ("tests", "face_cluster", "sim_bench", "scripts"):
        for path in (ROOT / base).rglob("*.py"):
            text = path.read_text(encoding="utf-8", errors="replace")
            if "alembic" in text and CALLS.search(text) and path != Path(__file__).resolve():
                yield path, text


def test_every_in_process_alembic_call_keeps_the_loggers():
    callers = list(_callers())
    assert callers, "no alembic.command caller found: the scan is broken"
    missing = [str(p.relative_to(ROOT)) for p, text in callers if 'attributes["configure_logger"] = False' not in text]
    assert not missing, f"set cfg.attributes['configure_logger'] = False before alembic.command in: {missing}"


def test_the_check_test_leaves_loggers_enabled(tmp_path):
    import logging

    from tests.architecture.test_orm_models_in_sync_with_alembic import test_orm_models_in_sync_with_alembic_head

    probe = logging.getLogger("sim_bench.public_api.limits")
    test_orm_models_in_sync_with_alembic_head(tmp_path)
    assert not probe.disabled
