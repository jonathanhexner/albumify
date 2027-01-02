"""spec-120 T7.3: each light Modal image installs every package its functions import, so a deploy does not fail on the
first request with ``ModuleNotFoundError`` (the real deploy waits for ~31 Dec; this is what can be checked here).

For each image in ``sim_bench/serving/modal_app.py`` (read with ast, Modal not needed): import the modules its
functions use in a fresh interpreter, list the third-party top-level modules that got loaded, map them to the
distributions that provide them, and require each to be in the image's ``pip_install`` list or a dependency of one
(resolved from this machine's installed metadata). ``modal`` itself is in every Modal image.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path
from typing import Dict, List, Set

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODAL_APP = ROOT / "sim_bench" / "serving" / "modal_app.py"

# image -> the modules its functions import (at module top or inside the function), and packages used only at run
# time through a URL or a lazy import: psycopg (DATABASE_URL), boto3 (R2_*)
IMAGES = {
    "api_image": (["sim_bench.public_api.app", "sim_bench.public_api.deleter", "sim_bench.public_api.reports",
                   "sim_bench.storage.object_store"], ["psycopg", "boto3"]),
    "upload_image": (["sim_bench.control.db", "sim_bench.public_api.deleter", "sim_bench.public_api.limits",
                      "sim_bench.serving.run_rows", "sim_bench.serving.retention",
                      "sim_bench.serving.input_retention", "sim_bench.serving.runners",
                      "sim_bench.serving.job_scratch", "sim_bench.serving.feature_retention",
                      "sim_bench.serving.upload_stager", "sim_bench.serving.dispatcher",
                      "sim_bench.serving.queue_watcher", "sim_bench.storage.object_store"], ["psycopg", "boto3"]),
}
ALWAYS = {"modal"}
# imported inside try/except ImportError by a library, so the image works without them (checked in their sources)
OPTIONAL = {"defusedxml": "PIL/Image.py: XMP reading", "orjson": "fastapi/responses.py: ORJSONResponse"}
# a local package that has a lighter twin on the image
SAME = {"opencv-python": "opencv-python-headless", "opencv-contrib-python": "opencv-python-headless"}


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pip_list(image: str) -> List[str]:
    """The ``pip_install`` arguments of ``<image> = (modal.Image ... .pip_install(...))``."""
    for node in ast.walk(ast.parse(MODAL_APP.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == image for t in node.targets):
            out = []
            for call in ast.walk(node.value):
                if isinstance(call, ast.Call) and getattr(call.func, "attr", "") == "pip_install":
                    out += [ast.literal_eval(a) for a in call.args]
            return out
    raise AssertionError(f"{image} not found in modal_app.py")


def _closure(specs: List[str]) -> Set[str]:
    """The distributions ``specs`` install, with their dependencies (requested extras followed)."""
    seen: Set[str] = set()
    todo = []
    for spec in specs:
        m = re.match(r"([A-Za-z0-9_.\-]+)(\[([^\]]+)\])?", spec)
        todo.append((m.group(1), set((m.group(3) or "").split(",")) - {""}))
    while todo:
        name, extras = todo.pop()
        key = _norm(name)
        if key in seen:
            continue
        seen.add(key)
        try:
            requires = metadata.requires(name) or []
        except metadata.PackageNotFoundError:
            continue
        for req in requires:
            dep, _, marker = req.partition(";")
            extra = re.search(r"extra\s*==\s*['\"]([^'\"]+)", marker)
            if extra and extra.group(1) not in extras:
                continue
            if re.search(r"sys_platform\s*==\s*['\"]win32|platform_system\s*==\s*['\"]Windows", marker):
                continue
            d = re.match(r"\s*([A-Za-z0-9_.\-]+)(\[([^\]]+)\])?", dep)
            todo.append((d.group(1), set((d.group(3) or "").split(",")) - {""}))
    return seen


def _imported(modules: List[str]) -> Set[str]:
    """Third-party top-level modules loaded by importing ``modules`` in a fresh interpreter."""
    code = ("import json, sys\n"
            f"for m in {modules!r}: __import__(m)\n"
            "std = set(sys.stdlib_module_names)\n"
            "print(json.dumps(sorted({m.split('.')[0] for m in sys.modules} - std)))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    names = set(json.loads(out.stdout.strip().splitlines()[-1]))
    return {n for n in names if not n.startswith("_") and n not in {"sim_bench", "face_cluster", "geo_cluster"}
            and not n.startswith(("pywin", "win32", "pythoncom")) and n != "cython_runtime"}


@pytest.mark.parametrize("image", sorted(IMAGES))
def test_the_image_installs_what_its_code_imports(image):
    modules, runtime = IMAGES[image]
    provided = _closure(_pip_list(image)) | {_norm(a) for a in ALWAYS}
    by_module: Dict[str, List[str]] = metadata.packages_distributions()
    missing = {}
    for mod in sorted((_imported(modules) - set(OPTIONAL)) | set(runtime)):
        dists = [_norm(SAME.get(d, d)) for d in by_module.get(mod, [mod])]
        if not any(d in provided for d in dists):
            missing[mod] = dists
    assert not missing, f"{image} lacks: {missing}"


def test_the_public_api_and_the_sweep_are_light():
    """No torch on either image: a cold start must take seconds, and the sweep must run on the CPU app."""
    for image, (modules, _) in IMAGES.items():
        assert "torch" not in _imported(modules), image
