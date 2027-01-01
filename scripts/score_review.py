"""Score an Albumify run against the owner's picks review (spec-125 R1-R4, R8; was spec-118 R8).

    .venv/Scripts/python -m scripts.score_review --run 52776cc5 \
        --review reports/2026-11-13_slovakia26_picks_review/picks_review.json [--agent-flags ...] [--out DIR]

Photos are matched by file name. In each cut (Best 10, Best 30, all picks) a photo counts as

    kept       owner said keep, or marked it "should pick" on an earlier run
    dropped    owner said drop
    unjudged   no owner label (a photo the owner never saw picked): the gate is then "incomplete"

Gate 1 (decided 2026-11-13): Best 10 all kept and Best 30 at least 90% kept.
"""
from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from scripts.picks_review.labels import AgentFlags, Label, PicksReview
from scripts.picks_review.run_source import DEFAULT_DB, NO_SCENE, RunPhoto, RunRecord, RunSource
from scripts.picks_review.score_report import render_markdown
from sim_bench.album.tiers import AlbumTiers, TierInputs, TierPick

logger = logging.getLogger(__name__)

RANKINGS = ("tiers", "score")
GATE_BEST10, GATE_BEST30 = 10, 30


@dataclass(frozen=True)
class ScoreInputs:
    run: RunRecord
    review: PicksReview
    agent: Optional[AgentFlags] = None
    tops: Tuple[int, ...] = (GATE_BEST10, GATE_BEST30)
    ranking: str = "tiers"


@dataclass(frozen=True)
class TierScore:
    name: str                       # "Best 10", "Best 30", "All picks"
    size: int                       # photos in the cut
    kept: int
    dropped: int
    unjudged: List[str]
    dropped_keys: List[str] = field(default_factory=list)
    keys: List[str] = field(default_factory=list)      # the cut, in rank order

    @property
    def judged(self) -> int:
        return self.kept + self.dropped

    @property
    def keep_rate(self) -> Optional[float]:
        return self.kept / self.judged if self.judged else None


@dataclass(frozen=True)
class Disagreement:
    key: str
    picked: bool
    owner: Label
    agent: Label


@dataclass(frozen=True)
class AgentAgreement:
    agent: str
    compared: int                   # photos both the owner and the agent judged
    agreed: int
    agent_drops: int
    agent_drops_confirmed: int      # the owner dropped it too
    owner_drops: int                # among the compared photos
    owner_drops_caught: int         # the agent flagged it as drop
    disagreements: List[Disagreement]


@dataclass(frozen=True)
class ReviewScore:
    run_id: str
    album: str
    review_run_id: str
    ranking: str
    tiers: List[TierScore]
    wanted: int                     # photos the owner wants (keep + should pick)
    wanted_picked: int
    missed: List[str]               # wanted, not picked by this run
    unjudged_picks: List[str]       # picks of this run with no owner label
    gate: str                       # pass | fail | incomplete | n/a
    agent: Optional[AgentAgreement] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        for t, src in zip(d["tiers"], self.tiers):
            t["keep_rate"] = src.keep_rate
        return d


