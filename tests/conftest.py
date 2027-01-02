"""Shared test utilities and fixtures."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# spec-117 R15 — no cloud unless a test asks for it
# ---------------------------------------------------------------------------
# The suite never reads .env and never sees the owner's Neon / R2 settings: everything runs on SQLite
# and a local folder. The needs_neon parity run (tests/storage/test_neon_parity.py) hands a throwaway
# Postgres schema to its child pytest through ALBUMIFY_TEST_DATABASE_URL; only tests/_db.py uses it.
os.environ["ALBUMIFY_NO_DOTENV"] = "1"

# Temp folders off the small system drive: one public_api run wrote ~9 GB to the user Temp folder and filled C: for
# every session (2027-01-01). pytest reads PYTEST_DEBUG_TEMPROOT lazily, at the first tmp_path, so setting it here works.
_repo_drive = Path(__file__).resolve().anchor
if os.name == "nt" and "PYTEST_DEBUG_TEMPROOT" not in os.environ and not _repo_drive.upper().startswith("C:"):
    _tmp_root = Path(_repo_drive) / "pytest-tmp"
    _tmp_root.mkdir(exist_ok=True)
    os.environ["PYTEST_DEBUG_TEMPROOT"] = str(_tmp_root)
for _var in ("DATABASE_URL", "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"):
    os.environ.pop(_var, None)


@pytest.fixture(scope="session", autouse=True)
def shared_parity_postgres():
    """The needs_neon parity child only: build the Postgres schema once and share one warm engine (tests/_db.py).
    Without ALBUMIFY_TEST_DATABASE_URL (every normal run) this does nothing."""
    from tests._db import start_shared_postgres, stop_shared_postgres
    shared = start_shared_postgres()
    try:
        yield shared
    finally:
        if shared is not None:
            stop_shared_postgres()


@pytest.fixture
def control_db_url(tmp_path: Path) -> str:
    """URL for the job tables (``ControlDB``); Postgres in the needs_neon parity run (spec-117 R3)."""
    from tests._db import fresh_database_url
    return fresh_database_url(tmp_path, "c.db")


# ---------------------------------------------------------------------------
# SIGHTING-119 — keep the suite collectable
# ---------------------------------------------------------------------------
# These flat top-level files are MANUAL SCRIPTS, not pytest tests: they run
# their logic at module top level (backend health-checks, sys.exit, imports of
# removed APIs), so pytest crashes with INTERNALERROR while merely *importing*
# them during collection — before markers are ever read. They define zero
# ``test_*`` functions. We exclude them from collection (deleting nothing; each
# stays runnable via ``python tests/<name>.py``) so one dead script can't take
# the whole suite down. Any file added here must NOT contain real pytest tests.
collect_ignore = [
    "test_full_e2e_flow.py",   # manual full-stack E2E: needs uvicorn+streamlit+FC servers + local album
]


def get_test_data_dir() -> Path:
    """Return the absolute path to the test_data/ directory at the project root."""
    return Path(__file__).parent.parent / "test_data"


# ---------------------------------------------------------------------------
# SIGHTING-140 — the owner's test photos are not in this (public) repo
# ---------------------------------------------------------------------------
# They live in the private repo jonathanhexner/albumify-test-data, laid out with the same paths.
# Locally they are already in place; the full CI lane checks the repo out and sets
# ALBUMIFY_REQUIRE_PRIVATE_DATA=1, so a missing folder there is a failure, never a silent skip.

PRIVATE_DATA_DIRS = (
    "test_data/face_clustering/person_1",
    "test_data/face_clustering/person_2",
    "test_data/face_clustering/person_3",
    "test_data/face_crops_ground_truth",
    "samples/ukbench",
)


def pytest_runtest_setup(item: pytest.Item) -> None:
    if item.get_closest_marker("private_data") is None:
        return
    root = Path(__file__).parent.parent
    missing = [d for d in PRIVATE_DATA_DIRS if not (root / d).is_dir() or not any((root / d).iterdir())]
    if not missing:
        return
    message = f"private test photos missing: {', '.join(missing)} (from jonathanhexner/albumify-test-data)"
    if os.environ.get("ALBUMIFY_REQUIRE_PRIVATE_DATA") == "1":
        pytest.fail(message)
    pytest.skip(message)


# ---------------------------------------------------------------------------
# spec-051 — production DB isolation
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session", autouse=True)
def isolate_action_log_db(tmp_path_factory):
    """Redirect ``face_cluster._paths.default_db_path`` to a per-session
    tmp file so NO test can accidentally write to the user's real
    ``~/.sim_bench/sim_bench.db``.

    Spec-051 ships this fixture because the test suite had been writing
    orphan rows into the production action_log for an unknown number of
    days (surfaced when spec-050's v2 picker auto-selected one of them).

    Opt-out: tests that genuinely need the real DB construct
    ``RunHistoryRepository`` (or any consumer) with an **explicit**
    ``db_path`` argument — they bypass ``default_db_path()`` entirely.
    See ``tests/face_clustering/repositories/test_run_history_repo_real.py``
    for the canonical opt-out pattern.

    Per-test fixtures may still monkeypatch ``_paths.default_db_path``
    on top of this autouse setup; pytest's ``monkeypatch.setattr`` runs
    later in the fixture chain and wins.
    """
    import face_cluster._paths as _paths
    fake_db = tmp_path_factory.mktemp("isolated_action_log") / "sim_bench.db"
    orig = _paths.default_db_path
    _paths.default_db_path = lambda: fake_db
    try:
        yield fake_db
    finally:
        _paths.default_db_path = orig


# ---------------------------------------------------------------------------
# spec-042 fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def v2_budapest_run_dir() -> Path:
    """Resolves to the most recent v2 Budapest run dir.

    Skips the test cleanly when no such dir exists (e.g., CI without
    the user's album). All view-service "real fixture" integration tests
    depend on this; they're smoke-level, not the primary correctness
    signal — the synthetic-data unit tests carry that.
    """
    base = Path.home() / ".sim_bench" / "runs"
    if not base.exists():
        pytest.skip(f"No ~/.sim_bench/runs/ dir; run scripts/run_v2.py first.")
    candidates = sorted(
        base.glob("v2_budapest_*"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        pytest.skip(
            "No v2_budapest_* run dir found under ~/.sim_bench/runs/. "
            "Run scripts/run_v2.py against D:/Budapest2025_Google first."
        )
    return candidates[0]


@pytest.fixture
def synthetic_action_log_db(tmp_path: Path) -> Path:
    """Empty action_log SQLite DB at ``tmp_path/sim_bench.db`` with the
    current schema applied.

    Tests insert rows via ``tests/face_clustering/views/_seed.py`` helpers.
    Each test gets a fresh DB (function-scoped); isolation is automatic.
    """
    from face_cluster.run_history_db import init_table
    db_path = tmp_path / "sim_bench.db"
    init_table(db_path=db_path)
    return db_path


@pytest.fixture(autouse=True)
def empty_result_cache():
    """Start every test with an empty API result cache (SIGHTING-152): it lives for the process, and tests reuse
    run ids with different rows. Only touched when a test has imported the API."""
    import sys
    module = sys.modules.get("sim_bench.api.services.result_service")
    if module is not None:
        module.result_cache.evict()
    yield
