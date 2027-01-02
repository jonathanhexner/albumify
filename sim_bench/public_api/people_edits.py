"""The people edits of the public API (spec-120 W6b, R12): rename, merge, "not a person". A mixin of
``PublicAlbumRepo`` (split from ``album_repo.py``, spec-120 gate v2): it uses the repository's ``_sessions``,
``_clock``, ``limits`` and ``wording``.

The job's rows change at once and a ``user_edits`` row records the edit, in one transaction; a "not a person" group
is left out of every read (R11).
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import and_, select, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from sim_bench.control.album_builder import MERGE, NOT_A_PERSON, RENAME
from sim_bench.control.jobs import FAILED, SUCCEEDED, TERMINAL
from sim_bench.control.models import Face, Job, Person, UserEdit
from sim_bench.public_api.album_views import CHANGED, AlbumNotReady, BadEdit, EditConflict
from sim_bench.public_api.names import clean_text

logger = logging.getLogger("sim_bench.public_api.album_repo")   # the edits log as the repository always did

__all__ = ["PeopleEdits"]


class PeopleEdits:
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
        name = clean_text(name)
        if not name or len(name) > self.limits.max_name:
            raise BadEdit(self.wording.people["bad_name"], "bad_name")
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
        others = self._check_merge(into, others)
        with self._sessions() as s:
            found = self._editable(s, account_id, job_id, [into, *others])
            if found is None or not self._shown(s, job_id, found, [into, *others]):
                return None
            keep, gone = found[into], [found[o] for o in others]
            if keep.cluster_id is None:
                raise BadEdit(self.wording.people["cannot_merge"], "cannot_merge")
            before = {p.person_id: _state(p) for p in (keep, *gone)}
            moved = self._move_faces(s, job_id, keep, gone)
            _take_over(keep, gone)
            for p in gone:
                s.delete(p)
            self._log(s, job_id, MERGE, {"into": into, "others": others, "moved_faces": moved, "before": before})
            self._commit(s)
        logger.info("album %s: merged %d people into %s (%d faces moved)", job_id, len(others), into,
                    sum(map(len, moved.values())))
        return into

    def _check_merge(self, into: str, others: Sequence[str]) -> List[str]:
        """``others`` each once, order kept; ``BadEdit`` for none, more than ``max_merge``, or ``into`` among them."""
        others = list(dict.fromkeys(others))
        if not others:
            raise BadEdit(self.wording.people["merge_none"], "merge_none")
        if len(others) > self.limits.max_merge:
            raise BadEdit(self.wording.people["merge_too_many"], "merge_too_many")
        if into in others:
            raise BadEdit(self.wording.people["merge_self"], "merge_self")
        return others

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


def _take_over(keep: Person, gone: Sequence[Person]) -> None:
    """``keep``'s samples become the union (its own first); it keeps its name or takes the first named other's."""
    keep.sample_ids = list(dict.fromkeys([*(keep.sample_ids or []), *(i for p in gone for i in (p.sample_ids or []))]))
    if not keep.label:
        keep.label = next((p.label for p in gone if p.label), "")
