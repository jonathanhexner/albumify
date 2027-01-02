"""Make a job's display images and face crops from the server's own copies (spec-115 W2, R10).

The worker returns results only (``album.json``, ``run.json``, ``results/``); pictures never come back. The server
already holds every photo at 768 px (the input store), and the results bundle carries each face's box, so it
cuts what the app shows itself:

    display/<name>.jpg    (``CopyNames``: no file name in it, spec-128 R11) every staged photo (spec-120 W6a, owner D4), re-encoded from the staged input without the
                          location (GPS block); Orientation and capture time kept (browsers apply the orientation)
    faces/<face_id>.jpg   the face box plus a margin, cut from the photo read upright

Boxes come from the detector, which reads photos EXIF-transposed (``image_cache``), so crops are cut from the
transposed image too (T2.1 gate, 2026-10-23: right face on 20 of 20, rotated photos included). Existing files
are kept, so an older job's worker-made displays and crops are left as they are.

spec-117 R7: the files go to the job store's object store under ``<job_id>/display/`` and ``<job_id>/faces/``:
the job folder on this PC (unchanged), or the R2 bucket. On the L4 the worker makes them itself (W4).
"""
from __future__ import annotations

import io
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Sequence

from PIL import Image, ImageOps

from sim_bench.serving.job_store import JobStore
from sim_bench.serving.staging import ANALYSIS_EDGE, downsample_image
from sim_bench.storage.copy_names import CopyNames
from sim_bench.storage.object_store import DISPLAY_DIR, FACES_DIR, UPLOAD_WORKERS, job_key

logger = logging.getLogger(__name__)

__all__ = ["LocalRenders", "LocalRendersInputs", "LocalRendersResult"]


@dataclass(frozen=True, slots=True)
class LocalRendersInputs:
    job_id: str
    album: Dict
    bundle: Dict


@dataclass(slots=True)
class LocalRendersResult:
    n_displays: int = 0
    n_crops: int = 0
    n_kept: int = 0                       # files already there (older jobs), left untouched
    missing_photos: List[str] = field(default_factory=list)
    unreadable_photos: List[str] = field(default_factory=list)
    bad_boxes: List[int] = field(default_factory=list)          # face ids whose box could not be cut


def _upright(raw: Image.Image, name: str) -> Image.Image:
    """The photo turned as its EXIF says, like the detector reads it; as stored if the EXIF cannot be read (the
    detector could not turn it either), so a damaged EXIF never costs the face crops."""
    try:
        return ImageOps.exif_transpose(raw).convert("RGB")
    except Exception as e:
        logger.warning("EXIF of %s unreadable (%s): face crops cut from the photo as stored", name, e)
        return raw.convert("RGB")


def _faces_by_photo(bundle: Dict) -> Dict[str, List[Dict]]:
    """Photo id -> its faces that have a box."""
    by_photo: Dict[str, List[Dict]] = {}
    for face in bundle.get("faces", []):
        if face.get("bbox"):
            by_photo.setdefault(face["photo_id"], []).append(face)
    return by_photo


@dataclass
class _Run:
    """One ``calc``: the job, what the store holds already, the result so far and the uploads in flight."""
    inputs: LocalRendersInputs
    job_id: str
    present: set
    res: LocalRendersResult
    uploads: ThreadPoolExecutor
    pending: list
    names: CopyNames

    def face_key(self, face: Dict) -> str:
        return job_key(self.job_id, f"{FACES_DIR}/{int(face['face_id'])}.jpg")

    def put(self, put, key: str, data: bytes) -> None:
        self.pending.append(self.uploads.submit(put, key, data))


