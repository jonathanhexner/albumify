# spec-120 — Accounts and a public API: signed-in users upload a trip and get their album

**Status:** In Progress (W1-W2 done 2026-11-22, W3-W4 done 2026-11-28; re-planned 2026-11-29: new W5 one run record, code and tests done 2026-11-29, real trial pending; W6 re-planned 2026-12-19 for owner decisions D3, D4 and roadmap 13-16, then for the owner's W6 answers: delete keeps a 30-day copy, Best 5/10/20/30/50, re-run at launch; W6a code and tests done 2026-12-20, real checks wait for Neon ~31 Dec; W6b code and tests done 2026-12-27 (people edits, re-run), the album-name move T6.7a waits for the trip-name decision) · **Created:** 2026-11-22 · **Roadmap:** Stage C, next (productization plan steps 3-4) · **Plan:** [productization plan](../../docs/project/productization_plan_2026-11-22.html) · **Continues:** [spec-106](../106-albumify-web-showcase/spec.html) (public service), [spec-119](../119-repository-layer/spec.md) (repository slice)

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

A signed-in user (invite only at launch) uploads up to 1,000 trip photos, the GPU curates them, and the album stays
in their account until they delete it. A new small public API serves the coming Next.js website; today's FastAPI
stays frozen for the owner's Streamlit app. Costs are capped per account and in total.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ◐ partly | Every endpoint except `/health` needs a valid sign-in token from the hosted provider (Clerk); a missing, expired or forged token gets 401 | `tests/public_api/test_auth.py` (signed test keys: valid, expired, wrong issuer, tampered) |
| R2 | ● done | Only invited emails get an account (anyone else 403 "on the waiting list"), and no upload is accepted until the account has recorded face-grouping consent (was R2 + R3) | `tests/public_api/test_accounts.py::test_uninvited_email_is_waitlisted`, `test_upload_needs_face_consent`, `tests/public_api/test_uploads.py::test_no_upload_without_face_consent` |
| R4 | ◐ partly | A user sees, edits and deletes only their own albums, people and photos; another user's answers 404 | `tests/public_api/test_isolation.py` (two users, every endpoint, W6 routes added), also in the `needs_neon` parity run |
| R5 | ● done | Uploads go straight to R2 with signed URLs; limits are checked before any compute: ≤ 1,000 photos, ≤ 25 MB each, ≤ 6 GB total, JPEG/HEIC/PNG/WebP | `tests/public_api/test_uploads.py`; real R2: `tests/storage/test_object_store.py::test_real_r2_signed_put` (signed PUT accepted, other size or type refused) |
| R6 | ● done | Creating an upload returns the expected wait (upload + processing minutes) and where it runs; every upload runs on the GPU (owner, 2026-11-28: the CPU takes 16.8 s a photo) | `tests/public_api/test_uploads.py::test_estimate_and_runner_by_size` |
| R7 | ● done | Quota per account per calendar month: 3 albums and 3,000 photos, over it 429 with the reset date; global spend cap $50 a month, a job that would pass it is refused, alert logged at 80 % (was R7 + R8) | `tests/public_api/test_limits.py::test_monthly_quota`, `test_spend_cap_and_alert` |
| R9 | ◐ re-done (SIGHTING-164) | Jobs wait in the database and a dispatcher starts them in order, at most N at once, restarting loses nothing; it is woken by an upload's completion and stops when the queue is empty, so Neon sleeps when nobody uses the site (no schedule touching Neon faster than every 10 min); uploaded originals become 768 px inputs (EXIF kept) on Modal's CPU before the GPU run (was R9 + R10) | `tests/serving/test_dispatcher.py`, `tests/serving/test_queue_watcher.py`, `tests/serving/test_no_fast_db_schedule.py`, `tests/serving/test_upload_stager.py`; real: 50 uploaded photos staged and run to a succeeded job (album not readable: R16) |
| R10 | ◐ partly (code + tests 2026-12-20; real trial ~31 Dec) | Every photo of a finished album has a 768 px display copy (`jobs/<job>/display/`, owner D4: every photo) and a 2048 px view copy for the full-size view (`jobs/<job>/view/`, owner 2026-12-20 choice B), and every face in a person a crop (`jobs/<job>/faces/`). View copies are made while staging, the only step that holds the originals; the location (GPS) is removed from every copy a user sees, display and view alike; each job owns its copies. The API hands out signed links that expire after 1 hour, never a public URL | `tests/control/test_local_renders.py::test_every_photo_gets_a_display_copy`, `tests/serving/test_upload_stager.py::test_view_copy_is_2048_px_without_gps`, `tests/control/test_loader_builder.py::ut_ResultsLoader::test_view_keys_recorded`, `tests/public_api/test_album_reads.py::test_photo_links_are_signed_and_expire`; real: the 50-photo trial finds 50 display and 50 view copies in R2 |
| R11 | ◐ partly | Reads: album list and one album (with its live progress from `run_steps` while it runs); this month's usage on `/v1/me`; photos `?best=N`, N one of 5, 10, 20, 30, 50 (default 30: the spec-118 ranking across scenes, up to 2 per scene; the website shows one button per size, owner 2026-12-19) or `all`, each with a true reason from one wording rule (built from the photo's own facts, never naming faces or light), scene and capture time; people, with small groups listed under "Smaller groups" (never hidden) and "not a person" groups left out (W6b); developer data (scores, per-photo decisions, step timings) for any album the user owns (roadmap 13, 16). Each takes at most 2 database queries besides the sign-in account lookup; under 1 s on Neon for 1,000 photos. The browser can call the API and fetch from R2 from the website's address only (CORS) | `tests/public_api/test_album_reads.py`, `tests/public_api/test_isolation.py::ut_QueryCounts`, `tests/public_api/test_cors.py`; real: a 1,000-photo album on a probe account opens in under 1 s on Neon |
| R12 | ◐ partly (code and tests done 2026-12-27; a real re-run on Modal waits for ~31 Dec) | Launch edits (owner D3, reverses "rename only"): rename a person, merge people, mark a group "not a person"; each changes the rows at once and is logged in `user_edits`. Re-run an album with another style (roadmap 14, at launch per owner 2026-12-19): same photos, a new album, counts against the quota, allowed while the originals are kept (7 days). Split off, move a photo and undo come after launch | `tests/public_api/test_people.py` (rename, merge, not a person, another user's person 404, every edit logged), `tests/public_api/test_rerun.py` (new album from the same inputs, quota counted, refused after 7 days, another user's album 404) |
| R13 | ◐ partly (code and tests done 2026-12-28; real R2 purge ~31 Dec) | Deleting an album hides it at once (reads 404, gone from the list) and keeps a copy for 30 days, during which the user can restore it; after 30 days the daily sweep removes its rows, display copies, face crops, original uploads and its claim on the Modal inputs (owner 2026-12-19). Deleting the account hides every album the same way and removes the account after 30 days. A deleted album still counts against the month's quota; one still running answers 409; after the purge a listing finds nothing left | `tests/public_api/test_delete.py` (hidden at once, restored on day 29, purged on day 31 with nothing left in any table or the store); real R2 listing after the purge |
| R14 | ◐ partly (code and tests done 2026-12-28; real sweep ~31 Dec) | Original uploads are deleted 7 days after upload (kept while a queued or staging job, its own or a re-run, still reads them); the 768 px working copies on Modal are deleted 7 days after their last use (the existing daily `purge_inputs`, `serving/input_retention.py` `RETENTION_DAYS = 7`); albums and their 768 px and 2048 px copies stay until the user deletes them | `tests/serving/test_retention.py` (clock moved 8 days) |
| R16 | ◐ partly | Every run, the owner's or an upload, gets its run record when it is created, from one shared function: the job, its album and run rows, and its planned steps. An uploaded album is readable through the public API once the worker ends; a public job without its run record fails loudly; public albums never appear in the owner's Albums page | `tests/serving/test_run_record.py` (the real `WorkerPersister` on a saved run output, then `PublicAlbumRepo`); real: `scripts/public_upload_trial.py` passes only if album, photos and people read back |
| R17 | ◐ partly | One table, `run_steps`, holds each run's steps: a row per planned step at creation, updated when the step starts and ends (status, start, end, duration, error). It is the only per-step record: `jobs.progress` keeps only the live in-step fraction, `pipeline_runs.completed_steps` is no longer written; older runs are copied in once (runs with no job, from before spec-116, keep theirs read-only) | `tests/serving/test_run_steps.py` (plan, success, failure, a crash leaves a started step); real GPU run: 38 rows, all completed |
| R15 | ◐ partly (report route done 2026-12-28; deploy code ready, real deploy ~31 Dec) | A user can report an album photo; the public API runs on Modal at a public URL with a health check, keys only from the Modal secret | `tests/public_api/test_reports.py`; real deploy: `/health` 200, secret scan 0 hits |

