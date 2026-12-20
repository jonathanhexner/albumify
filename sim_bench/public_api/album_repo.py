"""Every read the public API makes, in one place (spec-120 R4, R10, R11; the first slice of spec-119's repository
layer).

W6a: reads come from the job's own tables (``photos``, ``faces``, ``job_people``, ``run_steps``), which hold the
display and view keys, crop keys, capture time, canonical scene, reasons and per-face people. The owner check is
folded into the data query (``JOIN jobs ... owner_id = :account``), so another user's album is simply not found
(404 at the API), and each read takes at most two queries besides the sign-in account lookup: on Neon each round
trip costs ~0.16 s.

**One known exception:** the album's name still comes from the API tables (``pipeline_runs`` -> ``albums.name``,
outer-joined in :meth:`PublicAlbumRepo._album_query`), because ``RunRecords.create`` writes it there and nowhere
else. Moving the name onto ``jobs`` belongs with the trip-name decision (a W6b follow-up in spec-120 tasks.md).

    list / album        the account's albums; one album with its live progress (``jobs.status`` + ``run_steps``)
    photos(best)        Best N (``AlbumTiers``, up to ``max_per_moment`` per moment) or every photo, one true
                        reason each
    people              people with a face-crop thumbnail; small groups flagged, never hidden
    developer           scores, decisions and step timings

``photos``, ``people`` and ``developer`` raise ``AlbumNotReady`` (409) while the album is still being made; a failed
album answers with empty lists. Keys are returned, not links: the API signs them (``app.py``).

Reasons come from one rule, :func:`pick_reason` / :func:`left_out_reason`, built from the photo's own facts (how
many near-duplicates it beat, its place in its moment). No other wording exists; nothing here names faces, light or
expressions, because nothing measures them. A failure is told in fixed words too (:func:`public_error`): the stored
error text can hold storage URLs and machine paths, so it stays in the database and the logs, never in an answer.
"""
from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Sequence, Union

from sqlalchemy import Select, and_, func, select
from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from sim_bench.album.schema import NEAR_DUP, NOT_SELECTED, PICK, SET_ASIDE
from sim_bench.album.tiers import AlbumTiers, TierInputs, TierPick
from sim_bench.api.database.models import Album, PipelineRun
from sim_bench.control.jobs import (FAILED, LOADING, NO_READABLE_PHOTO, QUEUED, RUNNING, STAGE_UPLOAD, STAGING,
                                    SUCCEEDED, TERMINAL)
from sim_bench.control.models import Face, Job, Person, Photo, RunStep
from sim_bench.control.run_steps import COMPLETED
from sim_bench.control.run_steps import FAILED as STEP_FAILED_STATUS
from sim_bench.public_api.limits import Limits, load_limits

logger = logging.getLogger(__name__)

__all__ = ["AlbumView", "Progress", "StepState", "PhotoView", "PhotosView", "PersonView", "DeveloperView",
           "DeveloperPhoto", "StepTiming", "PublicAlbumRepo", "AlbumNotReady", "BadBestSize", "pick_reason",
           "left_out_reason", "public_error", "reasons_used", "ALL", "MAX_NAME", "STATES", "DONE", "SCORES",
           "STEP_FAILED"]

ALL = "all"
MAX_NAME = 80
DONE = "done"

# jobs.status -> the state the website shows (every job status has one: tests/public_api/test_album_reads.py)
STATES = {QUEUED: QUEUED, STAGING: STAGING, RUNNING: RUNNING, LOADING: LOADING, SUCCEEDED: DONE, FAILED: FAILED}

# left-out reasons: one fixed text per status (None = removed before the album was chosen, SIGHTING-128)
LEFT_OUT = {NEAR_DUP: "A better one was kept",
            NOT_SELECTED: "Not in the top picks for this moment",
            SET_ASIDE: "Set aside: looks like a screenshot, document or download",
            None: "Left out before choosing"}
LEFT_OUT_OTHER = "Left out"
ONLY = "Only photo of this moment"
ORDINAL = {1: "Best of this moment", 2: "2nd best of this moment"}
ONE_OF_THE_BEST = "One of the best of this moment"

# failures in fixed words, by the step that failed (jobs.failed_step); the stored error text is never shown
PUBLIC_ERRORS = {STAGE_UPLOAD: "We could not prepare your photos. Please upload them again.",
                 NO_READABLE_PHOTO: "None of the uploaded files is a photo we can read."}
