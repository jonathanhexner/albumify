"""Score IQA step - technical quality (logic: ``quality_assessment/photo_scoring.py``).

Cache ``rule_based_v4`` (spec-127: + the sharpest-region sharpness); v3 = SIGHTING-170 texture-robust noise sigma,
v2 = spec-098 noise-robust sharpness. Each bump keeps stale scores from being served.
"""
from typing import Any, Dict, List, Optional

from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.registry import register_step
from sim_bench.pipeline.serializers import Serializers

CACHE_MODEL = "rule_based_v4"


@register_step
class ScoreIQAStep(BaseStep):
    """Score images using rule-based IQA (Image Quality Assessment)."""

    def __init__(self):
        self._metadata = StepMetadata(
            name="score_iqa", display_name="Score Technical Quality",
            description="Assess technical image quality (sharpness, exposure, contrast, noise) using rule-based IQA.",
            category="analysis", requires={"image_paths"},
            produces={"iqa_scores", "sharpness_scores", "sharpness_region_scores", "noise_scores",
                      "unscored_images"},
            depends_on=["discover_images"], config_schema={"type": "object", "properties": {}})
        self._iqa_model = None

    def _get_model(self):
        if self._iqa_model is None:
            from sim_bench.quality_assessment.photo_scoring import PhotoQualityScorer
            self._iqa_model = PhotoQualityScorer()
        return self._iqa_model

    def release(self) -> None:
        """SIGHTING-117: free the IQA model after scoring."""
        self._release_models("_iqa_model")

    def _get_cache_config(self, context: PipelineContext, config: dict) -> Optional[Dict[str, Any]]:
        image_paths = [str(p) for p in context.image_paths]
        return {"items": image_paths, "feature_type": "iqa_scores", "model_name": CACHE_MODEL,
                "metadata": {}} if image_paths else None

    def _process_uncached(self, items: List[str], context: PipelineContext, config: dict) -> Dict[str, Dict]:
        """Score the uncached photos; an unreadable one gets no score (SIGHTING-170) and is not cached."""
        from sim_bench.quality_assessment.photo_scoring import ScoreInputs

        def progress(done: int, total: int) -> None:
            context.report_progress("score_iqa", done / total, f"Scoring {done}/{total}")

        result = self._get_model().calc(ScoreInputs(paths=items, on_progress=progress))
        context.unscored_images = set(getattr(context, "unscored_images", set())) | set(result.unscored)
        return result.scores

    def _serialize_for_cache(self, result: Dict[str, float], item: str) -> bytes:
        return Serializers.json_serialize(result)

    def _deserialize_from_cache(self, data: bytes, item: str) -> Dict[str, float]:
        return Serializers.json_deserialize(data)

    def _store_results(self, context: PipelineContext, results: Dict[str, Dict[str, float]], config: dict) -> None:
        from sim_bench.quality_assessment.photo_scoring import split_scores

        for name, scores in split_scores(results).items():
            setattr(context, name, scores)
