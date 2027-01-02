"""How long the feature cache keeps what it learnt from a staged photo (SIGHTING-173, privacy choice C1).

The worker's feature cache (``universal_cache``, the one database) keys a photo of the shared input store by its
content: ``staged:<sha16>/<name>.jpg`` (faces ``...:face_<n>``, detail copies ``<name>.detail.jpg``; see
:mod:`sim_bench.pipeline.cache_handler`). Those rows hold face fingerprints (``face_embedding``) and photo scores of
public uploads, so they must go when the photo's albums go:

    forget(session, folders)         delete every ``staged:<sha16>/...`` row of these photo folders (the caller
                                     has checked that no job still claims them: ``AlbumDeleter``)
    expire(session, cutoff)          delete ``staged:`` rows not used (read or written) since ``cutoff``: a
                                     safety net, so nothing lingers when a purge was missed
    UsageCacheHandler                the worker's cache handler (``curate_job.run_plan``): a read moves a
                                     ``staged:`` row's ``last_accessed`` on, at most once a day, in one UPDATE
                                     per step, so ``expire`` counts reads as use (the base handler never did)

Rows of any other key (the owner's own runs on plain folders) are never touched. Light imports: runs in Modal's
small sweep image.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Set, Tuple

from sqlalchemy import delete, func, or_, update
from sqlalchemy.orm import Session

from sim_bench.api.database.models import UniversalCache
from sim_bench.pipeline.cache_handler import CONTENT_PREFIX, CacheKey, UniversalCacheHandler

logger = logging.getLogger(__name__)

__all__ = ["forget", "expire", "folder_of", "FOLDER_LEN", "UsageCacheHandler", "USE_RESOLUTION"]

FOLDER_LEN = 16                     # sha16: the photo's folder in the input store
_KEY_HEAD = len(CONTENT_PREFIX) + FOLDER_LEN
_CHUNK = 1000
USE_RESOLUTION = timedelta(days=1)  # a read moves a row's last use on at most once a day: not one write per step


def folder_of(input_key: str) -> str:
    """``<sha16>/<name>.jpg`` (an input-store key) -> ``<sha16>``."""
    return input_key.split("/", 1)[0]


def forget(session: Session, folders: Iterable[str]) -> int:
    """Delete the cache rows of these photo folders; returns how many. The caller commits."""
    heads = sorted({f"{CONTENT_PREFIX}{f}" for f in folders if len(f) == FOLDER_LEN})
    n = 0
    for i in range(0, len(heads), _CHUNK):
        n += session.execute(delete(UniversalCache).where(
            UniversalCache.image_path.like(f"{CONTENT_PREFIX}%"),
            func.substr(UniversalCache.image_path, 1, _KEY_HEAD).in_(heads[i:i + _CHUNK]))
            .execution_options(synchronize_session=False)).rowcount or 0
    return n


def expire(session: Session, cutoff: datetime) -> int:
    """Delete ``staged:`` rows last used before ``cutoff`` (naive UTC, as the cache stores it). The caller commits."""
    last_used = func.coalesce(UniversalCache.last_accessed, UniversalCache.created_at)
    return session.execute(delete(UniversalCache).where(
        UniversalCache.image_path.like(f"{CONTENT_PREFIX}%"), last_used < cutoff)
        .execution_options(synchronize_session=False)).rowcount or 0


class UsageCacheHandler(UniversalCacheHandler):
    """:class:`UniversalCacheHandler` that records reads of content-keyed (``staged:``) rows as use."""

    def load_many(self, keys: List[CacheKey]) -> Dict[str, Tuple[bytes, Dict[str, Any]]]:
        results = super().load_many(keys)
        hits: Dict[Tuple[str, str], Set[str]] = {}
        for key in keys:
            path, content = self.db_key(key.image_path)
            if content and f"{key.image_path}:{key.feature_type}:{key.model_name}" in results:
                hits.setdefault((key.feature_type, key.model_name), set()).add(path)
        if hits:
            self._mark_used(hits, datetime.utcnow())
        return results

    def _mark_used(self, hits: Dict[Tuple[str, str], Set[str]], now: datetime) -> None:
        stale = now - USE_RESOLUTION
        for (feature, model), paths in hits.items():
            ordered = sorted(paths)
            for i in range(0, len(ordered), _CHUNK):
                self._session.execute(update(UniversalCache).where(
                    UniversalCache.feature_type == feature, UniversalCache.model_name == model,
                    UniversalCache.image_path.in_(ordered[i:i + _CHUNK]),
                    or_(UniversalCache.last_accessed.is_(None), UniversalCache.last_accessed < stale))
                    .values(last_accessed=now).execution_options(synchronize_session=False))
        self._session.commit()          # never leave a transaction open while the step computes (spec-117 T8.2)
