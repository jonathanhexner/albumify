"""The best photos of each scene: composite scoring and selection (the select_best step's logic, spec-053 helper
convention: config in ``__init__``, ``calc(PickInputs) -> PickResult``; moved from the step unchanged, spec-120
gate v2).

    composite_score = image_quality_score + person_penalty + occlusion_penalty + tilt_penalty

Per scene (or face sub-cluster): every photo scored; photos under ``min_score_threshold`` dropped (the best kept if
none clears it); the best, then photos not too similar to a pick (``dissimilarity_threshold`` on scene embeddings),
up to ``max_images_per_cluster``. Photos in no scene are judged alone (SIGHTING-146). Each photo gets a decision
record; afterwards each unpicked scene photo is matched to the pick it near-duplicates (spec-118 R14).

spec-127: before the groups, a soft photo with a sharper frame of the same moment is left out (``SoftFrames``);
after them, picks of one moment across groups and scenes keep one frame (``MomentDedup`` + ``MomentChooser``).

Size note: over 300 lines because it holds the whole selection order (soft frames, groups, one frame per moment,
near-duplicate labels) in one place; each stage's logic is its own helper module.

The scoring strategies (``sim_bench.pipeline.scoring``) read their inputs from a score source, the pipeline context
(iqa / ava scores, persons, faces, occlusion, tilt); ``PickInputs.scores`` is that object.
"""
from __future__ import annotations

import gc
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

import numpy as np

from sim_bench.album.moment_chooser import MomentChooser
from sim_bench.album.moment_dedup import MomentDedup, MomentInputs
from sim_bench.album.near_duplicates import NearDupInputs, NearDuplicates
from sim_bench.album.soft_frames import SoftFrames, SoftInputs
from sim_bench.model_hub.models_dir import resolve_model
from sim_bench.pipeline.clustering_labels import is_noise
from sim_bench.pipeline.context import StepDecision
from sim_bench.pipeline.scoring.occlusion_penalty import OcclusionPenaltyComputer, OcclusionPenaltyFactory
from sim_bench.pipeline.scoring.person_penalty import PersonPenaltyComputer, PersonPenaltyFactory
from sim_bench.pipeline.scoring.quality_strategy import ImageQualityStrategy, ImageQualityStrategyFactory
from sim_bench.pipeline.scoring.tilt_penalty import TiltPenaltyComputer, TiltPenaltyFactory

logger = logging.getLogger(__name__)

__all__ = ["BestPicker", "PickInputs", "PickResult", "Scorers", "SiameseLoader", "quality_config"]

STEP = "select_best"
SIAMESE_STRATEGIES = ("siamese_refinement", "siamese_tournament")
Scored = List[Tuple[str, float]]


def quality_config(config: dict, strategy_name: str) -> dict:
    """The quality strategy's config from the select_best config."""
    quality_weights = config.get("quality_weights", {"iqa": 0.3, "ava": 0.7})
    out = {"iqa_weight": quality_weights.get("iqa", 0.3), "ava_weight": quality_weights.get("ava", 0.7)}
    if strategy_name == "siamese_refinement":
        refinement = config.get("siamese_refinement", {})
        out["top_n"] = refinement.get("top_n", 3)
        out["boost_range"] = refinement.get("boost_range", 0.1)
    if strategy_name == "siamese_tournament":
        tournament = config.get("siamese_tournament", {})
        out["top_n"] = tournament.get("top_n", 4)
        out["base_weight"] = tournament.get("base_weight", 0.4)
        out["siamese_weight"] = tournament.get("siamese_weight", 0.6)
    return out


@dataclass(frozen=True)
class Scorers:
    """The four parts of the composite score."""
    quality: ImageQualityStrategy
    person: PersonPenaltyComputer
    occlusion: OcclusionPenaltyComputer      # spec-097: 0 for every image unless score_occlusion ran
    tilt: TiltPenaltyComputer                # spec-099: 0 for every image unless score_tilt ran

    @classmethod
    def from_config(cls, config: dict) -> "Scorers":
        name = config.get("quality_strategy", "siamese_refinement")
        return cls(quality=ImageQualityStrategyFactory.create(name, quality_config(config, name)),
                   person=PersonPenaltyFactory.create(config.get("person_penalties", {})),
                   occlusion=OcclusionPenaltyFactory.create(config.get("occlusion_penalty", {})),
                   tilt=TiltPenaltyFactory.create(config.get("tilt_penalty", {})))


