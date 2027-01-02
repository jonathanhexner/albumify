"""An album's one share link (spec-123 R1, R3, R4): made, changed and turned off by the album's owner; resolved
from its token for anyone who has it, without an account.

    get(account_id, job_id)            the album's link (``ShareState``, ``token`` None = no link); None = not the
                                       account's album (or deleted): 404
    put(account, job_id, settings)     make the link (a new token) or change its size, expiry, people and hidden
                                       photos (the token stays); only a finished album (409 while being made or
                                       failed), only an account not deleted (409)
    revoke(account_id, job_id)         turn it off: the row goes, so the token is dead at once; True even when there
                                       was none; None = not the account's album
    resolve(token)                     the album a token opens (``ShareTarget``), or None when the link is off,
                                       expired, unknown or malformed, or its album or account is deleted or the
                                       album is not finished: every such case looks the same to a viewer (404)

A token is 192 random bits (``secrets.token_urlsafe(24)``, 32 characters). It is stored as is, because the owner may
copy the link again (as in Google Photos); logs name a link only by :func:`token_tag` (8 hex of its SHA-256).
Deleting an album or an account removes its links (``AlbumDeleter``), so restoring one never revives a link; a
purge removes the row with the job (``ON DELETE CASCADE``).
"""
from __future__ import annotations

import hashlib
import logging
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional, Sequence, Tuple

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import FAILED, SUCCEEDED
from sim_bench.control.models import Account, Job, Photo, ShareLink
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.limits import Limits, load_limits

logger = logging.getLogger(__name__)

__all__ = ["ShareLinks", "ShareSettings", "ShareState", "ShareTarget", "ShareRefused", "token_tag", "new_token",
           "TOKEN_BYTES", "NOT_READY", "ALBUM_FAILED", "BAD_SETTINGS"]

TOKEN_BYTES = 24                                     # 192 bits -> 32 URL-safe characters
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{32}$")
NOT_READY, ALBUM_FAILED, BAD_SETTINGS = "not_ready", "album_failed", "bad_request"   # error codes (errors.CODES)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(t: Optional[datetime]) -> Optional[datetime]:
    return t if t is None or t.tzinfo is not None else t.replace(tzinfo=timezone.utc)   # SQLite: naive UTC


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def token_tag(token: str) -> str:
    """How logs name a link: the first 8 hex digits of the token's SHA-256 (never the token)."""
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()[:8]


class ShareRefused(Exception):
    """A link that cannot be made or changed now; ``code`` is the answer's machine code, ``status`` its HTTP status
    (409 the album is being made or failed, 422 a size or expiry not offered)."""

    def __init__(self, message: str, code: str, status: int):
        super().__init__(message)
        self.code, self.status = code, status


@dataclass(frozen=True)
class ShareSettings:
    best: int
    expires_in_days: Optional[int] = None            # one of Limits.share_expiry_days; None = until turned off
    people: bool = False
    hidden: Tuple[str, ...] = ()                     # photo ids of the album left out of the link
    keep_expiry: bool = False                        # change the rest, keep the link's end as it is


@dataclass(frozen=True)
class ShareState:
    token: Optional[str]                             # None = the album has no link
    best: int
    people: bool = False
    hidden: List[str] = field(default_factory=list)
    created_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None

    @property
    def active(self) -> bool:
        return self.token is not None


@dataclass(frozen=True)
class ShareTarget:
    """What a token opens: never sent to a viewer as such (no ids leave the service, ``shared_view.py``)."""
    job_id: str
    owner_id: str
    best: int
    hidden: Tuple[str, ...]
    people: bool
    expires_at: Optional[datetime]
    tag: str


