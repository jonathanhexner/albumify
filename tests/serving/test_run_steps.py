"""spec-120 R17: one table, ``run_steps``, holds each run's steps: the planned list, then each step's start and end.

The executor's own hooks drive it (fake steps in an isolated registry), and the production progress writer writes
it; a run that dies mid-step leaves that step ``running``, which is what a future resume would start from.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.control.run_steps import COMPLETED, FAILED, PENDING, RUNNING, RunStepRepo
from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.config import PipelineConfig
from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.executor import PipelineExecutor
from sim_bench.pipeline.registry import StepRegistry
from sim_bench.serving.db_progress import DbProgressWriter


def _meta(name, requires=(), produces=(), depends_on=()):
    return StepMetadata(name=name, display_name=name, description="", category="test", requires=set(requires),
                        produces=set(produces), depends_on=list(depends_on))


class _Populate(BaseStep):
    def __init__(self):
        self._metadata = _meta("t_populate", produces={"out_list"})

    def process(self, context, config):
        context.out_list = [1, 2, 3]


class _Consume(BaseStep):
    def __init__(self):
        self._metadata = _meta("t_consume", requires={"out_list"}, produces={"result"}, depends_on=["t_populate"])

    def process(self, context, config):
        context.result = sum(context.out_list)


class _Boom(BaseStep):
    def __init__(self):
        self._metadata = _meta("t_boom", depends_on=["t_populate"])

    def process(self, context, config):
        raise RuntimeError("disk full")


def executor(*steps):
    registry = StepRegistry()
    for s in steps:
        registry.register(s)
    return PipelineExecutor(registry)


@pytest.fixture
def db(control_db_url):
    d = ControlDB(control_db_url)
    JobRepo(d).create("j1", runner="modal_gpu")
    return d


def statuses(db):
    return [(r.step, r.status) for r in RunStepRepo(db).rows("j1")]


class ut_RunStepRepo:
    def test_a_plan_is_every_step_pending_in_order(self, db):
        RunStepRepo(db).plan("j1", ["a", "b", "c"])
        assert statuses(db) == [("a", PENDING), ("b", PENDING), ("c", PENDING)]

    def test_start_and_end_record_status_times_and_error(self, db):
        repo = RunStepRepo(db)
        repo.plan("j1", ["a", "b"])
        repo.start("j1", 0, "a")
        repo.end("j1", 0, "a", ok=True, duration_ms=12)
        repo.start("j1", 1, "b")
        repo.end("j1", 1, "b", ok=False, duration_ms=3, error="disk full")
        a, b = repo.rows("j1")
        assert (a.status, a.duration_ms, a.error) == (COMPLETED, 12, None)
        assert a.started_at is not None and a.ended_at >= a.started_at
        assert (b.status, b.error) == (FAILED, "disk full")
        assert repo.done("j1") == [{"step": "a", "duration_ms": 12, "status": COMPLETED, "error": None},
                                   {"step": "b", "duration_ms": 3, "status": FAILED, "error": "disk full"}]

    def test_a_rerun_starts_from_a_clean_plan(self, db):
        repo = RunStepRepo(db)
        repo.plan("j1", ["a", "b"])
        repo.end("j1", 0, "a", ok=True, duration_ms=1)
        repo.plan("j1", ["a", "b"])
        assert statuses(db) == [("a", PENDING), ("b", PENDING)]

    def test_rows_go_with_their_job(self, db):
        RunStepRepo(db).plan("j1", ["a"])
        with db.session() as s:
            from sim_bench.control.models import Job
            s.delete(s.get(Job, "j1"))
        assert RunStepRepo(db).rows("j1") == []

    def test_a_new_step_has_no_checkpoint_yet(self, db):
        RunStepRepo(db).plan("j1", ["a"])
        assert [r.checkpoint_key for r in RunStepRepo(db).rows("j1")] == [None]

    def test_a_run_steps_table_from_before_checkpoints_gains_the_column(self, tmp_path):
        from sqlalchemy import create_engine, inspect, text
        url = f"sqlite:///{(tmp_path / 'old.db').as_posix()}"
        engine = create_engine(url)
        with engine.begin() as conn:   # run_steps as W5 first shipped it, without checkpoint_key
            conn.execute(text("CREATE TABLE run_steps (job_id VARCHAR(64) NOT NULL, position INTEGER NOT NULL, "
                              "step VARCHAR(80) NOT NULL, status VARCHAR(16) NOT NULL, started_at DATETIME, "
                              "ended_at DATETIME, duration_ms INTEGER, error TEXT, PRIMARY KEY (job_id, position))"))
        engine.dispose()
        ControlDB(url)
        engine = create_engine(url)
        assert "checkpoint_key" in {c["name"] for c in inspect(engine).get_columns("run_steps")}
        engine.dispose()

    def test_an_older_runs_steps_are_copied_in_once(self, db):
        repo = RunStepRepo(db)
        old = [{"step": "discover_images", "duration_ms": 5, "status": "completed", "error": None}]
        assert repo.backfill("j1", old) and not repo.backfill("j1", old)
        assert repo.done("j1") == old


class ut_StepTelemetry:
    def test_the_executor_names_each_step_before_it_runs_after_resolving(self):
        calls = []
        executor(_Populate, _Consume).execute(PipelineContext(), ["t_consume"], PipelineConfig(),
                                              on_step_start=lambda i, name, names: calls.append((i, name, names)))
        assert calls == [(0, "t_populate", ["t_populate", "t_consume"]),
                         (1, "t_consume", ["t_populate", "t_consume"])]

    def test_a_run_writes_every_executed_step_even_ones_the_plan_left_out(self, db):
        RunStepRepo(db).plan("j1", ["t_consume"])                        # what was asked for
        w = DbProgressWriter(db, "j1", ["t_consume"])
        executor(_Populate, _Consume).execute(PipelineContext(), ["t_consume"], PipelineConfig(),
                                              on_step_start=w.on_start, on_step_complete=w.on_step)
        assert statuses(db) == [("t_populate", COMPLETED), ("t_consume", COMPLETED)]
        assert all(r.duration_ms is not None for r in RunStepRepo(db).rows("j1"))
        progress = JobRepo(db).get("j1").progress
        assert "completed_steps" not in progress                          # the job row keeps only live state

    def test_a_failed_step_is_recorded_with_its_error(self, db):
        w = DbProgressWriter(db, "j1", ["t_boom"])
        res = executor(_Populate, _Boom).execute(PipelineContext(), ["t_boom"], PipelineConfig(fail_fast=True),
                                                 on_step_start=w.on_start, on_step_complete=w.on_step)
        assert not res.success
        rows = RunStepRepo(db).rows("j1")
        assert [(r.step, r.status) for r in rows] == [("t_populate", COMPLETED), ("t_boom", FAILED)]
        assert "disk full" in rows[1].error

    def test_a_run_that_dies_mid_step_leaves_that_step_running(self, db):
        """What a future resume reads: steps before it completed, this one started and never ended."""
        w = DbProgressWriter(db, "j1", ["a", "b", "c"])
        w.on_start(0, "a", ["a", "b", "c"])
        w.on_step(SimpleNamespace(step_name="a", success=True, duration_ms=4, error_message=None))
        w.on_start(1, "b", ["a", "b", "c"])                               # the worker dies here
        rows = RunStepRepo(db).rows("j1")
        assert [(r.step, r.status) for r in rows] == [("a", COMPLETED), ("b", RUNNING), ("c", PENDING)]
        assert rows[1].started_at is not None and rows[1].ended_at is None
        assert JobRepo(db).get("j1").progress["current_step"] == "b"

    def test_a_telemetry_write_that_fails_never_stops_the_run(self, db, monkeypatch):
        w = DbProgressWriter(db, "j1", ["a"])
        monkeypatch.setattr(RunStepRepo, "start", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db down")))
        w.on_start(0, "a", ["a"])                                         # logged, not raised
        w.on_step(SimpleNamespace(step_name="a", success=True, duration_ms=1, error_message=None))
        assert statuses(db) == [("a", COMPLETED)]
