"""The public API (spec-120): what the website talks to. A separate FastAPI app from the owner's API
(``sim_bench.api.main``), which is never exposed to the internet.

Every route except ``/health`` resolves the signed-in account first (R1); routes are added step by step (W1: account;
W3: uploads; W6a: album reads with signed photo links, this month's usage, browser access from the website; W6b:
people edits and re-run; spec-122 W0: what the website needs, marked W0 below).

    GET  /v1/me                          the account, this month's usage and (W0) the upload limits
    POST /v1/me/consent                  face grouping and (W0) the beta terms agreed
    DELETE /v1/me/consent                W0: face grouping withdrawn (uploads wait for consent again)
    POST /v1/uploads                     limits checked, one signed PUT link per file
    POST /v1/uploads/{id}/resign         W0: new links for the files not sent yet, by index
    POST /v1/uploads/{id}/complete       every file there -> the album is queued; (W0) optional {"name"}

    GET /v1/albums                       the account's albums, newest first
    GET /v1/albums/{id}                  one album with its progress
    GET /v1/albums/{id}/photos?best=30   Best 5/10/20/30/50 or all, a true reason each, links signed for 1 hour
    GET /v1/albums/{id}/photos/{pid}/save  W0: a link that downloads the photo's copy (no location) as a file
    GET /v1/albums/{id}/people           people with a signed face-crop thumbnail; small groups flagged
    GET /v1/albums/{id}/developer        scores, per-photo decisions, step timings
    PATCH /v1/albums/{id}/people/{pid}             rename           } each answers with the album's people after
    POST  /v1/albums/{id}/people/merge             merge people     } the edit; every edit is logged in user_edits
    POST  /v1/albums/{id}/people/{pid}/not-a-person  hide a group   }
    POST  /v1/albums/{id}/rerun          the same photos again in another style: a new album (counts in the quota)
    DELETE /v1/albums/{id}               W6c: hidden at once, restorable for 30 days, then purged (204)
    POST  /v1/albums/{id}/restore        W6c: a deleted album back (410 after 30 days)
    POST  /v1/albums/{id}/purge          W0: "delete for good now", deleted or not (204; 409 while being made)
    GET   /v1/albums?deleted=true        W6c: the deleted albums that can still be restored
    POST  /v1/reports                    W7: report a photo of one of your albums (201)
    DELETE /v1/me                        W6c: the account and every album hidden; restorable for 30 days
    POST  /v1/me/restore                 W6c: the account and the albums deleted with it back
    GET / PUT / DELETE /v1/albums/{id}/share   spec-123: the album's one share link (share_routes.py)
    POST  /v1/shared/album, /v1/shared/save    spec-123: what a share link shows, without an account

Another account's album is 404 everywhere; photos, people, developer and the people edits answer 409 while the album
is being made; an edit on a failed album, or on a group another edit just merged away, is 409 too. A re-run of an
album that is not finished is 409, in its own style 422, after the originals are gone 410; a repeat while the first
re-run in that style is queued or running answers with that one (nothing charged twice). A deleted album is 404
everywhere but restore; deleting one being made is 409; a deleted account signs in but makes nothing (409) until
it is restored. Every error answer carries a machine ``code`` (``errors.py``, W0 T0.1) for the website's words.
"""
from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional, Tuple, TypeVar

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import QUEUED
from sim_bench.control.models import Account
from sim_bench.public_api.accounts import AccountRepo, NotInvited
from sim_bench.public_api.api_hardening import AccountThrottle, docs_urls, install_api_hardening
from sim_bench.public_api.album_repo import PublicAlbumRepo
from sim_bench.public_api.auth import AuthError, AuthVerifier, bearer_token
from sim_bench.public_api.deleter import AlbumDeleter
from sim_bench.public_api.errors import (Refusal, album_answers, answers, deletes, found, install_error_codes,
                                         report_answers)
from sim_bench.public_api.limits import Limits, QuotaGuard, load_limits, next_month
from sim_bench.public_api.names import download_name
from sim_bench.public_api.reports import ReportService
from sim_bench.public_api.share_routes import install_share_routes
from sim_bench.public_api.request_log import install_boundary_logging
from sim_bench.public_api.schemas import (AccountOut, AlbumOut, CompleteIn, DeveloperOut, MergeIn, PersonOut,
                                          PhotoOut, PhotosOut, RenameIn, ReportIn, ReportOut, RerunIn, ResignedOut,
                                          ResignIn, SaveLinkOut, UploadCompleteOut, UploadIn, UploadLimitsOut,
                                          UploadTicketOut, UsageOut)
