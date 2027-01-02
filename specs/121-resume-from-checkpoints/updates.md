# spec-121 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap **Stage C, harden lane** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** Draft 2026-12-06 — owner asked for it; code starts after spec-120 W5 is committed

## 2026-12-06 — Drafted

Owner: "why not write every step? that way in case something breaks we know where to continue from", then "do both":
(1) the `checkpoint_key` column now, (2) resume from checkpoints before launch.

Part (1) is done inside spec-120 W5 (uncommitted, `D:/sim-bench-117`): `RunStep.checkpoint_key` (nullable, String 512),
added to older tables by `ControlDB._add_missing_columns`.

| Claim | Evidence |
|---|---|
| Steps do not write to the DB; state lives in `PipelineContext` | `sim_bench/pipeline/steps/` has no DB writes except `face_cluster_analysis_export`; `PipelineExecutor.execute` loop |
| The whole state is already pickled between processes for isolated steps | `pipeline/executor.py` `_isolated_step_worker` (lines 27-53) |
| Nothing retries a failed run today | no retry logic in `sim_bench/serving/` or `sim_bench/control/` |
| Deleting a job removes everything under its prefix | `JobService.delete_job` → `objects.delete_prefix(job_id + "/")` |
| `checkpoint_key` column added | `tests/serving/test_run_steps.py::test_a_new_step_has_no_checkpoint_yet`, `::test_a_run_steps_table_from_before_checkpoints_gains_the_column`; 93 passed (run_steps + control) |
