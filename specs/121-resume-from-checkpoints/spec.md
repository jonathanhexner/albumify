# spec-121 — Resume a run from its last checkpoint

**Status:** Draft · **Created:** 2026-12-06 · **Roadmap:** Stage C, harden lane (before launch) · **Builds on:** [spec-120](../120-public-api-accounts/spec.html) W5 (`run_steps`, `checkpoint_key` column added 2026-12-06) · **Owner ask:** "why not write every step? in case something breaks we know where to continue from"

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

After each slow stage, save the run's whole state to object storage and note where in `run_steps`.
A run that crashes, or whose GPU worker disappears, continues from the last saved step instead of starting over.
Before launch, because a 1,000-photo upload that dies at minute 12 today makes the user wait the full 15 minutes again.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ○ | After each step named in `checkpoints.after_steps` (serving config; default: face detection, scoring, face embeddings, scene clustering), the worker saves the run's state to `<job_id>/checkpoints/<position>.pkl` and writes that key to the step's `run_steps.checkpoint_key` | `tests/serving/test_checkpoints.py::test_state_saved_after_listed_steps` |
| R2 | ○ | A save that fails (store down, state not picklable) is logged and never stops or slows the run past R8 | `tests/serving/test_checkpoints.py::test_a_failed_save_never_stops_the_run` |
| R3 | ○ | Each checkpoint carries the run's fingerprint: hash of the run spec (steps + parameters) and the code version (git commit, baked into the worker image). A resume uses only a checkpoint whose fingerprint matches; otherwise it starts at step 1 and logs why | `tests/serving/test_checkpoints.py::test_a_changed_spec_or_code_starts_over` |
| R4 | ○ | Resume: a job started again loads its latest matching checkpoint and runs only the steps after it; the skipped steps show as `restored` in `run_steps`; the run's events say "resumed after <step>" | `tests/serving/test_checkpoints.py::test_resume_runs_only_the_remaining_steps` |
| R5 | ○ | A resumed run gives the same album as an uninterrupted run on the same photos (picks, people, scenes, reasons) | `tests/serving/test_checkpoints.py::test_resumed_album_equals_a_full_run` (fixture photos); real: Slovakia26 stopped after scoring, resumed, `GET /jobs/{id}/compare` against a full run shows no difference beyond SIGHTING-154 |
| R6 | ○ | Kill test: a worker killed mid-run (after a checkpoint) and resumed finishes `succeeded`, faster than a full run | real: local run killed with `taskkill` during clustering; real GPU: Modal container stopped mid-run; times recorded in updates.md |
| R7 | ○ | Who resumes: the owner's Albums page shows "Resume" on a failed run (`POST /jobs/{id}/resume`); for public uploads the dispatcher re-queues a job once, automatically, when the watchdog failed it because the worker disappeared, never after a step error; a resume does not use another monthly album | `tests/serving/test_dispatcher.py::test_a_vanished_worker_is_retried_once`, `tests/api/test_jobs_resume.py`; Playwright: Resume on a failed run |
| R8 | ○ | Cost: saving adds at most 5 % to a run's time; checkpoint size per run is measured and recorded | real: Slovakia26 on this PC and on the L4, with and without checkpoints |
| R9 | ○ | Privacy: checkpoints hold face embeddings, so they are deleted when the run succeeds, with the job / album / account (existing job-prefix delete), and by the 7-day input sweeper; no API returns them | `tests/serving/test_checkpoints.py::test_success_deletes_checkpoints`; real: R2 listing of `<job>/checkpoints/` empty after success and after delete |
| R10 | ○ | Runs made before this spec, and runs without checkpoints, behave as today: "resume" starts at step 1 | `tests/serving/test_checkpoints.py::test_no_checkpoint_means_a_full_run` |
| R11 | ○ | Nothing else breaks | full suite `pytest tests` green; Budapest gate `tests/face_clustering/e2e_budapest/` 11/11; `tests/storage/test_neon_parity.py` green |

**Definition of done:** every row ● with evidence in [updates.md](updates.html); `/code-review` → REVIEW.md with no high findings; `scripts/prd_lint.py` passes.

## 3. Plan

