"""Per-photo technical quality for the pipeline's ``score_iqa`` step (SIGHTING-170).

    PhotoQualityScorer().calc(ScoreInputs(paths))   -> ScoreResult(scores, unscored)

``scores[path]`` = ``{"iqa", "sharpness", "noise"}`` from :class:`RuleBasedQuality`. A photo that cannot be read
(not an image, truncated, a format PIL cannot open) is listed in ``unscored`` and gets no score at all: never 0.0,
which ``filter_quality`` would read as "blurry" and remove. Logs carry counts only, never photo names.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

from PIL import Image

logger = logging.getLogger(__name__)

__all__ = ["ScoreInputs", "ScoreResult", "PhotoQualityScorer", "UNREADABLE"]

# What an unreadable photo raises: PIL's UnidentifiedImageError and truncated files are OSError; a failed
# conversion is ValueError; an oversized image is DecompressionBombError.
UNREADABLE = (OSError, ValueError, Image.DecompressionBombError)


@dataclass(frozen=True)
class ScoreInputs:
    paths: Sequence[str]
    on_progress: Optional[Callable[[int, int], None]] = None    # (done, total) after each photo


@dataclass
class ScoreResult:
    scores: Dict[str, Dict[str, float]] = field(default_factory=dict)
    unscored: List[str] = field(default_factory=list)


class PhotoQualityScorer:
    """Config (the model) in ``__init__``; per-call paths in :class:`ScoreInputs`."""

    def __init__(self, model=None):
        if model is None:
            from sim_bench.quality_assessment.rule_based import RuleBasedQuality
            model = RuleBasedQuality()
        self.model = model

    def score_one(self, path: str) -> Optional[Dict[str, float]]:
        """The photo's scores, or None if it cannot be read."""
        try:
            scores = self.model.get_detailed_scores(path)
        except UNREADABLE as e:
            logger.debug("a photo could not be read for scoring (%s)", type(e).__name__)
            return None
        return {"iqa": scores["overall"], "sharpness": scores["sharpness_normalized"],
                "noise": scores["noise_score"]}

    def calc(self, inputs: ScoreInputs) -> ScoreResult:
        out = ScoreResult()
        total = len(inputs.paths)
        for i, path in enumerate(inputs.paths):
            scores = self.score_one(path)
            if scores is None:
                out.unscored.append(path)
            else:
                out.scores[path] = scores
            if inputs.on_progress is not None:
                inputs.on_progress(i + 1, total)
        if out.unscored:
            logger.warning("score_iqa: %d of %d photos could not be read; left unscored (kept, not judged blurry)",
                           len(out.unscored), total)
        return out
