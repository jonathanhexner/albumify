"""Load a finished job's files into the control DB (spec-112 TA3.1).

The worker writes files only (album.json + results bundle + displays + face crops); staging writes a public
upload's view copies (``view/``, spec-120 W6a). This is the one
place those files become rows:

    album.json  -> photo status / reason / beat / order / caption, people, theme   (authoritative
                   for everything the album shows)
    bundle.json -> every staged photo (incl. ones the album never saw), time, GPS, all scores,
                   pipeline decisions, every face with its person

Idempotent: a load replaces the job's rows in one transaction, so re-loading the same job leaves the
counts unchanged (AC2). ``user_edits`` are NOT touched -- they are the owner's, not the machine's,
and survive a re-run of the curation.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from sqlalchemy import delete

from sim_bench.album.normalizer import canonical_scene_ids, chrono_key
from sim_bench.album.schema import PICK
from sim_bench.control.db import ControlDB
from sim_bench.control.local_renders import LocalRenders, LocalRendersInputs
from sim_bench.control.models import Face, Job, Person, Photo, Scene
from sim_bench.serving.job_store import JobStore
from sim_bench.storage.copy_names import CopyNames
from sim_bench.storage.object_store import DISPLAY_DIR, FACES_DIR, VIEW_DIR

logger = logging.getLogger(__name__)

__all__ = ["LoadInputs", "LoadResult", "ResultsLoader", "MissingResults"]


class MissingResults(FileNotFoundError):
    pass


@dataclass(frozen=True, slots=True)
class LoadInputs:
    job_id: str


@dataclass(frozen=True, slots=True)
class LoadResult:
    job_id: str
    n_photos: int
    n_in_album: int
    n_picks: int
    n_faces: int
    n_people: int
    n_scenes: int
    warnings: List[str] = field(default_factory=list)


class ResultsLoader:
    """Files of one job (in a JobStore) -> rows (in the control DB)."""

    def __init__(self, db: ControlDB, store: JobStore, renders: Optional[LocalRenders] = None):
        self._db = db
        self._renders = renders or LocalRenders(store)
        self._store = store

    def calc(self, inputs: LoadInputs) -> LoadResult:
        job_id = inputs.job_id
        album, bundle = self._read(job_id)

        # spec-115 W2: display images + face crops are made here from the server's copies, before the rows
        # record which files exist
        self._renders.calc(LocalRendersInputs(job_id=job_id, album=album, bundle=bundle))

        warnings: List[str] = []
        photos = self._photo_rows(job_id, album, bundle, warnings)
        faces = self._face_rows(job_id, bundle)
        people = _people_rows(job_id, album)
        scenes = _scene_rows(job_id, photos)
        self._write(job_id, album, photos, photos + faces + people + scenes)

        for w in warnings:
            logger.warning("job %s: %s", job_id, w)
        res = LoadResult(job_id=job_id, n_photos=len(photos),
                         n_in_album=sum(p.in_album for p in photos),
                         n_picks=sum(p.status == PICK for p in photos), n_faces=len(faces),
                         n_people=len(people), n_scenes=len(scenes), warnings=warnings)
        logger.info("job %s loaded: %d photos (%d in album, %d picks), %d faces, %d people, "
                    "%d scenes", job_id, res.n_photos, res.n_in_album, res.n_picks, res.n_faces,
                    res.n_people, res.n_scenes)
        return res

    def _read(self, job_id: str) -> tuple:
        """(album.json, results/bundle.json); ``MissingResults`` naming whichever is missing."""
        album = self._store.read_album(job_id)
        bundle = self._store.read_results(job_id)
        if album is None or bundle is None:
            missing = [n for n, v in (("album.json", album), ("results/bundle.json", bundle)) if v is None]
            raise MissingResults(f"job {job_id!r}: missing {', '.join(missing)} under "
                                 f"{self._store.paths(job_id).root}")
        return album, bundle

    def _write(self, job_id: str, album: Dict, photos: List[Photo], rows: list) -> None:
        """The job's rows replaced by ``rows`` in one transaction; the job gets the album's theme and time."""
        with self._db.session() as s:
            job = s.get(Job, job_id)
            if job is None:
                raise KeyError(f"job {job_id!r} is not in the control DB; create it first")
            for model in (Photo, Face, Person, Scene):
                s.execute(delete(model).where(model.job_id == job_id))
            s.add_all(rows)
            job.theme = album.get("theme") or {}
            job.album_created_at = album.get("created_at")
            job.n_inputs = len(photos)

    # --- rows -----------------------------------------------------------------

    def _photo_rows(self, job_id: str, album: Dict, bundle: Dict, warnings: List[str]) -> List[Photo]:
        picks = {p["id"]: p for p in album.get("picks", [])}
        dropped = {d["id"]: d for d in album.get("dropped", [])}
        brows = _bundle_rows(bundle, picks, dropped, warnings)
        files = self._store.input_file_keys(job_id)
        names = CopyNames(job_id, files)             # spec-128 R11: copies named without the file name
        src = _PhotoSources(job_id=job_id, picks=picks, dropped=dropped, files=files,
                            displays=self._copies(names, DISPLAY_DIR),   # spec-117 R7: what the store holds
                            views=self._copies(names, VIEW_DIR),         # spec-120 R10: made at staging, same way
                            scene_of=_scene_ids(brows, picks, warnings))
        return [_photo_row(sid, b, src) for sid, b in sorted(brows.items())]

    def _copies(self, names: CopyNames, folder: str) -> Dict[str, str]:
        """photo id -> job-relative key of its copy in the job's ``folder`` (one listing): the ``CopyNames`` name,
        else the older ``<folder>/<photo>.jpg`` of albums made before spec-128."""
        return names.found(folder, self._store.objects.list(f"{names.job_id}/{folder}/"))

    def _face_rows(self, job_id: str, bundle: Dict) -> List[Face]:
        cropped = set(self._store.objects.list(f"{job_id}/{FACES_DIR}/"))
        return [Face(job_id=job_id, face_id=int(f["face_id"]), photo_id=f["photo_id"],
                     person_id=f.get("person_id"), bbox=list(f["bbox"]),
                     det_score=f.get("det_score"), blur_score=f.get("blur_score"),
                     pose=f.get("pose"), is_core=bool(f.get("is_core")),
                     rejection_reason=f.get("rejection_reason"),
                     crop_key=f"{FACES_DIR}/{int(f['face_id'])}.jpg"
                     if f"{job_id}/{FACES_DIR}/{int(f['face_id'])}.jpg" in cropped else None)
                for f in bundle.get("faces", [])]


@dataclass(frozen=True)
class _PhotoSources:
    """What one photo row is built from, besides its bundle row."""
    job_id: str
    picks: Dict[str, Dict]
    dropped: Dict[str, Dict]
    files: Dict[str, str]
    displays: Dict[str, str]
    views: Dict[str, str]
    scene_of: Dict[str, int]


def _bundle_rows(bundle: Dict, picks: Dict, dropped: Dict, warnings: List[str]) -> Dict[str, Dict]:
    """The bundle's photo rows by id; an album photo the bundle does not name is kept, with a warning."""
    brows = {p["photo_id"]: p for p in bundle.get("photos", [])}
    unknown = (set(picks) | set(dropped)) - set(brows)
    if unknown:
        warnings.append(f"{len(unknown)} album photo(s) missing from the bundle: "
                        f"{sorted(unknown)[:5]}")
        for sid in unknown:
            brows[sid] = {"photo_id": sid, "scores": {}, "decisions": []}
    return brows


