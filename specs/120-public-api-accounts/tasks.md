# Tasks: Accounts and a public API (120)

**Spec:** [spec.md](spec.html) · [updates.md](updates.html)

## Design Notes
- **D1** A second FastAPI app (`sim_bench/public_api/`), deployed as a Modal web endpoint. The old API is not reachable from the internet and gets no new features.
- **D2** Sign-in by Clerk; the API only verifies its JWT against Clerk's published keys (JWKS). No passwords stored here.
- **D3** Ownership lives on the job row (`Job.owner_id`); every public read joins through it. Run rows keep `run_id == job_id`.
- **D4** Queue = the `jobs` table (status `queued`); `JobDispatcher.tick()` runs every 30 s on Modal and starts jobs in creation order.
- **D5** Uploads: signed PUT URLs per file into R2 `uploads/<job_id>/`; `UploadStager` writes 768 px inputs (EXIF kept, the existing `staging.downsample`) and the manifest; originals are swept after 7 days.
- **D7** (2026-11-29) A run is created in one place, `RunRecords.create`, for every entry point (owner's Run button, public upload): the `jobs` row, the `albums` + `pipeline_runs` rows, the fixed run spec and one `run_steps` row per planned step, in one transaction. Per-step telemetry lives only in `run_steps`. This leaves room for a future resume-from-last-step (a checkpoint column on the step row).
- **D6** Limits live in `configs/public.yaml` (1,000 photos, 25 MB, 6 GB, 3 albums / 3,000 photos a month, $50 a month, alert at 80 %, 7 days, max 2 running).

## W1: Accounts and sign-in
- [x] T1.1 `Account`, `Invite`, `ContentReport` models in `sim_bench/control/models.py`; migration for existing databases (SQLite + Neon)
- [x] T1.2 `AuthVerifier` in `sim_bench/public_api/auth.py` (PyJWT, JWKS cache, issuer and expiry checks)
- [x] T1.3 `AccountRepo.get_or_create` (invite check), `record_consent`
- [x] T1.4 Tests `tests/public_api/test_auth.py`, `tests/public_api/test_accounts.py` (locally signed test keys, no network) — R1 R2 R3

**Checkpoint:** a forged token gets 401; an uninvited email gets 403; no consent → no upload.

## W2: Ownership and fast reads
- [x] T2.1 `Job.owner_id` (indexed) + migration; owner-less jobs stay the owner's (`owner_id` NULL = the owner's own runs)
- [x] T2.2 `PublicAlbumRepo` in `sim_bench/public_api/album_repo.py`: list, album, photos (best 30 / all), people, rename; each one or two queries
- [x] T2.3 Tests `tests/public_api/test_isolation.py` (two users, every read), `tests/public_api/test_query_counts.py`; add to the `needs_neon` parity run — R4 R11

**Checkpoint:** user B gets 404 on everything of user A; query counts ≤ 2; real Neon timing < 1 s on Slovakia26.

## W3: Uploads, limits, quota, spend cap
- [x] T3.1 `R2ObjectStore.presigned_put`, `presigned_get` in `sim_bench/storage/object_store.py`
- [x] T3.2 `Limits`, `QuotaGuard`, `SpendGuard` in `sim_bench/public_api/limits.py`; `configs/public.yaml`
- [x] T3.3 `UploadService.create` (checks, estimate, runner by size) and `complete` (objects present → queued job)
- [x] T3.4 Tests `tests/public_api/test_uploads.py`, `tests/public_api/test_limits.py`; real R2 signed PUT — R5 R6 R7 R8

**Checkpoint:** 1,001 photos, a 30 MB file or a `.exe` are refused before anything is stored; the 4th album of the month gets 429.

## W4: Job queue and staging on Modal
- [x] T4.1 Not needed: `UploadService.complete` (W3) queues the job via `JobRepo.create(owner_id, n_inputs)`; no local folder involved
- [x] T4.2 `JobDispatcher` in `sim_bench/serving/dispatcher.py`
- [x] T4.3 `UploadStager` in `sim_bench/serving/upload_stager.py`
- [x] T4.4 Modal functions `stage_upload`, `dispatch` (every 30 s) in `sim_bench/serving/modal_app.py`
- [x] T4.5 Tests `tests/serving/test_dispatcher.py`, `tests/serving/test_upload_stager.py`; real Modal run of 50 uploaded photos (`scripts/public_upload_trial.py`) — R9 R10

