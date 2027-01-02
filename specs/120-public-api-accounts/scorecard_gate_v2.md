# Gate v2 scorecard

Scope: changed since merge base with `main`. 94 modules. Verdict: **PASS** - 0 FAIL, 65 WARN, 0 INFO in the changed modules.

## Modules

| Module | SLOC | Max CC | Max nest | Try (swallowed) | Dup lines | Leaks | Boundaries logged | FAIL | WARN | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `scripts/backfill_run_steps.py` | 55 | 9 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/build_picks_review.py` | 135 | 9 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/check_google_signin.py` | 32 | 7 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/picks_review/labels.py` | 65 | 9 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/picks_review/run_source.py` | 106 | 6 | 2 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `scripts/picks_review/score_report.py` | 40 | 5 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/prd_lint.py` | 198 | 9 | 3 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/public_upload_trial.py` | 103 | 7 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/r2_cors.py` | 58 | 4 | 1 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate.py` | 79 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/__init__.py` | 0 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/changed_files.py` | 38 | 8 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/complexity.py` | 75 | 10 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/duplicates.py` | 104 | 6 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/exceptions.py` | 55 | 10 | 3 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/leaks.py` | 71 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/model.py` | 40 | 3 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/pyast.py` | 21 | 5 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/scorecard.py` | 61 | 6 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/size.py` | 34 | 7 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/telemetry.py` | 128 | 10 | 2 | 3 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/typescript.py` | 54 | 7 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/score_review.py` | 160 | 10 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/secret_scan.py` | 56 | 9 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/best_picker.py` | 251 | 8 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/best_picker_config.py` | 112 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/near_duplicates.py` | 65 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/normalizer.py` | 104 | 10 | 2 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/album/scene_clusterer.py` | 111 | 10 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/scene_split.py` | 71 | 9 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/services/face_embedding_service.py` | 137 | 6 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/tiers.py` | 66 | 5 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/api/routers/pipeline.py` | 110 | 4 | 1 | 4 (0) | 0 | 0 | 0/7 | 0 | 7 | pass |
| `sim_bench/api/services/pipeline_service.py` | 221 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/control/album_builder.py` | 123 | 10 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/control/db.py` | 90 | 8 | 3 | 2 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/control/jobs.py` | 146 | 7 | 1 | 1 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/control/loader.py` | 183 | 7 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/control/local_renders.py` | 127 | 9 | 2 | 3 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/control/models.py` | 161 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/control/run_steps.py` | 59 | 5 | 1 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/image_quality_models/ava_model_wrapper.py` | 46 | 2 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/image_quality_models/siamese_model_wrapper.py` | 50 | 2 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/model_hub/models_dir.py` | 31 | 5 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/occlusion_bench/scorer.py` | 81 | 6 | 2 | 2 (1) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/pipeline/context.py` | 107 | 7 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/executor.py` | 265 | 10 | 3 | 8 (3) | 0 | 0 | - | 0 | 6 | pass |
| `sim_bench/pipeline/isolation.py` | 59 | 7 | 3 | 2 (1) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/pipeline/model_check.py` | 24 | 6 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/run.py` | 109 | 9 | 1 | 0 (0) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/pipeline/steps/cluster_scenes.py` | 31 | 2 | 1 | 0 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/pipeline/steps/configs/cluster_scenes.py` | 20 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/steps/score_ava.py` | 69 | 4 | 1 | 0 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/pipeline/steps/score_occlusion.py` | 65 | 3 | 1 | 0 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/pipeline/steps/select_best.py` | 43 | 3 | 1 | 0 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/pipeline/steps/triage_content.py` | 60 | 4 | 2 | 1 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/public_api/__init__.py` | 0 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/accounts.py` | 55 | 4 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/album_repo.py` | 244 | 9 | 2 | 1 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/public_api/album_views.py` | 105 | 1 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/app.py` | 240 | 9 | 2 | 6 (0) | 0 | 0 | 19/19 | 0 | 3 | pass |
| `sim_bench/public_api/auth.py` | 42 | 5 | 1 | 1 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/public_api/deleter.py` | 183 | 10 | 2 | 4 (2) | 0 | 0 | - | 0 | 3 | pass |
| `sim_bench/public_api/limits.py` | 172 | 9 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/names.py` | 33 | 8 | 1 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/people_edits.py` | 129 | 9 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/reports.py` | 49 | 5 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/request_log.py` | 16 | 1 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/schemas.py` | 188 | 3 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/signin_probe.py` | 155 | 7 | 2 | 4 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/uploads.py` | 282 | 8 | 2 | 2 (0) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/public_api/wording.py` | 121 | 9 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/curate_job.py` | 239 | 9 | 2 | 3 (0) | 0 | 0 | 1/1 | 0 | 4 | pass |
| `sim_bench/serving/db_progress.py` | 143 | 9 | 2 | 3 (3) | 0 | 0 | - | 0 | 5 | pass |
| `sim_bench/serving/dispatcher.py` | 74 | 10 | 3 | 2 (1) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/serving/input_store.py` | 43 | 3 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/job_estimate.py` | 27 | 3 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/job_files.py` | 45 | 5 | 3 | 1 (1) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/serving/job_service.py` | 294 | 8 | 2 | 7 (0) | 0 | 0 | 1/1 | 0 | 2 | pass |
| `sim_bench/serving/modal_app.py` | 359 | 9 | 1 | 5 (0) | 0 | 0 | 3/5 | 0 | 6 | pass |
| `sim_bench/serving/pipeline_runner.py` | 68 | 9 | 2 | 1 (0) | 0 | 0 | 0/1 | 0 | 1 | pass |
| `sim_bench/serving/queue_kick.py` | 25 | 2 | 1 | 1 (1) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/serving/queue_watcher.py` | 46 | 4 | 2 | 0 (0) | 0 | 0 | 1/1 | 0 | 1 | pass |
| `sim_bench/serving/retention.py` | 67 | 4 | 2 | 1 (0) | 0 | 0 | 1/1 | 0 | 0 | pass |
| `sim_bench/serving/run_output.py` | 225 | 9 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/run_record.py` | 74 | 8 | 2 | 2 (1) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/serving/run_rows.py` | 28 | 4 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/run_watchdog.py` | 59 | 8 | 3 | 2 (2) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/serving/staging.py` | 83 | 5 | 2 | 4 (2) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/serving/upload_stager.py` | 162 | 9 | 2 | 3 (0) | 0 | 0 | 1/1 | 0 | 3 | pass |
| `sim_bench/serving/worker_persister.py` | 123 | 7 | 2 | 4 (2) | 0 | 0 | 1/1 | 0 | 2 | pass |
| `sim_bench/storage/object_store.py` | 177 | 9 | 2 | 3 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/triage/content.py` | 57 | 6 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/utils/boundary_log.py` | 25 | 3 | 1 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |

## Findings

- WARN [params] `scripts/picks_review/run_source.py:114` _from_results: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/album/normalizer.py:22` classify: 6 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:29` existing route run_pipeline: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:63` existing route list_runs: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:69` existing route delete_run: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:80` existing route estimate_run: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:91` existing route cancel_run: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:103` existing route get_pipeline_status: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:128` existing route get_pipeline_result: no start/end, error, id log
- WARN [params] `sim_bench/api/services/pipeline_service.py:82` start_pipeline: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/control/jobs.py:104` create: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/control/run_steps.py:59` end: 6 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/occlusion_bench/scorer.py:77` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/pipeline/executor.py:27` _isolated_step_worker: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/pipeline/executor.py:29` 8 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [params] `sim_bench/pipeline/executor.py:119` execute: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/pipeline/executor.py:157` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/pipeline/executor.py:166` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/pipeline/executor.py:268` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/pipeline/isolation.py:42` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/pipeline/run.py:32` execute_spec: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/pipeline/run.py:98` run_pipeline: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/album_repo.py:88` __init__: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/app.py:76` create_app: 10 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/app.py:185` rename_person: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/public_api/app.py:291` 6 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [params] `sim_bench/public_api/auth.py:38` __init__: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/deleter.py:78` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/public_api/deleter.py:239` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/public_api/deleter.py:264` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/public_api/uploads.py:112` __init__: 11 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/uploads.py:348` _add_rerun_upload: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/curate_job.py:74` run_pipeline: 8 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/curate_job.py:152` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/curate_job.py:235` _finish: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/curate_job.py:272` _write_bundle: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/db_progress.py:36` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/db_progress.py:92` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/db_progress.py:109` on_fraction: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/db_progress.py:129` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/db_progress.py:145` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/dispatcher.py:38` __init__: 6 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/dispatcher.py:87` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/job_files.py:51` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/job_service.py:114` estimate: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/job_service.py:151` 7 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [telemetry] `sim_bench/serving/modal_app.py:129` existing modal gpu_smoke: no start/end, error, id log
- WARN [params] `sim_bench/serving/modal_app.py:255` _curate_job: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:309` curate_job: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:323` curate_job_cpu: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:438` start: 5 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/modal_app.py:563` existing modal main: no start/end, error, id log
- WARN [telemetry] `sim_bench/serving/pipeline_runner.py:62` existing job handler SpecBuilder.calc: no start/end, error, id log
- WARN [except] `sim_bench/serving/queue_kick.py:42` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/queue_watcher.py:40` __init__: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/run_record.py:103` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/run_watchdog.py:69` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/run_watchdog.py:82` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/staging.py:73` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/staging.py:134` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/upload_stager.py:124` __init__: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/upload_stager.py:168` _stage_one: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/upload_stager.py:194` launch_upload_job: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/worker_persister.py:145` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/worker_persister.py:155` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)