**Definition of done:** every requirement ● with their checks green on SQLite and Neon, one real invited account takes 200 photos
from upload to album on the deployed API, `/code-review` REVIEW.md has no High open, Budapest gate 11/11.

## 3. Plan

```mermaid
flowchart TD
  S1["<b>● W1: Accounts and sign-in</b><br/><i>public_api/auth.py, public_api/accounts.py (new); control/models.py</i>"] --> C1{{"check R1 R2 R3"}}
  C1 --> S2["<b>● W2: Ownership and fast reads</b><br/><i>control/models.py (Job.owner_id); public_api/album_repo.py (new)</i>"]
  S2 --> C2{{"check R4 R11"}}
  C2 --> S3["<b>● W3: Uploads, limits, quota, spend cap</b><br/><i>public_api/uploads.py, public_api/limits.py (new); storage/object_store.py</i>"]
  S3 --> C3{{"check R5 R6 R7"}}
  C3 --> S4["<b>● W4: Job queue and staging on Modal</b><br/><i>serving/dispatcher.py, serving/upload_stager.py (new); serving/modal_app.py, serving/run_watchdog.py</i>"]
  S4 --> C4{{"check R9"}}
  C4 --> S5["<b>◐ W5: One run record and step telemetry</b><br/><i>serving/run_record.py (new); control/models.py (run_steps); serving/db_progress.py, serving/worker_persister.py, api/services/pipeline_service.py, public_api/uploads.py</i>"]
  S5 --> C5{{"check R16 R17"}}
  C5 --> S6["<b>◐ W6a: Album reads, view copies, photo links</b><br/><i>public_api/album_repo.py, public_api/schemas.py, public_api/app.py; serving/upload_stager.py, serving/staging.py; control/local_renders.py, control/loader.py, control/models.py; album/tiers.py (used)</i>"]
  S6 --> C6{{"check R10 R11"}}
  C6 --> S6b["<b>○ W6b: Launch edits and re-run</b><br/><i>public_api/album_repo.py, public_api/uploads.py, public_api/app.py; control/models.py</i>"]
  S6b --> C6b{{"check R4 R12"}}
  C6b --> S6c["<b>◐ W6c: Delete with a 30-day copy, restore, purge</b><br/><i>public_api/deleter.py (new), public_api/accounts.py, public_api/app.py; control/models.py</i>"]
  S6c --> C6c{{"check R13"}}
  C6c --> S7["<b>◐ W7: Retention, reports, deploy; event-started queue (deploy ~31 Dec)</b><br/><i>serving/retention.py, serving/queue_watcher.py, serving/queue_kick.py (new); serving/modal_app.py</i>"]
  S7 --> C7{{"check R9 R14 R15"}}
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S1,S2,S3,S4 done
  class S5,S6,S6b,S6c,S7 todo
  class C1,C2,C3,C4,C5,C6,C6b,C6c,C7 check
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class PublicApp {
    <<API>>
    ✚ /v1/me  GET · DELETE
    ✚ /v1/uploads  POST · complete
    ✚ /v1/albums  list · one · DELETE · restore
    ✚ /v1/albums/id  photos?best · people · developer · rerun
    ✚ /v1/albums/id/people  rename · merge · not-a-person
    ✚ /v1/reports  POST
  }
  class AuthVerifier {
    ✚ verify(token) Claims
  }
  class AccountRepo {
    ✚ get_or_create(claims) Account
    ✚ record_consent(account_id)
    ✚ require_active(account)
  }
  class UploadService {
    ✚ create(account, files) UploadTicket
    ✚ complete(account, upload_id) str
    ✚ rerun(account, job_id, style) str
  }
  class PublicAlbumRepo {
    ✚ album(account_id, job_id) AlbumView
    ✚ photos(account_id, job_id, best) List
    ✚ people(account_id, job_id) List
    ✚ developer(account_id, job_id) DeveloperView
    ✚ rename_person(account_id, job_id, person_id, name)
    ✚ merge_people(account_id, job_id, into, others)
    ✚ mark_not_a_person(account_id, job_id, person_id)
  }
  class AlbumTiers {
    calc(inputs) TierResult
  }
  class AlbumDeleter {
    ✚ delete_album(account_id, job_id)
    ✚ restore_album(account_id, job_id)
    ✚ delete_account(account_id)
    ✚ restore_account(account_id) int
    ✚ purge_expired(now) PurgeResult
  }
  class LocalRenders {
    ✎ calc(inputs) LocalRendersResult
  }
  class Person {
    label: str
    ✚ not_a_person: bool
  }
  class UserEdit {
    ✎ kind: str
    payload: dict
  }
  class QueueWatcher {
    ✚ run() WatchResult
  }
  class QuotaGuard {
    ✚ check(account_id, n_photos)
  }
  class SpendGuard {
    ✚ allows(dollars) bool
  }
  class JobDispatcher {
    ✚ tick() int
    ✚ live() int
    ✚ queued(limit) List
  }
  class UploadStager {
    ✎ calc(StageInputs) StageResult
  }
  class Photo {
    display_key: str
    ✚ view_key: str
  }
  class RetentionSweeper {
    ✚ calc(SweepInputs) SweepResult
  }
  class Job {
    status: str
    ✚ owner_id: str
    ✚ deleted_at: datetime
  }
  class R2ObjectStore {
    delete_prefix(prefix) int
    ✚ presigned_put(key, size, content_type) str
    ✚ presigned_get(key) str
    ✚ sizes(prefix) Dict
    ✚ under(base) R2ObjectStore
  }
  class RunWatchdog {
    ✎ reconcile() int
  }
  class InputStore {
    ✚ key_for_bytes(data, stem) str
  }
  class JobRepo {
    create(job_id, runner) Job
  }
  class RunRecords {
    ✚ create(inputs, api_session) str
  }
  class RunStepRepo {
    ✚ plan(job_id, steps)
    ✚ start(job_id, position, step)
    ✚ end(job_id, position, step)
    ✚ done(job_id) List
  }
  class PipelineExecutor {
    ✎ execute(context, step_names)
  }
  class DbProgressWriter {
    ✚ on_start(position, step, steps)
    ✎ on_step(step_result)
  }
  class WorkerPersister {
    ✎ calc(inputs) PersistResult
  }
  class DetachedModalRemote {
    start(job_id, keys, spec, manifest)
  }
  class PipelineService {
    delete_run(run_id) Dict
    ✎ start_pipeline(album_id) str
    ✎ list_runs() List
    ✎ live(run) Dict
  }
  PublicApp --> AuthVerifier
  PublicApp --> AccountRepo
  PublicApp --> UploadService
  PublicApp --> PublicAlbumRepo
  PublicApp --> AlbumDeleter
  PublicAlbumRepo --> AlbumTiers
  PublicAlbumRepo --> Person
  PublicAlbumRepo --> UserEdit
  AccountRepo --> AlbumDeleter
  AlbumDeleter --> R2ObjectStore
  WorkerPersister --> LocalRenders
  QueueWatcher --> JobDispatcher
  UploadService --> QuotaGuard
  UploadService --> SpendGuard
  UploadService --> RunRecords
  PipelineService --> RunRecords
  RunRecords --> JobRepo
  DbProgressWriter --> RunStepRepo
  RunRecords --> RunStepRepo
  PipelineExecutor --> DbProgressWriter
  WorkerPersister --> DbProgressWriter
  UploadService --> R2ObjectStore
  PublicAlbumRepo --> Job
  AccountRepo --> PipelineService
  JobDispatcher --> SpendGuard
  JobDispatcher --> RunWatchdog
  JobDispatcher --> DetachedModalRemote
  UploadStager --> R2ObjectStore
  PublicAlbumRepo --> Photo
  UploadStager --> InputStore
  UploadStager --> DetachedModalRemote
  RetentionSweeper --> R2ObjectStore
  RetentionSweeper --> AlbumDeleter
  style PublicApp fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AuthVerifier fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AccountRepo fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style UploadService fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PublicAlbumRepo fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style QuotaGuard fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SpendGuard fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style JobDispatcher fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style UploadStager fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style RetentionSweeper fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AlbumDeleter fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style QueueWatcher fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AlbumTiers fill:#F2F0EC,stroke:#A89F92
  style LocalRenders fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style Person fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style UserEdit fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style Job fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style R2ObjectStore fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style RunWatchdog fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style InputStore fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style JobRepo fill:#F2F0EC,stroke:#A89F92
  style RunRecords fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style RunStepRepo fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PipelineExecutor fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style DbProgressWriter fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style WorkerPersister fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style DetachedModalRemote fill:#F2F0EC,stroke:#A89F92
  style PipelineService fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
```

