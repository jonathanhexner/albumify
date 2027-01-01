"""The one place that says where model files live (SIGHTING-167).

``models_dir()`` is ``$ALBUMIFY_MODELS_DIR`` when set, else ``<repo>/models`` (the code folder's own, as before:
on Modal that is ``/root/models``, the models Volume). ``resolve_model`` turns a model path as configs write it
(``models/album_app/ava_resnet50.pt``) or as code names it (``ram/ram_plus_swin_large_14m.pth``) into a file under
that folder; absolute paths are returned unchanged. ``check_model_files`` is the pre-run check.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Iterable, List, Union

logger = logging.getLogger(__name__)

MODELS_DIR_ENV = "ALBUMIFY_MODELS_DIR"
_REPO_ROOT = Path(__file__).resolve().parents[2]

__all__ = ["MODELS_DIR_ENV", "ModelFilesMissing", "check_model_files", "models_dir", "resolve_model"]


class ModelFilesMissing(ValueError):
    """One or more model files a run needs are not in the models folder (a ValueError, like a bad run spec)."""


def models_dir() -> Path:
    """``$ALBUMIFY_MODELS_DIR`` if set (and not blank), else ``<repo>/models``."""
    env = os.environ.get(MODELS_DIR_ENV, "").strip()
    return Path(env) if env else _REPO_ROOT / "models"


def resolve_model(path: Union[str, Path]) -> Path:
    """A model path -> its file. Absolute: unchanged. Relative: under ``models_dir()``, a leading ``models/`` dropped."""
    p = Path(path)
    if p.is_absolute():
        return p
    parts = p.parts
    if parts and parts[0] == "models":
        parts = parts[1:]
    return models_dir().joinpath(*parts)


def check_model_files(paths: Iterable[Union[str, Path]]) -> List[Path]:
    """Resolve ``paths``; raise ``ModelFilesMissing`` naming every one that is not a file. Returns the resolved list."""
    resolved = [resolve_model(p) for p in paths]
    missing = [str(p) for p in resolved if not p.is_file()]
    logger.info("model files: %d needed, %d missing, models dir %s", len(resolved), len(missing), models_dir())
    if missing:
        logger.error("model files missing from %s: %s", models_dir(), ", ".join(missing))
        raise ModelFilesMissing(
            f"{len(missing)} model file(s) missing from {models_dir()}: {', '.join(missing)}. "
            f"Copy them there, or set {MODELS_DIR_ENV} to the folder that holds them.")
    return resolved
