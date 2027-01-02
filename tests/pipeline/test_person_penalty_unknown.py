"""spec-127 R3 R4: the eyes penalty reads only faces whose eyes were read; production defaults (today's rule:
the calibrated variant, eyes closed below 0.15 on detail reads and no smile penalty, lowered Best 10 on Slovakia)."""
from __future__ import annotations

from types import SimpleNamespace

import yaml

from sim_bench.pipeline.scoring.person_penalty import PersonPenaltyFactory

PROD = yaml.safe_load(open("configs/pipeline.yaml", encoding="utf-8"))["select_best"]["person_penalties"]


def _ctx(eyes, smile=None):
    faces = {"p.jpg": {"faces": [{"face_index": i, "frontal_score": 1.0} for i in range(len(eyes))]}}
    key = lambda i: f"p.jpg:face_{i}"
    return SimpleNamespace(persons={"p.jpg": {"person_detected": True, "body_facing_score": 1.0}},
                           insightface_faces=faces, faces={},
                           face_eyes_scores={key(i): v for i, v in enumerate(eyes)},
                           face_smile_scores={key(i): v for i, v in enumerate(smile or [])},
                           face_pose_scores={key(i): 1.0 for i in range(len(eyes))})


class ut_PersonPenaltyUnknown:
    def test_production_defaults(self):
        assert PROD["eyes_threshold"] == 0.5 and PROD["not_smiling"] == -0.05 and PROD["eyes_closed"] == -0.15
        code = PersonPenaltyFactory.create({}).config
        assert (code.eyes_threshold, code.not_smiling) == (0.5, -0.05)    # code defaults = production

    def test_unknown_eyes_neither_penalise_nor_pass(self):
        pen = PersonPenaltyFactory.create(PROD)
        assert pen.compute_penalty("p.jpg", _ctx([None, None])) == 0.0
        assert pen.compute_penalty("p.jpg", _ctx([None, 0.05])) == -0.15    # the read face decides
        assert pen.compute_penalty("p.jpg", _ctx([0.5, 0.6])) == 0.0
        assert PersonPenaltyFactory.create({**PROD, "eyes_threshold": 0.15}).compute_penalty(
            "p.jpg", _ctx([0.3, None])) == 0.0                              # the calibration knob works

    def test_unread_smile_is_skipped(self):
        pen = PersonPenaltyFactory.create(PROD)
        assert pen.compute_penalty("p.jpg", _ctx([0.8], smile=[None])) == 0.0
        assert pen.compute_penalty("p.jpg", _ctx([0.8], smile=[0.1])) == -0.05

    def test_a_face_with_unknown_eyes_still_counts_as_a_face(self):
        pen = PersonPenaltyFactory.create(PROD)
        ctx = _ctx([None])
        ctx.face_pose_scores = {}
        assert pen.compute_penalty("p.jpg", ctx) == 0.0                     # not "no face" (-0.3)
