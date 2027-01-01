"""Score IQA step - technical quality assessment."""

from typing import Dict, List, Any, Optional

from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.registry import register_step
from sim_bench.pipeline.serializers import Serializers


@register_step
class ScoreIQAStep(BaseStep):
    """Score images using rule-based IQA (Image Quality Assessment)."""

    def __init__(self):
        self._metadata = StepMetadata(
            name="score_iqa",
            display_name="Score Technical Quality",
            description="Assess technical image quality (sharpness, exposure, contrast, noise) using rule-based IQA.",
            category="analysis",
            requires={"image_paths"},
            produces={"iqa_scores", "sharpness_scores", "noise_scores", "unscored_images"},
            depends_on=["discover_images"],
            config_schema={
                "type": "object",
                "properties": {}
            }
        )
        self._iqa_model = None

    def _get_model(self):
        if self._iqa_model is None:
            from sim_bench.quality_assessment.photo_scoring import PhotoQualityScorer
            self._iqa_model = PhotoQualityScorer()
        return self._iqa_model

    def release(self) -> None:
        """SIGHTING-117: free the IQA model after scoring."""
        self._release_models("_iqa_model")

    def _get_cache_config(
        self,
        context: PipelineContext,
        config: dict
    ) -> Optional[Dict[str, Any]]:
        """Get cache configuration for IQA scoring."""
        image_paths = [str(p) for p in context.image_paths]
        if not image_paths:
            return None
        
        return {
            "items": image_paths,
            "feature_type": "iqa_scores",  # Cache all scores together
            # spec-098 v2 = noise-robust sharpness + noise component; SIGHTING-170 v3 = texture-robust
            # noise sigma (v2 zeroed sharp photos at 768 px). Bumped so stale scores are NOT served.
            "model_name": "rule_based_v3",
            "metadata": {}
        }
    
    def _process_uncached(
        self,
        items: List[str],
        context: PipelineContext,
        config: dict
    ) -> Dict[str, Dict[str, float]]:
        """Score the uncached photos; an unreadable one gets no score (SIGHTING-170) and is not cached."""
        from sim_bench.quality_assessment.photo_scoring import ScoreInputs

        def progress(done: int, total: int) -> None:
            context.report_progress("score_iqa", done / total, f"Scoring {done}/{total}")

        result = self._get_model().calc(ScoreInputs(paths=items, on_progress=progress))
        context.unscored_images = set(getattr(context, "unscored_images", set())) | set(result.unscored)
        return result.scores

    def _serialize_for_cache(self, result: Dict[str, float], item: str) -> bytes:
        """Serialize scores dict to JSON bytes."""
        return Serializers.json_serialize(result)
    
    def _deserialize_from_cache(self, data: bytes, item: str) -> Dict[str, float]:
        """Deserialize JSON bytes to scores dict."""
        return Serializers.json_deserialize(data)
    
    def _store_results(
        self,
        context: PipelineContext,
        results: Dict[str, Dict[str, float]],
        config: dict
    ) -> None:
        """Store IQA and sharpness scores in context."""
        # Split combined results into separate dicts
        context.iqa_scores = {
            path: scores["iqa"]
            for path, scores in results.items()
        }
        context.sharpness_scores = {
            path: scores["sharpness"]
            for path, scores in results.items()
        }
        # spec-098: .get() tolerates pre-v2 cache rows that lack "noise"
        context.noise_scores = {
            path: scores["noise"]
            for path, scores in results.items()
            if scores.get("noise") is not None
        }
