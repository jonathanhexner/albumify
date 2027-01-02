"""A shared bound on the pixels being decoded at once (spec-128 R3, spec-106 AC5: never out of memory).

    budget = PixelBudget(max_pixels=400_000_000)
    with budget.hold(width * height):      # waits while other holders would take the total past max_pixels
        decode ...

The staging read workers decode several originals at once (SIGHTING-172); a decoded photo costs ~3-4 bytes a pixel,
so four 170 MP images at once would need ~2.7 GB of a 4 GB container before any copy is made. Holding its pixels
while decoding keeps the total bounded whatever the upload holds. One photo larger than the whole budget still runs,
alone (it waits until nothing else is held), so a budget never blocks a photo forever. Generic: no domain imports.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Iterator

__all__ = ["PixelBudget"]


class PixelBudget:
    def __init__(self, max_pixels: int):
        if max_pixels < 1:
            raise ValueError(f"max_pixels must be >= 1, got {max_pixels}")
        self.max_pixels = int(max_pixels)
        self._held = 0
        self._peak = 0
        self._free = threading.Condition()

    @property
    def held(self) -> int:
        return self._held

    @property
    def peak(self) -> int:
        """The most pixels held at once so far (what the tests and the staging log check)."""
        return self._peak

    @contextmanager
    def hold(self, pixels: int) -> Iterator[None]:
        pixels = max(0, int(pixels))
        with self._free:
            self._free.wait_for(lambda: self._held == 0 or self._held + pixels <= self.max_pixels)
            self._held += pixels
            self._peak = max(self._peak, self._held)
        try:
            yield
        finally:
            with self._free:
                self._held -= pixels
                self._free.notify_all()