**Checkpoint:** three queued jobs start in order, two at a time; killing the API mid-run loses nothing.

## W5: One run record and step telemetry (added 2026-11-29, [review](w4_gap_review.html))
- [x] T5.1 `RunStep` table `run_steps` in `sim_bench/control/models.py` (job_id, position, step, status, started_at, ended_at, duration_ms, error; deleted with its job); migration for SQLite + Neon; older runs' recorded steps copied in once (`scripts/backfill_run_steps.py`; Neon run pending)
- [x] T5.2 `RunRecords.create(RunInputs)` in `sim_bench/serving/run_record.py`: job + album + run rows + fixed run spec + planned `run_steps` rows, one transaction
- [x] T5.3 `PipelineService.start_pipeline` and `UploadService.complete` create runs only through `RunRecords.create`; the Albums page lists only the owner's runs (`owner_id` NULL)
- [x] T5.4 `DbProgressWriter` writes `run_steps` at each step's start and end; `jobs.progress` keeps the live fraction and heartbeat; `pipeline_runs.completed_steps` no longer written; status route and `live()` read `run_steps`
- [x] T5.5 `WorkerPersister`: a public job without its run record fails with the reason (no silent skip)
- [~] T5.6 Tests `tests/serving/test_run_record.py` (real `WorkerPersister` on a saved run output, then `PublicAlbumRepo`), `tests/serving/test_run_steps.py`; `scripts/public_upload_trial.py` passes only when album, photos and people read back; real 50-photo trial on Neon (tests done; trial pending) — R16 R17

**Checkpoint:** the trial album reads back through the public API (25 picks, 4 people); its run has 38 `run_steps` rows; your own Streamlit run looks the same as before.

## W6: Album endpoints (re-planned 2026-12-19: D3 core, D4 every photo, roadmap 13 + 16; owner answers: 30-day delete copy, Best 5-50, re-run at launch)

### W6a: Album reads, view copies and photo links (~5.5 days; re-planned 2026-12-20 after review round 1)
Decided by the team (logged in updates.md, the owner can overrule): view copies are made at staging; location (the
GPS block only, EXIF tag 0x8825) is removed from every copy a user sees, display and view alike, orientation and
capture time kept; each job owns its copies; W6a adds no "deleted" or "not a person" filter (W6b / W6c add them with
their columns); grouping steps into user phases and the time-left text belong to the website.

