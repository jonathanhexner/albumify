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
    rename_person / merge_people / mark_not_a_person
                        W6b people edits (R12): the job's rows change at once and a ``user_edits`` row records the
                        edit, in one transaction; a "not a person" group is left out of every read (R11)

A deleted album (W6c, ``jobs.deleted_at``) is left out of every read and edit, as if it were someone else's (404);
``list(deleted=True)`` lists the ones that can still be restored.

``photos``, ``people`` and ``developer`` raise ``AlbumNotReady`` (409) while the album is still being made; a failed
album answers with empty lists. The people edits follow the same rule: 409 while the album is being made; a failed
album has no people, so an edit finds none (404). Keys are returned, not links: the API signs them (``app.py``).

Reasons come from one rule, :meth:`Wording.pick` / :meth:`Wording.left`, built from the photo's own facts (how
many near-duplicates it beat, its place in its moment); the words themselves live in ``configs/wording/en.yaml``
(``wording.py``), never here. Nothing names faces, light or expressions, because nothing measures them. A failure
is told in fixed words too (:meth:`Wording.error`): the stored error text can hold storage URLs and machine paths,
so it stays in the database and the logs, never in an answer.
"""
from __future__ import annotations

import logging
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence, Union

from sqlalchemy import Select, and_, case, func, select, update
from sqlalchemy.engine import Row
from sqlalchemy.orm import Session, aliased
from sqlalchemy.orm.exc import StaleDataError

from sim_bench.album.schema import PICK
from sim_bench.album.tiers import AlbumTiers, TierInputs, TierPick
from sim_bench.api.database.models import Album, PipelineRun
from sim_bench.control.album_builder import MERGE, NOT_A_PERSON, RENAME
from sim_bench.control.jobs import FAILED, LOADING, QUEUED, RUNNING, STAGING, SUCCEEDED, TERMINAL
from sim_bench.control.models import Face, Job, Person, Photo, RunStep, Upload, UserEdit
from sim_bench.control.run_steps import COMPLETED
from sim_bench.control.run_steps import FAILED as STEP_FAILED_STATUS
from sim_bench.public_api.limits import Limits, load_limits
from sim_bench.public_api.wording import Wording, load_wording

logger = logging.getLogger(__name__)

__all__ = ["AlbumView", "Progress", "StepState", "PhotoView", "PhotosView", "PersonView", "DeveloperView",
           "DeveloperPhoto", "StepTiming", "PublicAlbumRepo", "AlbumNotReady", "BadBestSize", "BadEdit",
           "EditConflict", "ALL", "CHANGED", "STATES", "DONE", "SCORES", "BIDI_CONTROLS", "INVISIBLE"]

ALL = "all"
DONE = "done"
CHANGED = "changed"          # EditConflict.status: another edit changed the same people first

# characters a name may not keep: they turn the text's direction (a name shown reversed); controls (Cc) go too
BIDI_CONTROLS = frozenset("\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
# a name of only these Unicode categories shows blank (zero-width spaces and joiners are Cf); they may stay in a
# name with visible letters (an emoji sequence uses the zero-width joiner)
INVISIBLE = frozenset({"Cc", "Cf", "Zs", "Zl", "Zp"})

# jobs.status -> the state the website shows (every job status has one: tests/public_api/test_album_reads.py)
STATES = {QUEUED: QUEUED, STAGING: STAGING, RUNNING: RUNNING, LOADING: LOADING, SUCCEEDED: DONE, FAILED: FAILED}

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


class BadEdit(ValueError):
    """A people edit that cannot be made as asked (-> 422); the message comes from the wording file."""


class EditConflict(Exception):
    """A people edit the album cannot take now (-> 409): it failed after loading (``status`` ``failed``), or a group
    was merged away by another edit meanwhile (``changed``). The message comes from the wording file."""

    def __init__(self, message: str, status: str):
        super().__init__(message)
        self.status = status


def _now() -> datetime:
    return datetime.now(timezone.utc)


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
    error: Optional[str]        # why it failed, in fixed public words (Wording.error); None unless failed
    progress: Optional[Progress] = None      # one album only, not the list
    style: Optional[str] = None              # the pipeline it was made with (``jobs.pipeline``), W6b
    rerun_of: Optional[str] = None           # the album it re-runs (W6b); None = made from its own upload
    rerun_until: Optional[datetime] = None   # a re-run is offered until then (originals' upload + rerun_days);
                                             # None = it cannot be re-run (not finished, too late, no upload)
    rerun_styles: List[str] = field(default_factory=list)   # the styles it can be re-run in (never its own)
    deleted_at: Optional[datetime] = None    # W6c: deleted (listed only with ``deleted=True``); None = not deleted
    restore_until: Optional[datetime] = None  # a deleted album can be restored until then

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
    error: Optional[str]        # Wording.step_failed for a failed step; the stored error text is never shown


@dataclass(frozen=True, slots=True)
class DeveloperView:
    photos: List[DeveloperPhoto]
    steps: List[StepTiming]


# --- the repository ---------------------------------------------------------------------------------------------

def _utc(t: datetime) -> datetime:
    return t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)     # SQLite gives naive UTC times back


def _moment(scene_id: Optional[int]) -> Optional[int]:
    return scene_id if scene_id is not None and scene_id >= 0 else None


class PublicAlbumRepo:
    """``sessions`` opens a session that may write; ``read_sessions`` one for reads only (autocommit on Postgres:
    no BEGIN/COMMIT round trips). Both default to the same factory. ``limits``: Best sizes, the default size, the
    per-moment cap and the small-group size (``configs/public.yaml``). ``wording``: every text a user sees
    (``configs/wording/en.yaml``). ``clock``: the time written on each ``user_edits`` row."""

    def __init__(self, sessions: Callable[[], Session], read_sessions: Optional[Callable[[], Session]] = None,
                 limits: Optional[Limits] = None, wording: Optional[Wording] = None,
                 clock: Callable[[], datetime] = _now):
        self._sessions = sessions
        self._clock = clock
        self._reads = read_sessions or sessions
        self.limits = limits or load_limits()
        self.wording = wording or load_wording()
        self._tiers = AlbumTiers(max_per_scene=self.limits.max_per_moment)

    # --- albums -------------------------------------------------------------------------------------------------

    @staticmethod
    def _album_query(account_id: str, deleted: bool = False) -> Select:
        """The account's albums; ``deleted``: the deleted ones instead (W6c), else those are left out."""
        n_picks = (select(func.count()).select_from(Photo)
                   .where(Photo.job_id == Job.id, Photo.status == PICK).correlate(Job).scalar_subquery())
        own, first = aliased(Upload), aliased(Upload)     # the job's upload; the one whose originals it reads
        originals_done = case((own.originals_of.is_(None), own.completed_at), else_=first.completed_at)
        return (select(Job.id.label("job_id"), Album.name.label("name"), Job.status.label("status"),
                       Job.created_at.label("created_at"), Job.n_inputs.label("n_inputs"), n_picks.label("n_picks"),
                       Job.error.label("error"), Job.failed_step.label("failed_step"),
                       Job.pipeline.label("style"), Job.rerun_of.label("rerun_of"),
                       originals_done.label("originals_done"), Job.deleted_at.label("deleted_at"))
                .outerjoin(PipelineRun, PipelineRun.id == Job.id)
                .outerjoin(Album, Album.id == PipelineRun.album_id)
                .outerjoin(own, own.id == Job.id)
                .outerjoin(first, first.id == own.originals_of)
                .where(Job.owner_id == account_id,
                       Job.deleted_at.is_not(None) if deleted else Job.deleted_at.is_(None)))

    def _album(self, row: Row, progress: Optional[Progress] = None) -> AlbumView:
        failed = row.status == FAILED
        if failed and row.error:
            logger.debug("album %s failed at %s: %s", row.job_id, row.failed_step, row.error)   # raw text: logs only
        until = None if row.deleted_at is not None else self._rerun_until(row)
        deleted = _utc(row.deleted_at) if row.deleted_at is not None else None
        return AlbumView(job_id=row.job_id, name=row.name, status=row.status, created_at=row.created_at,
                         n_photos=row.n_inputs or 0, n_picks=int(row.n_picks or 0),
                         error=self.wording.error(row.failed_step) if failed else None, progress=progress,
                         style=row.style, rerun_of=row.rerun_of, rerun_until=until,
                         rerun_styles=[st for st in self.limits.rerun_styles if st != row.style] if until else [],
                         deleted_at=deleted,
                         restore_until=deleted + timedelta(days=self.limits.restore_days) if deleted else None)

    def _rerun_until(self, row: Row) -> Optional[datetime]:
        """Until when the album can be re-run (``UploadService.rerun``'s window): finished, made from an upload, the
        originals' upload completed at most ``rerun_days`` ago. Whether every original is still stored is checked
        only by the re-run itself (it lists the store: 410 if not)."""
        done = row.originals_done
        if row.status != SUCCEEDED or done is None:
            return None
        until = _utc(done) + timedelta(days=self.limits.rerun_days)
        return until if self._clock() <= until else None

    def list(self, account_id: str, deleted: bool = False) -> List[AlbumView]:
        """The account's albums, newest first. ``deleted``: instead the deleted ones that can still be restored (the
        website's "recently deleted", spec-122 T0.3), each with ``deleted_at`` and ``restore_until``. One query."""
        q = self._album_query(account_id, deleted).order_by(Job.created_at.desc())
        if deleted:
            q = q.where(Job.deleted_at >= self._clock() - timedelta(days=self.limits.restore_days))
        with self._reads() as s:
            rows = s.execute(q).all()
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
        return (select(*columns).join(Job, and_(Job.id == RunStep.job_id, Job.owner_id == account_id,
                                                Job.deleted_at.is_(None)))
                .where(RunStep.job_id == job_id).order_by(RunStep.position))

    @staticmethod
    def _with_status(account_id: str, job_id: str, *columns: Any) -> Select:
        """``jobs.status`` (as ``job_status``) plus the job's rows of ``columns``' table in one query; no row = not
        the account's album, or deleted (W6c)."""
        return (select(Job.status.label("job_status"), *columns).select_from(Job)
                .where(Job.id == job_id, Job.owner_id == account_id, Job.deleted_at.is_(None)))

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
            reason = (self.wording.pick(len(r.beat or []), moment_size.get(m, 0) if m is not None else 0,
                                        place[r.photo_id])
                      if picked else self.wording.left(r.photo_status))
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
        """The album's people, most faces first, each with a face-crop thumbnail; groups marked "not a person" are
        left out (R11). None if the album is not the account's. One query (``job_people`` + ``faces``)."""
        cols = (Person.person_id, Person.label, Person.face_count, Person.position, Face.photo_id, Face.crop_key,
                Face.is_core, Face.det_score)
        with self._reads() as s:
            rows = s.execute(self._with_status(account_id, job_id, *cols)
                             .outerjoin(Person, and_(Person.job_id == Job.id, Person.not_a_person.is_not(True)))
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
                       error=self.wording.step_failed if t.status == STEP_FAILED_STATUS else None) for t in steps])

    # --- edits (W6b, R12) ----------------------------------------------------------------------------------------
    # Every edit: one session, the people rows locked (``FOR UPDATE`` on Postgres; SQLite has no row locks and runs
    # one writer at a time), the change and its ``user_edits`` row committed together. Another edit that changed
    # the same rows first is a 409 (``EditConflict``), never a 500.

    def _editable(self, s: Session, account_id: str, job_id: str,
                  person_ids: Sequence[str]) -> Optional[Dict[str, Person]]:
        """The people among ``person_ids`` of the account's finished album, by id, locked for this transaction;
        groups marked "not a person" included (each edit decides). None if the album is not the account's.
        ``AlbumNotReady`` (409) while it is being made; ``EditConflict`` (409) if it failed. One query when any of
        the people is found, two when none is."""
        rows = s.execute(select(Job.status.label("job_status"), Person)
                         .join(Job, and_(Job.id == Person.job_id, Job.owner_id == account_id,
                                         Job.deleted_at.is_(None)))
                         .where(Person.job_id == job_id, Person.person_id.in_(list(person_ids)))
                         .with_for_update(of=Person)).all()
        status = rows[0].job_status if rows else s.scalar(
            select(Job.status).where(Job.id == job_id, Job.owner_id == account_id, Job.deleted_at.is_(None)))
        if status is None:
            return None
        if status not in TERMINAL:
            raise AlbumNotReady(status)
        if status != SUCCEEDED:            # failed after loading: its rows may exist, but the album shows nobody
            raise EditConflict(self.wording.people["album_failed"], FAILED)
        return {r.Person.person_id: r.Person for r in rows}

    def _shown(self, s: Session, job_id: str, found: Dict[str, Person], wanted: Sequence[str]) -> bool:
        """True if every one of ``wanted`` is found and shown. A group merged away meanwhile (a ``merge`` edit lists
        it among its ``others``) is ``EditConflict`` (409: the page is out of date); one that never was, or one
        marked "not a person", is False (404). The merge log is read only on this failing path."""
        missing = [pid for pid in wanted if pid not in found]
        if not missing:
            return not any(found[pid].not_a_person for pid in wanted)
        merged = {o for pay in s.scalars(select(UserEdit.payload).where(UserEdit.job_id == job_id,
                                                                         UserEdit.kind == MERGE))
                  for o in (pay or {}).get("others", [])}
        if merged & set(missing):
            raise EditConflict(self.wording.people["changed_meanwhile"], CHANGED)
        return False

    def _commit(self, s: Session) -> None:
        """Commit; rows another edit changed or removed since they were read (no row lock on SQLite) -> 409."""
        try:
            s.commit()
        except StaleDataError:
            s.rollback()
            raise EditConflict(self.wording.people["changed_meanwhile"], CHANGED) from None

    def _log(self, s: Session, job_id: str, kind: str, payload: Dict[str, Any]) -> None:
        """The edit's ``user_edits`` row, in the caller's transaction: committed with the change or not at all."""
        s.add(UserEdit(job_id=job_id, ts=self._clock(), kind=kind, payload=payload))

    def clean_name(self, name: str) -> str:
        """``name`` with spaces tidied and control and direction-override characters removed (they would show a
        name blank or reversed). ``BadEdit`` if nothing visible is left or it is longer than ``max_name``."""
        name = "".join(ch for ch in " ".join(name.split())
                       if ch not in BIDI_CONTROLS and unicodedata.category(ch) != "Cc")
        name = " ".join(name.split())
        visible = any(unicodedata.category(ch) not in INVISIBLE for ch in name)
        if not visible or len(name) > self.limits.max_name:
            raise BadEdit(self.wording.people["bad_name"])
        return name

    def rename_person(self, account_id: str, job_id: str, person_id: str, name: str) -> Optional[str]:
        """Rename one person of the account's album (``job_people.label``, what :meth:`people` reads) and log it;
        returns the cleaned name, None if the album or person is not the account's (or marked "not a person").
        ``BadEdit`` for a name :meth:`clean_name` refuses. The same name again changes and logs nothing. Three
        queries: find, change, log."""
        name = self.clean_name(name)
        with self._sessions() as s:
            found = self._editable(s, account_id, job_id, [person_id])
            if found is None or not self._shown(s, job_id, found, [person_id]):
                return None
            person = found[person_id]
            if person.label == name:
                return name
            previous = person.label
            person.label = name
            self._log(s, job_id, RENAME, {"person_id": person_id, "label": name, "previous": previous})
            self._commit(s)
        return name

    def merge_people(self, account_id: str, job_id: str, into: str, others: Sequence[str]) -> Optional[str]:
        """Merge ``others`` into ``into``: their faces move to ``into`` (``faces.person_id``), its face count is
        counted again from the faces rows, its samples become the union (its own first), it keeps its name or takes
        the first named other's, and the others are deleted. Logged with what each person was (``before``) and the
        faces each other gave (``moved_faces``: person id -> face ids), so a later undo can split them again.
        Returns ``into``; None if the album or any of the people is not the account's (then nothing changes).
        ``BadEdit``: no others, more than ``max_merge``, ``into`` among them, or ``into`` has no face group."""
        others = list(dict.fromkeys(others))              # each once, order kept
        if not others:
            raise BadEdit(self.wording.people["merge_none"])
        if len(others) > self.limits.max_merge:
            raise BadEdit(self.wording.people["merge_too_many"])
        if into in others:
            raise BadEdit(self.wording.people["merge_self"])
        with self._sessions() as s:
            found = self._editable(s, account_id, job_id, [into, *others])
            if found is None or not self._shown(s, job_id, found, [into, *others]):
                return None
            keep, gone = found[into], [found[o] for o in others]
            if keep.cluster_id is None:
                raise BadEdit(self.wording.people["cannot_merge"])
            before = {p.person_id: _state(p) for p in (keep, *gone)}
            moved = self._move_faces(s, job_id, keep, gone)
            keep.sample_ids = list(dict.fromkeys([*(keep.sample_ids or []),
                                                  *(i for p in gone for i in (p.sample_ids or []))]))
            if not keep.label:
                keep.label = next((p.label for p in gone if p.label), "")
            for p in gone:
                s.delete(p)
            self._log(s, job_id, MERGE, {"into": into, "others": others, "moved_faces": moved, "before": before})
            self._commit(s)
        logger.info("album %s: merged %d people into %s (%d faces moved)", job_id, len(others), into,
                    sum(map(len, moved.values())))
        return into

    @staticmethod
    def _move_faces(s: Session, job_id: str, keep: Person, gone: Sequence[Person]) -> Dict[str, List[int]]:
        """Point the faces of ``gone`` at ``keep``'s group and set ``keep.face_count`` from the faces rows (not by
        adding stored counts). Returns person id -> the face ids it gave. One select, one update."""
        by_cluster = {p.cluster_id: p.person_id for p in gone if p.cluster_id is not None}
        rows = s.execute(select(Face.face_id, Face.person_id).where(
            Face.job_id == job_id, Face.person_id.in_([keep.cluster_id, *by_cluster]))).all()
        moved: Dict[str, List[int]] = {p.person_id: [] for p in gone}
        for face_id, cluster in sorted(rows):
            if cluster in by_cluster:
                moved[by_cluster[cluster]].append(face_id)
        if by_cluster:
            s.execute(update(Face).where(Face.job_id == job_id, Face.person_id.in_(list(by_cluster)))
                      .values(person_id=keep.cluster_id).execution_options(synchronize_session=False))
        keep.face_count = len(rows)
        return moved

    def mark_not_a_person(self, account_id: str, job_id: str, person_id: str) -> Optional[str]:
        """Mark one group "not a person" (``job_people.not_a_person``): every read leaves it out from now on (R11);
        its rows stay, so a later undo can bring it back. Returns ``person_id``, also when it is marked already
        (then nothing changes or is logged again); None if the album or person is not the account's."""
        with self._sessions() as s:
            found = self._editable(s, account_id, job_id, [person_id])
            if found is None:
                return None
            if person_id in found and found[person_id].not_a_person:
                return person_id
            if not self._shown(s, job_id, found, [person_id]):
                return None
            found[person_id].not_a_person = True
            self._log(s, job_id, NOT_A_PERSON, {"person_id": person_id})
            self._commit(s)
        return person_id


def _state(p: Person) -> Dict[str, Any]:
    """What a person was before a merge, as logged (for a later undo)."""
    return {"cluster_id": p.cluster_id, "face_count": p.face_count, "sample_ids": list(p.sample_ids or []),
            "label": p.label, "position": p.position}
