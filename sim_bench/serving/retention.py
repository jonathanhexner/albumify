"""Original uploads are deleted 7 days after upload (spec-120 R14; owner re-confirmed 2026-12-28, ROADMAP decision 26:
full-size photos carry GPS, so they are kept no longer than needed).

    RetentionSweeper.calc(SweepInputs(now)) -> SweepResult

        each ``uploads`` row with its own originals (``originals_of`` NULL: a re-run has none), not swept yet
        (``originals_deleted_at`` NULL), completed more than ``retention_days`` ago (an upload never completed:
        created more than that ago)
            kept while a job still has to read them: the upload's own job, or a re-run reading them
            (``uploads.originals_of``), queued or staging (W6b review F4: ``rerun_days == retention_days`` is
            allowed, so a re-run accepted at day 6.9 is staged after day 7)
            else R2 ``uploads/<id>/`` deleted and ``originals_deleted_at`` set (the next sweep skips it)

What stays: the 768 px working copies on Modal (their own 7-day rule, ``input_retention.purge``), and the album's
display and view copies and face crops, until the user deletes the album (``AlbumDeleter``). Run daily by the Modal
``sweep`` function with the album purge. Light imports: it runs on Modal's small image.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional

from sqlalchemy import func, select, update
from sqlalchemy.orm import aliased

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import QUEUED, STAGING
from sim_bench.control.models import Job, Upload
from sim_bench.storage.object_store import ObjectStore
from sim_bench.utils.boundary_log import log_boundary

logger = logging.getLogger(__name__)

__all__ = ["RetentionSweeper", "SweepInputs", "SweepResult", "STILL_NEEDED"]

STILL_NEEDED = (QUEUED, STAGING)        # a job in these has not read its originals yet


@dataclass(frozen=True, slots=True)
class SweepInputs:
    now: datetime


@dataclass
class SweepResult:
    deleted: List[str] = field(default_factory=list)     # uploads whose originals were deleted
    kept: List[str] = field(default_factory=list)        # due, but a queued or staging job still reads them
    failed: List[str] = field(default_factory=list)      # a store error, logged; the next sweep tries again
    n_objects: int = 0


def _now() -> datetime:
    return datetime.now(timezone.utc)


class RetentionSweeper:
    def __init__(self, db: ControlDB, uploads: ObjectStore, *, retention_days: int = 7,
                 clock: Callable[[], datetime] = _now):
        """``uploads``: the originals (R2 under ``uploads/``); ``retention_days``: ``Limits.retention_days``."""
        self.db, self.uploads, self.retention_days, self._clock = db, uploads, retention_days, clock

    def due(self, now: datetime) -> List[tuple]:
        """(upload id, still needed) for every upload whose originals are past ``retention_days``. One query."""
        cutoff = now - timedelta(days=self.retention_days)
        reader = aliased(Upload)                                 # the uploads rows reading these originals
        needed = (select(func.count()).select_from(reader)
                  .join(Job, Job.id == reader.id)
                  .where(func.coalesce(reader.originals_of, reader.id) == Upload.id,
                         Job.status.in_(STILL_NEEDED))
                  .correlate(Upload).scalar_subquery())
        with self.db.read_session() as s:
            return [(r.id, bool(r.needed)) for r in s.execute(
                select(Upload.id, needed.label("needed"))
                .where(Upload.originals_of.is_(None), Upload.originals_deleted_at.is_(None),
                       func.coalesce(Upload.completed_at, Upload.created_at) <= cutoff)
                .order_by(Upload.id))]

    def calc(self, inputs: Optional[SweepInputs] = None) -> SweepResult:
        now = inputs.now if inputs is not None else self._clock()
        with log_boundary("job retention_sweep", now.date()):
            return self._sweep(now)

    def _sweep(self, now: datetime) -> SweepResult:
        res = SweepResult()
        for upload_id, needed in self.due(now):
            if needed:
                res.kept.append(upload_id)
                continue
            try:
                res.n_objects += self.uploads.delete_prefix(f"{upload_id}/")
                with self.db.session() as s:
                    s.execute(update(Upload).where(Upload.id == upload_id).values(originals_deleted_at=now))
            except Exception:
                logger.exception("retention: originals of upload %s not deleted; the next sweep tries again",
                                 upload_id)
                res.failed.append(upload_id)
                continue
            res.deleted.append(upload_id)
        logger.info("retention: originals of %d uploads deleted (%d files); %d kept for a queued job, %d failed",
                    len(res.deleted), res.n_objects, len(res.kept), len(res.failed))
        return res
