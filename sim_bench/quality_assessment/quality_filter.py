"""The image quality filter behind the pipeline's ``filter_quality`` step.

    QualityFilter(min_iqa, min_sharpness).calc(FilterInputs(iqa, sharpness, unscored)) -> FilterResult

A photo passes when its IQA and sharpness both reach their minimum. A photo in ``unscored`` (``score_iqa`` could
not read it, SIGHTING-170) passes with a "not scored" reason: no score is not a low score, so it is never removed
as blurry.

spec-127 R6 (``floor`` set): sharpness is the sharpest region's, and only a photo under ``floor`` is removed as
blurry. One between ``floor`` and ``min_sharpness`` passes as *soft* (``FilterResult.soft``): whether a sharper frame
of the same moment exists needs scene embeddings, so ``select_best`` decides it (``sim_bench.album.soft_frames``).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Collection, Dict, List, Mapping, Optional, Set

__all__ = ["FilterInputs", "FilterResult", "QualityFilter", "Verdict", "NOT_SCORED"]

NOT_SCORED = "Not scored (the photo could not be read): kept, not judged"


@dataclass(frozen=True)
class FilterInputs:
    iqa: Mapping[str, float]
    sharpness: Mapping[str, float]
    unscored: Collection[str] = ()


@dataclass(frozen=True)
class Verdict:
    path: str
    passed: bool
    reason: str
    metrics: Dict[str, float]

    @property
    def decision(self) -> str:
        return "passed" if self.passed else "rejected"


@dataclass
class FilterResult:
    passed: Set[str] = field(default_factory=set)
    verdicts: List[Verdict] = field(default_factory=list)
    soft: Dict[str, float] = field(default_factory=dict)    # spec-127: passed but under min_sharpness -> sharpness


class QualityFilter:
    def __init__(self, min_iqa: float, min_sharpness: float, floor: Optional[float] = None):
        """``floor`` None: the hard cut at ``min_sharpness`` (before spec-127)."""
        self.min_iqa, self.min_sharpness, self.floor = min_iqa, min_sharpness, floor

    def is_soft(self, sharpness: float) -> bool:
        return self.floor is not None and self.floor <= sharpness < self.min_sharpness

    def judge(self, path: str, iqa: float, sharpness: float) -> Verdict:
        if self.is_soft(sharpness) and iqa >= self.min_iqa:
            return Verdict(path=path, passed=True, metrics={"iqa": round(iqa, 3), "sharpness": round(sharpness, 3)},
                           reason=f"Soft (sharpness {sharpness:.2f} < {self.min_sharpness}): kept unless a sharper "
                                  f"frame of the same moment exists")
        cut = self.min_sharpness if self.floor is None else self.floor
        iqa_ok, sharp_ok = iqa >= self.min_iqa, sharpness >= cut
        if iqa_ok and sharp_ok:
            reason = f"Passed (IQA {iqa:.2f}, sharpness {sharpness:.2f})"
        elif not iqa_ok and not sharp_ok:
            reason = (f"IQA {iqa:.2f} < {self.min_iqa} AND sharpness {sharpness:.2f} < {cut}")
        elif not iqa_ok:
            reason = f"IQA {iqa:.2f} < threshold {self.min_iqa}"
        else:
            reason = f"Sharpness {sharpness:.2f} < threshold {cut}"
        return Verdict(path=path, passed=iqa_ok and sharp_ok, reason=reason,
                       metrics={"iqa": round(iqa, 3), "sharpness": round(sharpness, 3)})

    def calc(self, inputs: FilterInputs) -> FilterResult:
        out = FilterResult()
        verdicts = [self.judge(p, s, inputs.sharpness.get(p, 1.0)) for p, s in inputs.iqa.items()]
        verdicts += [Verdict(path=p, passed=True, reason=NOT_SCORED, metrics={})
                     for p in inputs.unscored if p not in inputs.iqa]
        for v in verdicts:
            out.verdicts.append(v)
            if v.passed:
                out.passed.add(v.path)
                if v.metrics and self.is_soft(v.metrics["sharpness"]):
                    out.soft[v.path] = v.metrics["sharpness"]
        return out
