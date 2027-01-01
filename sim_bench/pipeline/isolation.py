"""Parent side of per-step process isolation (spec-104 v1), split from ``PipelineExecutor`` (spec-120 gate v2).

    drain(child, context, deadline)   read the child's queue until its terminal message, relaying progress
    stop(proc)                        terminate, then kill, a hung child
    outcome(child, result, ...)       the terminal message as a StepResult (crash, error, or success applied back)

Generic: imports only the pipeline context and step result types.
"""
from __future__ import annotations

import logging
import pickle
import time
from dataclasses import dataclass
from queue import Empty
from typing import Any, Optional, Tuple

from sim_bench.pipeline.context import PipelineContext

logger = logging.getLogger("sim_bench.pipeline.executor")      # the lines read as the executor's, as before

__all__ = ["Child", "drain", "stop", "crashed_or_failed", "apply_state"]


@dataclass
class Child:
    """A started isolated step: its process, its queue, the step's name and when it started."""
    proc: Any
    queue: Any
    step_name: str
    start_time: float

    def elapsed_ms(self) -> int:
        return int((time.time() - self.start_time) * 1000)


def _relay(child: Child, context: PipelineContext, msg: tuple) -> None:
    if context.on_progress is None:
        return
    try:
        context.on_progress(msg[1], msg[2], msg[3])
    except Exception:
        logger.warning("%s: on_progress relay failed (non-fatal)", child.step_name, exc_info=True)


def drain(child: Child, context: PipelineContext, deadline: Optional[float]) -> Tuple[Optional[tuple], bool]:
    """(the terminal message or None if the child died without one, timed out?). The (possibly large) result must
    be read off the queue before join(), or the child can block on its feeder thread and never exit; the
    wall-clock ``deadline`` means a hung child can never hang the parent forever."""
    while True:
        if deadline is not None and time.time() > deadline:
            return None, True
        try:
            msg = child.queue.get(timeout=0.2)
        except Empty:
            if not child.proc.is_alive():
                return None, False
            continue
        if msg[0] != "progress":
            return msg, False
        _relay(child, context, msg)


def stop(proc: Any) -> None:
    """SIGTERM the hung child; SIGKILL if it ignored terminate."""
    proc.terminate()
    proc.join(timeout=5)
    if proc.is_alive():
        proc.kill()
        proc.join(timeout=5)


def crashed_or_failed(child: Child, result: Optional[tuple], duration_ms: int) -> Optional[str]:
    """The error message when the child crashed (no terminal message) or failed; None on success."""
    if result is None:
        # child died without shipping a result -> crash / OOM. Parent lives.
        logger.error("%s: isolated step crashed (exitcode=%s) after %dms — likely OOM/segfault",
                     child.step_name, child.proc.exitcode, duration_ms)
        return f"isolated step crashed (exitcode={child.proc.exitcode})"
    if result[0] == "error":
        logger.error("%s: failed in isolated child after %dms: %s\n%s",
                     child.step_name, duration_ms, result[1], result[2])
        return result[1]
    return None


def apply_state(context: PipelineContext, payload: bytes) -> None:
    """The child's mutated context (pickled bytes: the worker pickled it so a non-picklable produce fails cleanly
    there) applied back onto the parent's, keeping the parent-only ``on_progress`` callback."""
    new_state = pickle.loads(payload)
    saved_cb = context.on_progress
    context.__dict__.update(new_state)
    context.on_progress = saved_cb
