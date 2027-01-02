"""SIGHTING-170: HEIC photos are scored like JPEGs, a sharp textured photo at 768 px is not zeroed, and a photo that
cannot be read is left unscored (never 0.0) and never removed as blurry.

Fixtures are generated in the test (pillow-heif writes the HEIC); no private data.
"""
from __future__ import annotations

import io

import cv2
import numpy as np
import pytest
from PIL import Image

from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.steps.filter_quality import FilterQualityStep
from sim_bench.pipeline.steps.score_iqa import ScoreIQAStep
from sim_bench.quality_assessment.noise_robust import estimate_noise_sigma, estimate_sensor_noise_sigma
from sim_bench.quality_assessment.photo_scoring import PhotoQualityScorer, ScoreInputs
from sim_bench.quality_assessment.quality_filter import NOT_SCORED, FilterInputs, QualityFilter

PROD_FILTER = {"min_iqa_score": 0.3, "min_sharpness": 0.2}      # configs/pipeline.yaml filter_quality


def _scene(w=768, h=576) -> np.ndarray:
    """A sharp RGB scene: a smooth sky above, fine high-contrast texture (like grass) below."""
    rng = np.random.default_rng(3)
    img = np.zeros((h, w, 3), np.uint8)
    img[: h // 3] = np.linspace(150, 210, w, dtype=np.uint8)[None, :, None]
    texture = rng.integers(40, 200, (h - h // 3, w), dtype=np.uint8)
    img[h // 3:] = np.stack([texture // 2, texture, texture // 3], axis=-1)
    return img


def _write_heic(path, rgb: np.ndarray) -> None:
    from pillow_heif import from_pillow
    from_pillow(Image.fromarray(rgb)).save(str(path), quality=95)


class TestHeicIsScoredLikeJpeg:
    def test_heic_and_jpeg_of_the_same_photo_score_alike(self, tmp_path):
        rgb = _scene()
        heic, jpg = tmp_path / "p.heic", tmp_path / "p.jpg"
        _write_heic(heic, rgb)
        Image.fromarray(rgb).save(jpg, quality=95)
        scorer = PhotoQualityScorer()
        a, b = scorer.score_one(str(heic)), scorer.score_one(str(jpg))
        assert a is not None and b is not None
        assert a["sharpness"] > 0.2 and a["sharpness"] == pytest.approx(b["sharpness"], abs=0.1)
        assert a["iqa"] == pytest.approx(b["iqa"], abs=0.05)


class TestTextureIsNotNoise:
    def test_texture_does_not_inflate_the_sensor_sigma(self):
        bgr = cv2.cvtColor(_scene(), cv2.COLOR_RGB2BGR)
        assert estimate_noise_sigma(bgr) > 10               # the plain estimate reads the texture as noise
        assert estimate_sensor_noise_sigma(bgr) < 2          # the flat sky says: almost no noise

    def test_pure_noise_reads_the_same(self):
        rng = np.random.default_rng(0)
        noise = np.clip(128 + rng.normal(0, 6, (768, 768)), 0, 255).astype(np.uint8)
        assert estimate_sensor_noise_sigma(noise) == pytest.approx(estimate_noise_sigma(noise), rel=0.1)

    def test_a_sharp_textured_photo_passes_the_production_filter(self, tmp_path):
        path = tmp_path / "grass.jpg"
        Image.fromarray(_scene()).save(path, quality=85)
        s = PhotoQualityScorer().score_one(str(path))
        assert s["sharpness"] >= PROD_FILTER["min_sharpness"] and s["iqa"] >= PROD_FILTER["min_iqa_score"]


class TestUnreadablePhotos:
    def test_an_unreadable_photo_is_unscored_not_zero(self, tmp_path):
        good, bad, cut = tmp_path / "good.jpg", tmp_path / "bad.heic", tmp_path / "cut.jpg"
        Image.fromarray(_scene()).save(good, quality=85)
        bad.write_bytes(b"not a photo at all")
        buf = io.BytesIO()
        Image.fromarray(_scene()).save(buf, "JPEG")
        cut.write_bytes(buf.getvalue()[:300])
        res = PhotoQualityScorer().calc(ScoreInputs(paths=[str(good), str(bad), str(cut)]))
        assert list(res.scores) == [str(good)]
        assert res.unscored == [str(bad), str(cut)]

    def test_unscored_photos_pass_the_filter(self):
        res = QualityFilter(0.3, 0.2).calc(FilterInputs(iqa={"a": 0.6, "b": 0.5}, sharpness={"a": 0.5, "b": 0.0},
                                                        unscored=["c"]))
        assert res.passed == {"a", "c"}
        by_path = {v.path: v for v in res.verdicts}
        assert by_path["b"].decision == "rejected" and "Sharpness 0.00" in by_path["b"].reason
        assert by_path["c"].reason == NOT_SCORED and by_path["c"].metrics == {}

    def test_steps_keep_an_unreadable_photo(self, tmp_path):
        """score_iqa -> filter_quality through the real steps (no cache): the unreadable photo stays active."""
        good, bad = tmp_path / "good.jpg", tmp_path / "bad.jpg"
        Image.fromarray(_scene()).save(good, quality=85)
        bad.write_bytes(b"\x00" * 64)
        ctx = PipelineContext(image_paths=[good, bad])
        ScoreIQAStep().process(ctx, {})
        assert str(bad) not in ctx.sharpness_scores and ctx.unscored_images == {str(bad)}
        FilterQualityStep().process(ctx, dict(PROD_FILTER))
        assert ctx.active_images == {str(good), str(bad)}
        decision = next(d for d in ctx.step_decisions if d.item_id == str(bad))
        assert decision.decision == "passed" and decision.reason == NOT_SCORED
