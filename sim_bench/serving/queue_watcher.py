"""Run the public job queue only while it has work (spec-120 R9, SIGHTING-164).

    run()   loop: JobDispatcher.tick()   (watchdog, spend cap, claim + start: unchanged)
                  stop when no public job is queued or live
                  stop at max_s with handoff=True, so the caller starts a successor (Modal's function timeout)
                  else sleep poll_s

Started by a kick (an upload's completion) or the daily sweep, never by a fast clock: between runs nothing queries
Neon, so it suspends after 5 min idle. Ticking while jobs are live keeps the stuck-run watchdog working and fills a
slot as soon as a run ends.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Callable

from sqlalchemy import and_, func, or_, select

from sim_bench.control.jobs import LIVE, QUEUED
from sim_bench.control.models import Job
from sim_bench.serving.dispatcher import DELETED_OWNERS, JobDispatcher
from sim_bench.utils.boundary_log import log_boundary

logger = logging.getLogger(__name__)

__all__ = ["QueueWatcher", "WatchResult"]


@dataclass(frozen=True)
class WatchResult:
    ticks: int
    started: int
    ran_s: float
    handoff: bool          # stopped at max_s with work left: start a successor


class QueueWatcher:
    def __init__(self, dispatcher: JobDispatcher, *, poll_s: float = 60.0, max_s: float = 3300.0,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        """``max_s`` stays under the Modal function's timeout (3600 s) so the handoff happens before a kill."""
        self.dispatcher, self.poll_s, self.max_s = dispatcher, poll_s, max_s
        self._clock, self._sleep = clock, sleep

    def has_work(self) -> bool:
        """A public job is live, or queued and not deleted (the dispatcher never starts a deleted one); the owner's
        own runs, ``owner_id`` NULL, never count."""
        with self.dispatcher.db.read_session() as s:
            n = s.scalar(select(func.count(Job.id)).where(
                Job.owner_id.is_not(None),
                or_(Job.status.in_(LIVE), and_(Job.status == QUEUED, Job.deleted_at.is_(None),
                                               Job.owner_id.not_in(DELETED_OWNERS)))))
        return bool(n)

    def run(self) -> WatchResult:
        with log_boundary("job queue_watcher", "watch"):
            return self._watch()

    def _watch(self) -> WatchResult:
        t0, ticks, started = self._clock(), 0, 0
        while True:
            started += self.dispatcher.tick()
            ticks += 1
            ran = self._clock() - t0
            if not self.has_work():
                logger.info("queue empty after %d ticks, %d started, %.0f s: watcher stops", ticks, started, ran)
                return WatchResult(ticks, started, ran, handoff=False)
            if ran + self.poll_s >= self.max_s:
                logger.info("watcher at its time limit with work left (%d ticks): handing off", ticks)
                return WatchResult(ticks, started, ran, handoff=True)
            self._sleep(self.poll_s)
