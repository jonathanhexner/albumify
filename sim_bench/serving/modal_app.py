"""Albumify curation on a Modal serverless GPU (spec-109 P2 / spec-106 serving worker).

This is the remote-GPU execution target: a Modal app that runs the real pipeline on an L4 GPU,
scale-to-zero (≈$0 idle). It is deployed to the USER's Modal account — Claude cannot auth or deploy it.

Two functions, smoke-first (prove the path before the heavy model upload):
  * `gpu_smoke`   — trivial: confirm CUDA is visible on the Modal GPU. Deploy + run this FIRST.
  * `curate`      — the real run: execute the pipeline on GPU over uploaded images → album result.

Models (~GBs: RAM++, InsightFace, DINOv2, YOLO, GeoCalib, CLIP, AVA) and the HF cache live on a Modal
Volume, uploaded ONCE — not baked into the image, not re-downloaded per cold start.

Quickstart (YOU run these — your account/billing):
    .venv/Scripts/python -m modal setup                       # browser auth, one time
    .venv/Scripts/python -m modal run sim_bench/serving/modal_app.py::gpu_smoke   # prove GPU
    # then upload models to the volume + deploy (see sim_bench/serving/README.md)

Size note: this is Modal's deployment manifest. ``modal deploy -m sim_bench.serving.modal_app`` reads the images,
volumes and functions from this one module, and tests/serving/test_modal_images.py, test_modal_gpu_choice.py and
test_no_fast_db_schedule.py read the images and schedules from this file's source. The work is in the modules each
function imports; each function body here is a few lines inside ``log_boundary``.
"""
from __future__ import annotations

import logging
import os

import modal

from sim_bench.serving.serving_config import load_serving_config
from sim_bench.utils.boundary_log import log_boundary

APP_NAME = "albumify-curator"
GPU_TYPE = "L4"  # the smoke test's GPU
# spec-117 R10: the job functions ask for these in order (Modal falls back when the first is unavailable); the list
# lives in configs/serving.yaml so the spend cap is checked against the dearest one.
GPU_TYPES = list(load_serving_config().gpu)
# spec-117 R13: DATABASE_URL + R2_* for the worker, from the Modal secret only (never in the image or a log)
CLOUD_SECRET = "albumify-cloud"

app = modal.App(APP_NAME)
# Separate CPU-only app: lets the free-tier data-path proof run while GPU functions are unbillable.
cpu_app = modal.App(APP_NAME + "-cpu")

# Persistent volumes: model weights + download caches (uploaded once, mounted every run) and the
# job store (a directory per job: staged inputs in, album.json out — spec-110 T2.1).
models_vol = modal.Volume.from_name("albumify-models", create_if_missing=True)
hf_cache_vol = modal.Volume.from_name("albumify-hf-cache", create_if_missing=True)
jobs_vol = modal.Volume.from_name("albumify-jobs", create_if_missing=True)
# spec-115 W3: photos stored once by content key (shared by every job, purged after 7 days unused). The feature
# cache is no longer a Volume: it lives in the database (spec-117 R12), shared with runs on the PC.
inputs_vol = modal.Volume.from_name("albumify-inputs", create_if_missing=True)

# --- light image: just enough to prove the GPU path (smoke) ---
smoke_image = modal.Image.debian_slim(python_version="3.11").pip_install(
    "torch==2.4.0",  # CUDA build resolved by Modal's GPU base
)

