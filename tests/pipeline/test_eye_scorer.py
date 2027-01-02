"""spec-127 R2 R3: eyes of small faces from the 1536 px detail copy; a face that is not read scores None."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from PIL import Image

from sim_bench.pipeline.steps.configs.insightface_score_eyes import InsightFaceScoreEyesConfig
from sim_bench.portrait_analysis.eye_scorer import EyeInputs, EyeScorer
from sim_bench.serving.staging import detail_path


class FakeMesh:
    """Records the crop it was given; 'finds' landmarks only when ``found``."""

    def __init__(self, found=True):
        self.found, self.crops = found, []

    def process(self, crop):
        self.crops.append(crop)
        return SimpleNamespace(multi_face_landmarks=[object()] if self.found else None)


def _face(path, size=20, conf=0.9, x=100, y=100):
    return {"original_path": str(path), "confidence": conf, "face_index": 0,
            "bbox": {"x_px": x, "y_px": y, "w_px": size, "h_px": size}}


def _images(tmp_path, with_detail=True):
    img = tmp_path / "0123456789abcdef" / "a.jpg"
    img.parent.mkdir()
    Image.new("RGB", (768, 512), (10, 10, 10)).save(img)
    if with_detail:
        big = Image.new("RGB", (1536, 1024), (10, 10, 10))
        big.paste((250, 250, 250), (200, 200, 280, 280))       # the face region at detail scale is white
        big.save(detail_path(img))
    return img


def _scorer(mesh, monkeypatch, ear=0.35):
    import sim_bench.portrait_analysis.eye_scorer as mod
    monkeypatch.setattr(mod, "detect_eye_state", lambda lm, shape, thr: {"left_ear": ear, "right_ear": ear})
    return EyeScorer(**{**InsightFaceScoreEyesConfig().model_dump(exclude={"ear_threshold"}), "min_face_size": 30},
                     mesh=mesh)          # 30: the calibration tried on Slovakia (production reads faces >= 50)


class ut_EyeScorer:
    def test_production_defaults(self):
        cfg = InsightFaceScoreEyesConfig()
        assert (cfg.min_face_size, cfg.detail_below) == (50, 50)

    def test_small_face_uses_detail_copy(self, tmp_path, monkeypatch):
        img = _images(tmp_path)
        mesh = FakeMesh()
        scorer = _scorer(mesh, monkeypatch)
        out = scorer.calc(EyeInputs(faces={"k": _face(img, size=40)}))
        assert out.n_detail == 1 and out.scores["k"] == 1.0           # EAR 0.35 -> clipped to 1
        crop = mesh.crops[0]
        assert crop.shape == (256, 256, 3) and crop[128, 128].mean() > 200   # cut from the detail copy (white)

    def test_large_face_and_no_detail_copy_use_the_analysed_image(self, tmp_path, monkeypatch):
        img = _images(tmp_path, with_detail=False)
        mesh = FakeMesh()
        out = _scorer(mesh, monkeypatch).calc(EyeInputs(faces={"s": _face(img, size=40),
                                                               "b": _face(img, size=80)}))
        assert out.n_detail == 0 and set(out.scores) == {"s", "b"}
        assert all(c[128, 128].mean() < 50 for c in mesh.crops)        # the dark 768 px image

    def test_unread_face_is_none(self, tmp_path, monkeypatch):
        img = _images(tmp_path)
        scorer = _scorer(FakeMesh(found=False), monkeypatch)
        faces = {"tiny": _face(img, size=20), "unsure": _face(img, size=80, conf=0.3),
                 "no_landmarks": _face(img, size=80), "no_path": {**_face(img, size=80), "original_path": None}}
        out = scorer.calc(EyeInputs(faces=faces))
        assert out.scores == {"tiny": None, "unsure": None, "no_landmarks": None, "no_path": None}
        assert out.n_unread == 4

    def test_step_keeps_none_in_context(self, tmp_path, monkeypatch):
        from sim_bench.pipeline.steps.insightface_score_eyes import CACHE_MODEL, InsightFaceScoreEyesStep
        img = _images(tmp_path)
        step = InsightFaceScoreEyesStep()
        step._scorer = _scorer(FakeMesh(), monkeypatch)
        ctx = SimpleNamespace(insightface_faces={str(img): {"faces": [_face(img, size=20), {**_face(img, 80),
                                                                                               "face_index": 1}]}},
                              report_progress=lambda *a: None)
        assert step._get_cache_config(ctx, {})["model_name"] == CACHE_MODEL == "insightface_v2"
        items = step._get_cache_config(ctx, {})["items"]
        step._store_results(ctx, step._process_uncached(items, ctx, {}), {})
        assert ctx.face_eyes_scores == {f"{img}:face_0": None, f"{img}:face_1": 1.0}
        assert np.isclose(step._deserialize_from_cache(step._serialize_for_cache({"eyes_score": None}, "k"),
                                                       "k")["eyes_score"] is None, True)
