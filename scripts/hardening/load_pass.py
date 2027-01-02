"""spec-128 R6 (and R5's read time): concurrent readers against the live API, modest and within free tiers.

    python -m scripts.hardening.load_pass --workers 30 --minutes 3            # phase A + B on every probe album
    python -m scripts.hardening.load_pass --album <job id> --reads 40         # R5: one album's read time, warm

Share links are made for finished probe albums (``@albumify.invalid`` accounts only) through ``ShareLinks`` on the
live database, and turned off at the end.

    phase A  within limits: ``--workers`` threads for ``--minutes``: share opens (``POST /v1/shared/album``) paced so
             no link passes ~100 opens a minute (its limit is 120), and ``/health`` in between
    phase B  burst: ``--burst-workers`` threads open ONE link for ``--burst-s`` seconds: past 120 a minute the answer
             must be 429, never a 5xx (the limit holds under load; each still costs one database lookup)
    Neon     active connections sampled every 10 s from ``pg_stat_activity`` (the pooler allows 10,000 clients;
             the API's engine holds at most 10 per container)

An error is a 5xx, a timeout or a dropped connection; a 429 is counted apart (it is the limit working). Prints
p50 / p95 / max per route and phase. Needs DATABASE_URL (``$ALBUMIFY_ENV_FILE``); costs only Modal CPU seconds.
"""
from __future__ import annotations

import argparse
import logging
import statistics
import sys
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import requests

logger = logging.getLogger("load_pass")

API = "https://jonathan-hexner--albumify-api.us-east.modal.run"
PROBE_DOMAIN = "@albumify.invalid"
PER_LINK_PER_MIN = 100                      # under the 120 a minute each link allows


@dataclass
class Tally:
    times: Dict[str, List[float]] = field(default_factory=lambda: defaultdict(list))
    status: Dict[str, Dict[int, int]] = field(default_factory=lambda: defaultdict(lambda: defaultdict(int)))
    errors: List[str] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def add(self, route: str, seconds: float, status: Optional[int], error: Optional[str] = None) -> None:
        with self.lock:
            if status is not None:
                self.status[route][status] += 1
                if status < 500:
                    self.times[route].append(seconds)
            if error is not None or (status is not None and status >= 500):
                self.errors.append(f"{route}: {error or status}")

    def report(self, phase: str) -> Dict[str, dict]:
        out = {}
        for route, ts in sorted(self.times.items()):
            ts = sorted(ts)
            p95 = ts[max(0, int(round(0.95 * len(ts))) - 1)] if ts else float("nan")
            out[route] = {"n": sum(self.status[route].values()), "status": dict(self.status[route]),
                          "p50_ms": round(1000 * statistics.median(ts)) if ts else None,
                          "p95_ms": round(1000 * p95), "max_ms": round(1000 * ts[-1]) if ts else None}
            logger.info("%s %-22s %s", phase, route, out[route])
        logger.info("%s errors: %d %s", phase, len(self.errors), self.errors[:5])
        return out


def probe_albums(db) -> List[tuple]:
    """(account id, job id) of every finished album of a probe account."""
    from sqlalchemy import select

    from sim_bench.control.jobs import SUCCEEDED
    from sim_bench.control.models import Account, Job
    with db.read_session() as s:
        return [tuple(r) for r in s.execute(
            select(Account.id, Job.id).join(Job, Job.owner_id == Account.id)
            .where(Account.email.like(f"%{PROBE_DOMAIN}"), Job.status == SUCCEEDED, Job.deleted_at.is_(None)))]


def make_links(db, albums, best: int = 30) -> Dict[str, str]:
    """job id -> a share token (a new link, or the album's link changed to ``best``)."""
    from sim_bench.public_api.accounts import AccountRepo
    from sim_bench.public_api.shares import ShareLinks, ShareSettings
    shares, accounts = ShareLinks(db), AccountRepo(db)
    return {job: shares.put(accounts.get(acc), job, ShareSettings(best=best)).token for acc, job in albums}


def _get(session, tally, route, method, url, **kw):
    t0 = time.perf_counter()
    try:
        r = session.request(method, url, timeout=30, **kw)
        tally.add(route, time.perf_counter() - t0, r.status_code)
    except requests.RequestException as e:
        tally.add(route, time.perf_counter() - t0, None, type(e).__name__)


