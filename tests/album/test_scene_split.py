"""spec-118 R13 / SIGHTING-161: a scene is split wherever consecutive photos are more than max_gap_hours apart."""
from __future__ import annotations

from datetime import datetime, timedelta

from sim_bench.album.scene_split import SceneSplit, SplitInputs

T0 = datetime(2026, 8, 18, 9, 0)


def _t(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


class ut_SceneSplit:
    def test_gap_split(self):
        # scene 5: three photos on Aug 18 morning, two on Aug 29 -> two scenes
        labels = {"a": 5, "b": 5, "c": 5, "d": 5, "e": 5, "x": 2, "y": 2}
        taken = {"a": _t(0), "b": _t(0.2), "c": _t(1.0), "d": _t(264), "e": _t(264.1),
                 "x": _t(3), "y": _t(3.5)}
        res = SceneSplit().calc(SplitInputs(labels=labels, taken_at=taken))
        new = res.labels
        assert new["a"] == new["b"] == new["c"] == 5          # the earliest run keeps HDBSCAN's id
        assert new["d"] == new["e"] and new["d"] not in (5, 2, -1)
        assert new["x"] == new["y"] == 2                        # no gap: untouched
        assert res.n_splits == 1

    def test_no_split_at_the_limit(self):
        # exactly max_gap_hours apart is not more than it
        labels = {"a": 0, "b": 0, "c": 0}
        taken = {"a": _t(0), "b": _t(3), "c": _t(6)}
        res = SceneSplit(max_gap_hours=3).calc(SplitInputs(labels=labels, taken_at=taken))
        assert res.labels == labels and res.n_splits == 0

    def test_undated_photos_stay_where_hdbscan_put_them(self):
        labels = {"a": 0, "b": 0, "c": 0, "d": 0, "u": 0}
        taken = {"a": _t(0), "b": _t(1), "c": _t(30), "d": _t(31), "u": None}
        res = SceneSplit().calc(SplitInputs(labels=labels, taken_at=taken))
        assert res.labels["u"] == 0 == res.labels["a"] == res.labels["b"]
        assert res.labels["c"] == res.labels["d"] != 0

    def test_noise_is_untouched_and_a_lone_photo_becomes_noise(self):
        # a run of one photo is not a scene (HDBSCAN's min_cluster_size is 2): it goes to -1, judged alone
        labels = {"a": 0, "b": 0, "c": 0, "n1": -1, "n2": -1}
        taken = {"a": _t(0), "b": _t(0.5), "c": _t(48), "n1": _t(0), "n2": _t(100)}
        res = SceneSplit(min_scene_size=2).calc(SplitInputs(labels=labels, taken_at=taken))
        assert res.labels == {"a": 0, "b": 0, "c": -1, "n1": -1, "n2": -1}
        assert res.n_splits == 1

    def test_three_days_become_three_scenes_with_distinct_new_ids(self):
        labels = {f"p{i}": 3 for i in range(6)} | {"q": 7, "r": 7}
        taken = {"p0": _t(0), "p1": _t(1), "p2": _t(24), "p3": _t(25), "p4": _t(48), "p5": _t(49),
                 "q": _t(0), "r": _t(1)}
        res = SceneSplit().calc(SplitInputs(labels=labels, taken_at=taken))
        ids = [res.labels[f"p{i}"] for i in range(6)]
        assert ids[0] == ids[1] == 3 and ids[2] == ids[3] and ids[4] == ids[5]
        assert len({3, ids[2], ids[4], 7}) == 4                 # new ids collide with nothing
        assert res.n_splits == 2

    def test_paths_missing_from_taken_at_count_as_undated(self):
        res = SceneSplit().calc(SplitInputs(labels={"a": 0, "b": 0}, taken_at={}))
        assert res.labels == {"a": 0, "b": 0} and res.n_splits == 0


class ut_ClusterScenesStepSplits:
    """T7.2: the step hands HDBSCAN's labels to SceneSplit, with the production config."""

    @staticmethod
    def _config() -> dict:
        import yaml
        with open("configs/pipeline.yaml", encoding="utf-8") as f:
            return dict(yaml.safe_load(f)["cluster_scenes"])

    def test_one_look_two_days_gives_two_scenes(self):
        from types import SimpleNamespace

        import numpy as np

        from sim_bench.pipeline.context import PipelineContext
        from sim_bench.pipeline.steps.cluster_scenes import ClusterScenesStep

        rng = np.random.default_rng(1)
        room, lake = rng.standard_normal(32), rng.standard_normal(32)
        ctx = PipelineContext()
        photos = {"r1": (room, 0), "r2": (room, 0.1), "r3": (room, 48), "r4": (room, 48.2),
                  "l1": (lake, 5), "l2": (lake, 5.1), "l3": (lake, 5.2)}
        ctx.scene_embeddings = {p: v + rng.normal(0, 0.01, 32) for p, (v, _) in photos.items()}
        ctx.geo_metadata = {p: SimpleNamespace(timestamp=_t(h)) for p, (_, h) in photos.items()}
        cfg = self._config()
        assert cfg["max_gap_hours"] == 3
        ClusterScenesStep().process(ctx, cfg)
        lab = ctx.scene_cluster_labels
        assert lab["r1"] == lab["r2"] and lab["r3"] == lab["r4"] and lab["r1"] != lab["r3"]
        assert lab["l1"] == lab["l2"] == lab["l3"] not in (lab["r1"], lab["r3"])
        assert sorted(map(sorted, ctx.scene_clusters.values())) == [["l1", "l2", "l3"], ["r1", "r2"], ["r3", "r4"]]
