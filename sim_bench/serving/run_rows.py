"""Remove one run's rows from the API tables (``pipeline_runs`` and what hangs off it), and its album when no other
run uses it. Light (no pipeline, no torch): the owner API's ``PipelineService.delete_run`` and the public site's
daily purge (``public_api/deleter.py``, on Modal's small image) share it, so a run is removed in one way. It lives
in ``serving`` beside ``worker_persister.write_run_rows``, the writer of the same rows: the public API reaches the
run tables through the serving layer and never imports the frozen owner API (spec-120 gate v2).

    delete_run_rows(session, run_id)   metric rows, then the run (result, people, events, overrides cascade)
    delete_album_if_empty(session, id) the album row, once no run points at it
"""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sim_bench.api.database.models import Album, FaceMetricRow, ImageMetricRow, PipelineRun

logger = logging.getLogger(__name__)

__all__ = ["delete_run_rows", "delete_album_if_empty"]


def delete_run_rows(session: Session, run_id: str) -> Optional[str]:
    """Delete run ``run_id``'s rows in ``session`` (not committed); returns its album id, None if there was no
    run."""
    run = session.get(PipelineRun, run_id)
    if run is None:
        return None
    for model in (FaceMetricRow, ImageMetricRow):       # no ORM cascade from the run to these
        session.query(model).filter(model.run_id == run_id).delete(synchronize_session=False)
    album_id = run.album_id
    session.delete(run)                                 # result, people, events, overrides cascade
    return album_id


def delete_album_if_empty(session: Session, album_id: Optional[str]) -> bool:
    """Delete album ``album_id`` (not committed) if no run uses it any more; True if it was deleted."""
    if album_id is None:
        return False
    session.flush()
    if session.scalar(select(func.count()).select_from(PipelineRun).where(PipelineRun.album_id == album_id)):
        return False
    album = session.get(Album, album_id)
    if album is None:
        return False
    session.delete(album)
    return True
