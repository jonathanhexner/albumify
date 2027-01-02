# spec-120 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap stage: **C** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** Implemented 2027-01-02 (merged to main, PR #7). Was In Progress 2026-11-22 (owner approved; W1-W4 done; W5 code done 2026-11-29, real trial pending; W6a code and tests done 2026-12-20, real checks ~31 Dec; W6b code and tests done 2026-12-27, review round fixed 2026-12-27, real checks ~31 Dec; W6c code and tests done 2026-12-28; T6.7a album name done 2026-12-28; W7 code and tests done 2026-12-28, deploy and real checks ~31 Dec; W8 gate v2 debt pass done 2027-01-01: gate 0 FAIL; proof run 2027-01-01: checks 1-4, 6-10 pass, check 5 staging target missed (SIGHTING-172, fixed 2027-01-02: 0.13 s a photo, 1,000 ~2.2 min) and R2 CORS waits for the owner's admin token)



## 2027-01-02 — Merged to main (PR #7): Implemented

Owner decision 36: merged when every check was green.

| Claim | Evidence |
|---|---|
| Full suite | 2459 passed, 0 failed, 71 skipped (1 h 15 min, this PC) |
| Review gate v2 | `scripts/review_gate.py --base main`: 148 modules, 0 FAIL |
| Budapest e2e | 11 passed |
| CI on the PR | fast-tests and web-unit green after two CI fixes (Linux temp path; psutil declared) |
| Real cloud checks 1-10 | pass (see the Proof run entry); staging 0.13 s/photo (SIGHTING-172) |
| Merge | PR #7, merge commit 824a047f |

Open, moved: R2 CORS for direct browser uploads goes with the website upload screen (spec-122); needs the owner's R2 admin token.

## 2027-01-02 — SIGHTING-172 fixed: staging 1.07 -> 0.13 s a photo (check 5 staging now passes)

