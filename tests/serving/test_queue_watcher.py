"""spec-120 R9 after SIGHTING-164: the queue runs only while it has work, so Neon can sleep in between.

The watcher ticks the real ``JobDispatcher`` on the test database; the clock and the sleep are fakes, and a "sleep"
is where the world moves on (a run ends). Limits are production defaults (max_running 2).
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.control.models import Account
from sim_bench.public_api.limits import load_limits
from sim_bench.serving.dispatcher import JobDispatcher
from sim_bench.serving.queue_kick import ModalQueueKick, NoKick
from sim_bench.serving.queue_watcher import QueueWatcher
from tests.serving.test_dispatcher import Starter, queue, status

T0 = datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def db(control_db_url):
    db = ControlDB(control_db_url)
    with db.session() as s:
        s.add(Account(id="user_1", email="ann@example.com", created_at=T0))
    return db


class FakeTime:
    """``sleep`` advances ``now`` and runs ``on_sleep`` (what happens in the world meanwhile)."""

    def __init__(self, on_sleep=None):
        self.now, self.sleeps, self.on_sleep = 0.0, [], on_sleep

    def clock(self):
        return self.now

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s
        if self.on_sleep:
            self.on_sleep(len(self.sleeps))


def finish(db, job_id):
    repo = JobRepo(db)
    for to in ("running", "loading", "succeeded"):
        repo.transition(job_id, to)


def watcher(db, t, start=None, **kw):
    d = JobDispatcher(db, start=start or Starter(), max_running=load_limits().max_running)
    return QueueWatcher(d, clock=t.clock, sleep=t.sleep, **kw)


class ut_QueueWatcher:
    def test_an_empty_queue_ticks_once_and_stops(self, db):
        t = FakeTime()
        res = watcher(db, t).run()
        assert (res.ticks, res.started, res.handoff) == (1, 0, False)
        assert t.sleeps == []                                   # never waits: Neon is left alone at once

    def test_runs_until_every_job_is_done_then_stops(self, db):
        """Three jobs, two slots: the third starts on the tick after a run ends; the watcher stops when all end."""
        queue(db, "a", "b", "c")

        def world(n):
            if n == 1:
                finish(db, "a")                                 # a slot frees up
            if n == 2:
                finish(db, "b")
                finish(db, "c")

        t, start = FakeTime(world), Starter()
        res = watcher(db, t, start=start).run()
        assert start.started == ["a", "b", "c"]
        assert (res.ticks, res.started, res.handoff) == (3, 3, False)
        assert t.sleeps == [60.0, 60.0]                         # production poll

    def test_a_live_run_keeps_it_watching(self, db):
        """Nothing queued, one run live: keep ticking (the stuck-run watchdog lives in tick) until it ends."""
        queue(db, "a")
        JobRepo(db).transition("a", "staging")

        def world(n):
            if n == 3:
                finish(db, "a")

        t = FakeTime(world)
        res = watcher(db, t).run()
        assert (res.ticks, res.handoff) == (4, False) and len(t.sleeps) == 3

    def test_hands_off_before_the_time_limit(self, db):
        queue(db, "a")
        JobRepo(db).transition("a", "staging")                  # never ends in this test
        t = FakeTime()
        res = watcher(db, t, max_s=300).run()
        assert res.handoff and res.ran_s + 60 >= 300 and res.ran_s < 300
        assert status(db, "a") == "staging"

    def test_the_owners_own_runs_never_keep_it_awake(self, db):
        queue(db, "mine", owner=None)
        JobRepo(db).transition("mine", "staging")
        t = FakeTime()
        res = watcher(db, t).run()
        assert (res.ticks, res.handoff) == (1, False) and t.sleeps == []

    def test_production_defaults_stay_under_modals_timeout(self, db):
        w = QueueWatcher(JobDispatcher(db, start=Starter()))
        assert w.poll_s == 60.0 and w.max_s + w.poll_s <= 3600      # watch_queue timeout=3600


class ut_QueueKick:
    def test_no_kick_counts(self):
        k = NoKick()
        k.kick()
        k.kick()
        assert k.kicks == 2

    def test_a_modal_failure_never_reaches_the_caller(self, monkeypatch, caplog):
        """Modal unreachable or the app not deployed: the upload still succeeds; the daily sweep starts the job."""
        import modal

        def boom(*a, **kw):
            raise ConnectionError("modal down")

        monkeypatch.setattr(modal.Function, "from_name", boom)
        with caplog.at_level("WARNING", logger="sim_bench.serving.queue_kick"):
            ModalQueueKick().kick()
        assert "queue kick failed" in caplog.text

    def test_spawns_watch_queue_on_the_cpu_app(self, monkeypatch):
        import modal

        seen = []

        class Fn:
            def spawn(self):
                seen.append("spawn")
                return type("Call", (), {"object_id": "fc-1"})()

        monkeypatch.setattr(modal.Function, "from_name", lambda app, fn: seen.append((app, fn)) or Fn())
        ModalQueueKick().kick()
        assert seen == [("albumify-curator-cpu", "watch_queue"), "spawn"]
