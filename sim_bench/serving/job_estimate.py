"""What a job would cost before it starts (spec-115 R2): GPU minutes and dollars for the L4 runner, checked against
the spend limits in ``configs/serving.yaml`` (spec-117 R10 + M6: the slowest, dearest GPU of the list)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sim_bench.serving.serving_config import ServingConfig

__all__ = ["Estimate", "cost_estimate"]


@dataclass(frozen=True, slots=True)
class Estimate:
    """What a job would cost before it starts (spec-115 R2). GPU figures only for the L4 runner."""

    runner: str
    n_photos: int
    gpu_minutes: Optional[float] = None
    dollars: Optional[float] = None
    allowed: bool = True
    reason: Optional[str] = None


def _refusal(cfg: ServingConfig, count: int, minutes: float) -> Optional[str]:
    if count > cfg.max_photos_l4:
        return f"{count} photos is over the L4 limit of {cfg.max_photos_l4}; choose a smaller range"
    if minutes > cfg.max_gpu_minutes:
        return f"about {minutes} GPU minutes is over the limit of {cfg.max_gpu_minutes:g}"
    return None


def cost_estimate(cfg: ServingConfig, count: int) -> Estimate:
    """``count`` photos on ``cfg.runner``: for the L4, minutes and dollars and whether the limits allow it."""
    if cfg.runner != "modal_gpu":
        return Estimate(runner=cfg.runner, n_photos=count)
    minutes = round((cfg.l4_fixed_seconds + count * cfg.l4_seconds_per_photo) * cfg.slowest_slowdown / 60, 1)
    dollars = round(minutes / 60 * cfg.dearest_dollars_per_hour, 2)
    reason = _refusal(cfg, count, minutes)
    return Estimate(runner=cfg.runner, n_photos=count, gpu_minutes=minutes, dollars=dollars,
                    allowed=reason is None, reason=reason)
