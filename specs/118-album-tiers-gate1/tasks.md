# spec-118 — Tasks (Album tiers and Gate 1)

**Status:** Code Review 2026-12-06 — launch slice W1, W4, W7 done and checked ([updates](updates.html), [REVIEW](REVIEW.html)). W2, W3, W5, W6 after launch.
**Spec:** [spec.md](spec.html) · [updates](updates.html) · roadmap **Gate 1** · [ROADMAP.md](../../ROADMAP.html)

Design lives in the spec (§3 plan, §4 class diagram, §5-§6 file tables). This file orders the work. Builds on
spec-117 (branch `spec/117-neon-r2`); starts after the owner approves.

## W1 — Rank and tiers
- [x] T1.1 `sim_bench/album/tiers.py` `AlbumTiers.calc(TierInputs) -> TierResult`: rank by score, ties by time;
      Best N with at most `max_per_scene` per scene, then fill by score. Scene -1 photos count as their own scene each.
      Test `tests/album/test_tiers.py` (ranks across scenes, spread, fewer than N). (R1 R2 R6)

## W2 — API `top=N`
- [ ] T2.1 `ResultService.get_images(..., top)`: build `TierInputs` from stored `composite_score` and
      `scene_clusters`; return the first N in rank order. (R3 R7)
- [ ] T2.2 `routers/results.py` `get_result_images`: `top: Optional[int] = Query(None, ge=1, le=1000)`. (R4)
- [ ] T2.3 Test `tests/api/test_results_tiers.py` (ranked, unchanged without top, 422, old run). (R3 R4 R7)

## W3 — Results page
- [ ] T3.1 `ApiClient.get_images(..., top)`. (R5)
- [ ] T3.2 `pages/results.py` `_render_image_views`: Best 10 · Best 30 (default) · All picks · All processed · By
      cluster; rank badge on cards; "all 7 picks" label when short. (R5 R6)
- [ ] T3.3 Playwright `tests/test_results_tiers_e2e.py` on the real app, screenshots on disk. (R5 R6)

## W4 — Honest reasons
- [x] T4.1 `run_output.py` `build_reason_by_path`: a `rejected` decision wins over detection notes; `select_best` still
      last. Test `tests/serving/test_run_output.py::test_a_rejection_reason_wins_over_detection`. (R9)
- [x] T4.2 `select_best.py` `_select_from_cluster`: count rank over the sorted list. Test
      `tests/pipeline/test_select_best_reasons.py`. (R10)

## W7 — Scenes by time and true near-duplicates (SIGHTING-161, SIGHTING-162; launch slice, owner 2026-12-06)
- [x] T7.1 `sim_bench/album/scene_split.py` `SceneSplit.calc`: split scenes at gaps over `max_gap_hours`; undated photos
      stay; noise (-1) untouched. Test `tests/album/test_scene_split.py` (gap split, no split, undated). (R13)
- [x] T7.2 `ClusterScenesStep.process` calls it (step stays thin); `configs/pipeline.yaml` `max_gap_hours: 3`. (R13)
- [x] T7.3 `sim_bench/album/near_duplicates.py` `NearDuplicates.calc`: for each unpicked photo in a scene with picks,
      the most similar pick if similarity ≥ 0.85 and within `near_dup_minutes`. Test `tests/album/test_near_duplicates.py`. (R14)
- [x] T7.4 `SelectBestStep.process` calls it and writes `near_dup_of`; remove the unused `_check_near_duplicate`. (R14)
- [x] T7.5 `album/normalizer.py` `classify(..., near_dup_of)`: `near_dup` only from that map, one winner; others
      `not_selected`. Test `tests/album/test_normalizer.py::test_near_dup_only_from_similarity`. (R14)
- [x] T7.6 Real check: re-run Slovakia26 and Budapest; record scenes spanning days (expect 0, was 20) and cross-day
      near-duplicates (expect 0, was 23) in updates.md; close SIGHTING-161/162 with a learning. (R13 R14)

## W5 — Review yardstick
- [ ] T5.1 `scripts/score_review.py` `ReviewScorer`: read a run (DB) + `picks_review.json`; print keep rate at 10 / 30 /
      all and wanted photos now picked. Test `tests/scripts/test_score_review.py`; real: `52776cc5` gives 10/10, 28/30,
      219/299. (R8)

## W6 — Gate 1
- [ ] T6.1 Owner judges Best 30 of Slovakia26 (the spec-117 T8.1 run) and of Budapest in the app; verdict + keep rate in
      updates.md. (R11)
- [ ] T6.2 Full suite, Budapest gate, `/code-review` → REVIEW.md. (R12)