# --- full image: the pipeline's dependency set (CUDA). Mirrors the working .venv pins.
#     NOTE: this dep set is finicky (numpy<2 for pyiqa, transformers for RAM++, geocalib --no-deps,
#     onnxruntime-gpu for InsightFace). Expect to iterate on the FIRST deploy; that's why smoke
#     is separate and deployed first. ---
full_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("libgl1", "libglib2.0-0", "git", "build-essential")  # opencv/mediapipe libs; hdbscan builds
    # CUDA torch first so nothing below drags a different torch in.
    .pip_install("torch==2.4.0", "torchvision==0.19.0")
    # Mirror the working .venv pins (requirements.txt + pip freeze, 2026-10-09). Pins that matter:
    #   numpy<2 (pyiqa), transformers<5 (5.x refuses torch 2.4 and disables PyTorch -> RAM++ dies),
    #   protobuf 3.20 (mediapipe), one opencv variant only (SIGHTING-111).
    .pip_install(
        "numpy==1.26.4", "scipy==1.16.1", "scikit-learn==1.7.1", "scikit-image==0.26.0", "PyWavelets==1.9.0",
        "pandas==2.3.3", "pydantic==2.12.5", "pandera==0.31.1", "SQLAlchemy==2.0.46",
        "pyyaml", "tqdm", "pillow==11.3.0", "pillow-heif==1.2.1", "jinja2", "matplotlib",
        "opencv-contrib-python==4.11.0.86",
        "protobuf==3.20.3", "mediapipe==0.10.9",
        "insightface==0.7.3",
        "ultralytics==8.4.12", "sixdrepnet==0.1.6",
        "transformers==4.57.1", "timm==1.0.21", "pyiqa==0.1.15.post2", "hf_xet",
        "hdbscan==0.8.40", "umap-learn==0.5.11", "networkx==3.5",
        "clip-anytorch", "kornia==0.8.3", "kornia_rs==0.1.14", "fairscale==0.4.13",
        # spec-117: the worker writes to Neon (psycopg 3) and R2 (boto3); psutil for the job repo
        "psycopg[binary]==3.3.8", "boto3==1.43.0", "psutil", "python-dotenv",
    )
    # GeoCalib + RAM++ from git, --no-deps so they cannot replace the pinned torch/transformers.
    .pip_install("git+https://github.com/cvg/GeoCalib@97b8968e7798a66bf04fcf791fb535624241bda7",
                 extra_options="--no-deps")
    .pip_install("git+https://github.com/xinyu1205/recognize-anything.git@7cb804a8609e9f4b1a50b7f31436d2df40bb9481",
                 extra_options="--no-deps")
    # insightface depends on the CPU `onnxruntime` wheel, which shares the module name with
    # `onnxruntime-gpu` and shadows the CUDA provider. Make the GPU build the only one, last.
    .run_commands("pip uninstall -y onnxruntime onnxruntime-gpu && pip install onnxruntime-gpu==1.19.2")
    .pip_install("pyarrow==21.0.0", extra_options="--no-deps")
    # SIGHTING-129: protobuf 3.20.3 has no C++ wheel for py3.11 -> pure-Python parser -> InsightFace's
    # onnx.load() of its 144/174 MB models cost ~60 s per construction (x2 per run). protobuf 4.25 (upb)
    # measured 38.7 s -> 1.1 s. mediapipe >= 0.10.14 accepts protobuf 4; numpy re-pinned so it stays < 2.
    .pip_install("mediapipe==0.10.14", "protobuf==4.25.3", "numpy==1.26.4")
    # Pipeline config read by curate() at <repo>/configs/pipeline.yaml; packages land in /root.
    .add_local_dir("configs", remote_path="/root/configs")
    # sim_bench code is added as importable source (no pip install of the repo needed).
    .add_local_python_source("sim_bench", "face_cluster", "geo_cluster")
)

MODELS_DIR = "/root/models"  # == <repo>/models in-container: steps resolve weights relative to the repo root
HF_CACHE = "/cache/hf"          # transformers / RAM++ weights
TORCH_CACHE = "/cache/torch"    # torch.hub (DINOv2) + torchvision/pyiqa checkpoints
INSIGHTFACE_HOME = MODELS_DIR + "/insightface"  # buffalo_l lands in <home>/models/<name>
JOBS_DIR = "/jobs"              # job store root (see sim_bench/serving/job_store.py)
INPUTS_DIR = "/inputs"          # shared input store (see sim_bench/serving/input_store.py)


