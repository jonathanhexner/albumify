"""Eye openness of each detected face, for the ``insightface_score_eyes`` step (spec-127 R2, R3).

    EyeScorer(config).calc(EyeInputs(faces))   -> EyeResult(scores)      scores[face_key] = 0..1, or None

A face is cropped with a margin, resized to ``target_size`` and read by MediaPipe Face Mesh (eye aspect ratio,
0.1 -> 0.0, 0.3 -> 1.0). Runs analyse 768 px copies, where most faces are small: a face under ``detail_below`` px is
cropped from the 1536 px detail copy staged beside the input when there is one (its box scaled), which agrees with
the original on open/closed for 86-97% of small faces against 68-77% for the 768 px crop (Slovakia, 1,194 faces).

``None`` = unknown: the face is under ``min_face_size``, its detection confidence is low, it cannot be cropped, or
Mesh finds no landmarks. It was 0.5 ("neutral") before, which a penalty rule could not tell from a real reading.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Mapping, Optional

import numpy as np

from sim_bench.pipeline.insightface_pipeline.face_cropper import InsightFaceCropper
from sim_bench.pipeline.utils.image_cache import get_image_cache
from sim_bench.portrait_analysis.eye_state import detect_eye_state
from sim_bench.serving.staging import detail_copy_of

logger = logging.getLogger(__name__)

__all__ = ["EyeInputs", "EyeResult", "EyeScorer"]


@dataclass(frozen=True)
class EyeInputs:
    faces: Mapping[str, dict]       # face key -> InsightFace face (bbox x_px/y_px/w_px/h_px, confidence, original_path)
    on_progress: Optional[Callable[[int, int], None]] = None


@dataclass
class EyeResult:
    scores: Dict[str, Optional[float]] = field(default_factory=dict)
    n_detail: int = 0               # faces cropped from the detail copy
    n_unread: int = 0               # faces scored None


class EyeScorer:
    def __init__(self, min_face_size: int = 30, min_confidence: float = 0.5, detail_below: int = 50,
                 crop_margin: float = 0.3, target_size: int = 256, ear_threshold: float = 0.2, mesh=None):
        self.min_face_size, self.min_confidence, self.detail_below = min_face_size, min_confidence, detail_below
        self.ear_threshold = ear_threshold
        self.cropper = InsightFaceCropper(margin=crop_margin, target_size=target_size)
        self._mesh = mesh

    @classmethod
    def from_config(cls, config: dict) -> "EyeScorer":
        keys = ("min_face_size", "min_confidence", "detail_below", "crop_margin", "target_size", "ear_threshold")
        return cls(**{k: config[k] for k in keys if k in config})

    def calc(self, inputs: EyeInputs) -> EyeResult:
        out = EyeResult()
        for i, (key, face) in enumerate(inputs.faces.items()):
            out.scores[key] = self.score(face, out)
            if inputs.on_progress is not None:
                inputs.on_progress(i + 1, len(inputs.faces))
        out.n_unread = sum(v is None for v in out.scores.values())
        logger.info("eyes: %d faces, %d unread, %d from the detail copy", len(out.scores), out.n_unread, out.n_detail)
        return out

    def score(self, face: dict, out: Optional[EyeResult] = None) -> Optional[float]:
        """The face's eye openness 0..1, or None when it cannot be read."""
        bbox = face.get("bbox", {})
        size = min(bbox.get("w_px", 0), bbox.get("h_px", 0))
        path = face.get("original_path")
        if size < self.min_face_size or face.get("confidence", 0.0) < self.min_confidence or path is None:
            return None
        crop, from_detail = self.crop(face, Path(path))
        if out is not None and from_detail:
            out.n_detail += 1
        return self.read(crop) if crop is not None else None

    def crop(self, face: dict, image_path: Path):
        """(RGB crop or None, True if it came from the detail copy)."""
        bbox = face.get("bbox", {})
        detail = detail_copy_of(image_path) if min(bbox.get("w_px", 0), bbox.get("h_px", 0)) < self.detail_below \
            else None
        if detail is None:
            return self.cropper.crop_face(image_path, bbox), False
        cache = get_image_cache()
        big = cache.get_pil(detail)
        scale = big.size[0] / cache.get_dimensions(image_path)[0]
        scaled = {k: bbox.get(k, 0) * scale for k in ("x_px", "y_px", "w_px", "h_px")}
        return self.cropper.crop_face(detail, scaled, image=np.array(big)), True

    def read(self, crop: np.ndarray) -> Optional[float]:
        """Eye openness of one face crop: mean eye aspect ratio mapped 0.1 -> 0, 0.3 -> 1; None without landmarks."""
        results = self._face_mesh().process(crop)
        if not results.multi_face_landmarks:
            return None
        eyes = detect_eye_state(results.multi_face_landmarks[0], crop.shape[:2], self.ear_threshold)
        ear = (eyes["left_ear"] + eyes["right_ear"]) / 2.0
        return float(max(0.0, min(1.0, (ear - 0.1) / 0.2)))

    def _face_mesh(self):
        if self._mesh is None:
            import mediapipe as mp
            self._mesh = mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1,
                                                         refine_landmarks=True, min_detection_confidence=0.5)
        return self._mesh
