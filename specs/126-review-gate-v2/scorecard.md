# Gate v2 scorecard

Scope: changed since merge base with `2073a65`. 13 modules. Verdict: **PASS** - 0 FAIL, 0 WARN, 0 INFO in the changed modules.

## Modules

| Module | SLOC | Max CC | Max nest | Try (swallowed) | Dup lines | Leaks | Boundaries logged | FAIL | WARN | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `scripts/review_gate.py` | 79 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/__init__.py` | 0 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/changed_files.py` | 43 | 8 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/complexity.py` | 75 | 10 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/duplicates.py` | 104 | 6 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/exceptions.py` | 55 | 10 | 3 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/leaks.py` | 60 | 8 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/model.py` | 40 | 3 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/pyast.py` | 21 | 5 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/scorecard.py` | 61 | 6 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/size.py` | 34 | 7 | 2 | 1 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/telemetry.py` | 118 | 10 | 2 | 2 (0) | 0 | 0 | - | 0 | 0 | pass |
| `scripts/review_gate_lib/typescript.py` | 54 | 7 | 3 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |

## Findings

None.

## Outside the changed modules (context)

- INFO [leak] `sim_bench/pipeline/base.py:155` imports sim_bench.pipeline.steps.configs._validate, breaking contract 'pipeline engine imports no domain code'
- INFO [leak] `sim_bench/pipeline/cache_handler.py:12` imports sim_bench.api.database.models, breaking contract 'pipeline engine imports no domain code'
- INFO [leak] `sim_bench/pipeline/context.py:12` imports face_cluster.filter_context, breaking contract 'pipeline engine imports no domain code'
- INFO [leak] `sim_bench/public_api/deleter.py:247` imports sim_bench.api.database.run_rows, breaking contract 'public API does not import the frozen owner API'

## SOLID (reviewer fills: 1-5 each, none below 3, every 3 gets a TODO ticket)

| Module | S | O | L | I | D | Evidence (one line per letter) |
|---|---|---|---|---|---|---|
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
