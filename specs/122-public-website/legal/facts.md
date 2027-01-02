# Legal drafts: the facts behind every claim (spec-122 W2, owner decision 38)

Every sentence in `privacy.md`, `terms_beta.md` and `consent_faces.md` that says what the service does is backed by
a row here. Checked against the code on `lane/122-w2-public-pages` (origin/main 4ed33a25), 2 January 2027.
Where the code does not settle a point, the row says **not fixed in code** and the draft avoids the claim.

## What is kept and for how long

| # | Claim in the drafts | Evidence (code / config) |
|---|---|---|
| F1 | Original photos are deleted 7 days after the upload finishes (kept longer only while an album still waiting to start needs them) | `configs/public.yaml` `retention_days: 7`; `sim_bench/serving/retention.py` `RetentionSweeper.due` (cutoff = completed or created + `retention_days`; kept while a job is queued or staging); run daily by `modal_app.py::sweep` (`modal.Period(days=1)`) |
| F2 | The smaller working copies (768 px, with their photo details) are deleted once no album has used them for 7 days | `sim_bench/serving/input_retention.py` `RETENTION_DAYS = 7`, `purge`; daily `modal_app.py::purge_inputs` |
| F3 | An album keeps a screen copy (768 px) and a full-view copy (2048 px) of each photo, both **without the location**; these stay until the album is deleted | `sim_bench/control/local_renders.py:150` `downsample_image(..., drop_gps=True)` (display); `sim_bench/serving/upload_stager.py:225` (view, `drop_gps=True`); `sim_bench/serving/staging.py` `GPS_IFD` (the GPS block is dropped, or all EXIF if it cannot be rewritten) |
| F4 | The date and place a photo was taken are kept as numbers in our database to order and group the album; they are never shown or put in a saved copy | `sim_bench/control/models.py` `Photo.taken_at`, `Photo.lat`, `Photo.lon`; not in any answer schema (`sim_bench/public_api/schemas.py` has no `lat` / `lon`); Save uses the view copy (F3; `album_repo.py` `save_key`) |
| F5 | For each face found: its box in the photo, a small face picture (crop) and which group it belongs to; stored with the album | `models.py` `Face` (`bbox`, `crop_key`, `person_id`), `Person` (`label` = the name you give); crops written by `local_renders.py` to `jobs/<id>/faces/` |
| F6 | A face fingerprint (a list of numbers describing a face, used to group faces) is computed for each face | `sim_bench/pipeline/steps/extract_face_embeddings.py:191` (`feature_type: face_embedding`); per album also `results/embeddings.npy` (`sim_bench/serving/job_store.py` `write_results`; `worker_persister.py` `RESULT_FILES`) |
| F7 | Face fingerprints and photo scores are also kept in a shared feature cache, keyed by the photo's content and file name. They are removed when an album is removed ("delete for good now" at once, else the 30-day purge), unless another album (any account) still holds the same photo; then with the last such album. Every such row is also deleted once nothing has used it for 7 days. Rows of the owner's own runs on plain folders are not touched | SIGHTING-173 (fixed 2027-01-02). Cache: `sim_bench/serving/curate_job.py` `feature_cache_config` (the one database); key `staged:<sha16>/<name>.jpg` (`sim_bench/pipeline/cache_handler.py` `CONTENT_PREFIX`). On purge: `sim_bench/public_api/deleter.py` `AlbumDeleter._purge_job` -> `_unshared_folders` (photo folders no other job's `photos.input_key` names) -> `_delete_api_rows` -> `sim_bench/serving/feature_retention.py` `forget`; a failure keeps the album to purge again. Expiry: `AlbumDeleter.expire_cache` (end of `purge_expired`, daily `modal_app.py::sweep`; `configs/public.yaml` `retention_days: 7`) -> `feature_retention.expire` (`last_accessed`, moved on by a read at most once a day: `feature_retention.UsageCacheHandler`, the worker's cache handler in `curate_job.py`). Tests: `tests/public_api/test_purge_features.py`, `tests/serving/test_feature_retention.py` |
| F8 | The worker's own working folder on Modal (`albumify-jobs`: results bundle with the face fingerprints, face pictures) is removed within a day of the album's removal | SIGHTING-173. `sim_bench/serving/job_scratch.py` `JobScratch.remove` (the daily `modal_app.py::sweep` mounts the Volume and passes it as `AlbumDeleter(remove_scratch=...)`), and `JobScratch.remove_orphans` in the same sweep for albums "delete for good now" removed from the API (no Volume there): `up-...` folders whose job row is gone. Tests: `tests/serving/test_job_scratch.py`, `test_purge_features.py::ut_RemoveScratch` |
| F9 | Albums are kept until you delete them | `sim_bench/public_api/deleter.py` (no age-based removal of live albums); spec-120 decisions 2026-11-22 "albums until deleted" |
| F10 | A deleted album is hidden at once, can be restored for 30 days, then the daily sweep removes its copies, face pictures, rows, reports and uploads | `configs/public.yaml` `restore_days: 30`; `deleter.py` `delete_album`, `restore_album`, `purge_expired`; `modal_app.py::sweep` |
| F11 | "Delete for good now" removes an album at once; a bare count row (no file names, no name) stays until the month is over so the monthly limit still holds | `deleter.py` `purge_album` (docstring: file names and name wiped); `tests/public_api/test_purge.py` |
| F12 | A deleted album still counts toward this month's limit | `configs/public.yaml` comment on `restore_days`; `sim_bench/public_api/limits.py` `QuotaGuard.used_this_month` |
| F13 | Deleting the account hides every album at once; within 30 days it can be restored; then everything is removed | `deleter.py` `delete_account`, `restore_account`, `purge_expired` (accounts); `DELETE /v1/me` in `sim_bench/public_api/app.py`. **The website button is not built yet** (spec-122 T5.2), so the draft says "write to us" until it is |
| F14 | We keep: your email, your sign-in id, when the account was made, when you agreed to face grouping and to the beta terms | `models.py` `Account` (`id` = the sign-in provider's user id, `email`, `created_at`, `face_consent_at`, `terms_accepted_at`, `deleted_at`) |
| F15 | We keep per upload: file names, sizes and types, the trip name, when it was made and finished, an estimated cost | `models.py` `Upload` (`files`, `n_photos`, `total_bytes`, `name`, `created_at`, `completed_at`, `estimated_dollars`) |
| F16 | A report about a photo keeps the reason, an optional contact, and is removed with the album or account | `models.py` `ContentReport` (`reason`, `contact`); `deleter.py:253`, `:286`; `configs/public.yaml` `max_report`, `reports_per_day` |
| F17 | Invite-only: an account is created only for an invited email | `models.py` `Invite`; `sim_bench/public_api/accounts.py` docstring ("only for invited emails") |

## Where it happens

| # | Claim | Evidence |
|---|---|---|
| F18 | Sign-in is done by Clerk (Google or an email link); we never see or keep a password; our service checks Clerk's signed token | `sim_bench/public_api/auth.py` docstring ("No password or session is stored here"); `configs/signin.yaml` `clerk_issuer`; `web/components/SignIn.tsx` |
| F19 | Photos, copies and face pictures are stored with Cloudflare R2 | `sim_bench/storage/object_store.py` `R2ObjectStore` (`region_name="auto"`); spec-117 T0.2 (bucket `albumify`). **Bucket location not fixed in code** (owner choice C3) |
| F20 | The database is Neon Postgres in AWS US East (N. Virginia) | spec-117 `tasks.md` T0.1 (`albumify`, AWS us-east-1); `configs/serving.yaml` comment (`DATABASE_URL` = Neon) |
| F21 | Faces are found and grouped on Modal's rented graphics computers (L4 or A10G); photos are prepared on Modal's ordinary computers | `sim_bench/serving/modal_app.py` (`curate_job` with `gpu=GPU_TYPES`; `stage_job`, `launch_upload_job` on `cpu_app`); `configs/serving.yaml` `gpu: [L4, A10G]`. **Region not pinned in code** (no `region=` / `cloud=` on any function; owner decision 2026-11-22 said "US region"; owner choice C3) |
| F22 | The website is run by Vercel; photo links are never passed through Vercel's image service and are sent without a referrer | `web/next.config.ts` (`images.unoptimized`); `web/lib/headers.ts` + `web/app/layout.tsx` (`referrer: "no-referrer"`) |
| F23 | No advertising, no analytics or tracking scripts | `web/package.json` dependencies: Clerk, aws4fetch, Next, React only |
| F24 | Cookies: Clerk's sign-in cookies, and one cookie remembering the developer view switch | `web/lib/dev_view.ts` `DEV_COOKIE`; Clerk (`@clerk/nextjs`) |

## Logs, limits, consent

| # | Claim | Evidence |
|---|---|---|
| F25 | Our request records name the route, a request id, the result and the time taken; never the sign-in token, what you sent, or a photo's file name | `sim_bench/public_api/request_log.py` docstring + `install_boundary_logging`; re-sign and report never log names or contact (`test_upload_resume.py`, `test_reports.py::ut_ReportContact`) |
| F26 | **Caveat:** the processing logs can name a photo file when it cannot be read | `sim_bench/control/local_renders.py:154` (`cannot read %s`), `job_store.py` (`display source missing: %s`). The draft says "service records" carefully (owner choice C4) |
| F27 | Limits: 3 albums and 3,000 photos a month per person; 1,000 photos, 25 MB each, 6 GB per upload; all accounts together at most $50 of computing a month | `configs/public.yaml` `albums_per_month`, `photos_per_month`, `max_photos`, `max_file_mb`, `max_total_gb`, `spend_cap_dollars`; `limits.py` |
| F28 | A failed album does not count toward the month; a deleted one does | `limits.py` `QuotaGuard.used_this_month`; `tests/public_api/test_quota.py` |
| F29 | Agreeing records the date for face grouping and for the beta terms, once; no upload before both | `accounts.py` `record_consent`, `require_consent`; `POST /v1/me/consent` (`app.py`); `tests/public_api/test_consent.py` |
| F30 | Withdrawing face grouping today: no new upload, re-run or resend until you agree again; albums already made keep their face groups (deleting the album removes them); the terms stay agreed | `accounts.py` `withdraw_consent` docstring; `DELETE /v1/me/consent`; `test_consent.py`. **Owner decision pending** (F12 in REVIEW.md; choice C2) |
| F31 | Albums are private to the account until the owner shares one with a link (one per album); nothing else is public | every album read filters by owner (`album_repo.py`; 404 for another user: `tests/public_api/test_isolation.py`); the only read without an account is a share link (`sim_bench/public_api/share_routes.py`, spec-123), which a token opens for its own album only (`tests/public_api/test_share_links.py::ut_Isolation`) |
| F32 | Face grouping runs on everyone in the photos, children included; there is no age check | the face steps in `configs/pipeline.yaml` `default` run on every detected face; no age field anywhere in `models.py` |

## Share links (spec-123)

| # | Claim | Evidence |
|---|---|---|
| F36 | A link shows the album's name and the chosen Best N without hidden photos, with reason and date; never the left-out photos, the owner's name or email, other albums or developer data; viewers can save those photos | `sim_bench/public_api/shared_view.py` `SharedAlbumReader.calc` (picks only, hidden removed); `share_schemas.py` `SharedAlbumOut` (closed field list: no ids, owner or scores); `POST /v1/shared/save`; `tests/public_api/test_share_links.py::ut_SharedView`, `ut_SharedSave` |
| F37 | Faces and names are off by default; on, only people the owner named who are in the shared photos, with a face picture from a shared photo | `ShareLink.people` default False (`sim_bench/control/models.py`); `shared_view.py` `_people` (`label != ""`, faces of shown photos only); `test_share_links.py::ut_SharedPeople` |
| F38 | One link per album; it stops at once when turned off, at its end date, or when the album or account is deleted; a restore does not bring it back | `share_links.job_id` primary key; `shares.py` `ShareLinks.revoke` (row deleted), `resolve` (expiry, deleted album / account); `deleter.py` `delete_album`, `delete_account` remove links; `test_share_links.py::ut_LinkEnds` |
| F39 | The token is never in an address our servers receive; records name a link by a short code; shared pages say "noindex" | the link is `/s#<token>` (the part after `#` is not sent by browsers: `web/components/SharedAlbum.tsx`), the token travels in request bodies (`web/lib/shared.ts`, `share_routes.py`); logs use `shares.token_tag` (8 hex of SHA-256: `test_share_links.py::ut_ShareLogs`); `X-Robots-Tag` and `robots` meta (`share_routes.py` `SHARE_HEADERS`, `web/next.config.ts`, `web/app/s/page.tsx`; `web/tests/e2e/share.spec.ts`). **Caveat:** the short-lived photo addresses name the stored copy (album id and photo file name) inside the signed storage link (owner choice C5 in spec-123) |

## Promises (no code to check; the owner makes them by approving the text)

| # | Promise in the drafts | Why it is a promise, not a fact |
|---|---|---|
| F33 | No selling or renting data; photos not used to train anything; face data only for your own albums | no code path sells, exports or trains on public uploads today (`sim_bench/public_api` has no export route; training code under `sim_bench/training` reads local datasets only), but the future is the owner's commitment |
| F34 | We answer within 30 days; we tell you of a change at your next sign-in | no code; a process the owner runs (a change notice on sign-in is not built) |
| F35 | Users must be 18 or over; upload only photos you may share | the service cannot check it (no age field, F32); it is a rule in the terms |
