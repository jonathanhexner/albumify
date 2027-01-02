"""The select_best step's config schema (JSON schema, shown by the UI and the step catalogue): every key
``BestPicker`` reads, with its default. Moved out of ``sim_bench/pipeline/steps/select_best.py`` unchanged so the
step file stays thin (spec-053 convention, spec-120 gate v2)."""
from __future__ import annotations

__all__ = ["SELECT_BEST_SCHEMA"]

_PERSON_PENALTIES = {
    "type": "object",
    "properties": {
        "face_occlusion": {"type": "number", "default": -0.3},
        "body_not_facing": {"type": "number", "default": -0.1},
        "eyes_closed": {"type": "number", "default": -0.15},
        "not_smiling": {"type": "number", "default": -0.05},
        "face_turned": {"type": "number", "default": -0.1},
        "max_penalty": {"type": "number", "default": -0.7}
    },
    "description": "Penalty values for portrait issues"
}

_OCCLUSION_PENALTY = {
    "type": "object",
    "properties": {
        "enabled": {"type": "boolean", "default": True},
        "gate": {"type": "number", "default": 0.8},
        "weight": {"type": "number", "default": -0.35},
        "tile_threshold": {"type": "number", "default": 0.5},
        "max_penalty": {"type": "number", "default": -0.5}
    },
    "description": "spec-097: lens-occlusion penalty; 0 unless "
                   "P(occluded) >= gate (needs score_occlusion upstream)"
}

_TILT_PENALTY = {
    "type": "object",
    "properties": {
        "enabled": {"type": "boolean", "default": True},
        "conf_gate": {"type": "number", "default": 0.5},
        "gate_deg": {"type": "number", "default": 3.0},
        "slope": {"type": "number", "default": 0.02},
        "cap": {"type": "number", "default": 0.15},
        "fov_weight": {"type": "number", "default": 0.4},
        "min_retained_area": {"type": "number", "default": 0.70},
        "prominent_person_frac": {"type": "number", "default": 0.15}
    },
    "description": "spec-099/101: crooked-photo penalty scaled by fixability — "
                   "small FOV cost if cleanly straightenable, full angle penalty "
                   "if the crop would clip a prominent person (needs score_tilt + "
                   "detect_persons upstream)"
}

SELECT_BEST_SCHEMA = {
    "type": "object",
    "properties": {
        "max_images_per_cluster": {
            "type": "integer",
            "default": 2,
            "minimum": 1,
            "description": "Maximum images to select per cluster"
        },
        "min_score_threshold": {
            "type": "number",
            "default": 0.4,
            "description": "Minimum composite score to keep an image"
        },
        "dissimilarity_threshold": {
            "type": "number",
            "default": 0.85,
            "description": "Embedding similarity threshold for dissimilar images"
        },
        "near_dup_minutes": {
            "type": "number",
            "default": 10,
            "description": "spec-118 R14: an unpicked photo is a near-duplicate of a pick of its scene "
                           "only if at least dissimilarity_threshold similar AND within this many minutes"
        },
        "moment_dedup": {
            "type": "object",
            "properties": {
                "enabled": {"type": "boolean", "default": True},
                "similarity": {"type": "number", "default": 0.85},
                "minutes": {"type": "number", "default": 10},
                "confident_only": {"type": "boolean", "default": True},
            },
            "description": "spec-127: after selection, picks of one moment across face groups and scenes keep one "
                           "frame (person penalty, then IQA)"
        },
        "quality_strategy": {
            "type": "string",
            "default": "siamese_refinement",
            "description": "Quality scoring strategy: weighted_average, siamese_refinement, siamese_tournament"
        },
        "quality_weights": {
            "type": "object",
            "properties": {
                "iqa": {"type": "number", "default": 0.3},
                "ava": {"type": "number", "default": 0.7}
            },
            "description": "Weights for image quality score"
        },
        "siamese_refinement": {
            "type": "object",
            "properties": {
                "top_n": {"type": "integer", "default": 3},
                "boost_range": {"type": "number", "default": 0.1}
            },
            "description": "Config for Siamese refinement strategy"
        },
        "person_penalties": _PERSON_PENALTIES,
        "occlusion_penalty": _OCCLUSION_PENALTY,
        "tilt_penalty": _TILT_PENALTY,
        "siamese": {
            "type": "object",
            "properties": {
                "enabled": {"type": "boolean", "default": True},
                "checkpoint_path": {"type": "string"}
            },
            "description": "Siamese model config"
        },
        "use_face_subclusters": {
            "type": "boolean",
            "default": True,
            "description": "Use face subclusters if available"
        },
        "include_noise": {
            "type": "boolean",
            "default": True,
            "description": "Include noise cluster (-1) in selection"
        }
    }
}