from sim_bench.public_api.upload_links import UploadLinks
from sim_bench.public_api.uploads import FileIn, UploadService
from sim_bench.public_api.wording import Wording, load_wording
from sim_bench.storage.object_store import ObjectStore, job_key

logger = logging.getLogger(__name__)

__all__ = ["create_app"]

CORS_HEADERS = ["Authorization", "Content-Type"]
# Only the methods a route uses (DELETE: W6c albums and the account; PUT: spec-123 share links)
CORS_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]

T = TypeVar("T")
Signer = Callable[[str, Optional[str]], Optional[str]]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_app(verifier: Optional[AuthVerifier] = None, accounts: Optional[AccountRepo] = None,
               uploads: Optional[UploadService] = None, albums: Optional[PublicAlbumRepo] = None,
               links: Optional[ObjectStore] = None, limits: Optional[Limits] = None,
               wording: Optional[Wording] = None, clock: Callable[[], datetime] = _now,
               deleter: Optional[AlbumDeleter] = None, reports: Optional[ReportService] = None) -> FastAPI:
    """Config in, app out. Without arguments: issuer from ``CLERK_ISSUER``, database from ``DATABASE_URL``,
    limits from ``configs/public.yaml``, the words users see from ``configs/wording/en.yaml`` (a broken file stops the
    app here); uploads and photo links in the R2 bucket of ``R2_*`` (made on first use,
    so the app starts without R2). ``albums``: the read repository; ``links``: the store that signs photo links
    (R2 under ``jobs/``); ``deleter``: delete and restore of albums and the account (W6c)."""
    limits = limits or load_limits()
    app = FastAPI(title="Albumify public API", version="1", **docs_urls())     # spec-128 R8: docs off live
    app.state.verifier = verifier or AuthVerifier(os.environ["CLERK_ISSUER"])
    app.state.accounts = accounts or AccountRepo(ControlDB())
    app.state.uploads = uploads
    app.state.limits = limits
    db = app.state.accounts.db               # the album reads use the same database (spec-117 R2): made now
    app.state.albums = albums or PublicAlbumRepo(db.session, db.read_session, limits=limits,
                                                 wording=wording or load_wording())
    app.state.deleter = deleter or AlbumDeleter(db, limits=limits, clock=clock)   # rows only: no store needed
    # "delete for good now" needs the stores: the given deleter if it has them, else one on R2 made on first use
    app.state.purger = deleter if getattr(deleter, "jobs_store", None) is not None else None
    app.state.upload_links = None            # re-signing needs R2: made on first use
    app.state.reports = reports or ReportService(db, limits, app.state.albums.wording, clock=clock)
    app.state.links = links                  # R2 needs R2_*: made on first use, under app.state.lazy_lock
    app.state.lazy_lock = threading.Lock()
    app.state.clock = clock
    app.state.throttle = AccountThrottle(limits.account_requests_per_minute)     # spec-128 R8
    # T6.3b: only the website's addresses may call the API from a browser (R11)
    app.add_middleware(CORSMiddleware, allow_origins=list(limits.site_origins),
                       allow_origin_regex=limits.site_origin_regex or None,
                       allow_headers=CORS_HEADERS, allow_methods=CORS_METHODS, max_age=limits.cors_max_age_s)
    install_api_hardening(app)               # spec-128 R8: nosniff, no-store on /v1/, no referrer, no framing
    install_boundary_logging(app)            # every route: start, end, error, request id (gate v2 telemetry)
    install_error_codes(app)                 # every error answer: a machine code for the website (W0 T0.1)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/v1/me", response_model=AccountOut)
    def me(request: Request, account: Account = Depends(current_account)):
        """The account, this month's usage (one query besides the sign-in lookup) and the upload limits (W0)."""
        lim, now = request.app.state.limits, request.app.state.clock()
        albums_used, photos_used = QuotaGuard(request.app.state.accounts.db, lim,
                                              clock=request.app.state.clock).used_this_month(account.id)
        usage = UsageOut(albums_used=albums_used, albums_limit=lim.albums_per_month, photos_used=photos_used,
                         photos_limit=lim.photos_per_month, resets_on=next_month(now))
        return _account_out(request, account, usage, UploadLimitsOut.of(lim))

    @app.post("/v1/me/consent", response_model=AccountOut)
    def consent(request: Request, account: Account = Depends(current_account)):
        """Record agreement to face grouping and the beta terms (R3, spec-122 R3): no upload before both."""
        with answers(_words(request)):
            AccountRepo.require_active(account)
        return _account_out(request, request.app.state.accounts.record_consent(account.id))

    @app.delete("/v1/me/consent", response_model=AccountOut)
    def withdraw_consent(request: Request, account: Account = Depends(current_account)):
        """W0 (spec-122 R3): face grouping withdrawn; uploads, re-runs and re-signs wait for consent again."""
        return _account_out(request, request.app.state.accounts.withdraw_consent(account.id))

    # --- W6c: delete and restore the account (R13) --------------------------------------------------------------

    @app.delete("/v1/me", response_model=AccountOut)
    def delete_me(request: Request, account: Account = Depends(current_account)):
        """Every album hidden at once (one being made finishes, hidden); restorable for ``restore_days``, then the
        daily sweep removes the account and everything in it."""
        request.app.state.deleter.delete_account(account.id)
        return _account_out(request, request.app.state.accounts.get(account.id))

    @app.post("/v1/me/restore", response_model=AccountOut)
    def restore_me(request: Request, account: Account = Depends(current_account)):
        with deletes(_words(request)):
            request.app.state.deleter.restore_account(account.id)
        return _account_out(request, request.app.state.accounts.get(account.id))

    @app.post("/v1/uploads", response_model=UploadTicketOut, status_code=201)
    def create_upload(body: UploadIn, request: Request, account: Account = Depends(current_account)):
        """Limits checked, then one signed PUT URL per file (R5), the expected wait and where it runs (R6)."""
        files = [FileIn(f.name, f.size, f.content_type) for f in body.files]
        with answers(_words(request)):
            return UploadTicketOut.of(upload_service(request).create(account, files, name=body.name))

    @app.post("/v1/uploads/{upload_id}/resign", response_model=ResignedOut)
    def resign_upload(upload_id: str, body: ResignIn, request: Request, account: Account = Depends(current_account)):
        """W0 (spec-122 R4): new signed links for the files not sent yet, by index; nothing counts until complete."""
        links = upload_links(request)                         # made outside: a config error is never a 404
        with answers(_words(request)):
            return ResignedOut.of(links.resign(account, upload_id, body.missing))

    @app.post("/v1/uploads/{upload_id}/complete", response_model=UploadCompleteOut)
    def complete_upload(upload_id: str, request: Request, body: Optional[CompleteIn] = None,
                        account: Account = Depends(current_account)):
        """Every file arrived -> the album's job is queued. W0: ``name`` given replaces the trip name."""
        name = body.name if body is not None else None
        with answers(_words(request)):
            return UploadCompleteOut(job_id=upload_service(request).complete(account, upload_id, name=name),
                                     status=QUEUED)

    # --- W6a: album reads (R10, R11) ----------------------------------------------------------------------------

    @app.get("/v1/albums", response_model=List[AlbumOut])
    def list_albums(request: Request, deleted: bool = False, account: Account = Depends(current_account)):
        """The account's albums, newest first; ``deleted=true``: the deleted ones that can still be restored."""
        return [AlbumOut.of(a) for a in album_repo(request).list(account.id, deleted=deleted)]

    @app.get("/v1/albums/{job_id}", response_model=AlbumOut)
    def get_album(job_id: str, request: Request, account: Account = Depends(current_account)):
        return AlbumOut.of(found(album_repo(request).album(account.id, job_id)))

    @app.get("/v1/albums/{job_id}/photos", response_model=PhotosOut)
    def get_photos(job_id: str, request: Request, best: Optional[str] = None,
                   account: Account = Depends(current_account)):
        """``best``: one of ``best_sizes`` (default ``best_default``, 30) or ``all``; anything else 422."""
        with album_answers():
            view = found(album_repo(request).photos(account.id, job_id, best))
        sign, expires_at = _signer(request)
        return PhotosOut(best=view.best, n_photos=view.n_photos, n_picks=view.n_picks, n_scenes=view.n_scenes,
                         n_scenes_total=view.n_scenes_total, short=view.short, links_expire_at=expires_at,
                         photos=[PhotoOut.of(p, sign(job_id, p.display_key), sign(job_id, p.view_key))
                                 for p in view.photos])

    @app.get("/v1/albums/{job_id}/photos/{photo_id}/save", response_model=SaveLinkOut)
    def save_photo(job_id: str, photo_id: str, request: Request, account: Account = Depends(current_account)):
        """W0 (spec-122 R8): a link that downloads the photo's 2048 px copy (made without location) as a file."""
        with album_answers():
            key = found(album_repo(request).save_key(account.id, job_id, photo_id))
        seconds, expires_at = _link_time(request)
        name = download_name(photo_id, key)
        url = link_store(request).presigned_get(job_key(job_id, key), seconds, download_as=name)
        return SaveLinkOut(url=url, filename=name, expires_at=expires_at)

    @app.get("/v1/albums/{job_id}/people", response_model=List[PersonOut])
    def get_people(job_id: str, request: Request, account: Account = Depends(current_account)):
        return _people_out(request, account, job_id)

    # --- W6b: people edits (R12) --------------------------------------------------------------------------------

    @app.patch("/v1/albums/{job_id}/people/{person_id}", response_model=List[PersonOut])
    def rename_person(job_id: str, person_id: str, body: RenameIn, request: Request,
                      account: Account = Depends(current_account)):
        with album_answers():
            found(album_repo(request).rename_person(account.id, job_id, person_id, body.name))
        return _people_out(request, account, job_id)

    @app.post("/v1/albums/{job_id}/people/merge", response_model=List[PersonOut])
    def merge_people(job_id: str, body: MergeIn, request: Request, account: Account = Depends(current_account)):
        with album_answers():
            found(album_repo(request).merge_people(account.id, job_id, body.into, body.others))
        return _people_out(request, account, job_id)

    @app.post("/v1/albums/{job_id}/people/{person_id}/not-a-person", response_model=List[PersonOut])
    def mark_not_a_person(job_id: str, person_id: str, request: Request,
                          account: Account = Depends(current_account)):
        with album_answers():
            found(album_repo(request).mark_not_a_person(account.id, job_id, person_id))
        return _people_out(request, account, job_id)

    # --- W6b: re-run in another style (R12) ---------------------------------------------------------------------

    @app.post("/v1/albums/{job_id}/rerun", response_model=UploadCompleteOut, status_code=201)
    def rerun_album(job_id: str, body: RerunIn, request: Request, account: Account = Depends(current_account)):
        """The same photos again in another style: a new album, queued; counts against the month's quota."""
        with answers(_words(request)):
            return UploadCompleteOut(job_id=upload_service(request).rerun(account, job_id, body.style),
                                     status=QUEUED)

    # --- W6c: delete and restore an album (R13) -----------------------------------------------------------------

    @app.delete("/v1/albums/{job_id}", status_code=204)
    def delete_album(job_id: str, request: Request, account: Account = Depends(current_account)):
        """Hidden at once (404 everywhere but restore), restorable for ``restore_days``; 409 while being made."""
        with deletes(_words(request)):
            found(request.app.state.deleter.delete_album(account.id, job_id))
        return Response(status_code=204)

    @app.post("/v1/albums/{job_id}/restore", response_model=AlbumOut)
    def restore_album(job_id: str, request: Request, account: Account = Depends(current_account)):
        with deletes(_words(request)):
            found(request.app.state.deleter.restore_album(account.id, job_id))
        return AlbumOut.of(found(album_repo(request).album(account.id, job_id)))

    @app.post("/v1/albums/{job_id}/purge", status_code=204)
    def purge_album(job_id: str, request: Request, account: Account = Depends(current_account)):
        """W0 (spec-122 R11): "delete for good now", deleted or not; 409 while being made. The website asks for the
        album's name typed first; it still counts in this month's quota."""
        deleter = purger(request)                             # made outside: a config error is never a 404
        with deletes(_words(request)):
            found(deleter.purge_album(account.id, job_id))
        return Response(status_code=204)

    # --- W7: reports (R15) -----------------------------------------------------------------------------------------

    @app.post("/v1/reports", response_model=ReportOut, status_code=201)
    def report_photo(body: ReportIn, request: Request, account: Account = Depends(current_account)):
        """Report a photo of one of the account's albums: 404 not yours (or deleted), 422 no reason or too long,
        429 too many today, 409 the account is deleted; W0: an optional ``contact``."""
        with answers(_words(request)), report_answers():
            row = request.app.state.reports.report(account, body.job_id, body.photo_id, body.reason,
                                                   contact=body.contact)
        row = found(row)
        return ReportOut(id=row.id, created_at=row.created_at)

    @app.get("/v1/albums/{job_id}/developer", response_model=DeveloperOut)
    def get_developer(job_id: str, request: Request, account: Account = Depends(current_account)):
        with album_answers():
            return DeveloperOut.of(found(album_repo(request).developer(account.id, job_id)))

    install_share_routes(app, current_account, link_store)          # spec-123: share links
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


