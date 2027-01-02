"""One way to log a boundary: an API request, a Modal function, a job handler (spec-120 gate v2, spec-126 F2).

    with log_boundary("job", job_id) as notes:
        ...
        notes["status"] = 200          # optional, added to the end line

logs ``<kind> <id> start``, then ``<kind> <id> end <ms> ms [k=v ...]`` or, when the block raises,
``<kind> <id> error <ExceptionType> after <ms> ms`` and the exception goes on unchanged. Only the kind, the id, the
duration, the exception's type and the notes the caller adds are logged: never the exception's message, which may
carry a path, a photo's file name or a token. Generic: imports no domain code.
"""
from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Dict, Iterator, Optional

__all__ = ["log_boundary", "BOUNDARY_LOGGER"]

BOUNDARY_LOGGER = "sim_bench.boundary"
_logger = logging.getLogger(BOUNDARY_LOGGER)


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def _notes(notes: Dict[str, object]) -> str:
    return "".join(f" {key}={value}" for key, value in notes.items())


@contextmanager
def log_boundary(kind: str, boundary_id: object,
                 log: Optional[logging.Logger] = None) -> Iterator[Dict[str, object]]:
    """Start, end (with duration) and error lines for one boundary call; yields a dict of notes for the end line."""
    log = log or _logger
    notes: Dict[str, object] = {}
    start = time.perf_counter()
    log.info("%s %s start", kind, boundary_id)
    try:
        yield notes
    except BaseException as e:                  # logged and re-raised: the caller's handling is unchanged
        log.error("%s %s error %s after %d ms", kind, boundary_id, type(e).__name__, _ms(start))
        raise
    log.info("%s %s end %d ms%s", kind, boundary_id, _ms(start), _notes(notes))