- [~] T6.1 `LocalRenders.calc` makes a display copy for every staged input (`store.input_images(job_id)`, one per `photos` row), not only picks, re-encoded without the GPS block, Orientation and capture time kept; replaces `test_displays_for_the_picks_only`. Owner runs get it too, so these stay green: `tests/serving/test_worker_persister.py`, `tests/control/test_loader_builder.py`, `tests/api/test_jobs_router.py`, plus one owner Albumify run (Results shows every photo) — `tests/control/test_local_renders.py::test_every_photo_gets_a_display_copy`, `::test_display_copy_has_no_gps` (asserts no GPS block, Orientation and capture time kept) — R10 (tests done 2026-12-20; the owner Albumify run waits for Neon, ~31 Dec: the owner app reads Neon)
- [x] T6.1b View copies at staging. `UploadStager.__init__(uploads, inputs, *, view_edge: int, views: Optional[ObjectStore] = None, max_queued: int = MAX_QUEUED_UPLOADS)` (fix rounds: `view_edge` required, from `Limits.view_edge`); `views` is the job store (`R2ObjectStore.from_env()`, base `jobs/`), key `job_key(job_id, f"view/{stem}.jpg")` with the de-duplicated photo id; `views=None` writes none (owner runs, old tests). Each original is opened once (`staging.open_photo`, HEIC included) and both sizes come from it through a new `downsample_image(img, max_edge, drop_gps)` in `serving/staging.py` (wraps `_downsample`; `drop_gps` removes only tag 0x8825; a damaged EXIF gives a copy without EXIF, turned upright when the Orientation still reads); `downsample_bytes` and `pixel_size` were removed (no callers left) and the 768 px output is unchanged, so `STAGING_VERSION` stays. View-copy PUTs run in a `ThreadPoolExecutor(UPLOAD_WORKERS)` and all finish before the GPU run starts; a failed PUT fails the job (only an unreadable photo is skipped). Wired in `serving/modal_app.py::stage_upload`. `ResultsLoader` records `Photo.view_key` from the `view/` listing like `display_key`; `view/` added to `_discard_partial_results` — `tests/serving/test_upload_stager.py::test_view_copy_is_2048_px_without_gps` (a 4000x3000 JPEG with GPS and Orientation 6 gives long edge 2048, no GPS block, Orientation 6 and capture time kept; an 800 px photo is not enlarged; HEIC the same), `::test_a_view_copy_write_error_fails_the_job`, `tests/control/test_loader_builder.py::ut_ResultsLoader::test_view_keys_recorded`; real: staging 1,000 photos under 15 min (T6.4b) — R10 (real staging time in T6.4b)
- [x] T6.1c Settings: `Limits` in `public_api/limits.py` gains `view_edge: int = 2048`, `link_minutes: int = 60`, `small_group_faces: int = 3`, `best_sizes: Tuple[int, ...] = (5, 10, 20, 30, 50)`, `best_default: int = 30` (one of `best_sizes`), `max_per_moment: int = 2`, `site_origins: Tuple[str, ...] = ()`, `site_origin_regex: str = ""`, `cors_max_age_s: int = 3600` (`best_sizes` and `site_origins` turned into tuples in `__post_init__`); the same keys in `configs/public.yaml` (`site_origins: []` until the website has its address; a developer sets `$ALBUMIFY_SITE_ORIGINS`, e.g. `http://localhost:3000`) — `tests/public_api/test_limits.py::test_the_config_holds_the_owner_decisions` extended — R10 R11
- [x] T6.2 Reads in `PublicAlbumRepo` from the job's own tables (`photos`, `faces`, `job_people`, `run_steps`), the ownership check folded into the data query (`JOIN jobs ON owner_id = :account`), at most 2 queries per read besides the sign-in account lookup:
  - `photos(best)`: `best` in `best_sizes` or `"all"` (anything else 422). Best N = `AlbumTiers(max_per_scene=2).calc(TierInputs(picks, top=best))` over picks (`composite`, canonical `scene_id` with None as -1, `taken_at`); `all` = picks in rank order, then the rest by `composite` desc, then `photo_id`. `photos`, `people` and `developer` answer 409 while the job is not `succeeded` or `failed`; for a failed album all three return 200 with an empty list.
  - Reasons, one rule `Wording.pick` / `Wording.left` (`sim_bench/public_api/wording.py`; the words live only in `configs/wording/en.yaml`, 2026-12-25): a pick that beat n near-duplicates "Best of {n+1} nearly the same"; the only photo in its moment, or a photo in no moment, "Only photo of this moment"; within a moment that has other photos, picks in `AlbumTiers` rank order get "Best of this moment" (1st), "2nd best of this moment" (2nd), "One of the best of this moment" (3rd and later) (moment size = in-album photos with the same `scene_id >= 0`); left out `near_dup` "A better one was kept", `not_selected` "Not in the best picks for this moment", other statuses a fixed text per status. Reasons never name faces, light or expressions (nothing measures them).
  - `people()`: one query over `job_people` + `faces` (`faces.person_id` joins `job_people.cluster_id`); thumbnail = the person's face with a `crop_key`, core faces first, then highest `det_score`; `image_count` = distinct photos; `small = face_count < small_group_faces`; name = `label` or null.
  - `developer()`: scores, `decisions`, `reason_detail`, `beaten_by` per photo, and `run_steps` timings (2 queries).
  - `album()` with `progress = {state: queued | staging | running | loading | done | failed, steps: [{step, status}] in run order, done, total, fraction}` from `jobs.status` + `run_steps`; a failed album has `error` and `/photos` returns 200 with an empty list.
  — `tests/public_api/test_album_reads.py` — R10 R11
