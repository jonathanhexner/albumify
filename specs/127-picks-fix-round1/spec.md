# spec-127 — Picks fix round 1: eyes, sharpest region, one frame per moment

**Status:** Implemented 2027-01-02 (REVIEW.md: 0 High; B and C ship, A ships off) · **Created:** 2027-01-02 · **Roadmap:** Stage A, Gate 1 loop ([spec-125](../125-gate1-three-trips/spec.md), owner decisions 31-33) · **Evidence:** [failure finder](../../reports/2027-01-02_slovakia_failure_finder/report.html) · **Touches:** SIGHTING-161, 162, 170

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

The first three fixes of the Gate 1 loop, from the Slovakia failure finder: read eyes on a sharper crop and stop
guessing when they cannot be read, judge sharpness on the sharpest part of the photo, and keep one frame per moment
across face groups. A fix counts only if the owner-label score rises and drops on none of Best 10 / Best 30 / all.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | **Detail copy:** staging can write a 1536 px copy `<sha16>/<stem>.detail.jpg` beside each 768 px input (folder runs and website uploads, one decode) and an L4 run uploads the ones the Modal Volume lacks; the 768 px bytes stay byte-identical; off by default (`serving.yaml` `detail_copies: false`, because A did not pass) | `tests/serving/test_detail_copy.py` (7); `tests/serving/` green |
| R2 | ● | **Eyes on the detail crop:** a face under `detail_below` (50 px at 768) is cropped from the detail copy when there is one (box scaled), else from the analysed image | `tests/pipeline/test_eye_scorer.py::test_small_face_uses_detail_copy` |
| R3 | ● | **Unknown eyes:** a face not read (under `min_face_size`, low confidence, no landmarks) scores `None`, not 0.5; the penalty uses the worst *read* face; `None` keeps its place in the run output, DB rows and API schema | `test_eye_scorer.py::test_unread_face_is_none`; `tests/pipeline/test_person_penalty_unknown.py`; `tests/serving/test_run_output_none_eyes.py` |
| R4 | ● | **Eyes calibration measured, not shipped:** faces >= 30 px read on detail copies, closed below 0.15, no smile penalty: Best 10 10 -> 9 of 10 (smile off alone: 8 of 9), all picks 74.3 -> 74.2%; 9 calibrations tried, none rises without a drop. Production keeps today's rule (faces >= 50 px, 0.5, smile -0.05); the eyes cache key is bumped (`insightface_v2`) | `test_person_penalty_unknown.py::test_production_defaults`; real: replay table, updates.md |
| R5 | ● | **Sharpest region:** `score_iqa` adds `sharpness_region` = max over 4x4 tiles of the noise-corrected Laplacian variance (SIGHTING-170 sigma kept); cache key `rule_based_v4` | `tests/quality_assessment/test_region_sharpness.py` (5) |
| R6 | ● | **Relative blur cut:** `filter_quality` removes a photo only below `min_sharpness_floor` 0.1 (region); one between 0.1 and 0.2 passes as *soft*; `select_best` drops a soft photo only when a sharper frame of the same moment exists (similarity >= 0.85, <= 10 min) | `tests/quality_assessment/test_quality_filter_soft.py` (4); `tests/album/test_moment_dedup.py::ut_SoftFrames` |
| R7 | ● | **One frame per moment:** after selection, picks that are the same moment (similarity >= 0.85, <= 10 min) across face sub-groups, scenes and no-scene photos keep one frame; the removed pick is `near_dup` of the kept one in the album | `tests/album/test_moment_dedup.py` (12); `tests/album/test_normalizer.py::ut_MomentTwin` |
| R8 | ● | **Within-moment chooser:** `MomentChooser` (person penalty, then IQA) picks the owner's frame in 29 of the 42 split pairs (composite 25); it is "confident" on 17, right on 15 (composite: the same 15). Removing every twin drops Best 10 (chooser 8 of 9, composite 9 of 10), so the dedup ships **confident only** | `tests/album/test_moment_dedup.py::ut_MomentDedup`; real: 42-pair table, updates.md |
| R9 | ● | **Offline measure:** each fix alone and together replayed through the real `BestPicker` on run a212e2bb's stored scores (`scripts/picks_replay.py`); baseline reproduces 373 picks, 10/10, 24/26, 214/288 exactly | `tests/scripts/test_picks_replay.py`; real: replay table in `updates.md` |
| R10 | ● | **Cloud measure:** branch worker deployed; one Slovakia re-run (owner API, `modal_gpu`, probe account) scored with `scripts.score_review --db neon`; Germany and Budapest re-run if the $5/day cap allows (counts + agent-flag proxy) | real: run ids + scores in updates.md; cost from Modal |
| R11 | ● | **Gates:** review gate v2 0 FAIL on changed modules; Budapest e2e 11 green; affected test dirs green | real: `scripts.review_gate --base origin/main`; `pytest -m budapest tests/face_clustering/e2e_budapest/` |