Also new, not drawn: tables `Account`, `Invite`, `ContentReport`, `Upload`, `RunStep` (`run_steps`, W5) (in `control/models.py`), `Limits` (values from
`configs/public.yaml`), `SubmitInputs.owner_id`. `JobService` needs no change: `UploadService.complete` queues the job through `JobRepo.create(owner_id)` (T4.1).

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `sim_bench/public_api/app.py` | `PublicApp` (FastAPI app) | The ~11 public routes; every route resolves the account first (built: `/health`, `/v1/me`, `/v1/me/consent`, `/v1/uploads`, `/v1/uploads/{id}/complete`; album routes in W6a-W6c) | route functions | `app` | ● |
| `sim_bench/public_api/auth.py` | `AuthVerifier` | Verify the provider's JWT against its published keys (JWKS); return the claims | `verify(token)` | `issuer`, `jwks_url`, cached keys | ● |
| `sim_bench/public_api/accounts.py` | `AccountRepo` | Account from claims, invite check, consent, delete everything (built: all but `delete_everything`, W5) | `get_or_create`, `record_consent`, `delete_everything` | `db` | ● |
| `sim_bench/public_api/limits.py` | `Limits`, `QuotaGuard`, `SpendGuard` | Upload limits, monthly quota, monthly spend cap and 80 % alert; counted over completed uploads | `load_limits`, `check`, `used_this_month`, `spent_this_month`, `allows` | values from `configs/public.yaml` | ● |
| `sim_bench/public_api/uploads.py` | `UploadService` | Signed upload URLs, size/type/count checks, estimate, then a queued job | `create`, `complete`, `estimate` | `store`, `jobs`, `limits`, `quota`, `spend` | ● |
| `sim_bench/public_api/album_repo.py` | `PublicAlbumRepo` | Every public read, owner-filtered, at most 2 queries each (spec-119 slice); W6 changes in the modified-files table | `list`, `album`, `photos`, `people`, `rename_person` | `session` | ● |
| `sim_bench/public_api/schemas.py` | response models | What the website receives: account, upload ticket, album, photo, person (built: account, upload ticket; W6 in the modified-files table) | — | — | ● |
| `sim_bench/public_api/deleter.py` | `AlbumDeleter`, `DeleteRefused`, `PurgeResult` | Delete hides an album (`jobs.deleted_at`), restore clears it within 30 days; the account the same (its albums share its `deleted_at`); `purge_expired` removes albums deleted over 30 days ago everywhere (`uploads/<id>/` and the row, `jobs/<id>/`, the run and album rows via `run_rows.py`, reports, the job row last, its Modal inputs claim) and accounts deleted over 30 days ago; holds an album still counted this month or being made; 409 while being made | `delete_album`, `restore_album`, `delete_account`, `restore_account`, `purge_expired`, `restore_until` | `db`, `limits`, `jobs_store`, `uploads_store`, `release_inputs` | ● |
| `sim_bench/api/database/run_rows.py` | — | A run's rows in the API tables and its album once unused, removed one way (light: the purge on Modal's small image and `PipelineService.delete_run` share it) | `delete_run_rows`, `delete_album_if_empty` | — | ● |
| `scripts/r2_cors.py` | — | Set the R2 bucket's browser-access rule for signed PUT and GET from the website's addresses; admin token from the environment; dry run by default | `main`, `cors_rules`, `apply_rules` | — | ● |
| `scripts/copy_run_to_account.py` | — | Copy a real run (rows and R2 objects) under a new job id owned by a probe account, for the 1,000-photo timing check; dry run by default | `main` | — | ○ |
| `sim_bench/serving/dispatcher.py` | `JobDispatcher` | Start queued public jobs in order, at most `max_running`, within the spend cap; one atomic claim per job; watchdog first | `tick`, `live`, `queued` | `max_running`, `spend`, `watchdog` | ● |
| `sim_bench/serving/queue_watcher.py` | `QueueWatcher`, `WatchResult` | Call `JobDispatcher.tick()` every `poll_s` while public jobs are queued or live; exit when the queue is empty; hand off to a successor at `max_s` (SIGHTING-164) | `has_work`, `run` | `dispatcher`, `poll_s`, `max_s` | ● |
| `sim_bench/serving/queue_kick.py` | `QueueKick`, `ModalQueueKick`, `NoKick` | Wake the queue watcher without waiting; a failed kick is logged, never fails the upload (the daily sweep catches it) | `kick` | `app_name`, `kicks` | ● |
| `sim_bench/serving/upload_stager.py` | `UploadStager`, `launch_upload_job` | Originals in R2 → 768 px inputs + manifest, EXIF kept; unreadable files skipped; then mark running and start the GPU run | `calc(StageInputs)`, `launch_upload_job` | `uploads`, `inputs` | ● |
| `scripts/public_upload_trial.py` | — | Real trial: probe account, signed PUTs to R2, complete, wait for the deployed `dispatch`; passes only when the album, photos and people read back (W5) | `main`, `read_back` | — | ● |
| `sim_bench/serving/run_record.py` | `RunRecords`, `RunInputs` | The one place a run is created, for every entry point: the `jobs` row (or the caller's own job checks), the fixed run spec, one `run_steps` row per planned step, the `albums` + `pipeline_runs` rows; undone if any part fails | `create(RunInputs, api_session, create_job=None) -> run id` | `db` | ● |
| `sim_bench/control/run_steps.py` | `RunStepRepo` | The `run_steps` rows: plan, step start and end, read back, copy older runs in | `plan`, `start`, `end`, `rows`, `done`, `has_rows`, `backfill` | `db` | ● |
| `scripts/backfill_run_steps.py` | — | One-shot: older jobs' recorded steps into `run_steps` (dry run by default) | `backfill`, `main` | — | ● |
| `sim_bench/serving/retention.py` | `RetentionSweeper`, `SweepInputs`, `SweepResult` | Delete originals 7 days after upload, never while a queued or staging job (its own, or a re-run through `originals_of`) still reads them; mark `uploads.originals_deleted_at` | `calc(SweepInputs)`, `due(now)` | `db`, `uploads`, `retention_days`, `clock` | ● |
| `sim_bench/public_api/reports.py` | `ReportService`, `ReportRefused` | `POST /v1/reports`: one `content_reports` row for a photo of the account's own album; reason bounded, 20 a day | `report` | `db`, `limits`, `wording`, `clock` | ● |
| `scripts/secret_scan.py` | — | Search the tree and a branch's history for an env file's secret values; prints key names and counts only | `secrets_of`, `scan`, `main` | — | ● |
| `configs/public.yaml` | — | Limits, quota, spend cap, concurrency, retention days | — | — | ● |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `sim_bench/control/models.py` | `Job`; new `Account`, `Invite`, `ContentReport`, `Upload`, `RunStep` | jobs have no owner; no account tables; steps only in `jobs.progress` JSON | `Job.owner_id` (indexed); new tables (`uploads`: W3, quota and spend are counted over it); `Job.run_spec`; `run_steps` (job_id, position, step, status, started_at, ended_at, duration_ms, error), deleted with its job (W5) | R2 R3 R4 R7 R15 R16 R17 | ● |
| `sim_bench/control/jobs.py` | `JobRepo.create` | job made without an owner | ✚ `owner_id`, `n_inputs`, set in the same transaction as the row; W6b review: a public job with `user_edits` is never re-queued in place (`EditsWouldBeLost`) | R4 R12 | ● |
| `sim_bench/storage/object_store.py` | `R2ObjectStore`, `ObjectStore` | put / get / list / delete only | ✚ `presigned_put`, ✚ `presigned_get` (size and type fixed in the signature; SigV4 only, refused otherwise), ✚ `sizes`, ✚ `under` | R5 R11 | ● |
| `sim_bench/serving/staging.py` | `downsample`, ✚ `open_photo`, ✚ `downsample_image` | resizes a file on disk | the same resize from bytes in memory (an upload, opened once by `open_photo`; HEIC registered lazily), several sizes from one decode by `downsample_image`; W3's `downsample_bytes` and `pixel_size` removed in W6a (no callers left) | R9 R10 | ● |
| `sim_bench/serving/input_store.py` | `InputStore` | key from a file on disk | ✚ `key_for_bytes`: the same key for the same bytes | R9 | ● |
| `sim_bench/serving/db_progress.py` | `DbProgressWriter.on_step`, ✚ `on_start` | appends each finished step to the `jobs.progress` JSON | writes the step's `run_steps` row when it starts and ends (rows fixed to the executed list at the first start); `jobs.progress` keeps only the live fraction and heartbeat | R17 | ● |
| `sim_bench/pipeline/executor.py`, `sim_bench/pipeline/run.py`, `sim_bench/serving/curate_job.py` | `PipelineExecutor.execute`, `execute_spec`, `run_pipeline`, `JobCurator.calc` | only a step-complete callback | ✚ `on_step_start(index, step, executed_steps)`, passed through to the worker's progress writer | R17 | ● |
| `sim_bench/serving/pipeline_runner.py` | `SpecBuilder.calc`, ✚ `spec` | reads `pipeline.yaml` and places devices in one call | `spec(pipeline)` reads the steps and parameters alone (no step imports), so a run is fixed when created | R16 | ● |
| `sim_bench/serving/upload_stager.py` | `launch_upload_job` | starts the GPU run with no spec (the worker reads `pipeline.yaml` itself) | passes `jobs.run_spec`, fixed at creation | R16 | ● |
| `sim_bench/control/jobs.py` | `JobRepo.runners`, ✚ `public_ids` | every job | `owners_only`; the ids of public jobs | R16 | ● |
| `sim_bench/serving/worker_persister.py` | `write_run_rows`, `WorkerPersister.calc` | no `pipeline_runs` row: returns False silently; copies step timings into `pipeline_runs.completed_steps` | a public job without its run record fails with the reason; step timings stay in `run_steps` | R16 R17 | ● |
| `sim_bench/api/services/pipeline_service.py`, `sim_bench/api/routers/pipeline.py` | `start_pipeline`, `list_runs`, `live`, run status route | creates `jobs` and `pipeline_runs` itself; lists every run; steps from `pipeline_runs.completed_steps` | creates the run through `RunRecords.create`; lists only the owner's runs (`owner_id` NULL); steps and step count from `run_steps` (✚ `steps`, ✚ `n_steps`) | R16 R17 | ● |
| `sim_bench/public_api/uploads.py` | `UploadService.complete` | creates only the `jobs` row | creates the run through `RunRecords.create`; T6.7a: the trip name given at `create` (optional, `uploads.name`) goes to `jobs.name`; none = the album is named by its photos' dates (`names.py`) | R16 | ● |
| `sim_bench/public_api/names.py` (new) | `clean_text`, `dates_name` | person names cleaned inside `album_repo.py`; albums named "Upload, <date>" | one cleaning rule for person and album names; an album without a trip name named "12-19 Jul 2026" from its photos' dates (months from the wording file) | R11 | ● |
| `sim_bench/public_api/uploads.py` | `UploadService` | no re-run | ✚ `rerun`: the owner's album, originals still kept (7 days), quota and spend checked, a new job with `rerun_of` through `RunRecords.create`, then a queue kick; the re-run's own `uploads` row (`originals_of` = the first upload) is what quota and spend count, and the stager reads the first upload's originals; `style` = one of `rerun_styles` (pipelines of `configs/pipeline.yaml`: default, minimal); 409 not finished, 410 originals past 7 days or gone, 422 style | R12 | ● |
| `sim_bench/serving/run_watchdog.py` | `RunWatchdog.reconcile` | fails a live job whose call is dead | skips a job whose call id changed meanwhile (staging handed it to the GPU run) | R9 | ● |
| `sim_bench/serving/modal_app.py` | Modal functions | `curate_job`, `stage_job` (photos sent from this PC), `purge_inputs` | ✚ `stage_upload`, ✚ `watch_queue` started by each upload + `sweep_queue` daily (W4; was `dispatch` every 30 s, SIGHTING-164); ✚ `public_api` web endpoint (`api_image`, no torch), ✚ `sweep` daily: retention + purge (W7; code ready, deploy ~31 Dec) | R9 R13 R14 R15 | ◐ |
| `sim_bench/public_api/album_repo.py` | `PublicAlbumRepo` | reads the owner app's tables (`image_metric_rows`, `people`); Best 30 = first 30 picks by score; no photo links; rename only | reads the job's own tables (`photos`, `faces`, `job_people`: display and crop keys, capture time, canonical scene, reasons); Best N (5/10/20/30/50) from `AlbumTiers`; deleted albums left out; the album name from `jobs.name` or its dates (T6.7a: no read touches the API tables); signed links; ✚ `developer`, ✚ `merge_people`, ✚ `mark_not_a_person`, each edit logged in `user_edits` in the same transaction (W6b done: 409 while the album is being made, "not a person" groups left out of `people`; deleted albums left out comes with W6c) | R10 R11 R12 | ◐ |
| `sim_bench/public_api/schemas.py`, `sim_bench/public_api/app.py` | response models, routes | account and upload routes | ✚ album, photo (signed link, reason, scene, time), person (small flag), developer models; album, people-edit, re-run, delete and restore routes, `DELETE /v1/me` (W6b done: `PATCH .../people/{pid}`, `POST .../people/merge`, `POST .../people/{pid}/not-a-person` answer with the people after the edit; `POST .../rerun` 201; `AlbumOut.style`, `rerun_of`; `PATCH` in `CORS_METHODS`) | R4 R11 R12 R13 | ◐ |
| `sim_bench/public_api/accounts.py` | `AccountRepo` | no delete | ✚ `require_active` (`AccountDeleted`, 409), ✚ `get`; deleting everything is `AlbumDeleter.delete_account` (one place; `delete_everything` folded into it) | R13 | ● |
| `sim_bench/control/local_renders.py` | `LocalRenders.calc` | display copies for picks only, copied byte for byte | a display copy for every photo of the album (owner D4: about 0.1 GB per 1,000 photos), re-encoded without the GPS block, Orientation and capture time kept | R10 | ● |
| `sim_bench/serving/upload_stager.py`, `sim_bench/serving/staging.py` | `UploadStager.calc`, ✚ `downsample_image`, ✚ `open_photo` | originals → 768 px inputs only | ✚ also a 2048 px view copy per photo into `jobs/<job>/view/<photo>.jpg`; each original opened once, both sizes from it, GPS block removed from the view copy; view-copy uploads in parallel and finished before the GPU run; a failed upload fails the job; about 0.8 GB per 1,000 photos; staging 1,000 photos under 15 min (measured) | R10 | ● |
| `sim_bench/serving/job_service.py` | `_discard_partial_results` | clears `results/`, `display/`, `faces/` | also `view/` | R10 | ● |
| `sim_bench/control/loader.py`, `sim_bench/control/models.py` | `ResultsLoader`, `Photo` | `display_key` from the `display/` listing | ✚ `Photo.view_key` from the `view/` listing, the same way (added to existing tables by `_add_missing_columns`) | R10 | ● |
| `sim_bench/public_api/app.py` | CORS, `create_app` | no CORS; repo and signer not injectable | ✚ CORS for the website's addresses (`site_origins`, `site_origin_regex`; GET and POST until W6b/W6c add PATCH and DELETE); R2 bucket rule by `scripts/r2_cors.py`; `create_app(..., albums, links, limits)`; `AlbumOut` names the album `name` (not `title`), its failure `error` in fixed words | R11 | ● |
| `sim_bench/serving/modal_app.py` | `stage_upload` | stager gets uploads + inputs | passes the job store for view copies | R10 | ● |
| `sim_bench/public_api/limits.py` | `Limits` | upload, quota and spend fields | ✚ `view_edge`, `link_minutes`, `small_group_faces`, `best_sizes`, `best_default`, `max_per_moment`, `site_origins` (`$ALBUMIFY_SITE_ORIGINS` overrides), `site_origin_regex`, `cors_max_age_s` | R10 R11 | ● |
| `sim_bench/control/models.py` | `Person` (`job_people`), `UserEdit`, `Job`, `Account` | no way to hide a group; edit kinds promote, demote, rename; no soft delete | ✚ `Person.not_a_person`, ✚ `Job.rerun_of`, ✚ `Upload.originals_of` (W6b, done), ✚ `Job.deleted_at`, ✚ `Account.deleted_at` (W6c) (added to existing tables by `_add_missing_columns`); ✎ kinds + merge, not_a_person (`album_builder.ROW_EDIT_KINDS`: logged, already applied to the rows) | R12 R13 | ◐ |
| `configs/public.yaml`, `sim_bench/public_api/limits.py` | `Limits` | GPU from 300 photos; CPU 3 s a photo (a guess) | `gpu_min_photos: 0` (owner decision); `cpu_seconds_per_photo: 16.8` (measured, spec-110); W6: ✚ `link_minutes: 60`, ✚ `view_edge: 2048`, ✚ `site_origins: []`, ✚ `site_origin_regex`, ✚ `cors_max_age_s: 3600`, ✚ `small_group_faces: 3`, ✚ `best_sizes: [5, 10, 20, 30, 50]`, ✚ `best_default: 30`, ✚ `max_per_moment: 2`, ✚ `restore_days: 30` (W6c), ✚ `rerun_days: 7`, ✚ `rerun_styles: [default, minimal]`, ✚ `max_name: 80`, ✚ `max_merge: 100` (W6b; `rerun_days` may not pass `retention_days`; `max_name` not past the `job_people.label` column) | R6 R10 R11 R12 R13 | ◐ |
| `sim_bench/serving/upload_stager.py`, `sim_bench/serving/run_record.py`, `sim_bench/public_api/wording.py`, `configs/wording/en.yaml` | `StageInputs`, `RunInputs`, `Wording` | the stager reads only the job's own upload; no re-run on a run record; wording sections picked, left_out, errors | ✚ `StageInputs.originals_of` (a re-run reads the first upload's originals, writes its own view copies); ✚ `RunInputs.rerun_of` (written to `jobs.rerun_of` in the same transaction as the run spec); ✚ wording sections `people` (bad_name, merge_none, merge_self, cannot_merge) and `rerun` (not_finished, originals_gone, unknown_style) | R12 | ● |
| `requirements.txt` | — | no JWT library | ✚ `PyJWT[crypto]` (JWKS verification) | R1 | ● |
| `docs/architecture/db_schemas.html`, `docs/architecture/classes.html` | — | no public tables or classes | public accounts and uploads section; public API row | R2-R8 | ● |

