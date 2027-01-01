# spec-118 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap **Gate 1** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** Implemented 2027-01-01 (owner) — launch slice built, reviewed and merged; open rows moved (below)

## 2027-01-01 — Implemented (owner closed it); open rows moved

The owner closed spec-118 as Implemented on 2027-01-01, after the launch slice was merged into spec-120 (2026-12-18) and
its review found no High finding. The `D:/sim-bench-118` worktree was removed the same day (branch kept; every commit
is in spec-120 and on the remote; its run results and logs archived outside the repo).

Where each open row went:

| Row | Was | Now |
|---|---|---|
| R3, R4, R7 (Best N from the API, old runs rank without a re-run) | ○ | spec-120 R11 / W6a: `photos(best)` with `best_sizes` 5-50 calls `AlbumTiers`; the old Results route is not extended |
| R5, R6 page part (Best 10 / 30 selector on the Streamlit Results page) | ○ / ◐ | superseded: the album pages of spec-120 and spec-122 show Best N (owner D5, 2026-12-19). Assumed, owner may overrule |
| R8 (review yardstick `scripts/score_review.py`) | ○ | [spec-125](../125-gate1-three-trips/spec.html) R1 |
| R11 (Gate 1 verdict by the owner) | ○ | [spec-125](../125-gate1-three-trips/spec.html) R3 |
| R12 (nothing else breaks) | ◐ | met for the slice: REVIEW.md full suite 1973 passed, the 1 failure also fails on the clean base |

### How it was verified

| Claim | Evidence |
|---|---|
| Launch slice done (R1 R2 R9 R10 R13 R14 ●) | this file, 2026-12-06 entry; `tests/album/test_tiers.py`, `tests/pipeline/test_select_best_reasons.py`, `tests/serving/test_run_output.py` |
| No High finding | [REVIEW.md](REVIEW.html): 0 High, 1 Medium (ticketed), 4 Low |
| Merged into live work | `git rev-list spec/120-public-api-accounts..spec/118-album-tiers` is empty (2027-01-01) |
| Best N served through spec-120 | `specs/120-public-api-accounts/tasks.md` W6a `photos(best)`; spec-120 R11 |

## 2026-12-06 — Launch slice built: W1, W4, W7 done, checks run; status Code Review

Built: `AlbumTiers` (R1 R2 R6), honest reasons (R9 SIGHTING-149, R10 SIGHTING-150), `SceneSplit` in
`cluster_scenes` (R13 SIGHTING-161), `NearDuplicates` in `select_best` and a one-winner `classify` (R14
SIGHTING-162). Not committed. W2, W3, W5, W6 untouched.

```
cluster_scenes: HDBSCAN -> SceneSplit (cut at gaps > 3 h)            -> scene_cluster_labels
select_best:    picks   -> NearDuplicates (sim >= 0.85 AND <= 10 min) -> context.near_dup_of
normalize():    classify(..., near_dup_of) -> album.json -> ResultsLoader -> photos rows (SQLite or Neon)
                                                                        -> GET /jobs/{id}/album
```

**Decisions taken while building (owner may overrule):**

| Question | Decision | Why |
|---|---|---|
| A photo or its pick has no capture time | near-duplicate on similarity alone (≥ 0.85, same scene) | the 10-minute window cannot be checked; albums without EXIF would otherwise have no near-duplicates. Slovakia26 and Budapest are fully dated, so this did not fire there |
| A time run of a single photo after a split | becomes noise (-1, "in no scene", judged alone) | HDBSCAN's `min_cluster_size` is 2; a scene of one would always keep its photo even below the score threshold |
| Which part keeps the scene id | the earliest run, with the undated photos | spec R13: undated photos stay where HDBSCAN put them |
| `near_dup_of` in `RunOutput` | not added | nothing on the Results/Albums path reads it; the album contract gets it through album.json -> `ResultsLoader` -> `photos.beaten_by`/`beat`, the same on SQLite and Neon |
| Old runs | stored album.json and `photos` rows are read as they are (old labels kept until re-run); `classify` without a map gives `not_selected`, never the old scene rule | no silent fallback to the wrong rule |
| Public Best 30 | `PublicAlbumRepo.photos(tier="best30")` (`sim_bench/public_api/album_repo.py`, spec-120) should build `TierInputs` from its photo rows and call `AlbumTiers.calc`; not done here (spec-120 owns `public_api/`) | one ranking for every surface |

