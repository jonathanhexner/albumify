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

## 2026-12-28 — W6c (delete, restore, purge), T6.7a (album name), W7 (retention, reports, sweep and API on Modal)

Scope: commits `c16cfc7` (W6c), `e3ad4dd` (T6.7a), `d26fd84` (W7) and the review-fix commit after them, against
`afcad2a`: 22 code/config files, +1,020 / -105 lines; tests 4 new files + 6 changed. No Neon, Modal or R2 used (Neon
quota until ~31 Dec, owner decision 23). The spec stays **In Progress**: the real checks are pending.

### Part 1 — How it works

```
website --HTTPS--> PublicApp (app.py)
   DELETE /v1/albums/{id}, POST .../restore, GET /v1/albums?deleted=true, DELETE /v1/me, POST /v1/me/restore
        -> AlbumDeleter (deleter.py)          rows only: jobs.deleted_at, accounts.deleted_at
   POST /v1/uploads {files, name?}  -> UploadService (names.clean_text) -> uploads.name -> RunRecords -> jobs.name
   GET /v1/albums[/{id}]           -> PublicAlbumRepo: deleted filtered; name = jobs.name or names.dates_name
   POST /v1/reports                -> ReportService (reports.py) -> content_reports
Modal cpu app
   sweep (daily)      RetentionSweeper (serving/retention.py) -> R2 uploads/<id>/, uploads.originals_deleted_at
                      AlbumDeleter.purge_expired -> uploads, jobs/<id>/, run_rows.py (API rows), reports, job row,
                      input_retention.release (the Modal inputs claim)
   public_api (asgi)  create_app() on api_image (no torch)
JobDispatcher / QueueWatcher: skip deleted queued jobs and jobs of deleted accounts
```

Layering: `public_api/deleter.py` -> `control`, `storage`, `serving.job_store` (a constant), `api.database.run_rows`
(lazy); `serving/retention.py` -> `control`, `storage`; `api/services/pipeline_service.py` -> `api.database.run_rows`.
No module of `control/` or `storage/` imports `public_api/` (grep).

### Part 2 — Findings by checklist section