def upload_links(request: Request) -> UploadLinks:
    def make() -> UploadLinks:
        uploads = upload_service(request)                    # the same store the first links were signed with
        return UploadLinks(uploads.db, uploads.store, request.app.state.limits, clock=request.app.state.clock)
    return _lazy(request, "upload_links", make)


def purger(request: Request) -> AlbumDeleter:
    def make() -> AlbumDeleter:
        from sim_bench.storage.object_store import R2ObjectStore
        r2 = R2ObjectStore.from_env()
        # no Modal inputs claim from the API: purge_inputs drops unused inputs after 7 days (deleter.py); no jobs
        # Volume either: the next daily sweep removes the album's albumify-jobs folder (JobScratch.remove_orphans)
        return AlbumDeleter(request.app.state.accounts.db, limits=request.app.state.limits,
                            clock=request.app.state.clock, jobs_store=r2, uploads_store=r2.under("uploads/"))
    return _lazy(request, "purger", make)


def album_repo(request: Request) -> PublicAlbumRepo:
    return request.app.state.albums


def _words(request: Request) -> Wording:
    return request.app.state.albums.wording


def _people_out(request: Request, account: Account, job_id: str) -> List[PersonOut]:
    """The album's people with signed thumbnails (404 not the account's, 409 still being made)."""
    with album_answers():
        people = found(album_repo(request).people(account.id, job_id))
    sign, expires_at = _signer(request)
    return [PersonOut.of(p, sign(job_id, p.crop_key), expires_at) for p in people]


