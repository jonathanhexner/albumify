"""Replay select_best on a stored run with each spec-127 fix on or off, and score it against the owner's labels.

    .venv/Scripts/python -m scripts.picks_replay --data DIR --review picks_review.json [--out DIR]

``DIR`` holds what the run stored, pulled once from the database, plus two offline probes of the original photos:

    run.pkl      the run's ``pipeline_results`` row, ``photos`` rows and scene embeddings (by staged input key)
    eyes.json    per face: its box size at 768 px and its eye score read from the 768 px copy and the 1536 px copy
    sharp.json   per photo: whole-frame and sharpest-tile sharpness of the 768 px copy

The real ``BestPicker`` runs on the stored groups with stored quality scores (Siamese refinement included); only the
parts a fix changes are recomputed: the eyes and smile terms of the person penalty (A), the blur cut (B: photos the
old cut removed come back in no scene, as the stored scenes never saw them), and the moment dedup (C). Offline:
nothing re-runs a model, so a photo's scene and face group are those of the stored run.
"""
from __future__ import annotations

import argparse
import json
import logging
import pickle
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Optional, Sequence

import numpy as np
import yaml

from scripts.picks_review.labels import PicksReview
from scripts.picks_review.run_source import RunPhoto, RunRecord
from scripts.score_review import ReviewScorer, ScoreInputs
from sim_bench.album.best_picker import BestPicker, PickInputs, Scorers

logger = logging.getLogger(__name__)

PROD = yaml.safe_load(open("configs/pipeline.yaml", encoding="utf-8"))


@dataclass(frozen=True)
class Variant:
    name: str
    eyes: bool = False            # A1: detail-copy eyes, unknown = None, closed below 0.15
    smile_off: bool = False       # A2: no smile penalty
    sharp: bool = False           # B: sharpest region, floor 0.1, soft band + SoftFrames
    dedup: bool = False           # C: one frame per moment
    confident_only: bool = False
    rank: str = "penalty_iqa"     # C's chooser: penalty_iqa (MomentChooser) | composite (the plain score)


VARIANTS = (
    Variant("baseline (stored run)"),
    Variant("A1 eyes (detail copy, unknown, 0.15)", eyes=True),
    Variant("A2 smile penalty off", smile_off=True),
    Variant("A1+A2", eyes=True, smile_off=True),
    Variant("B sharpness (region, floor, relative)", sharp=True),
    Variant("C dedup, plain composite chooser", dedup=True, rank="composite"),
    Variant("C dedup, MomentChooser", dedup=True),
    Variant("C dedup, MomentChooser, confident only", dedup=True, confident_only=True),
    Variant("A1+B+C (confident only)", eyes=True, sharp=True, dedup=True, confident_only=True),
    Variant("A1+A2+B+C (confident only)", eyes=True, smile_off=True, sharp=True, dedup=True, confident_only=True),
    Variant("A1+B+C", eyes=True, sharp=True, dedup=True),
    Variant("B+C confident only (shipped)", sharp=True, dedup=True, confident_only=True),
)


@dataclass
class ReplayData:
    metrics: Dict[str, dict]
    scenes: Dict[int, List[str]]
    face_groups: Dict[int, Dict[str, dict]]
    embeddings: Dict[str, np.ndarray]
    taken_at: Dict[str, Optional[datetime]]
    eyes: Dict[str, List[dict]]
    sharp: Dict[str, dict]
    run_id: str = ""

    @classmethod
    def load(cls, folder: Path) -> "ReplayData":
        d = pickle.load(open(folder / "run.pkl", "rb"))
        res = d["results"]
        metrics = res["image_metrics"]
        by_stem = {Path(p).stem: p for p in metrics}
        emb = {by_stem[Path(k).stem]: np.asarray(v, float) for k, v in d["emb"].items() if Path(k).stem in by_stem}
        sharp = {by_stem[k]: v for k, v in json.load(open(folder / "sharp.json")).items() if k in by_stem}
        return cls(metrics=metrics, scenes={int(k): list(v) for k, v in res["scene_clusters"].items()},
                   face_groups={int(k): v for k, v in res["face_subclusters"].items()}, embeddings=emb,
                   taken_at=_times(d["photos"], by_stem), eyes=_faces_by_photo(folder / "eyes.json", by_stem),
                   sharp=sharp, run_id=str(d["run_id"]))


