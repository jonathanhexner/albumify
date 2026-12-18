"""Cluster scenes step - group similar images using HDBSCAN."""

import logging

import numpy as np

from sim_bench.album.scene_split import SceneSplit, SplitInputs
from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.clustering_labels import NOISE_LABEL, is_noise
from sim_bench.pipeline.context import PipelineContext, StepDecision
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
            config_schema={
                "type": "object",
                "properties": {
                    "algorithm": {
                        "type": "string",
                        "enum": ["hdbscan", "dbscan", "kmeans"],
                        "default": "hdbscan",
                        "description": "Clustering algorithm"
                    },
                    "min_cluster_size": {
                        "type": "integer",
                        "default": 2,
                        "minimum": 2,
                        "description": "Minimum images per cluster"
                    },
                    "max_gap_hours": {
                        "type": ["number", "null"],
                        "default": 3.0,
                        "description": "spec-118 R13: split a scene where consecutive photos are more than "
                                       "this many hours apart (null = no split)"
                    }
                }
            }
        )
        self._clusterer = None

    def _get_clusterer(self, config: dict):
        from sim_bench.clustering.base import load_clustering_method
        clustering_config = {
            "algorithm": config.get("method", config.get("algorithm", "hdbscan")),
            "params": {
                "min_cluster_size": config.get("min_cluster_size", 2),
                "min_samples": config.get("min_samples", 2),
                "metric": config.get("metric", "cosine"),
                "cluster_selection_epsilon": config.get("cluster_selection_epsilon", 0.0),
                "cluster_selection_method": config.get("cluster_selection_method", "eom"),
            },
            "output": {}
        }
        return load_clustering_method(clustering_config)

    def process(self, context: PipelineContext, config: dict) -> None:
        if not context.scene_embeddings:
            context.report_progress("cluster_scenes", 1.0, "No embeddings to cluster")
            return

        # spec-103: if a build_scene_distance step produced a precomputed scene distance, cluster THAT
        # (metric=precomputed). When absent (default), fall through to the original embedding path -
        # byte-identical to before.
        if context.scene_distance is not None:
            sd = context.scene_distance
            image_paths = list(sd.image_ids)
            features = np.asarray(sd.distance_matrix, dtype=float)
            context.report_progress(
                "cluster_scenes", 0.2,
                f"Clustering {len(image_paths)} images (precomputed scene distance)")
            clusterer = self._get_clusterer({**config, "metric": "precomputed"})
        else:
            image_paths = list(context.scene_embeddings.keys())
            features = np.array([context.scene_embeddings[p] for p in image_paths])
            context.report_progress("cluster_scenes", 0.2, f"Clustering {len(image_paths)} images")
            clusterer = self._get_clusterer(config)

        labels, stats = clusterer.cluster(features)
        labels = self._split_at_time_gaps(context, image_paths, labels, config)

        clusters: dict[int, list[str]] = {}
        for path, label in zip(image_paths, labels):
            label_int = int(label)
            context.scene_cluster_labels[path] = label_int
            if label_int not in clusters:
                clusters[label_int] = []
            clusters[label_int].append(path)

        context.scene_clusters = clusters

        # Emit per-image cluster assignment decisions
        cfg = {"algorithm": config.get("algorithm", "hdbscan"),
               "min_cluster_size": config.get("min_cluster_size", 2)}
        for path, label_int in context.scene_cluster_labels.items():
            cluster_size = len(clusters.get(label_int, []))
            if is_noise(label_int):
                decision, reason = "noise", "Not assigned to any cluster (noise)"
            else:
                decision = f"cluster_{label_int}"
                reason = f"Assigned to cluster {label_int} ({cluster_size} images)"
            context.step_decisions.append(StepDecision(
                item_id=path, item_type="image", step="cluster_scenes",
                decision=decision, reason=reason, config_used=cfg,
                metrics={"cluster_id": label_int, "cluster_size": cluster_size},
            ))

        num_clusters = len([k for k in clusters.keys() if not is_noise(k)])
        noise_count = len(clusters.get(NOISE_LABEL, []))

        context.report_progress(
            "cluster_scenes",
            1.0,
            f"Created {num_clusters} clusters ({noise_count} noise images)"
        )

    @staticmethod
    def _split_at_time_gaps(context: PipelineContext, image_paths: list, labels, config: dict) -> list:
        """spec-118 R13 / SIGHTING-161: one scene = one stretch of time (``SceneSplit``)."""
        max_gap = config.get("max_gap_hours", 3.0)
        if max_gap is None:
            return [int(label) for label in labels]
        geo = context.geo_metadata or {}
        taken = {p: getattr(geo.get(p), "timestamp", None) for p in image_paths}
        n_dated = sum(t is not None for t in taken.values())
        # the split needs extract_geo_metadata upstream; without capture times it silently does nothing
        (logger.warning if image_paths and not n_dated else logger.info)(
            "cluster_scenes: %d of %d photos have a capture time (max_gap_hours=%s)",
            n_dated, len(image_paths), max_gap)
        split = SceneSplit(max_gap_hours=max_gap, min_scene_size=config.get("min_cluster_size", 2)).calc(
            SplitInputs(labels={p: int(label) for p, label in zip(image_paths, labels)}, taken_at=taken))
        return [split.labels[p] for p in image_paths]
