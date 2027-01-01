# spec-126 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap: owner decision 35 (cross-cutting) · see [ROADMAP.md](../../ROADMAP.html)

**Status:** Implemented 2027-01-01 (owner request 2027-01-01, decision 35; approved as asked)

## 2027-01-01 — Code review: 0 High, Implemented

[REVIEW.md](REVIEW.html) walks sections 1-9: all pass, section 8 pass-with-followup. Fixed during the review:
dead `module_name`; non-ASCII file names (git quoting); `valid` read as an id; `mapper.get` read as a route; an
unreadable import-linter report now WARNs instead of passing. SOLID: one 3 (`telemetry.py` S) -> TODO spec-126 F1.

| Claim | Evidence |
|---|---|
| Review fixes hold | `tests/scripts/test_review_gate.py` 18 passed (new: `test_lookalike_names_are_not_routes_or_ids`, `test_unreadable_report_with_broken_contracts_warns`, non-ASCII path in `test_changed_files_since_base`) |
| Nothing nearby broke | `tests/scripts tests/architecture tests/test_prd_lint.py` 180 passed |
| Own scorecard | `scorecard.md` 13 modules, 0 FAIL, 0 WARN |
| Baseline unchanged by the fixes | `baseline_scorecard.md` 78 FAIL, 69 WARN |
| Follow-ups | TODO.md "spec-126 review gate v2": F1-F4 |

## 2027-01-01 — W1-W6 landed: the gate runs, baseline recorded, its own scorecard 0 FAIL

`python -m scripts.review_gate` scores every changed `.py` / `.ts` module (7 checks, one class each) and writes an
ASCII Markdown scorecard with an empty SOLID table. Checklist section 9 and `/code-review` now require it.

| Claim | Evidence |
|---|---|
| Every rule behaves as specified (R1-R10) | `tests/scripts/test_review_gate.py`: **18 passed**, no network (fixtures in `tests/scripts/fixtures/review_gate/`, throwaway git repos) |
| Nothing nearby broke | `tests/scripts tests/architecture tests/test_prd_lint.py`: **180 passed**, 0 failed |
| Dev tools installed on Windows (R11) | radon 6.0.1, import-linter 2.18 (grimp 3.21) in `D:/sim-bench/.venv`; numpy still 1.26.4 |
| Leak contracts find real breaks (R6) | 4 today: `pipeline/context.py` -> `face_cluster.filter_context`, `pipeline/cache_handler.py` -> `api.database.models`, `pipeline/base.py` -> `pipeline.steps.configs._validate`, `public_api/deleter.py:247` -> `api.database.run_rows` |
| jscpd path works | one real run with `--allow-npx-download` (18 s, 56 modules): 1 duplicate block; the offline fallback finds 0 (it needs 11 identical lines, jscpd matches tokens) |
| Baseline (R13) | `baseline_scorecard.md`: spec-120 `main...2073a65`, 56 modules, **78 FAIL, 69 WARN** |
| The gate passes itself (R14) | `scorecard.md`: 13 modules, 0 FAIL, 0 WARN, exit 0; 3 FAILs it found in its own first draft were fixed (complexity 21 and 11, nesting 4) |
| Bug caught while building | radon already lists methods; walking `Class.methods` again scored every method twice (65 -> 40 complexity FAILs). Test `test_each_method_and_closure_is_scored_once` |

**Worst 10 in the baseline** (not fixed here, per the owner's brief; candidates for follow-up tickets):

| # | Module | Finding |
|---|---|---|
| 1 | `sim_bench/serving/run_output.py:51` | `build_image_metrics` complexity 43, nesting 4, and an 11-line block repeated at :76 / :105 |
| 2 | `sim_bench/public_api/app.py` | 21 new routes with no logging at all (no start/end, error or id); the public API's whole surface |
| 3 | `sim_bench/public_api/deleter.py:247` | imports `sim_bench.api.database.run_rows`: breaks spec-120's own "owner API stays frozen" rule |
| 4 | `sim_bench/pipeline/steps/select_best.py` | step file 477 source lines (limit 80), `process` nesting 4 |
| 5 | `sim_bench/serving/job_service.py` | `JobService.run` complexity 24, `create` 20; module 311 lines |
| 6 | `sim_bench/public_api/album_repo.py` | 432 source lines (limit 300); `_photos` complexity 21 |
| 7 | `sim_bench/album/normalizer.py:111` | `normalize` complexity 24 |
| 8 | `sim_bench/control/loader.py:114` | `ResultsLoader._photo_rows` complexity 23 |
| 9 | `sim_bench/pipeline/context.py:12` | the generic pipeline engine imports `face_cluster.filter_context` (domain leak) |
| 10 | `sim_bench/serving/modal_app.py` | 333 source lines; new Modal function `public_api` has no logs |

Also notable: `scripts/prd_lint.py` `lint` complexity 35 and `code_index` nesting 7; 22 broad log-and-continue
excepts (5 in `pipeline/executor.py`, 3 in `serving/db_progress.py`) for a reviewer to judge.

## 2027-01-01 — Drafted

Spec written with the `/prd` procedure from the owner's request. Grounding done on the code:

| Claim | Evidence |
|---|---|
| Generic packages chosen from the tree | `sim_bench/storage`, `sim_bench/utils`, `sim_bench/config.py`, logging modules, the pipeline engine (`base`, `builder`, `cache_handler`, `config`, `context`, `executor`, `registry`, `serializers`) |
| import-linter works on this repo in under 1 s | trial run, 600 files, 3 contracts |
| Pipeline steps are logged centrally | `sim_bench/pipeline/executor.py` logs start, duration and error per step |
| jscpd is not installed locally | `npx --no-install jscpd` refuses; the fallback runs by default |

## Intended CHANGES_LOG entry (for the integrator)

```
### 2027-01-01 [FEATURE] spec-126 code review gate v2 (owner decision 35)
- Files: scripts/review_gate.py, scripts/review_gate_lib/{__init__,model,changed_files,complexity,exceptions,size,
  typescript,duplicates,leaks,telemetry,scorecard,pyast}.py (new); tests/scripts/test_review_gate.py +
  tests/scripts/fixtures/review_gate/ (new); pyproject.toml ([tool.importlinter] 3 contracts); setup.cfg (dev
  extras radon, import-linter); docs/guides/CODE_REVIEW_CHECKLIST.md (section 9); .claude/commands/code-review.md;
  specs/126-review-gate-v2/ (spec, tasks, updates, brief, baseline_scorecard, scorecard, REVIEW).
- Change: `python -m scripts.review_gate` scores every changed .py/.ts module (complexity > 10, nesting > 3,
  swallowed excepts, size > 300 / step > 80, duplicate blocks >= 11 lines, import-linter domain leaks, boundary
  logging) into an ASCII Markdown scorecard with an empty SOLID table; exit 1 on any FAIL. Every REVIEW.md now
  carries it, SOLID 1-5 per module, none below 3.
- Reason: owner request 2027-01-01, review code along the way. Baseline over spec-120: 78 FAIL, 69 WARN.
```