**Shared-database incident (fixed, ~10 min):** starting this worktree's API re-synced the shared `default` config
profile (local SQLite, then Neon) from this branch's `pipeline.yaml`, adding `cluster_scenes.max_gap_hours` and
`select_best.near_dup_minutes`. Older code (port 8000, deployed workers) has `extra="forbid"` on the
`cluster_scenes` config and would reject such a run spec. Both keys were removed again from both DBs; the runs
below used the step defaults (3 h, 10 min), which equal the yaml values. Release note: deploy workers before an API
that adds the key (REVIEW finding M1).

### How it was verified

| Claim | Evidence |
|---|---|
| R1 R2 R6 ranking and Best N | `tests/album/test_tiers.py` 6 tests (ranks across scenes, spread, fill by score, no-scene photos, fewer than N, no top) |
| R2 real: Best 30 spans ≥ 15 scenes | Slovakia26 run `0b8599f6`: Best 30 from 29 scenes (20 scenes + 9 no-scene photos), at most 2 per scene; Budapest `b487c2de`: 21 (12 + 9) |
| R9 rejection reason wins | `tests/serving/test_run_output.py::ut_ReasonByPath` 3 tests; real: photos whose reason reads "Person detected"/"No person detected": 89 in `52776cc5` -> 0 in `0b8599f6` |
| R10 rank follows score | `tests/pipeline/test_select_best_reasons.py::test_rank_follows_score` (failed before the fix: ranks [3, 2, 1]); real: "Outranked (rank 1/..." 41 -> 0 |
| R13 scenes split at gaps | `tests/album/test_scene_split.py` 7 tests (incl. the step with the production config) |
| R14 true near-duplicates | `tests/album/test_near_duplicates.py` 10 tests (incl. `select_best` writing `near_dup_of`); `tests/album/test_normalizer.py::test_near_dup_only_from_similarity` + 3 more |
| R12 full suite | closing run: 1973 passed, 1 failed (`test_spend_cap_and_alert`, SIGHTING-163, below), 71 skipped. First run: 1972 passed, 2 failed: the context contract (`near_dup_of` row added to spec-034, now green) and `tests/public_api/test_limits.py::ut_SpendCap::test_spend_cap_and_alert`, which also fails on the base commit `dcc76cb` (an alembic test silences loggers; SIGHTING-163, fix proposed) |
| R12 Budapest gate | `pytest -m budapest tests/face_clustering/e2e_budapest/`: 11 passed (412 s); Scenario A still 8 clusters. The face clustering app does not use scenes, as expected |
| R12 open in the app | Playwright: Albums -> Open on `0b8599f6` and `b487c2de` -> Results, run id shown, 0 exceptions (screenshots on disk only: `reports/2026-12-06_spec118_launch_slice/`) |

**Real re-runs** (local runner, Neon + R2, API on port 8001 from this worktree). "Same code, split off" = this code
with `cluster_scenes.max_gap_hours: null`, scored with the pre-spec-118 near-duplicate rule, to separate this
slice's effect from other changes since 2026-11-07.

| Slovakia26 (626 photos in the album) | Reference `52776cc5` (2026-11-07) | Same code, split off `06cebbb8` | After `0b8599f6` |
|---|---|---|---|
| Scenes / spanning days | 95 / **20** | 95 / 19 | 100 / **0** (longest scene 1.6 h) |
| `near_dup` | 241 | 222 (old rule) | **183** (181 with the split off) |
| Near-dups whose winner is on another day | **23** | 23 | **0** (largest gap to the winner 8.1 min) |
| `beaten_by` sizes | 1-8 (46 have 1) | 1-10 (40 have 1) | **always 1** |
| `not_selected` | 27 | — | 50 |
| Picks | 302 | 327 | 337 |
| Best 30 scenes (scenes + no-scene photos) | 27 (20 + 7) | — | 29 (20 + 9) |

