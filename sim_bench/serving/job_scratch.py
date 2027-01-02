"""A public album's working folder on the Modal jobs Volume (SIGHTING-173).

The GPU worker keeps each run's scratch under ``<root>/<job_id>/`` on ``albumify-jobs`` (``album.json``,
``run.json``, ``results/`` with the face fingerprints ``embeddings.npy``, ``faces/``): for debugging only, the album
itself is in the database and R2. When a public album is purged that folder must go too:

    JobScratch(root).remove(job_id)          one purged album (the daily sweep, ``AlbumDeleter.remove_scratch``)
    JobScratch(root).remove_orphans(db)      every public folder (``up-...``, :func:`new_upload_id`) whose job row
                                             is gone: the albums "delete for good now" purged from the API, which
                                             has no Volume mounted; the next daily sweep removes their folders

Only public folders (``up-`` ids) are ever removed by :meth:`remove_orphans`; the owner's own runs (other ids) are
left alone. Light imports: runs in Modal's small sweep image.
"""
from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path
from typing import List

from sqlalchemy import select

from sim_bench.control.db import ControlDB
from sim_bench.control.models import Job

logger = logging.getLogger(__name__)

__all__ = ["JobScratch", "PUBLIC_ID"]

PUBLIC_ID = re.compile(r"^up-[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$")      # sim_bench.public_api.uploads.new_upload_id
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_CHUNK = 1000


class JobScratch:
    def __init__(self, root: Path | str):
        self.root = Path(root)

    def remove(self, job_id: str) -> bool:
        """Delete ``<root>/<job_id>/``; True if it was there. Never leaves the root."""
        if not _SAFE_ID.match(job_id or "") or job_id in (".", ".."):
            raise ValueError(f"invalid job id {job_id!r}")
        folder = self.root / job_id
        if not folder.is_dir():
            return False
        shutil.rmtree(folder)
        logger.info("job scratch: %s removed", job_id)
        return True

    def public_folders(self) -> List[str]:
        return sorted(p.name for p in self.root.iterdir() if p.is_dir() and PUBLIC_ID.match(p.name)) \
            if self.root.is_dir() else []

    def remove_orphans(self, db: ControlDB) -> List[str]:
        """Delete the public folders whose job row no longer exists (purged); returns their ids. A job row is
        written before its run makes the folder, so a folder without one was purged."""
        names = self.public_folders()
        alive = set()
        with db.read_session() as s:
            for i in range(0, len(names), _CHUNK):
                alive.update(s.scalars(select(Job.id).where(Job.id.in_(names[i:i + _CHUNK]))))
        gone = [n for n in names if n not in alive]
        for job_id in gone:
            self.remove(job_id)
        if gone:
            logger.info("job scratch: %d folders of purged albums removed", len(gone))
        return gone