PUBLIC_ERROR_OTHER = "Something went wrong while making your album. Please try again."
STEP_FAILED = "This step failed"

# developer scores: (answer name, column), in this order
SCORES = (("composite", Photo.composite), ("iqa", Photo.iqa), ("ava", Photo.ava), ("sharpness", Photo.sharpness),
          ("occlusion", Photo.occlusion), ("tilt", Photo.tilt), ("tilt_confidence", Photo.tilt_confidence))


class AlbumNotReady(Exception):
    """Photos, people or developer data asked for while the album is still being made (-> 409)."""

    def __init__(self, status: str):
        super().__init__(f"the album is still being made ({STATES.get(status, status)})")
        self.status = status


class BadBestSize(ValueError):
    """``best`` is not one of the offered sizes nor ``"all"`` (-> 422)."""


# --- views ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class StepState:
    step: str
    status: str                 # pending | running | completed | failed


@dataclass(frozen=True, slots=True)
class Progress:
    state: str                  # queued | staging | running | loading | done | failed
    steps: List[StepState]      # in run order
    done: int
    total: int
    fraction: float


@dataclass(frozen=True, slots=True)
class AlbumView:
    job_id: str
    name: Optional[str]
    status: str                 # the job's status: queued, staging, running, loading, succeeded, failed
    created_at: datetime
    n_photos: int
    n_picks: int
    error: Optional[str]        # why it failed, in fixed public words (public_error); None unless failed
    progress: Optional[Progress] = None      # one album only, not the list

    @property
    def state(self) -> str:
        return STATES.get(self.status, self.status)


@dataclass(frozen=True, slots=True)
class PhotoView:
    photo_id: str
    rank: Optional[int]         # 1-based position in this answer; None for a photo not picked
    picked: bool
    reason: str
    scene: Optional[int]        # moment number, 0 = the trip's first; None = in no moment
    taken_at: Optional[str]
    display_key: Optional[str]  # job-relative (display/<photo>.jpg); the API signs it
    view_key: Optional[str]     # view/<photo>.jpg; None when the album has no view copies


@dataclass(frozen=True, slots=True)
class PhotosView:
    best: Union[int, str]       # the N asked for, or "all"
    n_photos: int               # every photo of the album
    n_picks: int
    n_scenes: int               # moments in this answer
    n_scenes_total: int         # moments of the album (distinct scene >= 0 over in-album photos)
    short: bool                 # fewer picks than N: every pick is shown
    photos: List[PhotoView] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class PersonView:
    person_id: str
    name: Optional[str]
    face_count: int
    image_count: int            # distinct photos with this person's faces
    small: bool                 # fewer faces than ``small_group_faces``: listed under "Smaller groups"
    crop_key: Optional[str]     # thumbnail: a core face first, then the most confident detection


@dataclass(frozen=True, slots=True)
class DeveloperPhoto:
    photo_id: str
    status: Optional[str]
    in_album: bool
    scene: Optional[int]
    scores: Dict[str, Optional[float]]
    decisions: List[Dict[str, Any]]
    reason_detail: str
    beaten_by: List[str]


@dataclass(frozen=True, slots=True)
class StepTiming:
    position: int
    step: str
    status: str
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    duration_ms: Optional[int]
    error: Optional[str]        # STEP_FAILED for a failed step; the stored error text is never shown


@dataclass(frozen=True, slots=True)
class DeveloperView:
    photos: List[DeveloperPhoto]
    steps: List[StepTiming]


# --- the one reason rule ----------------------------------------------------------------------------------------

def _moment(scene_id: Optional[int]) -> Optional[int]:
    return scene_id if scene_id is not None and scene_id >= 0 else None


def pick_reason(n_beaten: int, moment_size: int, place_in_moment: int) -> str:
    """Why a pick is in: it beat ``n_beaten`` near-duplicates; its moment has ``moment_size`` in-album photos (0 =
    in no moment); it is the ``place_in_moment``-th pick of its moment in rank order (1-based)."""
    if n_beaten > 0:
        return f"Best of {n_beaten + 1} nearly the same"
    if moment_size <= 1:
        return ONLY
    return ORDINAL.get(place_in_moment, ONE_OF_THE_BEST)