| Budapest (96 photos in the album) | Same code, split off `9b202de5` | After `b487c2de` |
|---|---|---|
| Scenes / spanning days | 13 / 0 | 13 / 0 |
| `near_dup` | 46 (old rule) | **20** |
| Cross-day near-dups | 0 | 0 (largest gap 1.0 min) |
| `beaten_by` sizes | 1-5 (9 have 1) | **always 1** |
| Picks | 46 | 47 |

Picks moved: Slovakia26 302 -> 327 comes from code merged after 2026-11-07 (mostly SIGHTING-146, photos in no
scene judged alone), 327 -> 337 from the split (more, shorter scenes). The 2026-11-13 review numbers (W5 yardstick)
were made on `52776cc5` and will not reproduce exactly on a new run.

## 2026-12-06 — Launch slice approved; implementation started

Owner: "approve the spec-118 launch slice, start implementing".

| In the launch slice (now) | After launch |
|---|---|
| W1 rank + tiers (R1 R2 R6), W4 honest reasons (R9 R10), W7 scenes by time + true near-duplicates (R13 R14), R12 checks (full suite, Budapest gate, Slovakia26 + Budapest re-run) | W2 API `top=N` + W3 owner Results page (R3-R5, R7), W5 review yardstick (R8), W6 Gate 1 verdict (R11) |

Branch `spec/118-album-tiers`, worktree `D:/sim-bench-118`, from `dcc76cb` (spec-120 tip; spec-120 W5 is still uncommitted
in `D:/sim-bench-117` and this slice does not touch its files). The public API's Best 30 (`PublicAlbumRepo`, spec-120)
should switch to `AlbumTiers` once W1 lands; that wiring belongs to spec-120 (Lane A owns `public_api/`).

## 2026-12-06 — SIGHTING-161 and SIGHTING-162 join the launch slice

