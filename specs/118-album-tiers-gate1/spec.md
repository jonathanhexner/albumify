# spec-118 — Album tiers (Best 10 / Best 30 / All) and Gate 1 on Best 30

**Status:** Implemented 2027-01-01 (owner closed it; open rows moved: R3 R4 R7 to spec-120 R11 / W6, R5 superseded by the album pages of spec-120 and spec-122, R8 R11 to [spec-125](../125-gate1-three-trips/spec.html); see [updates](updates.html)) · was Code Review 2026-12-06 (launch slice W1, W4, W7 built and checked; [REVIEW](REVIEW.html); W2, W3, W5, W6 after launch) · In Progress 2026-12-06 (owner approved the launch slice: W1, W4, W7 + R12) · **Created:** 2026-11-13 · **Roadmap:** Stage A/C, Gate 1 · **Resolves:** SIGHTING-149, SIGHTING-150, SIGHTING-161, SIGHTING-162 · **Evidence:** [2026-11-13 picks review](../../reports/2026-11-13_slovakia26_picks_review/report.html) · **2026-12-04:** plan splits it: launch slice (Best 30 + correct reasons) before launch, Gate 1 + quality backlog after ([updates](updates.html)) · **2026-12-06:** SIGHTING-161/162 (scenes by time, true near-duplicates) added to the launch slice (owner)

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

Show an album as Best 10, Best 30 or all picks, ranked by score and spread over scenes, and judge Gate 1 on Best 30.
The owner's review of Slovakia26 kept 100% of the top 20 picks and 93% of the top 30, but only 73% of all 302: the tail is weak, the top is not.
Keep that review as a yardstick, so every later quality fix (parked below) is scored without another manual pass.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | Picks are ranked across all scenes by `composite_score`, highest first; ties go to the earlier photo | `tests/album/test_tiers.py::test_ranks_by_score_across_scenes` |
| R2 | ● | Best N takes at most 2 picks per scene while other scenes still have picks, then fills by score, so N is always reached when there are N picks | `tests/album/test_tiers.py::test_best_n_spreads_over_scenes`; real: Slovakia26 Best 30 spans at least 15 scenes |
| R3 | ○ | `GET /api/v1/results/{job_id}/images?selected_only=true&top=N` returns N picks in rank order; without `top` the response is unchanged | `tests/api/test_results_tiers.py::test_top_returns_ranked_picks`, `::test_without_top_nothing_changes` |
| R4 | ○ | `top` outside 1-1000 is a 422; the route serves only that job's own result, as today (no new data exposed) | `tests/api/test_results_tiers.py::test_top_out_of_range_is_422` |
| R5 | ○ | Results page view selector: Best 10 · Best 30 (default) · All picks · All processed · By cluster; each card shows its rank | Playwright `tests/test_results_tiers_e2e.py::test_best_30_is_default_and_ranked` on the real app |
| R6 | ◐ | An album with fewer picks than N shows them all, labelled "all 7 picks" | `tests/album/test_tiers.py::test_fewer_picks_than_n`; Playwright same file |
| R7 | ○ | Runs made before this spec rank without a re-run (from stored `composite_score` + `scene_clusters`) | `tests/api/test_results_tiers.py::test_old_run_ranks`; real: run `52776cc5` opens as Best 30 |
| R8 | ○ | Review yardstick: `scripts/score_review.py` scores any run against `picks_review.json` (keep rate at Best 10 / 30 / all, photos you wanted that it now picks) | `tests/scripts/test_score_review.py`; real: on `52776cc5` it reproduces 10/10, 28/30, 219/299 |
| R9 | ● | SIGHTING-149: a photo removed by a filter shows that filter's reason, not "Person detected" | `tests/serving/test_run_output.py::test_a_rejection_reason_wins_over_detection` |
| R10 | ● | SIGHTING-150: `select_best` reasons ("Best in cluster", "Rank N") follow score order | `tests/pipeline/test_select_best_reasons.py::test_rank_follows_score` |
| R13 | ● | SIGHTING-161: no scene spans a long gap: after clustering, a scene is split wherever consecutive photos are more than `max_gap_hours` apart (default 3, `cluster_scenes` config); photos without a date stay where HDBSCAN put them | `tests/album/test_scene_split.py`; real: Slovakia26 re-run has 0 scenes spanning days (was 20 of 95); Budapest gate 11/11 |
| R14 | ● | SIGHTING-162: a photo is `near_dup` only if it is at least `dissimilarity_threshold` (0.85) similar to a pick of its scene and within `near_dup_minutes` (default 10) of it; `beaten_by` is that one pick; other unpicked scene members are `not_selected` | `tests/album/test_near_duplicates.py`, `tests/album/test_normalizer.py::test_near_dup_only_from_similarity`; real: Slovakia26 has 0 near-duplicates on another day than their winner (was 23) and every `beaten_by` has 1 entry |
| R11 | ○ | **Gate 1:** the owner judges Best 30 of Slovakia26 (run made on Neon + R2, spec-117 T8.1) and of Budapest in the app; passes at Best 30 ≥ 90% kept and Best 10 all kept; verdict and keep rate go in updates.md | real: owner verdict recorded; `score_review.py` numbers for Slovakia26 |
| R12 | ◐ | Nothing else breaks | full suite `pytest tests` green; Budapest gate `tests/face_clustering/e2e_budapest/` 11/11; real: Slovakia26 + Budapest open in the app |