def _times(photos: List[dict], by_stem: Dict[str, str]) -> Dict[str, Optional[datetime]]:
    return {by_stem[p["photo_id"]]: datetime.fromisoformat(str(p["taken_at"])) if p["taken_at"] else None
            for p in photos if p["photo_id"] in by_stem}


def _faces_by_photo(path: Path, by_stem: Dict[str, str]) -> Dict[str, List[dict]]:
    eyes: Dict[str, List[dict]] = {}
    for face in json.load(open(path)):
        eyes.setdefault(by_stem.get(Path(face["photo"]).stem, face["photo"]), []).append(face)
    return eyes


class _StoredQuality:
    """The run's stored quality score; a photo the run never scored (removed by the old blur cut) gets 0.3 IQA +
    0.7 AVA, the weighted-average strategy."""

    def __init__(self, metrics):
        self.metrics = metrics

    def compute_quality(self, path, scores, siamese_model=None, group=None) -> float:
        m = self.metrics[path]
        if m.get("quality_score") is not None:
            return m["quality_score"]
        return 0.3 * (m.get("iqa_score") or 0) + 0.7 * (m.get("ava_score") or 0)


class _StoredPenalty:
    """The stored person penalty; with ``eyes`` its eyes and smile terms are replaced by spec-127's."""

    def __init__(self, data: ReplayData, v: "Variant", cfg: dict):
        self.data, self.v, self.cfg = data, v, cfg

    def compute_penalty(self, path, scores) -> float:
        """The stored penalty with its eyes / smile terms swapped; a photo the run never scored (removed by the old
        blur cut) gets every term from its stored face and person scores (the person_penalty.py rules)."""
        m = self.data.metrics[path]
        if m.get("person_penalty") is None:
            return self._fresh(path, m)
        pp = m["person_penalty"]
        if not m.get("face_count") or pp == self.cfg["face_occlusion"]:
            return pp
        pp += self._eyes(path, m) - self._old_eyes(m) + self._smile(m) - self._old_smile(m)
        return max(pp, self.cfg["max_penalty"])

    def _fresh(self, path, m) -> float:
        if not m.get("person_detected"):
            return 0.0
        if not m.get("face_count"):
            return self.cfg["face_occlusion"]
        pp = self._body_pose(m) + self._eyes(path, m) + self._smile(m) + self._frontal(m)
        return max(pp, self.cfg["max_penalty"])

    def _body_pose(self, m) -> float:
        pose = [v for v in (m.get("face_pose_scores") or []) if v is not None]
        body = self.cfg["body_not_facing"] if (m.get("body_facing_score") or 1.0) < 0.5 else 0.0
        return body + (self.cfg["face_turned"] if pose and min(pose) < 0.5 else 0.0)

    def _frontal(self, m) -> float:
        front = m.get("best_frontal_score") or 0.0
        if front >= self.cfg["frontal_threshold"]:
            return 0.0
        return -(1 - front) * self.cfg["frontal_penalty_weight"] * (m.get("best_centrality") or 0.0)

    @staticmethod
    def _old_eyes(m) -> float:
        old = [v for v in (m.get("face_eyes_scores") or []) if v is not None]
        return -0.15 if old and min(old) < 0.5 else 0.0

    @staticmethod
    def _old_smile(m) -> float:
        old = [v for v in (m.get("face_smile_scores") or []) if v is not None]
        return -0.05 if old and min(old) < 0.5 else 0.0

    def _eyes(self, path, m) -> float:
        if not self.v.eyes:
            return self._old_eyes(m)
        read = [f["s1536"] for f in self.data.eyes.get(path, []) if f["s1536"] is not None and f["size"] >= 30]
        return self.cfg["eyes_closed"] if read and min(read) < 0.15 else 0.0

    def _smile(self, m) -> float:
        return 0.0 if self.v.smile_off else self._old_smile(m)


class _StoredOther:
    """Occlusion + tilt as the run stored them (composite - quality - person)."""

    def __init__(self, metrics):
        self.metrics = metrics

    def compute_penalty(self, path, scores) -> float:
        m = self.metrics[path]
        if m.get("composite_score") is None or m.get("quality_score") is None:
            return 0.0
        return m["composite_score"] - m["quality_score"] - (m.get("person_penalty") or 0.0)


class _Zero:
    def compute_penalty(self, path, scores) -> float:
        return 0.0


@dataclass(frozen=True)
class ReplayInputs:
    review: PicksReview
    variants: Sequence[Variant] = VARIANTS


