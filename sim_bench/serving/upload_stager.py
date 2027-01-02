"""An upload's originals in R2 -> the job's 768 px inputs (spec-120 R10), on Modal's CPU before the GPU run.

    UploadStager.calc(StageInputs)      read each original from R2 ``uploads/<job_id>/<key>`` (a re-run: the earlier
                                        upload's, ``uploads/<originals_of>/<key>``), check it is a photo,
                                        768 px copy with EXIF into the shared input store (by content: a photo
                                        staged before is not redone), and the manifest the worker needs
                                        and (W6a) a 2048 px view copy without the location into the job store
                                        ``jobs/<job_id>/view/<name>.jpg`` (``CopyNames``: no file name in it,
                                        spec-128 R11), from the same decode
    launch_upload_job(...)              the Modal step around it: stage, mark the job running, start the GPU run
                                        and put its call id on the job (the watchdog follows it from there)

The photo id downstream is the original file's name without its extension, as for a folder run. Names are made safe
and unique (two ``IMG_0001.jpg`` from different folders become ``IMG_0001`` and ``IMG_0001_2``); a file whose
content is already in the upload is staged once. A file that is not a readable photo is skipped and logged, never
fatal; an upload with no readable photo fails the job. View copies are made here because staging is the only step
that holds the originals (they are deleted after 7 days); their uploads run in parallel and all finish before the GPU
run starts, and a failed upload fails the job (a photo without its view copy would be a broken full view).

SIGHTING-172: the originals are read (GET + decode + both copies) by ``READ_WORKERS`` threads, at most twice that
many ahead of the file being accepted; files are accepted one at a time in upload order, so photo ids, duplicates
and skips are exactly as before. A photo whose 768 px input is already staged is decoded at reduced size for its
view copy (:func:`draft_for`, JPEG); the 768 px input always comes from a full decode, byte for byte as before.

spec-128 R3: a photo over ``max_pixels`` is skipped ("too many pixels", PIL's decompression-bomb refusal included),
and every decode holds its pixels in one :class:`PixelBudget`, so the read workers together never decode more than
``budget_pixels`` at once (a 4 GB staging container, spec-106 AC5).
"""
from __future__ import annotations

import logging
import re
from collections import Counter, deque
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, Iterator, List, Optional, Sequence, Set, Tuple, TypeVar

from PIL import Image

from sim_bench.serving.input_store import InputStore
from sim_bench.serving.job_store import INPUTS_PREFIX
from sim_bench.serving.pixel_budget import PixelBudget
from sim_bench.serving.staging import ANALYSIS_EDGE, DETAIL_EDGE, downsample_image, draft_for, open_photo
from sim_bench.storage.copy_names import CopyNames
from sim_bench.storage.object_store import (MAX_QUEUED_UPLOADS, READ_WORKERS, UPLOAD_WORKERS, VIEW_DIR, ObjectStore,
                                            job_key)
from sim_bench.utils.boundary_log import log_boundary

logger = logging.getLogger(__name__)

__all__ = ["StageInputs", "StageResult", "UploadStager", "launch_upload_job", "photo_stem", "unused_stem",
           "NoReadablePhoto", "TooManyPixels"]



class NoReadablePhoto(ValueError):
    """No file of the upload is a photo PIL can read (``jobs.failed_step`` = ``NO_READABLE_PHOTO``)."""

    def __init__(self) -> None:
        super().__init__("none of the uploaded files is a readable photo")


class TooManyPixels(ValueError):
    """A photo with more pixels than the stager decodes (spec-128 R3); skipped, with this as its reason."""

    def __init__(self, pixels: Optional[int], limit: int):
        shown = f"{pixels / 1e6:.0f} MP, " if pixels else ""
        super().__init__(f"too many pixels ({shown}the limit is {limit / 1e6:.0f} MP)")


_PIL_LIMIT = 2 * (Image.MAX_IMAGE_PIXELS or 0) or 178_956_970     # PIL refuses an image past twice its limit
_UNSAFE = re.compile(r"[^\w\-. ()]+", re.UNICODE)