def _account_out(request: Request, account: Account, usage: Optional[UsageOut] = None,
                 limits: Optional[UploadLimitsOut] = None) -> AccountOut:
    """The account as the website sees it; a deleted one says until when it can be restored."""
    until = request.app.state.deleter.restore_until(account.deleted_at) if account.deleted_at else None
    return AccountOut.of(account, usage, restore_until=until, limits=limits)


def link_store(request: Request) -> ObjectStore:
    def make() -> ObjectStore:
        from sim_bench.storage.object_store import R2ObjectStore
        return R2ObjectStore.from_env()                              # base jobs/: display/, view/, faces/
    return _lazy(request, "links", make)


def _link_time(request: Request) -> Tuple[int, datetime]:
    """How long a photo link lasts (``link_minutes``) and when it expires, by the app's clock."""
    seconds = int(request.app.state.limits.link_minutes * 60)
    return seconds, request.app.state.clock() + timedelta(seconds=seconds)


def _signer(request: Request) -> Tuple[Signer, datetime]:
    """``sign(job_id, key) -> url or None`` (no key, no link) and when the links expire. Never a public URL.
    ``links_expire_at`` comes from the app's clock, the signature from the wall clock: the same in production, so
    only a test clock can make them differ."""
    seconds, expires_at = _link_time(request)
    store = link_store(request)

    def sign(job_id: str, key: Optional[str]) -> Optional[str]:
        return store.presigned_get(job_key(job_id, key), seconds) if key else None

    return sign, expires_at


def current_account(request: Request, authorization: Optional[str] = Header(default=None)) -> Account:
    """The signed-in account: 401 without a valid token, 403 for an email not on the invite list, 429 over
    ``account_requests_per_minute`` (spec-128 R8)."""
    try:
        claims = request.app.state.verifier.verify(bearer_token(authorization))
    except AuthError as e:
        raise Refusal(401, "sign_in_again", str(e), headers={"WWW-Authenticate": "Bearer"})
    try:
        account = request.app.state.accounts.get_or_create(claims)
    except NotInvited:
        raise Refusal(403, "waiting_list", "on the waiting list: signup is invite-only for now")
    if not request.app.state.throttle.allow(account.id):                      # spec-128 R8
        raise Refusal(429, "too_many_requests", "too many requests just now; wait a minute",
                      headers={"Retry-After": str(int(AccountThrottle.WINDOW_S))})
    return account