def _prepare_caches() -> None:
    """Point every model downloader at a mounted Volume (spec-110 T1.3 / AC5).

    Each of these libraries defaults to a path under $HOME, which on a serverless container is
    scratch that dies with the container — so the weights were re-downloaded on every cold start
    while the Volumes sat unused. Must run BEFORE the first import of the libraries that read them.
    """
    import os

    os.environ["HF_HUB_CACHE"] = HF_CACHE          # transformers (RAM++, CLIP)
    os.environ["TORCH_HOME"] = TORCH_CACHE         # torch.hub: DINOv2, GeoCalib, pyiqa checkpoints
    os.environ["INSIGHTFACE_HOME"] = INSIGHTFACE_HOME  # buffalo_l (see face_analyzer._load_app)
    for path in (HF_CACHE, TORCH_CACHE, INSIGHTFACE_HOME):
        os.makedirs(path, exist_ok=True)


@app.function(image=smoke_image, gpu=GPU_TYPE, timeout=120)
def gpu_smoke() -> dict:
    """Prove the Modal GPU path end-to-end: is CUDA visible, which device?"""
    import torch
    return {
        "cuda_available": torch.cuda.is_available(),
        "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none",
        "torch": torch.__version__,
    }


def _deterministic_torch() -> None:
    """Same inputs -> same album.json (spec-110 AC4). Measured 2026-10-09: two identical GPU runs
    differed only in GeoCalib tilt angles (-0.84 vs -0.76 deg) — cuDNN autotuning / TF32 rounding.
    Costs a little speed on conv-heavy steps; correctness of the contract wins."""
    import torch
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False


def _curate(images: list[tuple[str, bytes]], pipeline: str, device: str) -> dict:
    """Shared body of curate (GPU) / curate_cpu (free-tier proof of the data path).

    Args:
        images: list of (filename, jpeg_bytes) — the uploaded trip (already bounded by the API).
        pipeline: config key from configs/pipeline.yaml (default_pipeline / minimal_pipeline).
    Returns: {selected, scores, scene_clusters, set_aside, album_theme, image_captions, timing}.
    """
    import tempfile
    import torch  # noqa: F401  (import before onnxruntime: ORT-gpu 1.19 resolves CUDA/cuDNN libs from torch's wheels)
    logging.basicConfig(level=logging.INFO)
    _prepare_caches()
    _deterministic_torch()

    from pathlib import Path
    from sim_bench.serving.curate_job import run_pipeline
    from sim_bench.serving.pipeline_runner import SpecBuilder, SpecInputs

    work = Path(tempfile.mkdtemp())
    for name, data in images:
        (work / name).write_bytes(data)

    # Device placement is resolved by SpecBuilder (unit-tested off Modal in tests/serving/).
    plan = SpecBuilder().calc(SpecInputs(pipeline=pipeline, device=device))
    ctx, result = run_pipeline(work, plan)
    if not result.success:
        return {"ok": False, "failed_step": result.failed_step, "error": result.error_message}
    return _curate_payload(ctx, result)


def _curate_payload(ctx, result) -> dict:
    """The album result of a successful ``_curate`` run."""
    return {
        "ok": True,
        "selected": [str(p) for p in (ctx.selected_images or [])],
        "scene_clusters": {int(k): v for k, v in (ctx.scene_clusters or {}).items()},
        "set_aside": ctx.set_aside or [],
        "album_theme": ctx.album_theme or {},
        "image_captions": ctx.image_captions or {},
        "timing": {"total_ms": result.total_duration_ms,
                   "steps": [{"step": r.step_name, "ms": r.duration_ms} for r in result.step_results]},
    }


_VOLUMES = {MODELS_DIR: models_vol, "/cache": hf_cache_vol}
# The job functions additionally mount the job store (scratch for the run's files) and the input store.
_JOB_VOLUMES = {**_VOLUMES, JOBS_DIR: jobs_vol, INPUTS_DIR: inputs_vol}
_STAGE_VOLUMES = {JOBS_DIR: jobs_vol}
_INPUT_VOLUMES = {INPUTS_DIR: inputs_vol, JOBS_DIR: jobs_vol}


@app.function(image=full_image, gpu=GPU_TYPE, timeout=1800, cpu=4.0, memory=16384, volumes=_VOLUMES)
def curate(images: list[tuple[str, bytes]], pipeline: str = "default") -> dict:
    """Run the real curation pipeline on GPU over uploaded images -> album result."""
    logging.basicConfig(level=logging.INFO)
    try:
        with log_boundary("modal curate", f"{len(images)}-images"):
            return _curate(images, pipeline, device="cuda")
    finally:
        hf_cache_vol.commit()  # persist any model weights downloaded on first run


