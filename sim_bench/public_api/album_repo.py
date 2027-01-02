"""Every read the public API makes, in one place (spec-120 R4, R10, R11; the first slice of spec-119's repository
layer).

W6a: reads come from the job's own tables (``photos``, ``faces``, ``job_people``, ``run_steps``), which hold the
display and view keys, crop keys, capture time, canonical scene, reasons and per-face people. The owner check is
folded into the data query (``JOIN jobs ... owner_id = :account``), so another user's album is simply not found
(404 at the API), and each read takes at most two queries besides the sign-in account lookup: on Neon each round
trip costs ~0.16 s.

The album's name is ``jobs.name`` (T6.7a: the trip name given at upload, optional); without one the album is named
by its photos' first and last capture dates (``names.dates_name``, e.g. "12-19 Jul 2026"), or by its upload's day
while it has no dated photo. No public read touches the API tables any more.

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
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence, Union

from sqlalchemy import Select, and_, case, func, select
from sqlalchemy.engine import Row
from sqlalchemy.orm import Session, aliased

from sim_bench.album.schema import PICK
from sim_bench.album.tiers import AlbumTiers, TierInputs, TierPick
from sim_bench.control.jobs import FAILED, SUCCEEDED, TERMINAL
from sim_bench.control.models import Face, Job, Person, Photo, RunStep, Upload
from sim_bench.control.run_steps import COMPLETED
from sim_bench.control.run_steps import FAILED as STEP_FAILED_STATUS
from sim_bench.public_api.album_views import (ALL, CHANGED, DONE, SCORES, STATES, AlbumNotReady, AlbumView,
                                             BadBestSize, BadEdit, DeveloperPhoto, DeveloperView, EditConflict,
                                             PersonView, PhotosView, PhotoView, Progress, StepState, StepTiming)
from sim_bench.public_api.limits import Limits, load_limits
from sim_bench.public_api.names import BIDI_CONTROLS, INVISIBLE, dates_name
from sim_bench.public_api.people_edits import PeopleEdits
from sim_bench.public_api.wording import Wording, load_wording

logger = logging.getLogger(__name__)

__all__ = ["AlbumView", "Progress", "StepState", "PhotoView", "PhotosView", "PersonView", "DeveloperView",
           "DeveloperPhoto", "StepTiming", "PublicAlbumRepo", "AlbumNotReady", "BadBestSize", "BadEdit",
           "EditConflict", "ALL", "CHANGED", "STATES", "DONE", "SCORES", "BIDI_CONTROLS", "INVISIBLE"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- the repository ---------------------------------------------------------------------------------------------

def _utc(t: datetime) -> datetime:
    return t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)     # SQLite gives naive UTC times back


def _moment(scene_id: Optional[int]) -> Optional[int]:
    return scene_id if scene_id is not None and scene_id >= 0 else None


class PublicAlbumRepo(PeopleEdits):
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
        originals_gone = case((own.originals_of.is_(None), own.originals_deleted_at),
                              else_=first.originals_deleted_at)          # swept by RetentionSweeper (R14)
        taken = (Photo.job_id == Job.id, Photo.taken_at.is_not(None))
        first_taken = select(func.min(Photo.taken_at)).where(*taken).correlate(Job).scalar_subquery()
        last_taken = select(func.max(Photo.taken_at)).where(*taken).correlate(Job).scalar_subquery()
        return (select(Job.id.label("job_id"), Job.name.label("name"), first_taken.label("first_taken"),
                       last_taken.label("last_taken"), Job.status.label("status"),
                       Job.created_at.label("created_at"), Job.n_inputs.label("n_inputs"), n_picks.label("n_picks"),
                       Job.error.label("error"), Job.failed_step.label("failed_step"),
                       Job.pipeline.label("style"), Job.rerun_of.label("rerun_of"),
                       originals_done.label("originals_done"), originals_gone.label("originals_gone"),
                       Job.deleted_at.label("deleted_at"))
                .outerjoin(own, own.id == Job.id)
                .outerjoin(first, first.id == own.originals_of)
                .where(Job.owner_id == account_id,
                       Job.deleted_at.is_not(None) if deleted else Job.deleted_at.is_(None)))

    def _album(self, row: Row, progress: Optional[Progress] = None) -> AlbumView:
        failed = row.status == FAILED
        if failed and row.error:
            logger.debug("album %s failed at %s: %s", row.job_id, row.failed_step, row.error)   # raw text: logs only
        name = row.name or dates_name(row.first_taken, row.last_taken, row.created_at, self.wording.months)
        return AlbumView(job_id=row.job_id, name=name, status=row.status, created_at=row.created_at,
                         n_photos=row.n_inputs or 0, n_picks=int(row.n_picks or 0),
                         error=self.wording.error(row.failed_step) if failed else None, progress=progress,
                         style=row.style, rerun_of=row.rerun_of, **self._rerun_fields(row),
                         **self._deleted_fields(row))

    def _rerun_fields(self, row: Row) -> Dict[str, Any]:
        """``rerun_until`` and ``rerun_styles`` (never the album's own style); none for a deleted album."""
        until = None if row.deleted_at is not None else self._rerun_until(row)
        styles = [st for st in self.limits.rerun_styles if st != row.style] if until else []
        return {"rerun_until": until, "rerun_styles": styles}

    def _deleted_fields(self, row: Row) -> Dict[str, Any]:
        """``deleted_at`` and ``restore_until`` (W6c); both None for an album not deleted."""
        if row.deleted_at is None:
            return {"deleted_at": None, "restore_until": None}
        deleted = _utc(row.deleted_at)
        return {"deleted_at": deleted, "restore_until": deleted + timedelta(days=self.limits.restore_days)}

    def _rerun_until(self, row: Row) -> Optional[datetime]:
        """Until when the album can be re-run (``UploadService.rerun``'s window): finished, made from an upload, the
        originals' upload completed at most ``rerun_days`` ago. Whether every original is still stored is checked
        only by the re-run itself (it lists the store: 410 if not)."""
        done = row.originals_done
        if row.status != SUCCEEDED or done is None or row.originals_gone is not None:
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

    def save_key(self, account_id: str, job_id: str, photo_id: str) -> Optional[str]:
        """The key "Save photo" downloads (spec-122 R8): the photo's 2048 px view copy (made without location at
        staging), else its display copy. None if the album is not the account's, failed, or has no such photo;
        ``AlbumNotReady`` while it is being made. One query."""
        with self._reads() as s:
            rows = s.execute(self._with_status(account_id, job_id, Photo.view_key, Photo.display_key)
                             .outerjoin(Photo, and_(Photo.job_id == Job.id, Photo.photo_id == photo_id))).all()
        if not self._ready(rows):
            return None
        return rows[0].view_key or rows[0].display_key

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
        picks = _tier_picks(rows)
        tiers = self._tiers.calc(TierInputs(picks, top=None if best == ALL else best))
        moment_size = _moment_sizes(rows)
        place = _places(tiers.ranked, by_id)
        chosen = tiers.ranked if best == ALL else tiers.best
        out = [self._photo_view(by_id[p.photo_id], i + 1, moment_size, place) for i, p in enumerate(chosen)]
        if best == ALL:
            out += [self._photo_view(r, None, moment_size, place) for r in _not_picked(rows)]
        return PhotosView(best=best, n_photos=len(rows), n_picks=len(picks), n_scenes=_n_scenes(out),
                          n_scenes_total=len(moment_size), short=tiers.short, photos=out)

    def _photo_view(self, r: Row, rank: Optional[int], moment_size: Counter, place: Dict[str, int]) -> PhotoView:
        """One photo with its true reason: a pick's from the near-duplicates it beat and its place in its moment."""
        picked = r.photo_status == PICK
        m = _moment(r.scene_id)
        reason = (self.wording.pick(len(r.beat or []), moment_size.get(m, 0) if m is not None else 0,
                                    place[r.photo_id])
                  if picked else self.wording.left(r.photo_status))
        return PhotoView(photo_id=r.photo_id, rank=rank, picked=picked, reason=reason, scene=m,
                         taken_at=r.taken_at, display_key=r.display_key, view_key=r.view_key)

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
        people = _group_people(rows)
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
        photos = [_developer_photo(r) for r in sorted((r for r in rows if r.photo_id is not None),
                                                      key=lambda r: r.photo_id)]
        return DeveloperView(photos=photos, steps=[self._step_timing(t) for t in steps])

    def _step_timing(self, t: RunStep) -> StepTiming:
        return StepTiming(position=t.position, step=t.step, status=t.status, started_at=t.started_at,
                          ended_at=t.ended_at, duration_ms=t.duration_ms,
                          error=self.wording.step_failed if t.status == STEP_FAILED_STATUS else None)


def _tier_picks(rows: Sequence[Row]) -> List[TierPick]:
    return [TierPick(photo_id=r.photo_id, score=r.composite, scene=r.scene_id if r.scene_id is not None else -1,
                     taken_at=r.taken_at) for r in rows if r.photo_status == PICK]


def _moment_sizes(rows: Sequence[Row]) -> Counter:
    """Moment -> how many of the album's photos are in it."""
    return Counter(_moment(r.scene_id) for r in rows if r.in_album and _moment(r.scene_id) is not None)


def _n_scenes(photos: Sequence[PhotoView]) -> int:
    return len({p.scene for p in photos if p.scene is not None})


def _places(ranked, by_id: Dict[str, Row]) -> Dict[str, int]:
    """Place of each pick in its moment, in rank order (1 for a pick in no moment)."""
    place: Dict[str, int] = {}
    seen: Counter = Counter()
    for p in ranked:
        m = _moment(by_id[p.photo_id].scene_id)
        if m is not None:
            seen[m] += 1
        place[p.photo_id] = seen[m] if m is not None else 1
    return place


def _not_picked(rows: Sequence[Row]) -> List[Row]:
    """The photos not picked, best score first (no score last), then by id."""
    return sorted((r for r in rows if r.photo_status != PICK),
                  key=lambda r: (r.composite is None, -(r.composite or 0.0), r.photo_id))


def _thumb_rank(r: Row) -> tuple:
    return (not r.is_core, -(r.det_score or 0.0), r.crop_key)   # core first, then the most confident


def _group_people(rows: Sequence[Row]) -> Dict[str, Dict[str, Any]]:
    """Person id -> name, face count, position, photos and the best thumbnail's rank, from people x faces rows."""
    people: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if r.person_id is None:
            continue
        p = people.setdefault(r.person_id, {"name": r.label or None, "face_count": int(r.face_count or 0),
                                            "position": r.position, "photos": set(), "thumb": None})
        if r.photo_id is not None:
            p["photos"].add(r.photo_id)
        if r.crop_key and (p["thumb"] is None or _thumb_rank(r) < p["thumb"]):
            p["thumb"] = _thumb_rank(r)
    return people


def _developer_photo(r: Row) -> DeveloperPhoto:
    return DeveloperPhoto(photo_id=r.photo_id, status=r.photo_status, in_album=bool(r.in_album),
                          scene=_moment(r.scene_id), scores={name: r._mapping[f"score_{name}"] for name, _ in SCORES},
                          decisions=list(r.decisions or []), reason_detail=r.reason_detail or "",
                          beaten_by=list(r.beaten_by or []))
