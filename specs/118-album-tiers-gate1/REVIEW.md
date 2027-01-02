# spec-118 launch slice — Code review

**Scope:** W1 (R1 R2 R6), W4 (R9 R10), W7 (R13 R14) and the R12 checks; base `dcc76cb`, uncommitted work in
`D:/sim-bench-118` (branch `spec/118-album-tiers`). W2, W3, W5, W6 not in scope. Checklist:
`docs/guides/CODE_REVIEW_CHECKLIST.md`. Reviewed 2026-12-06.

**Verdict:** accept for the slice. 0 High findings, 1 Medium (M1, process/deploy, ticketed), 4 Low. The spec stays at
**Code Review**: the slice is not the whole spec; the owner decides.

## Part 1 · How it works

| Module | Class / function | Kind | Lines |
|---|---|---|---|
| `sim_bench/album/tiers.py` | `AlbumTiers`, `TierPick`, `TierInputs`, `TierResult` | new, pure | 105 |
| `sim_bench/album/scene_split.py` | `SceneSplit`, `SplitInputs`, `SplitResult` | new, pure | 101 |
| `sim_bench/album/near_duplicates.py` | `NearDuplicates`, `NearDupInputs`, `NearDupResult` | new, pure | 100 |
| `sim_bench/pipeline/steps/cluster_scenes.py` | `ClusterScenesStep._split_at_time_gaps` | changed step | 145 |
| `sim_bench/pipeline/steps/select_best.py` | `process` (+`_near_duplicates`), `_select_from_cluster` rank fix; `_check_near_duplicate` removed | changed step | 635 (was 653) |
| `sim_bench/album/normalizer.py` | `classify(..., near_dup_of)`, `_is_near_dup`, `normalize` | changed | 167 |
| `sim_bench/serving/run_output.py` | `build_reason_by_path` priority | changed | — |
| `sim_bench/pipeline/context.py` | `PipelineContext.near_dup_of` | new field | — |
| `sim_bench/pipeline/steps/configs/cluster_scenes.py`, `configs/pipeline.yaml` | `max_gap_hours`, `near_dup_minutes` | config | — |

```
extract_geo_metadata --timestamps--+
                                   v
extract_scene_embedding -> cluster_scenes [HDBSCAN -> SceneSplit] -> scene_cluster_labels
                                   |                                        |
                                   +----------> select_best [picks -> NearDuplicates] -> near_dup_of
                                                                                          |
normalize(): classify(selected, labels, set_aside, near_dup_of) -> album.json -> ResultsLoader -> photos rows
                                                                  (SQLite or Neon)  -> GET /jobs/{id}/album
AlbumTiers: pure, not yet called (W2 results API, spec-120 PublicAlbumRepo)
```

Dependency direction: `pipeline/steps` -> `album/{scene_split,near_duplicates}` -> `pipeline/clustering_labels`
(a leaf module). `album/` imports nothing from steps; no cycle (fresh-import check of `cluster_scenes`,
`select_best`, `all_steps`, `api.main`).

## Part 2 · Findings

### §1 Structure — pass-with-followup
- New modules 100-105 lines, one responsibility each, `calc(Inputs) -> Result` (spec-053).
- **L1** `select_best.py` is 635 lines with no size justification and steps should be ≤80 lines (CLAUDE.md). Pre-existing;
  this slice removed 39 dead lines and added a 10-line delegating method. Ticket: TODO spec-118 F1.
- `cluster_scenes.py` 145 lines (was 116), over the 80-line step rule before this slice; the added logic lives in
  `SceneSplit`. Covered by F1's pattern; no separate ticket.
- Dead code: `_check_near_duplicate` removed (never called). No unused imports added. ≤4 parameters everywhere
  (`_split_at_time_gaps` has 4).

### §2 Code quality — pass
- No try/except added. Nesting ≤3. Config defaults (`max_gap_hours` 3.0, `near_dup_minutes` 10) equal the yaml and are
  genuinely optional knobs. `max_gap_hours: null` disables the split explicitly.
- One deliberate rule worth knowing: an undated pair is judged on similarity alone (`_close_in_time` returns True);
  commented in code and recorded in updates.md as an owner-overridable decision.

### §3 Naming and package structure — pass
- `album/` already holds album-shaping logic (normalizer, schema); the three new modules fit. `__all__` declared in each.

### §4 Layering and coupling — pass
- Single writer: `near_dup_of` written only by `select_best`; scene labels only by `cluster_scenes`.
- No duplicated logic: cosine similarity exists as `SelectBestStep._get_embedding_similarity` (instance method on the
  context); `near_duplicates._cosine` is the framework-free equivalent the helper needs. Acceptable; F1 would let the
  step reuse the helper's.