class ShareLinks:
    def __init__(self, db: ControlDB, limits: Optional[Limits] = None, *, clock: Callable[[], datetime] = _now):
        self.db, self._clock = db, clock
        self.limits = limits or load_limits()

    # --- the owner --------------------------------------------------------------------------------------------

    @staticmethod
    def _own_job(account_id: str):
        return select(Job.id, Job.status).where(Job.owner_id == account_id, Job.deleted_at.is_(None))

    def get(self, account_id: str, job_id: str) -> Optional[ShareState]:
        """The album's link, or ``token`` None when there is none; None if the album is not the account's. One query."""
        with self.db.read_session() as s:
            row = s.execute(select(Job.id, ShareLink).outerjoin(ShareLink, ShareLink.job_id == Job.id)
                            .where(Job.id == job_id, Job.owner_id == account_id, Job.deleted_at.is_(None))).first()
        if row is None:
            return None
        return self._state(row[1]) if row[1] is not None else ShareState(token=None, best=self.limits.best_default)

    @staticmethod
    def _state(link: ShareLink) -> ShareState:
        return ShareState(token=link.token, best=link.best, people=bool(link.people), hidden=list(link.hidden or []),
                          created_at=_utc(link.created_at), expires_at=_utc(link.expires_at))

    def _check(self, settings: ShareSettings) -> None:
        if settings.best not in self.limits.best_sizes or isinstance(settings.best, bool):
            raise ShareRefused(f"best must be one of {list(self.limits.best_sizes)}", BAD_SETTINGS, 422)
        days = settings.expires_in_days
        if days is not None and days not in self.limits.share_expiry_days:
            raise ShareRefused(f"expires_in_days must be one of {list(self.limits.share_expiry_days)} or null",
                               BAD_SETTINGS, 422)

    def put(self, account: Account, job_id: str, settings: ShareSettings) -> Optional[ShareState]:
        """Make or change the album's link; None if the album is not the account's. ``ShareRefused`` when the album
        is not finished or a setting is not offered; ``AccountDeleted`` for a deleted account. Two first PUTs at once
        (spec-128 R10, spec-123 F2): the one that loses the insert changes the winner's link instead of failing."""
        AccountRepo.require_active(account)
        self._check(settings)
        try:
            written = self._write(account.id, job_id, settings)
        except IntegrityError:               # the other request made the link first: change that one
            logger.info("share link for album %s made by a request at the same moment; changing it", job_id)
            written = self._write(account.id, job_id, settings)
        if written is None:
            return None
        state, made = written
        logger.info("share link %s for album %s (link %s, Best %d, %d hidden, people %s, expires %s)",
                    "made" if made else "changed", job_id, token_tag(state.token), state.best, len(state.hidden),
                    state.people, state.expires_at.date().isoformat() if state.expires_at else "never")
        return state

    def _write(self, account_id: str, job_id: str, settings: ShareSettings) -> Optional[Tuple[ShareState, bool]]:
        """One transaction: (the link as written, made now?); None if the album is not the account's."""
        now = self._clock()
        with self.db.session() as s:
            job = s.execute(self._own_job(account_id).where(Job.id == job_id)).first()
            if job is None:
                return None
            self._require_finished(job.status)
            hidden = self._known_photos(s, job_id, settings.hidden)
            link = s.get(ShareLink, job_id)
            made = link is None
            if made:
                link = ShareLink(job_id=job_id, token=new_token(), created_at=now)
                s.add(link)
            link.best, link.people, link.hidden = settings.best, settings.people, hidden
            if made or not settings.keep_expiry:
                days = settings.expires_in_days
                link.expires_at = now + timedelta(days=days) if days else None
            s.flush()
            return self._state(link), made

    @staticmethod
    def _require_finished(status: str) -> None:
        if status == FAILED:
            raise ShareRefused("the album failed, so there is nothing to share", ALBUM_FAILED, 409)
        if status != SUCCEEDED:
            raise ShareRefused("the album is still being made", NOT_READY, 409)

    def _known_photos(self, s, job_id: str, hidden: Sequence[str]) -> List[str]:
        """The hidden ids that are photos of the album, each once, in the order given (at most ``max_photos``)."""
        wanted = list(dict.fromkeys(h for h in hidden if isinstance(h, str)))[: self.limits.max_photos]
        if not wanted:
            return []
        known = set(s.scalars(select(Photo.photo_id).where(Photo.job_id == job_id, Photo.photo_id.in_(wanted))))
        return [h for h in wanted if h in known]

    def revoke(self, account_id: str, job_id: str) -> Optional[bool]:
        """Turn the album's link off (its row deleted: the token is dead at once). True whether or not there was one;
        None if the album is not the account's."""
        with self.db.session() as s:
            if s.execute(self._own_job(account_id).where(Job.id == job_id)).first() is None:
                return None
            token = s.scalar(select(ShareLink.token).where(ShareLink.job_id == job_id))
            s.execute(delete(ShareLink).where(ShareLink.job_id == job_id))
        if token is not None:
            logger.info("share link turned off for album %s (link %s)", job_id, token_tag(token))
        return True

    # --- anyone with the link -----------------------------------------------------------------------------------

    @staticmethod
    def well_formed(token: str) -> bool:
        return bool(_TOKEN.match(token or ""))

    def resolve(self, token: str) -> Optional[ShareTarget]:
        """The album ``token`` opens, or None (off, expired, unknown, malformed, deleted, not finished). One query."""
        if not self.well_formed(token):
            return None
        q = (select(ShareLink, Job.owner_id).join(Job, Job.id == ShareLink.job_id)
             .join(Account, Account.id == Job.owner_id)
             .where(ShareLink.token == token, Job.deleted_at.is_(None), Job.status == SUCCEEDED,
                    Account.deleted_at.is_(None)))
        with self.db.read_session() as s:
            row = s.execute(q).first()
        if row is None:
            return None
        link, owner = row
        expires = _utc(link.expires_at)
        if expires is not None and expires <= self._clock():
            return None
        return ShareTarget(job_id=link.job_id, owner_id=owner, best=link.best, hidden=tuple(link.hidden or []),
                           people=bool(link.people), expires_at=expires, tag=token_tag(token))
