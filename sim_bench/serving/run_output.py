"""Everything the regular pages need from a finished run, as plain JSON (spec-116 R4).

The worker builds a ``RunOutput`` from its finished context and writes ``results/run_output.json``; the control
plane reads it back, points it at the original photos (:meth:`RunOutput.remap`) and hands it to ``RunPersister``.
No pictures, no framework objects: the same file comes back from this PC and from the L4.

``build_image_metrics`` (moved from ``PipelineService``) is the one extraction of per-image metrics from a context;
it belongs with the output it fills. Its parts are small named readers (face scores, the InsightFace face rows).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from sim_bench.api.schemas.result import ImageMetrics

__all__ = ["RunOutput", "build_image_metrics", "build_reason_by_path"]

_PX_FIELDS = ("x_px", "y_px", "w_px", "h_px")


def build_reason_by_path(step_decisions) -> dict:
    """Map each image path to its most informative "why" reason. spec-084.

    Images filtered early (e.g. ``filter_quality``) never reach ``select_best``,
    so a select_best-only reason would be blank for exactly the filtered images
    the user wants explained. Priority, highest first (decisions arrive in step order):

    1. the last ``select_best`` decision (the final word on a photo that got that far);
    2. the first ``rejected`` decision (spec-118 R9, SIGHTING-149: the filter that removed the photo,
       not the "Person detected" note ``detect_persons`` wrote before it);
    3. the first decision of any kind.
    """
    reason_by_path: dict = {}
    rank_by_path: dict = {}          # priority of the reason held now: 3 select_best, 2 rejected, 1 other
    for d in (step_decisions or []):
        if d.item_type != "image":
            continue  # face-level decisions aren't per-image reasons
        rank = 3 if d.step == "select_best" else 2 if d.decision == "rejected" else 1
        held = rank_by_path.get(d.item_id, 0)
        if rank > held or (rank == 3 and held == 3):
            reason_by_path[d.item_id] = d.reason
            rank_by_path[d.item_id] = rank
    return reason_by_path


_FACE_SCORES = ("face_pose_scores", "face_eyes_scores", "face_smile_scores")


def _face_scores(context, cache_keys) -> List[List[Optional[float]]]:
    """[pose, eyes, smile] values found for the ``<path>:face_<index>`` keys, in key order; missing keys skipped.
    A key scored None (spec-127: eyes not read) stays as None, so later faces keep their positions."""
    found: List[List[Optional[float]]] = [[], [], []]
    for key in cache_keys:
        for values, name in zip(found, _FACE_SCORES):
            scores = getattr(context, name)
            if key in scores:
                values.append(scores[key])
    return found


def _either_path(mapping, path_normalized: str, path: str) -> Any:
    """``mapping`` under the forward-slash path, else the path as given; ``{}`` when neither or no mapping."""
    if not mapping:
        return {}
    return mapping.get(path_normalized) or mapping.get(path, {})


def _forward(path: str) -> str:
    return path.replace('\\', '/')


def _per_image_face_scores(context, path: str, path_normalized: str, insightface_faces) -> List[List[float]]:
    """Face scores are keyed by cache key: the MediaPipe faces' keys first, the InsightFace faces' when MediaPipe
    gave no pose score (spec-085: moved as it was)."""
    faces = context.faces.get(path, [])
    keys = [f"{_forward(str(face.original_path))}:face_{face.face_index}" for face in faces]
    scores = _face_scores(context, keys)
    if not scores[0] and insightface_faces:
        more = _face_scores(context, [f"{path_normalized}:face_{f.get('face_index', 0)}" for f in insightface_faces])
        scores = [have + extra for have, extra in zip(scores, more)]
    return scores


def _filter_entry(face_info: Dict) -> Optional[Dict]:
    """The face's filter scores and box for the UI overlay; None when it has neither."""
    filter_scores = face_info.get('filter_scores', {})
    face_bbox = face_info.get('bbox')  # {x, y, w, h, x_px, y_px, w_px, h_px}
    if not (filter_scores or face_bbox):
        return None
    entry = {
        'face_index': face_info.get('face_index', 0),
        'confidence': filter_scores.get('confidence') or face_info.get('confidence'),
        'bbox_ratio': filter_scores.get('bbox_ratio'),
        'relative_size': filter_scores.get('relative_size'),
        'eye_ratio': filter_scores.get('eye_ratio'),
        'filter_passed': face_info.get('filter_passed', True),
    }
    if face_bbox:
        entry['bbox'] = face_bbox  # Include face bounding box for UI overlay
    return entry


def _frontal_entry(face_info: Dict) -> Dict:
    frontal_scores_data = face_info.get('frontal_scores', {})
    return {
        'face_index': face_info.get('face_index', 0),
        'frontal_score': face_info.get('frontal_score'),
        'eye_bbox_ratio': frontal_scores_data.get('eye_bbox_ratio'),
        'asymmetry': frontal_scores_data.get('asymmetry'),
        'is_clusterable': face_info.get('is_clusterable', True),
    }


