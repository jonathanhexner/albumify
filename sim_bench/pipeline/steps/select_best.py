"""Select best step - composite scoring with quality and person penalties.

Thin step (spec-053 convention): the scoring and selection live in ``sim_bench.album.best_picker.BestPicker``
(``calc(PickInputs) -> PickResult``), the config schema in ``sim_bench.album.best_picker_config``.
"""

import logging

from sim_bench.album.best_picker import BestPicker, PickInputs, PickResult, SiameseLoader
from sim_bench.album.best_picker_config import SELECT_BEST_SCHEMA
from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.registry import register_step

logger = logging.getLogger(__name__)


def _taken_at(context: PipelineContext) -> dict:
    geo = context.geo_metadata or {}
    return {p: getattr(geo.get(p), "timestamp", None) for p in context.scene_cluster_labels}


def _write_back(context: PipelineContext, result: PickResult) -> None:
    for name in ("composite_scores", "quality_scores", "person_penalties", "occlusion_penalties",
                 "tilt_penalties"):
        getattr(context, name).update(getattr(result, name))
    context.step_decisions.extend(result.decisions)
    context.selected_images = result.selected
    context.near_dup_of = result.near_dup_of


@register_step
class SelectBestStep(BaseStep):
    """
    Select best images from each cluster using composite scoring.

    Scoring Model:
        composite_score = image_quality_score + person_penalty + occlusion_penalty + tilt_penalty

        image_quality_score: Technical/aesthetic quality (IQA + AVA + optional Siamese)
        person_penalty: Portrait-specific penalties (0 to -0.7)
        occlusion_penalty (spec-097): 0 unless P(occluded) >= gate (0.8); needs score_occlusion upstream.

    Selection Rules (``BestPicker``):
        1. Compute composite scores for all images
        2. Filter images below min_threshold
        3. Sort by composite score
        4. Select best + dissimilar images (up to max_per_cluster)
    """

    def __init__(self):
        self._metadata = StepMetadata(
            name="select_best",
            display_name="Select Best Images",
            description="Composite scoring with image quality and person penalties.",
            category="selection",
            requires={"scene_clusters"},
            produces={"selected_images", "near_dup_of"},
            depends_on=["cluster_scenes"],
            config_schema=SELECT_BEST_SCHEMA,
        )
        self._siamese = SiameseLoader()

    def model_files(self, config: dict) -> list[str]:
        """For the pre-run check (SIGHTING-167): the Siamese checkpoint when enabled; without it selection degrades."""
        return SiameseLoader.model_files(config)

    def release(self) -> None:
        """SIGHTING-117: free the optional Siamese quality model after selection."""
        self._siamese.release()

    def process(self, context: PipelineContext, config: dict) -> None:
        """Select best images using composite scoring."""
        picker = BestPicker(config)
        result = picker.calc(PickInputs(
            scores=context, scene_clusters=context.scene_clusters, scene_embeddings=context.scene_embeddings,
            scene_cluster_labels=context.scene_cluster_labels, taken_at=_taken_at(context),
            face_clusters=context.face_clusters, siamese_model=self._siamese.get(config),
            progress=context.report_progress))
        _write_back(context, result)
