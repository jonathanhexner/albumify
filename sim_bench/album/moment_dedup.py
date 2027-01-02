"""One frame per moment over all picks (spec-127 R7).

Selection picks per face sub-group, and photos in no scene are judged alone, so frames of one burst that land in
different groups or scenes are all picked (the Slovakia failure finder: 55 of 74 owner drops had a same-moment twin
among the picks). After selection:

    two picks are the same moment  iff  cosine(scene embeddings) >= similarity (0.85)
                                   and  |taken_at a - taken_at b| <= minutes (10; undated: similarity decides)
    picks in chooser order (MomentChooser.key, best first): a pick with a same-moment pick already kept is removed,
    twin_of[removed] = that kept pick (the most similar one); with confident_only, only when the chooser is
    confident the kept frame is better, otherwise both stay

Pure: plain data in. ``SameMoment`` is shared with :mod:`sim_bench.album.soft_frames`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Mapping, Optional, Sequence

import numpy as np

from sim_bench.album.moment_chooser import MomentChooser

logger = logging.getLogger(__name__)

__all__ = ["MomentDedup", "MomentInputs", "MomentResult", "SameMoment"]


class SameMoment:
    def __init__(self, similarity: float = 0.85, minutes: float = 10.0):
        self.similarity, self.minutes = similarity, minutes

    def score(self, a: str, b: str, embeddings: Mapping[str, np.ndarray],
              taken_at: Mapping[str, Optional[datetime]]) -> Optional[float]:
        """Their similarity if ``a`` and ``b`` are the same moment, else None (a missing embedding: None)."""
        ea, eb = embeddings.get(a), embeddings.get(b)
        if ea is None or eb is None:
            return None
        ea, eb = np.asarray(ea, dtype=float), np.asarray(eb, dtype=float)
        norm = np.linalg.norm(ea) * np.linalg.norm(eb)
        sim = float(np.dot(ea, eb) / norm) if norm else 0.0
        if sim < self.similarity:
            return None
        ta, tb = taken_at.get(a), taken_at.get(b)
        if ta is not None and tb is not None and abs((ta - tb).total_seconds()) > self.minutes * 60:
            return None
        return sim


@dataclass(frozen=True)
class MomentInputs:
    picks: Sequence[str]
    embeddings: Mapping[str, np.ndarray]
    taken_at: Mapping[str, Optional[datetime]]
    chooser: MomentChooser


@dataclass
class MomentResult:
    kept: List[str] = field(default_factory=list)              # the picks left, in the input order
    twin_of: Dict[str, str] = field(default_factory=dict)      # removed pick -> the kept pick of its moment
    similarity: Dict[str, float] = field(default_factory=dict)
    spared: List[str] = field(default_factory=list)            # same moment, kept because the choice was unsure


class MomentDedup:
    def __init__(self, similarity: float = 0.85, minutes: float = 10.0, confident_only: bool = False):
        self.moment, self.confident_only = SameMoment(similarity, minutes), confident_only

    def calc(self, inputs: MomentInputs) -> MomentResult:
        out, kept = MomentResult(), []
        for photo in sorted(dict.fromkeys(inputs.picks), key=lambda p: (inputs.chooser.key(p), p), reverse=True):
            twin = self._twin(photo, kept, inputs)
            if twin is None:
                kept.append(photo)
            elif self.confident_only and not inputs.chooser.confident(twin[0], photo):
                kept.append(photo)
                out.spared.append(photo)
            else:
                out.twin_of[photo], out.similarity[photo] = twin
        kept_set = set(kept)
        out.kept = [p for p in dict.fromkeys(inputs.picks) if p in kept_set]
        logger.info("moment dedup: %d picks -> %d (%d removed, %d spared as unsure)", len(set(inputs.picks)),
                    len(out.kept), len(out.twin_of), len(out.spared))
        return out

    def _twin(self, photo: str, kept: List[str], inputs: MomentInputs):
        """(the most similar kept pick of the same moment, similarity), or None."""
        best = None
        for other in kept:
            sim = self.moment.score(photo, other, inputs.embeddings, inputs.taken_at)
            if sim is not None and (best is None or sim > best[1]):
                best = (other, sim)
        return best
