"""The public API (spec-120): what the website talks to. A separate FastAPI app from the owner's API
(``sim_bench.api.main``), which is never exposed to the internet.

Every route except ``/health`` resolves the signed-in account first (R1); routes are added step by step (W1: account;
W3: uploads; W6a: album reads with signed photo links, this month's usage, browser access from the website; W6b:
people edits and re-run).

    GET /v1/albums                       the account's albums, newest first
    GET /v1/albums/{id}                  one album with its progress
    GET /v1/albums/{id}/photos?best=30   Best 5/10/20/30/50 or all, a true reason each, links signed for 1 hour
    GET /v1/albums/{id}/people           people with a signed face-crop thumbnail; small groups flagged
    GET /v1/albums/{id}/developer        scores, per-photo decisions, step timings
    PATCH /v1/albums/{id}/people/{pid}             rename           } each answers with the album's people after
    POST  /v1/albums/{id}/people/merge             merge people     } the edit; every edit is logged in user_edits
    POST  /v1/albums/{id}/people/{pid}/not-a-person  hide a group   }
    POST  /v1/albums/{id}/rerun          the same photos again in another style: a new album (counts in the quota)

Another account's album is 404 everywhere; photos, people, developer and the people edits answer 409 while the album
is being made; an edit on a failed album, or on a group another edit just merged away, is 409 too. A re-run of an
album that is not finished is 409, in its own style 422, after the originals are gone 410; a repeat while the first
re-run in that style is queued or running answers with that one (nothing charged twice).
"""
from __future__ import annotations

import logging
import os
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterator, List, Optional, Tuple, TypeVar

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import QUEUED
from sim_bench.control.models import Account
from sim_bench.public_api.accounts import AccountRepo, ConsentRequired, NotInvited
from sim_bench.public_api.album_repo import AlbumNotReady, BadBestSize, BadEdit, EditConflict, PublicAlbumRepo
from sim_bench.public_api.auth import AuthError, AuthVerifier, bearer_token
from sim_bench.public_api.limits import Limits, QuotaExceeded, QuotaGuard, SpendCapReached, load_limits, next_month
from sim_bench.public_api.schemas import (AccountOut, AlbumOut, DeveloperOut, MergeIn, PersonOut, PhotoOut,
                                          PhotosOut, RenameIn, RerunIn, UploadCompleteOut, UploadIn,
                                          UploadTicketOut, UsageOut)
from sim_bench.public_api.uploads import FileIn, UploadIncomplete, UploadRefused, UploadService
from sim_bench.public_api.wording import Wording, load_wording
from sim_bench.storage.object_store import ObjectStore, job_key

logger = logging.getLogger(__name__)

__all__ = ["create_app"]

CORS_HEADERS = ["Authorization", "Content-Type"]
# Only the methods a route uses today; W6c (DELETE albums, account) adds its own with the routes
CORS_METHODS = ["GET", "POST", "PATCH"]

