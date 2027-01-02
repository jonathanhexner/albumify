# spec-127 — Code review (2027-01-02)

**Spec:** [spec.md](spec.html) · **Scope:** `git diff origin/main...HEAD` on `lane/127-picks-fix-round1` ·
**Checklist:** `docs/guides/CODE_REVIEW_CHECKLIST.md` sections 1-9 · **Scorecard:** [scorecard.md](scorecard.md) ·
**Verdict:** **Accept, 0 High**, 3 follow-ups (TODO lines below)

## Part 1 · How it works

```
staging (FolderStager / UploadStager)  768 px input  [+ 1536 px <stem>.detail.jpg when serving.yaml detail_copies]
  |
score_iqa ----- PhotoQualityScorer -> RuleBasedQuality: + sharpness_region (region_laplacian_var, max of 4x4 tiles)
  |               split_scores -> context.sharpness_region_scores                          (cache rule_based_v4)
filter_quality - QualityFilter(min_iqa, min_sharpness 0.2, floor 0.1) on the region value
  |               < 0.1 removed; 0.1-0.2 passed as soft -> context.soft_images
insightface_score_eyes - EyeScorer: small face -> detail crop if staged; unread -> None   (cache insightface_v2)
  |
select_best --- BestPicker.calc
                  1 SoftFrames      soft photo with a sharper same-moment frame -> left out (decision "Soft ...")
                  2 groups          unchanged per-face-group / no-scene selection
                  3 MomentDedup     picks of one moment (SameMoment: cos >= 0.85, <= 10 min) keep one frame,
                                    MomentChooser (penalty, IQA), confident_only -> context.moment_twin_of
                  4 NearDuplicates  unchanged labels -> context.near_dup_of
normalizer.classify: moment_twin_of -> near_dup beaten by the kept frame (any scene); near_dup_of rules unchanged
```

Dependency direction: steps -> helpers (`album/*`, `quality_assessment/*`, `portrait_analysis/eye_scorer.py`);
`soft_frames` -> `moment_dedup` -> `moment_chooser`; `eye_scorer` -> `serving.staging.detail_copy_of` (a pure path
helper, no I/O beyond `is_file`). No helper imports a step or the context. New: 5 modules (eye_scorer 75 SLOC,
soft_frames 37, moment_dedup 64, moment_chooser 24, scripts/picks_replay 213).

## Part 2 · Findings per checklist section

### §1 Structure — pass
- `best_picker.py` 291 SLOC (388 lines) carries a `Size note:` (the whole selection order in one place; each stage's
  logic is its own module). Step files all under 80 (eyes 47, score_iqa 43, filter_quality 40, select_best 45);
  `insightface_score_eyes.py` went 246 -> 66 lines by moving the scorer to `EyeScorer`.
- Parameters: `EyeScorer.__init__` 7 and `classify` 7 (one added, keyword `moment_twin_of`) are WARNs; `EyeScorer`
  has `from_config`, which the step uses. The other 20 WARNs are pre-existing in touched serving modules.
- Dead code: none added. `PickInputs.sharpness` falls back to frame sharpness for old cache rows (used).

### §2 Code quality — pass
- No new try/except. Max nesting 3 (`quality_filter.judge`, existing). Max complexity 10.
- Silent defaults: `getattr(context, "soft_images", {})` in `select_best` tolerates a namespace context from older
  callers (tests, notebooks); a real `PipelineContext` always has the field. `split_scores` falls back to the frame
  sharpness for a v3 cache row, documented.

### §3 Naming and package structure — pass
- `album/soft_frames.py`, `moment_dedup.py`, `moment_chooser.py` sit beside `near_duplicates.py` (same concern);
  each declares `__all__`. `portrait_analysis/eye_scorer.py` beside `eye_state.py`.

### §4 Layering and coupling — pass
- Same-moment test lives once (`SameMoment`), used by `SoftFrames` and `MomentDedup`; `NearDuplicates` keeps its own
  cosine/time check (unchanged code; merging them is follow-up F2).