## Decisions, risks, non-goals

- **W6 re-plan 2026-12-19** (owner answers on the [status page](https://claude.ai/artifact/5HFGPJWWY31SPxUiuLkie9)): D3 "core" = rename, merge, "not a person" at launch, split / move a photo / undo after; D4 = display copies for every photo; roadmap 13 (developer view for anyone), 16 (small groups shown under "Smaller groups"). Best 30 uses spec-118's `AlbumTiers` here, not in the old API (spec-118 W2 moved). **Public reads and edits use the job's own tables** (`photos`, `faces`, `job_people`): they already hold display keys, crop keys, capture time, canonical scene, reasons and decisions, and a person is one `faces.person_id` per face, so merge is one UPDATE. The owner app keeps its `people` / metric tables; public albums never appear there (R16).
- **Owner W6 answers 2026-12-19** ([sign-off page](https://claude.ai/artifact/HHYJTTZM41XviPrk2ei2ja)): approved with one change: delete keeps a copy for 30 days, restorable by the user, then purged by the daily sweep. D5: spec-118's ranking stays, but the user picks Best 5, 10, 20, 30 or 50 (one button each, default 30) instead of a fixed Best 30. Re-run with another style at launch (+~1 day, in W6b). Deleted albums still count against the month's quota, so delete-and-retry cannot get round it.
- **Open:** D9 (where the developer switch lives) is a website question; the API serves the data to every owner.
- **Owner decisions 2026-11-29** ([review](w4_gap_review.html)): every run gets its run record when it is created, from one place, with its planned steps; per-step telemetry goes in one `run_steps` table. Resuming a crashed run from its last finished step is a possible future spec (it needs each step's context saved and reloaded); this design leaves room for it (a checkpoint column on the step row). Still open: display copies for every photo or only the best 30 at launch; a trip name at upload.
- **Owner decisions 2026-11-22:** invite list; 3 albums / 3,000 photos a month; $50 a month cap; 1,000 photos per upload;
  originals 7 days, albums until deleted; face consent + delete everything; US region; private albums; rename only.
- **Clerk** for sign-in: it works natively with Next.js, has a free tier and Google + email-link built in; the API only
  verifies its tokens, so switching to Auth.js later touches `auth.py` alone.
- **Originals go to R2, staged on Modal's CPU.** Resizing in the browser would cut a 4 GB upload to ~0.3 GB but needs a
  HEIC decoder in the browser; left to the website spec as an optimisation.
- **The public API is a second FastAPI app,** not new routes on the old one: none of the old routes are reachable
  from the internet. The old API and Streamlit app keep working, frozen.
- **Risks:** 3-5 GB uploads take 20-40 min at home speeds (the website warns, R6); Neon's free 0.5 GB fills at roughly
  300 albums (today 89 MB for 59 runs), so watch it; Modal web endpoints cold-start in seconds.
- **Not in this spec:** the website (next spec), payments, split / move a photo / undo (right after launch), picking quality. **Share links moved in scope 2026-12-20** (ROADMAP decision 18): planned separately with `/prd` (API part: share codes, a no-sign-in read route, turning a link off) and reviewed before building
  (after launch), the privacy-policy text (website spec; it states photos are never used for training).