class LocalRenders:
    """Config in ``__init__``; one job per :meth:`calc`."""

    def __init__(self, store: JobStore, *, margin: float = 0.25, crop_size: int = 224, quality: int = 85):
        self._store, self.margin, self.crop_size, self.quality = store, margin, crop_size, quality

    def calc(self, inputs: LocalRendersInputs) -> LocalRendersResult:
        job_id = self._store.paths(inputs.job_id).job_id          # validates the id
        objects = self._store.objects
        sources = {p.stem: p for p in self._store.input_images(job_id)}
        res = LocalRendersResult()
        # one listing each
        present = set(objects.list(f"{job_id}/{DISPLAY_DIR}/")) | set(objects.list(f"{job_id}/{FACES_DIR}/"))
        with ThreadPoolExecutor(max_workers=UPLOAD_WORKERS, thread_name_prefix="upload") as uploads:
            run = _Run(inputs=inputs, job_id=job_id, present=present, res=res, uploads=uploads, pending=[],
                       names=CopyNames(job_id, self._store.input_file_keys(job_id)))
            self._render_all(run, sources)
            for done in run.pending:
                done.result()            # the first failed upload fails the load, as before
        if res.missing_photos:
            logger.warning("job %s: %d photo(s) named in the results are not staged: %s", inputs.job_id,
                           len(res.missing_photos), sorted(set(res.missing_photos))[:5])
        logger.info("job %s: rendered %d displays, %d face crops on this server (%d kept)", inputs.job_id,
                    res.n_displays, res.n_crops, res.n_kept)
        return res

    def _render_all(self, run: "_Run", sources: Dict[str, Path]) -> None:
        """Make every missing display and crop here, one decode per photo; ``run.uploads`` sends them to the
        store."""
        run.res.missing_photos.extend(p["id"] for p in run.inputs.album.get("picks", []) if p["id"] not in sources)
        by_photo = _faces_by_photo(run.inputs.bundle)
        run.res.missing_photos.extend(pid for pid in by_photo if pid not in sources)
        for photo_id, src in sorted(sources.items()):
            self._render_photo(run, photo_id, src, by_photo.get(photo_id, []))

    def _render_photo(self, run: "_Run", photo_id: str, src: Path, faces: List[Dict]) -> None:
        """One photo's display (if missing) and its missing face crops, from one decode."""
        display_key = job_key(run.job_id, run.names.key(DISPLAY_DIR, photo_id))     # spec-128 R11
        older = job_key(run.job_id, f"{DISPLAY_DIR}/{src.name}")                    # made before the change
        need_display = display_key not in run.present and older not in run.present
        if not need_display:
            run.res.n_kept += 1
        todo = [f for f in faces if run.face_key(f) not in run.present]
        run.res.n_kept += len(faces) - len(todo)
        if not need_display and not todo:
            return
        decoded = self._decode(run, src, need_display, bool(todo))
        if decoded is None:
            return
        display, upright = decoded
        if display is not None:
            run.put(self._store.objects.put, display_key, display)
            run.res.n_displays += 1
        for f in todo:
            self._crop_face(run, upright, f)

    @staticmethod
    def _decode(run: "_Run", src: Path, need_display: bool, need_upright: bool):
        """(display bytes or None, upright image or None) from one decode; None (reported) if unreadable."""
        try:
            with Image.open(src) as raw:
                display = downsample_image(raw, ANALYSIS_EDGE, drop_gps=True) if need_display else None
                upright = _upright(raw, src.name) if need_upright else None
        except Exception as e:   # one unreadable photo must not sink the job's load; it is reported
            run.res.unreadable_photos.append(src.stem)          # the photo id (sources are keyed by stem)
            logger.warning("job %s: cannot read %s for its display and face crops: %s", run.inputs.job_id,
                           src.name, e)
            return None
        return display, upright

    def _crop_face(self, run: "_Run", upright: Image.Image, f: Dict) -> None:
        try:
            data = self.crop_bytes(upright, f["bbox"])
            run.put(self._store.objects.put, run.face_key(f), data)
            run.res.n_crops += 1
        except (ValueError, OSError) as e:      # one bad box must not sink the load (review M6)
            run.res.bad_boxes.append(int(f["face_id"]))
            logger.warning("job %s: face %s box %s not rendered: %s", run.inputs.job_id, f["face_id"],
                           f["bbox"], e)

    def crop_bytes(self, upright: Image.Image, box: Sequence[float]) -> bytes:
        """The face crop as JPEG bytes; ``box`` is ``[x1, y1, x2, y2]`` in the upright image's pixels."""
        x1, y1, x2, y2 = (float(v) for v in box)
        mx, my = (x2 - x1) * self.margin, (y2 - y1) * self.margin
        left, top = max(0, round(x1 - mx)), max(0, round(y1 - my))
        right, bottom = min(upright.width, round(x2 + mx)), min(upright.height, round(y2 + my))
        if right <= left or bottom <= top:
            raise ValueError("box is empty or outside the photo")
        crop = upright.crop((left, top, right, bottom))
        crop.thumbnail((self.crop_size, self.crop_size))
        buf = io.BytesIO()
        crop.save(buf, "JPEG", quality=self.quality)
        return buf.getvalue()
