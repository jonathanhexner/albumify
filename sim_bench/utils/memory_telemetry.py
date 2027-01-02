"""Memory telemetry for pipeline runs (SIGHTING-168): one log line per step, and a start guard for local runs.

    StepMemoryProbe()            ``with`` around one step: samples the process RSS in a thread, so ``peak_rss_mb``
                                 is the step's own peak (the OS only keeps a lifetime peak, which never resets)
    take_snapshot()              now: process RSS and lifetime peak, system available memory, free commit
    check_commit_floor(floor)    raise ``LowCommitError`` when free commit is below the floor (local runs only)

"Free commit" is the memory Windows can still promise (commit limit minus commit charge: RAM + page file). A native
allocation past it fails and crashed local runs with no traceback (0xC0000005). It is read on Windows only; other
systems report None (Linux overcommits, so its commit numbers do not predict a failure) and the guard is skipped.
Generic: imports nothing from the pipeline or any domain package.
"""
from __future__ import annotations

import logging
import os
import sys
import threading
from dataclasses import dataclass
from typing import Optional

import psutil

logger = logging.getLogger(__name__)

__all__ = ["MemorySnapshot", "StepMemoryProbe", "take_snapshot", "check_commit_floor", "commit_free_mb",
           "LowCommitError", "MIN_FREE_COMMIT_ENV", "DEFAULT_MIN_FREE_COMMIT_GB"]

MB = 1024 * 1024
MIN_FREE_COMMIT_ENV = "ALBUMIFY_MIN_FREE_COMMIT_GB"
DEFAULT_MIN_FREE_COMMIT_GB = 6.0
SAMPLE_S = 0.5


@dataclass(frozen=True)
class MemorySnapshot:
    rss_mb: float
    lifetime_peak_rss_mb: Optional[float]
    available_mb: float
    commit_free_mb: Optional[float]


def _windows_commit_free_bytes() -> Optional[int]:
    """``ullAvailPageFile`` of GlobalMemoryStatusEx: the commit Windows can still grant."""
    import ctypes
    from ctypes import wintypes

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return int(status.ullAvailPageFile)


def commit_free_mb() -> Optional[float]:
    """Free commit in MB on Windows; None elsewhere or if it cannot be read."""
    if sys.platform != "win32":
        return None
    try:
        free = _windows_commit_free_bytes()
    except (OSError, AttributeError, ValueError) as e:
        logger.debug("free commit not readable (%s)", type(e).__name__)
        return None
    return free / MB if free is not None else None


def _lifetime_peak_mb(info) -> Optional[float]:
    """The process's peak RSS since it started: ``peak_wset`` on Windows, ``ru_maxrss`` (KB) on Linux."""
    peak = getattr(info, "peak_wset", None)
    if peak is not None:
        return peak / MB
    try:
        import resource
    except ImportError:
        return None
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def take_snapshot() -> MemorySnapshot:
    info = psutil.Process().memory_info()
    return MemorySnapshot(rss_mb=info.rss / MB, lifetime_peak_rss_mb=_lifetime_peak_mb(info),
                          available_mb=psutil.virtual_memory().available / MB, commit_free_mb=commit_free_mb())


def _gb(mb: Optional[float]) -> str:
    return "n/a" if mb is None else f"{mb / 1024:.1f} GB"


class StepMemoryProbe:
    """``with StepMemoryProbe() as p: run()`` then ``p.peak_rss_mb`` and ``p.line(step)``. Never raises: a probe
    that cannot read memory logs at debug and reports what it has (telemetry must not stop a run)."""

    def __init__(self, interval_s: float = SAMPLE_S):
        self.interval_s = interval_s
        self.peak_rss_mb: Optional[float] = None
        self.end: Optional[MemorySnapshot] = None
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._proc = None

    def _sample(self) -> None:
        try:
            rss = self._proc.memory_info().rss / MB
        except (psutil.Error, OSError) as e:
            logger.debug("RSS sample failed (%s)", type(e).__name__)
            return
        self.peak_rss_mb = rss if self.peak_rss_mb is None else max(self.peak_rss_mb, rss)

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            self._sample()

    def __enter__(self) -> "StepMemoryProbe":
        try:
            self._proc = psutil.Process()
        except (psutil.Error, OSError) as e:
            logger.debug("memory probe off (%s)", type(e).__name__)
            return self
        self._sample()
        self._thread = threading.Thread(target=self._loop, name="step-memory", daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=self.interval_s + 1)
        if self._proc is None:
            return
        self._sample()
        try:
            self.end = take_snapshot()
        except (psutil.Error, OSError) as e:
            logger.debug("memory snapshot failed (%s)", type(e).__name__)

    def line(self, step: str) -> str:
        """``memory after triage_content: rss 3.1 GB, step peak 5.2 GB, process peak 5.4 GB, available 9.8 GB,
        free commit 4.2 GB`` (isolated steps run in a child: the parent's numbers leave out the child's)."""
        e = self.end
        if e is None:
            return f"memory after {step}: not measured"
        return (f"memory after {step}: rss {_gb(e.rss_mb)}, step peak {_gb(self.peak_rss_mb)}, "
                f"process peak {_gb(e.lifetime_peak_rss_mb)}, available {_gb(e.available_mb)}, "
                f"free commit {_gb(e.commit_free_mb)}")


class LowCommitError(RuntimeError):
    """A local run refused at start: too little free commit for the models to load."""


def min_free_commit_gb() -> float:
    """The floor: ``ALBUMIFY_MIN_FREE_COMMIT_GB`` if set (0 turns the guard off), else 6 GB."""
    raw = os.environ.get(MIN_FREE_COMMIT_ENV, "").strip()
    return float(raw) if raw else DEFAULT_MIN_FREE_COMMIT_GB


def check_commit_floor(floor_gb: Optional[float] = None) -> None:
    """Raise ``LowCommitError`` naming the numbers when free commit is below ``floor_gb`` (default: the env
    floor). Skipped where free commit cannot be read."""
    floor = min_free_commit_gb() if floor_gb is None else floor_gb
    free = commit_free_mb()
    if floor <= 0 or free is None:
        return
    if free / 1024 < floor:
        raise LowCommitError(
            f"not started: free commit is {free / 1024:.1f} GB, below the {floor:.1f} GB floor for a local run "
            f"(available memory {psutil.virtual_memory().available / MB / 1024:.1f} GB). Close programs or "
            f"reboot, or set {MIN_FREE_COMMIT_ENV} to change the floor.")
    logger.info("memory at start: free commit %.1f GB (floor %.1f GB)", free / 1024, floor)