**Definition of done:** every row ● with evidence in [updates.md](updates.html); `/code-review` → REVIEW.md with no high findings; `scripts/prd_lint.py` passes.

## 3. Plan

```mermaid
flowchart TD
  S1["<b>● W1 Rank + tiers</b><br/><i>album/tiers.py (new)</i>"] --> C1{{"check R1 R2 R6"}}
  C1 --> S2["<b>○ W2 API top=N</b><br/><i>result_service.py, routers/results.py</i>"] --> C2{{"check R3 R4 R7"}}
  C2 --> S3["<b>○ W3 Results page tiers</b><br/><i>pages/results.py, api_client.py</i>"] --> C3{{"check R5"}}
  C3 --> S4["<b>● W4 Honest reasons</b><br/><i>run_output.py, select_best.py</i>"] --> C4{{"check R9 R10"}}
  C4 --> S7["<b>● W7 Scenes by time + true near-duplicates</b><br/><i>album/scene_split.py, album/near_duplicates.py (new); cluster_scenes.py, select_best.py, album/normalizer.py</i>"] --> C7{{"check R13 R14"}}
  C7 --> S5["<b>○ W5 Review yardstick</b><br/><i>scripts/score_review.py (new)</i>"] --> C5{{"check R8"}}
  C5 --> S6["<b>○ W6 Gate 1</b><br/><i>owner judges Best 30, Slovakia26 + Budapest</i>"] --> C6{{"check R11 R12"}}
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S1,S4,S7 done
  class S2,S3,S5,S6 todo
  class C1,C2,C3,C4,C7,C5,C6 check
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class ResultsPage {
    <<page>>
    ✎ _render_image_views(job_id)
  }
  class ResultsRouter {
    <<API>>
    ✎ GET /results/job_id/images (+top)
  }
  class ApiClient {
    ✎ get_images(job_id, cluster_id, person_id, selected_only)
    get_selected_images(job_id)
  }
  class ResultService {
    ✎ get_images(job_id, cluster_id, person_id, selected_only)
    _build_image_dict(path, metrics, is_selected)
  }
  class AlbumTiers {
    ✚ max_per_scene: int
    ✚ calc(TierInputs) TierResult
    ✚ rank(picks) List
  }
  class ReviewScorer {
    ✚ calc(ReviewInputs) ReviewScore
    ✚ keep_rate(ranked, n) float
  }
  class RunOutput {
    from_context(context, result) RunOutput
  }
  class SelectBestStep {
    ✎ _select_from_cluster(context, image_paths, max_per_cluster, siamese_model)
    ✎ process(context, config)
    ✚ _near_duplicates(context, selected) dict
  }
  class ClusterScenesStep {
    ✎ process(context, config)
    ✚ _split_at_time_gaps(context, image_paths, labels, config) list
  }
  class SceneSplit {
    ✚ max_gap_hours: float
    ✚ calc(SplitInputs) SplitResult
  }
  class NearDuplicates {
    ✚ threshold: float
    ✚ max_minutes: float
    ✚ calc(NearDupInputs) NearDupResult
  }

  ResultsPage --> ApiClient
  ApiClient --> ResultsRouter
  ResultsRouter --> ResultService
  ResultService --> AlbumTiers
  ReviewScorer --> AlbumTiers
  RunOutput ..> SelectBestStep : reasons
  ClusterScenesStep --> SceneSplit
  SelectBestStep --> NearDuplicates
  style AlbumTiers fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ReviewScorer fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SceneSplit fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style NearDuplicates fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ClusterScenesStep fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style ResultsPage fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style ResultsRouter fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style ApiClient fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style ResultService fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style SelectBestStep fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style RunOutput fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
```

