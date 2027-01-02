"""A user reports a photo in one of their albums (spec-120 R15): ``POST /v1/reports`` -> one ``content_reports`` row.

    ReportService.report(account, job_id, photo_id, reason, contact=None) -> ContentReport, or None (404)

        a deleted account reports nothing (409, ``AccountDeleted``)
        reason cleaned like a name (``names.clean_text``): empty or past ``max_report`` -> 422 ``report.bad_reason``
        at most ``reports_per_day`` per account in 24 h -> 429 ``report.too_many`` (a bound on rows one user writes)
        the photo must be in an album of the account that is not deleted (one query); else None -> 404
        contact (spec-122 T0.5, optional): where the reporter may be answered, cleaned the same way; never logged

Nothing else happens yet: the owner reads the table. The words a user sees come from ``configs/wording/en.yaml``
(section ``report``).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from sqlalchemy import func, select

from sim_bench.control.db import ControlDB
from sim_bench.control.models import Account, ContentReport, Job, Photo
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.limits import Limits, load_limits
from sim_bench.public_api.names import clean_text
from sim_bench.public_api.wording import Wording, load_wording

logger = logging.getLogger(__name__)

__all__ = ["ReportService", "ReportRefused", "BAD_REASON", "TOO_MANY"]

BAD_REASON, TOO_MANY = "bad_reason", "too_many"       # wording keys, section report


class ReportRefused(Exception):
    """A report that cannot be taken (``status`` 422 bad reason, 429 too many today); the message is the wording
    file's."""

    def __init__(self, message: str, key: str, status: int):
        super().__init__(message)
        self.key, self.status = key, status


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ReportService:
    def __init__(self, db: ControlDB, limits: Optional[Limits] = None, wording: Optional[Wording] = None, *,
                 clock: Callable[[], datetime] = _now):
        self.db, self._clock = db, clock
        self.limits = limits or load_limits()
        self.wording = wording or load_wording()

    def _refuse(self, key: str, status: int) -> ReportRefused:
        return ReportRefused(self.wording.report[key], key, status)

    def report(self, account: Account, job_id: str, photo_id: str, reason: str,
               contact: Optional[str] = None) -> Optional[ContentReport]:
        """Record the report; None if the photo is not in one of the account's (not deleted) albums."""
        AccountRepo.require_active(account)
        reason, contact = clean_text(reason), clean_text(contact or "") or None
        if not reason or len(reason) > self.limits.max_report:
            raise self._refuse(BAD_REASON, 422)
        now = self._clock()
        with self.db.session() as s:
            today = s.scalar(select(func.count()).select_from(ContentReport).where(
                ContentReport.account_id == account.id, ContentReport.created_at > now - timedelta(days=1)))
            if today >= self.limits.reports_per_day:
                raise self._refuse(TOO_MANY, 429)
            found = s.scalar(select(Photo.photo_id).join(Job, Job.id == Photo.job_id).where(
                Photo.job_id == job_id, Photo.photo_id == photo_id, Job.owner_id == account.id,
                Job.deleted_at.is_(None)))
            if found is None:
                return None
            row = ContentReport(account_id=account.id, job_id=job_id, photo_id=photo_id, reason=reason,
                                created_at=now, contact=contact)
            s.add(row)
        logger.info("content report on album %s photo %s", job_id, photo_id)
        return row