```mermaid
flowchart TD
  S1["<b>○ W1 Save and load state</b><br/><i>serving/checkpoints.py (new), configs/serving.yaml</i>"] --> C1{{"check R1 R2 R3"}}
  C1 --> S2["<b>○ W2 Executor skips to a step</b><br/><i>pipeline/executor.py, pipeline/run.py, serving/curate_job.py, control/run_steps.py</i>"] --> C2{{"check R4 R10"}}
  C2 --> S3["<b>○ W3 Who resumes</b><br/><i>serving/dispatcher.py, serving/job_service.py, api/routers/jobs.py, control/models.py, Albums page</i>"] --> C3{{"check R7"}}
  C3 --> S4["<b>○ W4 Clean up</b><br/><i>serving/curate_job.py, serving/input_retention.py</i>"] --> C4{{"check R9"}}
  C4 --> S5["<b>○ W5 Prove it on real runs</b><br/><i>kill tests on this PC and the L4</i>"] --> C5{{"check R5 R6 R8 R11"}}
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S1,S2,S3,S4,S5 todo
  class C1,C2,C3,C4,C5 check
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class CheckpointStore {
    ✚ save(job_id, position, context, fingerprint) str
    ✚ latest(job_id, fingerprint) Checkpoint
    ✚ load(checkpoint) dict
    ✚ delete(job_id) int
  }
  class PipelineExecutor {
    ✎ execute(context, step_names, config, on_step_complete, on_step_start)
  }
  class JobCurator {
    ✎ calc(inputs) CurateJobResult
  }
  class RunStepRepo {
    plan(job_id, steps, session)
    ✚ set_checkpoint(job_id, position, key)
    ✚ mark_restored(job_id, upto)
  }
  class JobDispatcher {
    ✎ tick() int
  }
  class JobService {
    ✚ resume(job_id) SubmitResult
    delete_job(job_id) int
  }
  class RunStep {
    checkpoint_key: str
  }
  class Job {
    ✚ attempts: int
  }
  class ObjectStore {
    put(key, data)
    get(key) bytes
    delete_prefix(prefix) int
  }
  JobCurator --> CheckpointStore
  JobCurator --> PipelineExecutor
  CheckpointStore --> ObjectStore
  CheckpointStore --> RunStepRepo
  RunStepRepo --> RunStep
  JobDispatcher --> Job
  JobService --> JobDispatcher
  style CheckpointStore fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PipelineExecutor fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style JobCurator fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style RunStepRepo fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style JobDispatcher fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style JobService fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style Job fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style RunStep fill:#EEEEEE,stroke:#999999
  style ObjectStore fill:#EEEEEE,stroke:#999999
```

## 5. New files

All <span class="tag new">NEW</span>. Test files are listed per task in [tasks.md](tasks.html).

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `sim_bench/serving/checkpoints.py` | `CheckpointStore`, `Checkpoint`, `run_fingerprint` | Pickle the context (minus the cache handler and callbacks) to the object store after a listed step; find and load the latest matching one; delete a job's checkpoints | `save`, `latest`, `load`, `delete`, `run_fingerprint(run_spec, code_version)` | `after_steps`, store; `Checkpoint`: position, step, key, fingerprint | ○ |

## 6. Modified files

All <span class="tag chg">CHANGED</span>.

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `sim_bench/pipeline/executor.py` | `PipelineExecutor.execute` | Runs every resolved step from the first | ✚ `start_at` (skip steps before it) and ✚ `after_step(index, name, context)` hook | R1 R4 | ○ |
| `sim_bench/pipeline/run.py` | `execute_spec` | Passes the step hooks through | Also passes `start_at`, `after_step` | R4 | ○ |
| `sim_bench/serving/curate_job.py` | `JobCurator.calc`, `run_pipeline` | Always a fresh context and a full run | Looks up the latest matching checkpoint, restores the context, starts after it; saves after listed steps (a failed save only logs); deletes checkpoints on success | R1 R2 R4 R5 R9 R10 | ○ |
| `sim_bench/control/run_steps.py` | `RunStepRepo` | plan / start / end / rows | ✚ `set_checkpoint`, ✚ `mark_restored` (status `restored`) | R1 R4 | ○ |
| `sim_bench/control/models.py` | `Job` (`RunStep.checkpoint_key` already added) | No retry count | ✚ `attempts` (nullable, added by `_add_missing_columns`) | R7 | ○ |
| `sim_bench/serving/dispatcher.py` | `JobDispatcher.tick` | Starts queued jobs | Re-queues once a job the watchdog failed for a vanished worker | R7 | ○ |
| `sim_bench/serving/job_service.py` | `JobService` | create / run / cancel / delete | ✚ `resume(job_id)`: re-queue a failed job without a new quota count | R7 | ○ |
| `sim_bench/api/routers/jobs.py` | new route | — | `POST /jobs/{job_id}/resume` | R7 | ○ |
| `app/streamlit/pages/albums.py` | failed-run card | Shows the error | + "Resume" button | R7 | ○ |
| `sim_bench/serving/input_retention.py` | the 7-day sweep | Deletes originals | Also deletes `<job>/checkpoints/` | R9 | ○ |
| `configs/serving.yaml` | — | — | + `checkpoints: {after_steps: [...], enabled: true}` | R1 | ○ |
| `sim_bench/serving/modal_app.py` | worker image | No code version | Bakes the git commit into the image (`ALBUMIFY_CODE_VERSION`) | R3 | ○ |

## Open decisions / risks / non-goals
- Decided 2026-12-06 (owner): both the `checkpoint_key` column now (done, in spec-120 W5) and this spec before launch.
- Open: auto-retry for public uploads is limited to one try and to vanished workers; confirm that a step error should not retry.
- Risk: a checkpoint reused across code changes gives a wrong album; the fingerprint (R3) is the guard, and a code version must exist on every worker (R3 makes a missing one mean "never reuse").
- Risk: pickle files are loaded only from this app's own bucket keys, never from user input.
- Risk: size; embeddings for 1,000 photos may be tens of MB per checkpoint; R8 measures it, and `after_steps` can be shortened.
- Non-goals: resuming in the middle of a step; sharing checkpoints between different jobs (the per-photo feature cache already does that).