| § | Verdict | Findings |
|---|---|---|
| 1 Structure | pass-with-follow-up | New modules small and single-purpose (`deleter.py` 265, `retention.py` 98, `reports.py` 79, `names.py` 64, `run_rows.py` 47 LOC). `album_repo.py` grew 597 -> 611 (F1 still open: TODO R2). No function past 4 parameters except keyword-only constructors. No dead code (ruff F clean on the changed files). |
| 2 Code quality | pass | Each `try` wraps a store or DB write that can fail and is retried by the next sweep (`_purge_job`, `_purge_account`, `RetentionSweeper.calc`), logged with `logger.exception`; the inputs-claim release is the one swallowed error, by design (`purge_inputs` catches it after 7 days; `test_a_lost_inputs_claim_never_stops_the_purge`). Nesting <= 2. `restore_days`, `max_album_name`, `max_report`, `reports_per_day` come from `configs/public.yaml`, checked in `Limits`. |
| 3 Naming | pass | `__all__` on every new module; `DeleteRefused.key` names its wording key; `originals_deleted_at`, `deleted_at`, `name` say what they hold. |
| 4 Layering and coupling | pass-with-follow-up | **Single writers**: `jobs.deleted_at` / `accounts.deleted_at` only `AlbumDeleter`; `jobs.name` only `RunRecords.create`; `uploads.originals_deleted_at` only `RetentionSweeper`. **Duplication removed**: run-row deletion is one function (`run_rows.py`) for `PipelineService.delete_run` and the purge; one cleaning rule for person and album names (`names.clean_text`); `INPUTS_PREFIX` imported from `job_store` (review fix). **R1 (Low)** `_now()` is defined 8 times and `_utc()` twice in `public_api/` + `retention.py` (pre-existing hyg L6, grown): TODO R1. |
| 5 Testability | pass-with-follow-up | Inventory (new): `test_delete.py` 34 integration (real `UploadService`, `RunRecords`, `AlbumDeleter`, `JobDispatcher`, `QueueWatcher`, FastAPI app; SQLite; local folder stores for R2), `test_album_name.py` 27 (unit + integration + HTTP), `test_retention.py` 13 integration, `test_reports.py` 18 (unit + HTTP), `test_modal_images.py` 3 (subprocess import guard), `test_secret_scan.py` 3 (throwaway git repo); changed guards: `test_auth` (every (path, method) needs a token), `test_cors`, `test_isolation` (query counts), `test_no_fast_db_schedule` (daily `sweep`), `test_run_record`, `test_job_service`. Mocks: none beyond the local store for R2 and two `monkeypatch`ed store failures (to prove the retry path). "Nothing left" is checked by reading every row of every table, not by naming tables. **F6 (Medium)** no real E2E on Neon / R2 / Modal for any of the three pieces: the purge on real R2, the retention sweep, the deployed API. Listed as real checks 1-10 in updates.md (~31 Dec). Failure modes and their tests: deleted album still readable or editable (`test_a_deleted_album_is_hidden_from_every_read_and_edit`, `test_people_edits_and_rerun_of_a_deleted_album_are_404`); delete-and-retry beats the quota (`test_the_quota_still_counts_a_deleted_album`, `test_an_album_counted_this_month_waits_for_the_next_month`); purge leaves data (`test_nothing_is_left_on_day_31`, `test_an_account_goes_with_everything_in_it`); half purge (`test_a_failure_part_way_is_finished_by_the_next_sweep`); originals deleted under a queued re-run, W6b F4 (`test_kept_while_a_rerun_accepted_on_day_7_is_queued`); a deleted account's job started and charged (`test_a_queued_album_is_not_started_until_the_account_is_restored`, review M1 `test_a_job_queued_as_the_account_was_deleted_is_not_started`); deploy fails on a missing package (`test_the_image_installs_what_its_code_imports`); flaky id test (SIGHTING-166). |
| 6 Boundary contracts | pass | `ReportIn` `extra="forbid"`, bounds from `Limits` and column widths; `UploadIn.name` bounded (4 x `max_album_name`) and cleaned (`UploadIn` itself predates `extra="forbid"`, unchanged). Config knob -> producer: `retention_days` now has its consumer (`RetentionSweeper`; it was unused before W7); `restore_days` feeds the deleter and `list(deleted=True)`; `max_album_name <= jobs.name` and `max_name <= job_people.label` enforced in `Limits`; `album.months` must be 12 words or the wording file is refused at start. W6b **F4 resolved** (`RetentionSweeper` keeps originals a queued or staging job reads). |
| 7 Documentation | pass | spec.md (R13-R15 status, new-files and modified-files rows, class diagram), tasks.md (T6.7a, T6.8-T6.10, W6c note, T7.1-T7.5), updates.md (three dated entries with Claim -> Evidence tables and the real-check commands), `db_schemas.html` (5 columns, `content_reports`), `classes.html`, `data_flow.html` (three new sections), CHANGES_LOG (4 entries), SIGHTING-166, LEARNINGS (random-id tests). |
| 8 Risk register | pass-with-follow-up | Backwards compatibility: 5 nullable columns added on open (`ut_Migration` in `test_delete.py`, `test_album_name.py`, `test_retention.py`; SQLite; Neon in real check 1); older public jobs without `jobs.name` read as their dates (no backfill). Hot path: the album list gains two correlated min/max subqueries over `photos`: 6.2 ms for 15 albums, 10 of them with 1,000 dated photos (SQLite, measured 2026-12-28), still one query (`ut_QueryCounts`). **R3 (Low)** a job queued in the instant its account is deleted is visible to that deleted account (never started, purged with it): TODO R3. **R4 (Low)** a re-run accepted in the last microseconds of day 7 while the sweep runs could lose its originals (only when `rerun_days == retention_days`). **R5 (Low)** reports are counted then inserted: two parallel requests can pass the 20-a-day bound by one. |

**Review fixes applied (same session):**

| Finding | Severity | Fix | Test |
|---|---|---|---|
| M1: an upload completed while the account is being deleted makes a job with no `deleted_at`; the dispatcher would start and pay for it | Medium | `JobDispatcher.queued` and `QueueWatcher.has_work` leave out jobs whose owner account is deleted (`DELETED_OWNERS`) | `test_delete.py::ut_DeleteAccount::test_a_job_queued_as_the_account_was_deleted_is_not_started` |
| `INPUTS_PREFIX` defined twice | Low | imported from `serving/job_store.py` | suite |
| a test set the private `_release` | Low | builds its own `AlbumDeleter(release_inputs=...)` | `ut_Purge::test_a_lost_inputs_claim_never_stops_the_purge` |

### Part 3 — Verdict

| Area | Verdict |
|---|---|
| W6c delete / restore / purge | **Accept with follow-up** (F6 real purge on R2; R3) |
| T6.7a album name | **Accept** |
| W7 retention, reports | **Accept with follow-up** (F6 real sweep; R4, R5) |
| W7 deploy (T7.3) | **Accept as code ready**; the deploy itself is real check 2-3 |

0 High, 1 Medium open (F6: the real checks, ticketed in updates.md and tasks T6.4b / T6.7c / T6.10 / T7.3-T7.5),
5 Low (R1-R3 in TODO.md, R4-R5 documented here). M1 found and fixed. Nothing blocks; spec-120 stays In Progress until
the real checks pass (owner decision 24: merge after the SIGHTING-160 proof run and a clean review).
