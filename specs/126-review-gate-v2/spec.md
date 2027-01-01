# spec-126 — Code review gate v2: a scorecard for every new or changed module

**Status:** Code Review (W1-W6 done 2027-01-01) · **Created:** 2027-01-01 · **Roadmap:** owner decision 35 (cross-cutting, every stage) · **Brief:** [brief.html](brief.html) · **Extends:** [CODE_REVIEW_CHECKLIST.md](../../docs/guides/CODE_REVIEW_CHECKLIST.md)

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

Every review gets a measured scorecard for each new or changed Python / TypeScript module: branching, nesting,
swallowed exceptions, size, duplicates, domain code leaking into generic packages, and boundary logging. A reviewer
adds SOLID 1-5 per module. The owner asked for this on 2027-01-01 (decision 35) so quality is checked along the way.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● done | The gate finds the `.py` / `.ts` / `.tsx` files changed since the merge base with `--base` (default `main`), committed, uncommitted and untracked, or up to `--head <ref>`; tests, specs, reports, notebooks and archives are left out unless `--include-tests` | `tests/scripts/test_review_gate.py::test_changed_files_since_base` (throwaway git repo) |
| R2 | ● done | Branching: radon cyclomatic complexity per function, FAIL above 10; nesting depth per function, FAIL above 3 (an `elif` chain is one level); more than 4 parameters is a WARN | `tests/scripts/test_review_gate.py::test_complexity_and_nesting` |
| R3 | ● done | try/except: a bare `except:` FAILs; a broad `except Exception` whose body only passes / continues FAILs; a broad one that only logs is a WARN (the reviewer decides if the path is load-bearing); more than 5 try blocks in a module is a WARN | `tests/scripts/test_review_gate.py::test_swallowed_exceptions` |
| R4 | ● done | Size: a module over 300 source lines FAILs unless its top 30 lines carry a `Size note:` justification; a pipeline step file (`sim_bench/pipeline/steps/`) over 80 FAILs | `tests/scripts/test_review_gate.py::test_module_size_rules` |
| R5 | ● done | Duplicates: blocks of 11+ lines repeated within or across the changed files, Python and TS, FAIL; uses jscpd when a local binary exists (or `npx --yes jscpd` with `--allow-npx-download`), else an exact-line-window fallback with the same threshold | `tests/scripts/test_review_gate.py::test_duplicates_fallback_py_and_ts`, `test_jscpd_report_is_parsed` |
| R6 | ● done | Domain leaks: import-linter contracts in `pyproject.toml` say the generic packages (storage, utils, config, logging, the pipeline engine) import no domain package, and the public API does not import the frozen owner API; a break in a changed module FAILs, one elsewhere is listed as INFO | `tests/scripts/test_review_gate.py::test_leak_contract_break`; real: today's 4 breaks found on this repo |
| R7 | ● done | Telemetry: FastAPI routes, Modal functions and job handlers (`sim_bench/serving` `run` / `calc` / `handle*`) need a start and an end log, an error log in an except, and an id in a log line; a new boundary missing any FAILs, an existing one WARNs; pipeline steps are covered by `PipelineExecutor` | `tests/scripts/test_review_gate.py::test_telemetry_new_vs_existing_boundary` |
| R8 | ● done | A TypeScript module gets size, nesting (braces of control blocks), try/catch count and empty-catch checks; cyclomatic complexity is "n/a" (no parser, no network) | `tests/scripts/test_review_gate.py::test_typescript_scan` |
| R9 | ● done | The scorecard is ASCII Markdown: one row per module, every finding with file:line, and an empty SOLID table (S, O, L, I, D, evidence) per module for the reviewer | `tests/scripts/test_review_gate.py::test_scorecard_has_solid_rows_and_is_ascii` |
| R10 | ● done | Exit code 1 on any FAIL, 0 otherwise; the console prints an ASCII summary only | `tests/scripts/test_review_gate.py::test_exit_code_follows_fails` |
| R11 | ● done | radon and import-linter are dev extras (`setup.cfg` `[options.extras_require] dev`) and installed in `.venv` | real: `pip show radon import-linter` in `D:/sim-bench/.venv` on Windows |
| R12 | ● done | Checklist section 9 "Gate v2 scorecard": thresholds, every REVIEW.md carries the scorecard, SOLID 1-5 per new/changed module, none below 3, every 3 gets a TODO ticket | `docs/guides/CODE_REVIEW_CHECKLIST.md` section 9 present; `.claude/commands/code-review.md` runs the gate |
| R13 | ● done | Baseline: the gate over spec-120's `main...HEAD` is saved and its worst 10 findings are listed; nothing in those modules is fixed here | real: `specs/126-review-gate-v2/baseline_scorecard.md` and the updates.md list |
| R14 | ◐ partly (gate 0 FAIL; REVIEW.md pending) | The gate's own modules pass the gate (0 FAIL) and its review has the scorecard with SOLID filled | real: `specs/126-review-gate-v2/REVIEW.md` |

