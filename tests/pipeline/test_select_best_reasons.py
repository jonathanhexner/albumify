"""spec-118 R10 / SIGHTING-150: select_best's "Best in cluster" / "Rank N" follow score order."""
from __future__ import annotations

import numpy as np
import yaml

from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.steps.select_best import SelectBestStep


def _production_config() -> dict:
    with open("configs/pipeline.yaml", encoding="utf-8") as f:
        cfg = dict(yaml.safe_load(f)["select_best"])
    # The Siamese model compares real image files; these photos are synthetic, so it is off here.
    # With it off the quality strategy falls back to IQA+AVA, which is what the scores below set.
    cfg["siamese"] = {"enabled": False}
    return cfg


def _context() -> PipelineContext:
    ctx = PipelineContext()
    # input order is worst -> best, so input order and score order disagree
    imgs = ["c.jpg", "b.jpg", "a.jpg"]
    ctx.scene_clusters = {0: imgs}
    ctx.scene_cluster_labels = {i: 0 for i in imgs}
    ctx.iqa_scores = {"c.jpg": 0.45, "b.jpg": 0.6, "a.jpg": 0.9}
    ctx.ava_scores = {"c.jpg": 0.45, "b.jpg": 0.6, "a.jpg": 0.9}
    rng = np.random.default_rng(0)
    ctx.scene_embeddings = {i: rng.standard_normal(64).astype(np.float32) for i in imgs}  # dissimilar
    return ctx


class ut_SelectBestReasons:
    def test_rank_follows_score(self):
        ctx = _context()
        SelectBestStep().process(ctx, _production_config())
        decisions = {d.item_id: d for d in ctx.step_decisions if d.step == "select_best"}
        by_score = sorted(decisions, key=lambda p: ctx.composite_scores[p], reverse=True)
        assert by_score == ["a.jpg", "b.jpg", "c.jpg"]
        assert [decisions[p].metrics["rank"] for p in by_score] == [1, 2, 3]
        assert decisions["a.jpg"].reason.startswith("Best in cluster")
        assert decisions["b.jpg"].reason.startswith("Rank 2 in cluster")