- [x] T6.3 Routes and response shapes (`schemas.py`): `GET /v1/albums`, `/v1/albums/{id}` (`AlbumOut` with `progress`), `/photos?best=` (`PhotosOut {best, n_photos, n_picks, n_scenes (moments in this answer), n_scenes_total (distinct `scene_id >= 0` over in-album photos), short, links_expire_at, photos: [PhotoOut]}`, `PhotoOut {photo_id, rank (1-based position in this answer; null for photos not picked), picked, reason, scene (moment number, 0 = the first moment of the trip, null if none; the website shows scene + 1), taken_at, display_url, view_url (null when the album has no view copies)}`), `/people` (`PersonOut {person_id, name, face_count, image_count, small, crop_url}`), `/developer`; `GET /v1/me` gains `usage {albums_used, albums_limit, photos_used, photos_limit, resets_on}` from `QuotaGuard.used_this_month`. Links signed with `presigned_get(key, link_minutes*60)`. `create_app(..., albums=None, links=None, limits=None)` injects the repo, the signing store and the limits (lazy defaults like `upload_service`) — `tests/public_api/test_album_reads.py::test_photo_links_are_signed_and_expire`, `::test_me_shows_this_months_usage`, `::test_every_photo_has_a_reason` — R11
- [x] T6.3b Browser access (CORS): `CORSMiddleware(allow_origins=site_origins, allow_origin_regex=site_origin_regex, allow_headers=[Authorization, Content-Type], allow_methods=[GET, POST], max_age=cors_max_age_s)` (PATCH is added with T6.7, DELETE with T6.9); `scripts/r2_cors.py` sets the bucket rule for signed PUT and GET from the same origins, reads an admin token from the environment, dry-run by default — `tests/public_api/test_cors.py::test_preflight_allows_site_origin_only` (another origin gets no `Access-Control-Allow-Origin`) — R11 (bucket rule not applied yet: `--apply` needs the R2 admin token, T6.4b)
- [x] T6.4 Tests (~1 day): rebuild the `test_isolation.py` `world` fixture on the job tables (photos with scenes, faces, job_people, run_steps, an `albums` row); replace `BEST` / `ALL` with `best`; `tests/public_api/test_album_reads.py` (each Best size, fewer picks than N sets `short`, 409 while running, failed album, small groups, people thumbnail, links signed and expiring, developer data, reasons); `tests/public_api/test_isolation.py::ut_QueryCounts` (≤2 queries per read besides the account lookup); every new route 404s for another user — R4 R10 R11
- [~] T6.4b (proof run 2027-01-01: trial, view copies, reads and the 1,000-photo album done; staging time SIGHTING-172 and the CORS apply open) Real checks: set the website's address (`site_origins` in `configs/public.yaml`, or `$ALBUMIFY_SITE_ORIGINS` for a local run) and `scripts/r2_cors.py --apply`; `modal deploy` both apps; the public API run locally against Neon and R2; the 50-photo trial finds 50 display and 50 view copies in R2 and every route reads back; staging time per photo measured and scaled to 1,000 (under 15 min); a 1,000-photo album opens in under 1 s with link signing included, on a probe account's copy of a real run made by `scripts/copy_run_to_account.py` (copies the job, photos, faces, job_people, run_steps and albums rows under a new job id with `owner_id` set, and the R2 objects; dry run by default); only `test_public_api_suite_passes_on_postgres` on Neon per change (full parity at close-out) — R10 R11
- [x] T6.4c Docs: `docs/architecture/db_schemas.html` (`photos.view_key`, R2 layout with `view/`), `classes.html` (PublicAlbumRepo, schemas), `data_flow.html` (staging writes view copies), CHANGES_LOG, updates.md with the evidence table — R10 R11

