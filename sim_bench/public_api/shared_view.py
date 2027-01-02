"""What a share link shows (spec-123 R2, R5, R8): built from the owner's own reads, never by filtering a wider answer.

    SharedAlbumReader(repo, read_sessions).calc(target) -> SharedAlbumView, or None (album gone meanwhile)

        name        the album's name, as the owner sees it
        photos      the Best ``target.best`` picks (``PublicAlbumRepo.photos``, the same ranking and reasons as the
                    owner's album), without the photos the owner hid, numbered 1..n in that order; never a photo
                    that was left out
        people      only when the owner turned people on: the people the owner named who are in the shown photos,
                    each with a face picture from a shown photo (a core face first, then the most confident);
                    unnamed groups never, whatever their size

Ids stay inside: a view keeps each photo's id and keys so the routes can sign links and find the photo to save,
and the answer schema (``share_schemas.SharedAlbumOut``) has no field for them. :func:`saved_name` names a saved
photo by its date, never by its file name.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Callable, Dict, List, Optional, Sequence, Set

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from sim_bench.control.models import Face, Person
from sim_bench.public_api.album_repo import PhotoView, PublicAlbumRepo
from sim_bench.public_api.shares import ShareTarget

logger = logging.getLogger(__name__)

__all__ = ["SharedAlbumReader", "SharedAlbumView", "SharedPhotoView", "SharedPersonView", "saved_name"]

_DIGITS = re.compile(r"\D")


@dataclass(frozen=True)
class SharedPhotoView:
    n: int                          # 1-based place in the link
    photo_id: str                   # inside the service only
    reason: str
    scene: Optional[int]
    taken_at: Optional[str]
    display_key: Optional[str]
    view_key: Optional[str]


@dataclass(frozen=True)
class SharedPersonView:
    name: str
    n_photos: int                   # shown photos this person is in
    crop_key: Optional[str]


@dataclass(frozen=True)
class SharedAlbumView:
    name: str
    best: int
    photos: List[SharedPhotoView] = field(default_factory=list)
    people: List[SharedPersonView] = field(default_factory=list)

    def photo(self, n: int) -> Optional[SharedPhotoView]:
        return self.photos[n - 1] if 1 <= n <= len(self.photos) else None


def saved_name(photo: SharedPhotoView) -> str:
    """"20250822_195716.jpg" from the capture time, else "photo_07.jpg": never the photo's file name."""
    digits = _DIGITS.sub("", photo.taken_at or "")
    stem = f"{digits[:8]}_{digits[8:14]}" if len(digits) >= 14 else f"photo_{photo.n:02d}"
    ext = PurePosixPath(photo.view_key or photo.display_key or "").suffix.lower()
    return stem + (ext if ext in (".jpg", ".jpeg", ".png", ".webp") else ".jpg")


def _shown(photos: Sequence[PhotoView], hidden: Set[str]) -> List[SharedPhotoView]:
    """The picks not hidden, numbered 1..n in the owner's order."""
    chosen = [p for p in photos if p.picked and p.photo_id not in hidden]
    return [SharedPhotoView(n=i + 1, photo_id=p.photo_id, reason=p.reason, scene=p.scene, taken_at=p.taken_at,
                            display_key=p.display_key, view_key=p.view_key) for i, p in enumerate(chosen)]


class SharedAlbumReader:
    def __init__(self, repo: PublicAlbumRepo, read_sessions: Callable[[], Session]):
        self.repo = repo
        self._reads = read_sessions

    def calc(self, target: ShareTarget) -> Optional[SharedAlbumView]:
        """The link's album, or None if it went away between resolving the token and reading (deleted meanwhile)."""
        album = self.repo.album(target.owner_id, target.job_id)
        page = self.repo.photos(target.owner_id, target.job_id, target.best) if album is not None else None
        if page is None:
            return None
        photos = _shown(page.photos, set(target.hidden))
        people = self._people(target.job_id, [p.photo_id for p in photos]) if target.people and photos else []
        return SharedAlbumView(name=album.name or "", best=target.best, photos=photos, people=people)

    def _people(self, job_id: str, shown: Sequence[str]) -> List[SharedPersonView]:
        """Named people in the shown photos (one query); each with the best face picture among those photos."""
        q = (select(Person.person_id, Person.label, Face.photo_id, Face.crop_key, Face.is_core, Face.det_score)
             .join(Face, and_(Face.job_id == Person.job_id, Face.person_id == Person.cluster_id))
             .where(Person.job_id == job_id, Person.not_a_person.is_not(True), Person.label != "",
                    Face.photo_id.in_(list(shown))))
        with self._reads() as s:
            rows = s.execute(q).all()
        found: Dict[str, Dict] = {}
        for r in rows:
            p = found.setdefault(r.person_id, {"name": r.label, "photos": set(), "thumb": None})
            p["photos"].add(r.photo_id)
            rank = (not r.is_core, -(r.det_score or 0.0), r.crop_key or "")
            if r.crop_key and (p["thumb"] is None or rank < p["thumb"]):
                p["thumb"] = rank
        people = [SharedPersonView(name=p["name"], n_photos=len(p["photos"]),
                                   crop_key=p["thumb"][2] if p["thumb"] else None) for p in found.values()]
        return sorted(people, key=lambda p: (-p.n_photos, p.name.casefold()))
