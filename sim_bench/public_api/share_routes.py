"""The share routes (spec-123): the owner's link, and what anyone with the link may read, without an account.

    GET    /v1/albums/{id}/share     the album's link (``active`` false = none); 404 not the account's album
    PUT    /v1/albums/{id}/share     make it (a new token) or change its size, expiry, people, hidden photos (no
                                     ``expires_in_days`` = keep the link's end); 409 the album is being made or
                                     failed, or the account is deleted; 422 a setting not offered
    DELETE /v1/albums/{id}/share     turn it off at once (204, also when there was none)
    POST   /v1/shared/album {token}            the album the link shows (``SharedAlbumOut``), no sign-in
    POST   /v1/shared/save  {token, n}         a link that downloads the link's n-th photo, named by its date

The token travels in the body, never in a URL, so no request log holds it; logs name a link by its token tag
(``shares.token_tag``). A link that is off, expired, unknown or malformed, or whose album or account is deleted,
answers 404 ``link_off``, the same every time. Limits (``Limits.share_*``, in memory per process): each link at
most ``share_reads_per_window`` reads per ``share_window_s``; each caller at most ``share_misses_per_window`` misses
(429 after). Every answer of these routes says not to index, cache or send a referrer (``SHARE_HEADERS``).

spec-128 R9 (spec-123 F1): the website's server calls these routes, so the caller's address is the site's. The site
forwards the viewer's address in ``VIEWER_HEADER`` with the shared key in ``SITE_KEY_HEADER``; the address is used
only when that key equals ``$ALBUMIFY_SITE_KEY`` (no key set: the caller's own address, as before).
"""
from __future__ import annotations

import hmac
import logging
import os
from datetime import datetime, timedelta
from typing import Callable, Optional, Tuple

from fastapi import APIRouter, Depends, FastAPI, Request, Response

from sim_bench.control.models import Account
from sim_bench.public_api.errors import Refusal, answers, found, share_answers
from sim_bench.public_api.schemas import SaveLinkOut
from sim_bench.public_api.share_schemas import SharedAlbumOut, SharedOpenIn, SharedSaveIn, ShareIn, ShareOut
from sim_bench.public_api.shared_view import SharedAlbumReader, SharedAlbumView, saved_name
from sim_bench.public_api.shares import ShareLinks, ShareSettings, ShareTarget, token_tag
from sim_bench.storage.object_store import ObjectStore, job_key
from sim_bench.utils.boundary_log import log_boundary
from sim_bench.utils.rate_limit import RateLimiter

logger = logging.getLogger(__name__)

__all__ = ["install_share_routes", "SHARE_HEADERS", "SHARED_PREFIX", "SITE_KEY_ENV", "SITE_KEY_HEADER",
           "VIEWER_HEADER", "caller"]

