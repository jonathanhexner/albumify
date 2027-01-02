"""Public accounts (spec-120 R2, R3): created on first sign-in, only for invited emails; face-grouping consent and
the beta terms (spec-122 R3) are recorded before any upload, and face grouping can be withdrawn (uploads then wait
for consent again; the albums already made are not changed). Deleting and restoring an account is ``AlbumDeleter`` (``deleter.py``, R13): a deleted
account still signs in (to restore it within 30 days) but makes and changes nothing (``require_active``)."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Callable, Optional

from sqlalchemy import select

from sim_bench.control.db import ControlDB
from sim_bench.control.models import Account, Invite
from sim_bench.public_api.auth import Claims

logger = logging.getLogger(__name__)

__all__ = ["AccountRepo", "ConsentRequired", "NotInvited", "AccountDeleted"]


class NotInvited(Exception):
    """Signup is invite-only and this email is not on the list (-> 403, "on the waiting list")."""


class ConsentRequired(Exception):
    """The account has not agreed to face grouping and the beta terms, or withdrew face grouping (-> 403); nothing
    is uploaded before it does."""


class AccountDeleted(Exception):
    """The account is deleted (restorable for 30 days): no upload or re-run until it is restored (-> 409)."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AccountRepo:
    def __init__(self, db: ControlDB, *, clock: Callable[[], datetime] = _now):
        self.db, self._clock = db, clock

    def invite(self, email: str) -> None:
        """Put an email on the invite list (owner action; idempotent)."""
        email = email.strip().lower()
        with self.db.session() as s:
            if s.get(Invite, email) is None:
                s.add(Invite(email=email, invited_at=self._clock()))

    def get_or_create(self, claims: Claims) -> Account:
        """The account of a signed-in user; created on first sign-in if the email is invited."""
        with self.db.session() as s:
            account = s.get(Account, claims.subject)
            if account is not None:
                return account
            if s.get(Invite, claims.email) is None:
                raise NotInvited(claims.email)
            if s.scalar(select(Account).where(Account.email == claims.email)) is not None:
                raise NotInvited(claims.email)       # the email belongs to another sign-in: never merge silently
            account = Account(id=claims.subject, email=claims.email, created_at=self._clock())
            s.add(account)
            logger.info("account created for an invited email")
            return account

    def get(self, account_id: str) -> Optional[Account]:
        with self.db.read_session() as s:
            return s.get(Account, account_id)

    def record_consent(self, account_id: str) -> Account:
        """Face grouping and the beta terms agreed (one screen, spec-122 R3); each time recorded once, not moved."""
        with self.db.session() as s:
            account = s.get(Account, account_id)
            if account is None:
                raise KeyError(account_id)
            now = self._clock()
            if account.face_consent_at is None:
                account.face_consent_at = now
            if account.terms_accepted_at is None:
                account.terms_accepted_at = now
            return account

    def withdraw_consent(self, account_id: str) -> Account:
        """Face grouping withdrawn (spec-122 R3): no upload, re-run or re-sign until it is agreed again. The terms
        stay agreed; the albums already made keep their people (deleting an album removes them)."""
        with self.db.session() as s:
            account = s.get(Account, account_id)
            if account is None:
                raise KeyError(account_id)
            was = account.face_consent_at is not None
            account.face_consent_at = None
        if was:
            logger.info("face-grouping consent withdrawn")
        return account

    @staticmethod
    def require_consent(account: Account) -> None:
        if account.face_consent_at is None or account.terms_accepted_at is None:
            raise ConsentRequired(account.id)

    @staticmethod
    def require_active(account: Account) -> None:
        if account.deleted_at is not None:
            raise AccountDeleted(account.id)
