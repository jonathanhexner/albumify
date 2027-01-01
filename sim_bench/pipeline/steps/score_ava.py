"""Score AVA step - aesthetic quality assessment."""

import logging
from pathlib import Path
from typing import Dict, List, Any, Optional

from sim_bench.model_hub.models_dir import resolve_model
from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.registry import register_step
from sim_bench.pipeline.serializers import Serializers
from sim_bench.pipeline.steps.configs.score_ava import ScoreAVAConfig

logger = logging.getLogger(__name__)

_CONFIG_SCHEMA = {
    "type": "object",
    "properties": {
        "checkpoint_path": {"type": "string", "description": "Path to trained AVA model checkpoint (best_model.pt)"},
        "device": {"type": "string", "enum": ["cpu", "cuda", "mps"], "default": "cpu",
                   "description": "Device to run model on"},
    },
    "required": ["checkpoint_path"],
}


@register_step
class ScoreAVAStep(BaseStep):
    """Score images using AVA ResNet for aesthetic quality (1-10 scale)."""

    def __init__(self):
        self._metadata = StepMetadata(
            name="score_ava",
            display_name="Score Aesthetic Quality",
            description="Assess aesthetic quality using AVA ResNet model (requires trained checkpoint).",
            category="analysis",
            requires={"image_paths"},
            produces={"ava_scores"},
            depends_on=["discover_images"],
            config_schema=_CONFIG_SCHEMA,
        )
        self._ava_model = None
        self._checkpoint_path = None

    def _get_model(self, checkpoint_path: str, device: str = "cpu"):
        """Lazy load AVA model only when needed; a relative path is under the models folder (SIGHTING-167)."""
        checkpoint_path_obj = resolve_model(checkpoint_path)
        if not checkpoint_path_obj.exists():
            raise FileNotFoundError(f"AVA checkpoint not found: {checkpoint_path_obj}")
        if self._ava_model is None or self._checkpoint_path != checkpoint_path:
            from sim_bench.image_quality_models.ava_model_wrapper import AVAQualityModel
            logger.info(f"Loading AVA model from {checkpoint_path_obj}")
            self._ava_model = AVAQualityModel(checkpoint_path_obj, device=device)
            self._checkpoint_path = checkpoint_path
        return self._ava_model

    def model_files(self, config: dict) -> list[str]:
        """For the pre-run check (``sim_bench.pipeline.model_check``)."""
        return [config.get("checkpoint_path") or ScoreAVAConfig.model_fields["checkpoint_path"].default]

    def release(self) -> None:
        """SIGHTING-117: free the AVA ResNet50 after scoring."""
        self._release_models("_ava_model")

    def _get_cache_config(self, context: PipelineContext, config: dict) -> Optional[Dict[str, Any]]:
        """Get cache configuration for AVA scoring."""
        if not config.get("checkpoint_path"):
            raise ValueError("checkpoint_path required in config for score_ava step")
        image_paths = [str(p) for p in context.image_paths]
        if not image_paths:
            return None
        return {"items": image_paths, "feature_type": "ava_score", "model_name": "ava_resnet",
                "metadata": {"model_version": None}}  # could extract from checkpoint if needed

    def _process_uncached(self, items: List[str], context: PipelineContext, config: dict) -> Dict[str, float]:
        """Process uncached items - compute AVA scores."""
        model = self._get_model(config.get("checkpoint_path"), config.get("device", "cpu"))
        results = {}
        for i, path_str in enumerate(items):
            results[path_str] = model.score_image(Path(path_str))
            context.report_progress("score_ava", (i + 1) / len(items), f"Scoring {i + 1}/{len(items)}")
        return results

    def _serialize_for_cache(self, result: float, item: str) -> bytes:
        """Serialize float score to JSON bytes."""
        return Serializers.json_serialize(result)

    def _deserialize_from_cache(self, data: bytes, item: str) -> float:
        """Deserialize JSON bytes to float score."""
        return float(Serializers.json_deserialize(data))

    def _store_results(self, context: PipelineContext, results: Dict[str, float], config: dict) -> None:
        """Store AVA scores in context, normalized to 0-1 scale (the model returns 1-10)."""
        context.ava_scores = {path: score / 10.0 for path, score in results.items()}