**Definition of done:** R1-R14 ●, `tests/scripts/test_review_gate.py` green with no network, the gate's own scorecard 0 FAIL, REVIEW.md with no High open.

## 3. Plan

```mermaid
flowchart TD
  S1["<b>● W1: Skeleton, changed files, scorecard</b><br/><i>scripts/review_gate.py, review_gate_lib/model.py, changed_files.py, scorecard.py (new)</i>"] --> C1{{"check R1 R9 R10"}}
  C1 --> S2["<b>● W2: Complexity, exceptions, size, TypeScript</b><br/><i>review_gate_lib/complexity.py, exceptions.py, size.py, typescript.py, pyast.py (new)</i>"]
  S2 --> C2{{"check R2 R3 R4 R8"}}
  C2 --> S3["<b>● W3: Duplicates</b><br/><i>review_gate_lib/duplicates.py (new)</i>"]
  S3 --> C3{{"check R5"}}
  C3 --> S4["<b>● W4: Domain-leak contracts, dev extras</b><br/><i>review_gate_lib/leaks.py (new); pyproject.toml, setup.cfg</i>"]
  S4 --> C4{{"check R6 R11"}}
  C4 --> S5["<b>● W5: Boundary telemetry</b><br/><i>review_gate_lib/telemetry.py (new)</i>"]
  S5 --> C5{{"check R7"}}
  C5 --> S6["<b>◐ W6: Checklist 9, baseline, own review</b><br/><i>CODE_REVIEW_CHECKLIST.md, .claude/commands/code-review.md</i>"]
  S6 --> C6{{"check R12 R13 R14"}}
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S1,S2,S3,S4,S5 done
  class S6 todo
  class C1,C2,C3,C4,C5,C6 check
```

## 4. Class diagram

Every check has the same shape, `calc(CheckInputs) -> CheckResult` (findings plus per-module numbers), so a new rule is a new class in the list,
not an edit to the gate.

