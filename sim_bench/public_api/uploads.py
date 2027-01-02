"""Uploads from the public site (spec-120 R5, R6): the browser sends photos straight to R2, never through the API.

    create(account, files)   checks consent, size, count, type, quota, spend  -> UploadTicket: one signed PUT URL
                             per file (size and type fixed in the signature), the expected wait, where it runs
    browser                  PUT <url> for each file
    complete(account, id)    every file there at its declared size -> job ``id`` queued, owned by the account,
                             and the queue kicked (``QueueKick``: the queue has no clock, SIGHTING-164)
    rerun(account, id, style) W6b (R12): the account's finished album made again from the same originals in another
                             style: a new upload row (counted in quota and spend) that reads the earlier upload's
                             originals, a new job with ``rerun_of`` through ``RunRecords.create``, a queue kick

Nothing is stored and no job exists until ``complete``; an upload that is never completed costs no quota and its
files are swept with the originals (W6). Object keys are ``<id>/<nnnn><ext>``: the user's file names are kept in the
upload row, never used as keys.
"""
from __future__ import annotations

import logging
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Dict, List, Optional, Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import LIVE, QUEUED, SUCCEEDED, JobRepo
from sim_bench.control.models import Account, Job, Upload
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.limits import Limits, QuotaGuard, SpendGuard, load_limits
from sim_bench.public_api.names import clean_text
from sim_bench.public_api.wording import Wording, load_wording
from sim_bench.serving.queue_kick import NoKick, QueueKick
from sim_bench.serving.serving_config import ServingConfig, load_serving_config
from sim_bench.storage.object_store import ObjectStore

if TYPE_CHECKING:
    from sim_bench.pipeline.run_spec import RunSpec
    from sim_bench.serving.run_record import RunInputs

logger = logging.getLogger(__name__)

NOT_DONE = (QUEUED, *sorted(LIVE))         # a re-run in one of these is "still on its way": a repeat returns it
RERUN_SOURCE = "rerun:"                    # albums.source_path of a re-run's album: rerun:<job it re-runs>

__all__ = ["UploadService", "FileIn", "UploadTicket", "SignedFile", "UploadEstimate",
           "UploadRefused", "UploadIncomplete"]


class UploadRefused(Exception):
    """The upload breaks a limit; ``status`` is the HTTP answer (400 count/empty, 413 size, 415 type; a re-run:
    409 album not finished, 410 originals gone, 422 style not offered or the album's own; re-sign: 409 complete,
    410 too old); ``code`` the machine code (``public_api.errors.CODES``, spec-122 T0.1)."""

    def __init__(self, message: str, status: int = 400, code: str = "bad_request"):
        super().__init__(message)
        self.status, self.code = status, code


class UploadIncomplete(Exception):
    """``complete`` before every file arrived (-> 409); ``missing`` names the files still to send, ``indices`` their
    places in the upload (what ``POST /v1/uploads/{id}/resign`` takes, spec-122 T0.2)."""

    def __init__(self, missing: List[str], indices: List[int]):
        shown = ", ".join(missing[:5]) + (f" and {len(missing) - 5} more" if len(missing) > 5 else "")
        super().__init__(f"{len(missing)} files have not arrived yet: {shown}")
        self.missing, self.indices = missing, indices


@dataclass(frozen=True, slots=True)
class FileIn:
    name: str
    size: int
    content_type: Optional[str] = None     # as the browser reports it; checked against the extension


@dataclass(frozen=True, slots=True)
class UploadEstimate:
    runner: str                            # modal_gpu for >= gpu_min_photos (0: always), else modal_cpu
    upload_minutes: float                  # at the assumed home upload speed
    processing_minutes: float
    dollars: float                         # what the run is counted at against the spend cap


@dataclass(frozen=True, slots=True)
class SignedFile:
    name: str
    url: str
    content_type: str                      # the browser must send exactly this Content-Type


@dataclass(frozen=True, slots=True)
class UploadTicket:
    upload_id: str
    n_photos: int
    total_bytes: int
    estimate: UploadEstimate
    expires_at: datetime
    files: List[SignedFile]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def new_upload_id() -> str:
    return f"up-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"