def _values(faces, name: str) -> list:
    return [f[name] for f in faces if f.get(name) is not None]


def _passed_face_metrics(passed) -> Dict:
    """Frontal scores, best frontal score, best centrality and roll angles of the faces that passed filtering."""
    frontal = [_frontal_entry(f) for f in passed if f.get('frontal_score') is not None]
    return dict(
        frontal_scores=frontal or None,
        best_frontal_score=max((f['frontal_score'] for f in frontal), default=None),
        best_centrality=max(_values(passed, 'centrality'), default=None),
        roll_angles=_values(passed, 'roll_angle') or None,
    )


def _insightface_metrics(insightface_data: Dict) -> Dict:
    """Filter scores of every InsightFace face; the frontal metrics only of the faces that passed."""
    faces = insightface_data.get('faces', [])
    return dict(
        filter_stats=insightface_data.get('filter_stats', {}) or None,
        filter_scores=[e for e in map(_filter_entry, faces) if e] or None,
        frontal_stats=insightface_data.get('frontal_stats', {}) or None,
        **_passed_face_metrics([f for f in faces if f.get('filter_passed', True)]),
    )


def build_image_metrics(context, path: str, reason_by_path: dict = None, selected=None) -> dict:
    """Build complete metrics dict for a single image.

    Face scoring steps store scores keyed by cache key
    (``"<path>:face_<index>"``), not by image path.  This helper
    collects per-face values back into a list keyed by the image path
    so that they are persisted correctly in the database.

    ``reason_by_path`` (spec-084): optional {path: select_best reason} map
    so the Results table can show *why* an image was selected/filtered.
    ``selected`` (spec-116): the run's picks by input path; default ``context.selected_images``.
    """
    path_normalized = _forward(path)                    # steps key their caches with forward slashes
    person_data = _either_path(getattr(context, 'persons', None), path_normalized, path)
    insightface_data = _either_path(getattr(context, 'insightface_faces', None), path_normalized, path)
    insightface_faces = insightface_data.get('faces', [])
    pose_scores, eyes_scores, smile_scores = _per_image_face_scores(context, path, path_normalized,
                                                                    insightface_faces)
    # spec-085 (C-lite): build the canonical ImageMetrics directly. The schema
    # is the single definition of the shape; this function only supplies the
    # values (the bespoke extraction from context). Returns a dict for the
    # JSON column. Field names/types are validated against the schema here.
    return ImageMetrics(
        path=path,
        iqa_score=context.iqa_scores.get(path),
        ava_score=context.ava_scores.get(path),
        sharpness=context.sharpness_scores.get(path),
        cluster_id=context.scene_cluster_labels.get(path),
        face_count=len(context.faces.get(path, [])) or len(insightface_faces),
        face_pose_scores=pose_scores or None,
        face_eyes_scores=eyes_scores or None,
        face_smile_scores=smile_scores or None,
        composite_score=context.composite_scores.get(path),
        # spec-084: composite breakdown + the human-readable decision reason.
        quality_score=context.quality_scores.get(path),
        person_penalty=context.person_penalties.get(path),
        filter_reason=(reason_by_path or {}).get(path),
        is_selected=path in (context.selected_images if selected is None else selected),
        # InsightFace-specific metrics
        person_detected=person_data.get('person_detected'),
        body_facing_score=person_data.get('body_facing_score'),
        person_confidence=person_data.get('confidence'),
        **_insightface_metrics(insightface_data),
    ).model_dump()


def _face_subclusters(context) -> Optional[Dict]:
    if not context.face_clusters:
        return None
    return {
        str(scene_id): {
            str(sub_id): {
                "face_count": sub.get("face_count", "0"),
                "images": sub.get("images", []),
                "has_faces": sub.get("has_faces", False),
                "identity": sub.get("identity", ""),
            }
            for sub_id, sub in subclusters.items()
        }
        for scene_id, subclusters in context.face_clusters.items()
    }


def _jsonable(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (set, tuple)):
        return list(value)
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def _scaled_box(box: Optional[List[float]], scale: float) -> Optional[List[float]]:
    """``[x, y, w, h]``: pixels (any value over 1.5, the rule ``_normalized_bbox`` uses) scale; [0,1] stays."""
    if not box or max(box) <= 1.5:
        return box
    return [v * scale for v in box]


def _selected_inputs(context) -> List[str]:
    """The picks by input photo: a straightened pick's derived file is folded back (spec-116 R5)."""
    folded = getattr(context, "straightened_from", {}) or {}
    return [folded.get(str(p), str(p)) for p in (context.selected_images or [])]