- Single writer: `moment_twin_of` written only by `select_best`; `soft_images` only by `filter_quality`;
  `sharpness_region_scores` only by `score_iqa`.

### §5 Testability — pass
| Kind | Count | Where |
|---|---|---|
| Unit (pure helpers, real PIL / numpy) | 33 | `tests/serving/test_detail_copy.py` 7, `tests/pipeline/test_eye_scorer.py` 5, `test_person_penalty_unknown.py` 4, `tests/serving/test_run_output_none_eyes.py` 2, `tests/quality_assessment/test_region_sharpness.py` 5, `test_quality_filter_soft.py` 4, `tests/album/test_normalizer.py::ut_MomentTwin` 1, `tests/scripts/test_picks_replay.py` 1, plus 4 step-level tests inside those files |
| Integration (real `BestPicker`, real steps) | 12 | `tests/album/test_moment_dedup.py` (SameMoment, MomentDedup, SoftFrames, BestPicker with production config) |
| Real data, offline | 1 replay, 11 variants | `-m scripts.picks_replay` on a212e2bb (baseline exact) |
| Real E2E (cloud) | 3 runs | Slovakia e817c3b5 scored on owner labels; Germany 15197493, Budapest 52582db6 on agent flags |
| E2E gate | 11 | `pytest -m budapest tests/face_clustering/e2e_budapest/` 11 passed (9 min 38 s) |