class UploadService:
    def __init__(self, db: ControlDB, store: ObjectStore, limits: Optional[Limits] = None,
                 serving: Optional[ServingConfig] = None, *, clock: Callable[[], datetime] = _now,
                 new_id: Callable[[], str] = new_upload_id, api_sessions: Optional[Callable[[], object]] = None,
                 pipeline_spec: Optional[Callable[[], object]] = None, kick: Optional[QueueKick] = None,
                 style_spec: Optional[Callable[[str], object]] = None, wording: Optional[Wording] = None):
        """``store`` holds the uploads (R2 ``uploads/``: ``R2ObjectStore.from_env().under("uploads/")``).
        ``api_sessions``: sessions on the API tables, by default the same database as ``db`` (spec-117 R2).
        ``pipeline_spec``: the run spec an upload runs, by default ``configs/pipeline.yaml``'s default pipeline.
        ``kick``: wakes the job queue once a job is queued (``ModalQueueKick`` when deployed; default ``NoKick``,
        nothing starts: SIGHTING-164, the queue has no clock). ``style_spec(style)``: the run spec a re-run in
        ``style`` runs, by default that pipeline of ``configs/pipeline.yaml``. ``wording``: why a re-run is refused
        (``configs/wording/en.yaml``)."""
        from sqlalchemy.orm import sessionmaker

        from sim_bench.serving.run_record import RunRecords

        self.db, self.store = db, store
        self._api_sessions = api_sessions or sessionmaker(bind=db.engine, expire_on_commit=False)
        self._pipeline_spec = pipeline_spec or _default_spec
        self._style_spec = style_spec or _spec_for
        self.wording = wording or load_wording()
        self.runs = RunRecords(db)
        self.limits = limits or load_limits()
        self.serving = serving or load_serving_config()
        self.quota = QuotaGuard(db, self.limits, clock=clock)
        self.spend = SpendGuard(db, self.limits, clock=clock)
        self.jobs = JobRepo(db)
        self._clock, self._new_id = clock, new_id
        self.kick = kick or NoKick()

    # -- R5: limits ---------------------------------------------------------------------------------------------

    def _checked(self, files: Sequence[FileIn]) -> List[Dict]:
        """The files with their object key and signed content type, or ``UploadRefused``."""
        lim = self.limits
        if not files:
            raise UploadRefused("no photos in the upload", 400, "no_photos")
        if len(files) > lim.max_photos:
            raise UploadRefused(f"{len(files)} photos is over the limit of {lim.max_photos} per upload", 400,
                                "too_many_photos")
        out = [self._checked_file(i, f) for i, f in enumerate(files)]
        total = sum(f.size for f in files)
        if total > lim.max_total_bytes:
            raise UploadRefused(f"the photos add up to {total / 1024 ** 3:.2f} GB, over the limit of "
                                f"{lim.max_total_gb:g} GB per upload", 413, "too_large")
        return out

    def _checked_file(self, i: int, f: FileIn) -> Dict:
        """One file's row (object key ``<i:04d><ext>``, the content type it is signed with), or ``UploadRefused``."""
        lim = self.limits
        ctype = lim.content_type(f.name)
        if ctype is None:
            raise UploadRefused(f"{f.name}: only {', '.join(t.upper() for t in lim.types)} photos are accepted", 415,
                                "bad_type")
        if f.content_type and f.content_type.lower() not in (ctype, "application/octet-stream"):
            raise UploadRefused(f"{f.name}: the file says it is {f.content_type}, not a {ctype} photo", 415,
                                "bad_type")
        if f.size <= 0:
            raise UploadRefused(f"{f.name} is empty", 400, "empty_file")
        if f.size > lim.max_file_bytes:
            raise UploadRefused(f"{f.name} is {f.size / 1024 ** 2:.1f} MB, over the limit of "
                                f"{lim.max_file_mb:g} MB per photo", 413, "file_too_large")
        return {"name": f.name, "key": f"{i:04d}{Path(f.name).suffix.lower()}", "size": int(f.size),
                "content_type": ctype}

    # -- R6: estimate -------------------------------------------------------------------------------------------

    def estimate(self, n_photos: int, total_bytes: int) -> UploadEstimate:
        lim, cfg = self.limits, self.serving
        upload_min = total_bytes * 8 / (lim.assumed_upload_mbps * 1e6) / 60
        if n_photos >= lim.gpu_min_photos:
            # the same figures the owner's L4 estimate uses: slowest GPU in the list, dearest price (spec-117 M6)
            minutes = (cfg.l4_fixed_seconds + n_photos * cfg.l4_seconds_per_photo) * cfg.slowest_slowdown / 60
            runner, per_hour = "modal_gpu", cfg.dearest_dollars_per_hour
        else:
            minutes = (lim.cpu_fixed_seconds + n_photos * lim.cpu_seconds_per_photo) / 60
            runner, per_hour = "modal_cpu", lim.cpu_dollars_per_hour
        return UploadEstimate(runner=runner, upload_minutes=round(upload_min, 1),
                              processing_minutes=round(minutes, 1), dollars=round(minutes / 60 * per_hour, 2))

    # -- create / complete --------------------------------------------------------------------------------------

    def album_name(self, name: Optional[str]) -> Optional[str]:
        """The trip name as stored (T6.7a): cleaned like a person's name; None when empty or nothing visible is left
        (the album is then named by its dates); ``UploadRefused`` 422 past ``max_album_name``."""
        cleaned = clean_text(name or "")
        if len(cleaned) > self.limits.max_album_name:
            raise UploadRefused(self.wording.album["bad_name"], 422, "bad_name")
        return cleaned or None

    def create(self, account: Account, files: Sequence[FileIn], name: Optional[str] = None) -> UploadTicket:
        """``name``: the trip name (optional, owner decision 25); empty = the album is named by its dates."""
        AccountRepo.require_active(account)                        # R13: a deleted account makes nothing
        AccountRepo.require_consent(account)                       # R3
        name = self.album_name(name)                               # T6.7a, before anything is stored
        checked = self._checked(files)                             # R5
        total = sum(f["size"] for f in checked)
        est = self.estimate(len(checked), total)                   # R6
        self.quota.check(account.id, len(checked))                 # R7
        self.spend.check(est.dollars, alert=False)                 # R8 (look ahead; counted at complete)
        upload_id, now = self._new_id(), self._clock()
        with self.db.session() as s:
            s.add(Upload(id=upload_id, account_id=account.id, files=checked, n_photos=len(checked),
                         total_bytes=total, runner=est.runner, estimated_dollars=est.dollars, created_at=now,
                         name=name))
        expires_s = int(self.limits.upload_url_minutes * 60)
        signed = [SignedFile(name=f["name"], content_type=f["content_type"],
                             url=self.store.presigned_put(f"{upload_id}/{f['key']}", f["size"], f["content_type"],
                                                          expires_s))
                  for f in checked]
        logger.info("upload %s created: %d photos, %.1f MB, %s", upload_id, len(checked), total / 1024 ** 2,
                    est.runner)
        return UploadTicket(upload_id=upload_id, n_photos=len(checked), total_bytes=total, estimate=est,
                            expires_at=now + timedelta(seconds=expires_s), files=signed)

    def complete(self, account: Account, upload_id: str, name: Optional[str] = None) -> str:
        """Every file arrived at its declared size -> the job ``upload_id`` is queued; returns its id.
        Calling it again after success returns the same id. Another account's upload is ``KeyError`` (404).
        ``name``: the trip name, when it changed while the photos were sent (spec-122 T0.2); given, it replaces the
        one given at create ("" = named by the dates); ignored on a call after success."""
        AccountRepo.require_active(account)
        AccountRepo.require_consent(account)                       # R3: consent withdrawn meanwhile (spec-122)
        renamed = name is not None
        name = self.album_name(name) if renamed else None          # checked before anything changes
        with self.db.read_session() as s:
            upload = s.get(Upload, upload_id)
        if upload is None or upload.account_id != account.id:
            raise KeyError(upload_id)
        if upload.completed_at is not None:
            self.kick.kick()                      # a retry may follow a lost kick; a second kick is harmless
            return upload.id
        self._check_arrived(upload)
        # checked again: another upload may have finished since this one was created
        self.quota.check(account.id, upload.n_photos, exclude=upload.id)
        self.spend.check(upload.estimated_dollars, exclude=upload.id)
        if renamed:
            upload.name = name
        if self.jobs.get(upload.id) is None:      # a retry after the run was made but before completed_at
            self._create_run(account, upload)
        with self.db.session() as s:
            row = s.get(Upload, upload.id)
            row.completed_at, row.name = self._clock(), upload.name
        logger.info("upload %s complete: job queued (%d photos, %s)", upload.id, upload.n_photos, upload.runner)
        self.kick.kick()
        return upload.id

    def _check_arrived(self, upload: Upload) -> None:
        """Every file in the store at its declared size: ``UploadIncomplete`` for missing ones; a wrong size drops
        the files and is ``UploadRefused`` (the signed URL fixes the size, so it is never a browser mistake)."""
        upload_id = upload.id
        arrived = self.store.sizes(f"{upload_id}/")
        missing = [i for i, f in enumerate(upload.files) if f"{upload_id}/{f['key']}" not in arrived]
        if missing:
            raise UploadIncomplete([upload.files[i]["name"] for i in missing], missing)
        wrong = [f["name"] for f in upload.files if arrived[f"{upload_id}/{f['key']}"] != f["size"]]
        if wrong:
            self.store.delete_prefix(f"{upload_id}/")
            raise UploadRefused(f"{len(wrong)} files arrived at another size than declared ({wrong[0]}); "
                                "start the upload again", 400, "size_mismatch")

    def _create_run(self, account: Account, upload: Upload) -> None:
        """The upload's run, whole (spec-120 R16): job, fixed run spec, planned steps, album and run rows."""
        from sim_bench.serving.run_record import RunInputs

        self._run(RunInputs(run_id=upload.id, runner=upload.runner, spec=self._pipeline_spec(), name=upload.name,
                            album_name=upload.name or album_name(upload.created_at), album_source=f"upload:{upload.id}",
                            owner_id=account.id, n_inputs=upload.n_photos, source=f"upload:{upload.id}"))

    def _run(self, inputs: "RunInputs") -> None:
        """One public run (``RunInputs``) through ``RunRecords.create``, the one place a run is made."""
        session = self._api_sessions()
        try:
            self.runs.create(inputs, session)
        finally:
            session.close()

    # -- R12: re-run in another style ---------------------------------------------------------------------------

    def rerun(self, account: Account, job_id: str, style: str) -> str:
        """The account's finished album ``job_id`` made again from the same originals with the pipeline ``style``:
        a new album whose job has ``rerun_of = job_id``, counted against the quota and the spend cap like an upload,
        then the queue is kicked. Returns the new job id. Asked again while a re-run of this album in this style is
        queued or running, it returns that one (a double click is charged once). Another account's album is
        ``KeyError`` (404); ``UploadRefused``: a style not in ``rerun_styles`` or the album's own style (422), an
        album not finished (409), its originals past ``rerun_days`` or no longer stored (410). A re-run of a re-run
        reads the first upload's originals. A deleted album (W6c) is ``KeyError`` too, and a deleted account is
        ``AccountDeleted`` (409)."""
        from sim_bench.serving.run_record import RunInputs

        AccountRepo.require_active(account)
        AccountRepo.require_consent(account)                       # R3, as for any upload
        src = self._rerun_source(account, job_id, style)
        if src.running is not None:
            logger.info("album %s: re-run in %s already queued as %s; returned again", job_id, style, src.running)
            self.kick.kick()                                       # harmless; a lost kick is made good
            return src.running
        first = src.first
        est = self.estimate(first.n_photos, first.total_bytes)
        self.quota.check(account.id, first.n_photos)               # R7: a re-run is one of the month's albums
        self.spend.check(est.dollars, alert=False)                 # R8 look ahead; counted below
        spec = self._style_spec(style)                             # before anything is stored
        new_id, now = self._new_id(), self._clock()
        self._add_rerun_upload(account, new_id, first, est, now)
        try:
            # checked again with this one counted: a parallel re-run or upload may have taken the last slot
            self.quota.check(account.id, first.n_photos, exclude=new_id)
            self.spend.check(est.dollars, exclude=new_id)
            self._run(RunInputs(run_id=new_id, runner=est.runner, spec=spec, pipeline=style, name=src.name,
                                album_name=src.name or album_name(now),
                                album_source=f"{RERUN_SOURCE}{job_id}", owner_id=account.id,
                                n_inputs=first.n_photos, source=f"upload:{first.id}", rerun_of=job_id))
        except Exception:
            self._discard_rerun(new_id)
            raise
        logger.info("album %s re-run as %s (%s, %d photos)", job_id, new_id, style, first.n_photos)
        self.kick.kick()
        return new_id

    def _rerun_source(self, account: Account, job_id: str, style: str) -> "_RerunSource":
        """The album to re-run, the upload holding its originals and a re-run of it in ``style`` still queued or
        running (if any), in one query; then every refusal: ``KeyError`` (404), ``UploadRefused`` 422 / 409 / 410."""
        words = self.wording.rerun
        own, first, twin = aliased(Upload), aliased(Upload), aliased(Job)
        running = (select(twin.id).where(twin.rerun_of == Job.id, twin.pipeline == style,
                                         twin.owner_id == account.id, twin.status.in_(NOT_DONE))
                   .order_by(twin.created_at).limit(1).correlate(Job).scalar_subquery())
        with self.db.read_session() as s:
            row = s.execute(select(Job, own, first, running.label("running"))
                            .outerjoin(own, own.id == Job.id)
                            .outerjoin(first, first.id == func.coalesce(own.originals_of, own.id))
                            .where(Job.id == job_id, Job.owner_id == account.id,
                                   Job.deleted_at.is_(None))).first()        # a deleted album: 404 (W6c)
        if row is None:
            raise KeyError(job_id)
        job, upload = row[0], row[2]
        if style not in self.limits.rerun_styles:
            raise UploadRefused(words["unknown_style"], 422, "unknown_style")
        if style == job.pipeline:                                  # owner decision 14: another style only
            raise UploadRefused(words["same_style"], 422, "same_style")
        if job.status != SUCCEEDED:
            raise UploadRefused(words["not_finished"], 409, "not_finished")
        if row.running is not None:
            return _RerunSource(first=upload, running=row.running, name=job.name)
        if upload is None or not self._originals_kept(upload):
            raise UploadRefused(words["originals_gone"], 410, "originals_gone")
        return _RerunSource(first=upload, running=None, name=job.name)

    def _add_rerun_upload(self, account: Account, new_id: str, first: Upload, est: UploadEstimate,
                          now: datetime) -> None:
        """The re-run's ``uploads`` row, completed at once: it counts in quota and spend from this moment, so a crash
        before its job exists can only over-count (a row :meth:`_discard_rerun` or ops removes), never run free."""
        with self.db.session() as s:
            s.add(Upload(id=new_id, account_id=account.id, files=list(first.files), n_photos=first.n_photos,
                         total_bytes=first.total_bytes, runner=est.runner, estimated_dollars=est.dollars,
                         created_at=now, completed_at=now, originals_of=first.id))

    def _discard_rerun(self, new_id: str) -> None:
        """A re-run that failed to be made: its upload row and any job row left behind go, so nothing is counted."""
        with self.db.session() as s:
            for model in (Job, Upload):
                row = s.get(model, new_id)
                if row is not None:
                    s.delete(row)
        logger.warning("re-run %s not made: its upload row removed", new_id)

    def _originals_kept(self, upload: Upload) -> bool:
        """The upload finished at most ``rerun_days`` ago and every one of its originals is still stored."""
        done = upload.completed_at
        if done is None or upload.originals_deleted_at is not None:     # swept (RetentionSweeper, R14)
            return False
        if done.tzinfo is None:                                    # SQLite gives naive UTC times back
            done = done.replace(tzinfo=timezone.utc)
        if self._clock() - done > timedelta(days=self.limits.rerun_days):
            return False
        stored = self.store.sizes(f"{upload.id}/")
        return all(f"{upload.id}/{f['key']}" in stored for f in upload.files)


@dataclass(frozen=True, slots=True)
class _RerunSource:
    first: Optional[Upload]             # the upload whose originals a re-run reads
    running: Optional[str]              # a re-run of the album in this style still queued or running
    name: Optional[str] = None          # the album's name (``jobs.name``): a re-run keeps it (None = by its dates)


def album_name(created_at: datetime) -> str:
    """The ``albums.name`` of an upload without a trip name, in the owner's API tables only (never shown on the
    public site, which names it by its dates, T6.7a): e.g. "Upload, 28 Nov 2026"."""
    return f"Upload, {created_at.day} {created_at.strftime('%b %Y')}"


def _default_spec() -> "RunSpec":
    return _spec_for("default")


def _spec_for(pipeline: str) -> "RunSpec":
    from sim_bench.serving.pipeline_runner import SpecBuilder
    return SpecBuilder().spec(pipeline)
