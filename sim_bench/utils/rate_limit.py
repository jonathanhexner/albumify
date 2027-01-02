"""A sliding-window rate limit per key, in memory (spec-123 R6). Generic: imports no domain code.

    limiter = RateLimiter(limit=120, window_s=60)
    if not limiter.allow(key):      # the 121st call for ``key`` within 60 s
        ...                         # refuse (429)

Each key keeps the times of its allowed calls inside the window; a refused call is not recorded, so a caller that
waits gets through again. Keys whose calls all left the window are dropped on the way, so memory stays bounded by
the keys active in the last window. Per process: several processes each allow ``limit``. Thread-safe.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Callable, Deque, Dict

__all__ = ["RateLimiter"]

_SWEEP_EVERY = 1000                  # calls between sweeps of idle keys


class RateLimiter:
    def __init__(self, limit: int, window_s: float, *, clock: Callable[[], float] = time.monotonic):
        if limit < 1 or window_s <= 0:
            raise ValueError(f"limit must be >= 1 and window_s > 0, got {limit}, {window_s}")
        self.limit, self.window_s = limit, window_s
        self._clock = clock
        self._calls: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()
        self._since_sweep = 0

    def allow(self, key: str) -> bool:
        """Record one call for ``key`` and return True, or return False when ``key`` already has ``limit`` calls in
        the last ``window_s`` seconds."""
        now = self._clock()
        with self._lock:
            self._sweep(now)
            calls = self._calls.setdefault(key, deque())
            while calls and calls[0] <= now - self.window_s:
                calls.popleft()
            if len(calls) >= self.limit:
                return False
            calls.append(now)
            return True

    def _sweep(self, now: float) -> None:
        self._since_sweep += 1
        if self._since_sweep < _SWEEP_EVERY:
            return
        self._since_sweep = 0
        idle = [k for k, calls in self._calls.items() if not calls or calls[-1] <= now - self.window_s]
        for k in idle:
            del self._calls[k]
