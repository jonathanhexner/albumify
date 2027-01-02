"""Delete with a 30-day restorable copy, restore, purge (spec-120 R13, owner 2026-12-19).

    delete_album(account, job)    the album is hidden at once (``jobs.deleted_at``): every public read, edit and
                                  re-run skips it (404); 409 while it is being made; asked again, the same answer;
                                  its share link is removed (spec-123 R4: restoring never revives it)
    restore_album(account, job)   within ``restore_days`` (30) it is back as it was; later 410
    purge_album(account, job)     "delete for good now" (spec-122 R11): deleted or not, removed at once like the
                                  daily purge; 409 while it, or a re-run reading its originals, is being made. Its
                                  ``uploads`` row stays while it counts in this month's quota (file names and name
                                  wiped), and a later month's ``purge_expired`` removes it
    delete_account(account)       the account (``accounts.deleted_at``) and every album not yet deleted, with the
                                  same time; one still being made goes on and finishes hidden (spec-122 T0.5), one
                                  still queued is never started (``JobDispatcher`` skips deleted jobs); every share
                                  link of the account is removed (spec-123 R4)
    restore_account(account)      within ``restore_days``: the account and the albums hidden with it (the ones
                                  the user deleted before stay deleted)
    purge_expired(now)            the daily sweep: albums deleted over ``restore_days`` ago, and accounts, are removed
                                  everywhere: their uploads (``uploads/<id>/`` and the row), the job's objects
                                  (``jobs/<id>/``: display, view, faces, results), the run and album rows in the API
                                  tables, content reports, the job rows (photos, faces, people, edits, steps go
                                  with it) and its claim on the Modal inputs (``release_inputs``; a failure is
                                  logged, ``purge_inputs`` removes unused inputs after 7 days anyway); then the
                                  feature cache's ``staged:`` rows no one used for ``retention_days`` (7) expire

Every purge of a job (both paths) also removes (SIGHTING-173):
    the feature cache rows of its photos (``universal_cache`` ``staged:<sha16>/...``: face fingerprints, scores),
        for each photo folder no other job still has a photo of (``photos.input_key``: the same photo uploaded
        by another album, a re-run, or another account keeps them until that job's own purge); rows of other
        keys (the owner's own runs on plain folders) are never touched
    its working folder on the Modal jobs Volume (``remove_scratch``: the daily sweep only; the API has no Volume,
        so the next sweep removes the folders of jobs it purged, ``JobScratch.remove_orphans``)

A deleted album still counts against the month's quota (uploads rows are what quota counts), so the purge holds an
album whose upload counts this month until the month is over, and "delete for good now" keeps a bare upload row
until then: delete-and-retry never gets round the quota. An album
still being made (staging, running, loading) is held too; the next day's sweep tries again.

Light on purpose: no pipeline, torch or wording imports, so the sweep runs on Modal's small image. Refusals carry a
wording key (``DeleteRefused.key``, ``configs/wording/en.yaml`` section ``album``); the API turns it into words.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional, Sequence

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.orm import Session, sessionmaker

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import FAILED, LIVE, TERMINAL
from sim_bench.control.models import Account, ContentReport, Job, Photo, ShareLink, Upload
from sim_bench.public_api.limits import Limits, load_limits, month_start
from sim_bench.serving import feature_retention
from sim_bench.serving.job_store import INPUTS_PREFIX   # photos.input_key of a staged input: inputs/<sha16>/<photo>
from sim_bench.storage.object_store import ObjectStore

logger = logging.getLogger(__name__)

__all__ = ["AlbumDeleter", "DeleteRefused", "PurgeResult", "BUSY", "TOO_LATE", "ACCOUNT_DELETED", "INPUTS_PREFIX"]

# wording keys (configs/wording/en.yaml, section album)
BUSY, TOO_LATE, ACCOUNT_DELETED = "busy", "too_late", "account_deleted"

ReleaseInputs = Callable[[str, List[str]], object]
RemoveScratch = Callable[[str], object]


class DeleteRefused(Exception):
    """A delete or restore that cannot be done now; ``key`` names its text in the wording file's ``album``
    section, ``status`` is the HTTP answer (409 being made or the account is deleted, 410 too late to restore)."""

    def __init__(self, key: str, status: int):
        super().__init__(key)
        self.key, self.status = key, status


@dataclass
class PurgeResult:
    albums: List[str] = field(default_factory=list)      # purged
    accounts: List[str] = field(default_factory=list)    # purged, with every album in them
    held: List[str] = field(default_factory=list)        # due, kept for now: counted this month, or still running
    failed: List[str] = field(default_factory=list)      # an error, logged; the next sweep tries again
    cache_expired: int = 0                               # staged feature-cache rows unused for retention_days


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(t: datetime) -> datetime:
    return t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)     # SQLite gives naive UTC back


class AlbumDeleter:
    def __init__(self, db: ControlDB, *, limits: Optional[Limits] = None, clock: Callable[[], datetime] = _now,
                 jobs_store: Optional[ObjectStore] = None, uploads_store: Optional[ObjectStore] = None,
                 release_inputs: Optional[ReleaseInputs] = None,
                 api_sessions: Optional[Callable[[], Session]] = None,
                 remove_scratch: Optional[RemoveScratch] = None):
        """``jobs_store``: the job objects (R2 under ``jobs/``); ``uploads_store``: the originals (R2 under
        ``uploads/``); ``release_inputs(job_id, keys)``: drop the job's claim on its Modal inputs. The three are
        needed by :meth:`purge_expired` only (the API's delete and restore touch rows alone). ``api_sessions``: the
        API tables (``pipeline_runs``, ``albums``, the feature cache ``universal_cache``), by default the same
        database as ``db`` (spec-117 R2). ``remove_scratch(job_id)``: delete the job's folder on the Modal jobs
        Volume (the daily sweep, which mounts it; a failure is logged, the next sweep's orphan pass retries)."""
        self.db, self._clock = db, clock
        self.limits = limits or load_limits()
        self.jobs_store, self.uploads_store, self._release = jobs_store, uploads_store, release_inputs
        self._remove_scratch = remove_scratch
        self._api_sessions = api_sessions or sessionmaker(bind=db.engine, expire_on_commit=False)

    def restore_until(self, deleted_at: datetime) -> datetime:
        return _utc(deleted_at) + timedelta(days=self.limits.restore_days)

    def _restorable(self, deleted_at: datetime) -> bool:
        return self._clock() <= self.restore_until(deleted_at)

    # --- one album ------------------------------------------------------------------------------------------------

    def _own(self, s: Session, account_id: str, job_id: str) -> tuple:
        """(the account, the job) locked for this transaction; the job None if it is not the account's."""
        account = s.get(Account, account_id)
        job = s.scalar(select(Job).where(Job.id == job_id, Job.owner_id == account_id).with_for_update())
        if job is not None and account is not None and account.deleted_at is not None:
            raise DeleteRefused(ACCOUNT_DELETED, 409)
        return account, job

    def delete_album(self, account_id: str, job_id: str) -> Optional[datetime]:
        """Hide the account's album ``job_id``; returns when it was deleted (the first time, if asked again), None
        if it is not the account's. ``DeleteRefused`` 409 while it is being made."""
        with self.db.session() as s:
            _, job = self._own(s, account_id, job_id)
            if job is None:
                return None
            if job.deleted_at is not None:
                return _utc(job.deleted_at)
            if job.status not in TERMINAL:
                raise DeleteRefused(BUSY, 409)
            job.deleted_at = self._clock()
            when = job.deleted_at
            s.execute(delete(ShareLink).where(ShareLink.job_id == job_id))     # spec-123 R4: a restore never revives it
        logger.info("album %s deleted by its account (restorable %d days)", job_id, self.limits.restore_days)
        return when

    def restore_album(self, account_id: str, job_id: str) -> Optional[str]:
        """Bring back the account's deleted album ``job_id`` (nothing changes if it is not deleted); None if it is not
        the account's or already purged. ``DeleteRefused`` 410 past ``restore_days``, 409 while the account is
        deleted (restore the account first)."""
        with self.db.session() as s:
            _, job = self._own(s, account_id, job_id)
            if job is None:
                return None
            if job.deleted_at is None:
                return job_id
            if not self._restorable(job.deleted_at):
                raise DeleteRefused(TOO_LATE, 410)
            job.deleted_at = None
        logger.info("album %s restored", job_id)
        return job_id

    def purge_album(self, account_id: str, job_id: str) -> Optional[str]:
        """Remove the account's album ``job_id`` now, deleted or not (spec-122 R11); returns ``job_id``, None if it is
        not the account's (or already gone). ``DeleteRefused`` 409 while it or a re-run reading its originals is
        being made, or while the account is deleted. It is hidden first, so a failure part-way leaves it in the
        deleted list, where "delete for good" can be asked again (``RuntimeError``: answered 500)."""
        self._need_stores()
        now = self._clock()
        with self.db.session() as s:
            _, job = self._own(s, account_id, job_id)
            if job is None:
                return None
            if job.status not in TERMINAL or self._read_by_a_live_rerun(s, job_id):
                raise DeleteRefused(BUSY, 409)
            upload = s.get(Upload, job_id)
            counts = (upload is not None and upload.completed_at is not None and job.status != FAILED
                      and _utc(upload.completed_at) >= month_start(now))
            job.deleted_at = job.deleted_at or now
        if not self._purge_job(job_id, keep_count=counts):
            raise RuntimeError(f"album {job_id} not removed for good; it stays deleted and can be asked again")
        logger.info("album %s deleted for good by its account (upload row kept for the quota: %s)", job_id, counts)
        return job_id

    @staticmethod
    def _read_by_a_live_rerun(s: Session, job_id: str) -> bool:
        """A re-run reading this album's originals (``uploads.originals_of``) is still queued or being made."""
        return bool(s.scalar(select(func.count()).select_from(Upload).join(Job, Job.id == Upload.id)
                             .where(Upload.originals_of == job_id, Job.status.not_in(TERMINAL))))

    def _need_stores(self) -> None:
        if self.jobs_store is None or self.uploads_store is None:
            raise RuntimeError("purging needs jobs_store and uploads_store")

    # --- the account ----------------------------------------------------------------------------------------------

    def delete_account(self, account_id: str) -> datetime:
        """Mark the account deleted and hide every album of it not deleted yet, with the same time (so a restore
        knows which albums went with the account). Returns when; asked again, the first time. ``KeyError`` if there
        is no such account."""
        with self.db.session() as s:
            account = s.get(Account, account_id)
            if account is None:
                raise KeyError(account_id)
            if account.deleted_at is not None:
                return _utc(account.deleted_at)
            now = self._clock()
            account.deleted_at = now
            n = s.execute(update(Job).where(Job.owner_id == account_id, Job.deleted_at.is_(None))
                          .values(deleted_at=now).execution_options(synchronize_session=False)).rowcount
            s.execute(delete(ShareLink).where(ShareLink.job_id.in_(select(Job.id).where(Job.owner_id == account_id))))
        logger.info("account deleted: %d albums hidden with it (restorable %d days)", n, self.limits.restore_days)
        return now

    def restore_account(self, account_id: str) -> int:
        """Undo :meth:`delete_account` within ``restore_days``: the account and the albums hidden with it come
        back; returns how many albums. ``DeleteRefused`` 410 if too late; 0 if the account is not deleted."""
        with self.db.session() as s:
            account = s.get(Account, account_id)
            if account is None:
                raise KeyError(account_id)
            if account.deleted_at is None:
                return 0
            if not self._restorable(account.deleted_at):
                raise DeleteRefused(TOO_LATE, 410)
            n = s.execute(update(Job).where(Job.owner_id == account_id, Job.deleted_at == account.deleted_at)
                          .values(deleted_at=None).execution_options(synchronize_session=False)).rowcount
            account.deleted_at = None
        logger.info("account restored with %d albums", n)
        return n

    # --- the daily purge ------------------------------------------------------------------------------------------

    def purge_expired(self, now: Optional[datetime] = None) -> PurgeResult:
        """Remove everything of albums and accounts deleted more than ``restore_days`` before ``now`` (default: the
        clock). An album is held while its upload still counts in this month's quota, or while it is being made."""
        self._need_stores()
        now = now or self._clock()
        cutoff, this_month = now - timedelta(days=self.limits.restore_days), month_start(now)
        res = PurgeResult()
        with self.db.read_session() as s:
            accounts = list(s.scalars(select(Account.id).where(Account.deleted_at <= cutoff)))
            albums = s.execute(select(Job.id, Job.status, Upload.completed_at)
                               .outerjoin(Upload, Upload.id == Job.id)
                               .where(Job.owner_id.is_not(None), Job.deleted_at <= cutoff,
                                      Job.owner_id.not_in(accounts))
                               .order_by(Job.id)).all()
        for job_id, status, completed in albums:
            if status in LIVE or (completed is not None and _utc(completed) >= this_month):
                res.held.append(job_id)
                continue
            (res.albums if self._purge_job(job_id) else res.failed).append(job_id)
        for account_id in accounts:
            self._purge_account(account_id, res)
        self._drop_quota_rows(this_month)
        res.cache_expired = self.expire_cache(now)
        logger.info("purge: %d albums, %d accounts removed; %d held, %d failed; %d cache rows expired",
                    len(res.albums), len(res.accounts), len(res.held), len(res.failed), res.cache_expired)
        return res

    def expire_cache(self, now: datetime) -> int:
        """Delete the feature cache's ``staged:`` rows not used for ``retention_days`` (SIGHTING-173): a missed purge,
        or a photo whose album outlived its cache, leaves nothing longer. Never fatal (the next sweep tries again)."""
        naive_utc = _utc(now).astimezone(timezone.utc).replace(tzinfo=None)             # as the cache stores it
        cutoff = naive_utc - timedelta(days=self.limits.retention_days)
        session = self._api_sessions()
        try:
            n = feature_retention.expire(session, cutoff)
            session.commit()
        except Exception:
            session.rollback()
            logger.exception("purge: expired feature cache rows not removed; the next sweep tries again")
            return 0
        finally:
            session.close()
        if n:
            logger.info("purge: %d feature cache rows unused for %d days removed", n, self.limits.retention_days)
        return n

    def _purge_account(self, account_id: str, res: PurgeResult) -> None:
        with self.db.read_session() as s:
            jobs = s.execute(select(Job.id, Job.status).where(Job.owner_id == account_id)).all()
            uploads = list(s.scalars(select(Upload.id).where(Upload.account_id == account_id)))
        if any(status in LIVE for _, status in jobs):
            res.held.append(account_id)
            return
        ok = all([self._purge_job(job_id) for job_id, _ in jobs])
        try:
            for upload_id in uploads:                       # uploads never completed have no job: their files too
                self.uploads_store.delete_prefix(f"{upload_id}/")
            with self.db.session() as s:
                s.execute(delete(Upload).where(Upload.account_id == account_id))
                s.execute(delete(ContentReport).where(ContentReport.account_id == account_id))
                if ok:
                    s.execute(delete(Account).where(Account.id == account_id))
        except Exception:
            logger.exception("purge: account not removed; the next sweep tries again")
            ok = False
        (res.accounts if ok else res.failed).append(account_id)

    def _drop_quota_rows(self, this_month: datetime) -> None:
        """The bare ``uploads`` rows "delete for good now" kept for an earlier month's quota (no job left)."""
        with self.db.session() as s:
            n = s.execute(delete(Upload).where(Upload.completed_at < this_month,
                                               Upload.originals_deleted_at.is_not(None),
                                               ~exists().where(Job.id == Upload.id))).rowcount
        if n:
            logger.info("purge: %d upload rows kept for last month's quota removed", n)

    def _purge_job(self, job_id: str, keep_count: bool = False) -> bool:
        """Everything of one job; the job row goes last, so a failure part-way is finished by the next sweep.
        ``keep_count``: its ``uploads`` row stays for this month's quota, bare (no file names, no name)."""
        try:
            with self.db.read_session() as s:
                keys = [k[len(INPUTS_PREFIX):] for k in s.scalars(select(Photo.input_key).where(
                    Photo.job_id == job_id, Photo.input_key.like(f"{INPUTS_PREFIX}%")))]
                unshared = self._unshared_folders(s, job_id, keys)
            n_up = self.uploads_store.delete_prefix(f"{job_id}/")        # a re-run has none of its own
            n_job = self.jobs_store.delete_prefix(f"{job_id}/")
            self._delete_api_rows(job_id, unshared)
            with self.db.session() as s:
                if keep_count:
                    s.execute(update(Upload).where(Upload.id == job_id)
                              .values(files=[], name=None, originals_deleted_at=self._clock()))
                else:
                    s.execute(delete(Upload).where(Upload.id == job_id))
                s.execute(delete(ContentReport).where(ContentReport.job_id == job_id))
                job = s.get(Job, job_id)
                if job is not None:
                    s.delete(job)                 # photos, faces, people, scenes, edits, steps, events cascade
        except Exception:
            logger.exception("purge: album %s not removed; the next sweep tries again", job_id)
            return False
        self._release_inputs(job_id, keys)
        self._remove_job_scratch(job_id)
        logger.info("purge: album %s removed (%d originals, %d job files; cache rows of %d photo folders, the "
                    "rest shared)", job_id, n_up, n_job, len(unshared))
        return True

    @staticmethod
    def _unshared_folders(s: Session, job_id: str, keys: Sequence[str]) -> List[str]:
        """The photo folders (sha16) of ``keys`` no other job has a photo of: staged inputs are shared by content
        between albums, re-runs and accounts, and so is their feature cache."""
        folders = sorted({feature_retention.folder_of(k) for k in keys})
        folder = func.substr(Photo.input_key, len(INPUTS_PREFIX) + 1, feature_retention.FOLDER_LEN)
        claimed = set()
        for i in range(0, len(folders), 1000):
            claimed.update(s.scalars(select(folder).distinct().where(
                Photo.job_id != job_id, Photo.input_key.like(f"{INPUTS_PREFIX}%"),
                folder.in_(folders[i:i + 1000]))))
        return [f for f in folders if f not in claimed]

    def _delete_api_rows(self, job_id: str, cache_folders: Sequence[str] = ()) -> None:
        from sim_bench.serving.run_rows import delete_album_if_empty, delete_run_rows

        session = self._api_sessions()
        try:
            delete_album_if_empty(session, delete_run_rows(session, job_id))
            feature_retention.forget(session, cache_folders)       # SIGHTING-173: fingerprints and scores
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def _release_inputs(self, job_id: str, keys: Sequence[str]) -> None:
        if not keys or self._release is None:
            return
        try:
            self._release(job_id, list(keys))
        except Exception as e:                  # never fatal: purge_inputs removes unused inputs after 7 days
            logger.warning("purge: album %s inputs claim not released (%s: %s)", job_id, type(e).__name__, e)

    def _remove_job_scratch(self, job_id: str) -> None:
        if self._remove_scratch is None:
            return
        try:
            self._remove_scratch(job_id)
        except Exception as e:                  # never fatal: the next sweep's JobScratch.remove_orphans retries
            logger.warning("purge: album %s working folder not removed (%s: %s)", job_id, type(e).__name__, e)
