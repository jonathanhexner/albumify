"""Which frame of a moment to keep (spec-127 R8).

Judged on the 42 Slovakia pick pairs of one moment where the owner kept one frame and dropped the other (run
a212e2bb, labels 2027-01-02): the plain composite score chose the owner's frame 25 times. Near-identical frames
differ little in aesthetics (AVA, 70% of the quality score, chose 17 of 42), while the person penalty (eyes, pose,
faces turned) chose right 15 of the 17 times it differed, and IQA (sharpness, exposure, noise) 25 of 42. So:

    key(photo)        = (person penalty, IQA)          higher is better: the penalty first, IQA breaks ties
    confident(a, b)   = the penalties differ by >= penalty_margin, or the composites by >= composite_margin
                        (42 pairs: penalty differs 15 of 17 right; composite margin >= 0.1: 5 of 5 right)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Tuple

__all__ = ["MomentChooser"]


@dataclass(frozen=True)
class MomentChooser:
    penalty: Mapping[str, float]           # photo -> person penalty (<= 0)
    iqa: Mapping[str, float]
    composite: Mapping[str, float]
    penalty_margin: float = 0.01
    composite_margin: float = 0.1
    rank: str = "penalty_iqa"              # "composite": the plain score (for comparison, the replay)

    @classmethod
    def from_scores(cls, scores, penalty: Mapping[str, float], composite: Mapping[str, float],
                    **margins) -> "MomentChooser":
        """From the score source select_best reads (its ``iqa_scores``) and the penalties and composites just made."""
        return cls(penalty=penalty, iqa=getattr(scores, "iqa_scores", None) or {}, composite=composite, **margins)

    def key(self, photo: str) -> Tuple[float, float]:
        if self.rank == "composite":
            return self.composite.get(photo, 0.0), 0.0
        return round(self.penalty.get(photo, 0.0), 3), self.iqa.get(photo, 0.0)

    def confident(self, a: str, b: str) -> bool:
        """Is the choice between ``a`` and ``b`` a clear one (see the module doc)?"""
        if abs(self.penalty.get(a, 0.0) - self.penalty.get(b, 0.0)) >= self.penalty_margin:
            return True
        return abs(self.composite.get(a, 0.0) - self.composite.get(b, 0.0)) >= self.composite_margin
