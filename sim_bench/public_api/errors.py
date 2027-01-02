"""Every refusal of the public API as an HTTP answer with a machine ``code`` (spec-122 T0.1, R14).

    {"detail": <as before: text, or {"message", "status", ...}>, "code": "<one of CODES>"}

The website shows its own words for each code (``web/wording/en.json`` ``errors.<code>``), never the service's
message; ``CODES`` is exported to ``web/contract/errors.json`` by ``scripts/export_web_contract.py`` and the web's
copy test checks every code has words. A ``Refusal`` names its code; any other HTTP error (FastAPI's own 404 / 405,
a validation 422, a crash) gets the code of its status (``BY_STATUS``).

The context managers turn the services' refusals (``UploadRefused``, ``DeleteRefused``, ``AlbumNotReady`` ...)
into these answers, in one place for every route.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from types import MappingProxyType
from typing import Any, Dict, Iterator, Mapping, Optional, TypeVar

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from sim_bench.public_api.accounts import AccountDeleted, ConsentRequired
from sim_bench.public_api.album_views import CHANGED, AlbumNotReady, BadBestSize, BadEdit, EditConflict
from sim_bench.public_api.deleter import ACCOUNT_DELETED, DeleteRefused
from sim_bench.public_api.limits import QuotaExceeded, SpendCapReached
from sim_bench.public_api.reports import BAD_REASON, TOO_MANY, ReportRefused
from sim_bench.public_api.shares import ShareRefused
from sim_bench.public_api.uploads import UploadIncomplete, UploadRefused
from sim_bench.public_api.wording import Wording

logger = logging.getLogger(__name__)

__all__ = ["CODES", "BY_STATUS", "Refusal", "code_for_status", "install_error_codes", "found", "album_answers",
           "answers", "deletes", "report_answers", "share_answers"]

T = TypeVar("T")

# code -> when the service sends it (for developers; the words users read live on the website)
CODES: Mapping[str, str] = MappingProxyType({
    # sign-in and the account (spec-120 R2, R3, R13)
    "sign_in_again": "401: no valid sign-in token",
    "waiting_list": "403: the email is not invited yet (signup is invite-only)",
    "consent_required": "403: face grouping and the beta terms are not agreed (POST /v1/me/consent)",
    "forbidden": "403: not allowed",
    "account_deleted": "409: the account is deleted; restore it first (POST /v1/me/restore)",
    # any route
    "bad_request": "400 / 405 / 422: the request does not fit the route (a field missing, of the wrong kind, too long)",
    "not_found": "404: no such album, photo, person or upload of this account (another user's is 404 too)",
    "conflict": "409: not possible now",
    "too_many_requests": "429: too many requests",
    "service_down": "500 / 503: something failed on the service's side",
    # albums (R10-R13)
    "not_ready": "409: the album is still being made",
    "busy": "409: the album, or a re-run reading its photos, is still being made; delete it once it is ready",
    "too_late": "410: deleted more than restore_days ago, so it can no longer be restored",
    # people edits (R12)
    "bad_name": "422: a person's or album's name is empty or too long",
    "merge_none": "422: a merge with no other group",
    "merge_self": "422: a group merged with itself",
    "merge_too_many": "422: more groups than max_merge in one merge",
    "cannot_merge": "422: these groups cannot be merged",
    "album_failed": "409: the album failed, so its people cannot be changed",
    "changed_meanwhile": "409: the group was merged into another meanwhile",
    # re-run (R12)
    "not_finished": "409: only a finished album can be re-run",
    "originals_gone": "410: the original photos are no longer kept",
    "unknown_style": "422: the style is not offered",
    "same_style": "422: the album is already in that style",
    # uploads (R5)
    "no_photos": "400: an upload with no files",
    "too_many_photos": "400: more than max_photos files in one upload",
    "too_large": "413: the files add up to more than max_total_gb",
    "file_too_large": "413: one file is over max_file_mb",
    "bad_type": "415: a file that is not an accepted photo type",
    "empty_file": "400: a file of 0 bytes",
    "size_mismatch": "400: files arrived at another size than declared; start the upload again",
    "upload_incomplete": "409: complete before every file arrived (detail.missing_indices)",
    "upload_done": "409: the upload is already complete; its links cannot be renewed",
    "upload_gone": "410: the upload was started too long ago (retention_days); start again",
    # limits (R7, R8)
    "monthly_limit": "429: this month's albums or photos are used (detail.resets_on)",
    "spend_cap": "503: the service's monthly processing limit is reached (detail.resets_on)",
    # reports (R15)
    "bad_reason": "422: a report with no reason or one too long",
    "too_many_reports": "429: more than reports_per_day reports in 24 h",
    # share links (spec-123)
    "link_off": "404: the share link is turned off, expired or unknown, or its album is gone (all look the same)",
})

# the code of an HTTP error that names none
BY_STATUS: Mapping[int, str] = MappingProxyType({
    400: "bad_request", 401: "sign_in_again", 403: "forbidden", 404: "not_found", 405: "bad_request",
    409: "conflict", 410: "too_late", 413: "too_large", 415: "bad_type", 422: "bad_request",
    429: "too_many_requests", 500: "service_down", 503: "service_down",
})

_EDIT_CONFLICT = {CHANGED: "changed_meanwhile"}                # EditConflict.status -> code (else album_failed)
_REPORT = {BAD_REASON: "bad_reason", TOO_MANY: "too_many_reports"}


def code_for_status(status: int) -> str:
    return BY_STATUS.get(status) or ("service_down" if status >= 500 else "bad_request")


class Refusal(HTTPException):
    """An HTTP answer with its machine code; an unknown code is a programming error (``ValueError``)."""

    def __init__(self, status: int, code: str, detail: Any = None, headers: Optional[Dict[str, str]] = None):
        if code not in CODES:
            raise ValueError(f"unknown error code {code!r}: add it to public_api.errors.CODES")
        super().__init__(status, detail if detail is not None else code, headers=headers)
        self.code = code


def install_error_codes(app: FastAPI) -> None:
    """Every error answer of ``app`` carries ``code`` beside FastAPI's usual ``detail``."""

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = getattr(exc, "code", None) or code_for_status(exc.status_code)
        return JSONResponse({"detail": exc.detail, "code": code}, status_code=exc.status_code,
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": jsonable_encoder(exc.errors()), "code": "bad_request"}, status_code=422)

    @app.exception_handler(Exception)
    async def crash(request: Request, exc: Exception) -> JSONResponse:
        # logged with its request id by the boundary log (request_log.py); the answer says nothing of it
        return JSONResponse({"detail": "internal error", "code": "service_down"}, status_code=500)


def found(value: Optional[T]) -> T:
    if value is None:
        raise Refusal(404, "not_found", "not found")
    return value


@contextmanager
def album_answers() -> Iterator[None]:
    """A read or people edit refused: 409 being made / failed / changed meanwhile, 422 a bad size or edit."""
    try:
        yield
    except AlbumNotReady as e:
        raise Refusal(409, "not_ready", {"message": str(e), "status": e.status})
    except EditConflict as e:
        raise Refusal(409, _EDIT_CONFLICT.get(e.status, "album_failed"), {"message": str(e), "status": e.status})
    except BadEdit as e:
        raise Refusal(422, e.key, str(e))
    except BadBestSize as e:        # only these checks: any other error is a 500, not the caller's fault
        raise Refusal(422, "bad_request", str(e))


@contextmanager
def answers(wording: Wording) -> Iterator[None]:
    """An upload, re-run or account change refused, with the service's plain message in ``detail``."""
    try:
        yield
    except AccountDeleted:
        raise Refusal(409, ACCOUNT_DELETED, {"message": wording.album[ACCOUNT_DELETED], "status": ACCOUNT_DELETED})
    except ConsentRequired:
        raise Refusal(403, "consent_required", "agree to face grouping and the beta terms first (POST /v1/me/consent)")
    except UploadRefused as e:
        raise Refusal(e.status, e.code, str(e))
    except UploadIncomplete as e:
        raise Refusal(409, "upload_incomplete", {"message": str(e), "missing": e.missing,
                                                 "missing_indices": e.indices})
    except QuotaExceeded as e:
        raise Refusal(429, "monthly_limit", {"message": str(e), "resets_on": e.resets_on.isoformat()})
    except SpendCapReached as e:
        raise Refusal(503, "spend_cap", {"message": str(e), "resets_on": e.resets_on.isoformat()})
    except KeyError:
        raise Refusal(404, "not_found", "not found")


@contextmanager
def deletes(wording: Wording) -> Iterator[None]:
    """A delete, restore or purge refused, in the wording file's words (``album`` section)."""
    try:
        yield
    except DeleteRefused as e:
        raise Refusal(e.status, e.key, {"message": wording.album[e.key], "status": e.key})
    except KeyError:
        raise Refusal(404, "not_found", "not found")


@contextmanager
def report_answers() -> Iterator[None]:
    try:
        yield
    except ReportRefused as e:
        raise Refusal(e.status, _REPORT[e.key], {"message": str(e), "status": e.key})


@contextmanager
def share_answers() -> Iterator[None]:
    """A share link that cannot be made or changed now (spec-123): 409 being made / failed, 422 a setting."""
    try:
        yield
    except ShareRefused as e:
        raise Refusal(e.status, e.code, str(e))