def _scene_ids(brows: Dict[str, Dict], picks: Dict, warnings: List[str]) -> Dict[str, int]:
    """Canonical scene ids rebuilt from the bundle; a pick whose album scene differs is warned about."""
    taken = {sid: b.get("taken_at") for sid, b in brows.items()}
    raw = {sid: b["scene_label"] for sid, b in brows.items() if b.get("scene_label") is not None}
    scene_of = canonical_scene_ids(raw, chrono_key(taken))
    for sid, pick in picks.items():
        if scene_of.get(sid, -1) != pick.get("scene_cluster", -1):
            warnings.append(f"scene id of pick {sid} differs: album "
                            f"{pick.get('scene_cluster')} vs rebuilt {scene_of.get(sid)}")
    return scene_of


def _album_fields(pick: Optional[Dict], drop: Optional[Dict], rebuilt_scene: Optional[int]) -> Dict:
    """The album's side of a photo row: in the album, status, reasons, order, scene, caption."""
    pick_, drop_ = pick or {}, drop or {}
    return dict(
        in_album=bool(pick or drop),
        status=PICK if pick else (drop["reason"] if drop else None),
        reason_detail=drop_.get("reason_detail", ""),
        beaten_by=list(drop_.get("beaten_by", [])),
        beat=list(pick_.get("beat", [])),
        promotable=bool(drop_.get("promotable", True)),
        pick_order=pick_.get("order"),
        scene_id=pick["scene_cluster"] if pick else rebuilt_scene,
        caption=pick_.get("caption", ""),
    )


