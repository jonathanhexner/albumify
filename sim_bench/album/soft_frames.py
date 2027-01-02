"""Soft photos that have a sharper frame of the same moment (spec-127 R6).

``filter_quality`` keeps a photo whose sharpest region is between the floor (0.1) and ``min_sharpness`` (0.2) as
soft. Before selection, a soft photo is dropped when a sharper frame of the same moment is still in play
(:class:`sim_bench.album.moment_dedup.SameMoment`: similarity >= 0.85 and <= 10 min), so a burst keeps its sharp
frame, and a soft photo that is the only frame of its moment stays. The twin must not be soft itself.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Mapping, Optional, Sequence

import numpy as np

from sim_bench.album.moment_dedup import SameMoment

logger = logging.getLogger(__name__)

__all__ = ["SoftFrames", "SoftInputs", "SoftResult"]


@dataclass(frozen=True)
class SoftInputs:
    soft: Mapping[str, float]                      # soft photo -> its sharpness
    sharpness: Mapping[str, float]                 # photo -> sharpness (the measure filter_quality used)
    candidates: Sequence[str]                      # photos still in play
    embeddings: Mapping[str, np.ndarray]
    taken_at: Mapping[str, Optional[datetime]]


@dataclass
class SoftResult:
    removed: Dict[str, str] = field(default_factory=dict)     # soft photo -> its sharper same-moment frame


class SoftFrames:
    def __init__(self, similarity: float = 0.85, minutes: float = 10.0):
        self.moment = SameMoment(similarity, minutes)

    def calc(self, inputs: SoftInputs) -> SoftResult:
        out = SoftResult()
        sharp = [c for c in inputs.candidates if c not in inputs.soft]
        for photo in (c for c in inputs.candidates if c in inputs.soft):
            twin = self._sharpest_twin(photo, sharp, inputs)
            if twin is not None:
                out.removed[photo] = twin
        logger.info("soft frames: %d soft, %d with a sharper frame of the same moment",
                    sum(c in inputs.soft for c in inputs.candidates), len(out.removed))
        return out

    def _sharpest_twin(self, photo: str, sharp, inputs: SoftInputs):
        """The sharpest not-soft photo of the same moment that is sharper than ``photo``, or None."""
        twins = [(inputs.sharpness.get(s, 0.0), s) for s in sharp
                 if inputs.sharpness.get(s, 0.0) > inputs.soft[photo]
                 and self.moment.score(photo, s, inputs.embeddings, inputs.taken_at) is not None]
        return max(twins)[1] if twins else None
