"""spec-118 R14 / SIGHTING-162: a near-duplicate looks like ONE pick of its scene and was taken close to it."""
from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import yaml

from sim_bench.album.near_duplicates import NearDupInputs, NearDuplicates

T0 = datetime(2026, 8, 19, 10, 0)


def _t(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def _vec(*xs: float) -> np.ndarray:
    return np.asarray(xs, dtype=np.float32)


def _production() -> NearDuplicates:
    with open("configs/pipeline.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)["select_best"]
    return NearDuplicates(threshold=cfg["dissimilarity_threshold"], max_minutes=cfg["near_dup_minutes"])


class ut_NearDuplicates:
    def test_production_config_is_085_and_10_minutes(self):
        nd = _production()
        assert nd.threshold == 0.85 and nd.max_minutes == 10

    def test_similar_and_close_is_a_near_dup_of_that_one_pick(self):
        labels = {"p1": 0, "p2": 0, "d": 0}
        emb = {"p1": _vec(1, 0, 0), "p2": _vec(0, 1, 0), "d": _vec(0.99, 0.05, 0)}
        taken = {"p1": _t(0), "p2": _t(1), "d": _t(2)}
        res = _production().calc(NearDupInputs(labels=labels, picks=["p1", "p2"], embeddings=emb, taken_at=taken))
        assert res.near_dup_of == {"d": "p1"}
        assert res.similarity["d"] >= 0.85

    def test_similar_but_another_day_is_not_a_near_dup(self):
        labels = {"p": 0, "d": 0}
        emb = {"p": _vec(1, 0), "d": _vec(1, 0.01)}
        res = _production().calc(NearDupInputs(labels=labels, picks=["p"], embeddings=emb,
                                               taken_at={"p": _t(0), "d": _t(24 * 60)}))
        assert res.near_dup_of == {}

    def test_close_but_not_similar_is_not_a_near_dup(self):
        labels = {"p": 0, "d": 0}
        emb = {"p": _vec(1, 0), "d": _vec(0.6, 0.8)}          # cosine 0.6
        res = _production().calc(NearDupInputs(labels=labels, picks=["p"], embeddings=emb,
                                               taken_at={"p": _t(0), "d": _t(1)}))
        assert res.near_dup_of == {}

    def test_a_pick_of_another_scene_never_wins(self):
        labels = {"p": 1, "d": 0}
        emb = {"p": _vec(1, 0), "d": _vec(1, 0)}
        res = _production().calc(NearDupInputs(labels=labels, picks=["p"], embeddings=emb,
                                               taken_at={"p": _t(0), "d": _t(0)}))
        assert res.near_dup_of == {}

    def test_noise_and_unlabelled_photos_are_never_near_dups(self):
        labels = {"p": -1, "d": -1}
        emb = {"p": _vec(1, 0), "d": _vec(1, 0), "x": _vec(1, 0)}
        res = _production().calc(NearDupInputs(labels=labels, picks=["p"], embeddings=emb,
                                               taken_at={"p": _t(0), "d": _t(0), "x": _t(0)}))
        assert res.near_dup_of == {}

    def test_most_similar_pick_wins(self):
        labels = {"p1": 0, "p2": 0, "d": 0}
        emb = {"p1": _vec(1, 0.3), "p2": _vec(1, 0.05), "d": _vec(1, 0)}
        taken = {"p1": _t(0), "p2": _t(5), "d": _t(3)}
        res = _production().calc(NearDupInputs(labels=labels, picks=["p1", "p2"], embeddings=emb, taken_at=taken))
        assert res.near_dup_of == {"d": "p2"}

    def test_undated_pair_is_judged_on_similarity_alone(self):
        # no capture time: the time window cannot be checked; similarity >= 0.85 still decides
        labels = {"p": 0, "d": 0, "e": 0}
        emb = {"p": _vec(1, 0), "d": _vec(1, 0.02), "e": _vec(0, 1)}
        res = _production().calc(NearDupInputs(labels=labels, picks=["p"], embeddings=emb,
                                               taken_at={"p": _t(0)}))
        assert res.near_dup_of == {"d": "p"}

    def test_missing_embedding_is_not_a_near_dup(self):
        res = _production().calc(NearDupInputs(labels={"p": 0, "d": 0}, picks=["p"],
                                               embeddings={"p": _vec(1, 0)}, taken_at={}))
        assert res.near_dup_of == {}


class ut_SelectBestWritesNearDupOf:
    """T7.4: select_best runs the check after selection and leaves near_dup_of on the context."""

    def test_burst_shot_is_a_near_dup_and_a_lookalike_from_another_day_is_not(self):
        from types import SimpleNamespace

        from sim_bench.pipeline.context import PipelineContext
        from sim_bench.pipeline.steps.select_best import SelectBestStep

        with open("configs/pipeline.yaml", encoding="utf-8") as f:
            cfg = dict(yaml.safe_load(f)["select_best"])
        cfg["siamese"] = {"enabled": False}   # the Siamese model reads real image files; these are synthetic
        ctx = PipelineContext()
        photos = ["best", "burst", "other_day"]
        ctx.scene_clusters = {0: photos}
        ctx.scene_cluster_labels = {p: 0 for p in photos}
        ctx.iqa_scores = {"best": 0.9, "burst": 0.7, "other_day": 0.6}
        ctx.ava_scores = dict(ctx.iqa_scores)
        ctx.scene_embeddings = {"best": _vec(1, 0), "burst": _vec(1, 0.05), "other_day": _vec(1, 0.04)}
        ctx.geo_metadata = {"best": SimpleNamespace(timestamp=_t(0)), "burst": SimpleNamespace(timestamp=_t(1)),
                            "other_day": SimpleNamespace(timestamp=_t(3 * 24 * 60))}
        SelectBestStep().process(ctx, cfg)
        assert ctx.selected_images == ["best"]          # both others are too similar to be a second pick
        assert ctx.near_dup_of == {"burst": "best"}
