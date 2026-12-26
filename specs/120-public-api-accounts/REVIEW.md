# spec-120 — Code review

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · [updates.md](updates.html) · checklist:
`docs/guides/CODE_REVIEW_CHECKLIST.md`. The spec stays **In Progress**; this file grows one section per slice.

## W6b — people edits and re-run (2026-12-27)

Scope: T6.5, T6.6, T6.7, T6.7b (uncommitted diff on `spec/120-public-api-accounts`). T6.7a is not built (it waits
for the owner's trip-name decision). Not reviewed: `scripts/prd_lint.py`, `tests/test_prd_lint.py` (another
session's changes), `reports/2026-12-20_launch_review/`.

### Part 1 — How it works

```
website --PATCH/POST--> app.py routes --> PublicAlbumRepo.rename_person / merge_people / mark_not_a_person
                                            one session: _editable (jobs.status + job_people, owner in the join)
                                            -> change job_people / faces -> _log (user_edits row) -> commit
                                         <-- _people_out: GET people again, crop links signed
website --POST rerun--> app.py --> UploadService.rerun
                                    job (owner) -> its uploads row -> first upload (originals_of)
                                    checks: style in rerun_styles, job succeeded, <= rerun_days and originals stored,
                                            QuotaGuard, SpendGuard
                                    new uploads row (originals_of) -> RunRecords.create(RunInputs(rerun_of, pipeline=style))
                                    -> QueueKick -> dispatcher -> stage_upload -> UploadStager(StageInputs.originals_of)
```

| Module | Change |
|---|---|
| `control/models.py` | ✚ `Person.not_a_person`, `Job.rerun_of`, `Upload.originals_of` (nullable, `_add_missing_columns`) |
| `control/album_builder.py` | ✚ `RENAME`, `MERGE`, `NOT_A_PERSON`, `ROW_EDIT_KINDS`; `_apply` skips row edits |
| `public_api/album_repo.py` | ✚ `_editable`, `_log`, `merge_people`, `mark_not_a_person`, `BadEdit`; ✎ `rename_person` (409 rule, log), `people` (hides not-a-person), `AlbumView.style/rerun_of` |
| `public_api/uploads.py` | ✚ `rerun`, `_originals_kept`, `_album_name_of`, `_run(RunInputs)`; `wording`, `style_spec` injectable |
| `public_api/app.py`, `schemas.py` | 4 routes; `RenameIn`, `MergeIn`, `RerunIn` (`extra="forbid"`); `AlbumOut.style/rerun_of`; `PATCH` in CORS |
| `public_api/limits.py`, `configs/public.yaml` | ✚ `rerun_days: 7` (<= `retention_days`, checked), `rerun_styles: [default, minimal]` |
| `public_api/wording.py`, `configs/wording/en.yaml` | ✚ sections `people` (4 keys), `rerun` (3 keys) |
| `serving/run_record.py`, `serving/upload_stager.py` | ✚ `RunInputs.rerun_of`; `StageInputs.originals_of` |

### Part 2 — Findings per checklist section

| § | Verdict | Findings |
|---|---|---|
| 1 Structure | pass-with-follow-up | **F1 (Low)** `album_repo.py` is 494 LOC (> 300): one named responsibility in its docstring (every public read and edit, owner check in the query), but the edits could move to a `people_edits.py`. Fixed in review: `UploadService._run` had 10 parameters; it now takes a `RunInputs`. No dead code (ruff F clean on the changed files). Layering: `public_api` -> `control` / `serving` only. |
| 2 Code quality | pass | One try/except (`rerun`: removes the half-made uploads row, then re-raises). NULL `not_a_person` = false is the one default, documented on the column and filtered with `IS NOT TRUE`. Nesting <= 2. |
| 3 Naming | pass | `__all__` updated (`BadEdit`, the request models). `rerun_of` / `originals_of` named for what they point at. |
| 4 Layering and coupling | pass-with-follow-up | **F2 (Medium)** two writers of `job_people` / `faces`: `ResultsLoader` (deletes and rewrites a job's rows) and `PublicAlbumRepo` edits. Contract today: a public job is loaded once (`WorkerPersister`), edits come after. A later re-load of a public job would drop merges and not-a-person marks (the `user_edits` rows stay, and are not replayed). Follow-up T6.7c. |
| 5 Testability | pass-with-follow-up | Inventory: `tests/public_api/test_people.py` 30 unit/integration (SQLite, real repo, real FastAPI app, real boto3 signer), `tests/public_api/test_rerun.py` 19 (real `UploadService`, `RunRecords`, `UploadStager` on real JPEG bytes; local folder store for R2, `NoKick`); guard tests updated: `test_auth` (+4 routes), `test_cors` (PATCH), `test_isolation` (rename = 3 statements), `test_wording` (scan covers new sections). Mocks: the local store stands in for R2 (Modal/R2/Neon off until ~31 Dec), `monkeypatch` of `_log` to prove one transaction. **F3 (Medium)** no real E2E: a re-run on Modal (especially the `minimal` style through `WorkerPersister`) and the new columns on Neon are not run yet: follow-up T6.7c. Failure modes covered: change without log (`test_no_log_no_change`), hidden group shown (`test_a_marked_group_is_left_out_of_people`), cross-account edit (`ut_Ownership`, `test_another_user_gets_404...`), re-run past the originals (`test_refused_after_7_days`, `test_refused_when_the_originals_are_gone`), quota bypass (`test_quota_counts_reruns`), spend (`test_the_spend_cap_holds`). |
| 6 Boundary contracts | pass-with-follow-up | New inputs `RenameIn`, `MergeIn`, `RerunIn` have `extra="forbid"` (`test_an_unknown_field_is_refused`). Config knob -> producer: every `rerun_styles` entry is a pipeline (`test_every_offered_style_is_a_pipeline`); `rerun_days <= retention_days` enforced in `Limits` (`test_a_rerun_needs_the_originals_kept`). **F4 (Medium)** the retention sweep (T7.1, not built) must not delete originals a queued/staging re-run still needs: a re-run accepted at day 6.9 and staged after a day-7 sweep would fail as "no readable photo". Note added to T7.1. |
| 7 Documentation | pass | spec.md (R12, rows), tasks.md, updates.md, `db_schemas.html` (3 columns, edits), `classes.html`, `data_flow.html` (W6b section), CHANGES_LOG. No new failure class for LEARNINGS. |
| 8 Risk register | pass-with-follow-up | Deferred: T6.7a (album name), T6.7c (real checks, loader contract), T7.1 note. Backwards compatibility: three nullable columns added on open (`test_an_older_database_gets_the_w6b_columns`, SQLite; Neon in T6.7c). Hot path: `people()` gains one join predicate, no new query. **F5 (Low)** owner choices made by the team: a failed album cannot be re-run (409); `minimal` offered as a style; a re-run keeps the album's name. |

Lows not ticketed: the 409 "still being made" message and other pre-W6b refusals are still English in code
(known, 2026-12-25 review, owner's list).

### Part 3 — Verdict

| Area | Verdict |
|---|---|
| People edits (T6.5-T6.7) | **Accept with follow-up** (F1, F2) |
| Re-run (T6.7b) | **Accept with follow-up** (F3, F4, F5) |

0 High, 3 Medium (F2-F4), 2 Low. Nothing blocks; the spec stays In Progress (W6c, W7, real checks open).

Follow-up tickets: **T6.7c** in tasks.md (real checks ~31 Dec + loader re-load contract, F2, F3); **T7.1** note
(F4); F1 and F5 listed for the owner in updates.md.

### Part 4 — Review round (3 reviewers, 2026-12-27)

Reviews `review_w6b/{rules,fit,hygiene}.md`: 0 High, 12 Medium (several the same finding seen twice), 20 Low. The
finding -> fix -> test table is in [updates.md](updates.html) (entry "W6b review round").

| § | Verdict after the round | What changed |
|---|---|---|
| 1 Structure | pass-with-follow-up | `rerun` split into `_rerun_source` (one query), `_add_rerun_upload`, `_discard_rerun`; merge into `_move_faces`; `album_repo.py` now 597 LOC (F1 still open: the edits could move to `people_edits.py`) |
| 2 Code quality | pass | one `except` per write path (re-run cleanup; `StaleDataError` -> 409); a name cleaned in one place (`clean_name`) |
| 3 Naming | pass | `EditConflict`, `EditsWouldBeLost`, `CHANGED`, `NOT_DONE`, `RERUN_SOURCE`; `MAX_NAME` gone (now `Limits.max_name`) |
| 4 Layering | pass | **F2 resolved** as *refuse*: `JobRepo.create` will not re-queue an edited public job; replay noted in T6.7c |
| 5 Testability | pass-with-follow-up | +30 people tests, +20 re-run tests, +4 query-count rows; real `OPTIONS` preflight; commit/flush failure of the log row. F3 open (real Modal re-run, Neon columns, the Postgres row lock: T6.7c) |
| 6 Boundary contracts | pass-with-follow-up | request bounds from `configs/public.yaml` and the column widths; `AlbumOut.rerun_until` / `rerun_styles`; F4 open (T7.1 note sharpened); W6c note: deleted albums 404 for re-run and edits |
| 7 Documentation | pass | `classes.html`, `data_flow.html`, `db_schemas.html`, tasks.md (T6.6, T6.7b, T6.7c, W6c, T7.1), updates.md, CHANGES_LOG |
| 8 Risk register | pass-with-follow-up | F5 partly decided: same style refused (owner decision 14); failed albums 409 until spec-122 W0 T0.4 |

0 High, 2 Medium open (F3 real checks, F4 retention sweep: both have tickets), 1 Low open (F1). Nothing blocks.
