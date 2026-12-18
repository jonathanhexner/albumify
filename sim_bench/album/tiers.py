"""Rank an album's picks across scenes and cut Best N (spec-118 W1, R1 R2 R6).

Pure: plain picks in, a ranking out. The album API (spec-118 W2) and the public API (spec-120
``PublicAlbumRepo``) both build ``TierInputs`` from stored rows, so old runs rank without a re-run.

    rank    composite score, highest first; ties -> earlier capture time, then photo id; no score last
    Best N  walk the ranking, take a pick while its scene has fewer than ``max_per_scene`` in the cut;
            if that leaves fewer than N, fill with the skipped picks in rank order (N is always reached
            when there are N picks). A photo in no scene (-1) is its own scene.
"""
from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple, Union

from sim_bench.pipeline.clustering_labels import is_noise

logger = logging.getLogger(__name__)

__all__ = ["AlbumTiers", "TierInputs", "TierPick", "TierResult"]

SceneKey = Union[int, Tuple[str, str]]


@dataclass(frozen=True)
class TierPick:
    photo_id: str
    score: Optional[float]          # composite score; None ranks last
    scene: int                      # canonical scene id; -1 = in no scene
    taken_at: Optional[str] = None  # ISO capture time; breaks score ties (earlier first)


@dataclass(frozen=True)
class TierInputs:
    picks: Sequence[TierPick]
    top: Optional[int] = None       # Best N; None = every pick, ranked


@dataclass(frozen=True)
class TierResult:
    ranked: List[TierPick]          # every pick, in rank order
    best: List[TierPick]            # the Best N cut, in rank order (== ranked when top is None)
    n_scenes: int                   # distinct scenes in ``best`` (each no-scene photo counts once)
    short: bool                     # fewer picks than N: ``best`` is all of them ("all 7 picks")


class AlbumTiers:
    def __init__(self, max_per_scene: int = 2):
        if max_per_scene < 1:
            raise ValueError(f"max_per_scene must be >= 1, got {max_per_scene}")
        self.max_per_scene = max_per_scene

    def calc(self, inputs: TierInputs) -> TierResult:
        ranked = self.rank(inputs.picks)
        top = inputs.top
        if top is None:
            return TierResult(ranked=ranked, best=list(ranked), n_scenes=self._n_scenes(ranked), short=False)
        if top < 1:
            raise ValueError(f"top must be >= 1, got {top}")
        best = self._cut(ranked, top)
        logger.debug("Best %d: %d picks from %d scenes (of %d picks)", top, len(best), self._n_scenes(best),
                     len(ranked))
        return TierResult(ranked=ranked, best=best, n_scenes=self._n_scenes(best), short=len(ranked) < top)

    @staticmethod
    def rank(picks: Sequence[TierPick]) -> List[TierPick]:
        def key(p: TierPick):
            return (p.score is None, -(p.score or 0.0), p.taken_at is None, p.taken_at or "", p.photo_id)

        return sorted(picks, key=key)

    def _cut(self, ranked: List[TierPick], top: int) -> List[TierPick]:
        per_scene: Counter = Counter()
        chosen: List[int] = []
        skipped: List[int] = []
        for i, p in enumerate(ranked):
            if len(chosen) >= top:
                break
            scene = _scene_key(p)
            if per_scene[scene] < self.max_per_scene:
                per_scene[scene] += 1
                chosen.append(i)
            else:
                skipped.append(i)
        # short of N only when the walk saw every pick: fill with the capped-out ones, by score
        chosen.extend(skipped[: top - len(chosen)])
        return [ranked[i] for i in sorted(chosen)]

    @staticmethod
    def _n_scenes(picks: Sequence[TierPick]) -> int:
        return len({_scene_key(p) for p in picks})


def _scene_key(p: TierPick) -> SceneKey:
    return ("own", p.photo_id) if is_noise(p.scene) else int(p.scene)