def photo_stem(name: str) -> str:
    """A safe photo id from a browser's file name: no folders, no characters a key or a path could trip on."""
    stem = Path(name.replace("\\", "/")).stem
    stem = _UNSAFE.sub("_", stem).strip(" .") or "photo"
    return stem[:120]


@dataclass(frozen=True, slots=True)
class StageInputs:
    job_id: str
    files: Sequence[Dict]          # the upload row's files: [{name, key, size, content_type}]
    originals_of: Optional[str] = None   # a re-run (spec-120 R12): the upload whose originals these are; None = own

    @property
    def originals(self) -> str:
        """The ``uploads/`` folder the originals are read from."""
        return self.originals_of or self.job_id


@dataclass(frozen=True, slots=True)
class StageResult:
    keys: List[str]
    originals: Dict[str, str]                      # input key -> the file name the user uploaded
    sizes: Dict[str, List[int]]                    # input key -> the original's [width, height]
    n_new: int = 0                                 # staged now (the rest were in the input store already)
    n_views: int = 0                               # 2048 px view copies written to the job store
    skipped: List[Tuple[str, str]] = field(default_factory=list)   # (file name, why)

    @property
    def manifest(self) -> Dict:
        return {"inputs": self.keys, "originals": self.originals, "sizes": self.sizes}


def unused_stem(stem: str, used: Set[str]) -> str:
    """``stem``, or ``stem_2``, ``stem_3`` ... : the first not in ``used`` (``IMG_0001`` twice beside an uploaded
    ``IMG_0001_2`` gives ``IMG_0001_2_2``, never a second ``IMG_0001_2`` that would overwrite its view copy)."""
    if stem not in used:
        return stem
    n = 2
    while f"{stem}_{n}" in used:
        n += 1
    return f"{stem}_{n}"


@dataclass
class _Batch:
    """What ``UploadStager.calc`` has accepted so far, and the view-copy uploads still running."""
    job_id: str
    puts: ThreadPoolExecutor
    keys: List[str] = field(default_factory=list)
    originals: Dict[str, str] = field(default_factory=dict)
    sizes: Dict[str, List[int]] = field(default_factory=dict)
    skipped: List[Tuple[str, str]] = field(default_factory=list)
    used: Set[str] = field(default_factory=set)             # photo ids of the files accepted so far
    pending: List[Future] = field(default_factory=list)
    n_new: int = 0
    n_views: int = 0

    def result(self) -> "StageResult":
        return StageResult(keys=self.keys, originals=self.originals, sizes=self.sizes, n_new=self.n_new,
                           skipped=self.skipped, n_views=self.n_views)


@dataclass(frozen=True, slots=True)
class _Read:
    """One uploaded file as a read worker left it: its bytes, its photo id and input key before de-duplication, the
    768 px bytes if that key was not staged yet, its view copy; ``why`` = the reason to skip it (None = readable)."""
    f: Dict
    data: Optional[bytes] = None
    stem: str = ""
    key: Optional[str] = None
    size: Optional[List[int]] = None
    staged: Optional[bytes] = None
    view: Optional[bytes] = None
    why: Optional[str] = None
    detail: Optional[bytes] = None           # spec-127 R1: the 1536 px detail copy if not staged yet


@dataclass(frozen=True, slots=True)
class _Staged:
    """One accepted file: its input key, photo id, original size, the 768 px bytes if new, its view copy if any."""
    key: str
    stem: str
    size: List[int]
    staged: Optional[bytes]
    view: Optional[bytes]
    detail: Optional[bytes] = None


