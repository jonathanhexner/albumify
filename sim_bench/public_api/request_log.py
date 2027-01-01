"""Every public API request logged once at the boundary (spec-120 gate v2): start, end with status and duration,
error; keyed by a fresh request id. One middleware instead of logging in each of the 20 routes.

Logged: the method, the route's template (``/v1/albums/{job_id}``, so no value from the URL), the request id, the
status and the duration. Never the ``Authorization`` header, a body, a query string or a photo's file name.
"""
from __future__ import annotations

import uuid

from fastapi import FastAPI, Request

from sim_bench.utils.boundary_log import log_boundary

__all__ = ["install_boundary_logging", "route_template"]


def route_template(request: Request) -> str:
    """The matched route's path template; ``-`` when no route matched (a 404 or a CORS preflight)."""
    route = request.scope.get("route")
    return getattr(route, "path", "-")


def install_boundary_logging(app: FastAPI) -> None:
    """Add the request-logging middleware to ``app`` (outermost, so it sees every answer including CORS)."""

    @app.middleware("http")
    async def boundary_log(request: Request, call_next):
        request_id = uuid.uuid4().hex[:12]
        with log_boundary(f"request {request.method}", request_id) as notes:
            response = await call_next(request)
            notes["route"], notes["status"] = route_template(request), response.status_code
        return response
