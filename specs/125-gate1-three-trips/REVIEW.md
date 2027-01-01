# spec-125 — Code review (W1-W3)

**Date:** 2027-01-01 · **Branch:** `lane/125-gate1-score` vs `spec/120-public-api-accounts` (3 commits: bf708b0, 2ea267c,
4825c40 + this review) · **Checklist:** `docs/guides/CODE_REVIEW_CHECKLIST.md` · **Scope:** W1-W3 (R1-R8). W4 partly done,
W5-W6 not started (they need the Germany and Budapest runs and the owner's labels), so the spec stays **In Progress**.

**Verdict: ACCEPT W1-W3, 0 High, 0 Medium open.** One Medium found during the review (classes.html missing the new
classes, §7) was fixed in the same pass. 4 Low follow-ups filed in `TODO.md` (spec-125 F1-F4).

## Part 1 — How it works

```mermaid
flowchart LR
  DB[("sim_bench.db / recorded albumify.db")] --> RS["run_source.py<br/>RunSource, RunRecord, RunPhoto"]
  IT[("items.json")] --> RS
  RS --> SR["score_review.py<br/>ReviewScorer.calc"]
  LB["labels.py<br/>PicksReview, AgentFlags"] --> SR
  TI["sim_bench/album/tiers.py<br/>AlbumTiers (existing)"] --> SR
  SR --> RP["score_report.py<br/>render_markdown"] --> OUT["score.md + score.json"]
  RS --> BP["build_picks_review.py<br/>PicksReviewBuilder.calc"]
  LB --> BP
  T["picks_review/review.html, agent_review.md<br/>(templates)"] --> BP
  BP --> F["review folder: items.json/js, review.html, img/ crops/ (untracked)"]
  W["slovakia build_review.py (thin)"] --> BP
```

| Module | LOC | Responsibility |
|---|---|---|
| `scripts/picks_review/run_source.py` | 148 | one run as plain records, from the DB or `items.json`; shared `--run/--items/--db` CLI args |
| `scripts/picks_review/labels.py` | 91 | read + check owner labels and agent flags |
| `scripts/picks_review/score_report.py` | 52 | `ReviewScore` → markdown |
| `scripts/score_review.py` | 205 | score + gate verdict + agent comparison; CLI |
| `scripts/build_picks_review.py` | 174 | labelling folder for any run; CLI |
| `reports/2026-11-13_slovakia26_picks_review/build_review.py` | 19 | thin call (was 114 lines of builder) |

Layering: `scripts/score_review.py` and `scripts/build_picks_review.py` → `scripts/picks_review/*` → `sim_bench.album.tiers`.
Nothing in `sim_bench/` imports `scripts/` (grep). `score_report.py` is import-free (duck-typed) so there is no cycle.

## Part 2 — Findings per checklist section

### §1 Structure — pass
- All modules < 300 LOC; each docstring states one responsibility. Max 4 params on any function
  (`BuildInputs` / `ScoreInputs` group the rest).
- Dead code: `ruff check --select F` clean on all new files and tests.
- The Slovakia builder was moved, not copied (114 → 19 lines).

### §2 Code quality — pass
- One `try/except` (`labels._read`): a JSON parse error is re-raised as `ValueError` naming the file. No swallowing.
- Missing photos stop the build before anything is written (`FileNotFoundError`, count + first path + `--photo-root` hint).
- The one soft path, no `faces.csv` → empty People tab, is logged as a warning and covered by a test. The People tab is
  not load-bearing for labels.
- Nesting ≤ 2 levels. `gate` compares integers to `gate_rate * size` (no float subtraction edge at 27/30, tested).

### §3 Naming and package structure — pass-with-follow-up (Low)
- `scripts/picks_review/` groups the 3+ shared files (subpackage rule). Names match contents.
- L1: no `__all__` in the new modules. `scripts/` modules do not use `__all__` elsewhere (project convention for
  scripts), so no ticket.

### §4 Layering and coupling — pass
- `AlbumTiers` is reused, not re-implemented (Best N = the app's cut). Run loading is written once (`run_source`) and
  shared by both CLIs via `add_run_arguments` / `load_run`.
- Single writer: the review folder is written only by `PicksReviewBuilder`; `picks_review.json` only by the page.

### §5 Testability — pass
| Kind | Count | Files |
|---|---|---|
| Real data (committed JSON of the owner's review) | 3 | `test_score_review.py::test_reproduces_slovakia[tiers/score]`, `::test_cli_writes_score_files` |
| Synthetic unit | 25 | `test_score_review.py`, `test_run_source.py` (temp sqlite), `test_labels.py`, `test_build_picks_review.py` (PIL images in tmp) |
| Static (git-ignore) | 4 | `test_build_picks_review.py::test_images_are_git_ignored` |

32 new tests (42 in `tests/scripts` with the 10 existing ones, all green); `tests/scripts tests/album tests/architecture`: 240 passed.
Real end-to-end checks (manual, data on this PC): the run read from `~/.sim_bench/sim_bench.db` reproduces 10/10, 28/30,
219/299; the Slovakia page rebuilt from the DB gives a byte-equal `items.json` (659 photos).
No mocks. Failure-mode walk-through:

| Bug class | Test that fails if it recurs |
|---|---|
| Best N cut differently from the app | `test_tiers_ranking_caps_a_scene` |
| A Best 30 photo with no label counted as kept (silent pass) | `test_gate_verdicts[incomplete]` |
| 27/30 rejected by float rounding | `test_gate_verdicts` case 27/30 → pass |
| Rebuilding from `items.json` fails on `file://` links (found in this work) | `test_cli_rebuilds_from_items_json`, `test_from_items_turns_the_original_link_back_into_a_path` |
| Photos committed | `test_images_are_git_ignored` + photo guard hook |
| Agent table counts photos only one side judged | `test_agent_disagreements` (`only-agent.jpg` excluded) |

### §6 Boundary contracts — pass
- Boundaries: `picks_review.json` / `agent_flags.json` (checked on load: `photos` object, verdict in a fixed set, agent
  name required, unknown reasons warned); DB rows (exactly one run must match, else `LookupError`); `items.json` group
  kinds (unknown kind → `ValueError`). No Pydantic/Pandera: script-level files, checked by hand, each check tested.
- No config knob gates a downstream step (§6 last item not applicable).

### §7 Documentation — pass (after a fix in this pass)
- spec.md (PRD format, `prd_lint` 0 errors), tasks.md, updates.md with evidence, this REVIEW.md.
- **M1 (fixed):** `docs/architecture/classes.html` did not list the new classes. 4 rows were added under §4
  "Internal record types", next to `AlbumTiers`.
- db_schemas / data_flow: no DB column, pipeline step or read-side change.
- CHANGES_LOG: this lane must not edit it; the intended entry is at the end of the updates.md 2027-01-01 entry.
- LEARNINGS: no new failure class (the `file://` bug was caught by a test before use).

### §8 Risk register — pass-with-follow-up (Low)
- L2 (F1): `_tier_picks` passes no capture time, so equal scores break ties by file name, not capture time as the app does.
  No effect on Slovakia (same numbers both ways).
- L3 (F2): thumbnails are named by stem. `a.jpg` + `a.heic` in one run would share one image (the original builder did
  the same).
- L4: agent flags on cards can anchor the owner (spec risk, decided: flags never pre-fill a verdict).
- Backwards compat: the Slovakia page rebuilds identically; its committed `review.html` is the page the owner used and
  stays as it was (the shared template is a trip-neutral copy plus agent lines).
- Performance: offline scripts. Rebuild of 659 photos takes 1 min 55 s (thumbnails), as before.

## Per-module scorecard (ROADMAP decision 35)

| Module | S | O | L | I | D | Max branch complexity (radon) | Swallowed exc. | Logging at boundaries | Dup > 10 lines |
|---|---|---|---|---|---|---|---|---|---|
| `run_source.py` | 5 only loads runs | 4 new source = new classmethod | 5 n/a (no subclassing) | 5 `RunRecord` exposes `picks()`, `by_key` only | 4 `db_path` injected, SQL fixed | `load` 3 | none | DB path + counts logged on load | none |
| `labels.py` | 5 only reads label files | 4 one parser for both files | 5 n/a | 5 two small types | 5 path in, data out | `_parse_labels` 5 | none (re-raise) | file + count logged | none (shared `_parse_labels`) |
| `score_report.py` | 5 only formats | 4 sections are functions | 5 n/a | 5 one function | 5 duck-typed input | `render_markdown` 5 | none | n/a (pure) | none |
| `score_review.py` | 4 scorer + CLI in one file (CLI is 25 lines) | 4 ranking picked by name (`RANKINGS`) | 5 n/a | 4 `ReviewScore` is broad but flat | 4 `AlbumTiers` injectable | `compare_agent` 10, `gate` 9 | none | run scored + gate logged; files written logged | none |
| `build_picks_review.py` | 4 builder + CLI + thumbnail helper | 4 page size/edges in `__init__` | 5 n/a | 5 `calc` + 2 public helpers | 4 template dir fixed, roots injected | `calc` 9 | none | build summary + missing faces logged | none |
| Slovakia `build_review.py` | 5 | 5 | 5 | 5 | 5 | 1 | none | via builder | none (Slovakia `review.html` vs template: generated copy, historical) |

All functions ≤ 10 (radon; comprehension conditions count). No bare `except`, no swallowed exceptions.

## Part 3 — Verdict per area and follow-ups

| Area | Verdict |
|---|---|
| Yardstick (R1-R4) | accept |
| Labelling page (R5, R6) | accept |
| Agent pre-review (R7, R8) | accept |
| Baseline (R9) | partly: score files + agent flags committed; report.html / summary.md / EXPERIMENTS.md entry → F4 |
| Germany + Budapest pages (R10) | not started: no finished recorded run → F3 |

Follow-ups (`TODO.md`, section "spec-125 W1-W3"): F1 capture-time tie-break · F2 thumbnail stem collision · F3
Germany/Budapest pages when runs exist · F4 baseline report files. Blockers for W1-W3: none. The spec cannot become
Implemented until R10-R12 are done (owner labels + Gate 1 verdict).