@cpu_app.function(image=full_image, timeout=3600, cpu=4.0, memory=16384, volumes=_VOLUMES)
def curate_cpu(images: list[tuple[str, bytes]], pipeline: str = "default") -> dict:
    """Same pipeline on a CPU container (free tier): proves image + volumes + data path
    before any GPU spend (spec-110 AC3/AC4). Slow (~9 s/img); use on <=20 images."""
    logging.basicConfig(level=logging.INFO)
    try:
        with log_boundary("modal curate_cpu", f"{len(images)}-images"):
            return _curate(images, pipeline, device="cpu")
    finally:
        hf_cache_vol.commit()


# ---------------------------------------------------------------------------------------------
# Storage-reference path (spec-110 T2.1): the worker is handed a job_id, not image bytes.
#
#   stage_job(job_id, images)  -> /jobs/<job_id>/input/*       (cheap CPU container, light image)
#   curate_job(job_id)         -> /jobs/<job_id>/album.json    (GPU)  | curate_job_cpu (free tier)
#   fetch_album(job_id)        -> the album dict + run record  (cheap CPU container)
#
# Staging is a separate function so re-running curate_job on the SAME job re-reads the same inputs
# — that is what AC4 (idempotence) means here. The control plane (spec-106) will replace
# stage_job with its own upload path; the curate contract stays the same.
# ---------------------------------------------------------------------------------------------

stage_image = modal.Image.debian_slim(python_version="3.11").add_local_python_source(
    "sim_bench", "face_cluster", "geo_cluster")


@cpu_app.function(image=stage_image, timeout=900, volumes=_STAGE_VOLUMES)
def stage_job(job_id: str, images: list[tuple[str, bytes]], replace: bool = True) -> dict:
    """Write a job's analysis-tier images into the job store. No models, no GPU."""
    from sim_bench.serving.job_store import JobStore

    logging.basicConfig(level=logging.INFO)
    with log_boundary("modal stage_job", job_id):
        jobs_vol.reload()
        store = JobStore(JOBS_DIR)
        written = store.stage_inputs(job_id, images, replace=replace)
        jobs_vol.commit()
        return {"job_id": job_id, "staged": [p.name for p in written],
                "input_dir": str(store.paths(job_id).input_dir)}


def _curate_job(job_id: str, pipeline: str, device: str, keys: list[str] | None = None,
                commit: str | None = None, spec: dict | None = None, manifest: dict | None = None) -> dict:
    """Shared body of curate_job (GPU) / curate_job_cpu -- see sim_bench/serving/curate_job.py.

    spec-117: a detached call on the deployed app. The worker writes its status, progress, heartbeat and results
    to the database (``DATABASE_URL`` from the ``albumify-cloud`` secret) and its pictures and result files to
    R2, so nothing waits on this call's return value and nothing is copied back. ``manifest`` carries the
    originals' paths and pixel sizes, so the rows name the originals without the worker reading them."""
    import dataclasses
    import time
    from pathlib import Path

    import torch  # noqa: F401  (import before onnxruntime; see _curate)
    logging.basicConfig(level=logging.INFO)
    _prepare_caches()
    _deterministic_torch()

    from sim_bench.control.jobs import JobRepo
    from sim_bench.serving.curate_job import CurateJobInputs
    from sim_bench.serving.input_retention import mark_used
    from sim_bench.serving.job_store import JobStore
    from sim_bench.serving.run_settings import COMMIT_ENV
    from sim_bench.serving.runners import worker_curator

    os.environ[COMMIT_ENV] = commit or ""     # no git checkout in the container
    jobs_vol.reload()
    inputs_vol.reload()
    scratch = JobStore(JOBS_DIR, inputs_root=INPUTS_DIR)
    if keys is not None:
        m = manifest or {}
        scratch.write_input_manifest(job_id, keys, m.get("originals"), m.get("sizes"))
        mark_used(Path(INPUTS_DIR), job_id, keys, time.time())
    if spec is not None:
        scratch.write_run_spec(job_id, spec)
    curator, store, db = worker_curator(JOBS_DIR, inputs_root=INPUTS_DIR,
                                        runner="modal_gpu" if device == "cuda" else "modal_cpu")
    gpu = torch.cuda.get_device_name(0) if device == "cuda" and torch.cuda.is_available() else "cpu"
    JobRepo(db).set_progress(job_id, None, heartbeat=True, gpu=gpu)     # R10: the run records the GPU it got
    result = curator.calc(CurateJobInputs(job_id=job_id, pipeline=pipeline, device=device,
                                          runner="modal_gpu" if device == "cuda" else "modal_cpu",
                                          run_spec=spec, gpu=gpu))
    return {"ok": result.ok, "job_id": job_id, "error": result.error, "failed_step": result.failed_step,
            "gpu": gpu, "timing": dataclasses.asdict(result).get("timing")}


