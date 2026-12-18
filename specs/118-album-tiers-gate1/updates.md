# spec-118 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap **Gate 1** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** Draft 2026-11-13 — awaiting owner approval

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
