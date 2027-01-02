"""spec-127 R3: an unread face (eyes None) keeps its place in the run output, so later faces keep theirs."""
from __future__ import annotations

from sim_bench.pipeline.context import PipelineContext
from sim_bench.serving.run_output import build_image_metrics


class ut_RunOutputNoneEyes:
    def test_none_stays_in_face_order(self):
        ctx = PipelineContext()
        path = "D:/trip/a.jpg"
        ctx.insightface_faces = {path: {"faces": [{"face_index": 0}, {"face_index": 1}, {"face_index": 2}]}}
        ctx.face_pose_scores = {f"{path}:face_{i}": 0.9 for i in range(3)}
        ctx.face_eyes_scores = {f"{path}:face_0": 0.8, f"{path}:face_1": None, f"{path}:face_2": 0.1}
        m = build_image_metrics(ctx, path)
        assert m["face_eyes_scores"] == [0.8, None, 0.1]
        assert m["face_pose_scores"] == [0.9, 0.9, 0.9]

    def test_all_unread_is_a_list_of_none(self):
        ctx = PipelineContext()
        path = "D:/trip/b.jpg"
        ctx.insightface_faces = {path: {"faces": [{"face_index": 0}]}}
        ctx.face_pose_scores = {f"{path}:face_0": 0.9}
        ctx.face_eyes_scores = {f"{path}:face_0": None}
        assert build_image_metrics(ctx, path)["face_eyes_scores"] == [None]