def _commit_job_volumes() -> None:
    jobs_vol.commit()      # the run's scratch files (album.json / run.json / results/), for debugging
    inputs_vol.commit()    # "used" marks
    hf_cache_vol.commit()  # persist weights downloaded on first run
    models_vol.commit()    # ... including buffalo_l under INSIGHTFACE_HOME (AC5)


@app.function(image=full_image, gpu=GPU_TYPES, timeout=1800, cpu=4.0, memory=16384,
              volumes=_JOB_VOLUMES, secrets=[modal.Secret.from_name(CLOUD_SECRET)])
def curate_job(job_id: str, pipeline: str = "default", keys: list[str] | None = None,
               commit: str | None = None, spec: dict | None = None, manifest: dict | None = None) -> dict:
    """Curate a job on a GPU; the worker writes the database and R2 itself (spec-117 R6, R8)."""
    logging.basicConfig(level=logging.INFO)
    try:
        with log_boundary("modal curate_job", job_id):
            return _curate_job(job_id, pipeline, device="cuda", keys=keys, commit=commit, spec=spec,
                               manifest=manifest)
    finally:
        _commit_job_volumes()


@cpu_app.function(image=full_image, timeout=3600, cpu=4.0, memory=16384, volumes=_JOB_VOLUMES,
                  secrets=[modal.Secret.from_name(CLOUD_SECRET)])
def curate_job_cpu(job_id: str, pipeline: str = "default", keys: list[str] | None = None,
                   commit: str | None = None, spec: dict | None = None, manifest: dict | None = None) -> dict:
    """Same, on a CPU container: the free-tier correctness proof. Slow (~9 s/img)."""
    logging.basicConfig(level=logging.INFO)
    try:
        with log_boundary("modal curate_job_cpu", job_id):
            return _curate_job(job_id, pipeline, device="cpu", keys=keys, commit=commit, spec=spec,
                               manifest=manifest)
    finally:
        _commit_job_volumes()


@cpu_app.function(image=stage_image, timeout=900, volumes=_INPUT_VOLUMES, schedule=modal.Period(days=1))
def purge_inputs() -> dict:
    """Daily (spec-115 R13, owner O3): delete photos no job used in 7 days, and the per-job photo
    copies older jobs left on albumify-jobs. Runs only once the cpu app is deployed."""
    import time
    from pathlib import Path

    from sim_bench.serving.input_retention import purge

    logging.basicConfig(level=logging.INFO)
    with log_boundary("modal purge_inputs", "daily"):
        inputs_vol.reload()
        jobs_vol.reload()
        res = purge(Path(INPUTS_DIR), time.time(), legacy_jobs_root=Path(JOBS_DIR))
        inputs_vol.commit()
        jobs_vol.commit()
        return {"deleted": res.deleted, "kept": res.kept}


@cpu_app.function(image=stage_image, timeout=300, volumes=_INPUT_VOLUMES)
def delete_inputs(job_id: str, keys: list[str]) -> dict:
    """The owner's "delete my photos from Modal" (R13): drop this job's claim on its photos and delete
    every photo no other job used in the last 7 days."""
    import time
    from pathlib import Path

    from sim_bench.serving.input_retention import release

    logging.basicConfig(level=logging.INFO)
    with log_boundary("modal delete_inputs", job_id):
        inputs_vol.reload()
        res = release(Path(INPUTS_DIR), job_id, keys, time.time())
        inputs_vol.commit()
        return {"deleted": res.deleted, "kept": res.kept}


