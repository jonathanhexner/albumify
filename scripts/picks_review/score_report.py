"""A ``ReviewScore`` as markdown (spec-125 R1, R8). ASCII only, so it prints on a Windows console."""
from __future__ import annotations

from typing import List

MAX_LISTED = 40


def render_markdown(score) -> str:
    """``score`` is a ``scripts.score_review.ReviewScore`` (duck-typed to keep this module import-free)."""
    lines = [f"# Picks score: {score.album}, run {score.run_id[:8]}", "",
             f"Labels from run {score.review_run_id[:8]} (matched by file name). Ranking: {score.ranking}. "
             f"**Gate 1: {score.gate}** (Best 10 all kept, Best 30 >= 90% kept).", "",
             "| Cut | Photos | Kept | Dropped | Unjudged | Kept rate |", "|---|---|---|---|---|---|"]
    for t in score.tiers:
        rate = "-" if t.keep_rate is None else f"{t.keep_rate:.0%}"
        lines.append(f"| {t.name} | {t.size} | {t.kept}/{t.judged} | {t.dropped} | {len(t.unjudged)} | {rate} |")
    lines += ["", f"Wanted by the owner: {score.wanted}; picked by this run: {score.wanted_picked}; "
                  f"missed: {len(score.missed)}. Picks with no owner label: {len(score.unjudged_picks)}.", ""]
    lines += _listed("Missed (owner wanted, not picked)", score.missed)
    lines += _listed("Picks with no owner label", score.unjudged_picks)
    for t in score.tiers[:-1]:
        lines += _listed(f"{t.name}: dropped by the owner", t.dropped_keys)
    if score.agent:
        lines += _agent_section(score.agent)
    return "\n".join(lines) + "\n"


def _listed(title: str, keys: List[str]) -> List[str]:
    if not keys:
        return []
    more = f" (first {MAX_LISTED} of {len(keys)})" if len(keys) > MAX_LISTED else ""
    return [f"**{title}{more}:** " + ", ".join(f"`{k}`" for k in keys[:MAX_LISTED]), ""]


def _agent_section(a) -> List[str]:
    lines = [f"## Agent vs owner ({a.agent})", "",
             "| Measure | Value |", "|---|---|",
             f"| Photos both judged | {a.compared} |",
             f"| Same verdict | {a.agreed}/{a.compared} |",
             f"| Agent drops the owner confirmed | {a.agent_drops_confirmed}/{a.agent_drops} |",
             f"| Owner drops the agent caught | {a.owner_drops_caught}/{a.owner_drops} |", ""]
    if not a.disagreements:
        return lines + ["No disagreements.", ""]
    lines += ["| Photo | Picked | Owner | Agent |", "|---|---|---|---|"]
    for d in a.disagreements:
        lines.append(f"| `{d.key}` | {'yes' if d.picked else 'no'} | {_label(d.owner)} | {_label(d.agent)} |")
    return lines + [""]


def _label(lab) -> str:
    return lab.verdict + (f" ({'; '.join(lab.reasons)})" if lab.reasons else "")