**Definition of done:** R1-R11 ●, the "rises, drops on none" verdict stated per fix, REVIEW.md with the gate v2 scorecard and no High open.

## 3. Plan

```mermaid
flowchart TD
  S1["<b>● W1 Detail copy</b><br/><i>serving/staging.py, input_store.py, job_files.py,<br/>upload_stager.py, runners.py</i>"] --> C1{{"check R1"}}
  C1 --> S2["<b>● W2 Eyes: detail crop, unknown (calibration measured, off)</b><br/><i>portrait_analysis/eye_scorer.py (new), steps/insightface_score_eyes.py,<br/>scoring/person_penalty.py, serving/run_output.py, api/schemas/result.py</i>"]
  S2 --> C2{{"check R2 R3 R4"}}
  C2 --> S3["<b>● W3 Sharpest region + relative cut</b><br/><i>quality_assessment/noise_robust.py, rule_based.py, photo_scoring.py,<br/>quality_filter.py, album/soft_frames.py (new), steps/score_iqa.py, filter_quality.py</i>"]
  S3 --> C3{{"check R5 R6"}}
  C3 --> S4["<b>● W4 Moment dedup + chooser</b><br/><i>album/moment_dedup.py (new), moment_chooser.py (new),<br/>best_picker.py, normalizer.py, steps/select_best.py</i>"]
  S4 --> C4{{"check R7 R8"}}
  C4 --> S5["<b>● W5 Offline replay</b><br/><i>scripts/picks_replay.py (new)</i>"]
  S5 --> C5{{"check R9"}}
  C5 --> S6["<b>● W6 Deploy branch worker; Slovakia (+Germany, Budapest) on L4</b>"]
  S6 --> C6{{"check R10"}}
  C6 --> S7["<b>● W7 Gates + REVIEW.md</b>"]
  S7 --> C7{{"check R11"}}
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S1,S2,S3,S4,S5,S6,S7 done
  class C1,C2,C3,C4,C5,C6,C7 check
```

How a photo flows after this spec (new parts in bold):