@cpu_app.function(image=stage_image, timeout=300, volumes=_STAGE_VOLUMES)
def fetch_album(job_id: str) -> dict:
    """Read a finished job's album + run record back out of the store (no models needed)."""
    import json

    from sim_bench.serving.job_store import JobStore

    logging.basicConfig(level=logging.INFO)
    with log_boundary("modal fetch_album", job_id):
        jobs_vol.reload()
        store = JobStore(JOBS_DIR)
        paths = store.paths(job_id)
        run = json.loads(paths.run_path.read_text(encoding="utf-8")) if paths.run_path.is_file() else None
        return {"job_id": job_id, "album": store.read_album(job_id), "run": run,
                "displays": sorted(p.name for p in paths.display_dir.iterdir())
                if paths.display_dir.is_dir() else []}


# ---------------------------------------------------------------------------------------------
# spec-120 W4: the public site's queue, with this PC off.
#
#   watch_queue()         spawned by each completed upload: every 60 s a watchdog pass, then start the oldest
#                         queued public jobs (at most configs/public.yaml max_running at once, none over the spend
#                         cap); exits when no public job is queued or live (SIGHTING-164: Neon then sleeps)
#   sweep_queue()         daily: the same, for a job whose kick was lost
#   stage_upload(job_id)  originals in R2 uploads/<job_id>/ -> 768 px inputs on albumify-inputs and 2048 px view
#                         copies (no GPS) in R2 jobs/<job_id>/view/ (spec-120 W6a), then the GPU run
#                         (curate_job, detached) is spawned and its call id put on the job
#
# Light image: no models, no torch. Both need the albumify-cloud secret (DATABASE_URL, R2_*).
# ---------------------------------------------------------------------------------------------

# spec-128 R12: the light images decode uploaded files, so they carry Pillow 13 / pillow-heif 1.9 (pip-audit: Pillow
# 11.3 had 77 advisories, 13.0 one, in ImageMath, never used); the GPU image reads only our own 768 px JPEGs.
upload_image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("pillow==13.0.0", "pillow-heif==1.9.0", "SQLAlchemy==2.0.46", "psycopg[binary]==3.3.8",
                 "boto3==1.43.0", "psutil", "pyyaml", "python-dotenv")
    .add_local_dir("configs", remote_path="/root/configs")
    .add_local_python_source("sim_bench", "face_cluster", "geo_cluster")
)


@cpu_app.function(image=upload_image, timeout=1800, cpu=2.0, memory=4096, volumes={INPUTS_DIR: inputs_vol},
                  secrets=[modal.Secret.from_name(CLOUD_SECRET)])
def stage_upload(job_id: str) -> str:
    """Stage one public upload and start its GPU run (spec-120 R10); returns the run's call id."""
    import time
    from pathlib import Path

    from sim_bench.control.db import ControlDB
    from sim_bench.control.jobs import JobRepo
    from sim_bench.serving.detached_modal import DetachedModalRemote
    from sim_bench.serving.input_retention import mark_used
    from sim_bench.serving.input_store import InputStore
    from sim_bench.serving.runners import require_shared_db
    from sim_bench.public_api.limits import load_limits
    from sim_bench.serving.upload_stager import UploadStager, launch_upload_job
    from sim_bench.storage.object_store import R2ObjectStore

    logging.basicConfig(level=logging.INFO)
    require_shared_db("modal_cpu")
    inputs_vol.reload()
    db = ControlDB()
    r2 = R2ObjectStore.from_env()
    # W6a: the 2048 px view copies go to the job store (jobs/<job_id>/view/), made from the same decode
    limits = load_limits()                   # spec-128 R3: giant photos skipped, decodes bounded in pixels
    stager = UploadStager(r2.under("uploads/"), InputStore(INPUTS_DIR), view_edge=limits.view_edge,
                          views=r2, detail=load_serving_config().detail_copies,
                          max_pixels=int(limits.max_megapixels * 1e6),
                          budget_pixels=int(limits.staging_megapixels * 1e6))

    def start(job_id, keys, spec, manifest, pipeline):
        inputs_vol.commit()                  # the GPU worker must see the photos before it starts
        gpu = JobRepo(db).get(job_id).runner == "modal_gpu"
        return DetachedModalRemote(gpu=gpu).start(job_id, keys, spec, manifest, pipeline)

    try:
        with log_boundary("modal stage_upload", job_id):
            return launch_upload_job(db, stager, job_id, start=start,
                                     mark_used=lambda j, k: mark_used(Path(INPUTS_DIR), j, k, time.time()))
    finally:
        inputs_vol.commit()


