"""spec-117 R3: the API, control and serving suites pass on Postgres (Neon) as well as SQLite.

``-m needs_neon`` only (excluded from the default run, so the suite stays SQLite, R15). The URL is read from
``.env`` (repo root, or ``ALBUMIFY_ENV_FILE``) inside the fixture and never printed. The suites run as
``ALBUMIFY_PARITY_SHARDS`` (8) child pytests at once, each on its own schema ``test_<random>`` (all dropped at the
end), reached through ``ALBUMIFY_TEST_DATABASE_URL`` (see ``tests/_db.py``: the schema is built once per child and
only rows are removed between tests). The schema is set per connection (libpq ``options``), which Neon's pooler does not pass
on, so the fixture uses the direct host.
"""
from __future__ import annotations

import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url

from sim_bench.storage.database import DatabaseConfig, redact_url

REPO = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.needs_neon


def _neon_url() -> str | None:
    from dotenv import dotenv_values

    env_file = Path(os.environ.get("ALBUMIFY_ENV_FILE") or REPO / ".env")
    if not env_file.is_file():
        return None
    url = dotenv_values(env_file).get("DATABASE_URL")
    return url if url and not url.startswith("sqlite") else None


class _Schemas:
    """Throwaway schemas on the direct host, each with its own scoped URL; all dropped at the end."""

    def __init__(self, url: str):
        self.url = url
        self.direct = url.replace("-pooler.", ".", 1)
        self.admin = DatabaseConfig(self.direct).make_engine()
        self.names: list = []
        self.scrub = [s for s in (url, self.direct, make_url(url).password) if s]

    def new(self) -> tuple:
        schema = f"test_{secrets.token_hex(4)}"
        with self.admin.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        self.names.append(schema)
        # application_name marks this schema's connections: tests/_db.py may end only those
        scoped = make_url(self.direct).update_query_dict({"options": f"-csearch_path={schema}",
                                                          "application_name": f"albumify-test-{schema}"})             .render_as_string(hide_password=False)
        self.scrub.append(scoped)
        return scoped, schema

    def drop_all(self) -> None:
        with self.admin.begin() as conn:
            for schema in self.names:
                conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        self.admin.dispose()


@pytest.fixture(scope="module")
def neon_schemas():
    url = _neon_url()
    if url is None:
        pytest.skip("needs_neon: no Postgres DATABASE_URL in .env")
    schemas = _Schemas(url)
    try:
        yield schemas
    finally:
        schemas.drop_all()


@pytest.fixture(scope="module")
def neon_schema(neon_schemas):
    """(schema-scoped URL, schema, secrets to scrub from any output). Dropped with everything in it afterwards."""
    scoped, schema = neon_schemas.new()
    yield scoped, schema, neon_schemas.scrub


def _clean(out: str, scrub) -> str:
    for s in sorted(scrub, key=len, reverse=True):
        out = out.replace(s, redact_url(s) if "://" in s else "***")
    return out


def test_both_table_sets_live_in_one_postgres_schema(neon_schema):
    """R1 + R2 on Postgres: the API tables and the job tables side by side, ``people`` and ``job_people``."""
    url, schema, _ = neon_schema
    from sim_bench.api.database.models import Base
    from sim_bench.api.database.session import _migrate_new_columns
    from sim_bench.control.db import ControlDB

    engine = DatabaseConfig(url).make_engine()
    try:
        Base.metadata.create_all(engine)
        _migrate_new_columns(engine)
        db = ControlDB(url)
        names = set(inspect(engine).get_table_names())
        assert {"albums", "pipeline_runs", "people", "universal_cache", "jobs", "job_people", "photos"} <= names
        with engine.connect() as c:
            assert c.execute(text("select current_schema()")).scalar() == schema
        db.engine.dispose()
    finally:
        engine.dispose()


# The suites are bound by round trips to Neon (~0.2 s each from the owner's PC), not by CPU: they run as SHARDS
# child pytests at once, each on its own schema (2027-01-01: tests/public_api 64 min in one child).
SHARDS = int(os.environ.get("ALBUMIFY_PARITY_SHARDS", "8"))


def _shards(suites, n: int) -> list:
    """The suites' test files in ``n`` groups of about equal size (largest first, each to the smallest group)."""
    files = sorted((f for s in suites for f in (REPO / s).rglob("test_*.py")), key=lambda f: -f.stat().st_size)
    groups = [[0, []] for _ in range(max(1, min(n, len(files))))]
    for f in files:
        smallest = min(groups, key=lambda g: g[0])
        smallest[0] += f.stat().st_size
        smallest[1].append(f.relative_to(REPO).as_posix())
    return [g[1] for g in groups if g[1]]


def _suites_pass_on_postgres(schemas, suites, timeout_s):
    procs, temp_roots = [], []
    for files in _shards(suites, SHARDS):
        url, schema = schemas.new()
        temp_root = Path(REPO.anchor) / "pytest-tmp" / f"parity-{schema}"     # each child its own temp folders
        temp_root.mkdir(parents=True, exist_ok=True)
        temp_roots.append(temp_root)
        env = {**os.environ, "ALBUMIFY_TEST_DATABASE_URL": url, "PYTEST_DEBUG_TEMPROOT": str(temp_root)}
        out = tempfile.TemporaryFile()
        procs.append((subprocess.Popen(
            [sys.executable, "-m", "pytest", *files, "-q", "-p", "no:cacheprovider", "-W", "ignore::DeprecationWarning"],
            cwd=REPO, env=env, stdout=out, stderr=subprocess.STDOUT), out))
    failures, deadline = [], time.monotonic() + timeout_s
    for proc, out in procs:
        try:
            proc.wait(timeout=max(1.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        out.seek(0)
        tail = _clean(out.read().decode("utf-8", errors="replace")[-6000:], schemas.scrub)
        out.close()
        if proc.returncode != 0 or " passed" not in tail or " failed" in tail:
            failures.append(tail)
    for temp_root in temp_roots:
        shutil.rmtree(temp_root, ignore_errors=True)
    assert not failures, "\n\n".join(failures)


def test_public_api_suite_passes_on_postgres(neon_schemas):
    """spec-120 R4/R11 on Postgres, on its own: minutes, not the full run's two hours."""
    _suites_pass_on_postgres(neon_schemas, ["tests/public_api"], 1800)


def test_api_control_serving_suites_pass_on_postgres(neon_schemas):
    _suites_pass_on_postgres(neon_schemas, ["tests/api", "tests/control", "tests/serving", "tests/public_api"],
                             3 * 3600)
    # the children really used Postgres: their tables are in their schemas
    with neon_schemas.admin.connect() as c:
        n = c.execute(text("SELECT count(*) FROM pg_tables WHERE schemaname = ANY(:s) AND tablename = 'jobs'"),
                      {"s": neon_schemas.names}).scalar()
    assert n >= 1
