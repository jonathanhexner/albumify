"""SIGHTING-173: the daily sweep expires ``staged:`` feature cache rows unused for 7 days, so the worker's cache
handler (``UsageCacheHandler``, used by ``curate_job.run_plan``) records a read as use: at most one UPDATE per step,
at most once a day per row (Neon round trips). Plain-folder rows are left as they are."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import event
from sqlalchemy.orm import sessionmaker

from sim_bench.api.database.models import UniversalCache
from sim_bench.serving.feature_retention import UsageCacheHandler
from tests.pipeline.test_cache_handler_batch import _keys, _staged, engine  # noqa: F401  (engine: a fixture)


def _updates(engine):
    seen = []
    event.listen(engine, "before_cursor_execute",
                 lambda c, cur, sql, *a: seen.append(sql) if sql.lstrip().upper().startswith("UPDATE") else None)
    return seen


def _age(engine, days):
    with sessionmaker(bind=engine)() as s:
        s.query(UniversalCache).update({UniversalCache.last_accessed: datetime.utcnow() - timedelta(days=days)})
        s.commit()


def _last_used(engine):
    with sessionmaker(bind=engine)() as s:
        return {r.image_path: r.last_accessed for r in s.query(UniversalCache).all()}


def _handler(engine, root=None):
    return UsageCacheHandler(sessionmaker(bind=engine)(), inputs_root=str(root) if root else None)


class ut_UsageCacheHandler:
    def test_a_read_moves_old_content_rows_last_use_in_one_update(self, engine, tmp_path):
        paths = _staged(tmp_path / "inputs", 40)
        handler = _handler(engine, tmp_path / "inputs")
        handler.store_many([(k, b"d") for k in _keys(paths)], {})
        _age(engine, 3)
        updates = _updates(engine)
        assert len(handler.load_many(_keys(paths))) == 40
        assert len(updates) == 1
        assert all(datetime.utcnow() - t < timedelta(minutes=1) for t in _last_used(engine).values())

    def test_a_read_within_the_day_changes_nothing(self, engine, tmp_path):
        paths = _staged(tmp_path / "inputs", 5)
        handler = _handler(engine, tmp_path / "inputs")
        handler.store_many([(k, b"d") for k in _keys(paths)], {})
        _age(engine, 0.5)
        before = _last_used(engine)
        handler.load_many(_keys(paths))
        assert _last_used(engine) == before

    def test_path_keyed_rows_are_left_as_they_are(self, engine, tmp_path):
        paths = _staged(tmp_path / "plain", 3)
        handler = _handler(engine)                                     # no input store: plain folder paths
        handler.store_many([(k, b"d") for k in _keys(paths)], {})
        _age(engine, 3)
        before = _last_used(engine)
        updates = _updates(engine)
        assert len(handler.load_many(_keys(paths))) == 3
        assert updates == [] and _last_used(engine) == before

    def test_the_read_leaves_no_transaction_open(self, engine, tmp_path):
        paths = _staged(tmp_path / "inputs", 3)
        session = sessionmaker(bind=engine)()
        handler = UsageCacheHandler(session, inputs_root=str(tmp_path / "inputs"))
        handler.store_many([(k, b"d") for k in _keys(paths)], {})
        _age(engine, 3)
        assert len(handler.load_many(_keys(paths))) == 3
        assert not session.in_transaction()