T = TypeVar("T")
Signer = Callable[[str, Optional[str]], Optional[str]]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_app(verifier: Optional[AuthVerifier] = None, accounts: Optional[AccountRepo] = None,
               uploads: Optional[UploadService] = None, albums: Optional[PublicAlbumRepo] = None,
               links: Optional[ObjectStore] = None, limits: Optional[Limits] = None,
               wording: Optional[Wording] = None, clock: Callable[[], datetime] = _now) -> FastAPI:
    """Config in, app out. Without arguments: issuer from ``CLERK_ISSUER``, database from ``DATABASE_URL``,
    limits from ``configs/public.yaml``, the words users see from ``configs/wording/en.yaml`` (a broken file stops the
    app here); uploads and photo links in the R2 bucket of ``R2_*`` (made on first use,
    so the app starts without R2). ``albums``: the read repository; ``links``: the store that signs photo links
    (R2 under ``jobs/``)."""
    limits = limits or load_limits()
    app = FastAPI(title="Albumify public API", version="1")
    app.state.verifier = verifier or AuthVerifier(os.environ["CLERK_ISSUER"])
    app.state.accounts = accounts or AccountRepo(ControlDB())
    app.state.uploads = uploads
    app.state.limits = limits
    db = app.state.accounts.db               # the album reads use the same database (spec-117 R2): made now
    app.state.albums = albums or PublicAlbumRepo(db.session, db.read_session, limits=limits,
                                                 wording=wording or load_wording())
    app.state.links = links                  # R2 needs R2_*: made on first use, under app.state.lazy_lock
    app.state.lazy_lock = threading.Lock()
    app.state.clock = clock
    # T6.3b: only the website's addresses may call the API from a browser (R11)
    app.add_middleware(CORSMiddleware, allow_origins=list(limits.site_origins),
                       allow_origin_regex=limits.site_origin_regex or None,
                       allow_headers=CORS_HEADERS, allow_methods=CORS_METHODS, max_age=limits.cors_max_age_s)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/v1/me", response_model=AccountOut)
    def me(request: Request, account: Account = Depends(current_account)):
        """The account and this month's usage (one query besides the sign-in lookup)."""
        lim, now = request.app.state.limits, request.app.state.clock()
        albums_used, photos_used = QuotaGuard(request.app.state.accounts.db, lim,
                                              clock=request.app.state.clock).used_this_month(account.id)
        return AccountOut.of(account, UsageOut(albums_used=albums_used, albums_limit=lim.albums_per_month,
                                               photos_used=photos_used, photos_limit=lim.photos_per_month,
                                               resets_on=next_month(now)))

    @app.post("/v1/me/consent", response_model=AccountOut)
    def consent(request: Request, account: Account = Depends(current_account)):
        """Record agreement to face grouping (R3): no upload is accepted before it."""
        return AccountOut.of(request.app.state.accounts.record_consent(account.id))

    @app.post("/v1/uploads", response_model=UploadTicketOut, status_code=201)
    def create_upload(body: UploadIn, request: Request, account: Account = Depends(current_account)):
        """Limits checked, then one signed PUT URL per file (R5), the expected wait and where it runs (R6)."""
        files = [FileIn(f.name, f.size, f.content_type) for f in body.files]
        with _answers():
            return UploadTicketOut.of(upload_service(request).create(account, files))

    @app.post("/v1/uploads/{upload_id}/complete", response_model=UploadCompleteOut)
    def complete_upload(upload_id: str, request: Request, account: Account = Depends(current_account)):
        """Every file arrived -> the album's job is queued."""
        with _answers():
            return UploadCompleteOut(job_id=upload_service(request).complete(account, upload_id), status=QUEUED)

    # --- W6a: album reads (R10, R11) ----------------------------------------------------------------------------

    @app.get("/v1/albums", response_model=List[AlbumOut])
    def list_albums(request: Request, account: Account = Depends(current_account)):
        return [AlbumOut.of(a) for a in album_repo(request).list(account.id)]

    @app.get("/v1/albums/{job_id}", response_model=AlbumOut)
    def get_album(job_id: str, request: Request, account: Account = Depends(current_account)):
        return AlbumOut.of(_found(album_repo(request).album(account.id, job_id)))

    @app.get("/v1/albums/{job_id}/photos", response_model=PhotosOut)
    def get_photos(job_id: str, request: Request, best: Optional[str] = None,
                   account: Account = Depends(current_account)):
        """``best``: one of ``best_sizes`` (default ``best_default``, 30) or ``all``; anything else 422."""
        with _album_answers():
            view = _found(album_repo(request).photos(account.id, job_id, best))
        sign, expires_at = _signer(request)
        return PhotosOut(best=view.best, n_photos=view.n_photos, n_picks=view.n_picks, n_scenes=view.n_scenes,
                         n_scenes_total=view.n_scenes_total, short=view.short, links_expire_at=expires_at,
                         photos=[PhotoOut.of(p, sign(job_id, p.display_key), sign(job_id, p.view_key))
                                 for p in view.photos])

    @app.get("/v1/albums/{job_id}/people", response_model=List[PersonOut])
    def get_people(job_id: str, request: Request, account: Account = Depends(current_account)):
        return _people_out(request, account, job_id)

    # --- W6b: people edits (R12) --------------------------------------------------------------------------------

    @app.patch("/v1/albums/{job_id}/people/{person_id}", response_model=List[PersonOut])
    def rename_person(job_id: str, person_id: str, body: RenameIn, request: Request,
                      account: Account = Depends(current_account)):
        with _album_answers():
            _found(album_repo(request).rename_person(account.id, job_id, person_id, body.name))
        return _people_out(request, account, job_id)

    @app.post("/v1/albums/{job_id}/people/merge", response_model=List[PersonOut])
    def merge_people(job_id: str, body: MergeIn, request: Request, account: Account = Depends(current_account)):
        with _album_answers():
            _found(album_repo(request).merge_people(account.id, job_id, body.into, body.others))
        return _people_out(request, account, job_id)

    @app.post("/v1/albums/{job_id}/people/{person_id}/not-a-person", response_model=List[PersonOut])
    def mark_not_a_person(job_id: str, person_id: str, request: Request,
                          account: Account = Depends(current_account)):
        with _album_answers():
            _found(album_repo(request).mark_not_a_person(account.id, job_id, person_id))
        return _people_out(request, account, job_id)

    # --- W6b: re-run in another style (R12) ---------------------------------------------------------------------

    @app.post("/v1/albums/{job_id}/rerun", response_model=UploadCompleteOut, status_code=201)
    def rerun_album(job_id: str, body: RerunIn, request: Request, account: Account = Depends(current_account)):
        """The same photos again in another style: a new album, queued; counts against the month's quota."""
        with _answers():
            return UploadCompleteOut(job_id=upload_service(request).rerun(account, job_id, body.style),
                                     status=QUEUED)

    @app.get("/v1/albums/{job_id}/developer", response_model=DeveloperOut)
    def get_developer(job_id: str, request: Request, account: Account = Depends(current_account)):
        with _album_answers():
            return DeveloperOut.of(_found(album_repo(request).developer(account.id, job_id)))

    return app


