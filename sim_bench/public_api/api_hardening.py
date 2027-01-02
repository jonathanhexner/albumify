"""Hardening of the public API's answers (spec-128 R8): what every answer says, whether the docs are served, and how
many requests one signed-in account may make.

    install_api_hardening(app)   every answer: ``X-Content-Type-Options: nosniff``, ``Referrer-Policy: no-referrer``,
                                 a CSP that lets nothing load or frame a JSON answer; ``/v1/`` answers also
                                 ``Cache-Control: no-store`` (they are private: no browser or proxy keeps them)
    docs_urls()                  FastAPI's docs, redoc and OpenAPI addresses: all None (not served) unless
                                 ``ALBUMIFY_API_DOCS=1``; the website's contract is exported from the code
                                 (``scripts/export_web_contract.py``), never fetched from the live API
    AccountThrottle              at most ``Limits.account_requests_per_minute`` requests a minute per signed-in
                                 account (429 ``too_many_requests`` after), in memory per API container

A header a route set itself (e.g. the share routes' ``Cache-Control``) is kept.
"""
from __future__ import annotations

import logging
import os
from typing import Dict, Optional

from fastapi import FastAPI, Request

from sim_bench.utils.rate_limit import RateLimiter

logger = logging.getLogger(__name__)

__all__ = ["install_api_hardening", "docs_urls", "AccountThrottle", "DOCS_ENV", "BASE_HEADERS", "PRIVATE_PREFIX"]

DOCS_ENV = "ALBUMIFY_API_DOCS"
PRIVATE_PREFIX = "/v1/"
BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}
PRIVATE_HEADERS = {"Cache-Control": "no-store"}


def docs_urls() -> Dict[str, Optional[str]]:
    """``create_app``'s FastAPI keyword arguments for the docs: served only with ``ALBUMIFY_API_DOCS=1``."""
    if os.environ.get(DOCS_ENV) == "1":
        return {"docs_url": "/docs", "redoc_url": "/redoc", "openapi_url": "/openapi.json"}
    return {"docs_url": None, "redoc_url": None, "openapi_url": None}


def install_api_hardening(app: FastAPI) -> None:
    """Add the headers middleware to ``app``."""

    @app.middleware("http")
    async def hardening_headers(request: Request, call_next):
        response = await call_next(request)
        wanted = dict(BASE_HEADERS)
        if request.url.path.startswith(PRIVATE_PREFIX):
            wanted.update(PRIVATE_HEADERS)
        for name, value in wanted.items():
            response.headers.setdefault(name, value)
        return response


class AccountThrottle:
    """Requests per signed-in account per minute (``allow(account_id)``); over it, the caller answers 429."""

    WINDOW_S = 60.0

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._limiter = RateLimiter(per_minute, self.WINDOW_S)

    def allow(self, account_id: str) -> bool:
        if self._limiter.allow(account_id):
            return True
        logger.warning("account %s over %d requests a minute", account_id, self.per_minute)
        return False