class SiameseLoader:
    """The optional Siamese quality model, loaded once per checkpoint and kept between runs until ``release``."""

    def __init__(self) -> None:
        self.model = None
        self.checkpoint: Optional[str] = None

    def get(self, config: dict):
        """The model the config asks for (``siamese.enabled`` and an existing ``checkpoint_path``), else None."""
        siamese = config.get("siamese", {})
        checkpoint_path = siamese.get("checkpoint_path") if siamese.get("enabled", False) else None
        if checkpoint_path is None:
            return None
        checkpoint = resolve_model(checkpoint_path)          # SIGHTING-167: one models folder
        if not checkpoint.exists():
            logger.warning(f"Siamese checkpoint not found: {checkpoint}")
            return None
        if self.model is None or self.checkpoint != checkpoint_path:
            from sim_bench.image_quality_models.siamese_model_wrapper import SiameseQualityModel
            logger.info(f"Loading Siamese model from {checkpoint_path}")
            self.model = SiameseQualityModel(checkpoint, device='cpu')
            self.checkpoint = checkpoint_path
        return self.model

    @staticmethod
    def model_files(config: dict) -> List[str]:
        """For the pre-run check (SIGHTING-167): the Siamese checkpoint when enabled; without it selection degrades."""
        siamese = config.get("siamese") or {}
        return [siamese["checkpoint_path"]] if siamese.get("enabled") and siamese.get("checkpoint_path") else []

    def release(self) -> None:
        """SIGHTING-117: drop the model and collect now (the checkpoint is kept: the next ``get`` reloads)."""
        if self.model is not None:
            self.model = None
            gc.collect()


@dataclass
class PickInputs:
    scores: Any                                    # the score source the strategies read (the pipeline context)
    scene_clusters: Dict[int, List[str]]
    scene_embeddings: Dict[str, Any]
    scene_cluster_labels: Dict[str, int]
    taken_at: Dict[str, Any] = field(default_factory=dict)   # photo -> capture time (None unknown)
    face_clusters: Optional[Dict] = None           # scene -> face sub-clusters, used when the config says so
    siamese_model: Optional[object] = None
    progress: Optional[Callable[[str, float, str], None]] = None
    soft: Dict[str, float] = field(default_factory=dict)        # spec-127: photos filter_quality kept as soft
    sharpness: Dict[str, float] = field(default_factory=dict)   # photo -> the sharpness filter_quality judged


@dataclass
class PickResult:
    selected: List[str] = field(default_factory=list)
    near_dup_of: Dict[str, str] = field(default_factory=dict)
    moment_twin_of: Dict[str, str] = field(default_factory=dict)   # spec-127: removed pick -> the kept frame
    composite_scores: Dict[str, float] = field(default_factory=dict)
    quality_scores: Dict[str, float] = field(default_factory=dict)
    person_penalties: Dict[str, float] = field(default_factory=dict)
    occlusion_penalties: Dict[str, float] = field(default_factory=dict)
    tilt_penalties: Dict[str, float] = field(default_factory=dict)
    decisions: List[StepDecision] = field(default_factory=list)


@dataclass(frozen=True)
class _Group:
    images: List[str]
    noise: bool = False                            # photos in no scene: each judged alone
    progress: Optional[Tuple[float, str]] = None   # reported after the group is picked


def _face_groups(face_clusters: Dict, include_noise: bool) -> Iterator[_Group]:
    for scene_id, subclusters in face_clusters.items():
        if is_noise(scene_id):
            if include_noise:
                yield _Group(list(dict.fromkeys(img for sub in subclusters.values() for img in sub.get("images", []))),
                             noise=True)
            continue
        for subcluster_id, subcluster in subclusters.items():
            images = subcluster.get("images", [])
            yield _Group(images, progress=_face_note(len(face_clusters), scene_id, subcluster_id) if images else None)


