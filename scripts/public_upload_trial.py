"""Real end-to-end trial of the public upload path (spec-120 W4 T4.5, close-out T7.1), without the website.

    invite + account + consent for a probe email (sign-in is skipped: the account is made from fixed claims)
    UploadService.create  -> signed R2 PUT URLs   -> each photo PUT straight to R2 (as the browser will)
    UploadService.complete -> job queued, owned by the probe account
    then waits: the kick (as the API does) starts the deployed ``watch_queue``, which stages it and starts the GPU
    run; prints each status change. Afterwards Neon should sleep within ~10 min (SIGHTING-164)
    then reads the album back as the website will (``PublicAlbumRepo``): passes only if its album, photos and
    people are there (spec-120 R16; W4's trial passed on job status alone, SIGHTING-160), and prints its run_steps

Needs DATABASE_URL (Neon) and R2_* from .env, and the deployed Modal apps (``albumify-curator`` and
``albumify-curator-cpu`` with ``watch_queue`` / ``stage_upload``). Spends real GPU time (~$0.10 for 50 photos).

    .venv/Scripts/python scripts/public_upload_trial.py --src D:/Slovakia26 --n 50

spec-128 R5: several ``--src`` folders share ``--n`` (the 1,000-photo trial: ``--src D:/Google_Germany D:/Slovakia26
--n 1000``); photos are sent ``--senders`` at a time, as the website does; the end prints the wall time from the
first PUT, the GPU run time and its estimated cost, and checks no copy is named after a file (R11).

From a second worktree, run it against that worktree's code and the main checkout's .env:
    PYTHONPATH=<worktree> ALBUMIFY_ENV_FILE=D:/sim-bench/.env <venv python> scripts/public_upload_trial.py ...
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import requests

logger = logging.getLogger("public_upload_trial")

PROBE_SUB, PROBE_EMAIL = "probe_w4_trial", "probe-w4@albumify.invalid"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path, nargs="+", help="one or more photo folders (spec-128 R5)")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--start", type=int, default=0,
                    help="skip the first photos of --src (photos not staged before: SIGHTING-172 measurements)")
    ap.add_argument("--timeout-min", type=float, default=45)
    ap.add_argument("--senders", type=int, default=6, help="photos sent at once (the website sends 6)")
    ap.add_argument("--probe", default=PROBE_SUB,
                    help="probe account id (its email is <probe>@albumify.invalid); another one once a probe has used "
                         "its month's albums")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    from sim_bench.storage.database import load_env
    load_env()
    from sim_bench.control.db import ControlDB

    db = ControlDB()
    if db.is_sqlite:
        logger.error("DATABASE_URL is not Neon; the Modal workers could not see this job")
        return 2
    account_id, job_id = upload(db, a.src, a.n, _probe(a.probe), start=a.start, senders=a.senders)
    return wait(db, account_id, job_id, a.timeout_min)


def _probe(sub: str) -> tuple:
    """(sign-in id, email) of a probe account: never a real person's (``.invalid`` never delivers mail)."""
    return (PROBE_SUB, PROBE_EMAIL) if sub == PROBE_SUB else (sub, f"{sub.replace('_', '-')}@albumify.invalid")


def upload(db, src, n: int, probe: tuple = (PROBE_SUB, PROBE_EMAIL), start: int = 0, senders: int = 6) -> tuple:
    """The probe account uploads ``n`` photos of ``src`` (a folder or several, sharing ``n``) through the real
    service and R2; (account id, job id)."""
    from concurrent.futures import ThreadPoolExecutor

    from sim_bench.public_api.accounts import AccountRepo
    from sim_bench.public_api.auth import Claims
    from sim_bench.public_api.uploads import FileIn, UploadService
    from sim_bench.serving.queue_kick import ModalQueueKick
    from sim_bench.serving.staging import select_images
    from sim_bench.storage.object_store import R2ObjectStore

    accounts = AccountRepo(db)
    probe_sub, probe_email = probe
    if not probe_email.endswith("@albumify.invalid"):
        raise SystemExit("only probe accounts (@albumify.invalid) may run this trial")
    accounts.invite(probe_email)
    account = accounts.record_consent(accounts.get_or_create(Claims(probe_sub, probe_email)).id)
    photos = _chosen(select_images, [Path(s) for s in ([src] if isinstance(src, (str, Path)) else src)], start, n)
    uploads = UploadService(db, R2ObjectStore.from_env().under("uploads/"), kick=ModalQueueKick())
    ticket = uploads.create(account, [FileIn(p.name, p.stat().st_size) for p in photos])
    logger.info("upload %s: %d photos, %.0f MB; estimate %s, upload %.1f min, processing %.1f min, $%.2f",
                ticket.upload_id, ticket.n_photos, ticket.total_bytes / 1e6, ticket.estimate.runner,
                ticket.estimate.upload_minutes, ticket.estimate.processing_minutes, ticket.estimate.dollars)
    t0 = time.time()

    def send(pair):
        f, path = pair
        r = requests.put(f.url, data=path.read_bytes(), headers={"Content-Type": f.content_type}, timeout=300)
        r.raise_for_status()

    with ThreadPoolExecutor(max_workers=max(1, senders)) as pool:     # the ticket's files are in the photos' order
        list(pool.map(send, zip(ticket.files, photos)))
    logger.info("uploaded in %.0f s", time.time() - t0)
    job_id = uploads.complete(account, ticket.upload_id)
    logger.info("job %s queued, queue kicked; waiting for watch_queue", job_id)
    return account.id, job_id