class UploadStager:
    def __init__(self, uploads: ObjectStore, inputs: InputStore, *, view_edge: int,
                 views: Optional[ObjectStore] = None, max_queued: int = MAX_QUEUED_UPLOADS,
                 read_workers: int = READ_WORKERS, detail: bool = False, max_pixels: Optional[int] = None,
                 budget_pixels: Optional[int] = None):
        """``uploads``: the R2 store under ``uploads/``; ``inputs``: the shared input store (Modal Volume);
        ``view_edge``: the view copies' longest edge (``Limits.view_edge``, ``configs/public.yaml``); ``views``: the
        job store (R2 under ``jobs/``) for the view copies, None = none written (owner runs, older callers);
        ``max_queued``: view copies waiting for their upload at most (memory bound); ``read_workers``: originals
        read and decoded at once (SIGHTING-172); ``detail``: also stage the 1536 px detail copy (spec-127 R1);
        ``max_pixels``: a photo with more is skipped (``Limits.max_megapixels``; None = PIL's own limit);
        ``budget_pixels``: at most this many pixels decoded at once by all read workers (``Limits.staging_megapixels``;
        None = no bound) (spec-128 R3)."""
        self.uploads, self.inputs, self.views, self.detail = uploads, inputs, views, detail
        self.view_edge, self.max_queued, self.read_workers = view_edge, max_queued, read_workers
        self.max_pixels = max_pixels
        self.budget = PixelBudget(budget_pixels) if budget_pixels else None

    def calc(self, inputs: StageInputs) -> StageResult:
        with log_boundary("job stage_upload", inputs.job_id):
            return self._stage(inputs)

    def _stage(self, inputs: StageInputs) -> StageResult:
        with ThreadPoolExecutor(max_workers=UPLOAD_WORKERS, thread_name_prefix="view") as puts, \
                ThreadPoolExecutor(max_workers=self.read_workers, thread_name_prefix="read") as reads:
            batch = _Batch(job_id=inputs.job_id, puts=puts)
            for read in _in_order(reads, lambda f: self._read(inputs.originals, f), inputs.files,
                                  ahead=2 * self.read_workers):
                one = self._take(read, batch)
                if one is not None:
                    self._accept(read.f, one, batch)
            for done in batch.pending:
                done.result()                    # a failed view-copy upload fails the job, before the GPU run
        if batch.skipped:                # counts and reasons only: photo file names are never logged (G7)
            logger.warning("job %s: skipped %d of %d files: %s", inputs.job_id, len(batch.skipped),
                           len(inputs.files), _reason_counts(batch.skipped))
        if not batch.keys:
            raise NoReadablePhoto()
        return batch.result()

    def _accept(self, f: Dict, one: "_Staged", batch: _Batch) -> None:
        """One accepted file: its 768 px copy into the input store if new, its view copy queued for upload."""
        batch.used.add(one.stem)
        if one.detail is not None:           # before the input: a staged input always has its detail copy
            self.inputs.put_bytes(self.inputs.detail_key(one.key), one.detail)
        if one.staged is not None:
            self.inputs.put_bytes(one.key, one.staged)
            batch.n_new += 1
        if one.view is not None:
            if len(batch.pending) >= self.max_queued:     # R2 slower than decoding: wait, keep memory bounded
                batch.pending.pop(0).result()
            # spec-128 R11: named from the album and the staged key, never the file name (the loader finds it)
            name = CopyNames(batch.job_id, {one.stem: INPUTS_PREFIX + one.key}).key(VIEW_DIR, one.stem)
            batch.pending.append(batch.puts.submit(self.views.put, job_key(batch.job_id, name), one.view))
            batch.n_views += 1
        batch.keys.append(one.key)
        batch.originals[one.key] = f["name"]
        batch.sizes[one.key] = one.size

    def _read(self, originals: str, f: Dict) -> _Read:
        """A read worker: GET one original and make its copies from one decode. Its photo id and input key are the
        ones it gets when no earlier file took that name (:meth:`_take` corrects them when one did)."""
        try:
            data = self.uploads.get(f"{originals}/{f['key']}")
        except KeyError:
            return _Read(f, why="not in the upload")
        stem = photo_stem(f["name"])
        key = self.inputs.key_for_bytes(data, stem)
        try:
            need_input = not self.inputs.has(key)
            need_detail = self.detail and not self.inputs.has(self.inputs.detail_key(key))
            size, staged, view, detail = self._copies(data, need_input=need_input, need_detail=need_detail)
        except (TooManyPixels, Image.DecompressionBombError) as e:      # spec-128 R3: said as what it is
            why = e if isinstance(e, TooManyPixels) else TooManyPixels(None, self.max_pixels or _PIL_LIMIT)
            return _Read(f, data, stem, key, why=str(why))
        except Exception as e:           # not a photo PIL can read: skipped by _take, never sinks the job
            return _Read(f, data, stem, key, why=f"not a readable photo ({type(e).__name__})")
        return _Read(f, data, stem, key, size=size, staged=staged, view=view, detail=detail)

    def _copies(self, data: bytes, need_input: bool, need_detail: bool = False) -> Tuple[
            List[int], Optional[bytes], Optional[bytes], Optional[bytes]]:
        """(stored size, the 768 px input or None, the view copy or None, the detail copy or None). With the input
        or the detail copy to make, every size comes from one full decode, as before; with neither, the view copy
        comes from a reduced decode (SIGHTING-172)."""
        with open_photo(data) as img:
            size = [int(img.size[0]), int(img.size[1])]
            pixels = size[0] * size[1]
            if self.max_pixels is not None and pixels > self.max_pixels:
                raise TooManyPixels(pixels, self.max_pixels)
            with self._holding(pixels):
                return self._decoded(img, size, need_input, need_detail)

    def _holding(self, pixels: int):
        """The budget's hold for one decode, or nothing when the stager has no budget."""
        return self.budget.hold(pixels) if self.budget is not None else nullcontext()

    def _decoded(self, img: "Image.Image", size: List[int], need_input: bool, need_detail: bool) -> Tuple[
            List[int], Optional[bytes], Optional[bytes], Optional[bytes]]:
        """:meth:`_copies` once the photo is open and its pixels are held."""
        if need_input or need_detail:
            staged = downsample_image(img, ANALYSIS_EDGE) if need_input else None
            detail = downsample_image(img, DETAIL_EDGE) if need_detail else None
            view = downsample_image(img, self.view_edge, drop_gps=True) if self.views is not None else None
            return size, staged, view, detail
        if self.views is None:
            img.load()               # still check it is a readable photo, as the full decode did
            return size, None, None, None
        full = draft_for(img, self.view_edge)
        return size, None, downsample_image(img, self.view_edge, drop_gps=True, full_size=full), None

    def _take(self, read: _Read, batch: _Batch) -> Optional[_Staged]:
        """Accept a read file in upload order: None (and a ``skipped`` entry) if it is missing, a second copy of a
        photo already in the upload, or not a readable photo; else its final photo id and input key."""
        name = read.f["name"]
        if read.key is None:
            batch.skipped.append((name, read.why))
            return None
        if any(k.split("/", 1)[0] == read.key.split("/", 1)[0] for k in batch.keys):
            batch.skipped.append((name, "the same photo is in the upload twice"))
            return None
        if read.why is not None:
            batch.skipped.append((name, read.why))
            return None
        stem = unused_stem(read.stem, batch.used)
        key, staged, detail = read.key, read.staged, read.detail
        if stem != read.stem:            # an earlier file took the name: the key (its folder hash) has the new one
            key = self.inputs.key_for_bytes(read.data, stem)
            staged, detail = self._renamed_copies(read, key)
        return _Staged(key=key, stem=stem, size=read.size, staged=staged, view=read.view, detail=detail)

    def _renamed_copies(self, read: _Read, key: str) -> Tuple[Optional[bytes], Optional[bytes]]:
        """The input and detail copy for the renamed key, whichever is not staged yet."""
        staged = self._copy_for(read.staged, read, ANALYSIS_EDGE) if not self.inputs.has(key) else None
        need_detail = self.detail and not self.inputs.has(self.inputs.detail_key(key))
        return staged, (self._copy_for(read.detail, read, DETAIL_EDGE) if need_detail else None)

    @staticmethod
    def _copy_for(made: Optional[bytes], read: _Read, edge: int) -> bytes:
        """A copy already made for the file, else made now from its bytes."""
        if made is not None:
            return made
        with open_photo(read.data) as img:
            return downsample_image(img, edge)


