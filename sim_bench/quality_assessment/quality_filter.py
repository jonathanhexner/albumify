"""The image quality filter behind the pipeline's ``filter_quality`` step.

    QualityFilter(min_iqa, min_sharpness).calc(FilterInputs(iqa, sharpness, unscored)) -> FilterResult

A photo passes when its IQA and sharpness both reach their minimum. A photo in ``unscored`` (``score_iqa`` could
not read it, SIGHTING-170) passes with a "not scored" reason: no score is not a low score, so it is never removed
as blurry.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Collection, Dict, List, Mapping, Set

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


class QualityFilter:
    def __init__(self, min_iqa: float, min_sharpness: float):
        self.min_iqa, self.min_sharpness = min_iqa, min_sharpness

    def judge(self, path: str, iqa: float, sharpness: float) -> Verdict:
        iqa_ok, sharp_ok = iqa >= self.min_iqa, sharpness >= self.min_sharpness
        if iqa_ok and sharp_ok:
            reason = f"Passed (IQA {iqa:.2f}, sharpness {sharpness:.2f})"
        elif not iqa_ok and not sharp_ok:
            reason = (f"IQA {iqa:.2f} < {self.min_iqa} AND sharpness {sharpness:.2f} < {self.min_sharpness}")
        elif not iqa_ok:
            reason = f"IQA {iqa:.2f} < threshold {self.min_iqa}"
        else:
            reason = f"Sharpness {sharpness:.2f} < threshold {self.min_sharpness}"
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
        return out