Suites: `tests/serving` 251 passed; `tests/pipeline tests/api tests/scripts tests/album tests/quality_assessment`
592 passed; `tests/architecture` 140 passed (after adding spec-034 rows for the three new context fields).
Mocks: `FakeMesh` stands in for MediaPipe in `test_eye_scorer.py` (the test is about which pixels are cropped and
the None rule, not the landmark model); `detect_eye_state` patched to a fixed EAR for the same reason.
Failure-mode walk-through:
- a blur cut calibrated on the whole frame removing a sharp subject -> `test_region_sharpness.py::test_sharp_subject_on_blurred_background`, `test_quality_filter_soft.py::test_step_uses_region_and_writes_soft`;
- an unread face posing as 0.5 / a `None` shifting later faces' scores -> `test_eye_scorer.py::test_unread_face_is_none`, `test_run_output_none_eyes.py::test_none_stays_in_face_order`;
- burst frames split over face groups all picked (the failure finder's 40) -> `test_moment_dedup.py::test_one_frame_per_moment_across_face_groups`;
- a removed twin shown as "not among the top picks" instead of its kept frame -> `test_normalizer.py::test_moment_twin_is_near_dup`;
- the 768 px input changing bytes when the detail copy is made (cache invalidation) -> `test_detail_copy.py::test_one_decode_gives_the_same_input_and_a_1536_copy`.

### §6 Boundary contracts — pass
- Config: `FilterQualityConfig` (pydantic, `extra="forbid"`) gains `min_sharpness_floor`, `sharpness_measure`;
  `InsightFaceScoreEyesConfig` gains `detail_below`; `ServingConfig.detail_copies` is in the loader's known keys.
  Tests read `configs/pipeline.yaml` and assert code defaults = production.
- API schema: `ImageMetrics.face_*_scores` now `list[Optional[float]]`; DB columns were already nullable.
- Config knob -> producer: `soft` needs `filter_quality` (same default pipeline); `sharpness_region` falls back to the
  frame value when `score_iqa` served an old row; `detail_below` does nothing without staged detail copies (documented).

### §7 Documentation — pass
- spec.md / tasks.md / updates.md / REVIEW.md / scorecard.md present and rendered; `prd_lint` 0 errors.
- `docs/architecture/classes.html` (context fields, SoftFrames/MomentDedup/MomentChooser, EyeScorer) and
  `data_flow.html` (select_best order) updated; `specs/034-pipeline-context-contract/spec.md` rows added.
- No DB column change (db_schemas.html unchanged). CHANGES_LOG / ROADMAP: text handed to the owner lane (this lane
  does not edit them). No `brief.html` (the layered brief): follow-up F3.

### §8 Risk register — pass-with-follow-up
- Cache bumps: `rule_based_v4` re-scores every photo once (~CPU seconds per 100 photos); `insightface_v2` re-reads
  eyes once. Both seen in Neon after the Slovakia run.
- Backwards compat: a v3 IQA row has no region value -> frame value used; old album contexts without
  `moment_twin_of` classify as before.
- Chooser risk: picked from ~15 candidate rules on the same 42 pairs; confident-only limits it to the 17 clear
  pairs (15 right). Germany's agent proxy shows 4 right / 4 wrong-way twin removals: F1.
- Production: the branch worker is deployed; every Modal run uses this branch until merge (or a redeploy of main).

### §9 Gate v2 scorecard — pass
`-m scripts.review_gate --base origin/main`: 31 modules, **0 FAIL**, 22 WARN (only 2 new: the parameter counts above),
0 INFO in changed modules. Full card: [scorecard.md](scorecard.md).

| Module | S | O | L | I | D | Evidence |
|---|---|---|---|---|---|---|
| `sim_bench/album/moment_dedup.py` | 5 | 4 | 5 | 5 | 4 | one job (one frame per moment); chooser injected; `SameMoment` reusable; plain data in |
| `sim_bench/album/moment_chooser.py` | 5 | 4 | 5 | 5 | 4 | ranking + confidence only; `rank` switch for the comparison; maps in, no context type |
| `sim_bench/album/soft_frames.py` | 5 | 4 | 5 | 5 | 4 | one rule; reuses `SameMoment`; plain data in |
| `sim_bench/portrait_analysis/eye_scorer.py` | 4 | 4 | 5 | 4 | 4 | crop + read + None rule in one class (crop source could be its own strategy); Mesh injectable |
| `sim_bench/album/best_picker.py` | 3 | 4 | 5 | 4 | 4 | orchestrates 4 stages plus scoring and decisions (Size note); stages delegated to helpers |
| `sim_bench/quality_assessment/quality_filter.py` | 4 | 4 | 5 | 5 | 5 | judge + soft band; floor None keeps the old behaviour |
| `sim_bench/pipeline/steps/{score_iqa,filter_quality,insightface_score_eyes,select_best}.py` | 5 | 4 | 5 | 5 | 4 | thin translators over `calc()` helpers (spec-053) |
| `sim_bench/serving/{staging,input_store,job_files,upload_stager,runners}.py` | 4 | 4 | 5 | 4 | 4 | detail copy added beside the existing copies behind one switch |
| `scripts/picks_replay.py` | 4 | 4 | 5 | 4 | 4 | data load, stub scorers, replay, render: one purpose (replay) |

`best_picker.py` S=3 -> TODO F4 (split decision records out of `BestPicker`).

## Part 3 · Verdict and follow-ups

| Area | Verdict |
|---|---|
| B sharpest region + relative cut | **Accept** (passes "rises, drops on none": offline 214/288 -> 220/294, Best 10/30 unchanged) |
| C moment dedup, confident only | **Accept** (offline 208/271, cloud with B 213/274 = 77.7%, Best 10 10/10, Best 30 24/26) |
| A eyes detail crop / unknown | **Accept as code, shipped off** (no calibration passed; production behaviour = today's) |
| Detail-copy staging | **Accept, off** (`detail_copies: false`) |

Follow-ups (TODO.md lines for the owner lane to add; this lane does not edit TODO.md):
- **F1** Chooser on Germany/Budapest owner labels once labelled (agent proxy: 4 right, 4 wrong-way of 20 twins); re-check "confident".
- **F2** Let `NearDuplicates` use `SameMoment` (one same-moment rule).
- **F3** `brief.html` (layered brief) for spec-127.
- **F4** `BestPicker` S=3: move decision-record building to a small `PickDecisions` helper.