Branch `fix/172-staging-speed`. Owner decision 37 (fix-then-report). `UploadStager` reads the originals (R2 GET,
decode, both copies) in `READ_WORKERS` = 4 threads, at most 8 ahead, and accepts them one at a time in upload order,
so photo ids, duplicates and skips are as before. A photo whose 768 px input is already staged gets its 2048 px view
copy from a reduced JPEG decode (`staging.draft_for`, DCT scaling only when the result stays >= the copy's size);
the 768 px input always comes from a full decode, byte for byte as before (`STAGING_VERSION` unchanged). R2 client
pool 17 -> 21 connections. HEIC: pillow-heif has no reduced decode, so HEIC is full-decoded as before.
`scripts/public_upload_trial.py --start` picks photos further into a folder.

| Claim | Evidence |
|---|---|
| Staging on Modal (2 CPU): 1.07 -> **0.13 s a photo**; 1,000 photos 17.8 -> **~2.2 min** (target < 15) | the same case as the failing check (200 Slovakia26 originals, already staged, "0 new"), boundary log `job stage_upload`: before `up-20270101-232102-5c1921` 213.7 s for 1,437 MB; after `up-20270102-000136-7ce25f` (photos 201-400, 1,558 MB) **25.9 s** (the whole Modal call with the volume commit 35.2 s; 1,000 = 2.9 min). Job succeeded in 2.3 min: 113 picks, 200 photos, 200 display + 200 view copies, 5 people, 38/38 run_steps |
| New photos (full decode + both copies) are as fast | throwaway Modal function, same image, 2 CPU, the same 200 originals from R2 into an empty input store (nothing written to R2, the volume or the DB): 4 readers **24.3 s** (0.12 s a photo, 200 new); 1 reader 80.6 s |
| 768 px inputs byte-identical to the old path | `tests/serving/test_upload_stager.py::ut_FasterStaging` (8: JPEG 5000x3750 Orientation 6 and HEIC 3000x4000 with camera EXIF, new and staged before; reduced decode only for JPEGs it can shrink; upright copy without EXIF; order under parallel reads; renamed photo whose first name was staged; missing original). Real photos, HEAD's `UploadStager` vs this one on 40 originals (12 HEIC + 12 JPEG Google_Germany, 16 JPEG Slovakia26, 192 MB): same manifest and skips; inputs byte-identical 40/40; view copies of new photos byte-identical 40/40 |
| View copies of photos staged before: same size, orientation, capture time | same 40: 32/40 byte-identical, the 8 Germany 4624x3468 JPEGs decoded at 1/2: same size and EXIF (Orientation, capture time, no GPS), mean difference 1.46 grey levels at most |
| Local speed | the 40 photos from a local store (no network): fresh 13.0 -> 4.1 s, staged before 9.5 -> 2.8 s |
| Tests | `tests/serving tests/public_api tests/control tests/scripts/test_public_upload_trial.py`: **728 passed, 0 failed** (53.5 min on a shared PC) |
| Gate | `python -m scripts.review_gate --base main`: 148 modules, **0 FAIL**, verdict PASS; changed modules pass (warnings in them 5 before, 5 after) |

Cost (Modal `billing report --for today`, UTC 1 Jan): $0.88 before this fix, $0.95 after: **$0.07** for the trial
(200 photos, GPU ~1 min) and the throwaway staging function (2 CPU, ~2 min); day total under the $5 cap. Probe data removed: the trial album `up-20270102-000136-7ce25f` (probe
`probe_closeout`) deleted and purged: R2 200 originals and 746 job files -> 0, its job and upload rows gone.

## 2027-01-01 — Proof run: real checks 1-10 on Neon, R2 and Modal

Branch `lane/120-proof-run`. Owner decisions 22 (spend under $5 a day), 36 (merge by Claude when green), 37
(fix-then-report). Only probe accounts (`probe_w4_trial`, `probe_closeout`, `.invalid` emails) uploaded or were
deleted; Neon holds no real public account (2 probe accounts before the run). The in-process API calls below use the
real `create_app` routes on Neon and R2 with only the sign-in verifier replaced by a local key: no Clerk test user
exists, so the deployed API was checked for health and refusals only (check 3).

| # | Check | Result | Evidence | Cost |
|---|---|---|---|---|
| 1 | Neon parity: `pytest -m needs_neon tests/storage/test_neon_parity.py -k test_public_api_suite_passes_on_postgres` | **pass** | 16.5 min wall (was 118 min): 8 shards, each `passed`, none `failed`; the same code unsharded: 398 passed, 1 skipped (64 min). New columns present on Neon (`jobs.deleted_at/name`, `accounts.deleted_at`, `uploads.name/originals_deleted_at`, `originals_of`, `rerun_of`) | $0 |
| 2 | `CLERK_ISSUER` in secret `albumify-cloud`; deploy | **pass** | keys checked by a throwaway Modal function that returns present/absent only: `DATABASE_URL`, `R2_*` (4), `CLERK_ISSUER` present (`ALBUMIFY_SITE_ORIGINS` absent). `modal deploy -m sim_bench.serving.modal_app` deploys **only** `albumify-curator` (GPU); `albumify-curator-cpu` needs `...modal_app::cpu_app` (comment in `modal_app.py` corrected). Both deployed from `e8ab6c7` + this branch, again after the SIGHTING-171 fix | $0 |
| 3 | API on its public address | **pass** | `https://jonathan-hexner--albumify-api.us-east.modal.run/health` 200 `{"status":"ok"}` (8.9 s cold start); `/v1/me`, `/v1/albums`, `POST /v1/uploads` without a token and `/v1/me` with a bad token: 401 | $0 |
| 4 | SIGHTING-160 50-photo trial (`D:/Budapest2025_Google`) | **pass** | `scripts/public_upload_trial.py --n 50`: job `up-20270101-164912-b947a2` succeeded in 2.4 min (A10); read back `22 Aug 2025`, 20 picks, 50 photos, 50 display + 50 view copies, 3 people, 38/38 run_steps; `/v1/albums/{id}` 200, `/photos?best=all` 50 photos with 50 + 50 signed links (a view link fetched: 200), `/people` 3. SIGHTING-160 resolved | in the total |
| 5 | Staging 1,000 < 15 min; 1,000-photo album < 1 s; R2 CORS | **partly**: album read pass; staging **fail** on big originals; CORS **blocked** | Read, measured in a Modal container in the API's region (1 CPU, Neon round trip 12 ms), probe copy `probe-big-1000` (the trial's rows x20, same R2 keys; dropped after): `/v1/albums/{id}` 0.10 s, `/photos` (Best 30) 0.10 s, `/photos?best=all` 1,000 photos + 2,000 signed links 0.61 s. Staging: 50 photos / 249 MB in 38 s (0.77 s a photo, 1,000 = 12.8 min); 200 photos / 1,437 MB in 224 s (1.12 s, 1,000 = **18.7 min**): SIGHTING-172, fix proposed. CORS: `r2_cors.py` dry run with `ALBUMIFY_SITE_ORIGINS=https://albumify-tester.vercel.app` (the tester app's address, until the website has one) prints the GET/PUT rule; `--apply` needs `R2_ADMIN_ACCESS_KEY_ID` / `R2_ADMIN_SECRET_ACCESS_KEY`, not in `.env`: owner | in the total |
| 6 | Re-run in `minimal` | **pass after a fix** | `POST /v1/albums/{id}/rerun {"style":"minimal"}` 201 -> `up-20270101-231150-ed11a1`, succeeded in 1 min (L4), `/v1/albums` style minimal, `rerun_of` set, 13 picks, 50 + 50 links, `/people` 0; but named `1 Jan 2027` with 0 photos dated: **SIGHTING-171** (minimal had no `extract_geo_metadata`), fixed, redeployed, re-run `up-20270101-231517-38876d`: `22 Aug 2025`, 21/50 dated, 6 scenes | in the total |
| 7 | SIGHTING-164: Neon compute drops to 0 after idle | **pass** | no Neon use from this run for 13 min after the sweep (21:35-21:48 UTC); then a fresh connection took 2.29 s (the next one 0.95 s) and `pg_postmaster_start_time()` was 0.36 s before the first query: the compute had been suspended and started for that connection. SIGHTING-164 resolved (deployed without the 30 s `dispatch`; `watch_queue` runs on a kick, `sweep` and `sweep_queue` daily) | $0 |
| 8 | Delete, 31 days on, sweep, R2 empty | **pass** | `DELETE /v1/albums/{id}` 204 for the trial and its 2 re-runs (404 after, listed under `?deleted=true`); their `jobs.deleted_at` and `uploads.created_at/completed_at` moved 31 days back (probe only, 3 + 3 rows); `modal run -m sim_bench.serving.modal_app::sweep`: retention deleted 100 originals of 2 uploads (the trial's and the Nov W4 probe's), purge removed 3 albums (179 + 104 + 104 job files), 0 held, 0 failed. After: R2 `uploads/<id>/` 0 and `jobs/<id>/` 0 objects for all 3; `jobs`, `uploads`, `photos`, `faces`, `job_people`, `run_steps`, `pipeline_runs` 0 rows each (before: 50 / 179, 0 / 104, 0 / 104 objects) | $0 |
| 9 | Secret scan: deployed side and branch | **pass** | `modal app logs` of `albumify-curator-cpu` (199 lines, 12 h: `public_api`, `stage_upload`, `watch_queue`), `albumify-curator` (1,335 lines) and the `sweep` run: 6 secret values (5 from `.env` + the DB password alone), **0 hits**; `scripts/secret_scan.py --env D:/sim-bench/.env --repo . --since main`: 5 values, **0 hits** | $0 |
| 10 | 200-photo close-out (`D:/Slovakia26`) | **pass** | `--n 200 --probe probe_closeout` (`probe_w4_trial` had used its 3 albums this month): `up-20270101-232102-5c1921` succeeded in 5.2 min; `18-21 Aug 2026`, 95 picks, 30 Best, 200 photos, 200 display + 200 view copies, 5 people, 38/38 run_steps | in the total |

Cloud cost of this run: Modal `modal billing report --for today` (UTC day 1 Jan) **$0.88** in all, of which $0.65 was spent before this run: **~$0.23 for checks 1-10** (GPU: 50 photos A10 97 s, two 50-photo minimal re-runs on L4 ~40 s each, 200 photos 46 s). Neon and R2 within their free tiers. Day total under the $5 cap (decision 22).

**Check 1 setup time (fixed).** Cause: from the PC every Neon round trip is ~0.17 s and a new connection ~2.5 s.
Each test opened 2-3 engines (a new TLS connection each) and re-checked the whole schema (`ControlDB` schema step,
`create_all`, `_migrate_new_columns`: ~25 catalogue queries), 6-54 s of setup per test. Fix, test code only:
`tests/_db.py::SharedPostgres` builds the schema for real once per child session, gives every test one warm engine
and skips the repeated schema checks for it; between tests one `DO` statement ends this run's idle-in-transaction
sessions and truncates (was 3 round trips). Then `test_neon_parity.py` runs the suite as 8 child pytests at once,
each on its own schema (`ALBUMIFY_PARITY_SHARDS`), since the remaining time is the tests' own round trips.

| Claim | Evidence |
|---|---|
| Setup per test: 5-15 s -> 0.5 s (rows only) | profile: `ControlDB` 5.1 s (6 queries + 1 connect) and API tables 8.4 s per test before; `_empty_postgres` 0.48 s after |
| Still correct on Postgres | unsharded child on Neon: 398 passed, 1 skipped (as before); sharded check 1 passed |
| 118 min -> 64 min (one child) -> 16.5 min (8 shards) | check 1 wall time 990 s on a busy shared PC |
| Normal runs unchanged | no `ALBUMIFY_TEST_DATABASE_URL`: the session fixture does nothing; `tests/public_api tests/control` on SQLite 484 passed |
| The migration tests still prove the column adds | they use their own SQLite files; the Neon schema build runs once per child on an empty schema |

Also: `scripts/public_upload_trial.py --probe` (another probe account once one has used its month;
`tests/scripts/test_public_upload_trial.py` 2). Gate: `python -m scripts.review_gate --base main` 140 modules,
**0 FAIL**, 64 WARN. Left: one throwaway schema `test_de92bd25` (17 tables, no connections) on Neon from an earlier
run of unknown origin, not dropped (not known to be this run's).

## 2027-01-01 — Gate v2 debt pass (owner decision 35): gate 0 FAIL before merge

Branch `lane/120-gate-v2-debt`. Every FAIL of `python -m scripts.review_gate --base main` fixed with no behaviour
change (76 -> 0; WARN 70 -> 65; 94 modules after merging spec-120's SIGHTING-167 fix `73f33d3`). [REVIEW.md](REVIEW.html) section "2027-01-01 — Gate v2 debt
pass" holds the findings and the SOLID table; scorecard [scorecard_gate_v2.md](scorecard_gate_v2.md).

| Decision (this pass) | Rule |
|---|---|
| Telemetry | one helper `log_boundary(kind, id)` (`sim_bench/utils/boundary_log.py`): start, end with ms, error by exception type only; the public API logs every request once by middleware (`install_boundary_logging`), and the gate counts that as covering the module's routes |
| Thin steps | `select_best` and `cluster_scenes` are context -> helper `calc()` -> context; logic in `sim_bench/album/best_picker.py` and `scene_clusterer.py` |
| Owner-API import | `run_rows` moved to `sim_bench/serving/` (the writer of those rows); the public API imports no `sim_bench.api` |
| `pipeline.context` leak | reclassified: `PipelineContext` is the albums' data carrier, not engine code; taken out of the engine contract with the reason in `pyproject.toml` (ticket G1 to lift it properly) |

| Claim | Evidence |
|---|---|
| Gate passes on `--base main` | `python -m scripts.review_gate --base main`: after merging the SIGHTING-167 fix: 94 modules, **0 FAIL**, 65 WARN, exit 0 (before: 74 modules, 76 FAIL, 70 WARN) |
| Boundary logs: start, end, error, id; no secrets or photo names | `tests/public_api/test_request_log.py` 5 (token, URL value and exception message absent from every line) |
| Gate accepts an installed request logger for routes only | `tests/scripts/test_review_gate.py::ut_Telemetry::test_routes_are_covered_by_an_installed_request_logger` |
| No behaviour change: `build_image_metrics`, `RunOutput.remap` | old (`HEAD`) vs new on 3000 random contexts and 500 remaps: identical |
| No behaviour change: `select_best` | old vs new step on 1500 random runs (scene and face-subcluster paths, noise, thresholds, near-dup times): selected, near_dup_of, every score map, decisions, progress calls and the config schema identical |
| No behaviour change: `normalize`, `prd_lint` | 2000 random contexts; every `specs/*/spec.md` (121 specs, 275 messages) and the code index (915 classes): identical |
| Full suite | on the merged code (`7669ca3` + the SIGHTING-169 test fix): **2427 passed, 0 failed**, 71 skipped, 138 deselected (`tests/ -q --ignore=tests/face_clustering/e2e_budapest`, 22 min on a shared PC). The run before the fix had 1 failure, `test_pipeline_runner_playwright::test_page_renders_without_error`: reproduced at the base (1 of 2 alone), root cause a fixed 3 s wait against a 6-12 s first render under load, fixed and filed as SIGHTING-169 (resolved). Before the merge: 2415 passed, 0 failed |
| Budapest gate | (`-m budapest tests/face_clustering/e2e_budapest/`): **11 passed** on the merged code (and 11 before the merge). It drives the face-clustering app, which does not run `select_best` / `cluster_scenes`; for those two steps the evidence is the randomized old-vs-new equivalence |

Flake found and fixed on the way: SIGHTING-169 (`tests/test_pipeline_runner_playwright.py`). Follow-ups: G1-G7 in TODO.md (section "spec-120 gate v2"). spec-120 stays In Progress (its real checks, F6).

**Intended CHANGES_LOG entry (for the lead to add):**

```
## 2027-01-01
- [REFACTOR] spec-120 gate v2 debt pass (owner decision 35): 76 gate FAILs -> 0 on --base main, no behaviour change.
  New: sim_bench/utils/boundary_log.py (log_boundary), sim_bench/public_api/request_log.py (request middleware),
  sim_bench/album/best_picker.py + best_picker_config.py (select_best logic), sim_bench/album/scene_clusterer.py
  (cluster_scenes logic), sim_bench/public_api/album_views.py + people_edits.py (album_repo split),
  sim_bench/serving/job_estimate.py + job_files.py (JobService split), sim_bench/pipeline/isolation.py (executor
  isolated-step parent side). Moved: sim_bench/api/database/run_rows.py -> sim_bench/serving/run_rows.py.
  Changed: thin select_best / cluster_scenes steps; Modal functions and serving job handlers wrapped in
  log_boundary; complexity splits in run_output, job_service, album_repo, uploads, limits, wording, curate_job,
  loader, local_renders, album_builder, normalizer, near_duplicates, scene_split, pipeline_service, object_store,
  prd_lint, public_upload_trial, secret_scan, backfill_run_steps; pyproject import contract (pipeline.context out,
  pipeline.isolation in); review gate telemetry accepts install_boundary_logging for routes; CODE_REVIEW_CHECKLIST
  section 9 and docs/architecture/classes.html. Reason: code-review gate v2 before spec-120 merges to main.
```

## 2026-12-28 — Code review of W6c + T6.7a + W7: 0 High, one Medium fixed

[REVIEW.md](REVIEW.html) section 2026-12-28 walks all 8 checklist sections. Found and fixed: **M1** an upload
completed in the instant its account is deleted gets a job without `deleted_at`; the dispatcher would have started
and paid for it. Now `JobDispatcher.queued` and `QueueWatcher.has_work` leave out jobs of deleted accounts. Also
`INPUTS_PREFIX` no longer defined twice, and a test no longer sets a private attribute. Open: F6 (Medium, the real
checks ~31 Dec, listed in the W7 entry below), Lows R1-R3 in TODO.md, R4-R5 documented in REVIEW.md.

| Claim | Evidence |
|---|---|
| M1 fixed | `tests/public_api/test_delete.py::ut_DeleteAccount::test_a_job_queued_as_the_account_was_deleted_is_not_started` |
| Album list cost with the date-name subqueries | 6.2 ms for 15 albums, 10 with 1,000 dated photos (SQLite, measured); still 1 query |
| Full suite (final code) | **2359 passed, 0 failed**, 71 skipped, 138 deselected (`tests/ -q --ignore=tests/face_clustering/e2e_budapest`, 9 min) |

## 2026-12-28 — W7 retention, reports, sweep and API on Modal: code and tests done; deploy ~31 Dec

T7.1, T7.2 done; T7.3 code and config ready (no deploy: Neon quota until ~31 Dec, Modal and R2 not called); T7.4
tests done and the code-side secret scan run; T7.5 was built 2026-12-19 (`a4b7878`) and now also skips deleted
queued jobs.

| Decision (team) | Rule |
|---|---|
| "7 days after upload" | from `uploads.completed_at` (the same start as the re-run window), `created_at` for an upload never completed |
| Kept past 7 days | while the upload's own job, or a re-run reading it (`originals_of`), is queued or staging (W6b review F4) |
| After the sweep | `uploads.originals_deleted_at` set: no re-run offered (`rerun_until` null), a re-run answers 410 |
| One daily job | Modal `sweep`: retention, then the W6c purge (one Neon wake a day); `public_api` has no schedule |
| Who can report | only the album's owner (albums are private), a photo of an album not deleted; 20 reports a day |
| The API's image | `api_image` without torch; `defusedxml` and `orjson` left out (both imported in try/except by Pillow and FastAPI) |

| Claim | Evidence |
|---|---|
| Originals kept on day 6, gone on day 7 exactly and day 8; album copies stay (R14) | `tests/serving/test_retention.py::ut_RetentionSweeper::test_kept_on_day_6_deleted_on_day_8`, `test_exactly_7_days_after_upload` |
| A queued or staging job keeps them (F4) | `test_kept_while_its_own_job_has_not_read_them` (2), `test_kept_while_a_rerun_accepted_on_day_7_is_queued` |
| Never-completed uploads, re-run rows, store errors, swept once | `test_an_upload_never_completed_goes_7_days_after_it_started`, `test_a_reruns_own_upload_row_has_no_originals_to_sweep`, `test_a_store_error_leaves_it_for_the_next_sweep`, `test_a_swept_upload_is_not_listed_again`; `test_due_is_one_query` |
| No re-run once swept | `test_after_the_sweep_the_album_offers_no_rerun` |
| Reports (R15) | `tests/public_api/test_reports.py` 18: own photo kept and cleaned; another's, a missing photo, the owner's runs, a deleted album: 404; empty or 1001 characters 422; 21st in a day 429; deleted account 409; bad bodies refused before any query |
| Every route needs a token | `test_auth.py` (POST /v1/reports added; every (path, method) checked) |
| Images install what the code imports; no torch | `tests/serving/test_modal_images.py` (3) |
| Daily sweep, no clock on the API | `tests/serving/test_no_fast_db_schedule.py::test_the_clean_up_runs_once_a_day_and_the_api_has_no_clock` |
| No secret in the tree or this branch's history | `scripts/secret_scan.py --env D:/sim-bench/.env --repo . --since main`: 5 secret values, **0 hits** (`tests/scripts/test_secret_scan.py` 3: values never printed) |
| Dirs | `tests/public_api tests/serving tests/control tests/scripts`: 719 passed, 0 failed |

**Real checks pending ~31 Dec** (Neon quota reset; owner decision 23; spend within decision 22's $5 a day):

| # | Check | Command / how |
|---|---|---|
| 1 | Neon is back; new columns land (`jobs.deleted_at`, `jobs.name`, `accounts.deleted_at`, `uploads.name`, `uploads.originals_deleted_at`, W6b's three) | `D:/sim-bench/.venv/Scripts/python -m pytest -m needs_neon tests/storage/test_neon_parity.py -k test_public_api_suite_passes_on_postgres` |
| 2 | Add `CLERK_ISSUER` to the Modal secret `albumify-cloud`, then deploy both apps | `modal secret list`; `modal deploy -m sim_bench.serving.modal_app` |
| 3 | API health on its public address | `curl https://<workspace>--albumify-api.modal.run/health` -> `{"status":"ok"}`; any `/v1/*` without a token -> 401 |
| 4 | SIGHTING-160 50-photo trial (W5 T5.6, W6a T6.4b): album, 50 display and 50 view copies, photos and people read back | `D:/sim-bench/.venv/Scripts/python scripts/public_upload_trial.py --src <folder of 50+ photos> --n 50` |
| 5 | W6a T6.4b rest: bucket CORS; staging time per photo scaled to 1,000 (< 15 min); a 1,000-photo album < 1 s | `scripts/r2_cors.py --apply` (needs the website address); `scripts/copy_run_to_account.py` still to write |
| 6 | W6b T6.7c: one re-run of the trial album in `minimal` reads back through `/v1/albums/{id}` and `/people` | `POST /v1/albums/{id}/rerun {"style": "minimal"}` with the probe account's token |
| 7 | T7.5 / SIGHTING-164: Neon compute drops to 0 within ~10 min of the trial ending | Neon console, Monitoring -> Compute |
| 8 | W6c T6.10: delete the trial album, run the sweep with the clock 31 days on, R2 `uploads/<id>/` and `jobs/<id>/` empty | `modal run -m sim_bench.serving.modal_app::sweep` after setting the trial job's `deleted_at` 31 days back in Neon (probe account only) |
| 9 | T7.4: secret scan of the deployed side (Modal logs of `sweep`, `public_api`, `stage_upload`) and again over the branch | `modal app logs albumify-curator-cpu > <file>`, then `scripts/secret_scan.py`-style search of that file; `scripts/secret_scan.py --env D:/sim-bench/.env --since main` |
| 10 | T8.1 close-out: 200 photos from upload to album on the deployed API with one invited account | `scripts/public_upload_trial.py --src <folder> --n 200` |

## 2026-12-28 — T6.7a album name on `jobs`: optional trip name, else named by its dates

Owner decision 25 (2026-12-28): the trip name at upload is optional; empty = the album is named by its dates.

| Decision (team) | Rule |
|---|---|
| Which dates | the first and last capture time over all the album's photos (`photos.taken_at`); "12 Jul 2026", "12-19 Jul 2026", "28 Jul - 3 Aug 2026", "28 Dec 2026 - 3 Jan 2027" |
| Before photos are loaded, or none dated | the job's day ("28 Dec 2026") |
| Name cleaning | the same rule as a person's name (`names.clean_text`); nothing visible = no name; at most `max_album_name` 80, else 422 `album.bad_name` |
| Month names | from the wording file (`album.months`, 12 words), never the machine's locale |
| Older public jobs | no backfill: `jobs.name` NULL reads as their dates (better than "Upload, <date>") |
| Owner app's `albums.name` | still written (the trip name or "Upload, <date>"); the public site never reads it |

| Claim | Evidence |
|---|---|
| Named by dates, every shape | `tests/public_api/test_album_name.py::ut_DatesName::test_named_by_its_dates` (8 cases) |
| Trip name kept, cleaned; empty or invisible = by dates; 80 ok, 81 refused before anything is stored | `ut_TripName` (5 tests + parametrized empties) |
| A re-run copies the name | `ut_TripName::test_a_rerun_keeps_the_name`, `test_a_rerun_of_an_unnamed_album_is_named_by_the_same_dates` |
| Read from `jobs`, no API-table join; still 1 query for the list | `ut_ReadsFromTheJob`, `test_isolation.py::ut_QueryCounts` (list 1, album 2) unchanged and green |
| Name reads back while queued (was HYG-8) | `tests/serving/test_run_record.py::ut_UploadedAlbumReadsBack::test_a_public_albums_name_reads_back_from_creation`; the real worker save then names it by the photos' dates (`test_an_uploaded_album_reads_back_through_the_public_api`) |
| New tests | `test_album_name.py` 27 passed |
| Dirs | `tests/public_api tests/serving tests/control`: 673 passed, 0 failed |

## 2026-12-28 — W6c delete, restore, purge: code and tests done (real R2 purge ~31 Dec)

Owner authorization 2026-12-28 (ROADMAP decisions 21-25: ask once, then build). Built T6.8, T6.9, T6.10 and the W6b
review note. No Neon, Modal or R2 used (Neon quota until ~31 Dec): SQLite and the local folder stores only.

Decisions made by the team (the owner can overrule):

| Decision | Rule |
|---|---|
| Delete twice | the same answer (204), the first deletion time kept |
| Deleting an album being made | 409 `album.busy` (queued too: it has used its quota and is about to run) |
| Deleting the account while an album is being made | allowed; the run finishes and the album stays hidden (spec-122 T0.5); a queued one is never started (the dispatcher skips deleted jobs), and starts if the account is restored |
| Which albums an account restore brings back | the ones hidden with the account (same `deleted_at` as the account); albums deleted before stay deleted |
| A deleted account | signs in (so the website can offer restore), `GET /v1/me` shows `deleted_at` and `restore_until`; uploads, re-runs and consent answer 409 `album.account_deleted` |
| Purge and the quota | an album whose upload counts in this month's quota is held until the month is over, so delete-and-retry never beats the quota |
| Purge and a running album | held (the next sweep tries again); a failure part-way leaves the job row, so the next sweep finishes it |
| What an account purge keeps | the invite (the owner's list) |
| `AccountRepo.delete_everything` | folded into `AlbumDeleter.delete_account` (one place) |
| How the purge removes a run | its own light code (`api/database/run_rows.py`, now also used by `PipelineService.delete_run`): `PipelineService` and `JobService` import torch, and the sweep runs on Modal's small image |
| Content reports of a purged album | removed with it (they name its photos) |

| Claim | Evidence |
|---|---|
| Deleted album hidden from every read, people edit and re-run (R13, W6b note) | `tests/public_api/test_delete.py::ut_DeleteAlbum::test_a_deleted_album_is_hidden_from_every_read_and_edit`, `ut_Routes::test_people_edits_and_rerun_of_a_deleted_album_are_404` (PATCH, merge, not-a-person, rerun, 4 reads: 404) |
| 409 while being made; another user's 404; quota still counts it | `ut_DeleteAlbum::test_an_album_being_made_cannot_be_deleted` (4 statuses), `test_another_users_album_is_not_found_and_unchanged`, `test_the_quota_still_counts_a_deleted_album` |
| Restored on day 29 (and 30), refused on day 31 | `ut_RestoreAlbum::test_restored_on_day_29_as_it_was`, `test_allowed_on_day_30_too_late_on_day_31` |
| Account: albums hidden, a running one finishes hidden, a queued one not started | `ut_DeleteAccount` (5 tests) |
| Purged on day 31 with nothing left in any table or the store | `ut_Purge::test_nothing_is_left_on_day_31` (every row of every job and API table read: none names the job; both stores empty; inputs claim released with the right keys) |
| Purge safety | `ut_Purge::test_an_album_counted_this_month_waits_for_the_next_month`, `test_a_failure_part_way_is_finished_by_the_next_sweep`, `test_a_lost_inputs_claim_never_stops_the_purge`, `test_a_reruns_purge_keeps_the_first_albums_originals`, `test_an_account_goes_with_everything_in_it` |
| HTTP routes and words | `ut_Routes` (4); `test_auth.py` now checks every (path, method) needs a token; `test_cors.py` DELETE allowed |
| Older databases get the columns | `test_delete.py::ut_Migration` (SQLite; Neon in T6.7c) |
| Query counts | `test_isolation.py::ut_QueryCounts` `list_deleted` 1 |
| New tests | `test_delete.py` 33 passed |
| Dirs | `tests/public_api tests/serving tests/control` + `tests/api`: 653 + 99 passed, 0 failed |
| Not ours, found on the way | SIGHTING-166 (flaky owner job-id test: 2-byte suffix), fixed |

Real check left (~31 Dec): purge the trial album on Neon + R2 and list `uploads/<id>/`, `jobs/<id>/` (both empty).

## 2026-12-27 — W6b review round: 3 reviews, every finding in scope fixed

Reviews: `specs/120-public-api-accounts/review_w6b/{rules,fit,hygiene}.md` (0 High; Medium and Low below). No Neon,
Modal or R2 used: SQLite and the local store only. The spec stays In Progress.

| Finding (review) | Fix | Test |
|---|---|---|
| Re-run upload row completed only after the job exists: a crash leaves an uncounted queued job; cleanup path untested (RULE-1, fit L3, hyg M3/M4) | `completed_at` written at insert (`_add_rerun_upload`); on any failure `_discard_rerun` removes the upload row and any job row; `rerun` split into `_rerun_source`, `_add_rerun_upload`, `_discard_rerun` | `test_rerun.py::ut_RerunCrashSafety` (run fails after the job row; step plan fails; a killed process still counts) |
| Double click charges twice; parallel calls pass the last quota slot (fit M3, hyg M2) | a re-run of the same album and style that is queued, staging, running or loading is returned again (no charge); quota and spend checked again after the insert with this row excluded, as `complete()` does | `ut_RerunTwice` (4 statuses; after it finished a new one is made; a parallel one landing meanwhile -> 429, row removed); `ut_RerunRoute::test_a_double_post_makes_one_album` |
| Concurrent merges lose counts; crossed merges end in a 500 (fit M2, hyg M1) | people rows locked during an edit (`with_for_update(of=Person)`, no-op on SQLite); face count counted again from the faces rows; a group merged away meanwhile -> 409 `EditConflict` (`people.changed_meanwhile`), a `StaleDataError` at commit -> the same 409 | `test_people.py::ut_Conflicts` (crossed merges; a row removed between read and commit, SQLite only), `ut_Merge::test_the_face_count_is_counted_from_the_faces`, `ut_Routes::test_a_crossed_merge_and_a_failed_album_are_409`. Real two-session lock on Postgres: not testable here (T6.7c Neon run) |
| An in-place re-load wipes public edits (fit M1, REVIEW F2) | `JobRepo.create` refuses (`EditsWouldBeLost`, logged) to re-queue a public job that has `user_edits`; replay noted as a later idea in T6.7c | `test_people.py::ut_NoReloadOverEdits` (edited public job refused and unchanged; unedited public and owner jobs still re-queue) |
| No size bounds on bodies; `MAX_NAME` and column widths as literals (RULE-2, RULE-3, hyg L1, L8) | `Limits.max_name` 80 (<= the `job_people.label` column) and `max_merge` 100 in `configs/public.yaml`; `RenameIn.name <= 4 x max_name`, `MergeIn.others <= max_merge`, ids and style from `Person.person_id` / `Job.pipeline` column lengths | `ut_Routes::test_oversized_bodies_are_refused_before_any_query`, `ut_Merge::test_too_many_others_is_refused` |
| A name of only invisible / control / bidi-override characters is accepted (hyg L2) | `PublicAlbumRepo.clean_name`: controls and direction overrides removed, a visible character required (zero-width joiners may stay inside a name: emoji sequences) | `ut_Rename::test_an_empty_or_long_name_is_refused_in_the_files_words` (7 cases), `test_any_visible_name_is_stored_as_written` (unicode, emoji sequence, override inside, script) |
| Website cannot show the 7-day window or the styles (fit M4) | `AlbumOut.rerun_until` (null unless re-runnable) and `rerun_styles` (never the album's own), same album query (uploads outer-joined twice); a re-run counts from the first upload | `test_rerun.py::ut_RerunWindow` (4), `ut_RerunRoute::test_rerun_over_http`, album query still 2 (`test_isolation.py`) |
| "Another style" not enforced (fit L4) | owner decision 14: same style -> 422 `rerun.same_style`; failed albums stay 409 (free "try again" with spec-122 W0 T0.4, noted in T6.7b) | `ut_RerunRefused::test_only_another_style`, `test_refusals_over_http` |
| Edits accepted on a failed album; not-a-person twice 404; merge log not undoable (fit L1, L2, L5) | failed album -> 409 `people.album_failed`; marking twice -> 200 with the people, nothing logged again; `moved_faces` = {person id: face ids} and `before` includes the kept person | `ut_NotReady::test_an_album_that_failed_after_loading_answers_409` (3 edits), `ut_NotAPerson`, `ut_Routes::test_marking_twice_answers_200_with_the_people`, `ut_Merge::test_the_log_tells_which_faces_came_from_whom` |
| Query counts not enforced for merge, not-a-person, re-run read (hyg M6, RULE-8) | limits added | `test_isolation.py::ut_QueryCounts` (merge 6, merge of two 6, not_a_person 3, rename 3), `test_the_rerun_lookup_is_one_query` |
| Missing edge tests (hyg L3, L4) | added | name exactly max / one over, unicode, script stored as text, same name logs nothing, every group not-a-person (repo and HTTP), photo quota exactly at the limit, one original gone, upload never completed |
| Weak CORS test; one-transaction test only before `s.add`; private `_clock` set (hyg L5, RULE-6, RULE-5) | real `OPTIONS` preflight on the rename path; the user_edits row fails at flush and at commit; `make_world(clock=)` | `ut_Routes::test_patch_is_allowed_from_the_website`, `ut_OneTransaction::test_the_log_row_failing_at_flush_or_commit_changes_nothing` (2) |
| Missing type hints (RULE-4) | `_run(inputs: RunInputs)`, `_default_spec() -> RunSpec`, `_spec_for(pipeline) -> RunSpec` | ruff F clean |
| `rerun.originals_gone` says "upload them again" after decision 19 removed it from `errors.upload` (RULE-7) | kept on purpose: here the originals really are gone, so uploading again is the only way | wording tests unchanged |
| Retention sweep vs a queued re-run (fit M5, hyg M5); deleted albums (fit L6) | notes in T7.1 (keep originals a queued re-run needs) and W6c (re-run and edits 404 for a deleted album) | not code yet |

Not done (outside this pass): `_now()` defined 5 times and the object-key helper (hyg L6), `album_repo.py` size
(597 LOC; REVIEW F1), a re-run reusing the album name (hyg L9, waits for T6.7a). Website R10 "who is in each photo"
(fit M6) has no read yet: it is spec-122 W0 work; T6.7c notes the `not_a_person` filter it must apply.

New wording keys: `people.merge_too_many`, `people.album_failed`, `people.changed_meanwhile`, `rerun.same_style`.

| Claim | Evidence |
|---|---|
| New and changed tests | `test_people.py` 60 (was 30), `test_rerun.py` 39 (was 19), `test_isolation.py` 19 (+4): all passed |
| Dirs | `tests/public_api tests/serving tests/control`: 580 passed, 0 failed (after one key-order fix in `wording.KEYS`) |
| Full suite | 2226 passed, 0 failed, 71 skipped, 138 deselected (`tests/ -q --ignore=tests/face_clustering/e2e_budapest`, 9 min 24 s) |

## 2026-12-27 — W6b people edits and re-run: code and tests done

Owner approval: plan 2026-12-19, "go ahead with people edits" 2026-12-27. Built T6.5, T6.6, T6.7, T6.7b; T6.7a
(album name onto `jobs`) waits for the trip-name decision. No Neon, Modal or R2 used (free quota until ~31 Dec):
SQLite and the local store only.

Decisions made by the team (the owner can overrule):

| Decision | Rule |
|---|---|
| Edits on an album being made | 409, as the reads; a failed album has no people, so an edit is 404 |
| A group marked "not a person" | left out of `people` and of every later edit (404); its rows stay for a later undo |
| Merge | face counts summed, samples united (its own first), its name or else the first named other's; the log keeps each person's state before |
| Each edit's answer | the album's people after the edit (one more read) |
| Re-run styles | `rerun_styles: [default, minimal]` in `configs/public.yaml` = pipelines of `configs/pipeline.yaml` (no "style" existed; the legacy mediapipe pipeline is not offered) |
| Which albums can be re-run | succeeded only (a failed album: 409); 410 when the first upload is past `rerun_days` (7) or its originals are gone; 422 for another style |
| How quota and spend count it | a new `uploads` row with `originals_of` = the first upload, counted like any upload; the stager reads `uploads/<originals_of>/` and writes the re-run's own view copies |
| A re-run's album name | the name of the album it re-runs |
| New words | `configs/wording/en.yaml` sections `people` (bad_name, merge_none, merge_self, cannot_merge) and `rerun` (not_finished, originals_gone, unknown_style) |

| Claim | Evidence |
|---|---|
| Rename, merge, not a person change the rows and log a `user_edits` row in one transaction | `tests/public_api/test_people.py::ut_Rename`, `ut_Merge`, `ut_NotAPerson`, `ut_OneTransaction` (a failed log write leaves nothing changed) |
| Merge counts and samples right | `test_people.py::ut_Merge::test_faces_move_counts_add_up_and_the_others_are_gone` (5+2+1 = 8 faces, 7 photos, faces all moved, others deleted) |
| "Not a person" hidden from reads (R11) | `test_people.py::ut_NotAPerson::test_a_marked_group_is_left_out_of_people`, `ut_Routes::test_merge_and_not_a_person_answer_with_the_people` |
| Another user's album or person 404 (R4) | `test_people.py::ut_Ownership`, `ut_Routes::test_another_user_gets_404_and_a_running_album_409`; `test_rerun.py::ut_RerunRefused::test_another_users_album_is_not_found`, `ut_RerunRoute::test_refusals_over_http` |
| Re-run = new album from the same inputs | `test_rerun.py::ut_Rerun` (job `rerun_of`, pipeline, fixed spec, planned steps; staging reads the first upload's real JPEGs, writes its own view copies) |
| Quota, spend, 7 days | `test_rerun.py::ut_RerunRefused::test_quota_counts_reruns`, `test_the_spend_cap_holds`, `test_refused_after_7_days` (exactly 7 days allowed) |
| Older databases get the columns | `test_people.py::ut_Migration` (SQLite; Neon in T6.7c) |
| New tests | `test_people.py` 30, `test_rerun.py` 19: 49 passed |
| Dirs | `tests/public_api tests/serving tests/control`: 526 passed, 0 failed |
| Full suite | 2172 passed, 0 failed, 71 skipped, 138 deselected (`tests/ -x --ignore=tests/face_clustering/e2e_budapest`, 12 min) |
| Review | [REVIEW.md](REVIEW.html) W6b: 0 High, 3 Medium (loader re-load contract, no real E2E yet, retention sweep vs a queued re-run), 2 Low; follow-ups T6.7c, T7.1 note |

Open for the owner: allow re-running a failed album? offer `minimal`? (F5). Real checks: T6.7c, ~31 Dec.

## 2026-12-27 — Wording decided by the team; AI wording parked after launch

The owner left the 14 texts to the team (ROADMAP decision 19). Changed after the drawn-screen review
(`reports/2026-12-26_wording_mock/wording_mock.html`): `errors.upload` "Please upload them again." -> "Please try again." (it
also fires when the GPU run fails to start, `upload_stager.py`), `left_out.not_selected` "top picks" -> "best picks".
The owner's AI-wording idea is decision 20, after launch.

| Claim | Evidence |
|---|---|
| Texts changed in one file only | `configs/wording/en.yaml`; tests updated to pin the new words |
| Nothing else broke | `tests/public_api` + `tests/serving/test_upload_stager.py`: 202 passed, 0 failed |

## 2026-12-25 — Wording file: review round (3 reviewers, 0 High)

Reviewers: project rules (RULE), owner intent (FIT), hygiene and tests (HYG). 0 High, 7 Medium (3 of them outside the agreed scope), 23 Low. Every finding
inside the agreed scope is fixed; the ones outside it go to the owner (below). Review page:
`reports/2026-12-25_wording_review/review.html`.

| # | Finding | Fix | Evidence |
|---|---|---|---|
| 1 | HYG-1/2: `{n:x}`, `{n:>3}`, `{n!r}`, `{n[0]}`, `{n.real}` passed or crashed with the wrong error | only a plain `{n}` is accepted, checked before formatting | `test_a_near_duplicate_text_must_use_a_plain_n` (12 cases) |
| 2 | HYG-3 / FIT-10: `{...}` in any other text would show to users | refused in every text but `picked.near_dup` | `test_a_brace_in_any_other_text_stops_the_load` |
| 3 | HYG-4: a key written twice silently kept the last | loader refuses repeated keys | `test_a_key_written_twice_stops_the_load` |
| 4 | FIT-7: only `en.yaml` was ever checked | `languages()`; a test loads every file in `configs/wording/` | `test_every_language_file_loads` |
| 5 | RULE-3: "stops the API at start" was not tested | `create_app(wording=...)`; a broken default file raises in `create_app` | `test_a_broken_file_stops_the_api_at_start` |
| 6 | FIT-13: the no-text-in-code scan covered one file | scans every `sim_bench/public_api/*.py` (found one comment in `schemas.py`, fixed) | `test_no_user_text_is_left_in_the_public_api_code` |
| 7 | HYG-5: wrong value types and file shapes untested | int, None, list, dict values; list file; list section | `test_an_empty_or_non_text_value_stops_the_load`, `test_a_file_of_the_wrong_shape_stops_the_load` |
| 8 | RULE-1, RULE-2, HYG-6: docs still named the old functions | `data_flow.html`, `tasks.md` T6.2 updated | grep: no `pick_reason` / `public_error` left in docs or code |
| 9 | Lows: hints, logger, line length, missing-path message, test copy of the English pattern, header for translators | done | `wording.py` 100% covered |

**Outside the agreed scope, for the owner:** about 20 other messages a user can see are still English in code:
upload refusals (`uploads.py`), monthly limit and spend messages (`limits.py`), invite-only and face-grouping consent
(`app.py`), and the 409/422 album messages. Choosing a language per user is not built (one `Wording` per app).

| Claim | Evidence |
|---|---|
| Same words as before | old and new rules compared over 100 reason cases, 6 statuses, 5 failure codes: 0 differences (FIT reviewer); `test_album_reads.py` passing |
| Full suite | 2118 passed, 0 failed, 71 skipped (was 2084; +34 wording tests) |
| `wording.py` coverage | 100% (94 statements) |

## 2026-12-25 — User-facing texts moved into a wording file

Owner on 2026-12-25: the wording must live in its own file so more can be added later, not inside the code. Every
reason and error text that `PublicAlbumRepo` returns now comes from `configs/wording/en.yaml`, through
`sim_bench/public_api/wording.py`. A new language is a new file with the same keys. The texts are the same as before;
which photo fact picks which text stays in code. A broken wording file stops the API at start
(`create_app` loads it). The API's host must ship `configs/wording/` next to `configs/public.yaml`; it has no
deploy file yet, so that is checked when the API is first deployed (W7).
The texts are still waiting for the owner's approval (documents page, card 1); an approved change is now an edit to
the file only.

| Claim | Evidence |
|---|---|
| Same words in every answer | `tests/public_api/test_album_reads.py` unchanged expectations, passing |
| Every situation has a text | `tests/public_api/test_wording.py::ut_ProductionWording::test_every_situation_has_its_text` |
| No user text left in the album code | `test_wording.py::ut_ProductionWording::test_no_user_text_is_left_in_the_album_code` |
| A broken file is refused | `test_wording.py::ut_BrokenWording` (missing, empty, repeated, unknown key or section, not text, bad or stray `{n}`, no file) |
| A broken file stops the API at start | `test_wording.py::ut_BrokenWording::test_a_broken_file_stops_the_api_at_start` |
| Every language file is checked | `test_wording.py::ut_ProductionWording::test_every_language_file_loads` |
| Reviewed | 3 code reviewers (rules, owner intent, hygiene/tests): 0 High; fixes in the round below |

## 2026-12-20 — W6a fix round 3 (round-2 reviews: one hygiene Medium, Lows)

| # | Finding | Fix | Evidence |
|---|---|---|---|
| 1 | HYG-8: the album name still comes from the API tables | **kept, documented** (moving it is not trivially safe: `RunRecords.create` writes the name only to `albums`, and older jobs would need a backfill on Neon). Named as the one known exception in `album_repo.py`'s docstring; follow-up **T6.7a** in tasks.md (move onto `jobs` with the trip-name decision) | `tests/serving/test_run_record.py::ut_UploadedAlbumReadsBack::test_a_public_albums_name_reads_back_from_creation` (name reads back while the album is still queued, from `album()` and `list()`) |
| 2 | RULE2-2: r2_cors env order | `load_env()` before `load_limits()` (no override); debug log when python-dotenv is missing; `print` kept only for the JSON rule (commented) | `test_cors.py::ut_BucketRule::test_dry_run_changes_nothing` (stubs `load_env`, so a machine's `.env` never enters a test) |
| 3 | RULE2-3 / HYG2-1: packages imported each other; substring match | `control.jobs.STAGE_UPLOAD` and `NO_READABLE_PHOTO = "stage_upload:no_photo"` (a `failed_step` code); the stager raises `NoReadablePhoto` and records the code; `public_error(failed_step)` maps codes only; `public_api` no longer imports `serving.upload_stager`, nor the stager `public_api` | `test_upload_stager.py::ut_LaunchUploadJob::test_a_failure_fails_the_job_with_a_plain_reason` (code + public text), `test_album_reads.py::...::test_the_stored_error_text_never_reaches_the_site` |
| 4 | RULE2-4 / HYG2-6: lazy import for `view_edge` | `view_edge` keyword-required; tests pass `load_limits().view_edge` (production 2048) | `test_upload_stager.py` (27) |
| 5 | RULE2-6 | developer step error from `run_steps.FAILED` on the status alone | `test_album_reads.py::ut_Developer::test_a_step_error_is_told_in_fixed_words` |
| 6 | RULE2-7 / PRD2-4: no-EXIF copy could be sideways | the copy's pixels are turned by the Orientation when it still reads (read only, never rewritten); left as stored when even that fails. **Remaining edge case:** a copy written without EXIF loses its capture time (the 768 px input and `photos.taken_at` keep it, so the website still shows the time) | `test_upload_stager.py::ut_ViewCopies::test_an_exif_that_reads_but_cannot_be_rewritten_gives_an_upright_copy` (4000x3000, Orientation 6 -> 1536x2048, no EXIF); `test_a_damaged_exif_costs_only_the_exif` |
| 7 | RULE2-5: types | `r2_client -> BaseClient`; `used: Set[str]` | code |
| 8 | RULE2-1: long `calc` | `UploadStager._stage_one` returns a `_Staged` (key, id, size, 768 px bytes, view bytes) or None | `test_upload_stager.py` (27) |
| 9 | HYG2-2/3/5/7/8 | `_discard_partial_results` from `DISPLAY_DIR`/`FACES_DIR`/`VIEW_DIR`; dead `LocalRenders.render_crop` removed; same-name test now 3 x `IMG_0001` + `IMG_0001_2` (4 ids, 4 copies); lines over 120 wrapped in the W6a files (ruff E501 clean; two lost line continuations repaired); `test_accounts`, `test_limits`, `test_uploads` use `conftest.public_app` (`test_auth` keeps its own verifier fixture); `r2_signer` built from `r2_client`; ruff-removed 10 unused imports | ruff `E501,F` on the W6a files: 0 |
| 10 | PRD2-1..3, PRD2-5: plan text | tasks.md T6.1b (`open_photo`; `downsample_bytes`/`pixel_size` removed; `view_edge` required), T6.1c (`best_default`, `max_per_moment`, `cors_max_age_s`; `site_origins: []`, `$ALBUMIFY_SITE_ORIGINS`), T6.3b (GET/POST; PATCH with T6.7, DELETE with T6.9), T6.4b (set the address, apply the bucket rule); spec.md staging, upload_stager, app (`AlbumOut.name`), limits and public.yaml rows | `prd_lint` below |

| Claim | Evidence |
|---|---|
| Changed test files green | `test_upload_stager.py` 27, `test_run_record.py` 9, `test_album_reads.py` 39, `test_cors.py` 14; `tests/public_api` + stager + run record + renders + job service: 219 passed |
| Full suite | `tests/` (default markers): **2084 passed, 0 failed**, 71 skipped |
| Spec format holds | `scripts/prd_lint.py specs/120-public-api-accounts/spec.md --render`: 0 errors |

## 2026-12-20 — W6a fix round after three code reviews (rules, matches-PRD, hygiene)

No High findings. Every Medium and Low finding fixed; the full suite is green (SIGHTING-090 fixed at its root).

| # | Finding | Fix | Evidence |
|---|---|---|---|
| 1 | Internal error text reached the site (`AlbumOut.error`, developer `steps[].error`) | `public_error(failed_step, error)`: fixed words by the failed step (stage_upload / no readable photo / other); developer step error = "This step failed"; the stored text stays in the DB and logs | `test_album_reads.py::ut_Progress::test_the_stored_error_text_never_reaches_the_site`, `ut_Developer::test_a_step_error_is_told_in_fixed_words`, `test_upload_stager.py::...::test_a_view_copy_write_error_fails_the_job` (pin now on the public text) |
| 2 | Any `ValueError` became 422 | `BadBestSize(ValueError)` from the size check, caught alone; anything else 500 | `test_album_reads.py::ut_BestSizes::test_another_size_is_422` |
| 3 | Rows read by position | labelled columns (`.label`, `row.<name>`); developer scores from one `SCORES` tuple | the 39 read tests |
| 4 | `DEFAULT_BEST` hard-coded | `Limits.best_default` (30), checked to be one of `best_sizes` | `test_limits.py::test_best_default_must_be_an_offered_size`, `test_default_is_the_configured_best_default` |
| 5 | View-copy cap a magic global, untested | `object_store.MAX_QUEUED_UPLOADS` beside `UPLOAD_WORKERS`; `UploadStager(max_queued=)` | `test_upload_stager.py::ut_ViewCopies::test_queued_view_copies_are_capped` (slow fake store: at most 3 in flight with cap 3) |
| 6 | `MAX_PER_MOMENT` duplicated `AlbumTiers`' default | `Limits.max_per_moment` (2) feeds `AlbumTiers(max_per_scene=)` | `test_limits.py::test_the_config_holds_the_owner_decisions` |
| 7 | Status literals | `QUEUED/STAGING/RUNNING/LOADING/SUCCEEDED/FAILED`, `TERMINAL`, `run_steps.COMPLETED` imported; `DONE` | `test_album_reads.py::ut_Progress::test_every_job_status_has_a_state` (`STATES` keys == `TRANSITIONS` keys) |
| 8 | Dead code | removed `LocalRenders.render_display`, `staging.downsample_bytes`, `staging.pixel_size` (no callers); docstring fixed | grep: no callers; suite green |
| 9 | De-duplicated ids could collide | `unused_stem` loops until unused; only accepted files take a name | `test_an_uploaded_name_that_looks_de_duplicated_never_collides`, `test_a_skipped_file_does_not_use_up_a_name` |
| 10 | GPS stripping could cost the photo | `_without_gps` in its own try: on failure the copy has no EXIF (never the location), warning logged; face crops fall back to the stored orientation | `test_upload_stager.py::...::test_a_damaged_exif_costs_only_the_exif`, `test_local_renders.py::...::test_a_damaged_exif_costs_only_the_exif` |
| 11 | R2 pool one short | `r2_client` pool `UPLOAD_WORKERS + 1` | code |
| 12 | Lazy app state without a lock | read repo made in `create_app`; R2 signer and upload service through `_lazy` under a lock | suite |
| 13 | localhost in the production yaml | `site_origins: []`; `$ALBUMIFY_SITE_ORIGINS` for development; regex example anchored to the team scope | `test_cors.py::test_production_config_names_no_origin`, `test_the_environment_sets_the_origins`, `test_origin_regex_for_preview_addresses_is_anchored_to_the_team` |
| 14 | Type hints missing | added (app helpers, `.of()`, repo query helpers, r2_cors, `DeveloperPhoto` lists) | code |
| 15 | `n_kept += bool` | explicit `if` | code |
| 16 | `AlbumOut.title` (brief: `name`) | `name` (`AlbumView.name` too) | `test_the_list_has_no_progress` asserts `name`, no `title` |
| 17 | Trial passed without copies | `read_back` needs `n_display == n_view == len(photos)` | code (runs ~31 Dec) |
| 18 | Hygiene | `view_edge` default from `Limits`; `DISPLAY_DIR`/`VIEW_DIR`/`FACES_DIR` + `ResultsLoader._listed`; shared `r2_client` (app + `r2_cors.py`); one `cors_max_age_s` for API and bucket; CORS GET + POST only until W6b/W6c; `PhotoOut.of`, `PersonOut.of`; clock vs signature time noted in `_signer`; `r2_signer` + `public_app` in `tests/public_api/conftest.py`; trial `read_back` tidied | `test_cors.py` (14 passed) |
| 19 | Set-aside wording | "Set aside: looks like a screenshot, document or download" (**assumed, owner may overrule**); "Left out before choosing" and "Left out" kept | `test_every_photo_has_a_reason` |
| 20 | SIGHTING-090 | `configure_logger = False` in `test_orm_models_in_sync_with_alembic.py` and `test_alembic_baseline.py` (same flaw); guard `tests/architecture/test_alembic_keeps_loggers.py` (2) | full suite below: both log tests pass |

| Claim | Evidence |
|---|---|
| Changed test files green | `test_album_reads.py` 39, `test_cors.py` 14, `test_limits.py` 15, `test_isolation.py` 15, `test_upload_stager.py` 26, `test_local_renders.py` 10, `test_alembic_keeps_loggers.py` 2: all passed |
| Requested sets | `tests/public_api tests/serving tests/control tests/storage tests/scripts tests/architecture tests/api/test_jobs_router.py tests/serving/test_worker_persister.py`: 653 passed, 0 failed |
| Full suite | `tests/` (default markers): **2082 passed, 0 failed**, 71 skipped (was 2066 passed, 2 failed) |
| Spec format holds | `scripts/prd_lint.py specs/120-public-api-accounts/spec.md --render`: 0 errors |

## 2026-12-20 — W6a built: album reads, view copies, signed links (code + tests; real checks ~31 Dec)

T6.1-T6.4 and T6.4c done on `spec/120-public-api-accounts` (commits `bcdab4d`, `cf21d28`, `dea9129`, docs commit after).
Every photo gets a GPS-free 768 px display copy; staging makes a GPS-free 2048 px view copy from the same decode;
`PublicAlbumRepo` reads the job tables (owner in the data query, at most 2 queries); five read routes, usage on
`/v1/me`, 1-hour signed links, CORS. Nothing touched Neon or Modal (Neon quota exhausted until ~31 Dec).

| Claim | Evidence |
|---|---|
| Every photo has a display copy, location removed, Orientation and capture time kept | `tests/control/test_local_renders.py` (9 passed): `test_every_photo_gets_a_display_copy`, `test_display_copy_has_no_gps` |
| View copy: 2048 px, no GPS, Orientation 6 and capture time kept, never enlarged, HEIC too; 768 px input bytes unchanged | `tests/serving/test_upload_stager.py::ut_ViewCopies` (6 passed), file 22 passed |
| A failed view-copy upload fails the job before the GPU run | `tests/serving/test_upload_stager.py::ut_ViewCopies::test_a_view_copy_write_error_fails_the_job` |
| `photos.view_key` recorded from the `view/` listing | `tests/control/test_loader_builder.py::ut_ResultsLoader::test_view_keys_recorded` |
| Settings hold the owner's decisions | `tests/public_api/test_limits.py::test_the_config_holds_the_owner_decisions` (extended) |
| Best 5/10/20/30/50 follow `AlbumTiers`; short; all order; 422; reasons; 409 while running; failed = empty; progress; people thumbnails and small groups; developer data; signed expiring links; usage; 404 for others | `tests/public_api/test_album_reads.py` (36 passed) |
| Isolation and query counts on the job tables (list 1; album, photos, people, developer, rename at most 2; a 1,000-photo `all` is 1 query) | `tests/public_api/test_isolation.py` (15 passed) |
| CORS: the site origin only, API methods only, regex for previews; bucket rule (moto) | `tests/public_api/test_cors.py` (11 passed) |
| Every route needs a valid token | `tests/public_api/test_auth.py` (21 passed, the 5 album routes added) |
| An uploaded album reads back on the job tables | `tests/serving/test_run_record.py` (8 passed) |
| Nothing else broke | `tests/public_api tests/serving tests/control tests/storage tests/scripts tests/api/test_jobs_router.py tests/serving/test_worker_persister.py`: 501 passed, 0 failed (baseline before W6a: 435 passed for the same set less `tests/scripts`); full suite `tests/` (default markers): 2066 passed, 2 failed, 71 skipped. Both failures (`test_limits.py::ut_SpendCap::test_spend_cap_and_alert`, `test_queue_watcher.py::ut_QueueKick::test_a_modal_failure_never_reaches_the_caller`) pass alone and fail only after `tests/architecture/test_orm_models_in_sync_with_alembic.py`, also on `4d01093` before W6a: Alembic's `fileConfig` disables every existing logger, so `caplog` sees nothing. Root cause and a one-line fix (checked, not applied) on SIGHTING-090 |
| Signing cost (local, no network) | 2,000 `presigned_get` 0.52 s; `GET /photos?best=all` on 1,000 photos 0.55 s on SQLite (Best 30: 0.03 s) |
| Spec format holds | `scripts/prd_lint.py specs/120-public-api-accounts/spec.md --render`: 0 errors, 1 warning (page 10,695 px) |

**Deviations (smallest correct thing; reasons):**
- `staging.open_photo(data)` added beside `downsample_image`: opening HEIC needs pillow-heif registered first, and the
  stager must open each original once.
- HEIC view copies carry Orientation 1, not the file's EXIF value: pillow-heif hands the pixels over already turned
  (the turn lives in the HEIF container) and reports 1, so the copy shows upright, exactly like its 768 px input. JPEGs
  keep their Orientation tag.
- View-copy PUTs wait when 64 (4 x `UPLOAD_WORKERS`) are queued, so a slow R2 cannot hold ~0.8 GB in the 4 GB stager.
- `rename_person` now writes `job_people.label` (what `people()` reads); W6b still adds its route and `user_edits` log.
- `developer` for a failed album answers `{photos: [], steps: []}` (the "empty" rule; the album's `progress` already
  shows which step failed).
- `n_scenes` counts moments (`scene_id >= 0`) in the answer; a photo in no moment is not a moment
  (`TierResult.n_scenes` would count it as its own).
- Fixed left-out texts for the statuses the task did not word: `set_aside` "Set aside: looks like a screenshot or
  document", removed before the album (status None) "Left out before choosing", anything else "Left out".
  (Fix round: set aside is now "... screenshot, document or download".)
- `all` lists every photo row, including photos removed before the album (they now have display copies too).
- `create_app` also takes `clock` (links' expiry and the usage month in tests).
- `scripts/r2_cors.py` uses the S3 API (`put_bucket_cors`) with an R2 admin token's key pair
  (`R2_ADMIN_ACCESS_KEY_ID` / `R2_ADMIN_SECRET_ACCESS_KEY`); `.env` is read only with `--apply`. A bucket rule
  cannot hold `site_origin_regex`, so it is reported and left out.
- `tests/serving/test_run_record.py` now asserts the job tables' truth (6 photos, 2 picks, 2 people from the fake
  album); its old numbers (1 pick, 1 person) came from a second, smaller fake that only fed the API tables.

**Left for ~31 Dec (T6.4b, unticked; and T6.1's owner run):**
1. `modal deploy` both apps (`albumify-curator`, `albumify-curator-cpu`; the CPU app was stopped 2026-12-18).
2. `scripts/r2_cors.py --apply` with the admin token, after the website address is known (today `http://localhost:3000`).
3. The public API locally against Neon and R2; the 50-photo trial (`scripts/public_upload_trial.py`) must find 50
   display and 50 view copies in R2 (the trial logs both counts now) and every route must read back.
4. Staging time per photo measured and scaled to 1,000 (target under 15 min).
5. Write `scripts/copy_run_to_account.py` (not built yet: it needs Neon to check) and time a 1,000-photo album on a
   probe account, signing included (target under 1 s; risk: signing alone took 0.52 s here, so if it misses, sign
   only the Best N page or reuse one SigV4 signing key per request).
6. `test_public_api_suite_passes_on_postgres` on Neon.
7. One owner Albumify run (Results shows every photo; the owner app reads Neon).

## 2026-12-20 — Owner: W6a approved; save and share at launch

Owner replies on the documents page (https://claude.ai/artifact/JeS9JynBCcwGoxu5CVRwqh, saved 2026-12-20 00:17 UTC):
W6a brief **approved**; save and share question: **save and share links** (not the recommendation of save only).
Recorded as ROADMAP decisions 17 (2048 px view) and 18 (save and share); spec-120's "share links" non-goal removed.
Share links get their own plan (`/prd`) and three-reviewer check before any code; W6a starts now.

| Claim | Evidence |
|---|---|
| W6a approved | documents page `replies/w6a` = approve |
| Save and share chosen | documents page `replies/save` = save_share |

## 2026-12-20 — W6a re-planned after review round 1 (2048 px view; buildable without guessing)

Owner choice B (tap opens a 2048 px copy; originals still go after 7 days) and nine agent reviews (three user agents
on the website design, three on the launch architecture, three on the W6a brief; summary page
`D:\sim-bench-117\reports\2026-12-20_launch_review\review.html`). W6a rewritten from the engineer's 28 findings:
view copies made at staging, decoded once, uploaded in parallel, a failed upload fails the job; location removed from
every copy a user sees; one wording rule for true reasons; exact response shapes, progress, usage, people thumbnails;
CORS with a list of origins; settings fields; tests renamed to files that exist; fixture rebuild; real checks.
Team decisions logged (owner may overrule): GPS removed from display copies too; W6a adds no deleted / not-a-person
filters (W6b, W6c add them); phases and time-left text belong to the website. Size 3.5 → ~5.5 days.

| Claim | Evidence |
|---|---|
| Spec format holds | `scripts/prd_lint.py specs/120-public-api-accounts/spec.md --render` (see CHANGES_LOG 2026-12-20) |
| The plan matches the code | engineer review `D:\sim-bench-117\reports\2026-12-20_launch_review\w6a_brief_review\review_engineer.md`: every finding folded into T6.1-T6.4c |

## 2026-12-19 — W6 plan approved with the owner's answers (sign-off page)

Owner answers, read back from the [sign-off page](https://claude.ai/artifact/HHYJTTZM41XviPrk2ei2ja) (Q1-Q3, saved
2026-12-18 23:34-23:36 UTC) and confirmed in session ("sounds okay": 30 days, the user restores): Q1 approved with a
change, delete keeps a copy for 30 days that the user can restore, then the daily sweep purges it; Q2 D5 overruled,
Best 5, 10, 20, 30 or 50 (one button each, default 30) on spec-118's ranking; Q3 re-run with another style at launch.
R11, R12 and R13 reworded (still 15 rows); W6b gains re-run (T6.7b, ~3 days), W6c becomes hide, restore, purge
(~3 days). W6 is now ~9 days (was 7.5).

| Claim | Evidence |
|---|---|
| Spec format holds | `scripts/prd_lint.py specs/120-public-api-accounts/spec.md --render`: see CHANGES_LOG 2026-12-19 |
| Re-run can reuse the inputs | the owner API already re-runs with `rerun_of` (`serving/job_service.py:131-135`, `:239`) |

## 2026-12-19 — W6 re-planned (step 1.3): owner decisions D3, D4, roadmap 13 and 16

Owner answers (status page, 2026-12-18): D3 "core" (rename, merge, "not a person" at launch; split, move a photo
and undo after), D4 display copies for every photo. Roadmap 13 (developer view for anyone) and 16 (small groups
shown) join W6; 14 (re-run) stays out unless the owner asks. R12 "rename only" is reversed; R2 + R3 merged (both
done) to keep 15 rows; new R10 (display copies + signed links); R11 and R13 rewritten. W6 split into W6a reads and
links, W6b edits, W6c delete (~7.5 days, as planned). Design choice: public reads and edits move to the job's own
tables (`photos`, `faces`, `job_people`), which already carry display and crop keys, capture time, canonical scene,
reasons and per-face people. Best 30 = spec-118 `AlbumTiers` (spec-118 W2 moved here). Approved 2026-12-19
with changes (entry above).

| Claim | Evidence |
|---|---|
| Spec format holds | `scripts/prd_lint.py specs/120-public-api-accounts/spec.md --render`: 0 errors, 1 warning (page 9,544 px: the PRD covers W1-W7) |
| Plan grounded in the code | display copies picks-only at `control/local_renders.py:78-90`; per-face `faces.person_id`, `job_people`, `user_edits` in `control/models.py`; `JobService.delete_job` refuses unfinished jobs and leaves `uploads/` and Modal inputs |

## 2026-12-18/19 — SIGHTING-164: the 30 s dispatcher used up Neon's free quota; queue now started by events

The W5 real trial (step 1.2) could not connect: Neon "exceeded the quota" (110.56 of 100 CU-hrs since 1 Dec, compute
flat at 0.25 CU). Cause: `dispatch` ran every 30 s from 28 Nov and Neon only suspends after 5 min idle, so it never
slept. `albumify-curator-cpu` stopped 2026-12-18 14:56. Owner approved option D of the
[queue design page](https://claude.ai/artifact/X7XLcqtCs7nkTYao9FEnzp) on 2026-12-19: an upload's completion kicks
`watch_queue`, which ticks the unchanged `JobDispatcher` every 60 s while public jobs are queued or live and exits
when the queue is empty; `sweep_queue` runs it once a day to catch a lost kick. R9 reworded, T7.5 added. The real
trial waits for the quota reset (~2026-12-31; a daily reminder email is set).

| Claim | Evidence |
|---|---|
| Quota used by the poller, not users | Neon console 2026-12-18: 110.56 CU-hrs, 0.25 CU with no idle gaps; no public users exist |
| Watcher / kick logic | `tests/serving/test_queue_watcher.py` (9), `tests/public_api/test_uploads.py::ut_UploadKick` (3): pass |
| No fast schedule can return | `tests/serving/test_no_fast_db_schedule.py` (2): pass; fails on the old `modal_app.py` ("dispatch: every 30 s keeps Neon awake") |
| Nothing else broke | `tests/serving tests/public_api tests/control tests/storage`: 414 passed, 0 failed (2026-12-19) |
| Neon sleeps after a run | pending (real trial ~2026-12-31) |

## 2026-12-06 — `run_steps.checkpoint_key` added (for spec-121)

Owner asked for runs that continue from where they broke; decided "do both": the column now, resume before launch
([spec-121](../121-resume-from-checkpoints/spec.html)). `RunStep.checkpoint_key` (nullable String 512) is part of W5;
`ControlDB._add_missing_columns` adds it to any `run_steps` table already created (Neon included) at startup.

| Claim | Evidence |
|---|---|
| New rows have no checkpoint | `tests/serving/test_run_steps.py::test_a_new_step_has_no_checkpoint_yet` |
| An older `run_steps` table gains the column | `tests/serving/test_run_steps.py::test_a_run_steps_table_from_before_checkpoints_gains_the_column` |
| Nothing else in run steps / control DB broke | `tests/serving/test_run_steps.py tests/control`: 93 passed |

## 2026-12-05 — Owner decisions from the website mock review

Source: [website mock](../../docs/project/website_mock.html) (private artifact v3) · [ROADMAP decisions 13-16](../../ROADMAP.html).

| Decision | Effect on this spec |
|---|---|
| Users can fix face groups and edit everything in the album | **R12 is superseded.** The public API needs merge, split, move-a-face, "not a person" and undo, plus promote/demote picks. The old API has these (`/api/v1/people/{album}/merge`, `/split`, `/events/.../assign\|reassign\|split\|undo`, `/jobs/{id}/edits`). Re-plan of W6 needed before it starts |
| Re-run with a different style uses a monthly album | R7 quota counts a re-run as an album; a re-run is refused after the 7-day originals window (R14) |
| Anyone can switch on the developer view | The public API must expose scores and per-step decisions for the user's own albums (today only the old API's `/jobs/{id}/photos` does) |
| Small people groups are shown | No filter on group size in the people endpoint |

Not yet done: spec.md requirements table not edited; this is the record until the re-plan.

| Claim | Evidence |
|---|---|
| Decisions are the owner's | owner message 2026-12-05 in the mock review session |

## 2026-12-04 — Status check against the roadmap (management review)

Roadmap: [ROADMAP](../../ROADMAP.html) · review: [status 2026-12-04](../../docs/project/productization_status_2026-12-04.html) · plan: [productization plan 2026-11-22](../../docs/project/productization_plan_2026-11-22.html).

No commits since 2026-11-29. W5 (one run record, `run_steps`) is code-complete with 849 tests green but is
**uncommitted** on this worktree, and the remote branch is one commit behind (`dcc76cb` not pushed). R16/R17 stay ◐
until the real 50-photo trial reads the album back (SIGHTING-160). Owner action still open: create the Clerk app.
Added the layered [brief](brief.html) the 2026-11-27 rule asks of a re-planned spec. Plan progress: about 21 of the
plan's likely days delivered by W1-W5.

## 2026-11-29 — W5 code and tests done: one run record, `run_steps` (real trial pending)

Every run is now created by `RunRecords.create` (owner's Run button and public upload): the job, the fixed run spec
(`jobs.run_spec`), one `run_steps` row per planned step, and the `albums` + `pipeline_runs` rows; undone if any part
fails. The executor calls a new `on_step_start(index, step, executed_steps)` hook; the worker's `DbProgressWriter`
fixes the rows to the executed list at the first step, then writes each step's start and end. A public job that
reaches the end without its run rows now fails ("no run record") instead of being called succeeded.

| Claim | Evidence |
|---|---|
| R16 an uploaded album reads back through the public API: title, picks, the user's file names, people | `tests/serving/test_run_record.py::ut_UploadedAlbumReadsBack::test_an_uploaded_album_reads_back_through_the_public_api` (real `UploadService.complete` → real `JobCurator` + `WorkerPersister`, pipeline faked → real `PublicAlbumRepo`, one database) |
| R16 the SIGHTING-160 shape (public job, no run rows) fails loudly | `test_a_public_job_without_its_run_record_fails_loudly` |
| R16 a run is created whole or not at all; the owner's job checks (spend cap) still run first; public jobs are not listed in the owner's app | `ut_RunRecords` (5 tests) |
| R17 steps the plan left out (dependency resolution) get rows; each step's start, end, duration and error; a failed step; a run killed mid-step leaves that step `running`; a failed telemetry write never stops the run | `tests/serving/test_run_steps.py` (10 tests, real `PipelineExecutor` with test steps) |
| R17 the app's status route shows the steps from `run_steps` | `tests/api/test_pipeline_router.py::test_the_default_is_this_pc`; `test_db_progress.py`, `test_worker_persister.py` updated |
| R17 older runs' steps copied once, dry run by default | `tests/scripts/test_backfill_run_steps.py` |
| Nothing else broke | `tests/public_api tests/api tests/control tests/serving tests/storage tests/architecture tests/streamlit tests/pipeline tests/scripts`: 849 passed, 0 failed |

**Not yet:** the real 50-photo trial on Neon with both Modal apps redeployed (the trial now passes only if the album
reads back), and the backfill on Neon. R16 and R17 stay ◐ until both are done.

## 2026-11-29 — W4 correction; re-planned: one run record (new W5)

**Correction to the W4 entry below.** The 50-photo trial job `up-20261128-232647-8156e1` succeeded, but its album
cannot be read through the public API. The worker wrote the job tables (`photos` 50, `faces` 98, `job_people` 4,
`scenes` 9) and skipped the run tables (`pipeline_runs`, `image_metric_rows`, `people`: 0 rows), which are what
`PublicAlbumRepo` reads. Cause: `write_run_rows` writes them only when a `pipeline_runs` row exists, and the upload
path (`UploadService.complete`) never creates one; the skip is silent. Missed because the W4 tests stub the worker
and the trial checked only the job status. Filed as SIGHTING-160. Explained in [w4_gap_review.html](w4_gap_review.html).

**Owner decisions:** every run gets its run record when it is created, from one shared function, with its planned
steps; per-step telemetry in one table, `run_steps`. Resume from the last finished step stays a possible future
spec; this design leaves room for it.

| Change | Where |
|---|---|
| R8 merged into R7, R10 into R9 (15-row limit); R9's real-run claim reworded to "a succeeded job (album not readable)" | `spec.md` requirements |
| New R16 (one run record for every run; uploaded album readable; public albums hidden from the owner app) and R17 (`run_steps` table) | `spec.md` |
| New W5 (one run record and step telemetry); album endpoints move to W6, retention/reports/deploy to W7 | `spec.md` plan, `tasks.md` |
| Still open: display copies for every photo or the best 30 only; a trip name at upload | `spec.md` decisions |

## 2026-11-28 — W4 done: job queue and staging on Modal

Public jobs no longer need this PC. `dispatch` (Modal, every 30 s) runs the watchdog, then claims the oldest queued
public jobs (at most 2 live, none while the month is over the spend cap) and spawns `stage_upload`, which reads the
originals from R2, writes 768 px inputs with EXIF into the shared input store, marks the job running and starts the
GPU run. **Owner decision:** every public upload runs on the GPU (`gpu_min_photos: 0`); the CPU path measured
16.8 s a photo in spec-110, so a 300-photo album would take 84 min and pass the CPU function's 60 min limit.

| Claim | Evidence |
|---|---|
| R9 queued jobs start oldest first, two at a time; a new dispatcher (restart) picks up where the last stopped; the owner's own runs are never started or counted | `tests/serving/test_dispatcher.py::ut_JobDispatcher` (order, restart, owner runs, single claim) |
| R9 Modal unreachable leaves the job queued; any other start error fails it with the reason; nothing starts over the spend cap; a dead call frees its slot | `test_dispatcher.py` (unreachable, other error, spend cap, watchdog first) |
| R9 the staging call never overwrites the GPU run's call id, and the watchdog does not fail a job handed over meanwhile | `test_a_later_call_id_is_never_overwritten`, `test_the_watchdog_skips_a_job_handed_to_its_gpu_run` |
| R10 JPEG (EXIF date + GPS kept), PNG and HEIC become 768 px JPEGs; same bytes as a folder run; a photo staged before is not redone; same names made unique, same content staged once; unreadable files skipped; nothing readable fails the job with a plain reason | `tests/serving/test_upload_stager.py::ut_UploadStager`, `ut_LaunchUploadJob` (W4 tests: 36 passed) |
| R6 every upload on the GPU; a CPU threshold, if set again, still splits by size | `tests/public_api/test_uploads.py::test_estimate_and_runner_by_size`, `test_a_cpu_threshold_still_splits_by_size` |
| **Real run, end to end** on Neon + R2 + deployed Modal apps, 50 Slovakia26 photos (352 MB), probe account `probe-w4@albumify.invalid`, job `up-20261128-232647-8156e1` | `scripts/public_upload_trial.py --n 50`: upload 88 s · queued → staging 27 s (dispatch tick) · staging 31 s (50 new, cold start included) · GPU start 26 s · pipeline 42 s · saved 16 s · **succeeded in 2.4 min after queueing: 25 picks, 98 faces, 4 people** |
| The estimate is safe, not exact | it said upload 2.3 min, processing 5.1 min; real: 1.5 min and ~2.4 min. Left as is after one run (too high is the safe side for quota and spend) |
| Nothing else broke | `tests/public_api tests/api tests/control tests/serving tests/storage tests/architecture tests/streamlit`: 627 passed, 0 failed |

Left over: the probe account and its album stay in Neon (delete with W5's delete-account route). The deployed
`dispatch` now ticks every 30 s; with an empty queue it only reads Neon. The `needs_neon` parity run covers
`tests/public_api`, not `tests/serving`; the dispatcher's claim on Postgres is shown only by the real run (one job).
SIGHTING-159 (one unexplained parity failure in W3) stays open, watching.

## 2026-11-28 — W3 done: uploads, limits, quota, spend cap

`POST /v1/uploads` checks consent, count, size, type, the monthly quota and the spend cap, then returns one signed R2
PUT URL per file, the expected wait and the runner. `POST /v1/uploads/{id}/complete` checks every file arrived at its
declared size, checks quota and spend again, and queues the job with its owner. No job and no quota until complete.
New `uploads` table; limits in `configs/public.yaml`. Plain-language explainer of what W4 adds: [why_w4.html](why_w4.html).

| Claim | Evidence |
|---|---|
| R5 limits before anything is stored: 1,001 photos, a 30 MB photo, > 6 GB, `.exe` / `.mp4` / `.gif` / a lying content type are refused, nothing written | `tests/public_api/test_uploads.py::ut_UploadLimits` (8 tests) + `ut_UploadRoutes::test_refusals_over_http` (400 / 413 / 415 / 422) |
| R5 on the real bucket: the signed PUT takes the declared size and type; bigger, smaller or another type get 403 | `tests/storage/test_object_store.py::test_real_r2_signed_put` (`-m needs_r2`): passed 2026-11-28 |
| R5 a client that cannot sign the size never hands out a URL | `ut_R2SignedUrls::test_a_client_that_cannot_sign_the_size_gives_no_url`: boto's default (older) signature leaves the size unsigned; `from_env` now forces SigV4 and `presigned_put` refuses otherwise |
| R6 >= 300 photos run on the GPU, fewer on Modal's CPU; wait = upload + processing | `test_uploads.py::ut_UploadEstimate::test_estimate_and_runner_by_size`. CPU figures (3 s/photo, $0.20/h) are estimates until the W4 real run |
| R7 the 4th album of the month gets 429 with the reset date; resets on the 1st (UTC); per account; unfinished uploads cost nothing; re-checked at complete | `tests/public_api/test_limits.py::ut_MonthlyQuota` (7 tests). The photo limit cannot bite at the defaults (3 x 1,000 = 3,000), so its one test lowers it |
| R8 passing $40 of $50 logs one alert; an upload that would pass $50 is refused (503); re-checked at complete; last month does not count | `test_limits.py::ut_SpendCap` (4 tests) |
| R3 no upload before face-grouping consent | `test_uploads.py::test_no_upload_without_face_consent`, `test_no_consent_is_403_and_no_token_is_401` |
| R1 the two new routes need a valid token | `tests/public_api/test_auth.py::test_every_other_route_needs_a_valid_token` (now 4 routes), `test_every_route_is_covered` |
| On Postgres too | `tests/storage/test_neon_parity.py::test_public_api_suite_passes_on_postgres`: passed in 15.7 min. **A first run failed** (concurrently with the local regression run); its error text was lost (my command kept only the last 15 lines), so the cause is not known. A third run is under way with the full output kept |
| Nothing else broke | `tests/public_api tests/api tests/control tests/serving tests/storage tests/architecture tests/streamlit`: 600 passed, 0 failed |

Found on the way: `PyJWT` (in `requirements.txt` since W1) was missing from `D:/sim-bench/.venv`; installed. W1-W2 had not
added the public tables to `docs/architecture/`; now in `db_schemas.html` and `classes.html`.

## 2026-11-22 — W2 done: ownership and fast reads

`Job.owner_id` (NULL = the owner's own runs, never visible on the public site); older databases gain the column and
its index on open (`_add_missing_indexes`, new). `PublicAlbumRepo`: list, album, photos (best 30 / all), people,
rename person; each filtered by owner and at most two queries.

| Claim | Evidence |
|---|---|
| R4 another user's album, photos, people or person is not found; the owner's own runs are nobody's | `tests/public_api/test_isolation.py::ut_Isolation` (two users, every read and the rename) |
| R4 on Postgres too | `tests/storage/test_neon_parity.py::test_public_api_suite_passes_on_postgres` (new, `tests/public_api` alone): passed on Neon in 7.7 min; the full parity run now includes `tests/public_api` |
| R11 query counts: list 1, album 1, photos 2, people 2, rename 2 | `tests/public_api/test_isolation.py::ut_QueryCounts` |
| R11 timing on real Neon, run `f7d8ba85` (715 photos, 659 scored, 7 people), median of 5 | list 0.31 s · album 0.30 s · best 30 0.46 s · all 659 photos 0.62 s (once 1.07 s) · people 0.46 s. Run owned by a probe account for the test, reset after |
| Nothing else broke | `tests/public_api tests/api tests/control tests/serving tests/architecture tests/streamlit`: 509 passed, 0 failed |

**Not yet (R11 ◐):** a 1,000-photo album is timed with the real 1,000-photo run (W6). The real Neon `jobs` table
now has the empty `owner_id` column and its index (added when the timing script opened it, as the app does at start).

## 2026-11-22 — W1 done: accounts and sign-in

Owner: "go ahead". New package `sim_bench/public_api/` (a second FastAPI app; the owner API is untouched).

| Claim | Evidence |
|---|---|
| R1 a forged, expired, other-issuer, other-key, HS256-confused or email-less token gets 401; `/health` needs none; every route is covered | `tests/public_api/test_auth.py`: 15 passed (tokens signed with a local RSA key standing in for Clerk's) |
| R2 only invited emails get an account; the same email under another sign-in is never merged | `tests/public_api/test_accounts.py`: `test_uninvited_email_is_waitlisted`, `test_an_email_taken_by_another_sign_in_is_not_merged`, 403 through the API |
| R3 consent is recorded once, through `POST /v1/me/consent` | `test_upload_needs_face_consent`, `test_consent_is_recorded_through_the_api` |
| Existing databases get the new tables | a copy of the real local `control.db`: `accounts`, `invites`, `content_reports` created on open, 20 jobs kept |
| Nothing else broke | `tests/public_api tests/control tests/architecture`: 239 passed, 0 failed |

**Not yet:** R1 against a real Clerk issuer (needs the Clerk account: owner action, see below); R3's "no upload
without consent" is enforced when uploads exist (W3). Clerk setup: create the application (Google + email link),
add `"email": "{{user.primary_email_address}}"` to the session-token template, put `CLERK_ISSUER` in the Modal secret.

## 2026-11-22 — drafted

Owner: "go with your recommendations, draft the spec" (productization plan, steps 3-4). Decisions taken from the
plan's recommendations: accounts in v1 with Clerk sign-in (Google + email link), invite list at launch, 3 albums and
3,000 photos per account per month, $50 a month spend cap with an 80 % alert, up to 1,000 photos per upload with a
wait estimate, originals kept 7 days and albums until deleted, face-grouping consent and delete-everything, US
region, private albums, rename-person as the only edit, API on Modal, terms + report button for content safety.

| Claim | Evidence |
|---|---|
| Spec format | `scripts/prd_lint.py specs/120-public-api-accounts/spec.md --render`: 0 errors; 6 warnings (R6-R8, R12, R13 are built only in new files; page 6,070 px) |
| Grounded in the code | class diagram members for `Job`, `R2ObjectStore`, `SubmitInputs`, `JobService`, `JobRepo`, `DetachedModalRemote`, `PipelineService`, `InputStore` checked against `main` at `fa131d4` by the lint |

Next: owner approval; the website spec (Next.js on Vercel) follows.