class ReviewScorer:
    def __init__(self, tiers: Optional[AlbumTiers] = None, gate_rate: float = 0.9):
        self.tiers = tiers or AlbumTiers()
        self.gate_rate = gate_rate

    def calc(self, inputs: ScoreInputs) -> ReviewScore:
        if inputs.ranking not in RANKINGS:
            raise ValueError(f"ranking must be one of {RANKINGS}, got {inputs.ranking!r}")
        run, review = inputs.run, inputs.review
        if review.run_id and review.run_id != run.run_id:
            logger.info("scoring run %s against labels of run %s (matched by file name)", run.run_id[:8],
                        review.run_id[:8])
        ranked = self.rank(run, inputs.ranking)
        cuts = [self.score_cut(f"Best {n}", self._cut(run, ranked, n, inputs.ranking), review) for n in inputs.tops]
        cuts.append(self.score_cut("All picks", ranked, review))
        picked = {p.key for p in ranked}
        wanted = review.wanted()
        score = ReviewScore(
            run_id=run.run_id, album=run.album, review_run_id=review.run_id, ranking=inputs.ranking, tiers=cuts,
            wanted=len(wanted), wanted_picked=len(wanted & picked), missed=sorted(wanted - picked),
            unjudged_picks=sorted(picked - set(review.labels)), gate=self.gate(cuts),
            agent=self.compare_agent(review, inputs.agent, run) if inputs.agent else None)
        logger.info("run %s: %s; gate %s", run.run_id[:8],
                    ", ".join(f"{t.name} {t.kept}/{t.judged}" for t in cuts), score.gate)
        return score

    def rank(self, run: RunRecord, ranking: str) -> List[RunPhoto]:
        if ranking == "score":
            return sorted(run.picks(), key=lambda p: (-p.score, p.key))
        order = self.tiers.calc(TierInputs(picks=_tier_picks(run))).ranked
        return [run.by_key[t.photo_id] for t in order]

    @staticmethod
    def score_cut(name: str, cut: Sequence[RunPhoto], review: PicksReview) -> TierScore:
        verdicts = [(p.key, review.labels.get(p.key)) for p in cut]
        dropped = [k for k, lab in verdicts if lab and lab.verdict == "drop"]
        unjudged = [k for k, lab in verdicts if lab is None]
        return TierScore(name=name, size=len(cut), kept=len(cut) - len(dropped) - len(unjudged),
                         dropped=len(dropped), unjudged=unjudged, dropped_keys=dropped, keys=[p.key for p in cut])

    def gate(self, cuts: Sequence[TierScore]) -> str:
        by_name = {t.name: t for t in cuts}
        b10, b30 = by_name.get(f"Best {GATE_BEST10}"), by_name.get(f"Best {GATE_BEST30}")
        if b10 is None or b30 is None or b30.size == 0:
            return "n/a"
        best_possible_30 = b30.size - b30.dropped          # every unjudged photo kept
        if b10.dropped > 0 or best_possible_30 < self.gate_rate * b30.size:
            return "fail"
        if b10.unjudged or b30.unjudged:
            return "incomplete"
        return "pass"

    @staticmethod
    def compare_agent(review: PicksReview, agent: AgentFlags, run: RunRecord) -> AgentAgreement:
        both = sorted(set(review.labels) & set(agent.labels))
        pairs = [(k, review.labels[k], agent.labels[k]) for k in both]
        owner_drops = [k for k, o, _ in pairs if o.verdict == "drop"]
        agent_drops = [k for k, _, a in pairs if a.verdict == "drop"]
        picked = {p.key for p in run.picks()}
        return AgentAgreement(
            agent=agent.agent, compared=len(pairs), agreed=sum(o.verdict == a.verdict for _, o, a in pairs),
            agent_drops=len(agent_drops), agent_drops_confirmed=len(set(agent_drops) & set(owner_drops)),
            owner_drops=len(owner_drops), owner_drops_caught=len(set(owner_drops) & set(agent_drops)),
            disagreements=[Disagreement(k, k in picked, o, a) for k, o, a in pairs if o.verdict != a.verdict])

    def _cut(self, run: RunRecord, ranked: List[RunPhoto], top: int, ranking: str) -> List[RunPhoto]:
        if ranking == "score":
            return ranked[:top]
        best = self.tiers.calc(TierInputs(picks=_tier_picks(run), top=top)).best
        return [run.by_key[t.photo_id] for t in best]


def _tier_picks(run: RunRecord) -> List[TierPick]:
    return [TierPick(photo_id=p.key, score=p.score, scene=NO_SCENE if p.scene is None else p.scene)
            for p in run.picks()]


def _load_run(args: argparse.Namespace) -> RunRecord:
    if args.items:
        return RunSource.from_items(Path(args.items))
    return RunSource(Path(args.db)).load(args.run)


def main(argv: Optional[Sequence[str]] = None) -> ReviewScore:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--run", help="run id prefix in the DB")
    src.add_argument("--items", help="a review folder's items.json instead of the DB")
    ap.add_argument("--db", default=str(DEFAULT_DB), help="Albumify DB (default: %(default)s)")
    ap.add_argument("--review", required=True, help="the owner's picks_review.json")
    ap.add_argument("--agent-flags", help="agent_flags.json to compare against the owner")
    ap.add_argument("--ranking", choices=RANKINGS, default="tiers")
    ap.add_argument("--out", help="folder for score.json and score.md")
    args = ap.parse_args(argv)

    agent = AgentFlags.load(Path(args.agent_flags)) if args.agent_flags else None
    score = ReviewScorer().calc(ScoreInputs(run=_load_run(args), review=PicksReview.load(Path(args.review)),
                                            agent=agent, ranking=args.ranking))
    text = render_markdown(score)
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "score.json").write_text(json.dumps(score.to_dict(), indent=1), encoding="utf-8")
        (out / "score.md").write_text(text, encoding="utf-8")
        logger.info("wrote %s and %s", out / "score.json", out / "score.md")
    print(text)
    return score


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