def _people(context) -> List[Dict]:
    from sim_bench.api.services.people_service import people_payload

    clusters = context.refined_people_clusters or context.people_clusters
    return people_payload(clusters, context.people_thumbnails or None, context.attachment_decisions or None)


def _decision_dicts(step_decisions) -> Optional[List[Dict]]:
    return [{"item_id": d.item_id, "item_type": d.item_type, "step": d.step, "decision": d.decision,
             "reason": d.reason, "config_used": d.config_used, "metrics": d.metrics}
            for d in (step_decisions or [])] or None


def _scale_face_boxes(metrics: Dict, scale: float) -> None:
    """The pixel fields of each face box in ``metrics`` (in place) times ``scale``."""
    for face in metrics.get("filter_scores") or []:
        bbox = face.get("bbox") or {}
        for name in _PX_FIELDS:
            if bbox.get(name) is not None:
                bbox[name] = bbox[name] * scale


def _remap_person(person: Dict, path_map) -> None:
    """A person's face boxes and thumbnail box in the original's pixels (in place)."""
    for face in person["face_instances"]:
        face["bbox"] = _scaled_box(face.get("bbox"), path_map.scale(face["image_path"]))
    thumb = person.get("thumbnail_image_path")
    person["thumbnail_bbox"] = _scaled_box(person.get("thumbnail_bbox"), path_map.scale(thumb) if thumb else 1.0)
    if thumb and path_map.original(thumb) == thumb and person["face_instances"]:
        # a crop file the worker wrote (legacy pipelines): not returned, so use a face in its photo
        first = person["face_instances"][0]
        person["thumbnail_image_path"], person["thumbnail_bbox"] = first["image_path"], first.get("bbox")


def _walk_paths(value: Any, path_map) -> Any:
    """Every string and dict key that IS a staged path, mapped to the original; free text left alone."""
    if isinstance(value, str):
        return path_map.original(value)
    if isinstance(value, list):
        return [_walk_paths(v, path_map) for v in value]
    if isinstance(value, dict):
        return {_walk_paths(k, path_map) if isinstance(k, str) else k: _walk_paths(v, path_map)
                for k, v in value.items()}
    return value


@dataclass
class RunOutput:
    total_images: int = 0
    filtered_images: int = 0
    image_metrics: Dict[str, Dict] = field(default_factory=dict)
    scene_clusters: Dict[str, List[str]] = field(default_factory=dict)
    face_subclusters: Optional[Dict] = None
    selected_images: List[str] = field(default_factory=list)
    people: List[Dict] = field(default_factory=list)
    step_decisions: Optional[List[Dict]] = None
    step_timings: Dict[str, int] = field(default_factory=dict)
    siamese_comparisons: List = field(default_factory=list)
    total_duration_ms: Optional[int] = None
    fc_export_dir: Optional[str] = None

    @classmethod
    def from_context(cls, context, result) -> "RunOutput":
        """``result`` is the executor's ``PipelineResult``. Picks are named by their input photo: a straightened
        pick's derived file stays on the worker, so ``straightened_from`` is folded back here (spec-116 R5)."""
        selected = _selected_inputs(context)
        reasons = build_reason_by_path(context.step_decisions)   # spec-084: built once
        return cls(
            total_images=len(context.image_paths),
            filtered_images=len(context.active_images),
            # Built once and reused: the blob column AND the normalized tables (spec-086) derive from it
            image_metrics={str(p): build_image_metrics(context, str(p), reasons, selected)
                           for p in context.image_paths},
            scene_clusters={str(k): [str(p) for p in v] for k, v in (context.scene_clusters or {}).items()},
            face_subclusters=_face_subclusters(context),
            selected_images=selected,
            people=_people(context),
            step_decisions=_decision_dicts(context.step_decisions),
            step_timings={r.step_name: r.duration_ms for r in result.step_results},
            siamese_comparisons=context.siamese_comparisons or [],
            total_duration_ms=result.total_duration_ms,
            fc_export_dir=context.fc_export_dir,
        )

    def to_json(self) -> str:
        return json.dumps(asdict(self), default=_jsonable)

    @classmethod
    def from_json(cls, text: str) -> "RunOutput":
        return cls(**json.loads(text))

    def remap(self, path_map) -> "RunOutput":
        """A copy that names the original photos, with pixel boxes in the original's pixels ([0,1] boxes stay).

        Paths also sit inside nested values (decisions, comparisons, ``<path>:face_N`` keys), so every string
        and dict key that IS a staged path is mapped; free text is left alone."""
        data = asdict(self)
        for path, metrics in data["image_metrics"].items():
            _scale_face_boxes(metrics, path_map.scale(path))
        for person in data["people"]:
            _remap_person(person, path_map)
        return RunOutput(**_walk_paths(data, path_map))
