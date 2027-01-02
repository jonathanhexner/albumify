"""SIGHTING-168: per-step memory lines, peak RSS on the step result and row, and the local start guard.
psutil and the free-commit reader are mocked: no real memory numbers are asserted."""
from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest

import sim_bench.utils.memory_telemetry as mt
from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.config import PipelineConfig
from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.executor import PipelineExecutor
from sim_bench.pipeline.registry import StepRegistry

GB = 1024 ** 3


class _FakeProcess:
    def __init__(self, rss_values):
        self._rss = list(rss_values)

    def memory_info(self):
        rss = self._rss.pop(0) if len(self._rss) > 1 else self._rss[0]
        return SimpleNamespace(rss=rss, peak_wset=9 * GB)


@pytest.fixture
def fake_memory(monkeypatch):
    def install(rss_values, available_gb=10.0, commit_free_gb=8.0):
        proc = _FakeProcess(rss_values)
        fake = SimpleNamespace(Process=lambda: proc, Error=Exception,
                               virtual_memory=lambda: SimpleNamespace(available=available_gb * GB))
        monkeypatch.setattr(mt, "psutil", fake)
        monkeypatch.setattr(mt, "commit_free_mb", lambda: None if commit_free_gb is None else commit_free_gb * 1024)
    return install


class _Step(BaseStep):
    def __init__(self):
        self._metadata = StepMetadata(name="t_mem", display_name="t", description="t", category="test",
                                      requires=set(), produces=set(), depends_on=[], config_schema={})

    def process(self, context, config):
        pass


def test_probe_tracks_the_step_peak_and_formats_one_line(fake_memory):
    fake_memory([1 * GB, 3 * GB, 2 * GB])              # start sample, a peak, then after
    with mt.StepMemoryProbe(interval_s=60) as probe:
        probe._sample()                               # what the sampler thread does every interval
    assert probe.peak_rss_mb == pytest.approx(3 * 1024)
    line = probe.line("triage_content")
    assert line == ("memory after triage_content: rss 2.0 GB, step peak 3.0 GB, process peak 9.0 GB, "
                    "available 10.0 GB, free commit 8.0 GB")


def test_executor_logs_memory_per_step_and_puts_peak_on_the_result(fake_memory, caplog):
    fake_memory([2 * GB])
    registry = StepRegistry()
    registry.register(_Step)
    with caplog.at_level(logging.INFO, logger="sim_bench.pipeline.executor"):
        result = PipelineExecutor(registry).execute(PipelineContext(), ["t_mem"], PipelineConfig())
    assert result.success
    assert result.step_results[0].peak_rss_mb == pytest.approx(2048.0)
    assert sum("memory after t_mem: rss 2.0 GB" in r.getMessage() for r in caplog.records) == 1


def test_a_failing_probe_never_stops_the_step(monkeypatch):
    def broken():
        raise OSError("no access")
    monkeypatch.setattr(mt, "psutil", SimpleNamespace(Process=broken, Error=Exception))
    with mt.StepMemoryProbe() as probe:
        pass
    assert probe.peak_rss_mb is None and probe.line("x") == "memory after x: not measured"


class TestStartGuard:
    def test_refuses_below_the_floor_naming_the_numbers(self, fake_memory, monkeypatch):
        fake_memory([1 * GB], available_gb=3.0, commit_free_gb=2.5)
        monkeypatch.delenv(mt.MIN_FREE_COMMIT_ENV, raising=False)
        with pytest.raises(mt.LowCommitError) as e:
            mt.check_commit_floor()
        msg = str(e.value)
        assert "free commit is 2.5 GB" in msg and "6.0 GB floor" in msg and "available memory 3.0 GB" in msg

    def test_passes_above_the_floor(self, fake_memory, monkeypatch):
        fake_memory([1 * GB], commit_free_gb=7.0)
        monkeypatch.delenv(mt.MIN_FREE_COMMIT_ENV, raising=False)
        mt.check_commit_floor()

    def test_floor_is_configurable_and_zero_turns_it_off(self, fake_memory, monkeypatch):
        fake_memory([1 * GB], commit_free_gb=2.5)
        monkeypatch.setenv(mt.MIN_FREE_COMMIT_ENV, "2")
        mt.check_commit_floor()
        monkeypatch.setenv(mt.MIN_FREE_COMMIT_ENV, "0")
        mt.check_commit_floor()
        monkeypatch.setenv(mt.MIN_FREE_COMMIT_ENV, "3")
        with pytest.raises(mt.LowCommitError):
            mt.check_commit_floor()

    def test_skipped_where_commit_cannot_be_read(self, fake_memory):
        fake_memory([1 * GB], commit_free_gb=None)
        mt.check_commit_floor(100.0)

    def test_only_the_local_worker_gets_the_guard(self, monkeypatch, tmp_path):
        from sim_bench.serving import runners

        monkeypatch.setenv("ALBUMIFY_CONTROL_DB_URL", f"sqlite:///{(tmp_path / 'c.db').as_posix()}")
        local, _, _ = runners.worker_curator(tmp_path / "jobs", runner="local")
        assert local._start_guard is mt.check_commit_floor
        monkeypatch.setattr(runners, "require_shared_db", lambda runner: None)
        cloud, _, _ = runners.worker_curator(tmp_path / "jobs2", runner="modal_gpu")
        assert cloud._start_guard is None


def test_peak_rss_is_stored_on_the_step_row(tmp_path):
    from sim_bench.control.db import ControlDB
    from sim_bench.control.run_steps import RunStepRepo
    from sim_bench.control.jobs import JobRepo

    db = ControlDB(f"sqlite:///{(tmp_path / 'c.db').as_posix()}")
    job_id = "job1"
    JobRepo(db).create(job_id, runner="local")
    repo = RunStepRepo(db)
    repo.plan(job_id, ["a"])
    repo.end(job_id, 0, "a", ok=True, duration_ms=5, peak_rss_mb=2047.6)
    assert repo.rows(job_id)[0].peak_rss_mb == 2048
