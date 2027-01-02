"""New upload links for the files not sent yet (spec-122 T0.2, R4): ``POST /v1/uploads/{id}/resign``.

    UploadLinks.resign(account, upload_id, indices) -> Resigned: one signed PUT link per asked file, by its index
    in the upload (the order ``create`` was given the files in), with the size and type of the first signing

The website asks when its links are about to expire, after the phone slept past them, or after a reload; it sends
only the indices still missing, so nothing already sent is sent again. Refused: another account's upload (or one
that does not exist) ``KeyError`` (404); a deleted account 409; consent withdrawn 403; an index not in the upload
422 ``bad_request``; an upload already completed 409 ``upload_done`` (its files are the album's now); an upload
started more than ``retention_days`` ago, or whose files the retention sweep removed, 410 ``upload_gone``.
Nothing counts in the quota until ``complete``, so a re-sign is free. Logs carry the upload id and counts, never a
file name.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Sequence

from sim_bench.control.db import ControlDB
from sim_bench.control.models import Account, Upload
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.limits import Limits
from sim_bench.public_api.uploads import UploadRefused
from sim_bench.storage.object_store import ObjectStore

logger = logging.getLogger(__name__)

__all__ = ["UploadLinks", "Resigned", "IndexedFile"]


@dataclass(frozen=True, slots=True)
class IndexedFile:
    index: int                             # place in the upload's file list
    name: str
    url: str
    content_type: str                      # send exactly this Content-Type with the PUT


@dataclass(frozen=True, slots=True)
class Resigned:
    expires_at: datetime
    files: List[IndexedFile]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(t: datetime) -> datetime:
    return t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)     # SQLite gives naive UTC back


class UploadLinks:
    def __init__(self, db: ControlDB, store: ObjectStore, limits: Limits, *, clock: Callable[[], datetime] = _now):
        """``store``: the uploads (R2 ``uploads/``), the same one ``UploadService`` signs its first links with."""
        self.db, self.store, self.limits, self._clock = db, store, limits, clock

    def resign(self, account: Account, upload_id: str, indices: Sequence[int]) -> Resigned:
        AccountRepo.require_active(account)
        AccountRepo.require_consent(account)
        with self.db.read_session() as s:
            upload = s.get(Upload, upload_id)
        if upload is None or upload.account_id != account.id:
            raise KeyError(upload_id)
        self._check(upload, indices)
        expires_s = int(self.limits.upload_url_minutes * 60)
        files = [self._link(upload, i, expires_s) for i in dict.fromkeys(indices)]
        logger.info("upload %s: %d links signed again", upload_id, len(files))
        return Resigned(expires_at=self._clock() + timedelta(seconds=expires_s), files=files)

    def _check(self, upload: Upload, indices: Sequence[int]) -> None:
        if upload.completed_at is not None:
            raise UploadRefused("the upload is complete; its links cannot be renewed", 409, "upload_done")
        too_old = self._clock() - _utc(upload.created_at) > timedelta(days=self.limits.retention_days)
        if too_old or upload.originals_deleted_at is not None:
            raise UploadRefused("the upload was started too long ago; start it again", 410, "upload_gone")
        outside = [i for i in indices if not 0 <= i < len(upload.files)]
        if not indices or outside:
            raise UploadRefused(f"indices must be 0..{len(upload.files) - 1}, at least one", 422, "bad_request")

    def _link(self, upload: Upload, index: int, expires_s: int) -> IndexedFile:
        f = upload.files[index]
        url = self.store.presigned_put(f"{upload.id}/{f['key']}", f["size"], f["content_type"], expires_s)
        return IndexedFile(index=index, name=f["name"], url=url, content_type=f["content_type"])