### §5 Testability — pass
| Kind | Count | Files |
|---|---|---|
| Unit (pure helpers) | 6 + 6 + 9 = 21 | `tests/album/test_tiers.py`, `test_scene_split.py` (6 of 7), `test_near_duplicates.py` (9 of 10) |
| Unit (step, production yaml config) | 3 | `test_scene_split.py::ut_ClusterScenesStepSplits`, `test_near_duplicates.py::ut_SelectBestWritesNearDupOf`, `tests/pipeline/test_select_best_reasons.py` |
| Unit (reasons, normalizer) | 3 + 4 new, 4 updated, 1 replaced | `tests/serving/test_run_output.py::ut_ReasonByPath`, `tests/album/test_normalizer.py` |
| Contract round trip | existing, fakes updated | `tests/serving/test_curate_job.py`, `tests/control/test_compare.py` (album.json -> rows -> compare text "near-duplicate of a") |
| Real data E2E | 4 runs + app open | Slovakia26 + Budapest through the local run path on Neon + R2 (with and without the split), Playwright open of both runs, Budapest gate 11/11 |

- Mocks: none new. Siamese is disabled in the three step tests because it reads real image files (commented).
- Failure-mode walk-through: SIGHTING-162 recurrence (scene-wide near_dup) fails `test_near_dup_only_from_similarity`
  and `test_beat_lists_only_the_photos_that_pick_beat`; cross-day near-dup fails
  `test_similar_but_another_day_is_not_a_near_dup`; SIGHTING-161 fails `test_gap_split` and the step test;
  SIGHTING-150 fails `test_rank_follows_score` (verified failing before the fix); SIGHTING-149 fails
  `test_a_rejection_reason_wins_over_detection` (verified failing before the fix).
- Full suite: 1973 passed, 1 failed: `tests/public_api/test_limits.py::ut_SpendCap::test_spend_cap_and_alert`,
  failing identically on the clean base commit (temp worktree at `dcc76cb`); root cause found and filed as
  SIGHTING-163 (an alembic test disables loggers). Not a regression from this slice.

### §6 Boundary contracts — pass-with-followup
- `ClusterScenesConfig` keeps `extra="forbid"`; `max_gap_hours: Optional[float]`, `gt=0`, described.
- Config knob -> producer: `max_gap_hours` needs `extract_geo_metadata` timestamps upstream (in `default_pipeline`
  before `cluster_scenes`). Without them the split cannot act; the step now logs a WARNING with the count, so it does
  not fail silently.
- `near_dup_of` contract row added to spec-034 (architecture test enforces it).
- **M1 (Medium, process)** a new key in an `extra="forbid"` model is rejected by older code. Seen for real: this
  worktree's API startup re-synced the shared `default` profile (SQLite and Neon) with the new keys; an older API or
  deployed Modal worker would refuse such run specs. Keys removed from both DBs within ~10 min; runs used step
  defaults. Ticket: TODO spec-118 F2 (deploy order + profile hygiene); learning recorded.

### §7 Documentation deliverables — pass
- spec.md (PRD tables, statuses ● ◐ ○, class diagram, file tables; `prd_lint` 0 errors), tasks.md, updates.md
  (verification table, decisions), this REVIEW.md.
- `docs/architecture/classes.html` (three helper rows, `PipelineContext.near_dup_of`, album contract note) and
  `data_flow.html` (SceneSplit, NearDuplicates) updated. No DB column changed (`photos.beaten_by` already a list), so
  `db_schemas.html` unchanged. No new architecture doc, so `index.html` unchanged.
- CHANGES_LOG (2 entries), LEARNINGS (2026-12-06), SIGHTINGS 149/150/161/162 resolved, 163 filed, ROADMAP row.

### §8 Risk register — pass-with-followup
- Deferred work ticketed: F1 (select_best size), F2 (deploy order), F3 (near-dup across who's-in-it groups, owner
  decision), F4 (wire `AlbumTiers`: W2 + spec-120 `PublicAlbumRepo`).
- Backwards compatibility: stored album.json / `photos` rows of old runs are read unchanged (old near_dup labels
  stay until re-run); `classify` without a map gives `not_selected`. `RunOutput` JSON unchanged.
- **L2** picks change: Slovakia26 327 -> 337 with the split (more, shorter scenes); the 2026-11-13 review numbers
  will not reproduce exactly on a new run (recorded in updates.md; W5 yardstick should score both).
- **L3** near-dups may cross who's-in-it groups inside one scene when ≥ 0.85 similar (F3).
- **L4** `AlbumTiers` counts each no-scene photo as its own scene; Best 30 on Slovakia26 has 9 no-scene photos.
  Owner should look at this when W3 shows Best 30.
- Hot path: `NearDuplicates` is (unpicked x picks in the same scene) cosines, run once per album; `SceneSplit` sorts
  each scene once. Both negligible next to model steps (the cached Slovakia26 run took ~5 min end to end).

## Part 3 · Verdict

| Section | Verdict |
|---|---|
| §1 Structure | pass-with-followup (F1) |
| §2 Code quality | pass |
| §3 Naming | pass |
| §4 Layering | pass |
| §5 Testability | pass |
| §6 Boundary contracts | pass-with-followup (M1 -> F2) |
| §7 Documentation | pass |
| §8 Risk register | pass-with-followup (F3, F4, L2, L4) |

No §1-§7 `fail`. No High finding. Recommended: owner reviews the decisions table in updates.md (undated pairs,
one-photo runs to noise), then commit; spec-118 stays Code Review until W2/W3/W5/W6.