### W6b: Launch edits and re-run (~3 days)
- [x] T6.5 `Person.not_a_person` (job_people) + `_add_missing_columns`; `UserEdit` kinds merge, not_a_person (`album_builder.ROW_EDIT_KINDS`: logged, already applied to the rows); also `Job.rerun_of`, `Upload.originals_of` for T6.7b — `tests/public_api/test_people.py::ut_Migration` — R12 (done 2026-12-27)
- [x] T6.6 `PublicAlbumRepo.rename_person` (job_people.label), `merge_people` (faces.person_id moved, counts and samples rebuilt, the others deleted), `mark_not_a_person`; each writes a `user_edits` row in the same transaction. Rules: 409 while the album is being made (as the reads); a failed album answers 409 (`EditConflict`, `people.album_failed`; W6b review round); a "not a person" group is left out of `people` and of every edit, and marking it again answers 200 with the people; merge = faces moved, the face count counted again from the faces rows, samples united (its own first), its name or the first named other's, logged with each person's state before and `moved_faces` {person id: face ids} (for an undo); the people rows are locked during the edit (`FOR UPDATE`; SQLite has none) and a group merged away meanwhile is 409 (`people.changed_meanwhile`); renaming to the same name logs nothing; names lose control and direction-override characters and must keep a visible one, at most `Limits.max_name`; a merge takes at most `Limits.max_merge` others; refusals (`BadEdit`, 422) in `configs/wording/en.yaml` `people` — R12 (done 2026-12-27; review round 2026-12-27)
- [x] T6.7 Routes `PATCH /v1/albums/{id}/people/{pid}` (name), `POST .../people/merge`, `POST .../people/{pid}/not-a-person` (each answers with the album's people after the edit); `PATCH` added to `app.CORS_METHODS`; tests `tests/public_api/test_people.py` (29) — R4 R12 (done 2026-12-27)
- [x] T6.7a (owner decision 25, 2026-12-28: the trip name is optional; empty = named by its dates; a re-run copies the album name it re-runs) Follow-up from the W6a review (HYG-8): the album name is the one public read still taken from the API tables (`pipeline_runs` -> `albums.name`); move it onto `jobs` together with the trip-name decision (name given at upload), `tests/serving/test_run_record.py::test_a_public_albums_name_reads_back_from_creation` keeps it honest meanwhile — R11
  (done 2026-12-28: `jobs.name` and `uploads.name`; `UploadIn.name` optional, cleaned by `names.clean_text`, at most
  `max_album_name` 80 (422 `album.bad_name`); no name = `names.dates_name` over the photos' first and last capture
  dates, the job's day while none is dated; month names in `configs/wording/en.yaml` `album.months`; the read no longer
  joins `pipeline_runs` / `albums`; no backfill needed: older public jobs read as their dates —
  `tests/public_api/test_album_name.py` 27)
- [x] T6.7b `UploadService.rerun(account, job_id, style)`: the owner's finished album, originals still kept (`rerun_days` 7), quota and spend checked, a new job with `rerun_of` through `RunRecords.create`, then a queue kick; route `POST /v1/albums/{id}/rerun`; tests `tests/public_api/test_rerun.py` (new album from the same inputs, quota counted, refused after 7 days, another user's album 404). Built as: a new `uploads` row for the re-run (`originals_of` = the first upload: quota and spend count it like an upload; the stager reads `uploads/<originals_of>/`); `style` one of `rerun_styles: [default, minimal]` (configs/public.yaml, pipelines of `configs/pipeline.yaml`) and not the album's own (owner decision 14: 422 `rerun.same_style`); 409 not finished, 410 originals past `rerun_days` or gone, 422 style, 429 quota, 503 spend. Review round: the re-run's upload row is completed at insert (a crash over-counts, never runs free), quota and spend checked again after the insert, the row and any job row removed on failure; a repeat while a re-run of the album in that style is queued or running returns it (no second charge); `GET /v1/albums/{id}` shows `rerun_until` and `rerun_styles`. `test_rerun.py` (39). Real re-run on Modal waits for ~31 Dec. A failed album stays 409: a free "try again" for failed albums comes with spec-122 W0 T0.4 — R4 R12 (code and tests done 2026-12-27)

- [x] T6.7c W6b real checks and review follow-ups (REVIEW.md F2, F3; ~31 Dec, when Neon and Modal are back): the
  three new columns added on Neon (`test_public_api_suite_passes_on_postgres`); one re-run of the trial album in
  `minimal` on Modal reads back through `/v1/albums/{id}` and `/people` (empty). Loader contract: done in the review
  round as *refuse* (`JobRepo.create` raises `EditsWouldBeLost` for an in-place re-queue of a public job with
  `user_edits`, and logs why). Later idea, not planned: have `ResultsLoader` replay rename, not_a_person and merge
  from `user_edits` when the person ids still exist (logging any it cannot), so an ops re-load keeps the edits.
  The website's "who is in each photo" (122 R10) has no read yet; whoever adds it applies the same
  `not_a_person IS NOT TRUE` filter — R12

