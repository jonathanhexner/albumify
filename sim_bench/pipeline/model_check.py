"""Pre-run model check (SIGHTING-167): a run whose model files are missing fails before it starts, not mid-way.

A model-loading step names the files it may load with a ``model_files(config) -> [path]`` method (triage_content,
score_ava, score_occlusion, select_best); this module asks each step of a spec and checks them all at once in the models folder
(``sim_bench.model_hub.models_dir``). A step whose results are cached may not load its model, but it is listed anyway:
which images hit the cache is only known during the run.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List

import sim_bench.pipeline.steps.all_steps  # noqa: F401 -- registers all steps
from sim_bench.model_hub.models_dir import check_model_files, models_dir
from sim_bench.pipeline.registry import get_registry
from sim_bench.pipeline.spec import PipelineSpec

logger = logging.getLogger(__name__)

__all__ = ["check_spec_models", "spec_model_files"]


def spec_model_files(spec: PipelineSpec) -> List[str]:
    """The model files the spec's steps may load, in step order, without repeats."""
    registry = get_registry()
    files: List[str] = []
    for name in spec.steps:
        step = registry.get(name)
        lister = getattr(step, "model_files", None)
        for f in (lister(spec.step_configs.get(name) or {}) if lister else []):
            if f not in files:
                files.append(f)
    return files


def check_spec_models(spec: PipelineSpec) -> List[Path]:
    """Raise ``ModelFilesMissing`` naming every missing file; else return the resolved files."""
    files = spec_model_files(spec)
    logger.info("pre-run model check: %d steps, models dir %s", len(spec.steps), models_dir())
    return check_model_files(files)
