# spec-126 — Code review (2027-01-01)

**Spec:** [spec.md](spec.html) · **Scope:** `git diff 2073a65...HEAD` (this lane only; the branch sits on spec-120) ·
**Checklist:** `docs/guides/CODE_REVIEW_CHECKLIST.md` sections 1-9 · **Verdict:** **Accept, 0 High**, 4 follow-ups in TODO.md

## Part 1 · How it works

```
python -m scripts.review_gate --base main [--head REF] --out card.md
        |
ReviewGate.calc(GateInputs)                          scripts/review_gate.py
  |-- ChangedFiles.calc -> [ModuleFile(path, lang, text, base_text)]      changed_files.py (git only)
  |-- for check in [Size, Complexity, Exception, TypeScript, Duplicate, Leak, Telemetry]:
  |       check.calc(CheckInputs) -> CheckResult(findings, metrics)      one file each
  |           Complexity: radon + ast      Leak: import-linter subprocess + pyproject contracts
  |           Duplicate: jscpd (local / --allow-npx-download) else line windows
  |           Exception + Telemetry share pyast.log_level
  |-- ScorecardWriter.calc -> ASCII Markdown (modules, findings, context, empty SOLID table)
  `-- exit 1 if a changed module has a FAIL
```

Dependency direction: `review_gate.py` -> `review_gate_lib/*` -> `model.py` (+ `pyast.py`). No lib module imports
`review_gate.py`; no product package (`sim_bench`, `face_cluster`) is imported. 13 new modules, 751 source lines.

## Part 2 · Findings per checklist section

### §1 Structure — pass
- Largest module `telemetry.py` 119 source lines; every module under 300; one responsibility per file (see SOLID).
- No function over 4 parameters (gate: 0 WARN). Dead code: `changed_files.module_name` was unused; removed in this review.
- Layering recorded above and checked by hand: lib modules import only `model` / `pyast` / `size.is_step_file`.

### §2 Code quality — pass
- try/except: 5 blocks, all narrow (`SyntaxError`, `ValueError`), each returns a defined value; no broad except.
- Max nesting 3 (`duplicates`, `exceptions`, `typescript`); max complexity 10 (3 functions at the limit).
- Silent defaults: an import-linter report that says "N broken" but parses to nothing now raises a WARN
  (`read_report`, added in this review) instead of passing silently.

### §3 Naming and package structure — pass
- `scripts/review_gate_lib/` groups 12 files with one concern; names match contents. `__all__` not used (project
  convention: none of `scripts/` uses it).

### §4 Layering and coupling — pass
- No duplicated logic (gate duplicate check: 0 lines). The log-call rule lives once in `pyast.py`.
- Single writer: the gate only writes the `--out` file.

### §5 Testability — pass
| Kind | Count | Where |
|---|---|---|
| Unit on fixture modules | 14 | `tests/scripts/test_review_gate.py` (complexity, nesting, excepts, size, TS, duplicates, telemetry, scorecard, report parsing) |
| Git / subprocess integration (throwaway repos, real import-linter) | 4 | changed files incl. a non-ASCII name, exit code, CLI, leak contract |
| Real data | 2 runs | baseline over spec-120 (56 modules, finds the 4 known leaks and the 43-complexity function); the gate over itself |

Failure-mode walk-through: method scored twice -> `test_each_method_and_closure_is_scored_once` (this bug happened
while building); `elif` counted as nesting -> `test_complexity_and_nesting` (`chain` passes); lookalike route /
id names -> `test_lookalike_names_are_not_routes_or_ids`; unreadable leak report -> `test_unreadable_report_with_broken_contracts_warns`;
quoted git paths -> `test_changed_files_since_base`. No mocks. 18 passed; `tests/scripts tests/architecture
tests/test_prd_lint.py` 180 passed.

### §6 Boundary contracts — pass
- Boundaries are CLI args, git output and import-linter / jscpd output. Typed dataclasses (frozen where shared).
  import-linter output is read with `COLUMNS=1000` (it wraps otherwise) and guarded as above; jscpd output is JSON.
- No Pydantic / Pandera / DB / config knob involved.

### §7 Documentation — pass
- spec.md, tasks.md, updates.md, brief.html, this REVIEW.md present; checklist section 9 and `/code-review` updated.
- No product class, schema, DB column or pipeline step changed, so no `docs/architecture/*.html` update is due.
- CHANGES_LOG: intended entry at the end of updates.md (the integrator adds it on merge, per the lane brief).

### §8 Risk register — pass-with-followup
- Heuristics: telemetry and swallow rules read code shape. The reviewer can overrule in REVIEW.md (section 9 says so).
- Stricter offline duplicate finder: exact lines only; on spec-120 jscpd found 1 block, the fallback 0. Documented.
- `--head` mode: changed files and their text come from the commit, but import-linter and jscpd read the working
  tree. Same result when the tree is clean at that commit (true for the baseline); documented here.
- TypeScript scanner: an arrow function `{` right after `if (...)` counts as a control level (possible false FAIL).
  No TS exists in the repo yet; revisit when spec-122's website lands.
- Cost: 2.5 s offline on 56 modules, 18 s with jscpd.

### §9 Gate v2 scorecard — pass
`scorecard.md`: 13 modules, **0 FAIL, 0 WARN**, exit 0. Context: 4 leaks outside the change (listed as INFO).

| Module | S | O | L | I | D | Evidence |
|---|---|---|---|---|---|---|
| `scripts/review_gate.py` | 4 | 5 | 4 | 4 | 4 | S: gate + thin CLI in one file; O: checks injected as a list; L/I: any `Check` works; D: `default_checks` names concrete classes, but `ReviewGate(checks=...)` takes any |
| `scripts/review_gate_lib/__init__.py` | n/a | n/a | n/a | n/a | n/a | empty marker |
| `scripts/review_gate_lib/changed_files.py` | 5 | 4 | 5 | 5 | 4 | S: only "which files changed"; D: calls git directly (it is the git adapter) |
| `scripts/review_gate_lib/complexity.py` | 4 | 4 | 5 | 5 | 4 | S: three function-shape rules (CC, nesting, params) in one class; D: radon imported directly |
| `scripts/review_gate_lib/duplicates.py` | 4 | 4 | 5 | 5 | 4 | S: one job, two strategies (jscpd, fallback) behind one `calc`; O: fallback swappable by flag |
| `scripts/review_gate_lib/exceptions.py` | 5 | 4 | 5 | 5 | 5 | S: except rules only; O: new kinds go in `MESSAGES` |
| `scripts/review_gate_lib/leaks.py` | 4 | 4 | 5 | 5 | 4 | S: run tool + read report + attribute; contracts live in pyproject, not code |
| `scripts/review_gate_lib/model.py` | 5 | 4 | 5 | 5 | 5 | types only; `Check` is a Protocol (checks depend on it, not on each other) |
| `scripts/review_gate_lib/pyast.py` | 5 | 4 | 5 | 5 | 5 | one question: is this a log call |
| `scripts/review_gate_lib/scorecard.py` | 5 | 4 | 5 | 5 | 5 | rendering only; a new metric column is one `COLUMNS` entry |
| `scripts/review_gate_lib/size.py` | 4 | 4 | 5 | 5 | 5 | S: also hosts `is_step_file`, which telemetry reuses |
| `scripts/review_gate_lib/telemetry.py` | **3** | 4 | 5 | 5 | 4 | S: boundary detection, log coverage and new-vs-existing in one file -> TODO spec-126 F1 |
| `scripts/review_gate_lib/typescript.py` | 4 | 4 | 5 | 5 | 5 | S: three TS rules over one scan |

## Part 3 · Verdict and follow-ups

| Section | Verdict |
|---|---|
| §1-§7, §9 | pass |
| §8 | pass-with-followup |

No High findings. Fixed during this review: dead `module_name`; git path quoting (non-ASCII names); `valid` read as
an id; `mapper.get` read as a route; silent pass on an unreadable import-linter report.

Follow-ups filed in `TODO.md` (section "spec-126 review gate v2"): **F1** split `telemetry.py` (the one SOLID 3);
**F2** a shared `log_boundary` helper, then fix the 22 new-boundary telemetry FAILs (needs a spec); **F3** ticket the
baseline's worst 10; **F4** the spec-implementer agent text still says 8 sections (agent config, owner's call).
