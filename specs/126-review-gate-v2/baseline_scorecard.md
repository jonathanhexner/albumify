# Gate v2 scorecard

Scope: changed since merge base with `main` up to `2073a65`. 56 modules. Verdict: **FAIL** - 78 FAIL, 69 WARN, 0 INFO in the changed modules.

## Modules

| Module | SLOC | Max CC | Max nest | Try (swallowed) | Dup lines | Leaks | Boundaries logged | FAIL | WARN | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `scripts/backfill_run_steps.py` | 54 | 11 | 2 | 1 (0) | 0 | 0 | - | 1 | 0 | FAIL |
| `scripts/check_google_signin.py` | 32 | 7 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/prd_lint.py` | 187 | 35 | 7 | 1 (0) | 0 | 0 | - | 5 | 0 | FAIL |
| `scripts/public_upload_trial.py` | 95 | 16 | 3 | 0 (0) | 0 | 0 | - | 2 | 0 | FAIL |
| `scripts/r2_cors.py` | 58 | 4 | 1 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/secret_scan.py` | 56 | 11 | 3 | 0 (0) | 0 | 0 | - | 1 | 0 | FAIL |
| `sim_bench/album/near_duplicates.py` | 65 | 13 | 2 | 0 (0) | 0 | 0 | - | 1 | 0 | FAIL |
| `sim_bench/album/normalizer.py` | 95 | 24 | 2 | 0 (0) | 0 | 0 | - | 1 | 1 | FAIL |
| `sim_bench/album/scene_split.py` | 68 | 14 | 3 | 0 (0) | 0 | 0 | - | 1 | 0 | FAIL |
| `sim_bench/album/tiers.py` | 66 | 5 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/api/database/run_rows.py` | 28 | 4 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/api/routers/pipeline.py` | 110 | 4 | 1 | 4 (0) | 0 | 0 | 0/7 | 0 | 7 | pass |
| `sim_bench/api/services/pipeline_service.py` | 217 | 12 | 3 | 0 (0) | 0 | 0 | - | 1 | 1 | FAIL |
| `sim_bench/control/album_builder.py` | 116 | 20 | 3 | 0 (0) | 0 | 0 | - | 2 | 0 | FAIL |
| `sim_bench/control/db.py` | 90 | 8 | 3 | 2 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/control/jobs.py` | 146 | 7 | 1 | 1 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/control/loader.py` | 154 | 23 | 2 | 0 (0) | 0 | 0 | - | 3 | 0 | FAIL |
| `sim_bench/control/local_renders.py` | 104 | 19 | 3 | 3 (0) | 0 | 0 | - | 1 | 1 | FAIL |
| `sim_bench/control/models.py` | 161 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/control/run_steps.py` | 59 | 5 | 1 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/pipeline/context.py` | 107 | 7 | 1 | 0 (0) | 0 | 1 | - | 1 | 0 | FAIL |
| `sim_bench/pipeline/executor.py` | 302 | 18 | 4 | 10 (4) | 0 | 0 | - | 3 | 7 | FAIL |
| `sim_bench/pipeline/run.py` | 109 | 9 | 1 | 0 (0) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/pipeline/steps/cluster_scenes.py` | 120 | 10 | 2 | 0 (0) | 0 | 0 | executor | 1 | 0 | FAIL |
| `sim_bench/pipeline/steps/configs/cluster_scenes.py` | 20 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/steps/select_best.py` | 477 | 16 | 4 | 1 (0) | 0 | 0 | executor | 5 | 0 | FAIL |
| `sim_bench/public_api/__init__.py` | 0 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/accounts.py` | 55 | 4 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/album_repo.py` | 432 | 21 | 3 | 2 (0) | 0 | 0 | - | 6 | 1 | FAIL |
| `sim_bench/public_api/app.py` | 238 | 9 | 2 | 6 (0) | 0 | 0 | 1/19 | 18 | 3 | FAIL |
| `sim_bench/public_api/auth.py` | 42 | 5 | 1 | 1 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/public_api/deleter.py` | 183 | 10 | 2 | 4 (2) | 0 | 1 | - | 1 | 3 | FAIL |
| `sim_bench/public_api/limits.py` | 173 | 13 | 2 | 0 (0) | 0 | 0 | - | 1 | 0 | FAIL |
| `sim_bench/public_api/names.py` | 33 | 8 | 1 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/reports.py` | 49 | 5 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/schemas.py` | 188 | 3 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/signin_probe.py` | 155 | 7 | 2 | 4 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/uploads.py` | 279 | 11 | 2 | 2 (0) | 0 | 0 | - | 2 | 2 | FAIL |
| `sim_bench/public_api/wording.py` | 115 | 18 | 2 | 1 (0) | 0 | 0 | - | 1 | 0 | FAIL |
| `sim_bench/serving/curate_job.py` | 222 | 13 | 2 | 3 (0) | 0 | 0 | 0/1 | 2 | 5 | FAIL |
| `sim_bench/serving/db_progress.py` | 143 | 9 | 2 | 3 (3) | 0 | 0 | - | 0 | 5 | pass |
| `sim_bench/serving/dispatcher.py` | 74 | 10 | 3 | 2 (1) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/serving/input_store.py` | 43 | 3 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/job_service.py` | 311 | 24 | 3 | 8 (1) | 0 | 0 | 0/1 | 3 | 4 | FAIL |
| `sim_bench/serving/modal_app.py` | 333 | 11 | 1 | 5 (0) | 0 | 0 | 0/5 | 3 | 8 | FAIL |
| `sim_bench/serving/pipeline_runner.py` | 68 | 9 | 2 | 1 (0) | 0 | 0 | 0/1 | 0 | 1 | pass |
| `sim_bench/serving/queue_kick.py` | 25 | 2 | 1 | 1 (1) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/serving/queue_watcher.py` | 42 | 4 | 2 | 0 (0) | 0 | 0 | 0/1 | 1 | 1 | FAIL |
| `sim_bench/serving/retention.py` | 63 | 5 | 2 | 1 (0) | 0 | 0 | 0/1 | 1 | 0 | FAIL |
| `sim_bench/serving/run_output.py` | 235 | 43 | 4 | 0 (0) | 22 | 0 | - | 7 | 0 | FAIL |
| `sim_bench/serving/run_record.py` | 74 | 8 | 2 | 2 (1) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/serving/run_watchdog.py` | 59 | 8 | 3 | 2 (2) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/serving/staging.py` | 83 | 5 | 2 | 4 (2) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/serving/upload_stager.py` | 148 | 11 | 3 | 3 (0) | 0 | 0 | 0/1 | 2 | 3 | FAIL |
| `sim_bench/serving/worker_persister.py` | 119 | 7 | 2 | 4 (2) | 0 | 0 | 0/1 | 0 | 3 | pass |
| `sim_bench/storage/object_store.py` | 176 | 12 | 2 | 3 (0) | 0 | 0 | - | 1 | 0 | FAIL |

## Findings

- FAIL [complexity] `scripts/backfill_run_steps.py:33` backfill: cyclomatic complexity 11 (limit 10)
- FAIL [complexity] `scripts/prd_lint.py:80` code_index: cyclomatic complexity 19 (limit 10)
- FAIL [nesting] `scripts/prd_lint.py:80` code_index: nesting depth 7 (limit 3)
- FAIL [complexity] `scripts/prd_lint.py:119` check_diagram: cyclomatic complexity 13 (limit 10)
- FAIL [nesting] `scripts/prd_lint.py:119` check_diagram: nesting depth 4 (limit 3)
- FAIL [complexity] `scripts/prd_lint.py:140` lint: cyclomatic complexity 35 (limit 10)
- FAIL [complexity] `scripts/public_upload_trial.py:34` main: cyclomatic complexity 13 (limit 10)
- FAIL [complexity] `scripts/public_upload_trial.py:96` read_back: cyclomatic complexity 16 (limit 10)
- FAIL [complexity] `scripts/secret_scan.py:41` scan: cyclomatic complexity 11 (limit 10)
- FAIL [complexity] `sim_bench/album/near_duplicates.py:48` NearDuplicates.calc: cyclomatic complexity 13 (limit 10)
- FAIL [complexity] `sim_bench/album/normalizer.py:111` normalize: cyclomatic complexity 24 (limit 10)
- WARN [params] `sim_bench/album/normalizer.py:22` classify: 6 parameters (limit 4); group them in a typed request object
- FAIL [complexity] `sim_bench/album/scene_split.py:48` SceneSplit.calc: cyclomatic complexity 14 (limit 10)
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:29` existing route run_pipeline: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:63` existing route list_runs: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:69` existing route delete_run: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:80` existing route estimate_run: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:91` existing route cancel_run: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:103` existing route get_pipeline_status: no start/end, error, id log
- WARN [telemetry] `sim_bench/api/routers/pipeline.py:128` existing route get_pipeline_result: no start/end, error, id log
- FAIL [complexity] `sim_bench/api/services/pipeline_service.py:245` PipelineService.live: cyclomatic complexity 12 (limit 10)
- WARN [params] `sim_bench/api/services/pipeline_service.py:81` start_pipeline: 6 parameters (limit 4); group them in a typed request object
- FAIL [complexity] `sim_bench/control/album_builder.py:66` AlbumBuilder.calc: cyclomatic complexity 20 (limit 10)
- FAIL [complexity] `sim_bench/control/album_builder.py:114` _apply: cyclomatic complexity 14 (limit 10)
- WARN [params] `sim_bench/control/jobs.py:104` create: 7 parameters (limit 4); group them in a typed request object
- FAIL [complexity] `sim_bench/control/loader.py:67` ResultsLoader.calc: cyclomatic complexity 12 (limit 10)
- FAIL [complexity] `sim_bench/control/loader.py:114` ResultsLoader._photo_rows: cyclomatic complexity 23 (limit 10)
- FAIL [complexity] `sim_bench/control/loader.py:188` _scene_rows: cyclomatic complexity 11 (limit 10)
- FAIL [complexity] `sim_bench/control/local_renders.py:90` LocalRenders._render_all: cyclomatic complexity 19 (limit 10)
- WARN [params] `sim_bench/control/local_renders.py:90` _render_all: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/control/run_steps.py:59` end: 6 parameters (limit 4); group them in a typed request object
- FAIL [leak] `sim_bench/pipeline/context.py:12` imports face_cluster.filter_context, breaking contract 'pipeline engine imports no domain code'
- FAIL [size] `sim_bench/pipeline/executor.py:1` module has 302 source lines (limit 300)
- FAIL [complexity] `sim_bench/pipeline/executor.py:290` PipelineExecutor._execute_step_isolated: cyclomatic complexity 18 (limit 10)
- FAIL [nesting] `sim_bench/pipeline/executor.py:290` _execute_step_isolated: nesting depth 4 (limit 3)
- WARN [params] `sim_bench/pipeline/executor.py:27` _isolated_step_worker: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/pipeline/executor.py:29` 10 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [params] `sim_bench/pipeline/executor.py:119` execute: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/pipeline/executor.py:157` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/pipeline/executor.py:166` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/pipeline/executor.py:268` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/pipeline/executor.py:366` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/pipeline/run.py:32` execute_spec: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/pipeline/run.py:98` run_pipeline: 7 parameters (limit 4); group them in a typed request object
- FAIL [size] `sim_bench/pipeline/steps/cluster_scenes.py:1` pipeline step file has 120 source lines (limit 80)
- FAIL [size] `sim_bench/pipeline/steps/select_best.py:1` pipeline step file has 477 source lines (limit 80)
- FAIL [complexity] `sim_bench/pipeline/steps/select_best.py:226` SelectBestStep.process: cyclomatic complexity 16 (limit 10)
- FAIL [nesting] `sim_bench/pipeline/steps/select_best.py:226` process: nesting depth 4 (limit 3)
- FAIL [complexity] `sim_bench/pipeline/steps/select_best.py:344` SelectBestStep._select_from_cluster: cyclomatic complexity 12 (limit 10)
- FAIL [complexity] `sim_bench/pipeline/steps/select_best.py:546` SelectBestStep._apply_siamese_tiebreaker: cyclomatic complexity 11 (limit 10)
- FAIL [size] `sim_bench/public_api/album_repo.py:1` module has 432 source lines (limit 300)
- FAIL [complexity] `sim_bench/public_api/album_repo.py:261` PublicAlbumRepo._album: cyclomatic complexity 13 (limit 10)
- FAIL [complexity] `sim_bench/public_api/album_repo.py:364` PublicAlbumRepo._photos: cyclomatic complexity 21 (limit 10)
- FAIL [complexity] `sim_bench/public_api/album_repo.py:400` PublicAlbumRepo.people: cyclomatic complexity 14 (limit 10)
- FAIL [complexity] `sim_bench/public_api/album_repo.py:435` PublicAlbumRepo.developer: cyclomatic complexity 13 (limit 10)
- FAIL [complexity] `sim_bench/public_api/album_repo.py:538` PublicAlbumRepo.merge_people: cyclomatic complexity 17 (limit 10)
- WARN [params] `sim_bench/public_api/album_repo.py:225` __init__: 5 parameters (limit 4); group them in a typed request object
- FAIL [telemetry] `sim_bench/public_api/app.py:109` new route create_app.me: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:119` new route create_app.consent: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:128` new route create_app.delete_me: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:135` new route create_app.restore_me: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:141` new route create_app.create_upload: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:148` new route create_app.complete_upload: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:156` new route create_app.list_albums: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:161` new route create_app.get_album: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:165` new route create_app.get_photos: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:177` new route create_app.get_people: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:183` new route create_app.rename_person: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:190` new route create_app.merge_people: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:196` new route create_app.mark_not_a_person: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:205` new route create_app.rerun_album: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:214` new route create_app.delete_album: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:221` new route create_app.restore_album: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:229` new route create_app.report_photo: no start/end, error, id log
- FAIL [telemetry] `sim_bench/public_api/app.py:241` new route create_app.get_developer: no start/end, error, id log
- WARN [params] `sim_bench/public_api/app.py:75` create_app: 10 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/app.py:183` rename_person: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/public_api/app.py:289` 6 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [params] `sim_bench/public_api/auth.py:38` __init__: 5 parameters (limit 4); group them in a typed request object
- FAIL [leak] `sim_bench/public_api/deleter.py:247` imports sim_bench.api.database.run_rows, breaking contract 'public API does not import the frozen owner API'
- WARN [params] `sim_bench/public_api/deleter.py:78` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/public_api/deleter.py:239` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/public_api/deleter.py:264` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- FAIL [complexity] `sim_bench/public_api/limits.py:88` Limits.__post_init__: cyclomatic complexity 13 (limit 10)
- FAIL [complexity] `sim_bench/public_api/uploads.py:144` UploadService._checked: cyclomatic complexity 11 (limit 10)
- FAIL [complexity] `sim_bench/public_api/uploads.py:222` UploadService.complete: cyclomatic complexity 11 (limit 10)
- WARN [params] `sim_bench/public_api/uploads.py:112` __init__: 11 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/uploads.py:340` _add_rerun_upload: 5 parameters (limit 4); group them in a typed request object
- FAIL [complexity] `sim_bench/public_api/wording.py:107` load_wording: cyclomatic complexity 18 (limit 10)
- FAIL [complexity] `sim_bench/serving/curate_job.py:165` JobCurator.calc: cyclomatic complexity 13 (limit 10)
- FAIL [complexity] `sim_bench/serving/curate_job.py:253` JobCurator._write_bundle: cyclomatic complexity 13 (limit 10)
- WARN [params] `sim_bench/serving/curate_job.py:73` run_pipeline: 8 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/curate_job.py:151` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/curate_job.py:165` existing job handler JobCurator.calc: no start/end, error log
- WARN [params] `sim_bench/serving/curate_job.py:216` _finish: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/curate_job.py:253` _write_bundle: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/db_progress.py:36` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/db_progress.py:92` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/db_progress.py:109` on_fraction: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/db_progress.py:129` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/db_progress.py:145` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/dispatcher.py:38` __init__: 6 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/dispatcher.py:87` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- FAIL [size] `sim_bench/serving/job_service.py:1` module has 311 source lines (limit 300)
- FAIL [complexity] `sim_bench/serving/job_service.py:239` JobService.create: cyclomatic complexity 20 (limit 10)
- FAIL [complexity] `sim_bench/serving/job_service.py:286` JobService.run: cyclomatic complexity 24 (limit 10)
- WARN [params] `sim_bench/serving/job_service.py:132` estimate: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/job_service.py:179` 8 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [except] `sim_bench/serving/job_service.py:279` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [telemetry] `sim_bench/serving/job_service.py:286` existing job handler JobService.run: no start/end log
- FAIL [size] `sim_bench/serving/modal_app.py:1` module has 333 source lines (limit 300)
- FAIL [complexity] `sim_bench/serving/modal_app.py:144` _curate: cyclomatic complexity 11 (limit 10)
- FAIL [telemetry] `sim_bench/serving/modal_app.py:520` new modal public_api: no start/end, error, id log
- WARN [telemetry] `sim_bench/serving/modal_app.py:123` existing modal gpu_smoke: no start/end, error, id log
- WARN [telemetry] `sim_bench/serving/modal_app.py:192` existing modal curate: no start/end, error, id log
- WARN [params] `sim_bench/serving/modal_app.py:240` _curate_job: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:294` curate_job: 6 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/modal_app.py:294` existing modal curate_job: no start/end, error, id log
- WARN [params] `sim_bench/serving/modal_app.py:305` curate_job_cpu: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:412` start: 5 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/modal_app.py:530` existing modal main: no start/end, error, id log
- WARN [telemetry] `sim_bench/serving/pipeline_runner.py:62` existing job handler SpecBuilder.calc: no start/end, error, id log
- WARN [except] `sim_bench/serving/queue_kick.py:42` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- FAIL [telemetry] `sim_bench/serving/queue_watcher.py:55` new job handler QueueWatcher.run: no error, id log
- WARN [params] `sim_bench/serving/queue_watcher.py:39` __init__: 5 parameters (limit 4); group them in a typed request object
- FAIL [telemetry] `sim_bench/serving/retention.py:79` new job handler RetentionSweeper.calc: no start/end log
- FAIL [complexity] `sim_bench/serving/run_output.py:51` build_image_metrics: cyclomatic complexity 43 (limit 10)
- FAIL [nesting] `sim_bench/serving/run_output.py:51` build_image_metrics: nesting depth 4 (limit 3)
- FAIL [duplicate] `sim_bench/serving/run_output.py:76` 11-line block repeated at sim_bench/serving/run_output.py:105
- FAIL [duplicate] `sim_bench/serving/run_output.py:105` 11-line block repeated at sim_bench/serving/run_output.py:76
- FAIL [complexity] `sim_bench/serving/run_output.py:256` RunOutput.from_context: cyclomatic complexity 16 (limit 10)
- FAIL [complexity] `sim_bench/serving/run_output.py:293` RunOutput.remap: cyclomatic complexity 13 (limit 10)
- FAIL [nesting] `sim_bench/serving/run_output.py:293` remap: nesting depth 4 (limit 3)
- WARN [except] `sim_bench/serving/run_record.py:103` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/run_watchdog.py:69` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/run_watchdog.py:82` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/staging.py:73` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/staging.py:134` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- FAIL [telemetry] `sim_bench/serving/upload_stager.py:113` new job handler UploadStager.calc: no start/end, error log
- FAIL [complexity] `sim_bench/serving/upload_stager.py:174` launch_upload_job: cyclomatic complexity 11 (limit 10)
- WARN [params] `sim_bench/serving/upload_stager.py:104` __init__: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/upload_stager.py:148` _stage_one: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/upload_stager.py:174` launch_upload_job: 5 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/worker_persister.py:107` existing job handler WorkerPersister.calc: no start/end, error log
- WARN [except] `sim_bench/serving/worker_persister.py:140` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/worker_persister.py:150` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- FAIL [complexity] `sim_bench/storage/object_store.py:34` check_key: cyclomatic complexity 12 (limit 10)

## Outside the changed modules (context)

- INFO [leak] `sim_bench/pipeline/base.py:155` imports sim_bench.pipeline.steps.configs._validate, breaking contract 'pipeline engine imports no domain code'
- INFO [leak] `sim_bench/pipeline/cache_handler.py:12` imports sim_bench.api.database.models, breaking contract 'pipeline engine imports no domain code'

## SOLID (reviewer fills: 1-5 each, none below 3, every 3 gets a TODO ticket)

| Module | S | O | L | I | D | Evidence (one line per letter) |
|---|---|---|---|---|---|---|
| `scripts/backfill_run_steps.py` | _ | _ | _ | _ | _ | _ |
| `scripts/check_google_signin.py` | _ | _ | _ | _ | _ | _ |
| `scripts/prd_lint.py` | _ | _ | _ | _ | _ | _ |
| `scripts/public_upload_trial.py` | _ | _ | _ | _ | _ | _ |
| `scripts/r2_cors.py` | _ | _ | _ | _ | _ | _ |
| `scripts/secret_scan.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/near_duplicates.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/normalizer.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/scene_split.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/tiers.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/api/database/run_rows.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/api/routers/pipeline.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/api/services/pipeline_service.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/album_builder.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/db.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/jobs.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/loader.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/local_renders.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/models.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/run_steps.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/context.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/executor.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/run.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/cluster_scenes.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/configs/cluster_scenes.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/select_best.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/__init__.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/accounts.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/album_repo.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/app.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/auth.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/deleter.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/limits.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/names.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/reports.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/schemas.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/signin_probe.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/uploads.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/wording.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/curate_job.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/db_progress.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/dispatcher.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/input_store.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/job_service.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/modal_app.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/pipeline_runner.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/queue_kick.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/queue_watcher.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/retention.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/run_output.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/run_record.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/run_watchdog.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/staging.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/upload_stager.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/worker_persister.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/storage/object_store.py` | _ | _ | _ | _ | _ | _ |