def phase_a(api: str, tokens: List[str], workers: int, seconds: float) -> Tally:
    tally, stop = Tally(), time.time() + seconds
    gap = 60.0 / (PER_LINK_PER_MIN * len(tokens))           # seconds between share opens, all workers together
    next_open, lock = [time.time()], threading.Lock()

    def worker(i):
        s = requests.Session()
        n = 0
        while time.time() < stop:
            with lock:
                due = next_open[0] <= time.time()
                if due:
                    next_open[0] += gap
            if due:
                _get(s, tally, "share_open", "POST", f"{api}/v1/shared/album", json={"token": tokens[n % len(tokens)]})
                n += 1
            else:
                _get(s, tally, "health", "GET", f"{api}/health")

    _run(worker, workers)
    return tally


def phase_b(api: str, token: str, workers: int, seconds: float) -> Tally:
    tally, stop = Tally(), time.time() + seconds

    def worker(i):
        s = requests.Session()
        while time.time() < stop:
            _get(s, tally, "share_open_burst", "POST", f"{api}/v1/shared/album", json={"token": token})

    _run(worker, workers)
    return tally


def _run(worker, n: int) -> None:
    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


class ConnSampler(threading.Thread):
    """The database's connection count every ``every`` s (max kept), from one small session."""

    def __init__(self, db, every: float = 10.0):
        super().__init__(daemon=True)
        self.db, self.every, self.samples, self._stop = db, every, [], threading.Event()

    def run(self):
        from sqlalchemy import text
        while not self._stop.is_set():
            with self.db.read_session() as s:
                self.samples.append(s.execute(text(
                    "select count(*) filter (where state = 'active'), count(*) from pg_stat_activity "
                    "where datname = current_database()")).one())
            self._stop.wait(self.every)

    def stop(self):
        self._stop.set()
        self.join(timeout=30)


def album_read(api: str, token: str, reads: int) -> dict:
    """One link opened ``reads`` times in a row after a warm-up: how long the album takes to answer."""
    s, times = requests.Session(), []
    s.post(f"{api}/v1/shared/album", json={"token": token}, timeout=60)       # wake the container
    for _ in range(reads):
        t0 = time.perf_counter()
        r = s.post(f"{api}/v1/shared/album", json={"token": token}, timeout=30)
        r.raise_for_status()
        times.append(time.perf_counter() - t0)
    times.sort()
    out = {"photos": len(r.json()["photos"]), "p50_ms": round(1000 * statistics.median(times)),
           "p95_ms": round(1000 * times[int(0.95 * len(times)) - 1]), "max_ms": round(1000 * times[-1])}
    logger.info("album read: %s", out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--api", default=API)
    ap.add_argument("--workers", type=int, default=30)
    ap.add_argument("--minutes", type=float, default=3)
    ap.add_argument("--burst-workers", type=int, default=50)
    ap.add_argument("--burst-s", type=float, default=40)
    ap.add_argument("--album", help="R5: only time this probe album's read (Best 30 and Best 50)")
    ap.add_argument("--reads", type=int, default=40)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from sim_bench.storage.database import load_env
    load_env()
    from sim_bench.control.db import ControlDB
    from sim_bench.public_api.shares import ShareLinks

    db = ControlDB()
    albums = [x for x in probe_albums(db) if a.album is None or x[1] == a.album]
    if not albums:
        logger.error("no finished probe album%s", f" {a.album}" if a.album else "s")
        return 2
    links = make_links(db, albums)
    try:
        if a.album:
            album_read(a.api, links[a.album], a.reads)
            album_read(a.api, make_links(db, albums, best=50)[a.album], a.reads)
            return 0
        logger.info("load pass on %d probe albums, %d workers, %.1f min", len(links), a.workers, a.minutes)
        sampler = ConnSampler(db)
        sampler.start()
        ta = phase_a(a.api, list(links.values()), a.workers, a.minutes * 60)
        tb = phase_b(a.api, next(iter(links.values())), a.burst_workers, a.burst_s)
        sampler.stop()
        ta.report("A")
        tb.report("B")
        logger.info("neon connections (active, all): max %s over %d samples",
                    max(sampler.samples, default=None), len(sampler.samples))
        return 1 if ta.errors or tb.errors else 0
    finally:
        shares = ShareLinks(db)
        for acc, job in albums:
            shares.revoke(acc, job)
        logger.info("share links turned off again (%d)", len(albums))


if __name__ == "__main__":
    sys.exit(main())
