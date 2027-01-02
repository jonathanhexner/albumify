"""spec-128 R13: the clean-up and the spend guard seen firing on probe data, through the deployed sweep.

    python -m scripts.hardening.fire_cleanup --originals <upload id> --purge <album id>     # dry run: the plan
    python -m scripts.hardening.fire_cleanup --originals <upload id> --purge <album id> --apply
    python -m scripts.hardening.fire_cleanup --spend --apply

Only rows of probe accounts (``@albumify.invalid``) have their dates moved ("the clock moved for probe rows only"):

    --originals U   upload U's ``completed_at`` / ``created_at`` moved 8 days back -> the sweep must delete R2
                    ``uploads/U/`` and set ``originals_deleted_at`` (the 7-day rule, spec-120 R14)
    --purge J       album J deleted (``AlbumDeleter.delete_album``) with ``deleted_at`` and its upload moved 31 days
                    back (last month, so the quota no longer holds it) -> the sweep must remove its rows, R2
                    ``jobs/J/``, ``uploads/J/``, its share link and feature cache rows (the 30-day rule, R13)
    pre-check       before and after the move, every row the sweep would act on (originals due, albums and accounts
                    past 30 days) is listed; one that is not a probe's stops the script before the sweep runs
    sweep           the deployed ``albumify-curator-cpu`` ``sweep`` function, called once; its answer is printed
    --spend         a probe "ballast" upload (completed now, no files) takes this month's counted spend to just under
                    the alert line: the next upload's check logs "spend alert"; ballast past the cap: a new upload is
                    refused (``SpendCapReached``) and the dispatcher starts nothing; the ballast row is deleted after,
                    whatever happens

Prints before / after evidence for updates.md. Needs DATABASE_URL + R2_* (``$ALBUMIFY_ENV_FILE``) and Modal auth.
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import func, select, text, update

logger = logging.getLogger("fire_cleanup")

PROBE_DOMAIN = "@albumify.invalid"
CPU_APP = "albumify-curator-cpu"
BALLAST_ID = "up-spec128-spend-ballast"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def probe_accounts(db) -> set:
    from sim_bench.control.models import Account
    with db.read_session() as s:
        return set(s.scalars(select(Account.id).where(Account.email.like(f"%{PROBE_DOMAIN}"))))


def would_touch(db, limits, now: datetime) -> Dict[str, List[tuple]]:
    """What the sweep at ``now`` acts on: (id, owner account) per kind."""
    from sim_bench.control.models import Account, Job, Upload
    from sim_bench.serving.retention import RetentionSweeper

    cutoff = now - timedelta(days=limits.restore_days)
    due = [u for u, needed in RetentionSweeper(db, None, retention_days=limits.retention_days).due(now) if not needed]
    with db.read_session() as s:
        owners = dict(s.execute(select(Upload.id, Upload.account_id).where(Upload.id.in_(due))).all()) if due else {}
        accounts = list(s.scalars(select(Account.id).where(Account.deleted_at <= cutoff)))
        albums = s.execute(select(Job.id, Job.owner_id).where(Job.owner_id.is_not(None),
                                                               Job.deleted_at <= cutoff)).all()
    return {"originals": [(u, owners.get(u)) for u in due], "accounts": [(a, a) for a in accounts],
            "albums": [tuple(r) for r in albums]}


def check_probe_only(db, limits, now: datetime) -> Dict[str, List[tuple]]:
    plan, probes = would_touch(db, limits, now), probe_accounts(db)
    for kind, rows in plan.items():
        logger.info("the sweep would act on %d %s: %s", len(rows), kind, [r[0] for r in rows][:10])
        real = [r for r in rows if r[1] not in probes]
        if real:
            raise SystemExit(f"STOP: the sweep would touch {kind} of non-probe accounts: {real[:5]}")
    return plan


def _r2_count(store, prefix: str) -> int:
    return len(store.list(prefix))


def evidence(db, r2, upload_id: Optional[str], job_id: Optional[str]) -> Dict[str, object]:
    from sim_bench.control.models import Job, Photo, ShareLink, Upload
    out: Dict[str, object] = {}
    with db.read_session() as s:
        if upload_id:
            u = s.get(Upload, upload_id)
            out["upload_originals_deleted_at"] = getattr(u, "originals_deleted_at", "no row")
            out["r2_uploads_objects"] = _r2_count(r2.under("uploads/"), f"{upload_id}/")
        if job_id:
            out["job_row"] = s.get(Job, job_id) is not None
            out["photo_rows"] = s.scalar(select(func.count()).select_from(Photo).where(Photo.job_id == job_id))
            out["share_link"] = s.get(ShareLink, job_id) is not None
            out["r2_jobs_objects"] = _r2_count(r2, f"{job_id}/")
            out["r2_album_uploads"] = _r2_count(r2.under("uploads/"), f"{job_id}/")
            out["cache_rows_staged"] = s.execute(text(
                "select count(*) from universal_cache where image_path like 'staged:%'")).scalar()
    return out


def move_dates(db, accounts, upload_id: Optional[str], job_id: Optional[str], now: datetime) -> None:
    from sim_bench.control.models import Job, Upload
    from sim_bench.public_api.deleter import AlbumDeleter
    probes = probe_accounts(db)
    with db.session() as s:
        if upload_id:
            u = s.get(Upload, upload_id)
            if u is None or u.account_id not in probes:
                raise SystemExit(f"STOP: upload {upload_id} is not a probe account's")
            back = now - timedelta(days=8)
            s.execute(update(Upload).where(Upload.id == upload_id).values(completed_at=back, created_at=back))
        if job_id:
            j = s.get(Job, job_id)
            if j is None or j.owner_id not in probes:
                raise SystemExit(f"STOP: album {job_id} is not a probe account's")
    if job_id:
        owner = accounts(job_id)
        AlbumDeleter(db).delete_album(owner, job_id)
        back = now - timedelta(days=31)
        with db.session() as s:
            s.execute(update(Job).where(Job.id == job_id).values(deleted_at=back, created_at=back))
            s.execute(update(Upload).where(Upload.id == job_id).values(completed_at=back, created_at=back))


def run_sweep() -> dict:
    import modal
    return modal.Function.from_name(CPU_APP, "sweep").remote()


def fire_spend(db, limits) -> List[str]:
    """The alert and the cap, on a probe ballast row that is always removed. Returns the problems found."""
    from sim_bench.control.models import Upload
    from sim_bench.public_api.limits import SpendCapReached, SpendGuard

    probe = sorted(probe_accounts(db))[0]
    guard, problems = SpendGuard(db, limits), []
    spent = guard.spent_this_month()
    line = limits.alert_fraction * limits.spend_cap_dollars
    seen: List[str] = []
    handler = _Capture(seen)
    logging.getLogger("sim_bench.public_api.limits").addHandler(handler)
    try:
        _ballast(db, Upload, probe, line - spent - 0.01)
        guard.allows(0.05)                               # what UploadService.complete asks
        if not any("spend alert" in m for m in seen):
            problems.append("no spend alert logged when the month passed the alert line")
        _ballast(db, Upload, probe, limits.spend_cap_dollars - spent + 1)
        try:
            guard.check(0.05, alert=False)               # what UploadService.create asks
            problems.append("an upload was allowed past the cap")
        except SpendCapReached as e:
            logger.info("cap: a new upload is refused: %s", e)
        over = guard.spent_this_month() > limits.spend_cap_dollars
        logger.info("cap: the dispatcher sees the month over the cap: %s", over)
        if not over:
            problems.append("the dispatcher would not see the month over the cap")
    finally:
        logging.getLogger("sim_bench.public_api.limits").removeHandler(handler)
        with db.session() as s:
            row = s.get(Upload, BALLAST_ID)
            if row is not None:
                s.delete(row)
        logger.info("ballast removed; this month's counted spend back to $%.2f", guard.spent_this_month())
    for m in seen:
        logger.info("logged: %s", m)
    return problems


def _ballast(db, Upload, account_id: str, dollars: float) -> None:
    with db.session() as s:
        row = s.get(Upload, BALLAST_ID)
        if row is None:
            row = Upload(id=BALLAST_ID, account_id=account_id, files=[], n_photos=0, total_bytes=0,
                         runner="modal_gpu", created_at=_now())
            s.add(row)
        row.estimated_dollars, row.completed_at = round(dollars, 2), _now()
    logger.info("ballast: $%.2f counted on probe %s", dollars, account_id)


class _Capture(logging.Handler):
    def __init__(self, seen: List[str]):
        super().__init__(logging.WARNING)
        self.seen = seen

    def emit(self, record):
        self.seen.append(record.getMessage())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--originals", help="a probe upload whose originals the 7-day rule must delete")
    ap.add_argument("--purge", help="a probe album the 30-day rule must remove")
    ap.add_argument("--spend", action="store_true", help="fire the spend alert and the cap on a ballast row")
    ap.add_argument("--apply", action="store_true", help="move the dates and run the sweep (default: plan only)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from sim_bench.storage.database import load_env
    load_env()
    from sim_bench.control.db import ControlDB
    from sim_bench.control.models import Job
    from sim_bench.public_api.limits import load_limits
    from sim_bench.storage.object_store import R2ObjectStore

    db, limits, r2, now = ControlDB(), load_limits(), R2ObjectStore.from_env(), _now()
    problems: List[str] = []
    if a.originals or a.purge:
        check_probe_only(db, limits, now)
        logger.info("before: %s", evidence(db, r2, a.originals, a.purge))
        if a.apply:
            def owner(job_id):
                with db.read_session() as s:
                    return s.get(Job, job_id).owner_id
            move_dates(db, owner, a.originals, a.purge, now)
            check_probe_only(db, limits, _now())
            logger.info("sweep answered: %s", run_sweep())
            after = evidence(db, r2, a.originals, a.purge)
            logger.info("after: %s", after)
            problems += _judge(after, a.originals, a.purge)
    if a.spend and a.apply:
        problems += fire_spend(db, limits)
    for p in problems:
        logger.error("PROBLEM %s", p)
    return 1 if problems else 0


def _judge(after: Dict[str, object], upload_id: Optional[str], job_id: Optional[str]) -> List[str]:
    out = []
    if upload_id and (after.get("r2_uploads_objects") or after.get("upload_originals_deleted_at") is None):
        out.append("the originals were not deleted")
    if job_id and (after.get("job_row") or after.get("r2_jobs_objects") or after.get("photo_rows")
                   or after.get("share_link") or after.get("r2_album_uploads")):
        out.append("the album was not purged everywhere")
    return out


if __name__ == "__main__":
    sys.exit(main())