def _watch_queue() -> dict:
    """Shared body of watch_queue / sweep_queue: tick the dispatcher while public jobs are queued or live."""
    from sim_bench.control.db import ControlDB
    from sim_bench.public_api.limits import SpendGuard, load_limits
    from sim_bench.serving.detached_modal import DetachedModalRemote, unreachable
    from sim_bench.serving.dispatcher import JobDispatcher
    from sim_bench.serving.queue_watcher import QueueWatcher
    from sim_bench.serving.run_watchdog import RunWatchdog
    from sim_bench.serving.runners import require_shared_db

    logging.basicConfig(level=logging.INFO)
    require_shared_db("modal_cpu")
    db, limits = ControlDB(), load_limits()
    dispatcher = JobDispatcher(db, start=lambda job_id: stage_upload.spawn(job_id).object_id,
                               max_running=limits.max_running, spend=SpendGuard(db, limits),
                               watchdog=RunWatchdog(db, DetachedModalRemote()), unreachable=unreachable)
    res = QueueWatcher(dispatcher).run()
    if res.handoff:
        watch_queue.spawn()                  # Modal's timeout is near and jobs are still live: a successor
    return {"ticks": res.ticks, "started": res.started, "ran_s": round(res.ran_s), "handoff": res.handoff}


# SIGHTING-164: no schedule here faster than every 10 min touches Neon (it sleeps only after 5 min idle; a 30 s
# `dispatch` kept it awake 24/7 and used up the free quota). tests/serving/test_no_fast_db_schedule.py guards it.
@cpu_app.function(image=upload_image, timeout=3600, secrets=[modal.Secret.from_name(CLOUD_SECRET)],
                  max_containers=1)
def watch_queue() -> dict:
    """Start queued public jobs (spec-120 R9) and watch them until the queue is empty. Spawned by
    ``UploadService.complete`` (``ModalQueueKick``); one at a time, a second kick waits, ticks once and exits."""
    logging.basicConfig(level=logging.INFO)
    with log_boundary("modal watch_queue", "kick"):
        return _watch_queue()


@cpu_app.function(image=upload_image, timeout=3600, secrets=[modal.Secret.from_name(CLOUD_SECRET)],
                  schedule=modal.Period(days=1), max_containers=1)
def sweep_queue() -> dict:
    """Daily safety net: starts a job whose kick was lost (the API failed between queueing and kicking)."""
    logging.basicConfig(level=logging.INFO)
    with log_boundary("modal sweep_queue", "daily"):
        return _watch_queue()


# ---------------------------------------------------------------------------------------------
# spec-120 W7: the daily clean-up and the public API.
#
#   sweep()        daily: originals older than 7 days deleted from R2 uploads/ (RetentionSweeper, R14; kept while
#                  a queued or staging job still reads them), then albums and accounts deleted over 30 days ago
#                  purged everywhere (AlbumDeleter.purge_expired, R13), their claim on albumify-inputs dropped,
#                  their feature cache rows and albumify-jobs folder removed (SIGHTING-173); then the jobs folders
#                  of albums "delete for good now" purged from the API (JobScratch.remove_orphans), and staged
#                  feature cache rows unused for 7 days
#   public_api()   the website's API (sim_bench/public_api/app.py) at a public HTTPS address; /health needs no
#                  sign-in. Keys only from the albumify-cloud secret: DATABASE_URL, R2_*, CLERK_ISSUER.
#
# Both light (no torch). Deploy both apps (the cpu app holds these): `modal deploy -m sim_bench.serving.modal_app`
# deploys only `app` (the GPU one); then `modal deploy -m sim_bench.serving.modal_app::cpu_app` (proof run 2027-01-01).
# tests/serving/test_modal_images.py checks each image installs every package its code imports.
# ---------------------------------------------------------------------------------------------