def left_out_reason(status: Optional[str]) -> str:
    """Why a photo is not in the picks: one fixed text per status."""
    return LEFT_OUT.get(status, LEFT_OUT_OTHER)


def public_error(failed_step: Optional[str]) -> str:
    """A failed album's reason in fixed words, from its ``jobs.failed_step`` code alone."""
    return PUBLIC_ERRORS.get(failed_step or "", PUBLIC_ERROR_OTHER)


def reasons_used() -> Sequence[str]:
    """Every fixed reason text (the near-duplicate one has a number in it), for tests and the website's copy."""
    return [ONLY, *ORDINAL.values(), ONE_OF_THE_BEST, *LEFT_OUT.values(), LEFT_OUT_OTHER]


# --- the repository ---------------------------------------------------------------------------------------------

class PublicAlbumRepo:
    """``sessions`` opens a session that may write; ``read_sessions`` one for reads only (autocommit on Postgres:
    no BEGIN/COMMIT round trips). Both default to the same factory. ``limits``: Best sizes, the default size, the
    per-moment cap and the small-group size (``configs/public.yaml``)."""

    def __init__(self, sessions: Callable[[], Session], read_sessions: Optional[Callable[[], Session]] = None,
                 limits: Optional[Limits] = None):
        self._sessions = sessions
        self._reads = read_sessions or sessions
        self.limits = limits or load_limits()
        self._tiers = AlbumTiers(max_per_scene=self.limits.max_per_moment)

    # --- albums -------------------------------------------------------------------------------------------------

    @staticmethod
    def _album_query(account_id: str) -> Select:
        n_picks = (select(func.count()).select_from(Photo)
                   .where(Photo.job_id == Job.id, Photo.status == PICK).correlate(Job).scalar_subquery())
        return (select(Job.id.label("job_id"), Album.name.label("name"), Job.status.label("status"),
                       Job.created_at.label("created_at"), Job.n_inputs.label("n_inputs"), n_picks.label("n_picks"),
                       Job.error.label("error"), Job.failed_step.label("failed_step"))
                .outerjoin(PipelineRun, PipelineRun.id == Job.id)
                .outerjoin(Album, Album.id == PipelineRun.album_id)
                .where(Job.owner_id == account_id))

    @staticmethod
    def _album(row: Row, progress: Optional[Progress] = None) -> AlbumView:
        failed = row.status == FAILED
        if failed and row.error:
            logger.debug("album %s failed at %s: %s", row.job_id, row.failed_step, row.error)   # raw text: logs only
        return AlbumView(job_id=row.job_id, name=row.name, status=row.status, created_at=row.created_at,
                         n_photos=row.n_inputs or 0, n_picks=int(row.n_picks or 0),
                         error=public_error(row.failed_step) if failed else None, progress=progress)

    def list(self, account_id: str) -> List[AlbumView]:
        """The account's albums, newest first. One query."""
        with self._reads() as s:
            rows = s.execute(self._album_query(account_id).order_by(Job.created_at.desc())).all()
        return [self._album(r) for r in rows]

    def album(self, account_id: str, job_id: str) -> Optional[AlbumView]:
        """One album of the account with its progress, or None (also when it is someone else's). Two queries."""
        with self._reads() as s:
            row = s.execute(self._album_query(account_id).where(Job.id == job_id)).first()
            if row is None:
                return None
            steps = s.execute(self._steps_query(account_id, job_id, RunStep.step, RunStep.status)).all()
        states = [StepState(step=r.step, status=r.status) for r in steps]
        done = sum(st.status == COMPLETED for st in states)
        state = STATES.get(row.status, row.status)
        fraction = 1.0 if state == DONE else (round(done / len(states), 4) if states else 0.0)
        return self._album(row, Progress(state=state, steps=states, done=done, total=len(states), fraction=fraction))

    @staticmethod
    def _steps_query(account_id: str, job_id: str, *columns: Any) -> Select:
        return (select(*columns).join(Job, and_(Job.id == RunStep.job_id, Job.owner_id == account_id))
                .where(RunStep.job_id == job_id).order_by(RunStep.position))

    @staticmethod
    def _with_status(account_id: str, job_id: str, *columns: Any) -> Select:
        """``jobs.status`` (as ``job_status``) plus the job's rows of ``columns``' table in one query; no row = not
        the account's album."""
        return (select(Job.status.label("job_status"), *columns).select_from(Job)
                .where(Job.id == job_id, Job.owner_id == account_id))

    @staticmethod
    def _ready(rows: Sequence[Row]) -> Optional[bool]:
        """None = not the account's album; False = failed (answer empty); True = succeeded. 409 while being made."""
        if not rows:
            return None
        status = rows[0].job_status
        if status not in TERMINAL:
            raise AlbumNotReady(status)
        return status == SUCCEEDED

    # --- photos -------------------------------------------------------------------------------------------------

    def photos(self, account_id: str, job_id: str, best: Union[int, str, None] = None) -> Optional[PhotosView]:
        """Best ``best`` (one of ``best_sizes``; None = ``best_default``) or ``"all"`` (picks in rank order, then the
        rest by score). None if the album is not the account's; ``BadBestSize`` for another size. One query."""
        best = self._check_best(best)
        cols = (Photo.photo_id, Photo.status.label("photo_status"), Photo.in_album, Photo.composite, Photo.scene_id,
                Photo.taken_at, Photo.beat, Photo.display_key, Photo.view_key)
        with self._reads() as s:
            rows = s.execute(self._with_status(account_id, job_id, *cols)
                             .outerjoin(Photo, Photo.job_id == Job.id)).all()
        ready = self._ready(rows)
        if ready is None:
            return None
        rows = [r for r in rows if r.photo_id is not None]     # the outer join's empty row of a job with no photos
        if not ready or not rows:
            return PhotosView(best=best, n_photos=0, n_picks=0, n_scenes=0, n_scenes_total=0, short=False)
        return self._photos(best, rows)

    def _check_best(self, best: Union[int, str, None]) -> Union[int, str]:
        if best is None:
            return self.limits.best_default
        if best == ALL:
            return ALL
        try:
            n = int(best)
        except (TypeError, ValueError):
            n = None
        if n is None or n not in self.limits.best_sizes or isinstance(best, bool):
            raise BadBestSize(f"best must be one of {', '.join(map(str, self.limits.best_sizes))} or {ALL!r}")
        return n

    def _photos(self, best: Union[int, str], rows: Sequence[Row]) -> PhotosView:
        by_id = {r.photo_id: r for r in rows}
        picks = [TierPick(photo_id=r.photo_id, score=r.composite, scene=r.scene_id if r.scene_id is not None else -1,
                          taken_at=r.taken_at)
                 for r in rows if r.photo_status == PICK]
        tiers = self._tiers.calc(TierInputs(picks, top=None if best == ALL else best))
        moment_size = Counter(_moment(r.scene_id) for r in rows if r.in_album and _moment(r.scene_id) is not None)
        place: Dict[str, int] = {}
        seen: Counter = Counter()
        for p in tiers.ranked:                                    # place of each pick in its moment, rank order
            m = _moment(by_id[p.photo_id].scene_id)
            if m is not None:
                seen[m] += 1
            place[p.photo_id] = seen[m] if m is not None else 1

        def view(r: Row, rank: Optional[int]) -> PhotoView:
            picked = r.photo_status == PICK
            m = _moment(r.scene_id)
            reason = (pick_reason(len(r.beat or []), moment_size.get(m, 0) if m is not None else 0, place[r.photo_id])
                      if picked else left_out_reason(r.photo_status))
            return PhotoView(photo_id=r.photo_id, rank=rank, picked=picked, reason=reason, scene=m,
                             taken_at=r.taken_at, display_key=r.display_key, view_key=r.view_key)

        chosen = tiers.ranked if best == ALL else tiers.best
        out = [view(by_id[p.photo_id], i + 1) for i, p in enumerate(chosen)]
        if best == ALL:
            rest = sorted((r for r in rows if r.photo_status != PICK),
                          key=lambda r: (r.composite is None, -(r.composite or 0.0), r.photo_id))
            out += [view(r, None) for r in rest]
        return PhotosView(best=best, n_photos=len(rows), n_picks=len(picks),
                          n_scenes=len({p.scene for p in out if p.scene is not None}),
                          n_scenes_total=len(moment_size), short=tiers.short, photos=out)

    # --- people -------------------------------------------------------------------------------------------------

    def people(self, account_id: str, job_id: str) -> Optional[List[PersonView]]:
        """The album's people, most faces first, each with a face-crop thumbnail. None if the album is not the
        account's. One query (``job_people`` + ``faces``)."""
        cols = (Person.person_id, Person.label, Person.face_count, Person.position, Face.photo_id, Face.crop_key,
                Face.is_core, Face.det_score)
        with self._reads() as s:
            rows = s.execute(self._with_status(account_id, job_id, *cols)
                             .outerjoin(Person, Person.job_id == Job.id)
                             .outerjoin(Face, and_(Face.job_id == Job.id, Face.person_id == Person.cluster_id))
                             ).all()
        ready = self._ready(rows)
        if ready is None:
            return None
        if not ready:
            return []
        people: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            if r.person_id is None:
                continue
            p = people.setdefault(r.person_id, {"name": r.label or None, "face_count": int(r.face_count or 0),
                                                "position": r.position, "photos": set(), "thumb": None})
            if r.photo_id is not None:
                p["photos"].add(r.photo_id)
            if r.crop_key:
                rank = (not r.is_core, -(r.det_score or 0.0), r.crop_key)   # core first, then the most confident
                if p["thumb"] is None or rank < p["thumb"]:
                    p["thumb"] = rank
        small = self.limits.small_group_faces
        ordered = sorted(people.items(), key=lambda kv: (-kv[1]["face_count"], kv[1]["position"], kv[0]))
        return [PersonView(person_id=pid, name=p["name"], face_count=p["face_count"], image_count=len(p["photos"]),
                           small=p["face_count"] < small, crop_key=p["thumb"][2] if p["thumb"] else None)
                for pid, p in ordered]

    # --- developer ----------------------------------------------------------------------------------------------

    def developer(self, account_id: str, job_id: str) -> Optional[DeveloperView]:
        """Scores, per-photo decisions and step timings (roadmap 13: any owner may switch it on). None if the
        album is not the account's. Two queries."""
        scores = [col.label(f"score_{name}") for name, col in SCORES]
        cols = (Photo.photo_id, Photo.status.label("photo_status"), Photo.in_album, Photo.scene_id, *scores,
                Photo.decisions, Photo.reason_detail, Photo.beaten_by)
        with self._reads() as s:
            rows = s.execute(self._with_status(account_id, job_id, *cols)
                             .outerjoin(Photo, Photo.job_id == Job.id)).all()
            ready = self._ready(rows)
            if not ready:
                return None if ready is None else DeveloperView(photos=[], steps=[])
            steps = s.scalars(self._steps_query(account_id, job_id, RunStep)).all()
        photos = [DeveloperPhoto(photo_id=r.photo_id, status=r.photo_status, in_album=bool(r.in_album),
                                 scene=_moment(r.scene_id),
                                 scores={name: r._mapping[f"score_{name}"] for name, _ in SCORES},
                                 decisions=list(r.decisions or []), reason_detail=r.reason_detail or "",
                                 beaten_by=list(r.beaten_by or []))
                  for r in sorted((r for r in rows if r.photo_id is not None), key=lambda r: r.photo_id)]
        return DeveloperView(photos=photos, steps=[
            StepTiming(position=t.position, step=t.step, status=t.status, started_at=t.started_at,
                       ended_at=t.ended_at, duration_ms=t.duration_ms,
                       error=STEP_FAILED if t.status == STEP_FAILED_STATUS else None) for t in steps])

    # --- edits --------------------------------------------------------------------------------------------------

    def rename_person(self, account_id: str, job_id: str, person_id: str, name: str) -> Optional[str]:
        """Rename one person of the account's album (``job_people.label``, what :meth:`people` reads); returns the
        cleaned name, None if the album or person is not the account's. ``ValueError`` for an empty or over-long
        name. Two queries. (W6b adds the route and the ``user_edits`` log.)"""
        name = " ".join(name.split())
        if not name or len(name) > MAX_NAME:
            raise ValueError(f"a name has 1 to {MAX_NAME} characters")
        with self._sessions() as s:
            person = s.scalars(select(Person).join(Job, and_(Job.id == Person.job_id, Job.owner_id == account_id))
                               .where(Person.person_id == person_id, Person.job_id == job_id)).first()
            if person is None:
                return None
            person.label = name
            s.commit()
            return name
