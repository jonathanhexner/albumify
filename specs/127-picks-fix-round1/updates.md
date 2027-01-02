# spec-127 updates (newest first)

## 2027-01-02 — built, measured offline and on L4; B and C ship, A ships off

**Verdict by the "rises, drops on none" rule (owner decision 33), Slovakia owner labels:**

| Slovakia | Picks | Best 10 | Best 30 | All picks | Missed | Verdict |
|---|---|---|---|---|---|---|
| Before (a212e2bb, cloud) | 373 | 10/10 | 24/26 | 214/288 (74.3%) | 34 | |
| A1 eyes: detail copy, unknown, closed < 0.15 (offline) | 381 | 9/10 | 25/26 | 210/283 (74.2%) | 38 | fails (Best 10, all) |
| A2 smile penalty off (offline) | 378 | 8/9 | 22/24 | 215/290 (74.1%) | 33 | fails |
| B sharpest region, floor 0.1, relative cut (offline) | 389 | 10/10 | 24/26 | 220/294 (74.8%) | 28 | **passes** |
| C dedup, plain composite chooser (offline) | 298 | 9/10 | 25/26 | 184/234 (78.6%) | 64 | fails (Best 10) |
| C dedup, MomentChooser (offline) | 297 | 8/9 | 23/25 | 186/237 (78.5%) | 62 | fails (Best 10) |
| C dedup, MomentChooser, confident only (offline) | 351 | 10/10 | 24/26 | 208/271 (76.8%) | 40 | **passes** |
| B + C confident only (offline) | 367 | 10/10 | 24/26 | 214/277 (77.3%) | 34 | passes |
| **B + C confident only, L4 re-run e817c3b5** | 362 | 10/10 | 24/26 | 213/274 (77.7%) | 35 | **passes** |

Nine eyes calibrations were replayed (minimum face 30/40/50 px, threshold 0.10/0.15/0.5, majority of faces, lighter
weight, penalty off); none raised all picks without dropping Best 10 or Best 30. Turning today's eyes penalty off
also loses (210/285): today's 768 px rule helps. So production keeps today's eyes rule (faces >= 50 px, closed below
0.5, smile -0.05) and `serving.yaml detail_copies: false`; the new code (detail crops, `None` for unread faces) is
in place for the next calibration on three trips.

**Chooser, 42 owner split pairs** (run a212e2bb, pairs of picks >= 0.85 similar and <= 10 min apart where the owner
kept one): `MomentChooser` (person penalty, then IQA) 29/42, plain composite 25/42; it is confident on 17 pairs and
right on 15 (the composite picks the same 15). Candidate rules tried on the same pairs: IQA 25, AVA 17, region
sharpness 21 (20 ties), eyes 16, earlier frame 22; no held-out set, so the 29 is not proven. Shipping "confident
only" means the 23 twins removed on Slovakia are all clear-penalty or >= 0.1 composite cases.

**Cloud runs (branch worker deployed 2027-01-02 ~05:45 JST, `albumify-curator` + `albumify-curator-cpu`; every
production run uses this branch until merge):**

| Trip | Before | After | Picks | Removed by the blur cut | Soft kept | Twins removed | Score (labels) |
|---|---|---|---|---|---|---|---|
| Slovakia | a212e2bb | e817c3b5 (A10G, 615 s wall) | 373 -> 362 | 36 -> 2 | 10 | 23 (owner: 11 drop removed / kept frame kept; 2 wrong way; 3 both kept; 7 unlabelled) | owner: 10/10, 24/26, 214/288 -> 213/274 |
| Germany | bd5c255c | 15197493 (L4, 440 s) | 437 -> 457 | 71 -> 3 | 2 | 20 (agent: 4 right, 4 wrong way, 7 both kept) | agent proxy: Best 10 7/9 -> 8/9, Best 30 22/29 -> 20/27 (same 7 drops, 2 more unjudged), all 297/371 -> 285/352 (80.1 -> 81.0%) |
| Budapest | 290c899d | 52582db6 (L4, 82 s) | 48 -> 57 | 26 -> 0 | 0 | 0 | agent proxy: Best 10 8/10 -> 8/10, Best 30 22/29 -> 22/28, all 33/46 -> 35/46 |

Cost: estimates $0.30 + $0.32 + $0.12 (cap check); day total well under the $5 cap (~$0.5 before this lane).

| Claim | Evidence |
|---|---|
| The replay is faithful | `-m scripts.picks_replay` baseline = 373 picks, 10/10, 24/26, 214/288 (the stored run exactly); `tests/scripts/test_picks_replay.py` |
| B and C ran in the worker | e817c3b5 step decisions: 10 "Soft (...)" filter passes, 2 removals (was 36), 23 "Same moment as another pick"; Neon cache rows `rule_based_v4` 659, `insightface_v2` 1194 |
| Tests | new: 7 detail copy, 5 eye scorer, 4 person penalty, 2 run output, 5 region sharpness, 4 soft filter, 12 moment dedup/chooser/soft frames, 1 normalizer, 1 replay; `tests/pipeline tests/api tests/scripts tests/album tests/quality_assessment` 592 passed; `tests/architecture` 140 passed (spec-034 rows added for the 3 new context fields); `tests/serving` see REVIEW.md |
| Budapest gate | `pytest -m budapest tests/face_clustering/e2e_budapest/` 11 passed (9 min 38 s, this PC) |
| Review gate v2 | `-m scripts.review_gate --base origin/main`: 31 modules, 0 FAIL, 22 WARN (20 pre-existing) -> `scorecard.md` |

## 2027-01-02 — drafted, offline evidence gathered

Spec and tasks written from the Slovakia failure finder (run a212e2bb). Offline data pulled from Neon (results,
photos, faces, scene embeddings; 36 filtered photos embedded locally with DINOv2). Baseline reproduced:
`-m scripts.score_review --db neon --run a212e2bb` = Best 10 10/10, Best 30 24/26, all 214/288; 42 split pairs,
composite picks the owner's frame in 25.

| Claim | Evidence |
|---|---|
| 768 px face crops misread small faces | 1,194 Slovakia faces, open/closed agreement with the original: under 20 px 65/95 (768) vs 152/177 (1536 detail); 20-30 px 87/128 vs 119/138; 30-40 px 77/102 vs 97/107 |
| Eyes threshold 0.5 is miscalibrated | at 0.5 the 1536 reader flags 81 of 171 owner-kept photos with faces; 0.15 on faces >= 30 px flags 8 kept, 9 dropped, 2 of 5 owner "eyes closed" |
| Whole-frame sharpness is reproduced offline | recomputed on the 768 px copies: max difference 0.000 from the stored values (715 photos) |
