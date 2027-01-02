"""spec-127 R6 R7 R8: one frame per moment over all picks; soft frames with a sharper twin; the chooser."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import numpy as np
import yaml

from sim_bench.album.best_picker import BestPicker, PickInputs
from sim_bench.album.moment_chooser import MomentChooser
from sim_bench.album.moment_dedup import MomentDedup, MomentInputs, SameMoment
from sim_bench.album.soft_frames import SoftFrames, SoftInputs

T0 = datetime(2026, 8, 22, 16, 13, 0)
PROD = yaml.safe_load(open("configs/pipeline.yaml", encoding="utf-8"))["select_best"]


def _emb(*v):
    return np.asarray(v, dtype=float)


EMB = {"a": _emb(1, 0, 0), "b": _emb(0.99, 0.1, 0), "c": _emb(0, 1, 0), "d": _emb(0.98, 0.0, 0.2)}
AT = {"a": T0, "b": T0 + timedelta(seconds=5), "c": T0, "d": T0 + timedelta(hours=2)}


def _chooser(pen=None, iqa=None, comp=None):
    return MomentChooser(penalty=pen or {}, iqa=iqa or {}, composite=comp or {})


class ut_SameMoment:
    def test_similar_and_close(self):
        m = SameMoment(0.85, 10)
        assert m.score("a", "b", EMB, AT) > 0.85
        assert m.score("a", "c", EMB, AT) is None                  # not similar
        assert m.score("a", "d", EMB, AT) is None                  # similar, 2 h apart
        assert m.score("a", "d", EMB, {}) is not None              # undated: similarity decides
        assert m.score("a", "x", EMB, AT) is None                  # no embedding


class ut_MomentDedup:
    def test_keeps_the_chooser_best_of_a_moment(self):
        chooser = _chooser(pen={"a": -0.15, "b": 0.0}, iqa={"a": 0.9, "b": 0.5})
        out = MomentDedup().calc(MomentInputs(["a", "b", "c", "d"], EMB, AT, chooser))
        assert out.kept == ["b", "c", "d"] and out.twin_of == {"a": "b"}    # the penalty outranks IQA

    def test_iqa_breaks_a_penalty_tie(self):
        out = MomentDedup().calc(MomentInputs(["a", "b"], EMB, AT, _chooser(iqa={"a": 0.9, "b": 0.5})))
        assert out.kept == ["a"] and out.twin_of == {"b": "a"}

    def test_confident_only_spares_an_unsure_pair(self):
        unsure = _chooser(iqa={"a": 0.9, "b": 0.5}, comp={"a": 0.55, "b": 0.52})
        out = MomentDedup(confident_only=True).calc(MomentInputs(["a", "b"], EMB, AT, unsure))
        assert out.kept == ["a", "b"] and out.spared == ["b"] and out.twin_of == {}
        sure = _chooser(iqa={"a": 0.9, "b": 0.5}, comp={"a": 0.65, "b": 0.52})
        assert MomentDedup(confident_only=True).calc(MomentInputs(["a", "b"], EMB, AT, sure)).twin_of == {"b": "a"}

    def test_chooser_confidence(self):
        c = _chooser(pen={"a": -0.1}, comp={"a": 0.5, "b": 0.52})
        assert c.confident("a", "b")                               # penalties differ
        assert not _chooser(comp={"a": 0.5, "b": 0.52}).confident("a", "b")


class ut_SoftFrames:
    def test_soft_photo_with_a_sharper_twin_is_out(self):
        res = SoftFrames().calc(SoftInputs(soft={"a": 0.15, "c": 0.12}, sharpness={"a": 0.15, "b": 0.4, "c": 0.12},
                                           candidates=["a", "b", "c"], embeddings=EMB, taken_at=AT))
        assert res.removed == {"a": "b"}                           # c has no twin: it stays

    def test_a_soft_twin_does_not_count(self):
        res = SoftFrames().calc(SoftInputs(soft={"a": 0.15, "b": 0.18}, sharpness={"a": 0.15, "b": 0.18},
                                           candidates=["a", "b"], embeddings=EMB, taken_at=AT))
        assert res.removed == {}


def _ctx():
    """Score source for BestPicker: a and b one burst in two face groups, c elsewhere; b has the better IQA."""
    return SimpleNamespace(iqa_scores={"a": 0.5, "b": 0.8, "c": 0.6, "s": 0.6}, ava_scores={"a": 0.6, "b": 0.5,
                           "c": 0.5, "s": 0.5}, persons={}, faces={}, insightface_faces={}, face_eyes_scores={},
                           face_smile_scores={}, face_pose_scores={}, occlusion_scores={}, occlusion_tiles={},
                           tilt_angles={}, tilt_confidences={}, tilt_fixable={}, person_detections={})


class ut_BestPickerMoments:
    def _inputs(self, **kw):
        emb = {**EMB, "s": _emb(0.97, 0.05, 0.05)}
        face = {0: {"0": {"images": ["a"]}, "1": {"images": ["b", "s"]}}, 1: {"0": {"images": ["c"]}}}
        base = dict(scores=_ctx(), scene_clusters={0: ["a", "b", "s"], 1: ["c"]}, scene_embeddings=emb,
                    scene_cluster_labels={"a": 0, "b": 0, "s": 0, "c": 1}, taken_at={**AT, "s": T0}, face_clusters=face)
        return PickInputs(**{**base, **kw})

    def test_one_frame_per_moment_across_face_groups(self):
        cfg = {**PROD, "quality_strategy": "weighted_average", "siamese": {"enabled": False},
               "moment_dedup": {**PROD["moment_dedup"], "confident_only": False}}
        res = BestPicker(cfg).calc(self._inputs())
        assert sorted(res.selected) == ["b", "c"] and res.moment_twin_of == {"a": "b"}
        [d] = [d for d in res.decisions if d.item_id == "a" and d.decision == "rejected"]
        assert d.reason.startswith("Same moment as another pick") and d.metrics["kept_frame"] == "b"

    def test_off_keeps_every_group_best(self):
        cfg = {**PROD, "quality_strategy": "weighted_average", "moment_dedup": {"enabled": False}}
        assert sorted(BestPicker(cfg).calc(self._inputs()).selected) == ["a", "b", "c"]

    def test_soft_frame_with_sharper_twin_is_left_out_first(self):
        cfg = {**PROD, "quality_strategy": "weighted_average", "moment_dedup": {"enabled": False}}
        res = BestPicker(cfg).calc(self._inputs(soft={"s": 0.15}, sharpness={"s": 0.15, "b": 0.5, "a": 0.5}))
        assert "s" not in res.composite_scores                     # never scored: out before the groups
        [d] = [d for d in res.decisions if d.item_id == "s"]
        assert d.reason.startswith("Soft (sharpness 0.15)")

    def test_production_config_has_it_on(self):
        assert PROD["moment_dedup"] == {"enabled": True, "similarity": 0.85, "minutes": 10, "confident_only": True}
