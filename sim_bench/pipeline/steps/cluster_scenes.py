"""Cluster scenes step - group similar images using HDBSCAN.

Thin step (spec-053 convention): the clustering and the time split live in
``sim_bench.album.scene_clusterer.SceneClusterer`` (``calc(SceneClusterInputs) -> SceneClusterResult``).
"""

import logging

from sim_bench.album.scene_clusterer import (CLUSTER_SCENES_SCHEMA, SceneClusterer, SceneClusterInputs,
                                             cluster_decisions)
from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.context import PipelineContext
from sim_bench.pipeline.registry import register_step

logger = logging.getLogger(__name__)


@register_step
class ClusterScenesStep(BaseStep):
    """Cluster images by scene similarity using HDBSCAN."""

    def __init__(self):
        self._metadata = StepMetadata(
            name="cluster_scenes",
            display_name="Cluster Scenes",
            description="Group visually similar images into clusters using HDBSCAN on scene embeddings.",
            category="clustering",
            requires={"scene_embeddings"},
            produces={"scene_clusters", "scene_cluster_labels"},
            depends_on=["extract_scene_embedding"],
            config_schema=CLUSTER_SCENES_SCHEMA,
        )

    def process(self, context: PipelineContext, config: dict) -> None:
        if not context.scene_embeddings:
            context.report_progress("cluster_scenes", 1.0, "No embeddings to cluster")
            return
        result = SceneClusterer(config).calc(SceneClusterInputs(
            scene_embeddings=context.scene_embeddings, scene_distance=context.scene_distance,
            geo_metadata=context.geo_metadata, progress=context.report_progress))
        context.scene_cluster_labels.update(result.labels)
        context.scene_clusters = result.clusters
        # Emit per-image cluster assignment decisions
        context.step_decisions.extend(cluster_decisions(context.scene_cluster_labels, result.clusters, config))
        context.report_progress("cluster_scenes", 1.0, result.summary)
