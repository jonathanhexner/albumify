# spec-125 — Tasks (Gate 1 on three trips)

**Status:** In Progress 2027-01-01

## Design Notes
- **D1** Shared code lives in `scripts/picks_review/` (run loading, label files, report text, page template); the two
  CLIs (`score_review.py`, `build_picks_review.py`) are thin. Both helpers expose `calc(inputs) -> result`.
- **D2** Photos are matched by file name (the review page's key), so any later run of the same trip can be scored.
- **D3** Default ranking = `AlbumTiers` (what the app shows); `--ranking score` gives the plain score order.
- **D4** A Best 10 / Best 30 photo without an owner label makes the gate `incomplete`, never a silent pass.

## W1 Yardstick
- [x] T1.1 `scripts/picks_review/run_source.py`: `RunSource.load` (DB), `RunSource.from_items` (R4)
- [x] T1.2 `scripts/picks_review/labels.py`: `PicksReview`, `AgentFlags` (R4, R7)
- [x] T1.3 `scripts/score_review.py`: `ReviewScorer.calc`, gate verdict, CLI (R1-R3)
- [x] T1.4 Tests `tests/scripts/test_run_source.py`, `test_labels.py`, `test_score_review.py`

**Checkpoint:** `pytest tests/scripts/test_score_review.py` green; real: DB run `52776cc5` → 10/10, 28/30, 219/299.

## W2 Labelling page
- [x] T2.1 `scripts/build_picks_review.py` + `scripts/picks_review/review.html` (R5)
- [x] T2.2 Slovakia `build_review.py` → thin call (R5)
- [x] T2.3 Tests `tests/scripts/test_build_picks_review.py` (synthetic images only) (R5, R6)

**Checkpoint:** tests green; real: rebuild Slovakia to a scratch folder, `items.json` equal to the committed one.

## W3 Agent pre-review
- [x] T3.1 `agent_flags.json` format + `scripts/picks_review/agent_review.md`; flag on each card (R7)
- [x] T3.2 `scripts/picks_review/score_report.py` disagreement table (R8)

**Checkpoint:** tests green; real: agent review of Slovakia Best 30 scored.

## W4 Baseline
- [>] T4.1 `reports/2027-01-01_gate1_baseline/` report.html + summary.md + EXPERIMENTS.md entry (R9)

## W5 Germany + Budapest
- [ ] T5.1 Build their labelling pages from the recorded runs (R10)
- [ ] T5.2 Owner labels both (R11)

## W6 Verdict
- [ ] T6.1 Score the three trips; owner judges Best 30 in the app; verdict in updates.md (R12)
- [ ] T6.2 `/code-review` → REVIEW.md