def _score_fields(pick: Optional[Dict], b: Dict) -> Dict:
    """The album's numbers win for picks (what the user was shown); the bundle's otherwise."""
    sc = b.get("scores", {})
    score = (pick or {}).get("score", {})
    return dict(
        composite=score.get("composite", sc.get("composite")),
        iqa=score.get("sharpness", sc.get("iqa")),
        ava=score.get("aesthetic", sc.get("ava")),
        sharpness=sc.get("sharpness"),
        occlusion=score.get("occlusion", sc.get("occlusion")),
        tilt=score.get("tilt", sc.get("tilt")),
        tilt_confidence=sc.get("tilt_confidence"),
    )


def _photo_row(sid: str, b: Dict, src: _PhotoSources) -> Photo:
    pick, drop = src.picks.get(sid), src.dropped.get(sid)
    return Photo(
        job_id=src.job_id, photo_id=sid,
        input_key=src.files.get(sid),
        display_key=src.displays.get(sid),
        view_key=src.views.get(sid),
        taken_at=b.get("taken_at"), lat=b.get("lat"), lon=b.get("lon"),
        scene_label=b.get("scene_label"),
        decisions=list(b.get("decisions", [])),
        **_album_fields(pick, drop, src.scene_of.get(sid)),
        **_score_fields(pick, b),
    )


def _people_rows(job_id: str, album: Dict) -> List[Person]:
    return [Person(job_id=job_id, person_id=p["id"], cluster_id=_cluster_id(p["id"]),
                   face_count=int(p.get("face_count", 0)),
                   sample_ids=list(p.get("sample_ids", [])), label=p.get("label", ""),
                   position=i)
            for i, p in enumerate(album.get("people", []))]


def _scene_row(job_id: str, sid: int, members: List[Photo]) -> Scene:
    times = sorted(p.taken_at for p in members if p.taken_at)
    return Scene(job_id=job_id, scene_id=sid, n_photos=len(members),
                 n_picks=sum(p.status == PICK for p in members),
                 start_at=times[0] if times else None,
                 end_at=times[-1] if times else None)


def _scene_rows(job_id: str, photos: List[Photo]) -> List[Scene]:
    by_scene: Dict[int, List[Photo]] = {}
    for p in photos:
        if p.in_album and p.scene_id is not None and p.scene_id >= 0:
            by_scene.setdefault(p.scene_id, []).append(p)
    return [_scene_row(job_id, sid, members) for sid, members in sorted(by_scene.items())]


def _cluster_id(person_id: str) -> Optional[int]:
    tail = person_id.rsplit("_", 1)[-1]
    return int(tail) if tail.lstrip("-").isdigit() else None