@cpu_app.function(image=upload_image, timeout=3600, volumes={INPUTS_DIR: inputs_vol, JOBS_DIR: jobs_vol},
                  secrets=[modal.Secret.from_name(CLOUD_SECRET)], schedule=modal.Period(days=1), max_containers=1)
def sweep() -> dict:
    """Daily (spec-120 R13, R14; SIGHTING-173): delete expired originals, purge expired deleted albums and accounts
    (with their feature cache rows and jobs-Volume folders), the folders of albums purged from the API, and
    staged feature cache rows unused for 7 days. One Neon wake."""
    import time
    from pathlib import Path

    from sim_bench.control.db import ControlDB
    from sim_bench.public_api.deleter import AlbumDeleter
    from sim_bench.public_api.limits import load_limits
    from sim_bench.serving.input_retention import release
    from sim_bench.serving.job_scratch import JobScratch
    from sim_bench.serving.retention import RetentionSweeper
    from sim_bench.serving.runners import require_shared_db
    from sim_bench.storage.object_store import R2ObjectStore

    logging.basicConfig(level=logging.INFO)
    with log_boundary("modal sweep", "daily"):
        require_shared_db("modal_cpu")
        inputs_vol.reload()
        jobs_vol.reload()
        db, limits, r2 = ControlDB(), load_limits(), R2ObjectStore.from_env()
        uploads, scratch = r2.under("uploads/"), JobScratch(JOBS_DIR)
        try:
            swept = RetentionSweeper(db, uploads, retention_days=limits.retention_days).calc()
            purged = AlbumDeleter(db, limits=limits, jobs_store=r2, uploads_store=uploads,
                                  release_inputs=lambda job_id, keys: release(Path(INPUTS_DIR), job_id, keys,
                                                                              time.time()),
                                  remove_scratch=scratch.remove).purge_expired()
            orphans = scratch.remove_orphans(db)
        finally:
            inputs_vol.commit()
            jobs_vol.commit()
    return {"originals_deleted": swept.deleted, "originals_kept": swept.kept, "originals_failed": swept.failed,
            "albums_purged": purged.albums, "accounts_purged": purged.accounts, "held": purged.held,
            "purge_failed": purged.failed, "cache_rows_expired": purged.cache_expired, "scratch_removed": orphans}


api_image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("fastapi==0.128.0", "pydantic==2.12.5", "PyJWT[crypto]==2.15.1", "SQLAlchemy==2.0.46",
                 "psycopg[binary]==3.3.8", "boto3==1.43.0", "pyyaml", "python-dotenv", "numpy==1.26.4",
                 "opencv-python-headless==4.11.0.86", "pillow==13.0.0", "pillow-heif==1.9.0", "psutil",
                 "python-multipart")
    .add_local_dir("configs", remote_path="/root/configs")
    .add_local_python_source("sim_bench", "face_cluster", "geo_cluster")
)


@cpu_app.function(image=api_image, timeout=120, secrets=[modal.Secret.from_name(CLOUD_SECRET)])
@modal.concurrent(max_inputs=20)
@modal.asgi_app(label="albumify-api")
def public_api():
    """The public API (spec-120 R15): one FastAPI app; containers start on the first request (cold start seconds)
    and stop when idle. Every route but /health needs a Clerk session token."""
    from sim_bench.public_api.app import create_app

    logging.basicConfig(level=logging.INFO)
    with log_boundary("modal public_api", "albumify-api"):     # the app is built here; each request logs itself
        return create_app()


@app.local_entrypoint()
def main():
    """`modal run modal_app.py` → runs the GPU smoke and prints the result."""
    print("GPU smoke:", gpu_smoke.remote())