_T, _R = TypeVar("_T"), TypeVar("_R")
_END = object()


def _in_order(pool: ThreadPoolExecutor, fn: Callable[[_T], _R], items: Iterable[_T], ahead: int) -> Iterator[_R]:
    """``fn`` of each item run on ``pool``, the results handed out in the items' order, at most ``ahead`` started
    and not yet handed out (each holds an original's bytes: memory bound)."""
    it, running = iter(items), deque()
    for item in it:
        running.append(pool.submit(fn, item))
        if len(running) >= ahead:
            break
    while running:
        done = running.popleft().result()
        nxt = next(it, _END)
        if nxt is not _END:
            running.append(pool.submit(fn, nxt))
        yield done


def _reason_counts(skipped: Sequence[Tuple[str, str]]) -> str:
    """``"not a readable photo (UnidentifiedImageError) x2; not in the upload x1"``: why, how many, no names."""
    return "; ".join(f"{why} x{n}" for why, n in Counter(why for _, why in skipped).most_common())


def launch_upload_job(db, stager: UploadStager, job_id: str, *,
                      start: Callable[[str, List[str], Optional[Dict], Dict, str], str],
                      mark_used: Optional[Callable[[str, List[str]], None]] = None) -> str:
    """The ``stage_upload`` Modal step: stage the job's upload, mark it running and start its GPU run
    (``start(job_id, keys, spec, manifest, pipeline) -> call id``, i.e. ``DetachedModalRemote.start``).
    Any failure ends the job ``failed`` with a plain reason. Returns the run's call id."""
    from sim_bench.control.jobs import LIVE, NO_READABLE_PHOTO, RUNNING, STAGE_UPLOAD, JobRepo
    from sim_bench.control.models import Upload

    repo = JobRepo(db)
    job = repo.get(job_id)
    if job is None or job.status not in LIVE:
        raise ValueError(f"job {job_id!r} is not waiting to be staged ({job.status if job else 'missing'})")
    try:
        with db.read_session() as s:
            upload = s.get(Upload, job_id)
        if upload is None:
            raise ValueError("its upload is missing")
        res = stager.calc(StageInputs(job_id=job_id, files=upload.files, originals_of=upload.originals_of))
        if mark_used is not None:
            mark_used(job_id, res.keys)
        repo.log(job_id, _staged_note(res))
        repo.transition(job_id, RUNNING, f"{len(res.keys)} photos on {job.runner} ({job.pipeline})",
                        n_inputs=len(res.keys))
        repo.set_progress(job_id, {"stage": "waiting for gpu"}, heartbeat=False)
        call_id = start(job_id, res.keys, job.run_spec, res.manifest, job.pipeline)   # the spec fixed at creation
        repo.set_progress(job_id, None, heartbeat=False, call_id=call_id)
        repo.log(job_id, f"started on Modal, call {call_id}")
        return call_id
    except Exception as e:
        logger.exception("job %s: staging the upload failed", job_id)
        if repo.get(job_id).status in LIVE:
            repo.fail(job_id, f"preparing the photos failed: {e}",
                      failed_step=NO_READABLE_PHOTO if isinstance(e, NoReadablePhoto) else STAGE_UPLOAD)
        raise


def _staged_note(res: StageResult) -> str:
    """The job log's line for a staged upload: how many photos, how many new, the first five skipped."""
    skipped = f"; skipped {len(res.skipped)}: " + ", ".join(n for n, _ in res.skipped[:5]) if res.skipped else ""
    return f"staged {len(res.keys)} photos ({res.n_new} new)" + skipped