## Outside the changed modules (context)

- INFO [leak] `sim_bench/pipeline/base.py:155` imports sim_bench.pipeline.steps.configs._validate, breaking contract 'pipeline engine imports no domain code'
- INFO [leak] `sim_bench/pipeline/cache_handler.py:12` imports sim_bench.api.database.models, breaking contract 'pipeline engine imports no domain code'

## SOLID (reviewer fills: 1-5 each, none below 3, every 3 gets a TODO ticket)

Filled in [REVIEW.md](REVIEW.html), section "2027-01-01 — Gate v2 debt pass".

| Module | S | O | L | I | D | Evidence (one line per letter) |
|---|---|---|---|---|---|---|
| `scripts/backfill_run_steps.py` | _ | _ | _ | _ | _ | _ |
| `scripts/build_picks_review.py` | _ | _ | _ | _ | _ | _ |
| `scripts/check_google_signin.py` | _ | _ | _ | _ | _ | _ |
| `scripts/picks_review/labels.py` | _ | _ | _ | _ | _ | _ |
| `scripts/picks_review/run_source.py` | _ | _ | _ | _ | _ | _ |
| `scripts/picks_review/score_report.py` | _ | _ | _ | _ | _ | _ |
| `scripts/prd_lint.py` | _ | _ | _ | _ | _ | _ |
| `scripts/public_upload_trial.py` | _ | _ | _ | _ | _ | _ |
| `scripts/r2_cors.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/__init__.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/changed_files.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/complexity.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/duplicates.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/exceptions.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/leaks.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/model.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/pyast.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/scorecard.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/size.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/telemetry.py` | _ | _ | _ | _ | _ | _ |
| `scripts/review_gate_lib/typescript.py` | _ | _ | _ | _ | _ | _ |
| `scripts/score_review.py` | _ | _ | _ | _ | _ | _ |
| `scripts/secret_scan.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/best_picker.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/best_picker_config.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/near_duplicates.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/normalizer.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/scene_clusterer.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/scene_split.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/services/face_embedding_service.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/tiers.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/api/routers/pipeline.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/api/services/pipeline_service.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/album_builder.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/db.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/jobs.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/loader.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/local_renders.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/models.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/run_steps.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/image_quality_models/ava_model_wrapper.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/image_quality_models/siamese_model_wrapper.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/model_hub/models_dir.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/occlusion_bench/scorer.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/context.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/executor.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/isolation.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/model_check.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/run.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/cluster_scenes.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/configs/cluster_scenes.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/score_ava.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/score_occlusion.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/select_best.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/triage_content.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/__init__.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/accounts.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/album_repo.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/album_views.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/app.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/auth.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/deleter.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/limits.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/names.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/people_edits.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/reports.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/request_log.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/schemas.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/signin_probe.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/uploads.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/wording.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/curate_job.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/db_progress.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/dispatcher.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/input_store.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/job_estimate.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/job_files.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/job_service.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/modal_app.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/pipeline_runner.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/queue_kick.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/queue_watcher.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/retention.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/run_output.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/run_record.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/run_rows.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/run_watchdog.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/staging.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/upload_stager.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/worker_persister.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/storage/object_store.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/triage/content.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/utils/boundary_log.py` | _ | _ | _ | _ | _ | _ |
