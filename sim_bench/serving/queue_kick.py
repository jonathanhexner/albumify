"""Wake the public job queue (spec-120 R9, SIGHTING-164).

The queue is started by events, not a clock: a clock that asks Neon every 30 s keeps Neon awake (it only sleeps after
5 min with no queries) and used up the free compute quota with no users. So whoever queues a job kicks the watcher:

    UploadService.complete -> job queued -> kick() -> Modal ``watch_queue`` (spawned, not awaited)

A kick never fails the caller: if Modal can't be reached, the job stays queued and the daily ``sweep_queue`` starts
it. ``modal`` is imported lazily: the API must start without Modal installed or logged in.
"""
from __future__ import annotations

import logging
from typing import Protocol

logger = logging.getLogger(__name__)

__all__ = ["QueueKick", "ModalQueueKick", "NoKick", "CPU_APP_NAME", "WATCH_FUNCTION"]

CPU_APP_NAME = "albumify-curator-cpu"
WATCH_FUNCTION = "watch_queue"


class QueueKick(Protocol):
    def kick(self) -> None:
        """Make sure a queue watcher runs soon. Never raises."""


class ModalQueueKick:
    """Spawns ``watch_queue`` on the DEPLOYED cpu app, by name. Its ``max_containers=1`` means a kick while a
    watcher already runs just waits its turn, ticks once and exits."""

    def __init__(self, app_name: str = CPU_APP_NAME, function: str = WATCH_FUNCTION):
        self.app_name, self.function = app_name, function

    def kick(self) -> None:
        try:
            import modal

            call = modal.Function.from_name(self.app_name, self.function).spawn()
            logger.info("queue kicked: %s.%s, call %s", self.app_name, self.function, call.object_id)
        except Exception as e:
            logger.warning("queue kick failed (%s: %s); the daily sweep will start the job",
                           type(e).__name__, e)


class NoKick:
    """Counts kicks and starts nothing: tests, and local runs where the owner starts jobs by hand."""

    def __init__(self):
        self.kicks = 0

    def kick(self) -> None:
        self.kicks += 1
