# Gate v2 scorecard

Scope: changed since merge base with `origin/main`. 23 modules. Verdict: **PASS** - 0 FAIL, 17 WARN, 0 INFO in the changed modules.

## Modules

| Module | SLOC | Max CC | Max nest | Try (swallowed) | Dup lines | Leaks | Boundaries logged | FAIL | WARN | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `scripts/hardening/fire_cleanup.py` | 175 | 10 | 2 | 2 (0) | 0 | 0 | - | 0 | 1 | pass |
| `scripts/hardening/load_pass.py` | 165 | 10 | 2 | 2 (0) | 0 | 0 | - | 0 | 1 | pass |
| `scripts/hardening/migrate_copy_names.py` | 83 | 7 | 2 | 1 (0) | 0 | 0 | - | 0 | 1 | pass |
| `scripts/hardening/odd_set_trial.py` | 133 | 7 | 3 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/public_upload_trial.py` | 127 | 7 | 2 | 0 (0) | 0 | 0 | - | 0 | 1 | pass |
| `sim_bench/control/loader.py` | 183 | 7 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/control/local_renders.py` | 131 | 10 | 2 | 3 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/api_hardening.py` | 40 | 3 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/app.py` | 257 | 10 | 2 | 2 (0) | 0 | 0 | 23/23 | 0 | 2 | pass |
| `sim_bench/public_api/limits.py` | 197 | 9 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/share_routes.py` | 123 | 6 | 2 | 0 (0) | 0 | 0 | 5/5 | 0 | 0 | pass |
| `sim_bench/public_api/shares.py` | 160 | 6 | 1 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/modal_app.py` | 369 | 9 | 1 | 6 (0) | 0 | 0 | 3/5 | 0 | 7 | pass |
| `sim_bench/serving/pixel_budget.py` | 32 | 2 | 1 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/serving/staging.py` | 115 | 6 | 3 | 4 (2) | 0 | 0 | - | 0 | 2 | pass |
| `sim_bench/serving/upload_stager.py` | 256 | 9 | 2 | 3 (0) | 0 | 0 | 1/1 | 0 | 2 | pass |
| `sim_bench/storage/copy_names.py` | 21 | 9 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/storage/object_store.py` | 189 | 9 | 2 | 3 (0) | 0 | 0 | - | 0 | 0 | pass |
| `web/app/s/open/route.ts` | 9 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/app/s/save/route.ts` | 12 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/app/s/share_answer.ts` | 35 | n/a | 2 | 1 (0) | 0 | - | - | 0 | 0 | pass |
| `web/lib/shared.ts` | 149 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/tests/unit/shared.test.ts` | 172 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |

## Findings

- WARN [params] `scripts/hardening/fire_cleanup.py:100` move_dates: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `scripts/hardening/load_pass.py:89` _get: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `scripts/hardening/migrate_copy_names.py:66` _move_photo: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `scripts/public_upload_trial.py:69` upload: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/app.py:93` create_app: 10 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/app.py:233` rename_person: 5 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/modal_app.py:129` existing modal gpu_smoke: no start/end, error, id log
- WARN [except] `sim_bench/serving/modal_app.py:205` 6 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [params] `sim_bench/serving/modal_app.py:255` _curate_job: 7 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:309` curate_job: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:323` curate_job_cpu: 6 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/modal_app.py:443` start: 5 parameters (limit 4); group them in a typed request object
- WARN [telemetry] `sim_bench/serving/modal_app.py:581` existing modal main: no start/end, error, id log
- WARN [except] `sim_bench/serving/staging.py:110` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/serving/staging.py:195` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [params] `sim_bench/serving/upload_stager.py:167` __init__: 9 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/serving/upload_stager.py:336` launch_upload_job: 5 parameters (limit 4); group them in a typed request object

## Outside the changed modules (context)

- INFO [leak] `sim_bench/pipeline/base.py:155` imports sim_bench.pipeline.steps.configs._validate, breaking contract 'pipeline engine imports no domain code'
- INFO [leak] `sim_bench/pipeline/cache_handler.py:12` imports sim_bench.api.database.models, breaking contract 'pipeline engine imports no domain code'

## SOLID (reviewer fills: 1-5 each, none below 3, every 3 gets a TODO ticket)

| Module | S | O | L | I | D | Evidence (one line per letter) |
|---|---|---|---|---|---|---|
| `scripts/hardening/fire_cleanup.py` | _ | _ | _ | _ | _ | _ |
| `scripts/hardening/load_pass.py` | _ | _ | _ | _ | _ | _ |
| `scripts/hardening/migrate_copy_names.py` | _ | _ | _ | _ | _ | _ |
| `scripts/hardening/odd_set_trial.py` | _ | _ | _ | _ | _ | _ |
| `scripts/public_upload_trial.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/loader.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/control/local_renders.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/api_hardening.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/app.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/limits.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/share_routes.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/shares.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/modal_app.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/pixel_budget.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/staging.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/serving/upload_stager.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/storage/copy_names.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/storage/object_store.py` | _ | _ | _ | _ | _ | _ |
| `web/app/s/open/route.ts` | _ | _ | _ | _ | _ | _ |
| `web/app/s/save/route.ts` | _ | _ | _ | _ | _ | _ |
| `web/app/s/share_answer.ts` | _ | _ | _ | _ | _ | _ |
| `web/lib/shared.ts` | _ | _ | _ | _ | _ | _ |
| `web/tests/unit/shared.test.ts` | _ | _ | _ | _ | _ | _ |
