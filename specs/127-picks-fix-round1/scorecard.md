# Gate v2 scorecard

Scope: changed since merge base with `origin/main`. 31 modules. Verdict: **PASS** - 0 FAIL, 22 WARN, 0 INFO in the changed modules.

## Modules

| Module | SLOC | Max CC | Max nest | Try (swallowed) | Dup lines | Leaks | Boundaries logged | FAIL | WARN | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `scripts/picks_replay.py` | 213 | 8 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/best_picker.py` | 291 | 8 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/best_picker_config.py` | 123 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/moment_chooser.py` | 24 | 2 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/moment_dedup.py` | 64 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/album/normalizer.py` | 110 | 9 | 2 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/album/soft_frames.py` | 37 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/api/schemas/result.py` | 99 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/context.py` | 111 | 7 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/scoring/person_penalty.py` | 196 | 10 | 2 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/pipeline/scoring/strategy.py` | 88 | 4 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/steps/configs/filter_quality.py` | 34 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/steps/configs/insightface_score_eyes.py` | 15 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/pipeline/steps/filter_quality.py` | 40 | 4 | 1 | 0 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/pipeline/steps/insightface_score_eyes.py` | 47 | 5 | 2 | 0 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/pipeline/steps/score_iqa.py` | 43 | 3 | 1 | 0 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/pipeline/steps/select_best.py` | 45 | 3 | 1 | 0 (0) | 0 | 0 | executor | 0 | 0 | pass |
| `sim_bench/portrait_analysis/eye_scorer.py` | 75 | 7 | 2 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/quality_assessment/noise_robust.py` | 56 | 6 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/quality_assessment/photo_scoring.py` | 52 | 6 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/quality_assessment/quality_filter.py` | 58 | 10 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/quality_assessment/rule_based.py` | 159 | 3 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/input_store.py` | 49 | 4 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/job_files.py` | 55 | 6 | 2 | 1 (1) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/serving/job_service.py` | 294 | 8 | 2 | 7 (0) | 0 | 0 | 1/1 | 0 | 2 | pass |
| `sim_bench/serving/modal_app.py` | 359 | 9 | 1 | 5 (0) | 0 | 0 | 3/5 | 0 | 6 | pass |
| `sim_bench/serving/run_output.py` | 225 | 9 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/runners.py` | 222 | 10 | 3 | 1 (0) | 0 | 0 | 0/3 | 0 | 6 | pass |
| `sim_bench/serving/serving_config.py` | 55 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/staging.py` | 113 | 6 | 3 | 4 (2) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/serving/upload_stager.py` | 231 | 9 | 2 | 3 (0) | 0 | 0 | 1/1 | 0 | 2 | pass |

## Findings

- WARN [params] `sim_bench/album/normalizer.py:22` classify: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/pipeline/scoring/person_penalty.py:14` __init__: 13 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/portrait_analysis/eye_scorer.py:46` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/job_files.py:50` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/job_service.py:114` estimate: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/job_service.py:151` 7 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [telemetry] `sim_bench/serving/modal_app.py:129` existing modal gpu_smoke: no start/end, error, id log
- WARN [params] `sim_bench/serving/modal_app.py:255` _curate_job: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:309` curate_job: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:323` curate_job_cpu: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:438` start: 5 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/modal_app.py:564` existing modal main: no start/end, error, id log
- WARN [telemetry] `sim_bench/serving/runners.py:54` existing job handler Runner.run: no start/end, error, id log
- WARN [params] `sim_bench/serving/runners.py:74` __init__: 5 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/runners.py:85` existing job handler LocalRunner.run: no start/end, error log
- WARN [params] `sim_bench/serving/runners.py:174` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/runners.py:186` existing job handler ModalRunner.run: no start/end, error, id log
- WARN [params] `sim_bench/serving/runners.py:246` make_runner: 5 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/serving/staging.py:102` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/staging.py:187` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/upload_stager.py:147` __init__: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/upload_stager.py:293` launch_upload_job: 5 parameters (limit 4); group them in a typed request object

## Outside the changed modules (context)

- INFO [leak] `sim_bench/pipeline/base.py:155` imports sim_bench.pipeline.steps.configs._validate, breaking contract 'pipeline engine imports no domain code'
- INFO [leak] `sim_bench/pipeline/cache_handler.py:12` imports sim_bench.api.database.models, breaking contract 'pipeline engine imports no domain code'

## SOLID (reviewer fills: 1-5 each, none below 3, every 3 gets a TODO ticket)

| Module | S | O | L | I | D | Evidence (one line per letter) |
|---|---|---|---|---|---|---|
| `scripts/picks_replay.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/best_picker.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/best_picker_config.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/moment_chooser.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/moment_dedup.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/normalizer.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/album/soft_frames.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/api/schemas/result.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/context.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/scoring/person_penalty.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/scoring/strategy.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/configs/filter_quality.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/configs/insightface_score_eyes.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/filter_quality.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/insightface_score_eyes.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/score_iqa.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/pipeline/steps/select_best.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/portrait_analysis/eye_scorer.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/quality_assessment/noise_robust.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/quality_assessment/photo_scoring.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/quality_assessment/quality_filter.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/quality_assessment/rule_based.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/input_store.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/job_files.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/job_service.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/modal_app.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/run_output.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/runners.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/serving_config.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/staging.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/upload_stager.py` | _ | _ | _ | _ | _ | _ |