def _face_note(n_scenes: int, scene_id, subcluster_id) -> Tuple[float, str]:
    return 0.5 + 0.5 * (scene_id + 1) / n_scenes, f"Processing scene {scene_id}, subcluster {subcluster_id}"


def _scene_groups(scene_clusters: Dict, include_noise: bool) -> Iterator[_Group]:
    for cluster_id, image_paths in scene_clusters.items():
        if is_noise(cluster_id):
            if include_noise:
                yield _Group(image_paths, noise=True)
            continue
        yield _Group(image_paths, progress=(0.5 + 0.5 * (cluster_id + 1) / len(scene_clusters),
                                            f"Processing cluster {cluster_id}"))


def cosine(emb1, emb2) -> Optional[float]:
    """Cosine similarity of two embeddings; None when one is missing or zero."""
    if emb1 is None or emb2 is None:
        return None
    norm1, norm2 = np.linalg.norm(emb1), np.linalg.norm(emb2)
    if norm1 == 0 or norm2 == 0:
        return None
    return float(np.dot(emb1, emb2) / (norm1 * norm2))


@dataclass(frozen=True)
class _Cluster:
    """What a cluster's decisions depend on besides the photo: its size, the threshold, whether the best was kept
    only because none cleared the threshold."""
    n: int
    min_threshold: float
    fallback: bool


def _rank_decision(rank: int, score: float, picked: bool, cluster: _Cluster) -> Tuple[str, str]:
    """(decision, reason) of the photo ranked ``rank`` in its cluster."""
    if picked:
        reason = f"Best in cluster (score {score:.2f})" if rank == 1 else f"Rank {rank} in cluster (score {score:.2f})"
        return "selected", reason
    if score < cluster.min_threshold and not cluster.fallback:
        return "rejected", f"Score {score:.2f} < threshold {cluster.min_threshold}"
    return "rejected", f"Outranked (rank {rank}/{cluster.n}, score {score:.2f})"


