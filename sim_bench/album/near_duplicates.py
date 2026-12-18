"""Find the pick each unpicked photo duplicates, if any (spec-118 W7, R14; SIGHTING-162).

The album said "near-duplicate" for every unpicked photo that shared a scene with a pick, with all the
scene's picks as winners. A near-duplicate must instead be a weaker shot of the same moment as ONE pick:

    photo d (not picked, scene s)  ->  candidates = picks of scene s
        keep a candidate if  cosine(scene embedding d, pick) >= threshold     (select_best's 0.85)
                        and  |taken_at d - taken_at pick| <= max_minutes        (10; skipped if either is undated)
        near_dup_of[d] = the most similar kept candidate (ties: pick id)

Photos in no scene (-1) or without a label are never near-duplicates (SIGHTING-146). Pure: plain data in.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Mapping, Optional, Sequence

import numpy as np

from sim_bench.pipeline.clustering_labels import is_noise

logger = logging.getLogger(__name__)

__all__ = ["NearDuplicates", "NearDupInputs", "NearDupResult"]


@dataclass(frozen=True)
class NearDupInputs:
    labels: Mapping[str, int]                    # photo -> scene id (-1 = in no scene)
    picks: Sequence[str]                         # the photos selected
    embeddings: Mapping[str, np.ndarray]         # photo -> scene embedding
    taken_at: Mapping[str, Optional[datetime]]   # photo -> capture time; missing or None = undated


@dataclass(frozen=True)
class NearDupResult:
    near_dup_of: Dict[str, str]                  # unpicked photo -> the one pick it duplicates
    similarity: Dict[str, float]                 # unpicked photo -> cosine similarity to that pick


class NearDuplicates:
    def __init__(self, threshold: float = 0.85, max_minutes: float = 10.0):
        self.threshold = threshold
        self.max_minutes = max_minutes

    def calc(self, inputs: NearDupInputs) -> NearDupResult:
        picked = set(inputs.picks)
        picks_by_scene: Dict[int, list] = {}
        for p in sorted(picked):
            scene = inputs.labels.get(p)
            if scene is not None and not is_noise(scene):
                picks_by_scene.setdefault(int(scene), []).append(p)

        near_dup_of: Dict[str, str] = {}
        similarity: Dict[str, float] = {}
        for photo, scene in inputs.labels.items():
            if photo in picked or scene is None or is_noise(scene):
                continue
            best = self._best_match(photo, picks_by_scene.get(int(scene), []), inputs)
            if best is not None:
                near_dup_of[photo], similarity[photo] = best
        logger.info("near-duplicates: %d of %d unpicked scene photos (threshold %.2f, %.0f min)",
                    len(near_dup_of), sum(1 for p, s in inputs.labels.items()
                                          if p not in picked and s is not None and not is_noise(s)),
                    self.threshold, self.max_minutes)
        return NearDupResult(near_dup_of=near_dup_of, similarity=similarity)

    def _best_match(self, photo: str, candidates: list, inputs: NearDupInputs):
        best = None
        for pick in candidates:
            sim = _cosine(inputs.embeddings.get(photo), inputs.embeddings.get(pick))
            if sim is None or sim < self.threshold or not self._close_in_time(photo, pick, inputs.taken_at):
                continue
            if best is None or sim > best[1]:
                best = (pick, sim)
        return best

    def _close_in_time(self, a: str, b: str, taken_at: Mapping[str, Optional[datetime]]) -> bool:
        ta, tb = taken_at.get(a), taken_at.get(b)
        if ta is None or tb is None:
            return True                  # undated: the time window cannot be checked; similarity decides
        return abs((ta - tb).total_seconds()) <= self.max_minutes * 60


def _cosine(a: Optional[np.ndarray], b: Optional[np.ndarray]) -> Optional[float]:
    if a is None or b is None:
        return None
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return None
    return float(np.dot(a, b) / (na * nb))