## 5. New files

All <span class="tag new">NEW</span>. Test files are listed per task in [tasks.md](tasks.html).

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `sim_bench/album/tiers.py` | `AlbumTiers`, `TierInputs`, `TierResult` | Rank picks by score across scenes; cut Best N with a per-scene cap | `calc(inputs)`, `rank(picks)` | `max_per_scene=2`; inputs: picks (`TierPick`: id, score, scene, taken_at), `top`; result: `ranked`, `best`, `n_scenes`, `short` | ● |
| `sim_bench/album/scene_split.py` | `SceneSplit`, `SplitInputs`, `SplitResult` | Split each scene where consecutive photos are more than `max_gap_hours` apart; new scene ids follow the canonical numbering | `calc(inputs)` | `max_gap_hours=3`, `min_scene_size=2` (a run of one photo becomes noise -1); inputs: labels, taken_at per photo; result: new labels, `n_splits`, `n_to_noise` | ● |
| `sim_bench/album/near_duplicates.py` | `NearDuplicates`, `NearDupInputs`, `NearDupResult` | For each unpicked photo, find the pick of its scene it duplicates (embedding similarity ≥ threshold and within the time window) | `calc(inputs)` | `threshold=0.85`, `max_minutes=10` (undated pair: similarity alone); inputs: scene labels, picks, embeddings, taken_at; result: `near_dup_of` {photo: pick}, `similarity` | ● |
| `scripts/score_review.py` | `ReviewScorer`, `ReviewInputs`, `ReviewScore` | Score a run against the owner's `picks_review.json` (matched by file name) | `calc(inputs)`, `keep_rate(ranked, n)` | result: keep rate at 10 / 30 / all, wanted photos now picked, unjudged picks | ○ |

## 6. Modified files

All <span class="tag chg">CHANGED</span>.

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `sim_bench/api/services/result_service.py` | `ResultService.get_images` | Picks in stored, cluster-by-cluster order | Optional `top`: ranked by `AlbumTiers`, first N | R3 R7 | ○ |
| `sim_bench/api/routers/results.py` | `get_result_images` | `cluster_id`, `person_id`, `selected_only` | + `top` (1-1000) | R3 R4 | ○ |
| `app/streamlit/api_client.py` | `ApiClient.get_images` | No `top` | Passes `top` | R5 | ○ |
| `app/streamlit/pages/results.py` | `_render_image_views` | Selected Only · All Processed · By Cluster | Best 10 · Best 30 (default) · All picks · All processed · By cluster; rank on each card | R5 R6 | ○ |
| `sim_bench/serving/run_output.py` | `build_reason_by_path` | First decision per photo wins (detection), unless `select_best` | A `rejected` decision wins over detection notes; `select_best` still last | R9 | ● |
| `sim_bench/pipeline/steps/cluster_scenes.py` | `ClusterScenesStep.process` | HDBSCAN labels on image embeddings only | Labels then go through `SceneSplit.calc` (capture times from `geo_metadata`; warns when none) | R13 | ● |
| `sim_bench/pipeline/steps/select_best.py` | `SelectBestStep.process` | `_check_near_duplicate` exists but is never called | Calls `NearDuplicates.calc` after selection; writes `context.near_dup_of`, which reaches album.json and the `photos` rows (not `RunOutput`: nothing there reads it) | R14 | ● |
| `sim_bench/album/normalizer.py` | `classify` | Any unpicked photo in a scene with a pick is `near_dup`, `beaten_by` = all that scene's picks | `near_dup` only for photos in `near_dup_of`, `beaten_by` = that pick; the rest `not_selected`; a pick's `beat` = the photos it beat | R14 | ● |
| `configs/pipeline.yaml` | `cluster_scenes`, `select_best` | — | + `cluster_scenes.max_gap_hours: 3`, `select_best.near_dup_minutes: 10` | R13 R14 | ● |
| `sim_bench/pipeline/steps/select_best.py` | `SelectBestStep._select_from_cluster` | Rank counted over the unsorted list | Rank counted over the score-sorted list | R10 | ● |
| `sim_bench/pipeline/context.py` | `PipelineContext` | — | + `near_dup_of: dict[str, str]` (spec-034 contract row added) | R14 | ● |
| `sim_bench/pipeline/steps/configs/cluster_scenes.py` | `ClusterScenesConfig` | `method`, `min_cluster_size`, `min_samples` | + `max_gap_hours` (null = no split) | R13 | ● |

