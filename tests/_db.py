"""Database URLs for tests (spec-117 R3): SQLite by default, the parity run's Postgres schema when it is given.

``tests/storage/test_neon_parity.py`` (``-m needs_neon``) runs ``tests/api``, ``tests/control``, ``tests/serving``
and ``tests/public_api`` in a child pytest with ``ALBUMIFY_TEST_DATABASE_URL`` pointing at a throwaway schema.
Each test then starts from empty tables, the same as a fresh SQLite file. Not a test module.

Why one shared engine and one schema build per session (2027-01-01): on Neon every round trip costs ~0.2 s and a
new connection ~2.5 s. Each test used to open 2-3 engines (a new TLS connection each) and re-check the whole
schema (``ControlDB``'s ``_create_schema``, ``Base.metadata.create_all``, ``_migrate_new_columns``: ~25 catalogue
queries), 6-54 s of setup per test, 118 min for ``tests/public_api``. :class:`SharedPostgres` builds the schema for
real once at the start of the child session (so new columns are still proven to land on Postgres), then hands every
test the same warm engine and skips the repeated schema checks; between tests only the rows are removed (one
statement). No test changes the schema on the parity URL: the migration tests all use their own SQLite files.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Callable, Dict, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from sim_bench.storage.database import DatabaseConfig

logger = logging.getLogger(__name__)

TEST_DATABASE_ENV = "ALBUMIFY_TEST_DATABASE_URL"
_MARK = ".postgres_emptied"

# One statement, one round trip. An earlier test's session left "idle in transaction" (closed only at garbage
# collection) holds a lock that makes TRUNCATE wait for minutes: end those first (waiting up to 5 s for each to go)
# -- only connections of this parity run, recognised by the application_name the parity fixture puts in the URL,
# never anyone else's. Then empty every table of this schema.
_EMPTY_SQL = """
DO $$
DECLARE names text;
BEGIN
  PERFORM pg_terminate_backend(pid, 5000) FROM pg_stat_activity
   WHERE datname = current_database() AND pid <> pg_backend_pid() AND state LIKE 'idle in transaction%'
     AND application_name LIKE 'albumify-test-%' AND application_name = current_setting('application_name');
  SELECT string_agg(format('%I', tablename), ', ') INTO names FROM pg_tables WHERE schemaname = current_schema();
  IF names IS NOT NULL THEN
    EXECUTE 'TRUNCATE ' || names || ' RESTART IDENTITY CASCADE';
  END IF;
END $$;
"""


def postgres_url() -> str | None:
    return os.environ.get(TEST_DATABASE_ENV) or None


class SharedPostgres:
    """The parity child's one engine on the test schema, and the schema built once.

    ``install()`` (called by ``tests/conftest.py`` once per session, only when :data:`TEST_DATABASE_ENV` is set):

    - builds every table for real: the job tables (``ControlDB``'s schema step) and the API tables
      (``create_all`` + ``_migrate_new_columns``), on an empty schema;
    - makes ``DatabaseConfig(url).make_engine()`` return the one shared engine for that URL (a warm pool: no new
      connection per test); ``dispose()`` on it is a no-op until the session ends;
    - skips the schema steps when they are asked again for the shared engine (the tables are already there).

    ``uninstall()`` puts everything back and closes the connections.
    """

    def __init__(self, url: str):
        self.url = url
        self.driver_url = DatabaseConfig(url).driver_url
        self.engine: Optional[Engine] = None
        self._restore: list[Callable[[], None]] = []

    def install(self) -> None:
        import sim_bench.api.database.session as api_session
        import sim_bench.control.db as control_db
        from sim_bench.api.database.models import Base

        # no pre-ping: the pool stays busy for the whole run (Neon never idles it), and a connection ended by
        # the clean-up above is dropped by the pool when its reset fails
        self.engine = create_engine(self.driver_url, pool_size=10, max_overflow=20, pool_recycle=300)
        self._real_dispose = self.engine.dispose
        self.engine.dispose = lambda *a, **k: None          # tests dispose "their" engine; this one is shared

        control_db._create_schema(self.engine)              # the real schema build, once
        Base.metadata.create_all(self.engine)
        api_session._migrate_new_columns(self.engine)

        self._wrap(control_db, "_create_schema", lambda real: self._unless_shared(real))
        self._wrap(api_session, "_migrate_new_columns", lambda real: self._unless_shared(real))
        self._wrap(Base.metadata, "create_all", lambda real: self._unless_shared(real))
        self._wrap(DatabaseConfig, "make_engine", lambda real: self._shared_engine(real))

    def uninstall(self) -> None:
        for undo in reversed(self._restore):
            undo()
        self._restore.clear()
        if self.engine is not None:
            self._real_dispose()
            self.engine = None

    def empty(self) -> None:
        with self.engine.begin() as conn:
            conn.execute(text(_EMPTY_SQL))

    def _is_shared(self, bind) -> bool:
        """The shared engine, an ``execution_options()`` copy of it, or one of its connections."""
        engine = getattr(bind, "engine", bind)
        return self.engine is not None and getattr(engine, "pool", None) is self.engine.pool

    def _unless_shared(self, real):
        def call(*args, **kwargs):
            bind = args[0] if args else kwargs.get("bind", kwargs.get("engine"))
            if self._is_shared(bind):
                return None
            return real(*args, **kwargs)
        return call

    def _shared_engine(self, real):
        shared = self

        def make_engine(config, *args, **kwargs):
            if config.driver_url == shared.driver_url:
                return shared.engine
            return real(config, *args, **kwargs)
        return make_engine

    def _wrap(self, owner, name: str, build) -> None:
        """Replace ``owner.name``; ``uninstall`` restores it (an instance attribute is removed again)."""
        own = name in vars(owner)
        real = getattr(owner, name)
        setattr(owner, name, build(real))
        self._restore.append((lambda: setattr(owner, name, real)) if own else (lambda: delattr(owner, name)))


_shared: Dict[str, SharedPostgres] = {}


def start_shared_postgres() -> Optional[SharedPostgres]:
    """Called once per test session: the shared engine and schema when the parity URL is set, else None."""
    url = postgres_url()
    if url is None:
        return None
    shared = _shared[url] = SharedPostgres(url)
    shared.install()
    logger.info("parity run: schema built once, one shared engine")
    return shared


def stop_shared_postgres() -> None:
    for shared in _shared.values():
        shared.uninstall()
    _shared.clear()


def _empty_postgres(url: str) -> None:
    shared = _shared.get(url)
    if shared is not None:
        shared.empty()
        return
    engine = DatabaseConfig(url).make_engine()          # outside a session with the shared engine (not expected)
    try:
        with engine.begin() as conn:
            conn.execute(text(_EMPTY_SQL))
    finally:
        engine.dispose()


def fresh_database_url(tmp_path: Path, name: str) -> str:
    """One test's database: the parity schema (emptied once per test), else the SQLite file ``tmp_path/name``."""
    url = postgres_url()
    if url is None:
        return f"sqlite:///{(Path(tmp_path) / name).as_posix()}"
    mark = Path(tmp_path) / _MARK
    if not mark.exists():
        _empty_postgres(url)
        mark.write_text("1", encoding="utf-8")
    return url


def fresh_api_engine(tmp_path: Path) -> Engine:
    """Engine with the API tables created, on a fresh database (see :func:`fresh_database_url`)."""
    from sim_bench.api.database.models import Base
    from sim_bench.api.database.session import _migrate_new_columns

    engine = DatabaseConfig(fresh_database_url(tmp_path, "api.db")).make_engine()
    Base.metadata.create_all(engine)
    _migrate_new_columns(engine)
    return engine
