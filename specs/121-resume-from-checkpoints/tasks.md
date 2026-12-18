# spec-121 — Tasks (Resume a run from its last checkpoint)

**Status:** Draft 2026-12-06
**Spec:** [spec.md](spec.html) · [updates](updates.html) · roadmap **Stage C, harden lane** · [ROADMAP.md](../../ROADMAP.html)

Builds on spec-120 W5 (`run_steps`, uncommitted on `spec/120-public-api-accounts` at the time of writing): start after
W5 is proven on the real system and committed (roadmap Lane 0), branch from that commit.

## W1 — Save and load state
- [ ] T1.1 `sim_bench/serving/checkpoints.py` `CheckpointStore`: `save` pickles `context.__dict__` minus
      `cache_handler` and `on_progress` (same exclusions as the isolated-step worker in `pipeline/executor.py`) to
      `<job_id>/checkpoints/<position>.pkl` with the fingerprint in a small header; `latest`, `load`, `delete`.
      `run_fingerprint(run_spec, code_version)`. Test `tests/serving/test_checkpoints.py` (save after listed steps,
      failed save logged, fingerprint mismatch). (R1 R2 R3)
- [ ] T1.2 `configs/serving.yaml` `checkpoints.after_steps` (default: `insightface_detect_faces`, `score_ava`,
      `extract_face_embeddings`, `cluster_scenes`; check names against `configs/pipeline.yaml`). (R1)

## W2 — Executor skips to a step
- [ ] T2.1 `PipelineExecutor.execute(..., start_at=0, after_step=None)`; `execute_spec` passes them. (R4)
- [ ] T2.2 `RunStepRepo.set_checkpoint`, `mark_restored`. (R1 R4)
- [ ] T2.3 `JobCurator.calc` / `run_pipeline`: look up, restore, start after it; save after listed steps; event
      "resumed after <step>". Tests: resume runs only the remaining steps; no checkpoint means a full run. (R4 R10)

## W3 — Who resumes
- [ ] T3.1 `Job.attempts`; `JobService.resume(job_id)`; `POST /jobs/{job_id}/resume`; no quota count. Test
      `tests/api/test_jobs_resume.py`. (R7)
- [ ] T3.2 `JobDispatcher.tick`: a job the watchdog failed for a vanished worker, with `attempts < 2`, goes back to
      queued once. Test `tests/serving/test_dispatcher.py::test_a_vanished_worker_is_retried_once`. (R7)
- [ ] T3.3 Albums page "Resume" on a failed run; Playwright on the real app. (R7)

## W4 — Clean up
- [ ] T4.1 Delete checkpoints on success (`JobCurator`), in the 7-day sweep (`input_retention.py`); job delete already
      removes the job prefix. Test `test_success_deletes_checkpoints`; real R2 listing. (R9)
- [ ] T4.2 `modal_app.py` bakes the git commit as `ALBUMIFY_CODE_VERSION`; local runs read `git rev-parse HEAD`
      (dirty tree = never reuse). (R3)

## W5 — Prove it on real runs
- [ ] T5.1 Fixture run: full vs stopped-and-resumed, albums equal. (R5)
- [ ] T5.2 Slovakia26 on this PC: kill during clustering, resume; on the L4: stop the container mid-run, let the
      dispatcher retry; record times, checkpoint sizes and the compare result in updates.md. (R5 R6 R8)
- [ ] T5.3 Full suite, Budapest gate, Neon parity, `/code-review` → REVIEW.md. (R11)