```mermaid
flowchart LR
  ST["staging: 768 px input<br/><b>+ 1536 px detail copy</b>"] --> IQA["score_iqa<br/><b>+ sharpest 4x4 tile</b>"]
  IQA --> FQ["filter_quality<br/><b>remove < 0.1; 0.1-0.2 = soft</b>"]
  ST --> EY["insightface_score_eyes<br/><b>small face: detail crop; unread = None</b>"]
  FQ --> SB["select_best"]
  EY --> SB
  SB --> SF["<b>SoftFrames: soft photo with a sharper twin out</b>"] --> BP["BestPicker groups"] --> MD["<b>MomentDedup + MomentChooser<br/>one frame per moment over all picks</b>"] --> ND["NearDuplicates labels"]
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class InputStore {
    +root: Path
    +key_for(original) str
    +put_bytes(key, data) Path
    ✚ detail_key(key) str
    ✚ detail_keys(keys) List~str~
  }
  class FolderStager {
    ✎ stage(job_id, source, start, n)
  }
  class UploadStager {
    ✎ _copies(data, need_input, need_detail) tuple
  }
  class ModalRunner {
    ✎ run(job_id) RunOutcome
  }
  class EyeScorer {
    ✚ min_face_size: int
    ✚ detail_below: int
    ✚ score(face, image_path) Optional~float~
    ✚ crop(face, image_path) ndarray
  }
  class InsightFaceScoreEyesStep {
    ✎ _process_uncached(items, context, config) dict
  }
  class PersonPenaltyComputer {
    ✎ _compute_eyes_penalty(image_path, context) float
  }
  class RuleBasedQuality {
    ✎ get_detailed_scores(image_path) dict
  }
  class QualityFilter {
    ✚ floor: float
    ✎ judge(path, iqa, sharpness) Verdict
    ✎ calc(inputs) FilterResult
  }
  class SoftFrames {
    ✚ calc(inputs) SoftResult
  }
  class MomentChooser {
    ✚ key(photo) tuple
    ✚ confident(a, b) bool
  }
  class MomentDedup {
    ✚ calc(inputs) MomentResult
  }
  class BestPicker {
    ✎ calc(inputs) PickResult
  }
  class NearDuplicates {
    +calc(inputs) NearDupResult
  }
  FolderStager --> InputStore
  UploadStager --> InputStore
  ModalRunner --> InputStore
  InsightFaceScoreEyesStep --> EyeScorer
  BestPicker --> SoftFrames
  BestPicker --> MomentDedup
  MomentDedup --> MomentChooser
  BestPicker --> NearDuplicates
  BestPicker --> PersonPenaltyComputer
  style EyeScorer fill:#E3F3E5,stroke:#3E8A4B
  style SoftFrames fill:#E3F3E5,stroke:#3E8A4B
  style MomentChooser fill:#E3F3E5,stroke:#3E8A4B
  style MomentDedup fill:#E3F3E5,stroke:#3E8A4B
  style InputStore fill:#FFF1D6,stroke:#C98A1B
  style FolderStager fill:#FFF1D6,stroke:#C98A1B
  style UploadStager fill:#FFF1D6,stroke:#C98A1B
  style ModalRunner fill:#FFF1D6,stroke:#C98A1B
  style InsightFaceScoreEyesStep fill:#FFF1D6,stroke:#C98A1B
  style PersonPenaltyComputer fill:#FFF1D6,stroke:#C98A1B
  style RuleBasedQuality fill:#FFF1D6,stroke:#C98A1B
  style QualityFilter fill:#FFF1D6,stroke:#C98A1B
  style BestPicker fill:#FFF1D6,stroke:#C98A1B
  style NearDuplicates fill:#EEEEEE,stroke:#888888
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `sim_bench/portrait_analysis/eye_scorer.py` | `EyeScorer` | Eye openness of one face; small faces from the detail copy; `None` when unread | `score`, `crop`, `read`, `calc` | `min_face_size`, `detail_below`, `min_confidence` | ● |
| `sim_bench/album/soft_frames.py` | `SoftFrames` | Soft photos that have a sharper frame of the same moment | `calc` | `moment` | ● |
| `sim_bench/album/moment_dedup.py` | `MomentDedup` | Same-moment picks across groups and scenes: keep one frame | `calc` | `moment`, `confident_only` | ● |
| `sim_bench/album/moment_chooser.py` | `MomentChooser` | Which frame of a moment to keep, and whether that choice is confident | `key`, `confident`, `from_scores` | `penalty`, `iqa`, `composite`, `rank` | ● |
| `scripts/picks_replay.py` | `PicksReplay` | Replay `BestPicker` on a stored run with each fix on/off; write the score table | `calc`, `pick`, `score` | `data` | ● |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `sim_bench/serving/staging.py` | `detail_path` (new fn), `DETAIL_EDGE` | 768 px input only | + 1536 px detail copy helper | R1 | ● |
| `sim_bench/serving/input_store.py` | `InputStore` | one file per photo | + `detail_key`, `detail_keys` | R1 | ● |
| `sim_bench/serving/job_files.py` | `FolderStager.stage` | writes the 768 px input | + the detail copy, one decode | R1 | ● |
| `sim_bench/serving/upload_stager.py` | `UploadStager._copies` | input + view copy | + detail copy | R1 | ● |
| `sim_bench/serving/runners.py` | `ModalRunner.run` | uploads missing inputs | + missing detail copies | R1 | ● |
| `sim_bench/pipeline/steps/insightface_score_eyes.py` | `InsightFaceScoreEyesStep` | scorer inline, 0.5 fallback, 246 lines | thin step over `EyeScorer`; cache `insightface_v2` | R2 R3 | ● |
| `sim_bench/pipeline/scoring/person_penalty.py` | `_compute_eyes_penalty` | worst face < 0.5, fallback counts | worst read face < 0.15 | R3 R4 | ● |
| `sim_bench/serving/run_output.py`, `sim_bench/api/schemas/result.py` | `_face_scores`, `ImageMetrics` | `None` dropped, list shifts | `None` kept in face order | R3 | ● |
| `configs/pipeline.yaml`, `sim_bench/album/best_picker_config.py` | eyes / filter / dedup keys | hard blur cut 0.2 on the frame; no dedup | eyes unchanged (+ `detail_below`); floor 0.1 on the region; `moment_dedup` on, confident only | R4 R6 R7 R8 | ● |
| `configs/serving.yaml`, `sim_bench/serving/serving_config.py`, `sim_bench/serving/job_service.py`, `sim_bench/serving/modal_app.py` | `ServingConfig.detail_copies` | — | switch for the detail copy (off) | R1 | ● |
| `sim_bench/quality_assessment/noise_robust.py`, `rule_based.py`, `photo_scoring.py` | `region_laplacian_var` (new), `get_detailed_scores`, `score_one` | whole frame only | + `sharpness_region` | R5 | ● |
| `sim_bench/pipeline/steps/score_iqa.py` | `ScoreIQAStep` | `rule_based_v3` | `rule_based_v4`, region scores to context | R5 | ● |
| `sim_bench/quality_assessment/quality_filter.py`, `sim_bench/pipeline/steps/filter_quality.py`, `sim_bench/pipeline/steps/configs/filter_quality.py` | `QualityFilter`, config | hard cut 0.2 on the frame | floor 0.1 on the region, soft band kept | R6 | ● |
| `sim_bench/pipeline/context.py` | `PipelineContext` | — | + `sharpness_region_scores`, `soft_images`, `moment_twin_of` | R5 R6 R7 | ● |
| `sim_bench/album/best_picker.py`, `sim_bench/pipeline/steps/select_best.py` | `BestPicker.calc`, `PickInputs` | groups picked alone | soft frames out first, moment dedup last | R6 R7 R8 | ● |
| `sim_bench/album/normalizer.py` | `classify` | near_dup same scene only | + `moment_twin_of` (any scene) | R7 | ● |

## Decisions, risks, non-goals

- **Detail copy, not the original:** an L4 run sees only staged copies; 1536 px agrees with the original on open/closed for 86-97% of small faces (768 px: 68-77%), measured on Slovakia's 1,194 faces.
- **Eyes threshold 0.15:** at 0.5 the reader calls ~40% of faces closed (kept photos flagged 81 of 171); 0.15 with faces >= 30 px flags 8 kept and 9 dropped. Calibrated on one trip: Germany/Budapest proxies check it.
- **Risk:** the chooser is picked from a few candidate rules on the same 42 pairs (no held-out set); the cloud re-run and the "drops on none" rule are the guard.
- **Non-goals:** a learned keep score for dull photos (failure finder fix 2); GPS; the Siamese comparison.