```mermaid
classDiagram
  direction TB
  class ReviewGate {
    ✚ checks: List~Check~
    ✚ calc(inputs) GateResult
  }
  class GateInputs {
    ✚ repo: Path
    ✚ base: str
    ✚ head: str
    ✚ include_tests: bool
    ✚ allow_npx_download: bool
  }
  class GateResult {
    ✚ modules: List~ModuleFile~
    ✚ findings: List~Finding~
    ✚ metrics: Dict
    ✚ markdown: str
    ✚ exit_code: int
  }
  class ChangedFiles {
    ✚ calc(inputs) List~ModuleFile~
  }
  class ModuleFile {
    ✚ path: str
    ✚ lang: str
    ✚ text: str
    ✚ base_text: str
  }
  class Finding {
    ✚ path: str
    ✚ check: str
    ✚ severity: str
    ✚ line: int
    ✚ message: str
  }
  class Check {
    <<interface>>
    ✚ calc(inputs) CheckResult
  }
  class CheckResult {
    ✚ findings: List~Finding~
    ✚ metrics: Dict
    ✚ metric(path, column, value)
  }
  class ComplexityCheck
  class ExceptionCheck
  class SizeCheck
  class TypeScriptCheck
  class DuplicateCheck
  class LeakCheck
  class TelemetryCheck
  class ScorecardWriter {
    ✚ calc(inputs) str
  }
  ReviewGate --> ChangedFiles
  ReviewGate --> Check
  ReviewGate --> ScorecardWriter
  ReviewGate ..> GateInputs
  ReviewGate ..> GateResult
  Check ..> CheckResult
  CheckResult ..> Finding
  ChangedFiles ..> ModuleFile
  Check <|.. ComplexityCheck
  Check <|.. ExceptionCheck
  Check <|.. SizeCheck
  Check <|.. TypeScriptCheck
  Check <|.. DuplicateCheck
  Check <|.. LeakCheck
  Check <|.. TelemetryCheck
  style ReviewGate fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style GateInputs fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style GateResult fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ChangedFiles fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ModuleFile fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style Finding fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style CheckResult fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style Check fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ComplexityCheck fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ExceptionCheck fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SizeCheck fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style TypeScriptCheck fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style DuplicateCheck fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style LeakCheck fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style TelemetryCheck fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ScorecardWriter fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `scripts/review_gate.py` | ReviewGate, GateResult | Run every check over the changed files, write the scorecard, set the exit code; CLI | `calc`, `main` | `checks`, `changed` | ● done |
| `scripts/review_gate_lib/__init__.py` | — | Empty package marker | — | — | ● done |
| `scripts/review_gate_lib/model.py` | ModuleFile, Finding, GateInputs, CheckInputs, CheckResult, Check | The shared types and severities | `metric` | `FAIL`, `WARN`, `INFO` | ● done |
| `scripts/review_gate_lib/pyast.py` | — | What counts as a log call (shared by the except and telemetry checks) | `log_level`, `is_log_statement` | `LOG_LEVELS`, `ERROR_LEVELS` | ● done |
| `scripts/review_gate_lib/changed_files.py` | ChangedFiles | Changed `.py` / `.ts` files since the merge base, with their base text | `calc` | exclusion prefixes | ● done |
| `scripts/review_gate_lib/complexity.py` | ComplexityCheck | radon complexity, nesting depth, parameter count per function | `calc` | limits | ● done |
| `scripts/review_gate_lib/exceptions.py` | ExceptionCheck | Bare, swallowed and log-only excepts; try count | `calc` | limits | ● done |
| `scripts/review_gate_lib/size.py` | SizeCheck | Source lines per module; step-file limit; `Size note:` | `calc` | limits | ● done |
| `scripts/review_gate_lib/typescript.py` | TypeScriptCheck | TS nesting, try/catch and empty catch | `calc` | limits | ● done |
| `scripts/review_gate_lib/duplicates.py` | DuplicateCheck | jscpd when a local binary exists, else exact-line windows | `calc` | `min_lines` | ● done |
| `scripts/review_gate_lib/leaks.py` | LeakCheck | Run import-linter, map broken imports to files | `calc` | `config` | ● done |
| `scripts/review_gate_lib/telemetry.py` | TelemetryCheck | Find boundaries, check start/end/error/id logs, new vs existing | `calc` | boundary rules | ● done |
| `scripts/review_gate_lib/scorecard.py` | ScorecardWriter | ASCII Markdown: module table, findings, empty SOLID table | `calc` | — | ● done |
| `specs/126-review-gate-v2/baseline_scorecard.md` | — | The gate's output over spec-120 (R13) | — | — | ● done |
| `specs/126-review-gate-v2/scorecard.md` | — | The gate's output over this spec's own change (R14) | — | — | ● done |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `pyproject.toml` | `[tool.importlinter]` | pytest settings only | 3 forbidden-import contracts (generic packages, pipeline engine, public API) | R6 | ● done |
| `setup.cfg` | `[options.extras_require]` | no extras | `dev = radon, import-linter` | R11 | ● done |
| `docs/guides/CODE_REVIEW_CHECKLIST.md` | section 9 | 8 sections | + "9 · Gate v2 scorecard" (thresholds, SOLID rule) | R12 | ● done |
| `.claude/commands/code-review.md` | procedure | walks sections 1-8 | runs the gate and pastes the scorecard, fills SOLID | R12 R14 | ● done |

- **Decision:** extras go in `setup.cfg`, not `pyproject.toml`: the project metadata lives in setup.cfg; a `[project]`
  table in pyproject would make setuptools ignore it.
- **Decision:** leak contracts check direct imports only (`allow_indirect_imports`), so every break names one file and line.
- **Decision:** jscpd runs only from a local binary or with `--allow-npx-download` (`npx --no-install` still asks the npm registry); the fallback matches exact lines, so it is stricter than jscpd's tokens (on spec-120 jscpd found 1 block, the fallback 0).
- **Decision:** `with` is not a nesting level (a resource scope, not a branch); a route that only returns a literal (`/health`) needs no logs.
- **Non-goals:** fixing the baseline findings; a shared logging helper for routes (follow-up); TS cyclomatic complexity.
- **Risk:** the telemetry and swallow rules are heuristics; the scorecard says so and the reviewer overrides in REVIEW.md.