### W6c: Delete with a 30-day copy, restore, purge (~3 days)
- [x] T6.8 `Job.deleted_at`, `Account.deleted_at`; `AlbumDeleter.delete_album` sets it (409 while running), `restore_album` clears it within `restore_days` (30); every read skips deleted albums; the quota still counts them. `purge_expired(now)`, run by the daily sweep, removes albums deleted over 30 days ago: `JobService.delete_job` (rows + `<job_id>/` in R2), run rows (`PipelineService.delete_run` parts), `uploads/<id>/`, the `albums` row, the Modal inputs claim (`delete_inputs` spawned; a failure is logged and swept by `purge_inputs`) — R13
  (done 2026-12-28. Built as: `AlbumDeleter` in `public_api/deleter.py`; the purge does the job's parts itself in a
  light module (`PipelineService` imports torch, and the sweep runs on Modal's small image): `uploads/<id>/` and the
  row, `jobs/<id>/`, the API run and album rows through `api/database/run_rows.py` (now shared with
  `PipelineService.delete_run`), content reports, the job row last; `release_inputs(job, keys)` drops the Modal claim
  (on Modal: `input_retention.release` on the mounted volume). Held: an album still counted in this month's quota
  (purged in the next month, so delete-and-retry never beats the quota) or still being made. Amends from spec-122
  T0.3: `GET /v1/albums?deleted=true` with `deleted_at`, `restore_until`)
- [x] T6.9 `AlbumDeleter.delete_account` (+ `restore_account`; `AccountRepo.delete_everything` folded into it, one place): hides every album and marks the account; signing in within 30 days offers restore; `purge_expired` then removes the albums, `uploads` rows and the account; routes `DELETE /v1/albums/{id}`, `POST /v1/albums/{id}/restore`, `DELETE /v1/me`, `POST /v1/me/restore`; `DELETE` added to `app.CORS_METHODS` — R13
  (done 2026-12-28; spec-122 T0.5 part: an album still running when the account is deleted finishes, hidden; a queued
  one is never started; restoring the account brings back only the albums hidden with it; a deleted account signs
  in, sees `deleted_at` / `restore_until` on `/v1/me`, and every upload, re-run or consent answers 409)
- [x] W6c note (W6b review): once `Job.deleted_at` exists, `UploadService.rerun` and the three people edits answer
  404 for a deleted album, like the reads (and a re-run of a deleted album is never made) — `test_delete.py::ut_Routes::test_people_edits_and_rerun_of_a_deleted_album_are_404` (done 2026-12-28)
- [x] T6.10 Tests `tests/public_api/test_delete.py` (hidden at once; restored on day 29; purged on day 31 with nothing left in any table or the store; running album 409; another user's 404; quota still counts a deleted album); real: R2 listing empty after purging the trial album — R13
  (tests done 2026-12-28: 33; the real R2 listing waits for ~31 Dec)
- [x] T6.11 (spec-122 W0, counted in spec-122's budget) What the website needs from this API: a machine `code` on every error answer (`public_api/errors.py`, exported to `web/contract/errors.json`); `GET /v1/me` `limits`; `POST /v1/uploads/{id}/resign` (`UploadLinks`); `name` at complete; `accounts.terms_accepted_at` with consent and `DELETE /v1/me/consent`; `GET /v1/albums/{id}/photos/{pid}/save` (`presigned_get(download_as=)`); `PersonOut.links_expire_at`; `content_reports.contact`; `POST /v1/albums/{id}/purge` (`AlbumDeleter.purge_album`); the quota leaves out failed albums (closes the T6.7b note "a free try again for failed albums") — spec-122 R3 R4 R8 R11 R14
  (done 2027-01-02 on `lane/122-w0-service-support`; tests `tests/public_api/test_{error_codes,upload_resume,consent,quota,purge,save_link}.py`, `test_reports.py::ut_ReportContact`)

## W7: Retention, reports, deploy
- [x] T7.1 `RetentionSweeper` in `sim_bench/serving/retention.py`; Modal `sweep` daily. W6b review F4: the 7-day
  clean-up must keep the originals of an upload while a re-run that reads them (`uploads.originals_of`) is queued
  or staging (`rerun_days == retention_days` is allowed, so a re-run accepted at day 6.9 is staged after day 7)
  (done 2026-12-28: counted from `completed_at`, or `created_at` for an upload never completed; also kept while the
  upload's own job is queued or staging; `uploads.originals_deleted_at` marks a swept upload, and then the album
  offers no re-run (`rerun_until` null, re-run 410); the daily `sweep` also runs `AlbumDeleter.purge_expired` —
  `tests/serving/test_retention.py` 13)
- [x] T7.2 `POST /v1/reports` → `ContentReport` (done 2026-12-28: `ReportService` in `public_api/reports.py`; only
  a photo of one of the account's albums not deleted (else 404); reason cleaned, at most `max_report` 1000 (422);
  at most `reports_per_day` 20 per account in 24 h (429); a deleted account 409 — `tests/public_api/test_reports.py` 18)
- [~] T7.3 Modal `public_api` web endpoint, secrets from `albumify-cloud`, `/health` (code ready 2026-12-28:
  `public_api` (`@modal.asgi_app(label="albumify-api")`, `@modal.concurrent(max_inputs=20)`) on the cpu app with
  `api_image` (no torch); `tests/serving/test_modal_images.py` checks the image installs what the code imports.
  The deploy waits for ~31 Dec; `CLERK_ISSUER` must be added to the `albumify-cloud` secret first)
- [x] T7.5 Event-started queue (SIGHTING-164): `QueueWatcher` + `QueueKick`; `UploadService.complete` kicks; Modal `watch_queue` (no schedule) + `sweep_queue` daily replace `dispatch` every 30 s. Tests `tests/serving/test_queue_watcher.py`, `tests/serving/test_no_fast_db_schedule.py`, `tests/public_api/test_uploads.py` (kick); real: Neon compute drops to 0 within ~10 min of the 50-photo trial ending — R9
  (code and tests done 2026-12-19, commit `a4b7878`; re-run 2026-12-28 with the dispatcher and watcher skipping
  deleted queued jobs, and `sweep` added to the schedule guard; the real Neon check waits for ~31 Dec)
- [x] T7.4 Tests `tests/serving/test_retention.py`, `tests/public_api/test_reports.py`; real deploy + secret scan — R14 R15
  (tests done 2026-12-28; `scripts/secret_scan.py --env D:/sim-bench/.env --since main`: 0 hits on the tree and this
  branch's history; the real deploy, `/health` and a scan of the deployed image's logs wait for ~31 Dec)

## W8: Gate v2 debt (owner decision 35, pre-merge; 2027-01-01)
- [x] T8a.1 Shared boundary logging: `sim_bench/utils/boundary_log.py` `log_boundary(kind, id)`; public API middleware `public_api/request_log.py`; Modal functions and serving job handlers wrapped — `tests/public_api/test_request_log.py` 5
- [x] T8a.2 Thin steps: `select_best` -> `album/best_picker.py` `BestPicker.calc`; `cluster_scenes` -> `album/scene_clusterer.py` `SceneClusterer.calc` (randomized old-vs-new equivalence; Budapest gate)
- [x] T8a.3 Domain leak: `run_rows` moved to `serving/`; `pipeline.context` reclassified in the engine contract (G1)
- [x] T8a.4 Complexity, size and nesting FAILs split into named functions / tables (76 -> 0); gate exit 0 on `--base main`
- [x] T8a.5 Full suite, Budapest gate, REVIEW.md section "2027-01-01 — Gate v2 debt pass" with SOLID; follow-ups G1-G7 in TODO.md

**Checkpoint:** `python -m scripts.review_gate --base main` exits 0; full suite 0 failed; Budapest green.

## Close-out
- [x] T8.1 One invited account: 200 photos from upload to album on the deployed API (real data)
- [ ] T8.2 Full suite, `needs_neon` parity, Budapest gate, `/code-review` → REVIEW.md
