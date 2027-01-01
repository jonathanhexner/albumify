"""A job's files in the job store, for ``JobService``: a folder's photos staged into the shared input store
(spec-112 A2), and what a cancelled job produced removed again (spec-115 R4, spec-117 R7).

    FolderStager(store, repo).stage(job_id, source, start, n)   photos in, manifest written, one job-log line
    discard_partial_results(store, job_id)               album, run record, results, display and face files gone
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Optional

from sim_bench.control.jobs import JobRepo
from sim_bench.serving.job_store import JobStore
from sim_bench.serving.staging import downsample, select_images
from sim_bench.storage.object_store import DISPLAY_DIR, FACES_DIR, VIEW_DIR

logger = logging.getLogger(__name__)

__all__ = ["FolderStager", "discard_partial_results", "pixel_size"]


def pixel_size(photo: Path) -> list:
    """[width, height] of the original as stored (no EXIF turn), read from its header only."""
    from PIL import Image

    with Image.open(photo) as img:
        return [int(img.size[0]), int(img.size[1])]


class FolderStager:
    """A folder's photos into the shared input store (``store.inputs``), the job's manifest, a job-log line."""

    def __init__(self, store: JobStore, repo: JobRepo):
        self.store, self.repo = store, repo

    def stage(self, job_id: str, source: Path, start: int, n: Optional[int]) -> None:
        """Put the folder's photos in the shared input store (only new ones are resized); point the job at them."""
        store = self.store
        keys, originals, sizes, fresh = [], {}, {}, 0
        for photo in select_images(source, start, n):
            try:
                key = store.inputs.key_for(photo)
                if not store.inputs.has(key):
                    store.inputs.put_bytes(key, downsample(photo))
                    fresh += 1
                keys.append(key)
                originals[key] = str(photo)
                sizes[key] = pixel_size(photo)
            except Exception as e:   # one unreadable file must not sink the job; it is logged
                logger.warning("skipping unreadable image %s: %s", photo, e)
        if not keys:
            raise ValueError(f"no readable images in {source}")
        store.write_input_manifest(job_id, keys, originals, sizes)
        self.repo.log(job_id, f"staged {len(keys)} photos ({fresh} new, {len(keys) - fresh} already staged)")


def discard_partial_results(store: JobStore, job_id: str) -> None:
    """A cancelled job keeps its staged photos (shared) and nothing else it produced."""
    paths = store.paths(job_id)
    for f in (paths.album_path, paths.run_path):
        f.unlink(missing_ok=True)
    for d in (paths.results_dir, paths.display_dir, paths.faces_dir):
        shutil.rmtree(d, ignore_errors=True)
    if not store.objects.is_local:            # spec-117: and what the worker put in R2
        for sub in ("results", DISPLAY_DIR, FACES_DIR, VIEW_DIR):
            store.objects.delete_prefix(f"{job_id}/{sub}/")
