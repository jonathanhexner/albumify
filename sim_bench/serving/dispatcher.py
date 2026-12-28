"""Start the public site's queued jobs (spec-120 R9). Runs on Modal, so this PC can be off: ``QueueWatcher`` calls
``tick()`` while public jobs are queued or live, started by an upload's kick (never a fast clock: SIGHTING-164).

    tick()   1. fail runs whose worker is gone (``RunWatchdog``: nobody else watches public runs)
             2. free slots = max_running - public jobs live now; none while the month is over the spend cap
             3. claim the oldest queued public jobs, one at a time: ``queued -> staging`` only if still queued,
                so two ticks can never start the same job
             4. start each one (``start(job_id) -> call id``: the ``stage_upload`` Modal call) and put the call id
                on the job; Modal unreachable -> back to queued for the next tick, any other error -> failed

The queue is the ``jobs`` table (status ``queued``, ``owner_id`` set), oldest first: restarting the API or this
function loses nothing. The owner's own runs (``owner_id`` NULL) are never touched; they start on the owner's click.
"""
from __future__ import annotations

import logging
from typing import Callable, List

from sqlalchemy import func, select, update

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import LIVE, QUEUED, STAGING, JobRepo, this_worker
from sim_bench.control.models import Account, Job, JobEvent

logger = logging.getLogger(__name__)

__all__ = ["JobDispatcher", "DELETED_OWNERS"]

DELETED_OWNERS = select(Account.id).where(Account.deleted_at.is_not(None)).scalar_subquery()


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


class JobDispatcher:
    def __init__(self, db: ControlDB, *, start: Callable[[str], str], max_running: int = 2,
                 spend=None, watchdog=None, unreachable: Callable[[BaseException], bool] = lambda e: False):
        """``start``: begins one claimed job, returns its call id. ``spend``: a ``SpendGuard`` (None = no cap).
        ``watchdog``: a ``RunWatchdog`` run first on every tick. ``unreachable(e)``: True when ``e`` only says
        Modal could not be reached (``detached_modal.unreachable``)."""
        self.db, self._start, self.max_running = db, start, max_running
        self.spend, self.watchdog, self._unreachable = spend, watchdog, unreachable
        self.repo = JobRepo(db)

    def live(self) -> int:
        with self.db.read_session() as s:
            return int(s.scalar(select(func.count(Job.id)).where(Job.owner_id.is_not(None),
                                                                 Job.status.in_(LIVE))))

    def queued(self, limit: int) -> List[str]:
        with self.db.read_session() as s:
            # a deleted queued job is not started (spec-120 R13), nor one of a deleted account: a job queued in the
            # moment the account was deleted has no deleted_at of its own (review 2026-12-28 M1)
            return list(s.scalars(select(Job.id).where(Job.owner_id.is_not(None), Job.status == QUEUED,
                                                       Job.deleted_at.is_(None), Job.owner_id.not_in(DELETED_OWNERS))
                                  .order_by(Job.created_at, Job.id).limit(limit)))

    def _claim(self, job_id: str) -> bool:
        """queued -> staging, only if nobody else has (one UPDATE: atomic on SQLite and Postgres)."""
        with self.db.session() as s:
            n = s.execute(update(Job).where(Job.id == job_id, Job.status == QUEUED)
                          .values(status=STAGING, worker=this_worker())).rowcount
            if n == 1:
                s.add(JobEvent(job_id=job_id, ts=_now(), kind="status", message=STAGING))
        return n == 1

    def _unclaim(self, job_id: str, why: str) -> None:
        with self.db.session() as s:
            s.execute(update(Job).where(Job.id == job_id, Job.status == STAGING, Job.call_id.is_(None))
                      .values(status=QUEUED, worker=None))
            s.add(JobEvent(job_id=job_id, ts=_now(), kind="info", message=f"back in the queue: {why}"))

    def _record_call(self, job_id: str, call_id: str) -> None:
        """The staging call's id, unless ``stage_upload`` already put the GPU run's id there (it can be quicker
        than this write): never overwrite a later call id with an earlier one."""
        with self.db.session() as s:
            s.execute(update(Job).where(Job.id == job_id, Job.call_id.is_(None), Job.status == STAGING)
                      .values(call_id=call_id, progress={"stage": "preparing photos"}))

    def tick(self) -> int:
        """One pass; returns how many jobs were started."""
        if self.watchdog is not None:
            try:
                self.watchdog.reconcile()
            except Exception:
                logger.exception("watchdog pass failed")
        if self.spend is not None and self.spend.spent_this_month() > self.spend.limits.spend_cap_dollars:
            logger.warning("dispatcher: the month is over the spend cap; nothing started")
            return 0
        slots = self.max_running - self.live()
        if slots <= 0:
            return 0
        started = 0
        for job_id in self.queued(slots):
            if not self._claim(job_id):
                continue                       # another tick took it
            try:
                call_id = self._start(job_id)
            except Exception as e:
                if self._unreachable(e):
                    self._unclaim(job_id, f"Modal could not be reached ({type(e).__name__})")
                    logger.info("job %s: Modal unreachable, left queued", job_id)
                    continue
                logger.exception("job %s: could not be started", job_id)
                self.repo.fail(job_id, f"could not be started: {type(e).__name__}: {e}")
                continue
            self._record_call(job_id, call_id)
            logger.info("job %s: started, call %s", job_id, call_id)
            started += 1
        return started
