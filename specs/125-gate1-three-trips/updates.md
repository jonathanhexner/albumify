# spec-125 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap **Gate 1** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** In Progress 2027-01-01

## 2027-01-01 — W1-W3 built: yardstick, labelling page for any run, agent pre-review

Owner decisions 31-33 (ROADMAP, 2027-01-01) approved building this spec: the algorithm lane starts now, launch waits
for Gate 1 on all three trips, the owner labels Germany + Budapest and agents pre-flag obvious failures. The spec now
carries those decisions (R7, R8 agent pre-review; R5, R10 labelling pages; R12 Gate 1 before launch).
Branch `lane/125-gate1-score` (worktree `D:\albumify-lanes\score`).

| Claim | Evidence |
|---|---|
| R1 reproduces Slovakia from the run itself | `python -m scripts.score_review --run 52776cc5 --review reports/2026-11-13_slovakia26_picks_review/picks_review.json` read run `52776cc5` from `~/.sim_bench/sim_bench.db`: Best 10 10/10, Best 30 28/30, all 219/299 (3 picks unjudged), 29 missed, gate pass |
| R2 both rankings agree on Slovakia | `tests/scripts/test_score_review.py::test_reproduces_slovakia[tiers]` and `[score]` |
| R3 gate verdicts | `test_score_review.py::test_gate_verdicts` (6 cases: pass, 27/30 pass, 26/30 fail, Best 10 drop, unlabelled → incomplete, fail wins over incomplete) |
| R4 run sources and errors | `tests/scripts/test_run_source.py` (5), `tests/scripts/test_labels.py` (4), `test_score_review.py::test_bad_label_file_is_named` |
| R5 builder generalises the Slovakia one | rebuilt run `52776cc5` into a scratch folder with `scripts/build_picks_review.py`: `items.json` **identical** to the committed one (659 photos, 106 groups, 9 people); `tests/scripts/test_build_picks_review.py` (9) |
| R6 photos stay out of git | `test_build_picks_review.py::test_images_are_git_ignored` (jpg, png, webp, crops); photo guard ok on every commit |
| R7 R8 agent pre-review | blind agent review (Claude, Best 30 + scene-mates, owner labels not seen): same verdict 27/30, caught both owner drops (2/2), 3 extra drops the owner kept. `reports/2027-01-01_gate1_baseline/agent_flags_slovakia_best30.json`, `slovakia26/score.md` |
| Tests | 42 in `tests/scripts` green; `tests/scripts tests/album tests/architecture` 240 passed |

Found and fixed while testing: `RunSource.from_items` kept the page's `file://` link as the photo path, so rebuilding a
page from `items.json` failed (`test_cli_rebuilds_from_items_json`, `test_from_items_turns_the_original_link_back_into_a_path`).

**Not done yet:**
- R9 baseline: `score.json` / `score.md` and the agent flags are in `reports/2027-01-01_gate1_baseline/`; `report.html`,
  `summary.md` and the `reports/EXPERIMENTS.md` entry were not written by this agent (its harness blocks report files);
  the text is in the lane's hand-off.
- R10: no Germany or Budapest run to label yet. `D:\albumify-recorded\db\albumify.db` has one Budapest run
  (`e3e0f783`), failed at `triage_content` ("checkpoint url or path is invalid"); no Germany run. When a run finishes:
  `python -m scripts.build_picks_review --db D:/albumify-recorded/db/albumify.db --run <id> --trip budapest --results-root <recorder cwd>`.

### Intended CHANGES_LOG entry (this lane does not edit CHANGES_LOG.md)

```
## 2027-01-01 [FEATURE] spec-125 W1-W3: Gate 1 yardstick, labelling page for any run, agent pre-review
Files: scripts/score_review.py, scripts/build_picks_review.py, scripts/picks_review/{run_source,labels,score_report}.py,
scripts/picks_review/{review.html,agent_review.md}, reports/2026-11-13_slovakia26_picks_review/build_review.py (thin call),
tests/scripts/test_{score_review,run_source,labels,build_picks_review}.py, reports/2027-01-01_gate1_baseline/
Change: score any run against picks_review.json (Best 10/30/all, missed, unjudged, Gate 1 verdict, agent-vs-owner table);
build a labelling folder for any run (generalised Slovakia builder, shared template, agent flags on cards).
Reason: spec-125 R1-R8 (owner decisions 31-33): Gate 1 on three trips before launch.
```

## 2027-01-01 — Drafted from spec-118's open rows

The owner closed spec-118 as Implemented on 2027-01-01. Its review yardstick (R8) and the Gate 1 verdict (R11) were not
built; they continue here. The 2027-01-01 road-ahead page already plans them (lane "algorithm benchmark").

### How it was verified

| Claim | Evidence |
|---|---|
| Carried rows match spec-118 | `specs/118-album-tiers-gate1/spec.md` R8, R11; `updates.md` 2027-01-01 entry |