@dataclass
class ReplayRow:
    variant: str
    picks: int
    cuts: Dict[str, str] = field(default_factory=dict)      # cut name -> "kept/judged"
    missed: int = 0


class PicksReplay:
    def __init__(self, data: ReplayData):
        self.data = data

    def calc(self, inputs: ReplayInputs) -> List[ReplayRow]:
        return [self.score(self.pick(v), v, inputs.review) for v in inputs.variants]

    def pick(self, v: Variant):
        cfg = dict(PROD["select_best"])
        pen = cfg["person_penalties"]
        cfg["moment_dedup"] = {**cfg.get("moment_dedup", {}), "enabled": v.dedup, "confident_only": v.confident_only,
                               "rank": v.rank}
        scorers = Scorers(quality=_StoredQuality(self.data.metrics), person=_StoredPenalty(self.data, v, pen),
                          occlusion=_StoredOther(self.data.metrics), tilt=_Zero())
        scenes, groups, soft, sharpness = self._groups(v)
        ctx = SimpleNamespace(iqa_scores={p: m.get("iqa_score") or 0 for p, m in self.data.metrics.items()})
        labels = {p: s for s, ps in scenes.items() for p in ps}
        return BestPicker(cfg, scorers).calc(PickInputs(
            scores=ctx, scene_clusters=scenes, scene_embeddings=self.data.embeddings, scene_cluster_labels=labels,
            taken_at=self.data.taken_at, face_clusters=groups, soft=soft, sharpness=sharpness)), labels

    def _groups(self, v: Variant):
        scenes, groups = self._copies()
        if not v.sharp:
            return scenes, groups, {}, {}
        fq = PROD["filter_quality"]
        region = {p: s["max"] for p, s in self.data.sharp.items()}
        active = {p for ps in scenes.values() for p in ps}
        back = self._back(active, region, fq)
        scenes.setdefault(-1, []).extend(back)
        groups.setdefault(-1, {}).setdefault("0", {"images": []})["images"].extend(back)
        soft = {p: region[p] for p in active | set(back) if p in region and region[p] < fq["min_sharpness"]}
        return scenes, groups, soft, region

    def _copies(self):
        """The stored scenes and face groups, copied (a variant adds photos to them)."""
        scenes = {k: list(ps) for k, ps in self.data.scenes.items()}
        groups = {k: {s: dict(g, images=list(g.get("images", []))) for s, g in sub.items()}
                  for k, sub in self.data.face_groups.items()}
        return scenes, groups

    def _back(self, active, region, fq) -> List[str]:
        """Photos the old cut removed that the floor keeps (they join no scene: the stored scenes never saw them)."""
        return [p for p, m in self.data.metrics.items() if p not in active
                and (m.get("iqa_score") or 0) >= fq["min_iqa_score"] and region.get(p, 0) >= fq["min_sharpness_floor"]]

    def score(self, picked, v: Variant, review: PicksReview) -> ReplayRow:
        result, labels = picked
        chosen = set(result.selected)
        photos = [RunPhoto(key=Path(p).name, path=p, pick=p in chosen, scene=labels.get(p),
                           score=round(result.composite_scores.get(p, 0.0), 3)) for p in self.data.metrics]
        s = ReviewScorer().calc(ScoreInputs(run=RunRecord(run_id=self.data.run_id, album="replay", photos=photos),
                                            review=review))
        return ReplayRow(variant=v.name, picks=len(chosen), missed=len(s.missed),
                         cuts={t.name: f"{t.kept}/{t.judged}" for t in s.tiers})


def render(rows: List[ReplayRow]) -> str:
    names = list(rows[0].cuts)
    lines = ["| Variant | Picks | " + " | ".join(names) + " | Missed |", "|---" * (len(names) + 3) + "|"]
    lines += [f"| {r.variant} | {r.picks} | " + " | ".join(r.cuts[n] for n in names) + f" | {r.missed} |"
              for r in rows]
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> List[ReplayRow]:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--review", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    rows = PicksReplay(ReplayData.load(a.data)).calc(ReplayInputs(review=PicksReview.load(a.review)))
    table = render(rows)
    print(table)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "replay.md").write_text(table + "\n", encoding="utf-8")
        (a.out / "replay.json").write_text(json.dumps([r.__dict__ for r in rows], indent=1), encoding="utf-8")
    return rows


if __name__ == "__main__":
    main()
