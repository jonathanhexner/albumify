"""spec-120 R9: queued public jobs start in order, at most ``max_running`` at once, within the spend cap; a restart
loses nothing; the owner's own runs are never touched. Limits are production defaults (max_running 2, $50 cap)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import update

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.control.models import Account, Job, Upload
from sim_bench.public_api.limits import SpendGuard, load_limits
from sim_bench.serving.dispatcher import JobDispatcher
from sim_bench.serving.run_watchdog import RunWatchdog

T0 = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


class Starter:
    """Stands in for ``stage_upload.spawn``: records the order, can fail."""

    def __init__(self, fail=None):
        self.started, self.fail = [], fail or {}

    def __call__(self, job_id):
        if job_id in self.fail:
            raise self.fail[job_id]
        self.started.append(job_id)
        return f"fc-stage-{job_id}"


@pytest.fixture
def db(control_db_url):
    db = ControlDB(control_db_url)
    with db.session() as s:
        s.add(Account(id="user_1", email="ann@example.com", created_at=T0))
    return db


def queue(db, *ids, owner="user_1"):
    repo = JobRepo(db)
    for i, job_id in enumerate(ids):
        repo.create(job_id, runner="modal_gpu", owner_id=owner, n_inputs=10)
        with db.session() as s:          # created a minute apart, in the order given
            s.execute(update(Job).where(Job.id == job_id).values(created_at=T0 + timedelta(minutes=i)))


def status(db, job_id):
    return JobRepo(db).get(job_id).status


class ut_JobDispatcher:
    def test_order_and_two_at_a_time(self, db):
        queue(db, "a", "b", "c")
        start = Starter()
        d = JobDispatcher(db, start=start, max_running=load_limits().max_running)
        assert d.tick() == 2 and start.started == ["a", "b"]
        assert [status(db, j) for j in "abc"] == ["staging", "staging", "queued"]
        assert JobRepo(db).get("a").call_id == "fc-stage-a"
        assert d.tick() == 0                                   # both slots taken
        JobRepo(db).transition("a", "running")
        JobRepo(db).transition("a", "loading")
        JobRepo(db).transition("a", "succeeded")
        assert d.tick() == 1 and start.started == ["a", "b", "c"]

    def test_a_restart_loses_nothing(self, db):
        """The queue is the jobs table: a new dispatcher (a new process, a new container) starts where it was."""
        queue(db, "a", "b", "c")
        JobDispatcher(db, start=Starter(), max_running=2).tick()
        for j in "ab":
            JobRepo(db).fail(j, "done for the test")
        again = Starter()
        assert JobDispatcher(ControlDB(db.url), start=again, max_running=2).tick() == 1 and again.started == ["c"]

    def test_the_owners_own_runs_are_never_started_or_counted(self, db):
        queue(db, "mine-1", "mine-2", owner=None)
        JobRepo(db).transition("mine-1", "staging")             # the owner's run, live on this PC
        queue(db, "a")
        start = Starter()
        assert JobDispatcher(db, start=start, max_running=1).tick() == 1 and start.started == ["a"]
        assert status(db, "mine-2") == "queued"

    def test_a_job_is_claimed_once(self, db):
        queue(db, "a")
        d1, d2 = JobDispatcher(db, start=Starter(), max_running=2), JobDispatcher(db, start=Starter(), max_running=2)
        assert d1._claim("a") and not d2._claim("a")

    def test_modal_unreachable_leaves_the_job_queued(self, db):
        queue(db, "a")
        d = JobDispatcher(db, start=Starter(fail={"a": ConnectionError("dns")}), max_running=2,
                          unreachable=lambda e: isinstance(e, ConnectionError))
        assert d.tick() == 0 and status(db, "a") == "queued"
        assert any("back in the queue" in e.message for e in JobRepo(db).events("a"))
        assert JobDispatcher(db, start=Starter(), max_running=2).tick() == 1

    def test_any_other_start_error_fails_the_job(self, db):
        queue(db, "a", "b")
        d = JobDispatcher(db, start=Starter(fail={"a": RuntimeError("no such function")}), max_running=2)
        assert d.tick() == 1
        assert status(db, "a") == "failed" and "no such function" in JobRepo(db).get("a").error
        assert status(db, "b") == "staging"

    def test_a_later_call_id_is_never_overwritten(self, db):
        """stage_upload can put the GPU run's call id on the job before the dispatcher records the staging call."""
        queue(db, "a")

        def quick(job_id):
            JobRepo(db).transition(job_id, "running")
            JobRepo(db).set_progress(job_id, None, heartbeat=False, call_id="fc-gpu-a")
            return "fc-stage-a"

        JobDispatcher(db, start=quick, max_running=2).tick()
        assert JobRepo(db).get("a").call_id == "fc-gpu-a"

    def test_nothing_starts_while_the_month_is_over_the_cap(self, db):
        queue(db, "a")
        with db.session() as s:
            s.add(Upload(id="other", account_id="user_1", files=[], n_photos=0, total_bytes=0, runner="modal_gpu",
                         estimated_dollars=50.5, created_at=datetime.now(timezone.utc),
                         completed_at=datetime.now(timezone.utc)))
        limits = load_limits()
        start = Starter()
        assert JobDispatcher(db, start=start, max_running=2, spend=SpendGuard(db, limits)).tick() == 0
        assert start.started == [] and status(db, "a") == "queued"

    def test_the_watchdog_runs_first(self, db):
        class Remote:
            def status(self, call_id):
                return "failed: TimeoutError"

            def cancel(self, call_id):
                pass

        queue(db, "a", "b")
        JobDispatcher(db, start=Starter(), max_running=1).tick()   # a: staging, call fc-stage-a
        d = JobDispatcher(db, start=Starter(), max_running=1, watchdog=RunWatchdog(db, Remote()))
        assert d.tick() == 1                                       # a's dead call frees its slot for b
        assert status(db, "a") == "failed" and status(db, "b") == "staging"


def test_the_watchdog_skips_a_job_handed_to_its_gpu_run(db):
    """The staging call ends once it has started the GPU run; that must not fail the job."""
    queue(db, "a")
    repo = JobRepo(db)
    repo.transition("a", "staging")
    repo.set_progress("a", None, heartbeat=False, call_id="fc-stage-a")

    class Remote:
        def status(self, call_id):
            if call_id == "fc-stage-a":                # stage_upload finishes and hands over meanwhile
                repo.transition("a", "running")
                repo.set_progress("a", None, heartbeat=False, call_id="fc-gpu-a")
                return "done"
            return "running"

        def cancel(self, call_id):
            raise AssertionError("nothing to cancel")

    assert RunWatchdog(db, Remote()).reconcile() == 0
    assert status(db, "a") == "running" and repo.get("a").call_id == "fc-gpu-a"
