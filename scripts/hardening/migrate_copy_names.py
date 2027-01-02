"""Rename an album's picture copies to the spec-128 names (R11, spec-123 F3): ``display/<file>.jpg`` and
``view/<file>.jpg`` become ``CopyNames`` names that hold no file name; the photo rows follow.

    python -m scripts.hardening.migrate_copy_names                 # dry run: what would move, probe albums only
    python -m scripts.hardening.migrate_copy_names --apply         # do it (probe albums only)
    python -m scripts.hardening.migrate_copy_names --apply --all   # every account's album (the owner decides)

Per copy, in this order: the bytes are written under the new key, the row is pointed at it, then the old key is
deleted; a crash between steps leaves a working album (the row points at a copy that exists). An album being made is
skipped (its loader still writes rows). The owner's own runs (no account) are never touched. Needs DATABASE_URL and
R2_* (``$ALBUMIFY_ENV_FILE``), or ``--db`` / ``--store`` for a local try.
"""
from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence

from sqlalchemy import select

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import SUCCEEDED
from sim_bench.control.models import Account, Job, Photo
from sim_bench.storage.copy_names import CopyNames
from sim_bench.storage.object_store import DISPLAY_DIR, VIEW_DIR, ObjectStore, job_key

logger = logging.getLogger("migrate_copy_names")

PROBE_DOMAIN = "@albumify.invalid"
COLUMNS = ((DISPLAY_DIR, "display_key"), (VIEW_DIR, "view_key"))


@dataclass
class Moved:
    albums: List[str] = field(default_factory=list)
    copies: int = 0
    already: int = 0
    missing: List[str] = field(default_factory=list)       # rows whose old copy is not in the store


def albums_to_move(db: ControlDB, everyone: bool) -> List[str]:
    """Finished albums of accounts (probe accounts only unless ``everyone``), oldest first."""
    q = (select(Job.id).join(Account, Account.id == Job.owner_id).where(Job.status == SUCCEEDED)
         .order_by(Job.created_at))
    if not everyone:
        q = q.where(Account.email.like(f"%{PROBE_DOMAIN}"))
    with db.read_session() as s:
        return list(s.scalars(q))


def migrate(db: ControlDB, store: ObjectStore, job_ids: Sequence[str], apply: bool) -> Moved:
    """Move every old-named copy of ``job_ids`` (``store``: the job store, keys ``<job_id>/<folder>/...``)."""
    res = Moved()
    for job_id in job_ids:
        with db.read_session() as s:
            photos = list(s.scalars(select(Photo).where(Photo.job_id == job_id)))
        names = CopyNames(job_id, {p.photo_id: p.input_key for p in photos if p.input_key})
        for p in photos:
            _move_photo(db, store, names, p, apply, res)
        res.albums.append(job_id)
    return res


def _move_photo(db: ControlDB, store: ObjectStore, names: CopyNames, p: Photo, apply: bool, res: Moved) -> None:
    for folder, column in COLUMNS:
        old = getattr(p, column)
        if not old or p.photo_id not in names.files:
            continue
        new = names.key(folder, p.photo_id)
        if old == new:
            res.already += 1
            continue
        res.copies += 1
        if not apply:
            continue
        try:
            data = store.get(job_key(p.job_id, old))
        except KeyError:
            res.missing.append(f"{p.job_id}/{old}")
            continue
        store.put(job_key(p.job_id, new), data)
        with db.session() as s:
            row = s.get(Photo, (p.job_id, p.photo_id))
            setattr(row, column, new)
        store.delete(job_key(p.job_id, old))


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="move the copies (default: only count them)")
    ap.add_argument("--all", action="store_true", help="every account's albums, not only probe accounts'")
    ap.add_argument("--db", help="a database URL instead of DATABASE_URL")
    ap.add_argument("--store", type=Path, help="a local job-store folder instead of R2 jobs/")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from sim_bench.storage.database import load_env
    load_env()
    db = ControlDB(a.db) if a.db else ControlDB()
    if a.store is not None:
        from sim_bench.storage.object_store import LocalObjectStore
        store: ObjectStore = LocalObjectStore(a.store)
    else:
        from sim_bench.storage.object_store import R2ObjectStore
        store = R2ObjectStore.from_env()
    res = migrate(db, store, albums_to_move(db, a.all), a.apply)
    logger.info("%s: %d albums, %d copies %s, %d already named, %d missing", "applied" if a.apply else "dry run",
                len(res.albums), res.copies, "moved" if a.apply else "to move", res.already, len(res.missing))
    return 1 if res.missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
