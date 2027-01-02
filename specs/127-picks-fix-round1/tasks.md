# Tasks: Picks fix round 1 (127)

**Status:** In Progress 2027-01-02 · [spec.md](spec.html) · [updates.md](updates.html)

## Design Notes
- **D1**: One detail copy per photo, a sibling of the 768 px input (`<sha16>/<stem>.detail.jpg`, 1536 px, q85, EXIF kept as the input's), made from the same decode. No staging version bump: the 768 px bytes do not change. A run without detail copies (older inputs, plain folders) crops from the analysed image, as today.
- **D2**: "Unknown" is `None` in `face_eyes_scores`, kept in face order through the run output and DB rows (a dropped `None` would shift later faces' scores).
- **D3**: The relative blur cut needs scene embeddings, which exist only after `filter_quality`; so the filter keeps the soft band and `select_best` (which has embeddings and times) makes the relative call.
- **D4**: The moment dedup lives inside `BestPicker.calc` (like `NearDuplicates`), not a new pipeline step: no change to the 38-step plan, progress rows or run specs.
- **D5**: Removed twins go in `context.moment_twin_of`, separate from `near_dup_of`, so the same-scene rule for `near_dup_of` (SIGHTING-146/162 tests) stays as it is.

## Phase W1: Detail copy (R1)
- [ ] T1.1 `DETAIL_EDGE`, `detail_path` in `sim_bench/serving/staging.py`; `InputStore.detail_key/detail_keys`
- [ ] T1.2 `FolderStager.stage` writes it (one decode); `UploadStager._copies` too; `ModalRunner.run` uploads missing ones
- [ ] T1.3 `tests/serving/test_detail_copy.py`

**Checkpoint**: `pytest tests/serving -q` green.

## Phase W2: Eyes (R2 R3 R4)
- [ ] T2.1 `EyeScorer` in `sim_bench/portrait_analysis/eye_scorer.py`; step thinned; cache `insightface_v2`
- [ ] T2.2 `PersonPenaltyComputer._compute_eyes_penalty` skips `None`; defaults eyes 0.15, smile 0.0, min_face 30
- [ ] T2.3 `None` kept in `run_output._face_scores`, `ImageMetrics` lists `Optional[float]`
- [ ] T2.4 Tests `tests/pipeline/test_eye_scorer.py`, `test_person_penalty_unknown.py`, `tests/serving/test_run_output_none_eyes.py`

**Checkpoint**: those tests + `tests/pipeline -k "eye or penalty"` green.

## Phase W3: Sharpest region + relative cut (R5 R6)
- [ ] T3.1 `region_laplacian_var`; `sharpness_region` in `RuleBasedQuality`, `PhotoQualityScorer`; `score_iqa` `rule_based_v4`
- [ ] T3.2 `QualityFilter` floor + soft band; config field; step writes `context.soft_images`
- [ ] T3.3 `SoftFrames` in `sim_bench/album/soft_frames.py`, called by `BestPicker`
- [ ] T3.4 Tests `tests/quality_assessment/test_region_sharpness.py`, `test_quality_filter_soft.py`, `tests/album/test_soft_frames.py`

**Checkpoint**: `pytest tests/quality_assessment tests/album -q` green.

## Phase W4: Moment dedup + chooser (R7 R8)
- [ ] T4.1 `MomentChooser` (evaluated on the 42 pairs first), `MomentDedup`; `BestPicker.calc` runs it last; `moment_twin_of`
- [ ] T4.2 `classify(..., moment_twin_of)`; `normalize` passes it
- [ ] T4.3 Tests `tests/album/test_moment_dedup.py`, `test_moment_chooser.py`, `test_normalizer.py::test_moment_twin_is_near_dup`

**Checkpoint**: `pytest tests/album -q` green.

## Phase W5: Offline replay (R9)
- [ ] T5.1 `scripts/picks_replay.py`; report `reports/2027-01-02_picks_fix_round1/`

## Phase W6: Cloud (R10)
- [ ] T6.1 `modal deploy -m sim_bench.serving.modal_app` and `::cpu_app` from this branch
- [ ] T6.2 Slovakia on L4, scored; Germany, Budapest if cost allows

## Phase W7: Gates (R11)
- [ ] T7.1 `scripts.review_gate --base origin/main`; Budapest e2e; affected dirs; `/code-review` -> REVIEW.md