SHARED_PREFIX = "/v1/shared/"
SHARE_HEADERS = {"X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}

SITE_KEY_ENV = "ALBUMIFY_SITE_KEY"
SITE_KEY_HEADER, VIEWER_HEADER = "X-Albumify-Site-Key", "X-Albumify-Viewer"
MAX_ADDRESS = 64                     # an IPv6 address with a zone fits; anything longer is not an address

CurrentAccount = Callable[..., Account]
LinkStore = Callable[[Request], ObjectStore]


def _is_share_path(path: str) -> bool:
    return path.startswith(SHARED_PREFIX) or path.endswith("/share")


def install_share_routes(app: FastAPI, current_account: CurrentAccount, link_store: LinkStore) -> None:
    """Add the share routes, their services (on ``app.state``, from the app's database, album reads, limits and
    clock) and the no-index headers to ``app``. ``link_store(request)``: the store that signs photo links."""
    st, lim = app.state, app.state.limits
    st.shares = ShareLinks(st.accounts.db, lim, clock=st.clock)
    st.shared_reader = SharedAlbumReader(st.albums, st.accounts.db.read_session)
    st.share_reads = RateLimiter(lim.share_reads_per_window, lim.share_window_s)
    st.share_misses = RateLimiter(lim.share_misses_per_window, lim.share_window_s)
    st.share_link_store = link_store

    @app.middleware("http")
    async def share_headers(request: Request, call_next):
        response = await call_next(request)
        if _is_share_path(request.url.path):
            response.headers.update(SHARE_HEADERS)
        return response

    app.include_router(_owner_router(current_account))
    app.include_router(_viewer_router())


def _owner_router(current_account: CurrentAccount) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/albums/{job_id}/share", response_model=ShareOut)
    def get_share(job_id: str, request: Request, account: Account = Depends(current_account)):
        with log_boundary("share get", job_id) as notes:
            state = found(request.app.state.shares.get(account.id, job_id))
            notes["active"] = state.active
        return ShareOut.of(state)

    @router.put("/v1/albums/{job_id}/share", response_model=ShareOut)
    def put_share(job_id: str, body: ShareIn, request: Request, account: Account = Depends(current_account)):
        settings = ShareSettings(best=body.best, expires_in_days=body.expires_in_days, people=body.people,
                                 hidden=tuple(body.hidden), keep_expiry="expires_in_days" not in body.model_fields_set)
        with log_boundary("share put", job_id) as notes:
            with answers(request.app.state.albums.wording), share_answers():
                state = found(request.app.state.shares.put(account, job_id, settings))
            notes["best"], notes["hidden"] = state.best, len(state.hidden)
        return ShareOut.of(state)

    @router.delete("/v1/albums/{job_id}/share", status_code=204)
    def delete_share(job_id: str, request: Request, account: Account = Depends(current_account)):
        with log_boundary("share delete", job_id):
            found(request.app.state.shares.revoke(account.id, job_id))
        return Response(status_code=204)

    return router


def _viewer_router() -> APIRouter:
    router = APIRouter()

    @router.post("/v1/shared/album", response_model=SharedAlbumOut)
    def open_shared(body: SharedOpenIn, request: Request):
        with log_boundary("share open", token_tag(body.token)) as notes:
            target, view = _open(request, body.token)
            sign, links_expire_at = _signer(request)
            notes["photos"], notes["people"] = len(view.photos), len(view.people)
        return SharedAlbumOut.of(view, lambda key: sign(target.job_id, key), target.expires_at, links_expire_at)

    @router.post("/v1/shared/save", response_model=SaveLinkOut)
    def save_shared(body: SharedSaveIn, request: Request):
        with log_boundary("share save", token_tag(body.token)) as notes:
            target, view = _open(request, body.token)
            photo = view.photo(body.n)
            key = (photo.view_key or photo.display_key) if photo is not None else None
            if key is None:
                raise Refusal(404, "not_found", "no such photo in this link")
            seconds, expires_at = _link_time(request)
            name = saved_name(photo)
            url = request.app.state.share_link_store(request).presigned_get(job_key(target.job_id, key), seconds,
                                                                            download_as=name)
            notes["n"] = body.n
        return SaveLinkOut(url=url, filename=name, expires_at=expires_at)

    return router


def caller(request: Request) -> str:
    """Who asked, for the miss limit: the viewer's address the site forwarded when the site key matches, else the
    connecting address."""
    own = request.client.host if request.client else "-"
    key, viewer = os.environ.get(SITE_KEY_ENV, ""), request.headers.get(VIEWER_HEADER, "").strip()
    sent = request.headers.get(SITE_KEY_HEADER, "")
    if key and viewer and len(viewer) <= MAX_ADDRESS and hmac.compare_digest(sent.encode(), key.encode()):
        return viewer
    return own


def _open(request: Request, token: str) -> Tuple[ShareTarget, SharedAlbumView]:
    """The link's target and what it shows; 404 ``link_off`` for every ended or unknown link, 429 over a limit."""
    st = request.app.state
    target = st.shares.resolve(token)
    if target is None:
        if not st.share_misses.allow(caller(request)):
            raise Refusal(429, "too_many_requests", "too many links that do not open; wait a minute",
                          headers={"Retry-After": str(int(st.limits.share_window_s))})
        raise Refusal(404, "link_off", "this link is turned off or has ended")
    if not st.share_reads.allow(target.tag):
        logger.warning("share link %s over %d reads in %ds", target.tag, st.limits.share_reads_per_window,
                       int(st.limits.share_window_s))
        raise Refusal(429, "too_many_requests", "this link was opened too often just now; wait a minute",
                      headers={"Retry-After": str(int(st.limits.share_window_s))})
    view = st.shared_reader.calc(target)
    if view is None:
        raise Refusal(404, "link_off", "this link is turned off or has ended")
    return target, view


def _link_time(request: Request) -> Tuple[int, datetime]:
    seconds = int(request.app.state.limits.share_link_minutes * 60)
    return seconds, request.app.state.clock() + timedelta(seconds=seconds)


def _signer(request: Request) -> Tuple[Callable[[str, Optional[str]], Optional[str]], datetime]:
    """``sign(job_id, key) -> url or None`` for ``share_link_minutes`` and when those links expire."""
    seconds, expires_at = _link_time(request)
    store = request.app.state.share_link_store(request)

    def sign(job_id: str, key: Optional[str]) -> Optional[str]:
        return store.presigned_get(job_key(job_id, key), seconds) if key else None

    return sign, expires_at