## Evidence: 2026-11-13 Slovakia26 picks review (run `52776cc5`, K=51)

Owner reviewed 101 of 106 pages in `reports/2026-11-13_slovakia26_picks_review/review.html`; answers in `picks_review.json`.

| Picks ranked by score | Kept | | Drop reasons (80) | Count |
|---|---|---|---|---|
| Best 10 | 10/10 (100%) | | near-duplicate of another pick | 47 |
| Best 20 | 20/20 (100%) | | other / no reason | 18 |
| Best 30 | 28/30 (93%) | | dull / no value | 6 |
| Best 50 | 45/50 (90%) | | eyes closed / not looking | 5 |
| Best 100 | 82/100 (82%) | | framing 4 · stranger 4 · blurry 2 | 10 |
| All | 219/299 (73%) | | | |

- **Wanted but not picked: 29.** 20 of 20 on the one "removed before scenes" page reviewed (sharpness filter, 0.02-0.20; 69 removed photos not yet seen), 9 inside scenes.
- **People:** persons 0-3 right; 4 is a split of 2; 5-7 are strangers (8 found, about 4 real).
- **Scenes** are visual only (DINOv2 + HDBSCAN, no time or place): scene 5 mixes Aug 18 and Aug 29.
- Labels "Best in cluster" / "Rank N" in this run are not score order (SIGHTING-150), so drop reasons are not broken down by them.

## Quality backlog (parked; measured with `score_review.py` when taken up)

| Idea | Evidence | Owner note |
|---|---|---|
| Score that trades quality against similarity to the other picks, instead of a flat 2 per people group | 47 of 80 drops are near-duplicates; `max_images_per_cluster: 2` | "logic we explicitly defined; we have control over it" |
| Filter out uninteresting photos | dull 6 drops; dryer photo (lone page 3) | "need to find a way to remove non-interesting photos" |
| Stronger penalty for bad faces | eyes / not looking 5; kid pulling a face (scene 39) | "penalize more strongly for bad faces" |
| Sharpness filter off or much lower | 20/20 here and 59/60 on 2026-11-06 were wrong removals | Parked (owner 2026-11-13) |
| Finger in frame | scene 82 note; `score_occlusion` exists (spec-097) | "was it detected?" |
| People: 3 strangers + 1 split | People tab verdicts | — |

## Open decisions / risks / non-goals
- Decided 2026-11-13: Gate 1 bar = Best 30 at least 90% kept and Best 10 all kept (ROADMAP decision 1).
- Decided 2026-11-13: sharpness filter parked with the rest of the backlog.
- Risk: the per-scene cap of 2 is a guess; R2's real check shows whether Best 30 looks varied.
- Decided 2026-12-06 (owner): SIGHTING-161 and SIGHTING-162 are in the launch slice (R13, R14); "scenes by time and place" left the backlog.
- Risk: splitting scenes changes which photos compete, so picks and the Budapest gate numbers may move; R12 re-runs the gate and the change is recorded, not hidden. Place (GPS) is not used yet; spec-103's time term stays an alternative if the 3-hour split is too blunt.
- Non-goals: the Jobs page picks view and `album.json` export stay chronological; no scoring changes besides R10's labels (R13/R14 change scene labels and near-duplicate labels, not scores).
