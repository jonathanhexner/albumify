# Tasks: Code review gate v2 (126)

**Status:** Code Review (W1-W6 done 2027-01-01) · [spec.md](spec.html) · [updates.md](updates.html)

## Design Notes
- **D1**: One `Check` protocol, `calc(CheckInputs) -> CheckResult` (findings + per-module numbers); `ReviewGate` holds a list of checks. A new rule is a new class (open/closed), each file one responsibility.
- **D2**: Python rules use `ast` + radon; TypeScript gets a light scanner (no parser, no network), so its complexity is "n/a".
- **D3**: Severities: FAIL (exit 1), WARN (reviewer reads), INFO (context, e.g. a leak in an unchanged module).
- **D4**: "New" boundary = a boundary name in the changed file that is absent from the merge-base version of that file.
- **D5**: Leak contracts live in `pyproject.toml` `[tool.importlinter]`, direct imports only; run in a subprocess with `COLUMNS=1000` (its output wraps otherwise).
- **D6**: The gate's own modules must pass the gate: each file under 300 lines, each function complexity 10 or less.
- **D7**: jscpd only from a local binary or `--allow-npx-download`; the fallback matches exact lines (stricter).

## Phase W1: Skeleton, changed files, scorecard
- [x] T1.1 Types in `scripts/review_gate_lib/model.py`; empty `scripts/review_gate_lib/__init__.py` (R9)
- [x] T1.2 `ChangedFiles` in `scripts/review_gate_lib/changed_files.py`: merge base, committed + uncommitted + untracked, `--head`, exclusions, base text (R1)
- [x] T1.3 `ScorecardWriter` in `scripts/review_gate_lib/scorecard.py` (R9)
- [x] T1.4 `ReviewGate`, `GateResult`, `main` in `scripts/review_gate.py` (`GateInputs` in `model.py`) (R10)
- [x] T1.5 Tests `test_changed_files_since_base`, `test_scorecard_has_solid_rows_and_is_ascii`, `test_exit_code_follows_fails` in `tests/scripts/test_review_gate.py`

**Checkpoint**: `pytest tests/scripts/test_review_gate.py -k "changed or scorecard or exit"` green. R1 R9 R10

## Phase W2: Complexity, exceptions, size, TypeScript
- [x] T2.1 `ComplexityCheck` in `scripts/review_gate_lib/complexity.py` (R2)
- [x] T2.2 `ExceptionCheck` in `scripts/review_gate_lib/exceptions.py`; log-call helper `scripts/review_gate_lib/pyast.py` (R3)
- [x] T2.3 `SizeCheck` in `scripts/review_gate_lib/size.py` (R4)
- [x] T2.4 `TypeScriptCheck` in `scripts/review_gate_lib/typescript.py` (R8)
- [x] T2.5 Fixture modules in `tests/scripts/fixtures/review_gate/` and tests `test_complexity_and_nesting`, `test_swallowed_exceptions`, `test_module_size_rules`, `test_typescript_scan`

**Checkpoint**: those 4 tests green. R2 R3 R4 R8

## Phase W3: Duplicates
- [x] T3.1 `DuplicateCheck` in `scripts/review_gate_lib/duplicates.py`: jscpd JSON report when available, line-window fallback (R5)
- [x] T3.2 Tests `test_duplicates_fallback_py_and_ts`, `test_jscpd_report_is_parsed` (a saved report, no npx)

**Checkpoint**: both green with no network. R5

## Phase W4: Domain-leak contracts, dev extras
- [x] T4.1 Contracts in `pyproject.toml` `[tool.importlinter]` (R6)
- [x] T4.2 `LeakCheck` in `scripts/review_gate_lib/leaks.py` (R6)
- [x] T4.3 `setup.cfg` `dev` extras; `pip install radon import-linter` into `D:/sim-bench/.venv` (R11)
- [x] T4.4 Test `test_leak_contract_break` (two tiny packages in a temp dir with their own contract)

**Checkpoint**: test green; the real repo run lists today's breaks. R6 R11

## Phase W5: Boundary telemetry
- [x] T5.1 `TelemetryCheck` in `scripts/review_gate_lib/telemetry.py` (R7)
- [x] T5.2 Test `test_telemetry_new_vs_existing_boundary` (route, Modal function, job handler; new FAIL, existing WARN, covered PASS)

**Checkpoint**: test green. R7

## Phase W6: Checklist 9, baseline, own review
- [x] T6.1 Section 9 in `docs/guides/CODE_REVIEW_CHECKLIST.md`; gate step in `.claude/commands/code-review.md` (R12)
- [x] T6.2 Baseline `specs/126-review-gate-v2/baseline_scorecard.md` over `main...2073a65`; worst 10 in updates.md (R13)
- [x] T6.3a The gate over this branch: 0 FAIL in its own modules (`scorecard.md`)
- [ ] T6.3b `/code-review` -> `specs/126-review-gate-v2/REVIEW.md` with SOLID filled (R14)

**Checkpoint**: full `tests/scripts/` green; REVIEW.md has no High open. R12 R13 R14