class BestPicker:
    """``calc(PickInputs) -> PickResult``: the picks of every scene, the scores behind them and a decision each."""

    def __init__(self, config: dict, scorers: Optional[Scorers] = None):
        self.config = config
        self.scorers = scorers or Scorers.from_config(config)
        self.max_per_cluster = config.get("max_images_per_cluster", 2)
        self.min_threshold = config.get("min_score_threshold", 0.4)
        self.dissimilarity = config.get("dissimilarity_threshold", 0.85)
        self.minutes = config.get("near_dup_minutes", 10)

    def calc(self, inputs: PickInputs) -> PickResult:
        strategy = self.config.get("quality_strategy", "siamese_refinement")
        if strategy in SIAMESE_STRATEGIES and not inputs.siamese_model:
            logger.warning(f"Quality strategy '{strategy}' requires Siamese model "
                           f"but model not loaded. Falling back to base quality only.")
        result = PickResult()
        total_clusters = 0
        left_out = self._soft_frames_out(inputs, result)
        for group in self._groups(inputs):
            images = [p for p in group.images if p not in left_out]
            if group.noise:
                result.selected.extend(self.pick_unclustered(inputs, images, result))
                continue
            total_clusters += 1
            result.selected.extend(self.pick_from_cluster(inputs, images, result))
            if group.progress is not None:
                self._progress(inputs, *group.progress)
        self._one_frame_per_moment(inputs, result)
        result.near_dup_of = self._near_duplicates(inputs, result.selected)
        self._progress(inputs, 1.0, f"Selected {len(result.selected)} images from {total_clusters} clusters")
        return result

    def _groups(self, inputs: PickInputs) -> Iterator[_Group]:
        """Face sub-clusters when asked for and present, else the scene clusters."""
        include_noise = self.config.get("include_noise", True)
        if self.config.get("use_face_subclusters", True) and inputs.face_clusters:
            return _face_groups(inputs.face_clusters, include_noise)
        return _scene_groups(inputs.scene_clusters, include_noise)

    @staticmethod
    def _progress(inputs: PickInputs, fraction: float, message: str) -> None:
        if inputs.progress is not None:
            inputs.progress(STEP, fraction, message)

    def _soft_frames_out(self, inputs: PickInputs, result: PickResult) -> set:
        """spec-127 R6: soft photos with a sharper frame of the same moment, left out of selection."""
        if not inputs.soft:
            return set()
        candidates = [p for paths in inputs.scene_clusters.values() for p in paths]
        removed = SoftFrames(self.dissimilarity, self.minutes).calc(SoftInputs(
            soft=inputs.soft, sharpness=inputs.sharpness, candidates=candidates,
            embeddings=inputs.scene_embeddings, taken_at=inputs.taken_at)).removed
        for photo, twin in removed.items():
            result.decisions.append(StepDecision(
                item_id=photo, item_type="image", step=STEP, decision="rejected",
                reason=f"Soft (sharpness {inputs.soft[photo]:.2f}); a sharper frame of this moment exists",
                config_used={"near_dup_minutes": self.minutes, "dissimilarity_threshold": self.dissimilarity},
                metrics={"sharpness": round(inputs.soft[photo], 3), "sharper_frame": twin}))
        return set(removed)

    def _one_frame_per_moment(self, inputs: PickInputs, result: PickResult) -> None:
        """spec-127 R7 R8: picks of one moment (any group or scene) keep one frame; the others are removed."""
        cfg = {"enabled": True, "similarity": self.dissimilarity, "minutes": self.minutes, "confident_only": True,
               "rank": "penalty_iqa", **(self.config.get("moment_dedup") or {})}
        if not cfg["enabled"]:
            return
        chooser = MomentChooser.from_scores(inputs.scores, result.person_penalties, result.composite_scores,
                                            rank=cfg["rank"])
        dedup = MomentDedup(cfg["similarity"], cfg["minutes"], cfg["confident_only"]).calc(MomentInputs(
            picks=result.selected, embeddings=inputs.scene_embeddings, taken_at=inputs.taken_at, chooser=chooser))
        result.selected, result.moment_twin_of = dedup.kept, dedup.twin_of
        for photo, twin in dedup.twin_of.items():
            result.decisions.append(StepDecision(
                item_id=photo, item_type="image", step=STEP, decision="rejected",
                reason=f"Same moment as another pick (similarity {dedup.similarity[photo]:.2f}); that frame was kept",
                config_used={f"moment_dedup.{k}": v for k, v in cfg.items()},
                metrics={"composite_score": round(result.composite_scores.get(photo, 0.0), 3), "kept_frame": twin}))

    def _near_duplicates(self, inputs: PickInputs, selected: List[str]) -> dict:
        """spec-118 R14 / SIGHTING-162: which pick (one) each unpicked scene photo duplicates."""
        return NearDuplicates(threshold=self.dissimilarity, max_minutes=self.config.get("near_dup_minutes", 10),
                              ).calc(NearDupInputs(labels=inputs.scene_cluster_labels, picks=selected,
                                                   embeddings=inputs.scene_embeddings,
                                                   taken_at=inputs.taken_at)).near_dup_of

    def composite_scores(self, inputs: PickInputs, image_paths: List[str], result: PickResult) -> Scored:
        """(photo, composite) for each photo; the breakdown is kept in ``result`` (spec-084: Results shows why)."""
        scored = []
        for image_path in image_paths:
            quality = self.scorers.quality.compute_quality(image_path, inputs.scores, inputs.siamese_model,
                                                           image_paths)
            person = self.scorers.person.compute_penalty(image_path, inputs.scores)
            occlusion = self.scorers.occlusion.compute_penalty(image_path, inputs.scores)
            tilt = self.scorers.tilt.compute_penalty(image_path, inputs.scores)
            result.quality_scores[image_path] = quality
            result.person_penalties[image_path] = person
            result.occlusion_penalties[image_path] = occlusion
            result.tilt_penalties[image_path] = tilt
            scored.append((image_path, quality + person + occlusion + tilt))
        return scored

    def _above_threshold(self, scored: Scored) -> Tuple[Scored, bool]:
        """The photos at or over the threshold, by score; the best alone (and True) when none is."""
        kept = [(path, score) for path, score in scored if score >= self.min_threshold]
        fallback = not kept
        if fallback and scored:
            kept = [max(scored, key=lambda x: x[1])]
            logger.debug(f"No images above threshold {self.min_threshold}, "
                         f"keeping best: {kept[0][0]} (score={kept[0][1]:.3f})")
        kept.sort(key=lambda x: x[1], reverse=True)
        return kept, fallback

    def pick_from_cluster(self, inputs: PickInputs, image_paths: List[str], result: PickResult) -> List[str]:
        """The best photos of one cluster, and a decision for each of its photos."""
        if not image_paths:
            return []
        scored = self.composite_scores(inputs, image_paths, result)
        result.composite_scores.update(scored)
        kept, fallback = self._above_threshold(scored)
        selected = self.pick_dissimilar(inputs, kept)
        self._cluster_decisions(scored, set(selected), fallback, result)
        return selected

    def _cluster_decisions(self, scored: Scored, picked: set, fallback: bool, result: PickResult) -> None:
        cfg = {"max_images_per_cluster": self.max_per_cluster, "min_score_threshold": self.min_threshold,
               "dissimilarity_threshold": self.dissimilarity}
        # spec-118 R10 / SIGHTING-150: rank over the score order (stable, like the kept list), not input order
        by_score = sorted(scored, key=lambda x: x[1], reverse=True)
        cluster = _Cluster(n=len(scored), min_threshold=self.min_threshold, fallback=fallback)
        for rank, (path, score) in enumerate(by_score, 1):
            decision, reason = _rank_decision(rank, score, path in picked, cluster)
            result.decisions.append(StepDecision(
                item_id=path, item_type="image", step=STEP, decision=decision, reason=reason, config_used=cfg,
                metrics={"composite_score": round(score, 3), "rank": rank, "cluster_size": len(scored)}))

    def pick_unclustered(self, inputs: PickInputs, image_paths: List[str], result: PickResult) -> List[str]:
        """Photos in no scene (NOISE_LABEL): each is its own moment, kept iff it clears the threshold.

        SIGHTING-146: pooling them as one scene made unrelated photos compete for a few slots.
        No keep-the-best fallback: for a group of one it would keep every photo.
        """
        cfg = {"min_score_threshold": self.min_threshold, "unclustered": True}
        selected = []
        for image_path in image_paths:
            # scored alone: quality strategies rank within the group they are given
            [(path, score)] = self.composite_scores(inputs, [image_path], result)
            result.composite_scores[path] = score
            kept = score >= self.min_threshold
            if kept:
                selected.append(path)
            result.decisions.append(StepDecision(
                item_id=path, item_type="image", step=STEP, decision="selected" if kept else "rejected",
                reason=(f"In no scene; score {score:.2f} >= threshold {self.min_threshold}" if kept
                        else f"In no scene; score {score:.2f} < threshold {self.min_threshold}"),
                config_used=cfg, metrics={"composite_score": round(score, 3), "rank": 1, "cluster_size": 1}))
        return selected

    def pick_dissimilar(self, inputs: PickInputs, scored: Scored) -> List[str]:
        """The best, then each next photo not too similar to a pick, up to ``max_images_per_cluster``."""
        if not scored:
            return []
        selected = [scored[0][0]]
        for image_path, _ in scored[1:]:
            if len(selected) >= self.max_per_cluster:
                break
            if self.is_dissimilar(inputs, image_path, selected):
                selected.append(image_path)
            else:
                logger.debug(f"Skipping {image_path}: too similar to selected images")
        return selected

    def is_dissimilar(self, inputs: PickInputs, image_path: str, selected: List[str]) -> bool:
        """No pick at or over ``dissimilarity_threshold`` similar (a pair without embeddings does not count)."""
        emb = inputs.scene_embeddings
        for selected_path in selected:
            similarity = cosine(emb.get(image_path), emb.get(selected_path))
            if similarity is not None and similarity >= self.dissimilarity:
                return False
        return True