def _chosen(select, sources, start: int, n: int) -> list:
    """``n`` photos split evenly over ``sources`` (the first ones take the remainder), each from ``start``."""
    share, extra = divmod(n, len(sources))
    out = []
    for i, src in enumerate(sources):
        out.extend(select(src, start, share + (1 if i < extra else 0)))
    return out


def wait(db, account_id: str, job_id: str, timeout_min: float) -> int:
    """Follow the job to its end (each status / stage change logged); 0 when it succeeded and reads back."""
    from sim_bench.control.jobs import TERMINAL, JobRepo

    repo, last, t1 = JobRepo(db), None, time.time()
    while time.time() - t1 < timeout_min * 60:
        job = repo.get(job_id)
        now = (job.status, (job.progress or {}).get("stage"))
        if now != last:
            logger.info("+%4.0f s  %s %s", time.time() - t1, job.status, now[1] or "")
            last = now
        if job.status in TERMINAL:
            return _ended(db, job, account_id, (time.time() - t1) / 60)
        time.sleep(5)
    logger.error("job %s still %s after %.0f min", job_id, repo.get(job_id).status, timeout_min)
    return 1


def _ended(db, job, account_id: str, minutes: float) -> int:
    from sim_bench.control.jobs import JobRepo

    for e in JobRepo(db).events(job.id):
        logger.info("  event: %s", e.message)
    logger.info("job %s ended %s after %.1f min (error: %s)", job.id, job.status, minutes, job.error)
    if job.status != "succeeded":
        return 1
    return 0 if read_back(db, account_id, job.id) else 1


def read_back(db, account_id: str, job_id: str) -> bool:
    """The album as the website will read it; True only when it has picks, photos and people, and every photo has
    both its display copy and its view copy (spec-120 R10)."""
    from sqlalchemy.orm import sessionmaker

    from sim_bench.control.run_steps import RunStepRepo
    from sim_bench.public_api.album_repo import ALL, PublicAlbumRepo

    repo = PublicAlbumRepo(sessionmaker(bind=db.engine, expire_on_commit=False))
    album = repo.album(account_id, job_id)
    best = _photos(repo.photos(account_id, job_id))                  # Best default
    every = _photos(repo.photos(account_id, job_id, ALL))
    people = repo.people(account_id, job_id) or []
    steps = RunStepRepo(db).rows(job_id)
    n_display = sum(p.display_key is not None for p in every)
    n_view = sum(p.view_key is not None for p in every)
    logger.info("read back: album %r, %s picks, %d best photos, %d photos (%d display, %d view copies), %d people",
                getattr(album, "name", None), getattr(album, "n_picks", None), len(best), len(every),
                n_display, n_view, len(people))
    logger.info("run_steps: %d rows, %s", len(steps),
                ", ".join(f"{n} {s}" for s, n in _count(r.status for r in steps).items()))
    named = _named_after_files(every)
    logger.info("copies named after a file: %d of %d (spec-128 R11: 0)", len(named), len(every))
    ok = all([album, getattr(album, "n_picks", None), best, every, people, n_display == n_view == len(every),
              not named])
    if not ok:
        logger.error("the album does not read back through the public API (or a photo lacks a display / view copy)")
    return ok


def _named_after_files(photos) -> list:
    """Photo ids whose display or view copy is stored under a name holding the photo id (spec-128 R11: none)."""
    return [p.photo_id for p in photos if any(p.photo_id in (k or "") for k in (p.view_key, p.display_key))]


def _photos(view) -> list:
    return view.photos if view else []


def _count(items):
    out = {}
    for i in items:
        out[i] = out.get(i, 0) + 1
    return out


if __name__ == "__main__":
    sys.exit(main())
