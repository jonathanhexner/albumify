"""SIGHTING-167: one models folder (ALBUMIFY_MODELS_DIR, default <repo>/models) and a pre-run check of its files."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from sim_bench.model_hub.models_dir import (MODELS_DIR_ENV, ModelFilesMissing, check_model_files, models_dir,
                                            resolve_model)
from sim_bench.pipeline.model_check import check_spec_models, spec_model_files
from sim_bench.pipeline.spec import PipelineSpec

REPO = Path(__file__).resolve().parents[2]
RUN_STEPS = ["discover_images", "triage_content", "score_ava", "score_occlusion", "extract_face_embeddings"]
NEEDED = ["ram/ram_plus_swin_large_14m.pth", "album_app/ava_resnet50.pt", "occlusion/clip_b32_gmax_v2.npz"]


@pytest.fixture
def models(tmp_path, monkeypatch) -> Path:
    """An empty models folder named by the env var."""
    monkeypatch.setenv(MODELS_DIR_ENV, str(tmp_path))
    return tmp_path


def _touch(root: Path, rel: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_bytes(b"x")


class ut_ModelsDir:
    def test_without_the_env_var_it_is_the_repo_models_folder(self, monkeypatch):
        monkeypatch.delenv(MODELS_DIR_ENV, raising=False)
        assert models_dir() == REPO / "models"
        assert resolve_model("models/album_app/ava_resnet50.pt") == REPO / "models" / "album_app" / "ava_resnet50.pt"

    def test_a_blank_env_var_is_ignored(self, monkeypatch):
        monkeypatch.setenv(MODELS_DIR_ENV, "  ")
        assert models_dir() == REPO / "models"

    def test_the_env_var_moves_every_model_path(self, models):
        assert models_dir() == models
        assert resolve_model("models/album_app/x.pt") == models / "album_app" / "x.pt"
        assert resolve_model("ram/ram_plus_swin_large_14m.pth") == models / "ram" / "ram_plus_swin_large_14m.pth"

    def test_an_absolute_path_passes_through(self, models, tmp_path):
        elsewhere = (tmp_path.parent / "elsewhere" / "m.pt").resolve()
        assert resolve_model(elsewhere) == elsewhere
        assert resolve_model(str(elsewhere)) == elsewhere


class ut_PreRunCheck:
    def test_it_names_every_missing_file_and_the_env_var(self, models):
        with pytest.raises(ModelFilesMissing) as err:
            check_model_files(["models/a.pt", "b/c.pt", "models/a.pt"])
        msg = str(err.value)
        assert str(models / "a.pt") in msg and str(models / "b" / "c.pt") in msg and MODELS_DIR_ENV in msg

    def test_the_steps_of_a_run_list_their_files(self):
        spec = PipelineSpec(steps=RUN_STEPS, step_configs={"extract_face_embeddings": {"backend": "insightface"}})
        files = [str(resolve_model(f).relative_to(models_dir())).replace("\\", "/") for f in spec_model_files(spec)]
        assert files == NEEDED

    def test_select_best_lists_the_siamese_only_when_enabled(self):
        siamese = {"checkpoint_path": "models/album_app/siamese_comparison_model.pt"}
        on = PipelineSpec(steps=["select_best"], step_configs={"select_best": {"siamese": {**siamese, "enabled": True}}})
        off = PipelineSpec(steps=["select_best"], step_configs={"select_best": {"siamese": siamese}})
        assert spec_model_files(on) == [siamese["checkpoint_path"]] and spec_model_files(off) == []

    def test_a_run_missing_all_its_models_fails_naming_each(self, models):
        with pytest.raises(ModelFilesMissing) as err:
            check_spec_models(PipelineSpec(steps=RUN_STEPS))
        for rel in NEEDED:
            assert str(models.joinpath(*rel.split("/"))) in str(err.value)

    def test_a_run_with_its_models_present_passes(self, models):
        for rel in NEEDED:
            _touch(models, rel)
        assert len(check_spec_models(PipelineSpec(steps=RUN_STEPS))) == 3


class ut_LoadersUseTheResolver:
    def test_the_occlusion_scorer_loads_its_artifact_from_the_models_folder(self, models):
        path = models / "occlusion" / "clip_b32_gmax_v2.npz"
        path.parent.mkdir(parents=True)
        np.savez(path, mean=np.zeros(3), scale=np.ones(3), coef=np.zeros(3), intercept=0.0, version="fake-v2")
        from sim_bench.occlusion_bench.scorer import OcclusionScorer
        assert OcclusionScorer().version == "fake-v2"

    def test_the_ava_step_looks_for_its_checkpoint_in_the_models_folder(self, models):
        from sim_bench.pipeline.steps.score_ava import ScoreAVAStep
        with pytest.raises(FileNotFoundError, match="AVA checkpoint not found") as err:
            ScoreAVAStep()._get_model("models/album_app/ava_resnet50.pt")
        assert str(models / "album_app" / "ava_resnet50.pt") in str(err.value)