Owner: add the scene and near-duplicate bugs to the launch slice. Found while building the website mock on
Slovakia26 (job `52776cc5`): 20 of 95 scenes span 2-3 days; `near_dup` is assigned to every unpicked photo in a
scene that has a pick, with all its picks as `beaten_by` (23 cross-day, 73 across who's-in-it groups), and
`SelectBestStep._check_near_duplicate` is never called. New R13, R14 and work step W7 (before the review yardstick).
The "scenes by time and place" backlog row moved into R13. Estimate for the slice grows from about 2.5 to about 4.5 days.

| Claim | Evidence |
|---|---|
| 20 of 95 scenes span days | `GET /api/v1/results/52776cc5-.../subclusters` + photo dates; SIGHTING-161 |
| near_dup = same scene as a pick | `sim_bench/album/normalizer.py` lines 44-49; SIGHTING-162 |
| the similarity check is unused | `grep _check_near_duplicate sim_bench/` finds only its definition (`select_best.py:596`) |

## 2026-12-04 — Status check against the roadmap (management review)

Roadmap: [ROADMAP](../../ROADMAP.html) · review: [status 2026-12-04](../../docs/project/productization_status_2026-12-04.html) · plan: [productization plan 2026-11-22](../../docs/project/productization_plan_2026-11-22.html).

The productization plan (2026-11-22, owner accepted) splits this spec in two:

| Part | When | Plan step |
|---|---|---|
| Best 30 by default + "show more"; correct reason on every photo (SIGHTING-149/150) | before launch | "Picks slice", 2.5 days |
| Gate 1 verdict on more trips, review-scoring script, quality backlog (near-duplicates, dull photos, bad faces, time/geo scenes, sharpness filter) | after launch | 7-20 days |

Already built elsewhere: the public API serves Best 30 (`PublicAlbumRepo.photos`, tier `best30` / `all`, spec-120 W2).
Still a Draft: the owner has not approved it. Recommendation: approve the launch slice only.

## 2026-12-06 — SIGHTING-161 and SIGHTING-162 join the launch slice

Owner: add the scene and near-duplicate bugs to the launch slice. Found while building the website mock on
Slovakia26 (job `52776cc5`): 20 of 95 scenes span 2-3 days; `near_dup` is assigned to every unpicked photo in a
scene that has a pick, with all its picks as `beaten_by` (23 cross-day, 73 across who's-in-it groups), and
`SelectBestStep._check_near_duplicate` is never called. New R13, R14 and work step W7 (before the review yardstick).
The "scenes by time and place" backlog row moved into R13. Estimate for the slice grows from about 2.5 to about 4.5 days.

| Claim | Evidence |
|---|---|
| 20 of 95 scenes span days | `GET /api/v1/results/52776cc5-.../subclusters` + photo dates; SIGHTING-161 |
| near_dup = same scene as a pick | `sim_bench/album/normalizer.py` lines 44-49; SIGHTING-162 |
| the similarity check is unused | `grep _check_near_duplicate sim_bench/` finds only its definition (`select_best.py:596`) |

## 2026-12-04 — Status check against the roadmap (management review)

Roadmap: [ROADMAP](../../ROADMAP.html) · review: [status 2026-12-04](../../docs/project/productization_status_2026-12-04.html) · plan: [productization plan 2026-11-22](../../docs/project/productization_plan_2026-11-22.html).

The productization plan (2026-11-22, owner accepted) splits this spec in two:

| Part | When | Plan step |
|---|---|---|
| Best 30 by default + "show more"; correct reason on every photo (SIGHTING-149/150) | before launch | "Picks slice", 2.5 days |
| Gate 1 verdict on more trips, review-scoring script, quality backlog (near-duplicates, dull photos, bad faces, time/geo scenes, sharpness filter) | after launch | 7-20 days |

Already built elsewhere: the public API serves Best 30 (`PublicAlbumRepo.photos`, tier `best30` / `all`, spec-120 W2).
Still a Draft: the owner has not approved it. Recommendation: approve the launch slice only.

## 2026-11-13 — Decisions

Owner: "bar is fine, park the sharpness filter". Gate 1 passes at Best 30 ≥ 90% kept and Best 10 all kept; the
sharpness filter stays as is and moves to the parked backlog.

## 2026-11-13 — Drafted from the Slovakia26 picks review

The owner reviewed every pick of run `52776cc5` (K=51) and said: near-duplicates are "logic we explicitly defined ...
we have control over it"; non-interesting photos, bad faces and time/geo scenes matter but "are more optimizations, so I
want to make sure we're proceeding toward productization ... Perhaps it would make sense to show best 10 images/30
images/all?". Then: "open a PRD with all the relevant information. we can store everything there."

| Claim | Evidence |
|---|---|
| The top of the ranking is already good | `picks_review.json` ranked by `composite_score`: Best 10 10/10, Best 20 20/20, Best 30 28/30, all 219/299 |
| Near-duplicates are the main drop reason | 47 of 80 drops (41 in scenes, 7 in no scene) |
| The sharpness filter removes wanted photos | 20 of 20 on the reviewed "removed" page; `step_decisions`: `filter_quality` "Sharpness x < threshold 0.2" |
| No ranking across scenes exists today | code map: `ResultService.get_images` returns stored order; `select_best` concatenates clusters; `album.json` is chronological |
| SIGHTING-150 | `select_best.py` `_select_from_cluster` counts `rank` with `enumerate(scored_images, 1)` over the unsorted list |

Report: [reports/2026-11-13_slovakia26_picks_review/report.html](../../reports/2026-11-13_slovakia26_picks_review/report.html).