def _lazy(request: Request, name: str, make: Callable[[], T]) -> T:
    """``app.state.<name>``, made once by ``make`` (two first requests at once make it once)."""
    state = request.app.state
    if getattr(state, name) is None:
        with state.lazy_lock:
            if getattr(state, name) is None:
                setattr(state, name, make())
    return getattr(state, name)


def upload_service(request: Request) -> UploadService:
    def make() -> UploadService:
        from sim_bench.serving.queue_kick import ModalQueueKick
        from sim_bench.storage.object_store import R2ObjectStore
        return UploadService(request.app.state.accounts.db, R2ObjectStore.from_env().under("uploads/"),
                             request.app.state.limits, kick=ModalQueueKick(),
                             wording=request.app.state.albums.wording)
    return _lazy(request, "uploads", make)


def album_repo(request: Request) -> PublicAlbumRepo:
    return request.app.state.albums


def _people_out(request: Request, account: Account, job_id: str) -> List[PersonOut]:
    """The album's people with signed thumbnails (404 not the account's, 409 still being made)."""
    with _album_answers():
        people = _found(album_repo(request).people(account.id, job_id))
    sign, _ = _signer(request)
    return [PersonOut.of(p, sign(job_id, p.crop_key)) for p in people]


def link_store(request: Request) -> ObjectStore:
    def make() -> ObjectStore:
        from sim_bench.storage.object_store import R2ObjectStore
        return R2ObjectStore.from_env()                              # base jobs/: display/, view/, faces/
    return _lazy(request, "links", make)


def _signer(request: Request) -> Tuple[Signer, datetime]:
    """``sign(job_id, key) -> url or None`` (no key, no link) and when the links expire. Never a public URL.
    ``links_expire_at`` comes from the app's clock, the signature from the wall clock: the same in production, so
    only a test clock can make them differ."""
    seconds = int(request.app.state.limits.link_minutes * 60)
    expires_at = request.app.state.clock() + timedelta(seconds=seconds)
    store = link_store(request)

    def sign(job_id: str, key: Optional[str]) -> Optional[str]:
        return store.presigned_get(job_key(job_id, key), seconds) if key else None

    return sign, expires_at


def _found(value: Optional[T]) -> T:
    if value is None:
        raise HTTPException(404, "not found")
    return value


@contextmanager
def _album_answers() -> Iterator[None]:
    try:
        yield
    except (AlbumNotReady, EditConflict) as e:     # being made; or (edits) failed, or changed meanwhile
        raise HTTPException(409, {"message": str(e), "status": e.status})
    except (BadBestSize, BadEdit) as e:      # only these checks: any other error is a 500, not the caller's fault
        raise HTTPException(422, str(e))


@contextmanager
def _answers() -> Iterator[None]:
    """The service's refusals as HTTP answers with plain messages."""
    try:
        yield
    except ConsentRequired:
        raise HTTPException(403, "agree to face grouping first (POST /v1/me/consent)")
    except UploadRefused as e:
        raise HTTPException(e.status, str(e))
    except UploadIncomplete as e:
        raise HTTPException(409, {"message": str(e), "missing": e.missing})
    except QuotaExceeded as e:
        raise HTTPException(429, {"message": str(e), "resets_on": e.resets_on.isoformat()})
    except SpendCapReached as e:
        raise HTTPException(503, {"message": str(e), "resets_on": e.resets_on.isoformat()})
    except KeyError:
        raise HTTPException(404, "not found")


def current_account(request: Request, authorization: Optional[str] = Header(default=None)) -> Account:
    """The signed-in account: 401 without a valid token, 403 for an email not on the invite list."""
    try:
        claims = request.app.state.verifier.verify(bearer_token(authorization))
    except AuthError as e:
        raise HTTPException(401, str(e), headers={"WWW-Authenticate": "Bearer"})
    try:
        return request.app.state.accounts.get_or_create(claims)
    except NotInvited:
        raise HTTPException(403, "on the waiting list: signup is invite-only for now")
