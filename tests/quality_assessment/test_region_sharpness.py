"""spec-127 R5: sharpness of the sharpest 4x4 tile, with the SIGHTING-170 noise correction."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

from sim_bench.quality_assessment.noise_robust import (K_SIGMA, noise_robust_laplacian_var,
                                                       region_laplacian_var)
from sim_bench.quality_assessment.photo_scoring import PhotoQualityScorer, split_scores


def _portrait(size=768) -> np.ndarray:
    """A smooth, blurred frame with one sharp textured patch (a subject in focus, background blurred)."""
    rng = np.random.default_rng(0)
    img = cv2.GaussianBlur(rng.integers(0, 255, (size, size)).astype(np.uint8), (0, 0), 8)
    img[300:400, 300:400] = (np.indices((100, 100)).sum(axis=0) // 6 % 2 * 40 + 100).astype(np.uint8)  # stripes
    return img


class ut_RegionSharpness:
    def test_sharp_subject_on_blurred_background(self):
        gray = _portrait()
        frame = noise_robust_laplacian_var(gray, 1.0)
        region = region_laplacian_var(gray, 1.0)
        assert region > 5 * frame                              # the whole frame hides the sharp subject
        assert region / 1000 >= 0.2 and frame / 1000 < 0.1     # a keeper by region, "blurry" by frame

    def test_uniformly_soft_photo_stays_soft(self):
        gray = cv2.GaussianBlur(np.random.default_rng(1).integers(0, 255, (512, 512)).astype(np.uint8), (0, 0), 6)
        assert region_laplacian_var(gray, 1.0) / 1000 < 0.1

    def test_noise_correction_applies_per_tile(self):
        gray = _portrait()
        sigma = 5.0
        lap = cv2.Laplacian(cv2.medianBlur(gray, 3), cv2.CV_64F)
        best = max(lap[i * 192:(i + 1) * 192, j * 192:(j + 1) * 192].var() for i in range(4) for j in range(4))
        assert np.isclose(region_laplacian_var(gray, sigma), best - K_SIGMA * sigma ** 2)
        assert region_laplacian_var(gray, 1e4) == 0.0          # a correction above every tile floors at 0

    def test_scorer_reports_region_and_context_split(self, tmp_path):
        path = tmp_path / "p.jpg"
        Image.fromarray(_portrait()).convert("RGB").save(path, quality=95)
        scores = PhotoQualityScorer().score_one(str(path))
        assert scores["sharpness_region"] > scores["sharpness"]
        split = split_scores({"a": scores, "old": {"iqa": 0.5, "sharpness": 0.3}})   # a v3 cache row
        assert split["sharpness_region_scores"] == {"a": scores["sharpness_region"], "old": 0.3}
        assert "old" not in split["noise_scores"]

    def test_cache_key_bumped(self):
        from sim_bench.pipeline.steps.score_iqa import CACHE_MODEL
        assert CACHE_MODEL == "rule_based_v4"
