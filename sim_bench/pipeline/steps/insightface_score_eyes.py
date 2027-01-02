"""InsightFace Score Eyes step: eye openness per face (logic: ``portrait_analysis/eye_scorer.py``, spec-127).

Small faces are read from the 1536 px detail copy when one was staged; a face that cannot be read scores None.
"""
import logging
from typing import Any, Dict, List, Optional

from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.registry import register_step
from sim_bench.pipeline.serializers import Serializers
from sim_bench.pipeline.steps.configs.insightface_score_eyes import InsightFaceScoreEyesConfig
from sim_bench.portrait_analysis.eye_scorer import EyeInputs, EyeScorer

logger = logging.getLogger(__name__)
CACHE_MODEL = "insightface_v2"      # spec-127: v1 rows hold the 0.5 fallback for unread faces; never served


def _faces(context: PipelineContext) -> Dict[str, dict]:
    """face key ``<image>:face_<i>`` -> the face, with its image path (the crop source)."""
    out = {}
    for image_path, data in (getattr(context, "insightface_faces", None) or {}).items():
        for face in data.get("faces", []):
            out[f"{image_path}:face_{face['face_index']}"] = {"original_path": image_path, **face}
    return out


@register_step
class InsightFaceScoreEyesStep(BaseStep):
    """Score eye state (open/closed) using MediaPipe on InsightFace face crops."""

    def __init__(self):
        self._metadata = StepMetadata(
            name="insightface_score_eyes", display_name="InsightFace Score Eyes",
            description="Score eye state (open/closed) using MediaPipe Face Mesh on cropped faces.",
            category="people", requires=set(), produces={"face_eyes_scores"},
            depends_on=["insightface_detect_faces"],
            config_schema=InsightFaceScoreEyesConfig.model_json_schema())
        self._scorer: Optional[EyeScorer] = None

    def _get_cache_config(self, context: PipelineContext, config: dict) -> Optional[Dict[str, Any]]:
        keys = list(_faces(context))
        return {"items": keys, "feature_type": "insightface_eyes", "model_name": CACHE_MODEL,
                "metadata": {}} if keys else None

    def _process_uncached(self, items: List[str], context: PipelineContext, config: dict) -> Dict[str, Dict]:
        faces = _faces(context)
        self._scorer = self._scorer or EyeScorer.from_config(config)

        def progress(done: int, total: int) -> None:
            context.report_progress("insightface_score_eyes", done / total, f"Scoring {done}/{total}")

        result = self._scorer.calc(EyeInputs(faces={k: faces[k] for k in items if k in faces}, on_progress=progress))
        return {k: {"eyes_score": result.scores.get(k)} for k in items}

    def release(self) -> None:
        """SIGHTING-117: free the eye-state scorer (drops its MediaPipe FaceMesh)."""
        self._release_models("_scorer")

    def _serialize_for_cache(self, result: Dict[str, Any], item: str) -> bytes:
        return Serializers.json_serialize(result)

    def _deserialize_from_cache(self, data: bytes, item: str) -> Dict[str, Any]:
        return Serializers.json_deserialize(data)

    def _store_results(self, context: PipelineContext, results: Dict[str, Dict[str, Any]], config: dict) -> None:
        context.face_eyes_scores = {key: result["eyes_score"] for key, result in results.items()}
        logger.info("Scored eyes for %d faces (%d unread)", len(context.face_eyes_scores),
                    sum(v is None for v in context.face_eyes_scores.values()))
