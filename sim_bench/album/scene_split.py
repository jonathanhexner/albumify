"""Split scenes at long time gaps (spec-118 W7, R13; SIGHTING-161).

Scenes come from HDBSCAN on image embeddings only, so look-alike views from different days (a hotel room,
a mountain ridge) join one scene. A scene should be one place and time, so after clustering each scene is
cut wherever two consecutive photos (by capture time) are more than ``max_gap_hours`` apart:

    scene 5:  a 09:00  b 09:12  c 10:00  |  gap 254 h  |  d Aug 29 09:00  e 09:06
              -> scene 5 = {a, b, c}       new scene = {d, e}

Rules: the earliest run keeps the scene's id and its undated photos (no capture time: left where HDBSCAN put
them); later runs get new ids above every existing id; a run smaller than ``min_scene_size`` becomes noise
(-1, "in no scene", judged alone, SIGHTING-146). Noise is never touched. Pure: plain data in, labels out.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Mapping, Optional, Tuple

from sim_bench.pipeline.clustering_labels import NOISE_LABEL, is_noise

logger = logging.getLogger(__name__)

__all__ = ["SceneSplit", "SplitInputs", "SplitResult"]


@dataclass(frozen=True)
class SplitInputs:
    labels: Mapping[str, int]                    # photo -> scene id from clustering (-1 = noise)
    taken_at: Mapping[str, Optional[datetime]]   # photo -> capture time; missing or None = undated


@dataclass(frozen=True)
class SplitResult:
    labels: Dict[str, int]                       # photo -> scene id after splitting
    n_splits: int                                # cuts made (a scene cut into 3 counts 2)
    n_to_noise: int                              # photos moved to -1 as a run of their own


class SceneSplit:
    def __init__(self, max_gap_hours: float = 3.0, min_scene_size: int = 2):
        if max_gap_hours <= 0:
            raise ValueError(f"max_gap_hours must be > 0, got {max_gap_hours}")
        self.max_gap_hours = max_gap_hours
        self.min_scene_size = min_scene_size

    def calc(self, inputs: SplitInputs) -> SplitResult:
        labels = dict(inputs.labels)
        members: Dict[int, List[str]] = {}
        for photo, scene in labels.items():
            if not is_noise(scene):
                members.setdefault(int(scene), []).append(photo)
        next_id = max((s for s in members), default=-1) + 1
        n_splits = n_to_noise = 0
        for scene in sorted(members):
            runs = self._runs(members[scene], inputs.taken_at)
            if len(runs) < 2:
                continue
            n_splits += len(runs) - 1
            next_id, moved = self._relabel(runs, labels, next_id)
            n_to_noise += moved
        if n_splits:
            logger.info("scene split: %d cut(s) at gaps over %.1f h, %d photo(s) left as a scene of one -> noise",
                        n_splits, self.max_gap_hours, n_to_noise)
        return SplitResult(labels=labels, n_splits=n_splits, n_to_noise=n_to_noise)

    def _relabel(self, runs: List[List[str]], labels: Dict[str, int], next_id: int) -> Tuple[int, int]:
        """A split scene's runs relabelled in ``labels``: the first keeps the scene id (and its undated photos),
        each later run a new id, a run under ``min_scene_size`` goes to noise. Returns (next free id, photos to
        noise)."""
        n_to_noise = 0
        for run in runs[1:]:
            new_id = next_id if len(run) >= self.min_scene_size else NOISE_LABEL
            if new_id == next_id:
                next_id += 1
            else:
                n_to_noise += len(run)
            for photo in run:
                labels[photo] = new_id
        first = runs[0]
        if len(first) < self.min_scene_size:
            n_to_noise += len(first)
            for photo in first:
                labels[photo] = NOISE_LABEL
        return next_id, n_to_noise

    def _runs(self, photos: List[str], taken_at: Mapping[str, Optional[datetime]]) -> List[List[str]]:
        """Dated photos in time order cut at gaps; undated photos join the first run."""
        dated = sorted((p for p in photos if taken_at.get(p) is not None), key=lambda p: (taken_at[p], p))
        undated = sorted(p for p in photos if taken_at.get(p) is None)
        runs: List[List[str]] = []
        for p in dated:
            if runs and (taken_at[p] - taken_at[runs[-1][-1]]).total_seconds() <= self.max_gap_hours * 3600:
                runs[-1].append(p)
            else:
                runs.append([p])
        if not runs:
            return [undated]
        runs[0].extend(undated)
        return runs
