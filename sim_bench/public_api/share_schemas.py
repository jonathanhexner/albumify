"""What the share routes take and answer (spec-123). The viewer's answer (``SharedAlbumOut``) is a closed list of
fields: no album id, no owner, no photo file name, no counts of the photos left out, no developer data
(``tests/public_api/test_share_links.py::ut_SharedView`` holds the whitelist)."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Callable, List, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from sim_bench.control.models import Photo
from sim_bench.public_api.limits import load_limits

if TYPE_CHECKING:
    from sim_bench.public_api.shared_view import SharedAlbumView
    from sim_bench.public_api.shares import ShareState

__all__ = ["ShareIn", "ShareOut", "SharedOpenIn", "SharedSaveIn", "SharedPhotoOut", "SharedPersonOut",
           "SharedAlbumOut"]

_LIMITS = load_limits()
_PHOTO_ID = Photo.photo_id.type.length
TOKEN_FIELD = Field(min_length=1, max_length=64)

Signer = Callable[[Optional[str]], Optional[str]]


class ShareIn(BaseModel):
    """``PUT /v1/albums/{id}/share``: the link's settings; makes the link if there is none (a new token)."""
    model_config = ConfigDict(extra="forbid")
    best: int = _LIMITS.best_default
    expires_in_days: Optional[int] = None            # one of share_expiry_days; null = until turned off; left out
                                                     # = keep the link's end (a new link: until turned off)
    people: bool = False
    hidden: List[Annotated[str, StringConstraints(max_length=_PHOTO_ID)]] = Field(default_factory=list,
                                                                                 max_length=_LIMITS.max_photos)


class ShareOut(BaseModel):
    """The album's link as its owner sees it; ``active`` false = none (the other fields are the defaults)."""
    active: bool
    token: Optional[str] = None
    best: int
    people: bool = False
    hidden: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None

    @classmethod
    def of(cls, s: "ShareState") -> "ShareOut":
        return cls(active=s.active, token=s.token, best=s.best, people=s.people, hidden=list(s.hidden),
                   created_at=s.created_at, expires_at=s.expires_at)


class SharedOpenIn(BaseModel):
    """``POST /v1/shared/album``: the token in the body, so it is never in a URL (or a request log)."""
    model_config = ConfigDict(extra="forbid")
    token: str = TOKEN_FIELD


class SharedSaveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = TOKEN_FIELD
    n: int = Field(ge=1, le=_LIMITS.max_photos)      # the photo's place in the link, 1-based


class SharedPhotoOut(BaseModel):
    n: int
    reason: str
    scene: Optional[int] = None
    taken_at: Optional[str] = None
    display_url: Optional[str] = None
    view_url: Optional[str] = None


class SharedPersonOut(BaseModel):
    name: str
    n_photos: int
    crop_url: Optional[str] = None


class SharedAlbumOut(BaseModel):
    name: str
    best: int
    n_shown: int
    expires_at: Optional[datetime] = None            # when the link itself ends; null = until turned off
    links_expire_at: datetime                        # when the photo links below stop working
    photos: List[SharedPhotoOut]
    people: List[SharedPersonOut]

    @classmethod
    def of(cls, view: "SharedAlbumView", sign: Signer, expires_at: Optional[datetime],
           links_expire_at: datetime) -> "SharedAlbumOut":
        photos = [SharedPhotoOut(n=p.n, reason=p.reason, scene=p.scene, taken_at=p.taken_at,
                                 display_url=sign(p.display_key), view_url=sign(p.view_key)) for p in view.photos]
        people = [SharedPersonOut(name=p.name, n_photos=p.n_photos, crop_url=sign(p.crop_key)) for p in view.people]
        return cls(name=view.name, best=view.best, n_shown=len(photos), expires_at=expires_at,
                   links_expire_at=links_expire_at, photos=photos, people=people)
