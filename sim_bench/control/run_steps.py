"""Each run's steps, one row per step (spec-120 R17): the planned list, then when each step started and ended.

    plan(job_id, steps)                      the steps a run will execute, all ``pending`` (replaces older rows:
                                              a re-run with the same id starts from a clean plan)
    start(job_id, position, step)            the step began (``running``, started_at)
    end(job_id, position, step, ok, ...)     the step ended (``completed`` / ``failed``, ended_at, duration, error,
                                              peak RSS in MB: SIGHTING-168)
    rows(job_id) / done(job_id)              read back; ``done`` in the shape the app shows (step, duration_ms,
                                              status, error), finished steps only

A run that dies mid-step keeps that step ``running`` with no end: what a future resume would start from. Writes
are one statement each; a failed write is the caller's to log (the run must not stop for its telemetry).
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence

from sqlalchemy import delete, select

from sim_bench.control.db import ControlDB
from sim_bench.control.models import RunStep

logger = logging.getLogger(__name__)

__all__ = ["RunStepRepo", "PENDING", "RUNNING", "COMPLETED", "FAILED"]

PENDING, RUNNING, COMPLETED, FAILED = "pending", "running", "completed", "failed"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class RunStepRepo:
    def __init__(self, db: ControlDB):
        self._db = db

    def plan(self, job_id: str, steps: Sequence[str], session=None) -> None:
        """The run's steps in order, all pending. ``session``: write inside the caller's transaction."""
        rows = [RunStep(job_id=job_id, position=i, step=name, status=PENDING) for i, name in enumerate(steps)]
        if session is not None:
            session.execute(delete(RunStep).where(RunStep.job_id == job_id))
            session.add_all(rows)
            return
        with self._db.session() as s:
            s.execute(delete(RunStep).where(RunStep.job_id == job_id))
            s.add_all(rows)

    def start(self, job_id: str, position: int, step: str) -> None:
        with self._db.session() as s:
            row = s.get(RunStep, (job_id, position))
            if row is None:                        # not in the plan (an older run, a hand-made job): add it
                row = RunStep(job_id=job_id, position=position, step=step)
                s.add(row)
            row.step, row.status, row.started_at = step, RUNNING, _now()
            row.ended_at = row.duration_ms = row.error = None

    def end(self, job_id: str, position: int, step: str, *, ok: bool, duration_ms: Optional[int] = None,
            error: Optional[str] = None, peak_rss_mb: Optional[float] = None) -> None:
        with self._db.session() as s:
            row = s.get(RunStep, (job_id, position))
            if row is None:
                row = RunStep(job_id=job_id, position=position, step=step)
                s.add(row)
            row.step, row.status, row.ended_at = step, COMPLETED if ok else FAILED, _now()
            row.duration_ms = int(duration_ms) if duration_ms is not None else None
            row.error = error
            row.peak_rss_mb = int(round(peak_rss_mb)) if peak_rss_mb is not None else None

    def rows(self, job_id: str) -> List[RunStep]:
        with self._db.read_session() as s:
            return list(s.scalars(select(RunStep).where(RunStep.job_id == job_id).order_by(RunStep.position)))

    def done(self, job_id: str) -> List[Dict]:
        """Finished steps in order, as the app shows them (the old ``completed_steps`` shape)."""
        return [{"step": r.step, "duration_ms": r.duration_ms, "status": r.status, "error": r.error}
                for r in self.rows(job_id) if r.status in (COMPLETED, FAILED)]

    def has_rows(self, job_id: str) -> bool:
        with self._db.read_session() as s:
            return s.scalar(select(RunStep.position).where(RunStep.job_id == job_id).limit(1)) is not None

    def backfill(self, job_id: str, recorded: Sequence[Dict]) -> bool:
        """Copy an older run's recorded steps in once (spec-120 R17). False if it has rows already."""
        if self.has_rows(job_id) or not recorded:
            return False
        with self._db.session() as s:
            s.add_all([RunStep(job_id=job_id, position=i, step=str(d.get("step")),
                               status=d.get("status") or COMPLETED, duration_ms=d.get("duration_ms"),
                               error=d.get("error")) for i, d in enumerate(recorded)])
        return True
