"""Scenes from scene embeddings (the cluster_scenes step's logic, spec-053 helper convention: config in ``__init__``,
``calc(SceneClusterInputs) -> SceneClusterResult``; moved from the step unchanged, spec-120 gate v2).

HDBSCAN (or the configured method) over the embeddings, or over a precomputed scene distance when a
``build_scene_distance`` step made one (spec-103); then one scene = one stretch of time (spec-118 R13,
``SceneSplit``). ``cluster_decisions`` writes one decision per photo.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from sim_bench.album.scene_split import SceneSplit, SplitInputs
from sim_bench.pipeline.clustering_labels import NOISE_LABEL, is_noise
from sim_bench.pipeline.context import StepDecision

logger = logging.getLogger(__name__)

__all__ = ["CLUSTER_SCENES_SCHEMA", "SceneClusterer", "SceneClusterInputs", "SceneClusterResult",
           "cluster_decisions"]

STEP = "cluster_scenes"

CLUSTER_SCENES_SCHEMA = {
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


@dataclass
class SceneClusterInputs:
    scene_embeddings: Dict[str, Any]
    scene_distance: Optional[Any] = None           # spec-103 SceneDistance (image_ids, distance_matrix) or None
    geo_metadata: Optional[Dict[str, Any]] = None  # photo -> metadata with ``timestamp`` (capture time)
    progress: Optional[Callable[[str, float, str], None]] = None


@dataclass
class SceneClusterResult:
    labels: Dict[str, int] = field(default_factory=dict)        # photo -> scene (NOISE_LABEL: in no scene)
    clusters: Dict[int, List[str]] = field(default_factory=dict)

    @property
    def summary(self) -> str:
        num_clusters = len([k for k in self.clusters.keys() if not is_noise(k)])
        return f"Created {num_clusters} clusters ({len(self.clusters.get(NOISE_LABEL, []))} noise images)"


def cluster_decisions(labels: Dict[str, int], clusters: Dict[int, List[str]], config: dict) -> List[StepDecision]:
    """One decision per photo of ``labels``: its scene and the scene's size, or noise."""
    cfg = {"algorithm": config.get("algorithm", "hdbscan"), "min_cluster_size": config.get("min_cluster_size", 2)}
    out = []
    for path, label_int in labels.items():
        cluster_size = len(clusters.get(label_int, []))
        if is_noise(label_int):
            decision, reason = "noise", "Not assigned to any cluster (noise)"
        else:
            decision, reason = f"cluster_{label_int}", f"Assigned to cluster {label_int} ({cluster_size} images)"
        out.append(StepDecision(item_id=path, item_type="image", step=STEP, decision=decision, reason=reason,
                                config_used=cfg, metrics={"cluster_id": label_int, "cluster_size": cluster_size}))
    return out


class SceneClusterer:
    """``calc(SceneClusterInputs) -> SceneClusterResult``: each photo's scene."""

    def __init__(self, config: dict):
        self.config = config

    def clusterer(self, config: dict):
        from sim_bench.clustering.base import load_clustering_method
        return load_clustering_method({
            "algorithm": config.get("method", config.get("algorithm", "hdbscan")),
            "params": {
                "min_cluster_size": config.get("min_cluster_size", 2),
                "min_samples": config.get("min_samples", 2),
                "metric": config.get("metric", "cosine"),
                "cluster_selection_epsilon": config.get("cluster_selection_epsilon", 0.0),
                "cluster_selection_method": config.get("cluster_selection_method", "eom"),
            },
            "output": {}
        })

    def _features(self, inputs: SceneClusterInputs) -> Tuple[List[str], np.ndarray, Any, str]:
        """(photos, features, clusterer, progress note). spec-103: a precomputed scene distance, when a
        build_scene_distance step produced one, is clustered as is (metric=precomputed); else the embeddings."""
        sd = inputs.scene_distance
        if sd is not None:
            image_paths = list(sd.image_ids)
            return (image_paths, np.asarray(sd.distance_matrix, dtype=float),
                    self.clusterer({**self.config, "metric": "precomputed"}),
                    f"Clustering {len(image_paths)} images (precomputed scene distance)")
        image_paths = list(inputs.scene_embeddings.keys())
        features = np.array([inputs.scene_embeddings[p] for p in image_paths])
        return image_paths, features, self.clusterer(self.config), f"Clustering {len(image_paths)} images"

    def calc(self, inputs: SceneClusterInputs) -> SceneClusterResult:
        image_paths, features, clusterer, note = self._features(inputs)
        if inputs.progress is not None:
            inputs.progress(STEP, 0.2, note)
        labels, _stats = clusterer.cluster(features)
        labels = self.split_at_time_gaps(inputs.geo_metadata, image_paths, labels)
        result = SceneClusterResult()
        for path, label in zip(image_paths, labels):
            result.labels[path] = int(label)
            result.clusters.setdefault(int(label), []).append(path)
        return result

    def split_at_time_gaps(self, geo_metadata: Optional[Dict], image_paths: list, labels) -> list:
        """spec-118 R13 / SIGHTING-161: one scene = one stretch of time (``SceneSplit``)."""
        max_gap = self.config.get("max_gap_hours", 3.0)
        if max_gap is None:
            return [int(label) for label in labels]
        geo = geo_metadata or {}
        taken = {p: getattr(geo.get(p), "timestamp", None) for p in image_paths}
        n_dated = sum(t is not None for t in taken.values())
        # the split needs extract_geo_metadata upstream; without capture times it silently does nothing
        (logger.warning if image_paths and not n_dated else logger.info)(
            "cluster_scenes: %d of %d photos have a capture time (max_gap_hours=%s)",
            n_dated, len(image_paths), max_gap)
        split = SceneSplit(max_gap_hours=max_gap, min_scene_size=self.config.get("min_cluster_size", 2)).calc(
            SplitInputs(labels={p: int(label) for p, label in zip(image_paths, labels)}, taken_at=taken))
        return [split.labels[p] for p in image_paths]
