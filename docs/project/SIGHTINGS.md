# Sightings

This file tracks issues that need investigation and resolution.

---

### SIGHTING-173: public uploads' face fingerprints and scores stay in the feature cache after the album or account is deleted
**Status**: RESOLVED 2027-01-02 (branch `fix/173-purge-face-cache`; found drafting the privacy text, spec-122 W2)
**Severity**: High for launch (a privacy page can't say "deleting removes your face data"); not a beta blocker while the draft discloses it
**Persona**: Privacy / backend

**Problem**: the worker's feature cache (`universal_cache` on Neon, `sim_bench/serving/curate_job.py`
`feature_cache_config`) stores face embeddings (`feature_type face_embedding`) and photo scores for every public
upload, keyed `staged:<sha16>/<file name>.jpg` (`pipeline/cache_handler.py`), with no expiry. `AlbumDeleter`
(`purge_expired`, `purge_album`) removes uploads, `jobs/<id>/`, rows, reports and input claims, never cache rows.
Also to confirm: the `albumify-jobs` Modal volume keeps each job's `results/` (embeddings.npy) and `faces/`;
`purge_inputs` removes only `<job>/input/*.jpg`.
**Reproduce**: run a public upload, "delete for good now", then
`SELECT count(*) FROM universal_cache WHERE image_path LIKE 'staged:%'` (unchanged); list `/jobs/<id>/` on the volume.
**Suspicion**: spec-117 R12 moved the cache into the one database for sharing between the PC and the L4, without a
retention rule for public uploads.
**Proposed fix** (owner choice C1 in `specs/122-public-website/legal/review.html`): delete a purged job's cache rows
by its staged keys (and the job folder on the volume) in `purge_album` / `purge_expired`, and expire `staged:` rows
7 days after last use; a test in `tests/public_api/test_purge.py`. Then remove the "Not yet removed on delete" line
from `legal/privacy.md`.
**Root cause**: confirmed on both counts. The cache had no owner: `AlbumDeleter._purge_job` knew the job's staged
keys (it releases the Modal input claims with them) but never mapped them to cache keys, and `last_accessed` was
never moved on by a read, so no age rule was possible. The Modal sweep mounted only `albumify-inputs`, so
`albumify-jobs/<id>/` (results/embeddings.npy, faces/) stayed forever.
**Fix**: (1) `_purge_job` (both "delete for good now" and the daily purge) deletes the `staged:<sha16>/...` rows of
every photo folder no OTHER job still has a photo of (`photos.input_key`; a deleted-not-purged album, a re-run, or
another account's upload of the same photo keeps them until its own purge), in the same transaction as the API
rows, before the job row (a failure keeps the album to purge again); non-`staged:` keys are never touched
(`sim_bench/serving/feature_retention.py` `forget`). (2) `purge_expired` ends with `expire_cache`: `staged:` rows
unused for `retention_days` (7) go; the worker's handler `feature_retention.UsageCacheHandler` (`curate_job`) moves
a content row's `last_accessed` on when read, at most once a day (one UPDATE per step). (3) The Modal `sweep` mounts `albumify-jobs`: `remove_scratch` deletes each
purged job's folder, and `JobScratch.remove_orphans` removes `up-...` folders whose job row is gone (albums purged
from the API, which has no Volume). Privacy draft updated (the "Not yet removed" line replaced by the real rule;
facts F7, F8; choice C1 marked done).
**Verified**: `tests/public_api/test_purge_features.py` (11: unshared rows only, shared kept while another job
claims them, deleted-not-purged album claims, re-run shares, account purge clears every album, failure retried,
expiry 7 days, NULL last use, expiry never fatal, Volume folder per purge, Volume error never fatal);
`tests/serving/test_job_scratch.py` (9, owner folders untouched); `tests/serving/test_feature_retention.py` (4). All 24 new tests also pass on a throwaway Neon schema (Postgres `substr`, LIKE,
rowcount). Neon today (read-only count, 2 Jan): 29,641 `staged:` rows (1,885 face fingerprints) in 1,617 photo
folders, every folder still claimed by a job; 12,663 rows unused for 7 days go in the first sweep after deploy
(recomputed if used again). Suites: see the branch's commit message.
**Prevention**: every store that keeps derived data of a public upload needs a row in `legal/facts.md` naming its
delete path; `test_purge_features.py` checks the cache and the Volume alongside `rows_naming`.

---

### SIGHTING-172: staging a public upload takes 1.12 s a photo on large originals: 1,000 photos would take ~19 min (target 15)
**Status**: RESOLVED 2027-01-02 (branch `fix/172-staging-speed`): 1.07 -> 0.13 s a photo on Modal, 1,000 photos ~2.2 min
**Severity**: Medium (R10 target missed for big trips; the album still arrives, later)
**Persona**: Serving / performance

**Problem**: `stage_upload` (Modal, 2 CPU) staged the 50-photo Budapest trial (249 MB, 5.0 MB a photo) in 38 s
(0.77 s a photo, 1,000 = 12.8 min) but the 200-photo Slovakia26 close-out (1,437 MB, 7.2 MB a photo) in 224 s
(1.12 s a photo, 1,000 = 18.7 min), although its 768 px copies were already on the volume ("0 new"): the time is
the R2 download, one decode and the 2048 px view copy.
**Suspicion**: `UploadStager._stage` downloads and decodes one original at a time on the main thread (only the view
PUTs run in a pool); full 12-50 MP decodes for a 2048 px copy.
**Proposed fix**: prefetch originals from R2 in a small thread pool (bounded, like the PUT queue) and decode with
`Image.draft()` (JPEG DCT scaling to the nearest size >= 2048 px), or give `stage_upload` 4 CPUs; measure again on
the 200-photo folder. `draft()` changes pixels slightly: check against `STAGING_VERSION`.
**Reproduction**: `scripts/public_upload_trial.py --src D:/Slovakia26 --n 200 --probe <probe>`; staging = "+N s running
waiting for gpu" minus "+N s staging".
**Root cause**: confirmed: one original at a time on the main thread. On Modal a single 7 MB R2 GET is most of
the time; the CPU part (decode, two resizes, two JPEG encodes) is ~0.3 s a photo on one core, and PIL releases the
GIL for it, so threads use both CPUs. `draft()` alone would not have helped the measured folders: a 4000x3000 photo
cannot be halved without going under 2048 px, and pillow-heif has no reduced decode.
**Fix**: `UploadStager` reads originals (GET + decode + copies) in 4 threads, at most 8 ahead, accepted in upload
order (same ids, duplicates, skips); photos already staged get their view copy from a reduced JPEG decode
(`staging.draft_for`, only when it stays >= the copy's size); the 768 px input always from a full decode (byte for
byte as before, `STAGING_VERSION` unchanged); R2 pool 21 connections.
**Verified**: `stage_upload` on Modal, 200 Slovakia26 originals already staged (as the failing case): 213.7 s ->
25.9 s; the same 200 as new photos (throwaway function, empty input store): 24.3 s; 1,000 photos ~2.2 min (the whole
Modal call 2.9 min) vs the 15 min target. `tests/serving/test_upload_stager.py::ut_FasterStaging` (8); HEAD vs new on
40 real JPEG + HEIC originals: inputs 40/40 and new-photo view copies 40/40 byte-identical; reduced-decode view copies
same size and EXIF, mean difference <= 1.46 grey levels. Details: spec-120 updates.md, 2027-01-02.
**Prevention**: the ordered-parallel test and the old-vs-new byte tests guard the behaviour; the trial script's
`--start` lets a later check pick photos not staged before.

---

### SIGHTING-171: a re-run in the `minimal` style has no capture times: named by its job's day, no time splits
**Status**: RESOLVED 2027-01-01 (found and fixed in the spec-120 proof run, check 6; decision 37)
**Severity**: Medium (every minimal re-run of an unnamed album showed the wrong name; scenes lost time splits)
**Persona**: Pipeline config / public API

**Problem**: the real re-run of the 50-photo trial album (`22 Aug 2025`) in `minimal` read back as `1 Jan 2027`, with
0 of 50 photos dated (the default run had 19 of 50).
**Root cause**: `minimal_pipeline` in `configs/pipeline.yaml` had no `extract_geo_metadata`, the step that reads the
EXIF capture time. Without it `photos.taken_at` is empty, so the album is named by the job's day (T6.7a rule), and
`SceneClusterer.split_at_time_gaps` and the near-duplicate time checks do nothing. The unit tests used fake photos
with dates, so only a real run showed it.
**Fix**: `extract_geo_metadata` added after `discover_images` in `minimal_pipeline` (EXIF only, no model).
**Verified**: `tests/serving/test_pipeline_runner.py::ut_SpecBuilder::test_every_rerun_style_reads_capture_times_before_scenes`;
real re-run after redeploy `up-20270101-231517-38876d`: named `22 Aug 2025`, 21 of 50 photos dated, 6 scenes.
**Prevention**: the guard test above covers every style in `rerun_styles`.

---

### SIGHTING-170: HEIC photos score sharpness 0.00 and are removed as blurry
**Status**: RESOLVED 2027-01-01 (branch `fix/170-heic-telemetry`); not a HEIC decode bug: the noise correction zeroed sharp textured photos at 768 px
**Severity**: High for picks (wanted photos silently removed before scenes; counts against Gate 1)
**Persona**: Pipeline / quality

**Problem**: in Germany run `4ffee023` (cloud worker), 29 of the 138 photos removed before scenes have sharpness exactly
0.00; 21 of those 29 are HEIC. A blind review judged several removed photos sharp and worth keeping (pool, boat,
horse ride, family dinner). Slovakia's baseline also lost 20 wanted photos to the sharpness filter (spec-125).
**Suspicion (disproved)**: the sharpness step reads HEIC as an empty or failed image.
**Evidence**: every zero photo has IQA 0.32-0.37, not 0: the pixels were read. 8 of the 29 Germany zeros are JPEG, and
Slovakia (all JPEG) has 14 zeros. Local re-scoring of the 138 Germany rejects through the same path (staging
`downsample` -> `RuleBasedQuality.get_detailed_scores`) gives the cloud's sharpness exactly (max difference 0.000).
`20240819_122657.heic`: original 4624x2084 decoded by pillow-heif: noise sigma 1.85, Laplacian var 486, sharpness
0.47; the same photo as a full-size JPEG q95: 0.47 (HEIC decoding is fine); its 768 px staged copy: sigma **19.5**,
Laplacian var 1558 < 5 x 19.5^2 = 1905, so sharpness = max(1558 - 1905, 0) = **0.00**. Same pattern for the JPEG
`20240825_105109` (sigma 13.1 at 768 px vs 2.0 at full size).
**Root cause**: spec-098's noise-corrected sharpness (`lap_var - 5 sigma^2`) estimates sigma from the finest wavelet
band (skimage `estimate_sigma`). It was calibrated on full-resolution crops (SIDD, RealBlur); spec-112 later made every
run score 768 px staged copies. Downsampling a 12 MP photo 5-6x packs real detail (grass, leaves, water) into that band,
so sigma reads 11-24 instead of ~2, the correction exceeds the whole Laplacian variance and a sharp photo floors to
0.0. HEIC is over-represented only because those phone photos (4000x1800, grass and forest scenes) are the most
textured; the format plays no part. The same inflated sigma also lowered IQA (noise weight 0.30).
**Fix**: `estimate_sensor_noise_sigma` (`quality_assessment/noise_robust.py`): the 10th percentile of per-block wavelet
estimates (the flattest blocks, where only noise is left), bias-corrected (pure noise reads the same) and never above
the global estimate; `RuleBasedQuality` uses it. `score_iqa` cache key `rule_based_v3` so no v2 score is served. Also:
a photo `score_iqa` cannot read is listed in `context.unscored_images` with no score (never 0.0) and
`filter_quality` keeps it ("Not scored ... kept, not judged"); both steps now call helpers with `calc()`
(`photo_scoring.PhotoQualityScorer`, `quality_filter.QualityFilter`); `RuleBasedQuality` and staging's folder
`downsample` register pillow-heif themselves (a folder run read HEIC only when another module had registered it).
The worker image already has pillow-heif 1.2.1, PyWavelets 1.9.0 and scikit-image (`modal_app.py`).
**Verified**: the 29 Germany zeros: 27 now score 0.08-1.0 above 0.2; of the 138 Germany filter rejects 67 pass the
production thresholds (40 HEIC), of Slovakia's 89, 53 (12 of its 14 zeros); two recovered photos looked at (a
waterfall, a bike ride): sharp; the two zeros still rejected are a grass close-up and an accidental road shot.
spec-098 gate A1 (SIDD clean-vs-noisy overall pair accuracy >= 0.95): 0.985 (was 0.994; ISO >= 1600: 0.949, was
0.983). RealBlur sharp-vs-blurred pairs: 0.9929, unchanged. Tests: `tests/quality_assessment/test_unscored_photos.py`
(HEIC fixture written by pillow-heif vs its JPEG; a textured 768 px scene scored 0.0 before the fix; unreadable and
truncated files unscored; unscored kept through the real steps).
**Prevention**: LEARNINGS 2027-01-01 (a score calibrated at one image size must be re-checked at the size the pipeline
feeds it). Follow-up: face-crop blur (`face_pipeline/quality_scorer.py`) still uses the plain sigma; check it at crop size.

**Budapest gate after merge (d356dc7)**: `pytest -m budapest tests/face_clustering/e2e_budapest/` 11 passed (6 min 39 s, this PC).

### SIGHTING-169: `test_pipeline_runner_playwright` fails when the PC is busy: a fixed 3 s wait after the first page load
**Status**: RESOLVED 2027-01-01 (spec-120 gate v2 lane)
**Severity**: Low (a test, no product code)
**Persona**: Test infrastructure

**Symptom**: `tests/test_pipeline_runner_playwright.py::ut_PipelineRunnerE2E::test_page_renders_without_error` failed in
the full suite and 2 of 2 times alone on `lane/120-gate-v2-debt`; at `spec/120-public-api-accounts` (base) it failed 1 of 2
alone. The file run passed.
**Root cause**: each test waited a fixed `wait_for_timeout(3000)` after `goto`; the test page's first render (cold
import of `app.streamlit.components.pipeline_runner`, 3-5 s, plus Streamlit start) took 6-12 s with other lanes' suites
on the same PC (page dumped at 3 s and 6 s: only "Stop / Deploy"; at 12 s the full page and `PAGE_RENDERED_OK`).
Not the refactor: the same import took 4.6-5.4 s at the base and 3.1-4.4 s on the branch.
**Fix**: the five initial waits are `wait_for_selector("text=PAGE_RENDERED_OK", timeout=30000)`: the page's own
end-of-render marker. Verified: the test 3 of 3 alone, the file 5 of 5.
**Prevention**: LEARNINGS 2027-01-01 (wait for a marker, never a fixed time, in Playwright tests).

### SIGHTING-168: local album runs crash natively (0xC0000005) on big trips; the PC's commit charge is at 95% and the pipeline logs no memory use
**Status**: OPEN 2027-01-01 (local recording runs paused by the owner)
**Severity**: High for local runs and tests on this PC; the cloud worker is not affected so far
**Persona**: Pipeline / platform

**Problem**: recording runs `af9711de` (Slovakia, 715 photos) and `9dd14460` (Germany) died with exit 3221225477
(0xC0000005, access violation) and 4294967295, with no Python traceback; Budapest (124 photos) succeeded.
**Measured at 12:00 local**: commit charge 56.7 GB of a 59.7 GB limit (32 GB RAM + 28.5 GB page file), yet all 521
processes together hold 26.0 GB private (Chrome 6.1, Python 5.5, Claude sessions 3.6, headless test browsers 2.0,
node 1.9). About 27 GB is committed outside process private memory (shared sections or drivers; page file used only
0.3 GB). Kernel non-paged pool 1.18 GB (the USB Wi-Fi driver, TP-Link MU-MIMO, is a candidate for a slow leak; it
cannot explain 27 GB alone). Uptime 3.7 days.
**Update 12:40**: the crashes are SIGHTING-127 (RAM++ load access violation on the local CPU venv, open since 2026-10-09):
the recorder reproduced it at model load with 9.8 GB free, and it is random (Budapest and one 25-minute attempt got through).
So memory is not the proven cause of the crashes; the 95% commit charge is a separate PC-level problem still being measured.
Slovakia and Germany move to the cloud worker, where RAM++ loads fine.
**Telemetry gap**: the pipeline executor logs step times but no memory (no RSS, peak, or system commit); only old
one-off probes (SIGHTING-117) exist.
**Telemetry added 2027-01-01 (branch `fix/170-heic-telemetry`)**: the one executor path (`PipelineExecutor`, used by
`execute_spec`) logs one line per step, `memory after <step>: rss, step peak, process peak, available, free commit`
(`sim_bench/utils/memory_telemetry.py`: a 0.5 s RSS sampler per step; free commit = Windows `ullAvailPageFile`, n/a
elsewhere); the step's peak RSS goes on `StepResult.peak_rss_mb` and `run_steps.peak_rss_mb` (nullable column, added on
start-up). Isolated steps (spec-104) run in a child, so their line shows the parent only. Start guard: the local worker
(`worker_curator(runner="local")`) refuses a run when free commit < `ALBUMIFY_MIN_FREE_COMMIT_GB` (default 6; 0 = off),
failing the job with the numbers; Modal runs are not guarded. Tests: `tests/utils/test_memory_telemetry.py`.
**Next**: a 1-minute sampler of commit, available memory and kernel pools runs to `D:/albumify-lanes/mem/` to see
whether commit climbs with no runs (driver leak) or only with runs; add per-step memory telemetry and a start guard
(refuse a local run when free commit is too low); reboot clears the 27 GB.

### SIGHTING-167: a local run in any folder but the original fails at triage_content: the RAM++ model is looked up next to the code
**Status**: RESOLVED 2027-01-01 (merged into spec/120 as 73f33d3; was worked around by a fresh copy in `D:/albumify-recorded/models/ram/`)
**Severity**: Medium (every worktree or new checkout fails its first local run; the model is 2.9 GB and git-ignored)
**Persona**: Pipeline

**Problem**: Budapest recording run `e3e0f783` (local DB `D:/albumify-recorded/db/albumify.db`, code in `D:/sim-bench-117`)
failed: `triage_content: RuntimeError: checkpoint url or path is invalid` (raised by `ram/models/utils.py::load_checkpoint`).
**Cause**: `sim_bench/triage/content.py:76` builds the checkpoint path from the code folder
(`<repo>/models/ram/ram_plus_swin_large_14m.pth`). The live worktree `D:/sim-bench-117` never had the file; only
`D:/sim-bench/models/ram/` did. Earlier runs either ran from `D:/sim-bench` or hit cached `ram_tags`; the recording used a fresh
database, so nothing was cached. Also seen: `D:/sim-bench/models/ram/` is empty since ~09:11 local today (the file was hashed
there at 08:57 during the folder clean-up; not removed by the clean-up's archive scripts; cause unconfirmed, the clean-up
session has ended). No other copy is on D:; the recording agent downloaded a fresh one (same size).
**Reproduce**: run any album with triage_content from a worktree without `models/ram/`, on an empty cache.
**Proposed fix**: one shared model folder set by config or env (e.g. `ALBUMIFY_MODELS_DIR`, default `<repo>/models`), read
by every model loader (RAM++, AVA, ArcFace, siamese); a start-up check that lists missing model files before a run starts,
instead of failing mid-run.
**Root cause**: no single owner of "where do model files live". Each loader built its own path: RAM++ and the
occlusion probe from the code folder (`Path(__file__).parents[...]`), AVA / siamese / ArcFace from config values
(`models/album_app/...`) relative to the process's cwd. The models are git-ignored, so any other folder had none, and
nothing checked before the run; a cache hit hid the gap until a fresh database.
**Fix**: `sim_bench/model_hub/models_dir.py`: `models_dir()` = `$ALBUMIFY_MODELS_DIR` or `<repo>/models` (unchanged for the
original folder and for Modal, where it is the `/root/models` Volume); `resolve_model(path)` drops a leading `models/` and
puts a relative path under it, absolute paths pass through. Used by `triage/content.py` (RamTagger),
`occlusion_bench/scorer.py`, the AVA and siamese wrappers, `FaceEmbeddingService`, and the `score_ava` / `select_best`
existence checks. Pre-run check: `sim_bench/pipeline/model_check.py::check_spec_models` asks each step of the run for its
`model_files(config)` (triage_content, score_ava, score_occlusion, select_best when siamese is enabled) and `PipelineService.start_pipeline` calls it for local
runs before any run row or job exists: one `ValueError` (HTTP 422) naming every missing file and the env var.
**Prevention**: one resolver instead of per-loader path code; the pre-run check; tests
`tests/pipeline/test_model_files.py` (resolution with / without the env var, absolute passthrough, the check names all
missing files, the occlusion scorer and AVA step read the env folder) and
`tests/api/test_pipeline_service_runners.py::ut_PreRunModelCheck` (a run with missing models leaves no row). Documented in
`README.md` (Model files). Not covered by the check: ArcFace (only the non-default `custom` backend;
`FaceEmbeddingService` still resolves and names the file when it loads); `face_recognition/inference.py` is a training CLI taking an explicit path.

### SIGHTING-166: owner job ids carry a 2-byte random suffix; their collision test fails about 1 run in 50
**Status**: RESOLVED 2026-12-28 (found while running spec-120 W6c tests; fix applied, see below)
**Severity**: Low (a flaky test; in production two submits of one folder in one second would very rarely clash)
**Persona**: Serving

**Problem**: `tests/control/test_job_service.py::ut_ReviewFixes::test_job_ids_of_one_folder_in_one_second_differ`
failed once in `tests/public_api tests/serving tests/control` and passed alone.
**Root cause**: `new_job_id` (`sim_bench/serving/job_service.py`) adds `secrets.token_hex(2)`: 65,536 values. The
test draws 50 ids in one second, so two match with probability 50*49/2/65,536 = 1.9 %. Not a spec-120 change.
**Fix**: `token_hex(3)` (16.8 M values: the same test now clashes about 7 in 100,000 runs). The longest id is
40 + 1 + 15 + 1 + 6 = 63 characters, inside `jobs.id` String(64).
**Prevention**: the test's docstring states the odds; a random-suffix test must show its odds are negligible.
**Reproduction**: run the test 200 times: about 4 failures before the fix.

### SIGHTING-165: Google sign-in gives no account choice and shows "Access blocked"
**Status**: OPEN 2026-12-28 (fix: spec-124; check in code, Clerk + Google settings are owner steps)
**Severity**: High for launch (a person with two Google accounts, or a work account, cannot sign in); no users yet
**Persona**: Backend / product

**Problem**: on the Clerk app `mighty-tuna-4814`, "Continue with Google" signs in whichever Google account the browser
has open, offers no way to switch, and Google shows "Access blocked".
**Symptoms**: `python -m scripts.check_google_signin` (2026-12-28): no `prompt=select_account`; Google client
`787459168867-...` is Clerk's shared development client; Google returns to `clerk.shared.lcl.dev`, not our host.
**Root cause**: the Clerk app (created 2026-12-18) was left on Clerk's defaults: shared Google credentials, account
selector off. Facebook and LinkedIn are also on (not in roadmap decision 11).
**Why it was missed**: no sign-in of ours is built yet (spec-122), and spec-120 tests sign tokens with a local key.
**Reproduction**: `.venv/Scripts/python -m scripts.check_google_signin`.
**Prevention**: spec-124 check against the real app, and spec-122 R1 runs the same check on the site's Google button.

### SIGHTING-164: the 30-second `dispatch` poller keeps Neon awake 24/7 and used up the free compute quota
**Status**: RESOLVED 2027-01-01 (fix deployed in the spec-120 proof run; after 13 idle minutes a fresh connection found a compute started 0.36 s earlier, i.e. Neon had suspended to 0)
**Severity**: High (blocks every cloud run until the quota resets ~2026-12-31; at launch it would cost money with zero users)
**Persona**: Serving / cloud cost

**Problem**: the spec-120 W5 trial (step 1.2) failed at its first query: Neon refused every connection with
"Your account or project has exceeded the quota". Neon console: 110.56 of 100 CU-hrs used since 2026-12-01, the
compute chart flat at 0.25 CU with no idle gaps until the lockout.
**Root cause**: `dispatch` (`sim_bench/serving/modal_app.py:417`, `schedule=modal.Period(seconds=30)`, deployed with
`albumify-curator-cpu` v3 on 2026-11-28) queries Neon every 30 s. Neon suspends a compute only after 5 min with no
queries, so it never suspended: 0.25 CU x 24 h = 6 CU-hrs/day x ~18 days = ~108 CU-hrs. No user traffic was involved.
**Reproduction**: deploy `albumify-curator-cpu`; watch Neon Monitoring -> Compute: never drops to zero.
**Fix** (applied 2026-12-19, design: https://claude.ai/artifact/X7XLcqtCs7nkTYao9FEnzp): start work from events, not a clock. `UploadService.complete` spawns
`stage_upload` directly (queue limits checked there); a slow schedule (e.g. every 10-15 min, or only while
`jobs` has queued/running rows) keeps the queued-job and stuck-run (`RunWatchdog`) sweeps. Target: Neon idles to zero
when nobody uses the site.
**Prevention**: a design rule for spec-120 W7 / spec-122: no scheduled job touches Neon more often than every 10 min;
the deploy checklist reads Neon's compute chart a day after every deploy.

---

### SIGHTING-163: test_alembic_baseline silences every logger for later tests (spend-cap alert test fails in the full suite)
**Status**: OPEN 2026-12-06 (found running the full suite for spec-118; also fails on the base commit `dcc76cb`, so not spec-118)
**Severity**: Low (test-only: no production effect; the full suite is red on one test)
**Persona**: Tests / logging

**Problem**: `tests/public_api/test_limits.py::ut_SpendCap::test_spend_cap_and_alert` passes alone and fails in the
full suite: `caplog` sees no "spend alert" record (`assert 0 == 1`, line 161).
**Root cause**: `tests/face_clustering/repositories/test_alembic_baseline.py` builds `Config(alembic.ini)` without
`cfg.attributes["configure_logger"] = False`, so `alembic/env.py` calls `logging.config.fileConfig()`, whose default
`disable_existing_loggers=True` disables every logger created so far, including `sim_bench.public_api.limits`
(imported at collection). Later `caplog` captures nothing from it.
**Reproduction**: `python -m pytest tests/face_clustering/repositories/test_alembic_baseline.py tests/public_api/test_limits.py -q`
(1 failed); either file alone passes.
**Proposed fix** (not applied; out of spec-118's slice): set `cfg.attributes["configure_logger"] = False` in that test
(the app code already does), or make `alembic/env.py` pass `disable_existing_loggers=False`.
**Prevention**: a conftest autouse check (a fixture every test gets without asking for it) that fails a test leaving
`logging.Logger.disabled` set on any `sim_bench.*` logger.

---

### SIGHTING-162: "near-duplicate" means "same scene as a pick", not "same moment"
**Status**: RESOLVED 2026-12-06 (spec-118 R14, in Code Review, not committed); verified on Slovakia26 re-run `0b8599f6`:
183 near-duplicates (was 241), 0 with a winner on another day (was 23), every `beaten_by` has 1 entry (was up to 8),
largest gap to the winner 8.1 min; Budapest `b487c2de`: 20 (old rule 46), all with 1 winner within 1 min
**Fix**: `select_best` calls `NearDuplicates` (`sim_bench/album/near_duplicates.py`: similarity >= 0.85 to a pick of
the same scene AND within `near_dup_minutes` 10) and writes `context.near_dup_of`; `classify` labels `near_dup` only
from that map, `beaten_by` = that pick; the unused `_check_near_duplicate` is removed. Tests
`tests/album/test_near_duplicates.py`, `tests/album/test_normalizer.py::test_near_dup_only_from_similarity`.
Learning: LEARNINGS 2026-12-06.
**Severity**: High for launch (the website's Left out stacks, "the shot we kept instead" and "swap in a similar shot" would show unrelated photos as duplicates)
**Persona**: Pipeline / album contract

**Problem**: in the album contract every photo that was not picked and sits in a scene that has a pick is
labelled `near_dup` ("a stronger shot of this moment was kept"), with `beaten_by` = all picks of that scene.
Nothing checks that the photo looks like the pick or was taken at the same moment.
**Symptoms** (Slovakia26, job `52776cc5`, run 2026-11-07, read from `GET /jobs/{id}/album` + `/api/v1/results/{id}/subclusters`):
- 241 `near_dup` photos; `beaten_by` holds up to 8 photos (12 photos list 8 winners);
- 23 have their first winner on another day, 11 are more than a day away from it
  (e.g. `20260819_104918` "beaten by" `20260818_160621`; `20260818_083208` "beaten by" two photos of 29 Aug);
- 73 have their first winner in a different who's-in-it group (level 2) of the same scene, so a photo of
  two people is "a weaker shot" of a photo of someone else;
- all 612 `beaten_by` links stay inside one scene, so cross-day scenes (SIGHTING-161) make it worse.
**Root cause**: `sim_bench/album/normalizer.py` lines 44-49: `cid in clusters_with_pick` → `NEAR_DUP` with
`winners = all selected photos with the same scene label`. The real similarity check
(`SelectBestStep._check_near_duplicate`, `pipeline/steps/select_best.py:596`) is defined but never called anywhere.
**Planned fix**: spec-118 R14 / W7 (launch slice, owner 2026-12-06).
**Why it was missed**: the album tests check statuses and counts, not that a near-duplicate resembles its winner;
nobody looked at a near-duplicate next to its winner until the website mock showed them side by side.
**Reproduction**: `GET /jobs/52776cc5-ced2-4c93-978f-af86236a88b6/album`; for each `dropped` row with reason `near_dup`
compare its `taken_at` (from `/photos`) with each `beaten_by`; or open the mock's Left out tab (stacks with the kept photo first).
**Prevention**: write `beaten_by` from the near-duplicate check itself (the pick it was compared with and lost to),
label other scene members `not_selected`; a test that a `near_dup` and its winner are within N minutes and above
the similarity threshold; Slovakia26 count of cross-day near-duplicates must be 0.

---

### SIGHTING-161: scenes merge photos from different days (20 of 95)
**Status**: RESOLVED 2026-12-06 (spec-118 R13, in Code Review, not committed); verified on Slovakia26 re-run `0b8599f6`:
0 of 100 scenes span days (same code with the split off: 19 of 95), longest scene 1.6 h; Budapest 0 of 13 (was 0)
**Fix**: `cluster_scenes` passes HDBSCAN's labels through `SceneSplit` (`sim_bench/album/scene_split.py`): a scene is
cut where consecutive photos are more than `max_gap_hours` (3) apart; undated photos stay; a run of one photo becomes
noise. Test `tests/album/test_scene_split.py`. GPS is still unused (spec-103's time term stays the alternative).
**Severity**: Medium-high (scenes drive the per-scene cap for Best 30, the near-duplicate labels (SIGHTING-162) and the website's Scenes view)
**Persona**: Pipeline / clustering

**Problem**: `cluster_scenes` puts photos taken days apart into one scene. A scene should be one place and time.
**Symptoms** (Slovakia26, job `52776cc5`): 20 of 95 scenes hold photos from 2-3 days, for example
scene 7 (11 photos, 22-24 Aug), scene 0 (21, 23 and 25 Aug), scene 60 (20, 24, 28 Aug), scene 5 (18 and 29 Aug),
scene 20 (19 and 25 Aug). In the mock's Scenes view they show as "spans 2 days" with titles like "19:37-09:02".
**Suspicion**: scenes are HDBSCAN on image embeddings only (`configs/pipeline.yaml` `cluster_scenes`:
hdbscan, min_cluster_size 2); time and GPS are not used. The time-aware distance (`build_scene_distance`, spec-103)
exists but is opt-in and off in the default pipeline, so visually similar views (mountains, a hotel room, a car)
from different days join. Not yet shown which photos pull scenes together.
**Reproduction**: `GET /api/v1/results/52776cc5-ced2-4c93-978f-af86236a88b6/subclusters`; for each scene id other
than -1 count the distinct `taken_at` days of its images (photo dates from `GET /jobs/{id}/photos`).
**Prevention**: a time limit inside a scene (split a scene where the gap between consecutive photos exceeds a few
hours, or turn on spec-103's time term); a regression check on Slovakia26 and Budapest that no scene spans days;
re-check the Best 30 spread and SIGHTING-162 counts after the fix.
**Planned fix**: spec-118 R13 / W7 (launch slice, owner 2026-12-06).

---

### SIGHTING-160: an uploaded album is made but the public API reads it as empty
**Status**: RESOLVED 2027-01-01 (spec-120 W5 R16 fix, proven in the proof run: the 50-photo trial `up-20270101-164912-b947a2` read back 20 picks, 50 photos with 50 display and 50 view copies, 3 people, through `PublicAlbumRepo` and the `/v1/albums` routes; the 200-photo close-out `up-20270101-232102-5c1921` 95 picks, 200 + 200 copies, 5 people)
**Severity**: High for launch (every public album would be empty); no users affected yet
**Persona**: Backend / data

**Problem**: the spec-120 W4 trial job `up-20261128-232647-8156e1` (50 photos) ended `succeeded` with 25 picks,
98 faces and 4 people, but `PublicAlbumRepo` returns no photos and no people for it.
**Symptoms**: on Neon the job tables are filled (`photos` 50, `faces` 98, `job_people` 4, `scenes` 9); the run
tables are empty (`pipeline_runs`, `image_metric_rows`, `people`: 0 rows).
**Root cause**: `sim_bench/serving/worker_persister.py` `write_run_rows` (lines 65-67) writes the run tables only
when a `pipeline_runs` row already exists, and returns False without a log otherwise. The owner's Run button
creates that row (`pipeline_service.py:127`); `UploadService.complete` (`public_api/uploads.py:196`) does not.
**Why it was missed**: W4 tests stub the GPU worker; the trial script passed on job status alone.
**Reproduction**: run `scripts/public_upload_trial.py --n 5`, then `PublicAlbumRepo(...).photos(account, job_id)`.
**Prevention**: one shared `RunRecords.create` for every entry point; a public job without its run record fails
loudly; a contract test runs the real `WorkerPersister` and reads through `PublicAlbumRepo`; the trial passes only
when the album reads back (spec-120 R16).

---

### SIGHTING-159: public API suite failed once on Neon, cause unknown
**Status**: OPEN 2026-11-28 (watching; not reproduced in 2 re-runs)
**Severity**: Low until it recurs (a parity failure could hide a Postgres-only bug in spec-120)
**Persona**: Test infrastructure / data

**Problem**: `tests/storage/test_neon_parity.py::test_public_api_suite_passes_on_postgres` failed once on 2026-11-28
right after spec-120 W3 was written (run took 558 s). Two later runs of the same code passed (942 s, 946 s).
**Symptoms**: only "1 failed" is known. The child pytest's error text was in the assertion message, but the command
kept only the last 15 lines of output, so which test failed and why was lost.
**Suspicion**: the first run ran at the same time as the local regression run (600 tests), and it finished ~6 min
faster than the passing runs, so the child may have stopped early (a lock wait, a Neon connection limit, the
"idle in transaction" lock that `tests/_db.py` ends). Not shown.
**Reproduction**: `ALBUMIFY_ENV_FILE=D:/sim-bench/.env .venv/Scripts/python -m pytest "tests/storage/test_neon_parity.py::test_public_api_suite_passes_on_postgres" -m needs_neon`,
optionally while another suite runs. **Always save the full output to a file.**
**Prevention so far**: every parity run in spec-120 keeps its full output (`> file 2>&1`); if it fails again, the
saved failure decides the fix.

---

### SIGHTING-158: deleting a run's job left the run in Albums
**Status**: RESOLVED 2026-11-20 (found deleting the failed M2 runs)
**Severity**: Medium (spec-117 R14 "delete a job, its rows and its files" not met for the Albums run)
**Persona**: API / data

**Problem**: `DELETE /jobs/61f3b9a8...` removed the job (and its R2 prefix) but the run stayed in Albums, with its
result, people and metric rows. `JobService.delete_job` lives in `serving/` and only knows the job tables; nothing
deleted `pipeline_runs` or the rows hanging off it, and the app had no way to delete a run at all.
**Fix**: `PipelineService.delete_run(run_id)` deletes the job and its files (refused while the job is live), then
the run with every row (metric rows explicitly: no ORM cascade). `DELETE /api/v1/pipeline/runs/{run_id}` is new;
`DELETE /jobs/{job_id}` now goes through it. Tests: `tests/api/test_pipeline_service_runners.py`
(`test_deleting_a_run_removes_its_job_files_and_every_row`, `test_a_ghost_run_whose_job_is_gone_can_be_deleted`,
`test_a_live_run_is_not_deleted`).

---

### SIGHTING-157: a GPU run failed in the background stays "running" in Albums forever
**Status**: RESOLVED 2026-11-20 (found on run `54b46cd0`, M2 2026-11-13)
**Severity**: Medium (Albums shows a dead run as running; user cannot tell it failed)
**Persona**: API / run lifecycle

**Problem**: run `54b46cd0` hit Modal's 1800 s timeout while saving. The API's background watchdog failed its job
("the L4 worker ended without saving its results (FunctionTimeoutError)") but the run row Albums reads stayed
`running`: only `PipelineService.get_status` copies a failed job onto its run, and it runs only while that run's
page is open. The process that started the run had been restarted, so nothing ever asked.
**Fix**: `PipelineService.fail_runs_whose_job_failed()` ends every pending/running run whose job failed, with the
job's reason; the API's 30 s watchdog loop (`sim_bench/api/main.py` `watchdog_tick`) calls it after `reconcile()`.
Tests: `test_a_run_failed_in_the_background_shows_failed_in_albums`, `test_the_watchdog_tick_ends_the_run_too`,
`test_a_live_run_is_left_alone`.

---

### SIGHTING-156: a lost connection to Modal fails a healthy GPU run and loses its results
**Status**: RESOLVED 2026-11-14 on `spec/117-m3-fixes` (from `spec/117-neon-r2` 9cd0e67). Found by the spec-117 code review (H1)
**Severity**: High (the exact "PC drops out" case spec-117 R8 exists for)
**Persona**: serving / watchdog

**Problem**: `DetachedModalRemote.status()` turned every exception into `"failed: ..."`, including a lost connection
from this PC to Modal. The watchdog took that as "the call ended", failed the job, and when the worker later finished,
`WorkerPersister` could no longer move the job to loading, so its results were refused.
**Why the tests missed it**: the watchdog tests' fake remote *raised* on a lost connection (the watchdog handles that),
while the real `status()` *returned* "failed".
**Fix**: `status()` returns `"unknown"` for errors that mean "could not reach Modal" (`OSError`, Modal
`ConnectionError` / `ClientClosed` / `ServiceError`, grpclib stream/protocol errors, gRPC UNAVAILABLE /
DEADLINE_EXCEEDED); `call_ended("unknown")` is False, so the heartbeat decides. A real failure of the call (timeout,
crash, cancel, not found) is still "failed".
**Prevention**: `tests/serving/test_detached_modal_status.py` drives the real `status()` with the real exception types
and runs the watchdog on it (12 tests; the file fails to import on the old code).

---

### SIGHTING-155: heartbeat test fails on Neon (timing window shorter than one Neon write)
**Status**: RESOLVED 2026-11-14 on `spec/117-m3-fixes` (test only). Found in spec-117 M3 (parity run on Neon: 296 passed, 1 failed)
**Severity**: Low (test only; production beats every 5 s and GPU run `f7d8ba85` kept its heartbeat for 16 min)
**Persona**: test infrastructure

**Problem**: `tests/serving/test_db_progress.py::ut_DbProgressWriter::test_heartbeat_thread_beats_at_least_every_interval`
set `heartbeat_s=0.2`, slept a fixed 0.7 s and expected `heartbeat_at` to have moved. On Neon it had not.
**Cause (measured)**: one heartbeat write to Neon takes 0.65 s (about 4 round trips of 0.16 s), so the first beat
landed at ~0.85 s, after the read.
**Fix**: the test polls `heartbeat_at` until it moves (10 s deadline) instead of one fixed sleep.
**Left**: re-run the Neon parity set (`pytest -m needs_neon tests/storage/test_neon_parity.py`, ~52 min) to show 297/297.

---

### SIGHTING-154: re-running the same album gives slightly different picks (3 of ~330)
**Status**: OPEN 2026-11-14. Found in spec-117 T8.3. Owner 2026-11-14: a follow-up, does not block the spec-117 merge
**Severity**: Medium (spec-110 AC4 "re-running a job reproduces it" not met; the user sees picks change)
**Persona**: album selection

**Problem**: GPU runs `f7d8ba85` (329 picks) and `fd52013c` (331) on the same 715 photos, same code and config:
only in the first `20260818_160622`; only in the second `20260818_160621`, `20260822_174227`, `20260828_211441`.
Scene count equal (97). The local run after them made 328.
**Suspicion**: near-ties in `select_best` between near-duplicate shots; the first run computed some features fresh
(GPU float32) while the second read them from the cache (serialised), or Siamese comparisons are not deterministic.
**Repro**: two GPU runs of Slovakia26 back to back; diff `album.json` picks (both in R2 under `jobs/<id>/`).

---

### SIGHTING-153: the first L4 runs against Neon failed three times (worker import, idle transaction, slow uploads)
**Status**: RESOLVED 2026-11-14 on `spec/117-neon-r2` (`c0a2606`, `1b7d747`, and the upload fix). Found in spec-117 T8.2 from the real app
**Severity**: High (every L4 run failed)
**Persona**: serving / worker

**Problem 1** (run `61f3b9a8`): `ModuleNotFoundError: No module named 'fastapi'` at job start. The 2026-11-13
autocommit change (SIGHTING-152) imported `fastapi.Request` at the top of `session.py`; the worker image has no FastAPI
and imports `session.py` inside the job (`curate_job.py`), so no import-time test saw it.
**Fix 1**: import FastAPI only when installed. **Prevention**: `tests/architecture/test_worker_imports_without_fastapi.py`
imports every worker module with FastAPI/Starlette/uvicorn blocked (fails on `dd33596`).

**Problem 2** (run `6745cbb0`): `IdleInTransactionSessionTimeout` after `triage_content` (8.5 min on the A10G). The
step's batch cache read (`UniversalCacheHandler.load_many`) committed only when it deleted stale rows, so the worker's
connection sat idle in a transaction while the step computed, and Neon ended it. Steps on this PC finished sooner.
**Fix 2**: `load_many` always ends its transaction. **Prevention**:
`tests/pipeline/test_cache_handler_batch.py::test_a_read_leaves_no_transaction_open` (fails before).

**Problem 3** (run `54b46cd0`): all 38 steps done in 16.5 min, then the worker spent 13+ min saving and hit Modal's
1800 s function timeout. `LocalRenders` uploaded each display image and face crop to R2 one after another (~0.6 s per
PUT from Modal, ~0.95 s from this PC: the local T8.1 run `5a6cfec8` spent 20.5 of its 24 min in "loading").
**Fix 3**: uploads go through a 16-thread pool (R2 client pool 16). Real: 563 crops in 29 s (52 ms per file).
**Prevention**: `tests/control/test_local_renders.py::test_uploads_run_in_parallel_and_all_arrive` (fails before).

**Also found**: `AppTest.from_function` (`test_gallery_keys.py`, SIGHTING-151) leaves its script as `__main__`; the
spec-104 step-isolation tests then crashed in their spawned children. `tests/streamlit/conftest.py` restores it.

---

### SIGHTING-152: Albumify on Neon is 10-20x slower than on local SQLite
**Status**: PARTLY FIXED 2026-11-13 on `spec/117-neon-r2` (C1-C3, API result cache, C5 thumbnails, runs-list and People queries, autocommit reads; Streamlit rendering and per-request pre-ping remain). Found in spec-117 T8.1 from the real app, run `5a6cfec8`
**Severity**: High for a public URL (blocks spec-117 R11 page timings)
**Persona**: API / database

**Problem**: Results for Slovakia26 (302 picks) takes 54 s cold and 28.5 s warm on the Neon-backed app (port 8511),
2.9 s on the local SQLite app (8501). Explore 54 s, Albums 8-12 s. API calls alone: result 2.8 s, picks 1.8 s, run
list 6.0 s.
**Measured 2026-11-13** (profiling copy of the API: per-request time + SQL count; same pages driven in Playwright):

| Page | Neon | local SQLite |
|---|---|---|
| Albums | 7.7-15 s | 1.0 s |
| Results (302 picks) | 105 s cold / 18 s warm | 2.9 s warm |
| Explore | 54 s | 4.5 s |
| People & Faces | 4.4 s | 0.8 s |

API time 75 s of 211 s page time; 61 s of it in SQL, only 188 queries (0.33 s each). Causes, largest first:
1. **Over-fetching:** list endpoints load whole `pipeline_results` rows (JSON up to 2.8 MB each, 30 MB in all) to show
   counts. `GET /api/v1/results/?album_id` 7 calls 28.5 s; `GET /api/v1/pipeline/runs` 3 calls 26.9 s. Slovakia26 rows:
   all columns 2.0 s vs summary columns 0.18 s.
2. **N+1:** the runs list runs one `albums` query per run (26 per call, ~160 ms each).
3. **Repeats:** one Results visit re-fetched `/results/` and `/results/<id>/images` 7 times each (Streamlit reruns, no
   client cache); each re-reads the 2.8 MB row.
4. **Cold thumbnails** (not Neon): after a UI restart the gallery decodes 302 full-size originals (105 s vs 18 s warm).
5. **Distance:** 160-320 ms per round trip to Neon us-east-1 from this PC.
**Fixed 2026-11-13 (C1-C3)**: `ResultService.list_results` reads summary columns in 2 queries and no longer returns
`step_decisions` (new `GET /api/v1/results/{id}/decisions`); `list_runs` loads albums in the same query; finished result
rows are kept in the API process (`ResultCache`, evicted by the run's writer and album deletion); the UI keeps result
reads for 10 s. Tests: `tests/api/test_result_queries.py` (6, query counts), API/serving/control/UI suites 474 passed.

| Page (Neon) | before | after |
|---|---|---|
| Albums | 7.7-15.3 s | 3.7-9.3 s |
| Results, first open | 105 s | 86 s |
| Results, again | 18.4 s | 4.6 s |
| Explore, first | 54.5 s | 48.4 s |
| Explore, again | 54.5 s | 5.9 s |
| People & Faces | 4.4 s | 4.5 s |
| API total / SQL queries | 75 s / 188 | 29 s / 45 |

**Fixed 2026-11-13, part 2 (C5 + queries)**: thumbnails are made from the run's 768 px staged copy (6 ms vs 90 ms
each): the API adds `display_path` to every image (`RunDisplayCopies`, from the job manifest, kept in the result
cache), the UI records original -> copy (`app/streamlit/thumb_sources.py`) and all five thumbnail loaders (gallery,
cluster table, metrics table, Explore, Results comparisons) open the copy. Runs table: runs, albums, result counts and
people counts in one query, jobs read as (id, runner, status) only. People list: one query (latest run as a
subquery), `face_instances` (~107 kB) not loaded. Tests: `tests/api/test_result_queries.py` (8),
`tests/streamlit/test_thumb_sources.py` (2); API/serving/control/UI/storage/architecture suites 478 passed.

| Page (Neon, both servers restarted) | before | part 1 | part 2 |
|---|---|---|---|
| Albums, first / again | 7.7-15.3 s | 9.3 / 3.7 s | 9.6 / 3.0 s |
| Results, first open | 105 s | 86 s | 12.3 s |
| Results, again | 18.4 s | 4.6 s | 3.9 s |
| Explore, first / again | 54.5 s | 48.4 / 5.9 s | 8.0 / 5.8 s |
| People & Faces | 4.4 s | 4.5 s | 1.8 s |

**Fixed 2026-11-13, part 3 (autocommit reads, owner-approved)**: on Postgres, GET/HEAD requests get an autocommit
session (`get_session`), and the jobs DB has `ControlDB.read_session()` for its read-only methods and job-file routes:
no `BEGIN` before or `ROLLBACK`/`COMMIT` after a read (psycopg 3 sends `BEGIN` as its own round trip). Audit: no GET
handler writes more than one row. Writes keep transactions (live check on Neon: create/update/read/delete a profile).
Test: `tests/api/test_read_sessions.py` (8); suites 486 passed.

| Page (Neon, both servers restarted) | part 2 | part 3 |
|---|---|---|
| Albums, first / again | 9.6 / 3.0 s | 8.0 / 2.4 s |
| Results, first / again | 12.3 / 3.9 s | 11.6 / 3.2 s |
| Explore, first / again | 8.0 / 5.8 s | 7.7 / 5.9 s |
| People & Faces | 1.8 s | 1.5 s |
| Per call: albums, people / runs | 0.48 / 1.9 s | 0.34 / 1.37 s |

**Still open (R11 < 2 s on People only; owner 2026-11-14: a follow-up, does not block the spec-117 merge)**: Streamlit draws a 302-photo page in ~3-4 s even on SQLite (Results, Explore);
the first request after an API start reflects the schema (Albums first ~8 s); the pool pre-ping is one round trip per
request (kept: Neon closes idle connections); the runs table uses two pools (API + jobs). People thumbnails still
crop the originals (7 photos, uncached).
**Repro**: start the spec-117 stack against `DATABASE_URL`; Albums -> Open the newest Slovakia26 run; time until idle.

---

### SIGHTING-151: Results gallery crashes on duplicate "Detail" button keys
**Status**: RESOLVED 2026-11-13 on `spec/117-neon-r2` (found in spec-117 T8.1; not Neon-specific; code from 2026-05-09 `4b86028`). Verified: `tests/streamlit/test_gallery_keys.py` fails before (duplicate `detail_20449`), passes after; live app on Neon: 302 Detail buttons, 0 errors (was 231 + error)
**Severity**: High (gallery stops part-way: 231 of 302 picks shown, plus a Streamlit error box)
**Persona**: Albumify frontend

**Problem**: `StreamlitDuplicateElementKey: key='detail_82333'`. `components/gallery.py` `render_image_card` keys the
button `detail_{hash(image.path) % 100000}`; with ~300 images two paths collide often (birthday odds ~35%). Python's
string hash changes per process, so it appears on some server starts and not others (8501 showed none today).
**Fix**: `gallery.py` keys the button `detail_{image.path}`; it was the only hash-based widget key in `app/streamlit`.
**Repro**: Results -> Selected Only on a run with 300 picks; restart Streamlit until it appears.

---

### SIGHTING-150: select_best "Best in cluster" / "Rank N" labels are not score order
**Status**: RESOLVED 2026-12-06 (spec-118 R10, in Code Review, not committed); verified on `0b8599f6`: "Outranked (rank 1/..." 41 -> 0
**Fix**: ranks are counted over the score-sorted list. Test `tests/pipeline/test_select_best_reasons.py::test_rank_follows_score`.
**Severity**: Low (picks are right; only the reason text and the `rank` metric are wrong)
**Persona**: Pipeline / selection

**Problem**: `select_best.py` `_select_from_cluster` sorts `filtered` by score but writes decisions with
`enumerate(scored_images, 1)`, the unsorted list, so "Best in cluster" means "first in input order".
**Repro**: in run `52776cc5`, picks labelled "Rank 2" can have a higher composite than the "Best in cluster" photo.

---

### SIGHTING-149: Photos removed by filter_quality show "Person detected" as their reason
**Status**: RESOLVED 2026-12-06 (spec-118 R9, in Code Review, not committed); verified on Slovakia26 re-run `0b8599f6`:
photos whose reason reads "Person detected"/"No person detected": 89 -> 0
**Fix**: `build_reason_by_path` priority: last `select_best` > first `rejected` > first decision of any kind.
Test `tests/serving/test_run_output.py::ut_ReasonByPath`.
**Severity**: Medium (Results and the review page hide why 89 photos were dropped)
**Persona**: Pipeline / run output

**Problem**: all 89 photos removed before scene clustering carry `filter_reason` "Person detected (conf ...)" or
"No person detected"; their real reason ("Sharpness 0.05 < threshold 0.2") is only in `step_decisions`.
**Suspicion**: `serving/run_output.py` `build_reason_by_path` keeps the FIRST decision per photo unless it is
`select_best`; `detect_persons` writes first, so the `filter_quality` rejection never wins.
**Repro**: in `pipeline_results` of `52776cc5`, compare `image_metrics[...].filter_reason` with the `filter_quality`
entry in `step_decisions` for `D:\Slovakia2660821_150124.jpg`.

---

### SIGHTING-148: The face clustering app hangs on a run of ~1,000 faces
**Status**: RESOLVED 2026-11-07 (found opening the Slovakia26 re-run `277fb705` via `?load_run=`); verified on that run:
every tab opens in 1-7 s (Merge Analysis 2.9 s, 20 images; was 5,961 images and never finished), 0 closed-socket errors, 1 log
dir per app start
**Severity**: Medium (the app is unusable on real albums bigger than Budapest's 340 faces)
**Persona**: Face clustering app

**Problem**: one page load of the 984-face run renders 4,932 images and 19,398 buttons and had not finished after 3 min;
the browser froze. Loading the run itself takes 0.6 s. While the browser hangs, the server writes ~1,000
`WebSocketClosedError` tracebacks per second (83 MB of log in 2 min), and every rerun opens a new `logs/<timestamp>/` folder
(2,952 folders, 803 MB).
**Root cause**: `st.tabs` runs all 11 tab bodies on every rerun, and the tabs' 0.4 s worker polls (`st.rerun()`) reran all
of them; Merge Analysis' default "By iteration" view built every pair of every iteration (collapsed expanders still build
their crops); `setup_logging` ran at the top of `main.py`, which Streamlit re-executes per rerun.
**Fix**: a tab selector renders only the chosen tab (`app/face_clustering/main.py`); the iteration view shows one iteration,
10 pairs a page; `setup_logging` is once per process per surface.
**Also found**: `tests/face_clustering/conftest.py` redirected `run_history_db.get_db_path` but `run_history` binds it by
name, so the History tab queried a table-less DB under pytest (fixed, test-only). `tests/face_clustering/test_streamlit_e2e.py`
(opt-in `e2e`) is stale since 2026-04-08: it clicks "Browse Clusters", "Debug", "Output directory", none of which exist; it
fails on the old app too. Not fixed here.
**Reproduce**: open `http://localhost:8502/?load_run=results%5CSlovakia26%5Cface_clustering_20261106_121259`.

### SIGHTING-147: The album pipeline splits ~4 people into 76 (K=5 instead of the validated K=51)
**Status**: RESOLVED 2026-11-07; verified on a real Slovakia26 re-run (`Slovakia26-20261107-231700-0f0a`, K=51 and
blur_min=73.3 confirmed in its run.json): 8 people, four main ones of 136, 108, 108, 97 faces plus four of 3-5 faces (was 76); through Albums as `52776cc5`: Results
shows 8 people, 302 picks; its export has 8 clusters, 18 noise faces (was 79 and 60)
**Severity**: High for Gate 1 (the People page is unusable)
**Persona**: Pipeline / People clustering

**Problem**: the Slovakia26 re-run `277fb705` found 76 people (41 with >= 5 faces) where the album has about 4.
**Root cause**: `configs/pipeline.yaml` `people_clustering` kept the code defaults `K: 5`, `blur_min: 50.0`; the profile
validated on Budapest (`profile_4.json`) uses `K: 51`, `blur_min: 73.3`. A mutual-kNN graph with 5 neighbours breaks one
person into many small groups. Recluster of the same 984 faces: K=5 -> 76 people (reproduces the run), K=15 -> 21,
K=51 -> 10 people, top sizes 151, 119, 119, 117 then 5 and below.
**Fix**: `pipeline.yaml` takes `K: 51`, `blur_min: 73.3` from profile_4.
**Prevention (open)**: nothing ties the album config to the validated profile; a parity test is the follow-up.
**Reproduce**: recluster `results/Slovakia26/face_clustering_20261106_121259` with stages cluster..export at K=5 and K=51.

### SIGHTING-146: Photos in no scene (-1) compete as one scene; losers are called near-duplicates
**Status**: RESOLVED 2026-11-06 (found reviewing the 10-23 Slovakia26 L4 run, job `Slovakia26-20261023-115640`); verified on the Slovakia26 re-run `277fb705`: 0 near-dups beaten by no-scene picks (was 85), 85 no-scene picks (was 24)
**Severity**: High for Gate 1 (good, unique photos are dropped from every album)
**Persona**: Pipeline / Selection

**Problem**: `cluster_scenes` labels photos that fit no scene `-1` (noise). `select_best` treats `-1` as one scene, so 109
unrelated photos over 11 days competed for a few slots: 24 picked, 85 dropped. `album.normalizer.classify` then marks the 85
`near_dup` "beaten by" the same 24 photos. Eyeballed 12 of the 85: none is a duplicate of anything.
**Root cause**: `-1` means "no scene", but both consumers read it as a scene id like any other.
**Fix**: each `-1` photo is its own moment: kept iff composite >= `min_score_threshold` (no keep-the-best fallback, which
would keep every one); `classify` never reports `near_dup` for `-1`.
**Reproduce**: `reports/2026-11-06_slovakia26_l4_review/contact_sheet.html` section 2.

### SIGHTING-145: An L4 run dies if the PC drops off the network
**Status**: OPEN 2026-10-31 (found during spec-116 T4.2, twice)
**Severity**: High for the L4 path (a drop during a paid run would stop it and lose its results)
**Persona**: Serving

**Problem**: `ModalVolumeRemote.run_job` holds `run_app.run()` open for the whole run. Both Slovakia26 attempts ended on
`ConnectionError: [Errno 11001] getaddrinfo failed`, and Modal logged "Stopping app - local client disconnected". The error
is raised on leaving the `with` block, past the `except` around `.get()`.
**Suspicion**: an ephemeral app is tied to its client. Modal's own message points at detached running; a deployed app with
`spawn` plus a re-attach by call id would survive a drop. Both drops happened while queued, so no paid run was lost yet.
**Reproduce**: start an L4 run, cut the PC's network, watch `modal app logs <app id>`.

### SIGHTING-144: The sharpness gate depends on photo resolution
**Status**: DECIDED 2026-11-14: owner keeps 768 px for every run (no return to full size). The threshold now means
"sharp at 768 px"; any retune of `filter_quality.min_sharpness` is a separate follow-up. Found by spec-116 R13
**Severity**: High for Gate 1 (it decides which photos reach the album, and spec-116 moves every run to 768 px)
**Persona**: Pipeline / Quality

**Problem**: Budapest 122 with one threshold (`filter_quality.min_sharpness: 0.2`): median score 0.05 at full size, 0.31 at
768 px; the gate removes 114 vs 26 photos. So 768 px runs keep far more photos than full-size runs did, and the threshold
does not mean the same thing across sizes.
**Suspicion**: the score measures per-pixel detail, which rises when a photo is shrunk. Thresholds were tuned elsewhere (spec-098).
**Reproduce**: `reports/2026-10-30_spec116_r13_fullsize_vs_768/results.json`; `scripts/spec116_r13_fullsize_vs_768.py`.

### SIGHTING-143: An L4 run waiting for a GPU shows as "Running"
**Status**: OPEN 2026-10-30 (found during spec-116 T4.2)
**Severity**: Low (nothing is billed while it waits; the elapsed time just reads as if the job were slow)
**Persona**: Serving / App

**Problem**: the first spec-116 Slovakia26 L4 run sat in Modal's queue for 29+ minutes ("Function 'curate_job' is waiting to be
scheduled on a GPU_L4 worker", 0 tasks) while Configure & Run said "Running on L4 (GPU)".
**Suspicion**: `ModalRunner` writes the stage `running` before `spawn`; nothing reads the call's scheduled state, and the
worker's own `progress.json` sits on the Volume where the app cannot see it.
**Reproduce**: start an L4 run when Modal has no L4 capacity; compare the stage with `modal app logs <app id>`.

### SIGHTING-142: Album picks include near-identical photos; select_best ignores its own limits
**Status**: OPEN 2026-10-25 (owner: "the selections are poor, we're getting near identical images")
**Severity**: High for Gate 1 (the picks are what the owner judges)
**Persona**: Pipeline / Selection

**Problem**: Slovakia26 L4 job `Slovakia26-20261023-114445` (715 photos, 251 picks). `select_best.max_images_per_cluster: 2`, yet
43 of 95 scenes have more than 2 picks (one has 9) and scene -1 (unclustered) has 25. 37 of 250 consecutive picks are within
5 s of each other (e.g. `20260818_152912`, `_152913`, `_152914`, all in scene 2); 104 within 30 s. `min_score_threshold: 0.4`,
yet pick #1 has composite 0.33.
**Suspicion, unverified**: the per-scene cap is applied per person subgroup rather than per scene; scene -1 bypasses the cap and
the near-duplicate check; the threshold is applied to a different score than `composite`. Not engine-related (the local run of
the same photos gave the same picks).
**Reproduce**: run Slovakia26 through Configure & Run (after spec-116, the Results page shows each pick's reason); or read
`~/.sim_bench/jobs/Slovakia26-20261023-114445/album.json` and count picks per `scene_cluster`.

### SIGHTING-141: Worker face crops have red and blue swapped (and the detector may be fed RGB)
**Status**: crop swap FIXED 2026-10-23 (owner: fix it); detector colour order still a suspicion, OPEN until measured.
**Severity**: Medium (every face crop in the Albumify People tab and, likely, the face-clustering app export shows wrong colours; embeddings are NOT affected)
**Persona**: Pipeline / Face

**Problem**: `face_cluster_export._crop_from_aligned` flips channels (`aligned[:, :, ::-1]`) because it assumes
`align_faces` output is BGR. But `align_faces` warps the image from `image_cache.get()`, which is RGB (PIL), so the
aligned faces are RGB and the flip produces BGR-in-an-RGB-JPEG. `curate_job._encode_crop` uses it for every job's
`faces/<id>.jpg`; the FC-app export (spec-091) uses it too.
**Evidence**: 5 of 5 pairs from slovakia26: mean R-B of the worker crop has the opposite sign to the same face cut
from the photo (e.g. face 18: worker -28, photo +31; skin is warm, so the photo crop is right).
`reports/2026-10-23_spec115_crop_orientation/` (crops local only).
**Not affected**: `insightface_native` treats aligned faces as RGB and converts to BGR before ArcFace (correct).
**Suspicion, unverified**: `face_analyzer.detect_faces` passes the RGB `image_cache` array to InsightFace
`FaceAnalysis.get`, which expects BGR. SCRFD is fairly colour-robust, but landmark/pose models may be affected.
Needs a measured A/B (RGB vs BGR input) on a real album before any change.
**Fix**: the flip in `_crop_from_aligned` is gone; the old unit test (which asserted the swap) is replaced by a test of
the real chain (image_cache -> align_faces -> crop) that fails on the old code. Budapest suite 11/11; a fresh run's
crops have natural colour. Crops already exported by older runs keep the swapped colours until re-exported.
Albumify jobs no longer use worker crops at all (spec-115 W2).

---

### SIGHTING-140: Nightly full-test lane red since the photo purge (41 tests read photos that left the repo)
**Status**: FIXED 2026-10-23 (photos in a private test-data repo the full lane checks out)
**Severity**: Medium (the nightly lane was red 6 nights running, hiding any new failure; no product bug)
**Reported**: 2026-10-23 (owner noticed the red nightly runs while PR 2 was open)
**Persona**: QA / CI

**Problem**: every scheduled `full-tests` run on `main` failed from 2026-10-17, the first night after the
2026-10-16 photo purge. 41 tests (31 errors at fixture setup, 10 failures) read photos that now exist only on the
owner's disk: `test_data/face_clustering/person_*/` ("No supported images found"), `samples/ukbench/` ("source_directory
does not exist") and `test_data/face_crops_ground_truth/` (FileNotFoundError). The purge checked the fast lane only;
the full lane runs nightly or by hand.

**Fix** (owner chose a private repo over public replacement photos): the 3 folders (9 photos, 15 crops,
10 UKBench images; 52 MB) are in the private repo `jonathanhexner/albumify-test-data`, same paths. The full lane
checks it out with a read-only deploy key (secret `TEST_DATA_DEPLOY_KEY`), copies it over the checkout and sets
`ALBUMIFY_REQUIRE_PRIVATE_DATA=1`. The 50 tests that read the photos carry a new `private_data` marker (the 41
failing ones plus 9 in the same classes that had passed on zero photos); `tests/conftest.py` skips them when a
folder is missing, or fails them when that variable is set, so CI can never pass them silently. The fast lane
excludes `private_data`. Locally the photos are in place, so they stay in the default run. A first attempt marked
them `needs_data` (CI-excluded) — the owner rejected that as hiding the problem.

---

### SIGHTING-138: Photos with no scene (scene -1) form one giant "near-duplicate" group
**Status**: OPEN (filed 2026-10-17)
**Severity**: Medium (album explanations wrong for unclustered photos; regression pick matching too lenient there)
**Persona**: Curation / album

**Problem**: in the album, every pick in scene -1 (the scene clusterer's "no scene" label) lists the same
`beat` set: all the other scene -1 photos that were not kept.
- Slovakia (`slovakia-20261016-174613`): 24 picks in scene -1, each "beat 88 near-duplicates" (the same 88).
- Austria (`austria-20261016-161948`): 20 picks, each beat the same 71. Budapest: 5 picks in scene -1, largest beat list 8.
**Effects**: (1) the Jobs/Compare pages tell the owner a photo lost to 88 unrelated photos; (2) the regression
check (spec-113 R1) matches picks through `beat`, so any scene -1 pick matches any other: drift inside scene -1
cannot fail the check.
**Suspect**: the album normalizer (spec-106 P0, drop-reason derivation) builds near-duplicate groups per scene
label, and -1 is noise, not a scene. Not yet checked whether *selection* also treats scene -1 as one group, or only
the explanation.
**Reproduction**: `GET /jobs/slovakia-20261016-174613/album`, picks with `scene_cluster == -1`, compare `beat`.

---

### SIGHTING-137: A job whose process is killed stays "running" forever
**Status**: FIXED 2026-10-17 (spec-114 T1.4)
**Severity**: Medium (Jobs page shows a dead job as live; it can never be re-run: running -> queued is refused)
**Persona**: Control plane

**Problem**: `slovakia-20261016-125223` (regression run killed for low memory, 2026-10-16) stayed `running`.
**Root cause**: `JobService.run` fails a job on any exception, but a killed process runs no code, so nothing
records the failure. The DB did not know which process owned a job.
**Fix**: `jobs.worker` = `host:pid:start-time` of the process running the job; `JobRepo.reap_orphans` fails live
jobs whose worker is gone ("interrupted: …"), called when the API lists or reads jobs. The start time catches a
reused pid; a worker on another host is assumed alive.
**Tests**: `tests/control/test_jobs.py::ut_OrphanJobs` (4), `tests/api/test_jobs_router.py::ut_CompareRouter::test_tag_is_listed_and_a_dead_jobs_status_is_corrected`.

---

### SIGHTING-139: 8 v2/legacy app browser tests are stale (expect every tab to render at once)
**Status**: OPEN (found 2026-10-18 while checking SIGHTING-136 changes)
**Severity**: Medium (opt-in `e2e` tests, excluded from the default run, so they rotted unnoticed; no product bug seen)
**Persona**: QA / face-clustering app
**Problem**: `test_v2_app_smoke.py` (2), `test_v2_tab_telemetry.py` (2), `test_v2_run_picker_e2e.py` (1),
`test_streamlit_e2e.py` (3) fail identically on `d7c6ffa` and on the working tree. The v2 ones look for widgets of
other tabs on the first page (e.g. "Run picker did not surface 'Budapest'. Selectboxes: [Load profile]"): since the
spec-080 nav rework only the selected page renders. Suspect the same for the legacy `test_streamlit_e2e.py`.
**Reproduction**: `.venv/Scripts/python -m pytest -m "not budapest" tests/face_clustering/test_v2_app_smoke.py
tests/face_clustering/test_v2_tab_telemetry.py tests/face_clustering/test_v2_run_picker_e2e.py
tests/face_clustering/test_streamlit_e2e.py`
**Proposed**: navigate to the page under test first (as `e2e_budapest/conftest.goto_page` does); delete tests whose
tab no longer exists.

---

### SIGHTING-136: V2 Budapest gate red: scenarios A, C, F fail on main (before spec-113)
**Status**: FIXED 2026-10-18 (Budapest suite 11/11 green)
**Severity**: High for process (the binding V2 gate cannot go green, so no V2 change can be marked Implemented); product impact unknown
**Persona**: QA / face-clustering app

**Problem**: `pytest -m budapest tests/face_clustering/e2e_budapest/` -> 8 passed, 3 failed (4 min 21 s).
The same 3 fail identically on the last commit `d7c6ffa` (worktree run, `PYTHONPATH` at the worktree), so they are not
caused by the uncommitted spec-113 changes (whose only V2-tab edit is help text in `run_tab.py`).
- **A** `test_scenario_a_fresh_run`: `get_by_label("Load profile", exact=True)` times out after opening the "Profiles"
  expander. The selectbox is defined in `app/face_clustering/_profile_bar.py:29`. Suspect: the expander click no longer
  opens it, or the label is not exposed as an accessible name in the current Streamlit.
- **C** `test_scenario_c_recluster`: the recluster ran, but its `parent_run_id` is `25a1529e...` (a 2026-06-20 run), not
  the reference `6437d335...`. Suspect: the History-row click or the recluster input picks a different run than the
  one the test loaded (now that history holds many runs).
- **F** `test_scenario_f_quality`: metric strip renders, but no `.js-plotly-plot` within 15 s. Suspect: the per-gate
  chart falls back to `st.info` (empty input) or a Plotly/Streamlit rendering change.
**Side effect**: each scenario-C run leaves a new run dir under `~/.sim_bench/runs/` (e.g. `617ece20...`, `37948a85...`).
**Reproduction**: run the three test files with `-m budapest`; logs in the 2026-10-16 session scratchpad.
**Last known green**: unknown (README baseline verified 2026-05-30).
**Findings (2026-10-17, backend-only runs vs UI runs; scratch in the session scratchpad `s136/`)**:
Not a cache problem: a fresh run has the same 340 detections (boxes, scores identical) and the same embeddings
(cosine 1.00000 on all 337 non-zero faces) as the May reference.
- **A** had 3 causes. (1) Test: Streamlit 1.51 names the box "Selected (none). Load profile" -> exact label never
  matches (SIGHTING-101, open since June). Fixed: `get_by_role("combobox", name="Load profile")`. (2) Test/UI race:
  clicking Run right after Load sends the browser's old widget values, so the run used the defaults
  (K=5, blur_min 50, merge off; reproduced 2/2, and the decisions record `threshold: 50.0`) -> 13 clusters. Fixed in
  the test: wait for the K slider to show 51. A user who clicks fast hits the same race. (3) Expected 15 is stale:
  with profile_4 a fresh run now gives **8** clusters [29,19,13,7,3,2,2,2] because the pose and blur gates now work
  (May: no pose data, blur gate bypassed). Fresh faces with those gates off -> exactly the reference 15.
- **C** had 2 causes. (1) App bug: the Recluster picker preselected the newest v2 run (`25a1529e`) and ignored the
  run loaded from History. Fixed in `run_picker.py` (preselect `resolve_run_dir()`, list it even if older than the
  newest 20); 2 unit tests. (2) The tab starts from FCParams defaults, not profile_4: defaults -> 22 clusters
  (backend reproduces 22), outside the 12-18 band. Backend recluster with profile_4 -> 15, same sizes, right parent.
- **F** = SIGHTING-092 (open since June): the reference run has 0 `filter_decisions`. A fresh v2 run has 1,514
  (226 faces rejected, inside F's 220-240 band).
- **Also found**: (a) recluster zeroes every stored blur score (`QualityGater.compute_blur_scores`,
  `face_cluster/quality.py:167`, no pixels in memory) so the blur gate is silently bypassed: recluster of a fresh run
  gives 10 clusters, not its 8. Keeping the stored score reproduces 8 exactly and leaves the reference at 15.
  (b) v2 runs record only the profile name, not the settings used, so a run cannot be audited afterwards.
**Fixed 2026-10-18 (owner: "fix the blur bug, and add profile load to recluster")**:
- Blur: `QualityGater.compute_blur_scores` keeps the stored score when a face has no pixels. Test
  `test_quality_gate_step.py::test_blur_gate_uses_stored_scores_when_faces_have_no_pixels` (fails without the fix).
  Real data: recluster of today's fresh run -> 8 [29,19,13,7,3,2,2,2] (= the run; was 10); May reference -> 15 (unchanged).
- Recluster tab: profile Load/Save bar (`render_profile_bar(key_prefix="recluster_")` fills the tab's own knobs).
  Tests `test_v2_profile_bar.py` (2). Scenario C loads profile_4 there and waits for K=51 before Run.
- Budapest suite: **9 passed, 2 failed** (A: UI run gives 8, = backend, test expects 15; F: no filter_decisions).
  Evidence report: `reports/2026-10-17_sighting136_budapest_gate/report.html` (local only).
**Resolved 2026-10-18**: owner reviewed the face-by-face before/after (`before_after.html`, local only): "looks
okay". New fresh reference run `fab3caa272ec460c993a75ed92955683` (profile_4, 8 clusters [29,19,13,7,3,2,2,2],
1,514 filter_decisions) for A and F; the May run stays the reference for B-E, G-K. F's band was for faces but the
strip counts rejecting decisions (by design: pass rate = 1 - rejected/decisions): band now 315-340 (actual 328).
G turned out flaky (2 of 5 failed): the test clicked the nav radio right after "Open in Cluster Analysis", which
already navigates; the second click dropped the button press. Removed; 10/10 pass. Suite: **11 passed** (5 min 55 s).
Root cause class (3 of the 5 test bugs): a click sent before the previous click's rerun finished.

---

### SIGHTING-135: CI fast lane installs unpinned SQLAlchemy 2.1 -> alembic drift test fails on main
**Status**: FIXED 2026-10-16 (`bcaf67e` on main: fast lane installs with the requirements.txt pins; CI green, 145 passed). Moving to SQLAlchemy 2.1 deliberately remains option (2).
**Severity**: Medium (main shows red CI on the public repo; no product bug)
**Persona**: DevOps / CI

**Problem**: `tests/architecture/test_orm_models_in_sync_with_alembic.py` fails in CI only: "Detected type change
from FLOAT() to Double() on 'action_log.duration_s'". Locally (SQLAlchemy 2.0.46, alembic 1.18.4) it passes.
**Root cause**: `requirements.txt` pins `sqlalchemy>=2.0.30,<2.1`, but the fast lane runs
`pip install pytest hdbscan sqlalchemy alembic pillow-heif` with no pins, so it gets SQLAlchemy 2.1.4 + alembic 1.20,
whose autogenerate compares `Float` and `Double` differently.
**Options**: (1) install with the pins in CI (`"sqlalchemy>=2.0.30,<2.1" "alembic>=1.13,<2"`, or `-c requirements.txt`);
(2) move to SQLAlchemy 2.1 deliberately and add a migration for the column type. Rec: (1) now, (2) later as its own change.
**Reproduction**: `pip install "sqlalchemy==2.1.4" "alembic==1.20.0"` then run the test.

---

### SIGHTING-134: `tests/pipeline/test_face_pipeline_e2e.py` cannot run (stale detector keys, no alignment step)
**Status**: OPEN (found 2026-10-16 while porting it off `cluster_people` for spec-113)
**Severity**: Low (opt-in `slow` + `needs_data` test; superseded in coverage by the Budapest gate and the spec-113 regression suite)
**Persona**: QA / Pipeline

**Problem**: the test's fixtures error before reaching clustering. (1) It passed `det_size` / `det_thresh` to
`insightface_detect_faces`, whose typed config only accepts `detection_threshold` (fixed: one line). (2) It then
runs `extract_face_embeddings` without `align_faces`, which that step needs since the aligned-face change, so it
gets 0 embeddings and divides by zero in its own log line. Broken before spec-113; nobody saw it because the
default run deselects `slow` and `needs_data`.
**Options**: add `detect_face_orientation` + `align_faces` to the fixture chain, or delete the test (its
clustering check is covered by the Budapest gate). Rec: delete; owner's call.
**Reproduction**: `pytest tests/pipeline/test_face_pipeline_e2e.py -m "slow or needs_data"`

---

### SIGHTING-133: Jobs (local / Modal) and the API run people clustering with different settings
**Status**: OPEN (found 2026-10-16, spec-113)
**Severity**: Medium (same photos, two code paths, possibly different people)
**Persona**: Pipeline / Serving

**Problem**: the `people_clustering` block in `configs/pipeline.yaml` (formerly `cluster_people`) only reaches the
8 people-clustering steps through `PipelineService._broadcast_clustering_config` (the API / Streamlit path). The job
path (`sim_bench/serving/pipeline_runner.SpecBuilder`, used by `JobService`, the local runner and Modal) builds
step configs as `doc.get(step_name)` for each listed step, so the 8 steps run with `FCParams` defaults. The one
setting that differs today: `merge_enabled` is `true` in the yaml, `false` by default. So Slovakia on Modal ran
without the merge stage, while the same album through the API would merge.
**Options**: make `SpecBuilder` apply the same broadcast (move it out of `PipelineService` into one helper both
call). Changes job results (merge on), so the spec-113 regression baselines must be re-captured afterwards.
**Reproduction**: `SpecBuilder().calc(SpecInputs()).step_configs["merge_face_clusters"]` has no `merge_enabled`
key; `FCParams().merge_enabled` is `False`.

---

### SIGHTING-132: Deprecated `cluster_people` is auto-added and overwrites the spec-079 people clusters
**Status**: FIXED 2026-10-16 (code + tests); real-data check pending the Slovakia26 re-run. Removal of the step: spec-113
**Severity**: High for people quality (the album's people come from the clusterer spec-079 replaced), none for picks
**Reported**: 2026-10-11 (spec-112 TA6, Slovakia26 on the L4)
**Persona**: ML Engineer / Pipeline

**Problem**: `configs/pipeline.yaml` (default) lists the spec-079 unified chain ending in
`assign_people_clusters` and does NOT list `cluster_people`. The real run's plan still contains
`cluster_people` (step 37, after `select_best`). Log: `assign_people_clusters: 80 clusters / 484 assigned
faces`, then `cluster_people: HDBSCAN: 118 clusters`, which replaces `context.people_clusters`. The album's
118 people (and the 121 of the 2026-10-09 run) are the deprecated clusterer's output.

**Root cause**: `identity_refinement` declares `depends_on=["cluster_people", "assign_people_clusters"]`
with a comment that "the builder ignores a dependency that isn't present in the run". It does not:
`PipelineBuilder.build(..., auto_resolve=True)` ADDS every registered missing dependency
(`builder.py:_resolve_dependencies`), so the deprecated step is pulled back in on every default run.

**Options**: (1) drop `"cluster_people"` from `identity_refinement.depends_on` (legacy pipelines that list
it still order correctly via `requires={"people_clusters"}`); (2) give the builder an "order-after-if-present"
kind of dependency that never auto-adds; (3) both, plus a builder test that a step's ordering-only deps are not
added. Rec: (3). Then re-run Slovakia26 and compare people counts (expect far fewer than 118) before trusting it.

**Reproduction**: `PipelineBuilder().build(<default steps>, auto_resolve=True)` -> names include

**Resolution (2026-10-16)**: removed `"cluster_people"` from `depends_on` in `identity_refinement.py`,
`cluster_by_identity.py`, `select_best_per_person.py`. Second effect found while tracing: because the
auto-added step was ranked last, `identity_refinement` and `cluster_by_identity` ran AFTER `select_best`, so
`select_best` never received the per-person sub-groups (`context.face_clusters`). Both fixed by the same change.
Also: `pipeline_service.py:192` drops the `cluster_people` settings when the step is not listed, so the
auto-added step ran with its defaults (HDBSCAN). Tests: `tests/pipeline/test_builder.py::TestDefaultPipelinePeopleClustering`
(3; fail before, pass after). **Expect** people and picks to change on the next run. Explainer:
`docs/project/SIGHTING-132_flow.html`.
`cluster_people`; or grep a worker log for `cluster_people:` after `assign_people_clusters:`.

---

### SIGHTING-131: Dev box commit charge pinned at its limit -> every local model load fails
**Status**: OPEN, intermittent — cleared on its own 2026-10-10 ~23:40 without a reboot (commit 31.1 / 67.9 GB; the page file had shrunk); `tests/pipeline` then 183 passed. Cause unknown; capture evidence next time.
**Severity**: High for local work (no model can load: no local pipeline run, model tests crash), none for the Modal worker
**Reported**: 2026-10-10 (spec-112 Phase A test run)
**Persona**: DevOps / Environment

**Problem**: Windows reports 126.6 GB committed of a 127.9 GB commit limit (11.8 GB physical free), while the
largest visible process commits 1.6 GB. Model loads then fail: ONNX Runtime `Load model ... 1k3d68.onnx
failed: bad allocation` (`tests/pipeline/steps/test_extract_face_embeddings.py`), and torch dies with
`Windows fatal exception: access violation` allocating DINOv2 (`tests/pipeline/test_integration.py`,
`dinov2.py:_build_model`), which kills the pytest process.

**Suspicion**: commit held outside any listed process -- a driver / kernel pool leak, or a page-file-backed
section kept alive by a crashed process (repeated killed model-loading Python processes on 10-09). Not code:
the same tests load models fine in the Modal container, and the failure moves to whichever test loads first.

**Reproduction**: `Get-CimInstance Win32_OperatingSystem` -> (TotalVirtualMemorySize - FreeVirtualMemory)
near the limit; `.venv/Scripts/python -m pytest tests/pipeline -q` -> access violation at the first model load.

**Next**: if it recurs, before anything else capture: `Get-Counter '\Memory\Committed Bytes','\Memory\Pool Paged Bytes','\Memory\Pool Nonpaged Bytes'`,
the sum of process `PrivateMemorySize64`, and RAMMap Use Counts. Process private commit summed to ~25 GB once
cleared, so a ~95 GB gap points at a short-lived process (e.g. a model-loading job elsewhere on the box) or a
page-file-backed section, not a steady leak. Reboot only if it does not clear.

---

### SIGHTING-130: GeoCalib tilt angle is nondeterministic on the GPU worker (blocks spec-110 AC4 byte-identity)
**Status**: OPEN (found 2026-10-09; options below, owner's call)
**Severity**: Low for curation (composite scores and picks were identical in every double run), Medium for the contract (album.json cannot be byte-compared while `score.tilt` jitters)
**Reported**: 2026-10-09 (spec-110 AC4 double runs on the L4)
**Persona**: ML Engineer / Pipeline

**Problem**: three `curate_job` double runs of the same 48 Slovakia26 images produced identical picks,
order and composite scores, but `Pick.score.tilt` differed: -0.84 vs -0.76 deg (plain), then
**-0.54 vs -1.40 deg** with `cudnn.deterministic=True`, `benchmark=False`, TF32 off. So it is not cuDNN
autotuning or TF32 rounding; GeoCalib's estimate itself varies run to run on CUDA by up to ~1 deg.
Everything else in the album is byte-identical (`reports/_modal_job_slovakia48_{pb4,det}.json`).

**Suspicion**: GeoCalib's LM refinement / sampling is sensitive to nondeterministic CUDA kernels
(scatter/atomics) that the cudnn flags do not cover; `torch.use_deterministic_algorithms(True)` may
either fix it or raise on an unsupported op. Not yet tested. The affected photo likely has low tilt
confidence (angle is noise when `roll_uncertainty` is high), which is why no penalty moved.

**Options**: (1) `torch.use_deterministic_algorithms(True)` + `CUBLAS_WORKSPACE_CONFIG=:4096:8` in the
worker and re-measure; (2) run `score_tilt` on CPU in the worker (0.24 s/img -> slower, but the step
was deterministic in the CPU container); (3) contract-level: store `tilt` only when confidence passes
the gate (else null) and round to 0.1 deg — AC4 then compares what the album actually uses.
Recommendation: (3) now (cheap, honest), (1) as a follow-up measurement.

---

### SIGHTING-128: `album.json` silently omits photos dropped before scoring (48 staged -> 38 in the album)
**Status**: OPEN — needs an owner decision on the reason code before it is fixed
**Severity**: Medium (breaks the stated show-everything principle: the front end cannot offer a
photo back to the user if the album never mentions it)
**Reported**: 2026-10-09 (surfaced by the owner's 48-photo Modal GPU job run)
**Persona**: SW Engineer / Album contract

**Problem**: `sim_bench/album/schema.py` says the Album "carries EVERY photo (picks +
dropped-with-reason), honoring the show-everything principle: curation is a proposal, not a verdict".
It does not. `normalize()` builds its universe as
`set(composite_scores) | set(scene_cluster_labels) | set(set_aside) | set(selected)`, so a photo that
a pre-scoring gate removed from `active_images` (quality/face filters) appears in **none** of those
and vanishes from the album entirely.

**Evidence**: `reports/_modal_job_slovakia48.json` — 48 images staged, `counts.uploaded = 38`,
`set_aside = 0`, 13 picks + 25 `near_dup` dropped = 38. Ten staged photos are unaccounted for in
`album.json`. The same run shows the rest of the contract healthy (all score fields populated, theme
present), so this is the universe, not the translation.

**Decision needed (owner)**: how should a pre-scoring drop read in the UI?
  (a) add a `FILTERED` reason code to the contract (clearest, but it changes the spec-106 P0 shape);
  (b) reuse `NOT_SELECTED` with a `reason_detail` naming the gate (no contract change, vaguer);
  (c) leave them out deliberately and soften the docstring (then "show everything" is not the rule).
Recommendation: (a) — the reason is genuinely different from "not among the top picks", and the
front end will want to say which gate dropped it; `promotable` then also means something concrete.

**Fix sketch** (once decided): take the universe from the discovered input set
(`context.image_paths`, or the job's staged inputs, which `JobCurator` already has) instead of from
the score dicts, and carry the gate name from `context.filters` / `step_decisions` into
`reason_detail`. Needs a test that stages N images, filters some before scoring, and asserts
`counts.uploaded == N`.

### SIGHTING-127: RAM++ (`RamTagger`) load segfaults on the local CPU venv -> no local default-pipeline run
**Status**: OPEN (blocks local full-pipeline runs; the same load works in the Modal container)
**Severity**: Medium (local-only: the worker path is unaffected, but the default pipeline cannot be
run or compared on the dev box, so Modal is the only place the full album path can be proven)
**Reported**: 2026-10-09 (surfaced by the spec-110 T2.1 local storage-reference proof)
**Persona**: SW Engineer / Pipeline

**Problem**: `RamTagger(device="cpu")` dies with a Windows access violation
(exit `-1073741819` / `0xC0000005`) immediately after `ram_plus(...)` prints the vocab-expansion
notice ("The new embeddings will be initialized from a multivariate normal distribution..."). Any
pipeline containing `triage_content` therefore cannot run locally: the process dies at step 3 of 38.

**Reproduction** (no pipeline needed, so this is not a serving bug):
```
.venv/Scripts/python -c "import sys; sys.path.insert(0,'.'); from sim_bench.triage.content import RamTagger; RamTagger(device='cpu')"
```
-> exits `-1073741819` in both git-bash and PowerShell. `minimal_pipeline` (no `triage_content`)
runs locally to completion on the same images.

**Suspicion**: a native-library conflict in the local venv at swin_l + BERT embedding-resize time
(timm/transformers against the pinned torch 2.4 CPU build), of the same family as SIGHTING-111
(three OpenCV variants). The Modal image pins the same versions and loads RAM++ fine on CPU and
GPU, which points at the local install, not the code.

**Impact on spec-110**: the local AC3 comparison run can only use `minimal_pipeline`; the full
38-step comparison has to be the Modal CPU run. Noted in `specs/110-.../updates.md`.

**Next step**: compare `pip freeze` against the Modal image pins (`sim_bench/serving/modal_app.py::full_image`)
and try the load with `mean_resizing=False`; file the fix under its own spec if it turns out to be a pin change.

### SIGHTING-126: scene cluster ids and pick order are not stable across runs (album.json not reproducible)
**Status**: RESOLVED 2026-10-09 (the album numbers and orders its own scenes; 6 tests)
**Severity**: Medium (the curation decision is stable; its *presentation* is not -- scene ids,
`Pick.order` and `beat`/`beaten_by` lists varied run to run, so album.json could not be diffed,
cached or compared, and spec-110 AC4 could not be claimed)
**Reported**: 2026-10-09 (surfaced by the spec-110 T2.1 local two-run proof)
**Persona**: SW Engineer / Pipeline

**Problem**: `extract_scene_embedding` returns a dict whose key order varies between runs on
identical inputs; `cluster_scenes` feeds those rows to HDBSCAN, whose cluster *id numbering* follows
row order; `select_best` then iterates `scene_clusters`. The partition and the scores are identical
run to run -- the same 4 photos with the same composite scores -- but the same group was cluster 0
in one run and cluster 1 in the next, and the picks came out in a different order.

**Evidence**: two consecutive `JobCurator` runs over the same 12 staged Slovakia26 images
(`minimal_pipeline`, CPU):
```
A picks: [(181558, 0.591537, scene 0), (181233, 0.579506, scene 1), (181213, 0.51635, scene 1), (174227, 0.550084, -1)]
B picks: [(181233, 0.579506, scene 0), (181213, 0.51635, scene 0), (181558, 0.591537, scene 1), (174227, 0.550084, -1)]
```
A row-order probe confirmed `scene_embeddings` key order differs between runs while the per-image
labels agree, i.e. the instability is in the numbering, not the clustering.

**Fix / prevention**: canonicalize in `sim_bench/album/normalizer.py` rather than in the clusterer
(cluster ids are inherently arbitrary; the album is where a stable contract is owed):
scenes renumbered `0..n-1` by their earliest photo, picks ordered by EXIF capture time (falling back
to the id), `beat` / `beaten_by` sorted. `tests/album/test_normalizer.py::ut_AlbumDeterminism`
(6 tests) pins it, including the permuted-ids case, so the normalizer stays order-insensitive.

**Verification**: the same two-run proof now reports identical albums (`created_at` excluded), and
`tests/serving/test_curate_job.py::test_rerunning_the_same_job_reproduces_the_album` asserts it on
the worker path. Scene 0 is now the first scene of the trip rather than an arbitrary one.


**Update 2026-10-09 (full roll, CLI session):** on all 715 Slovakia26 photos, 89 are absent from
album.json (626 present); spread over every day of the trip, so not one bad batch. All 89 have no composite
score, consistent with `filter_quality` (min_iqa 0.3 / min_sharpness 0.2) removing them from
`image_paths` before scene clustering. List in `reports/2026-10-09_slovakia_full_gpu/report.html`.

---

### SIGHTING-125: rebuilt Modal image resolves a PyArrow wheel incompatible with pinned NumPy
**Status**: RESOLVED 2026-10-09; full Modal GPU retry succeeded after the pin
**Severity**: High (real pipeline fails at `triage_content` before inference)
**Reported**: 2026-10-09
**Persona**: SW Engineer / Serving
**Problem**: a fresh image resolved an unpinned transitive PyArrow wheel requiring NumPy 2. `transformers` imports scikit-learn, which imports PyArrow, raising `ImportError: pyarrow requires NumPy 2.0 or newer, found 1.26.4`.
**Reproduction / evidence**: `reports/_modal_curate_gpu12_retry.log` and `.json`; Modal run `ap-4EGJfnlJ7n0Sc0fPVaAaqc`.
**Fix / prevention**: pin `pyarrow==21.0.0` (the local venv's working version) in the container image; retain the real-data smoke run after rebuilds.
**Verification**: `reports/_modal_curate_gpu12_retry2.json` (`ok=true`) and `.log`; Modal run `ap-9Jh59QFjqss55pWj7gORxH`.

### SIGHTING-124: GPU device routing stops at GeoCalib wrapper and RAM++ model
**Status**: RESOLVED 2026-10-09; offline regressions and real GPU retry passed
**Severity**: High (GeoCalib silently stays on CPU; RAM++ per-image failures become empty tags)
**Reported**: 2026-10-09
**Persona**: SW Engineer / Pipeline
**Problem**: `estimate_tilt(image, device)` called `estimate_tilt_raw(image)` without forwarding the device. `RamTagger` moved its model to CUDA but left its input tensor on CPU; the triage step catches inference exceptions and returns empty tags. The original GPU report has an empty facet distribution, unlike the CPU report on the same photos.
**Fix / prevention**: forward the device through the GeoCalib wrapper and move RAM++ input batches to the model device. Four offline CPU/CUDA routing cases in `tests/quality_assessment/test_tilt_device.py` and `tests/triage/test_ram_tagger_device.py` prevent recurrence without requiring a local GPU.
**Verification**: real GPU retry scored tilt for all 12 photos in 5.994 s (previous GPU: 55.518 s) and restored the exact CPU theme/facet distribution. Evidence: `reports/_modal_curate_gpu12_retry2.json` and `.log`.

---

### SIGHTING-129: pure-Python protobuf makes every InsightFace load cost ~60 s (dev box AND worker)
**Status**: RESOLVED 2026-10-09 — protobuf 4.25.3 (upb) + mediapipe 0.10.14 in the worker image, the venv, requirements.txt and the CLAUDE.md rule. Measured on the L4: FaceAnalysis construct 38.7 s -> 1.1 s (probe); in the pipeline, detect 88.7 -> 4.7 s and embeddings 69.6 -> 1.8 s; warm 48-image run 172 s -> 49 s. Local verification pending (dev box at its commit limit).
**Severity**: High for the live product (175 s fixed cost per curate, 134 s of it this; the <=3-5 min bar is unreachable with it), Medium for the dev box (silently inflates every face-step timing)
**Reported**: 2026-10-09 (spec-109 P1 GPU probes)
**Persona**: ML Engineer / Infra

**Problem**: `protobuf==3.20.3` (pinned `<4` for mediapipe 0.10.9) ships no C++ extension for Python
3.11, so `google.protobuf` runs its pure-Python parser (`api_implementation.Type() == "python"`).
InsightFace's `FaceAnalysis("buffalo_l")` calls `onnx.load()` on each model to read input
normalization (`landmark.py`, `arcface_onnx.py`); parsing the 144 MB `1k3d68.onnx` took **38 s** and
then raised `MemoryError` locally; the 174 MB `w600k_r50.onnx` is parsed the same way. Measured on
the L4 worker: FaceAnalysis construct = 61-71 s regardless of provider, with the files on local disk
and ONNX session creation itself < 1 s per model. The pipeline constructs it TWICE per run (detect
step + `insightface_native` embedding step) -> ~134 s of the 175 s fixed cost. The dev box pays the
same on every run (the "1.1 s/img detect over 57 images" baseline is mostly this).

**Reproduction**: `.venv/Scripts/python -c "from google.protobuf.internal import api_implementation; print(api_implementation.Type())"` -> `python`; time `onnx.load` of `~/.insightface/models/buffalo_l/1k3d68.onnx`.

**Fix candidates**: (1) protobuf 4.25 (upb, C-accelerated) + mediapipe >= 0.10.14 (accepts protobuf 4)
— being measured in a container variant; CLAUDE.md's `protobuf>=3.20,<4` rule would move to
`>=4.25,<5` with mediapipe bumped (mediapipe is NOT in `default_pipeline`, only `mediapipe_pipeline`);
(2) construct InsightFace once and share it between the two steps; (3) warm container (`@modal.enter`).
(1) removes the cost; (2)/(3) only hide it.

---

### SIGHTING-123: step JSON schema and typed Pydantic config disagree on `device` (AVA could never run on GPU)
**Status**: RESOLVED 2026-10-09 (device added to `ScoreAVAConfig`; worker validates each flip)
**Severity**: Medium (silent: the knob is documented in the step's `config_schema` and read by the step code, but the typed config `extra="forbid"` rejects it, so any pipeline that sets it fails validation and nobody sets it -> AVA always CPU)
**Reported**: 2026-10-09 (surfaced by the Modal worker's per-step device flip, spec-110)
**Persona**: SW Engineer / Pipeline

**Problem**: `score_ava` declares `device` in its `StepMetadata.config_schema` and reads
`config.get("device", "cpu")`, but `sim_bench/pipeline/steps/configs/score_ava.py::ScoreAVAConfig`
(spec-040 typed configs, `extra="forbid"`) has no `device` field. `validate_spec_or_raise` uses the typed
model, so `{"device": "cuda"}` is rejected: "Extra inputs are not permitted". The two schemas have no
test pinning them to each other.

**Suspicion -> confirmed**: spec-040 Phase 2 typed configs were written from the yaml blocks, not from the
JSON schemas, so any knob the yaml did not set was dropped.

**Reproduction**: `validate_step_config("score_ava", {"device": "cuda"})` -> ValidationError.

**Resolution**: `device: str = "cpu"` added to `ScoreAVAConfig`. The Modal worker now validates
`{**cfg, "device": ...}` per step and skips (and logs) any step whose typed config forbids it.
**Prevention (open)**: an architecture test asserting every key in a step's `config_schema.properties`
is accepted by its typed config (and vice versa). Other candidates to audit: `score_iqa`, `score_tilt`,
`score_occlusion` have no device knob at all (spec-109 P1 per-step GPU verification).

---

### SIGHTING-122: face counts diverge slightly between isolated and in-process pipeline runs
**Status**: OPEN
**Severity**: Medium (identical inputs + config should give identical outputs; a ±1–2 face divergence means either nondeterminism in detection or a real behavior difference at the isolation boundary — blocks a strict equality assertion in the spec-104 §5 equivalence E2E)
**Reported**: 2026-09-26 (surfaced by the spec-104 capacity experiment, `reports/2026-09-21_spec104_capacity/`)
**Persona**: SW Engineer / Pipeline

**Problem**: running the real `faces` pipeline on the same Germany image sets (768 px, cold cache,
production config) with `isolate_steps=True` vs the in-process path produced slightly different
total face counts: N=100 → 170/170 (equal), N=300 → 455 isolated vs 454 in-process,
N=500 → 794 isolated vs 796 in-process.

**Suspicion** (unverified): borderline-confidence detections flipping across runs — plausibly
run-to-run nondeterminism in the detector stack (thread scheduling / ONNX or torch op ordering on
CPU) rather than anything the isolation boundary changes. Not yet established whether two
*in-process* runs are even self-consistent; that's the first discriminating test.

**Reproduction**: `scripts/spec104_capacity_measure.py` at N=300 or N=500 against
`D:\albumify_vs_vlm\germany\imgs768`, compare face counts across modes (slow: ~10–15 min/config, CPU).

**Suggested follow-up**: (1) run the same mode twice — if counts already differ, this is detector
nondeterminism and the spec-104 §5 equivalence test should assert with a small tolerance;
(2) if same-mode runs are stable, diff the per-image detections between modes to find which images
flip and root-cause the boundary difference (e.g. env/thread config the child doesn't inherit).

---

### SIGHTING-121: two current modules have zero suite-test coverage (surfaced by the full-lane cleanup)
**Status**: OPEN (non-blocking; noted 2026-09-13 while removing dead smoke scripts)
**Severity**: Low (no known bug; a coverage gap, not a failure)
**Reported**: 2026-09-13
**Persona**: SW Engineer / Test Infra

**Problem**: removing the abandoned `test_*` smoke scripts (see `fix/full-lane-tuning`) revealed that
the only things ever exercising two *current* modules were those broken print-scripts — so with them
gone, these have **no assertion-based test in `tests/`**:
1. `sim_bench/datasets/siamese_dataloaders.py` — `EndToEndPairDataset`, `get_dataset_from_loader`
   (the removed script `examples/test_refactored_dataloaders.py` also referenced a since-deleted
   `ExternalDatasetAdapter`).
2. `sim_bench/image_processing/degradation.py` — `create_degradation_processor` (the removed
   `examples/test_degradations*.py` used it, but via the retired Gen-1 `create_quality_assessor`).

**Suggested follow-up**: if either module is on a path we still care about, add a small synthetic-fixture
unit test in `tests/` (no private data). Not doing it here — this branch is scoped to CI stabilization.

---

### SIGHTING-120: Albumify "hdbscan_pca" clustering option crashes — retired algorithm still offered in the UI
**Status**: RESOLVED 2026-09-11 (Option A: consolidated onto `hdbscan` + `pca_dim`; branch `fix/test-suite-stabilization`). Step routes the `hdbscan_pca` preset to `hdbscan`+`pca_dim` (verified identical), duplicate `hdbscan_pca.py` deleted, tests repointed. UI preset still works.
**Severity**: Medium (a user-selectable clustering method in the Albumify pipeline crashes the run; incomplete refactor left a live dropdown option pointing at a deleted engine)
**Reported**: 2026-09-05 (surfaced by the `TestHDBSCANPCAClusterer` failures during test-suite stabilization)
**Persona**: SW Engineer / Pipeline

**Problem**: `sim_bench/clustering/base.py` was deliberately refactored — *"PCA is now a param
(`pca_dim`) on hdbscan/hybrid methods, not a separate algorithm"* — so `hdbscan_pca` was dropped
from the factory registry. But the refactor was incomplete: `cluster_people._run_hdbscan_pca` still
calls `load_clustering_method({'algorithm': 'hdbscan_pca', ...})`, and the method is still offered in
the step enum, the Pydantic config, `configs/pipeline.yaml`, and the **Albumify clustering dropdown**
(`app/streamlit/.../pipeline_runner.py`). Selecting it raises
`ValueError: Unknown clustering algorithm: hdbscan_pca`.

**Verification the fix is safe (behaviour-preserving)**: the standalone `HDBSCANPCAClusterer` and the
`HDBSCANClusterer` + `pca_dim` path are the same pipeline (PCA -> normalize -> cosine distance ->
HDBSCAN(precomputed)). Ran both on identical embeddings with matched params: **exact-match labels,
ARI=1.000** at pca in {64, 256, None}. So routing the preset to `hdbscan` + `pca_dim` changes nothing.

**Resolution (Option A — one implementation)**:
1. `cluster_people._run_hdbscan_pca` routes to `algorithm='hdbscan'` with `pca_dim = pca_components`
   (metric/min_cluster_size/epsilon preserved) — the `hdbscan_pca` UI preset now works, identically.
2. Delete the duplicate `sim_bench/clustering/hdbscan_pca.py`.
3. Repoint `TestHDBSCANPCAClusterer` (`tests/clustering/test_mutual_knn.py`) to `HDBSCANClusterer` +
   `pca_dim` (the old `test_basic_clustering` was itself buggy: expected `pca_components==64` but PCA
   caps to n_samples=20).
No UI/config/yaml changes needed — the `pca_components` plumbing is intact and the preset name stays
(it's the only UI path to PCA+HDBSCAN; the step's plain `hdbscan` is euclidean/no-PCA).

**Prevention**: a factory-vs-consumer parity check would catch a step offering an algorithm the
registry doesn't provide. Tracked as a follow-up, not built here.

---

### SIGHTING-119: full test suite is uncollectable — old manual scripts run at import time and crash pytest
**Status**: OPEN (found 2026-09-04 during pre-app test-suite triage)
**Severity**: High (the entire `pytest tests/` run aborts with INTERNALERROR before any test executes; masks the true pass/fail state of the whole suite. The scoped `fast-tests` CI lane is unaffected, so this was invisible on CI.)
**Reported**: 2026-09-04
**Persona**: SW Engineer / Test Infra

**Problem**: `pytest tests/ --collect-only` dies with `INTERNALERROR`. Several flat top-level
`tests/test_*.py` files are **manual scripts, not pytest tests** (e.g. `test_full_e2e_flow.py`
docstring says "Run: python tests/test_full_e2e_flow.py"). Their logic runs at **module top level**,
so pytest executes it during *collection* (import), before markers are ever read:
- `tests/test_full_e2e_flow.py:52` — `sys.exit(1)` when the backend isn't up → SystemExit aborts collection.
- `tests/test_quality_assessment.py:14` — `from sim_bench.quality_assessment import NIMAQuality` (removed) → ImportError aborts collection.
- ~8 more flat scripts do top-level `requests`/`sys.exit`/live imports (`test_album_workflow`, `test_clip_integration`,
  `test_model_hub`, `test_photo_analysis`, `test_selection_export`, `test_phase15_smoke`, `test_face_clustering_isolated`,
  `test_face_crop_integrity`). Collection crashes serially — fix one, the next aborts.

**Root cause**: leftover early-project scripts named `test_*.py` sit in the collected tree but were
never real pytest tests. Because a module is **imported during collection regardless of its markers**,
marking them (`@pytest.mark.e2e`, etc.) does NOT prevent the crash — import-safety must come first.

**Prevention**: (1) all test modules must be import-safe (no side effects at module scope; script bodies
under `if __name__ == "__main__":`). (2) a CI step runs `pytest --collect-only` and fails on INTERNALERROR,
so an import-unsafe script can never silently return.

**Also surfaced (stale statuses to reconcile while here)**:
- SIGHTING-116 (person_penalty 0.02 vs 0.22) — **already fixed** (its test passes in the current `fast-tests` lane).
- SIGHTING-115 (filter_quality_gate stale import) — **appears already fixed** (alias/comment in place; verify on a clean collect).
- SIGHTING-113 item: `tests/quality_assessment/test_learned_clip.py` still imports archived `clip_aesthetic` — repair or guard.

**Plan (branch `fix/test-suite-stabilization`, approved 2026-09-04)**:
1. Make the flat manual scripts import-safe (`if __name__=="__main__"` guards; repair/guard dead imports). Delete nothing.
2. Add a `needs_data` marker + a conftest fixture that auto-skips when the dataset root (`SIM_BENCH_DATA_ROOT`, replacing
   hardcoded `D:\` paths) is absent. 22 files reference private datasets and need this.
3. Two-lane CI: keep `fast-tests` (model-free, gates merge); add `full-tests` (installs the ML stack, caches model
   weights, runs everything **except** `needs_data`) on push-to-main / nightly.
4. Later (separate effort): secure storage for the private datasets → point `SIM_BENCH_DATA_ROOT` at it so the 22
   `needs_data` tests can also run in CI.

**Decoupled decision**: the existing Streamlit apps are NOT being removed as part of this. Stabilize first.

---

### SIGHTING-118: pre-existing test failures surfaced by the spec-103 full pipeline+architecture run
**Status**: RESOLVED 2026-07-24 (fixed while standing up CI — see Resolution).
**Status (history)**: OPEN 2026-07-22 (found during spec-103 build_scene_distance close-out; NOT caused by spec-103 — all in code paths untouched by the scene-distance change)

**Resolution (2026-07-24)**:
1. `test_person_penalty_strategy` — the CODE was correct (a person with no visible face is penalized as
   occluded via `OccludedFacePenaltyStrategy`, default 0.2, spec-097); the TEST expectation was stale.
   Updated expected `0.02` → `0.22` (body 0.02 + occluded-face 0.2) with an explanatory comment.
2. `test_no_raw_collection_iteration` — added `score_tilt.py` to the ALLOW_LIST (scoring producer,
   consistent with `score_iqa`/`score_occlusion`). Pre-existing spec-099/100 debt.
3. `test_face_embedding_validation` collection error — import updated
   `filter_quality_gate.FilterQualityGateStep` → `quality_gate.QualityGateStep` (spec-053 consolidation).
4. Model/data integration tests (`test_face_embedding_validation`, `test_face_pipeline_e2e`,
   `test_face_recognition_benchmark`) marked `pytestmark = pytest.mark.slow` — they need InsightFace
   models + local `D:\` test data and can't run in a clean CI runner. Excluded from the default fast
   suite; run explicitly with `pytest -m slow`.
CI (`.github/workflows/tests.yml`) now runs the model-free fast suite on every push/PR.
**Severity**: Low-Medium (unit/architecture debt; none block scene clustering or the default album run)
**Reported**: 2026-07-22
**Persona**: SW Engineer / Pipeline

**Problem**: `pytest tests/pipeline tests/architecture` has 3 failures unrelated to scene clustering:
1. `test_no_raw_collection_iteration_outside_allow_list` — `sim_bench/pipeline/steps/score_tilt.py:58`
   does `paths = [str(p) for p in context.image_paths]` (raw collection iteration) without going
   through `ctx.filters.active(...)` and is not in the guard's ALLOW_LIST. Pre-existing debt from
   spec-099/100 (verified: the line predates this session; my only score_tilt edit was the SIGHTING-117
   `release()` hook). Fix = migrate to `ctx.filters` OR allow-list the file with a reason.
2. `test_scoring_strategy.py::test_person_penalty_strategy` — expects person_penalty `0.02`, code
   produces `0.22` (10x). Test-vs-code drift, likely from a penalty-formula change (spec-084/098 area).
3. `test_face_recognition_benchmark.py::test_intra_person_similarity` — InsightFace intra-person mean
   similarity `0.407 < 0.5` threshold (person 00000). Data/model/threshold; environmental.
   ALSO: `test_face_embedding_validation.py` fails COLLECTION — imports the deleted
   `sim_bench.pipeline.steps.filter_quality_gate` (consolidated into `quality_gate` by spec-053). Stale test.
**Repro**: `.venv/Scripts/python -m pytest tests/pipeline tests/architecture -q --ignore=tests/pipeline/test_face_embedding_validation.py`
**Suspicion**: (1) allow-list omission, (2) expectation not updated after a penalty change, (3) model/threshold,
(4) test references a module deleted by spec-053. None touch scene clustering.

---

### SIGHTING-117: full album pipeline OOM-kills at occlusion CLIP load (no models freed between steps)
**Status**: PARTIAL — release-per-step landed 2026-07-19; cheap half (extract_face_embeddings) fixed 2026-07-30; durable half (torch creep → process isolation) re-diagnosed 2026-07-30 and specced. See Resolution + UPDATE 2026-07-30.

**UPDATE 2026-07-30 — MEASURED root cause CORRECTS this sighting's text.** Three probes
(scratchpad/sighting117_probe*.py, isolation_proto.py) on the real 768px working sets:
1. The recorded cause ("InsightFace retains detections; grows with image count") is WRONG.
   Detections are tiny; aligned crops are also small (Budapest 67 MB, Austria 149 MB).
2. Real cause = **stacked model memory that release() never returns to the OS.** Full `faces`
   pipeline peaks 1735 MB (122 imgs) / 2090 MB (474). Peak is ~model-count-bound; image count
   adds only a few hundred MB. Default pipeline (+CLIP occlusion +GeoCalib tilt +Siamese) → 3 GB+.
3. Per-step "freed": only InsightFace ONNX steps release cleanly (detect freed ~471 MB). The
   torch steps (DINOv2 extract_scene_embedding +425, score_ava +187, detect_persons +164) each
   null their handle + gc yet RSS drops 0. On Windows there is no in-process way to return torch
   CPU memory (no CUDA empty_cache equiv, no malloc_trim). Process isolation PROVEN to recover
   100% (child does DINOv2 work → parent RSS delta +0 MB; in-process → +1105 MB retained).
- **FIXED (cheap half) 2026-07-30**: `extract_face_embeddings` had NO release() override (pure
  omission from the 2026-07-19 pass) → added it, reclaims ~360 MB (ONNX, so it works). Verified.
- **REMAINING (durable half)**: the ~776 MB torch creep needs per-stage process isolation. Now
  specced as the level-based staged pipeline (image/face/scene stages, each a subprocess that
  exits). Supersedes the "stream/batch InsightFace detections" framing (which would NOT have
  fixed it — the grower is models, not detections).
**Status (history)**: OPEN (found 2026-07-17 during spec-102 Albumify-vs-VLM pilot)
**Severity**: Medium (blocks running the full 33-step `default_pipeline` on low-RAM machines; forces a reduced `faces` variant that drops occlusion/tilt penalties)
**Reported**: 2026-07-17
**Persona**: SW Engineer / Pipeline

**Problem**: Running `default_pipeline` on 122 Budapest images (768px) via `execute_spec` dies
**silently** (no Python traceback) immediately after `occlusion scorer loaded: clip_b32_gmax_v2`
logs. All prior steps completed (faces, DINOv2 scene embedding, IQA, AVA). Signature of an OS OOM
kill: every heavy model (YOLOv8s-pose, InsightFace buffalo_l, DINOv2-base, AVA resnet50, CLIP-b32)
stays resident because steps never release their model after finishing, so peak RSS = the SUM of all
models, and CLIP tips it over.
**Repro**: `.venv/Scripts/python scripts/experiment_albumify_vs_vlm.py albumify --trip budapest --pipeline default`
(watch it end at the occlusion-load line with no traceback).
**Workaround in use**: spec-102 added a `faces` pipeline variant (default minus score_occlusion/
score_tilt/straighten + the post-select_best face tail) which completes — but the album arm then has
NO occlusion/tilt penalties.
**UPDATE 2026-07-18 (spec-102 expansion)**: the `faces` variant ALSO OOMs at scale — hard
`MemoryError` in `insightface_detect_faces` on Austria's 474 images (InsightFace retains detections
for every image; memory grows with image count, not just model count). So `faces` only works for
small trips (~120 imgs, Budapest). For Austria (474) / Germany (797) the album arm fell back to the
`minimal` pipeline (DINOv2 scene-dedup + IQA/AVA, no InsightFace) — which scales (per-batch memory)
but has NO person-penalty either. Net: on this machine the full people-aware album pipeline cannot
run beyond ~120 images. The real fix (release-model-per-step + stream/batch InsightFace instead of
holding all detections) is needed for any production album run on real-size trips.
**Fix (proposed, not done)**: have each model-owning step release its model (del + gc/torch cache
clear) once its outputs are in context, OR add a lightweight step-teardown hook so peak memory is
one-model-at-a-time. Root cause = no model lifecycle management across the step sequence.

**RESOLUTION 2026-07-19 (release-model-per-step)**: added a `release()` lifecycle hook to
`BaseStep` (default no-op) + `_release_models(*attrs)` helper (nulls handles, `gc.collect()`).
`PipelineExecutor._execute_step` now calls `step.release()` in a `finally` after every step —
success OR failure — so peak RSS is ONE model, not the sum. All 12 model-owning steps override it:
score_occlusion (CLIP), classify_scene (CLIP), score_ava, score_iqa, score_tilt (GeoCalib),
insightface_detect_faces, insightface_score_eyes, insightface_score_expression, score_face_quality,
select_best (Siamese), detect_persons (YOLO), extract_scene_embedding (DINOv2). Steps whose model is
a method-local (caption_images/BLIP, infer_geo_clip/StreetCLIP, validate_alignment/InsightFace) never
leaked and need no override. Design rule (owner, 2026-07-19): a model is kept resident ONLY if a later
step needs it, and then it must live in `context` as an explicit shared dependency (executor releases
those at end-of-run) — private step state that is neither shared nor released is a pure leak.
Tests: `tests/pipeline/test_step_release.py` (6, incl. release-called-on-failure). Verified end-to-end:
full 33-step `default_pipeline` on 122 Budapest imgs now completes with occlusion+tilt populated (was
a silent OOM kill before).
**DEFERRED (separate follow-up)**: the InsightFace-holds-all-detections memory growth on big trips
(Austria 474 / Germany 797) is a DIFFERENT axis (data, not model count). Release-per-step lets the
full pipeline run on small/medium trips; streaming/batching InsightFace detections is still needed for
production-size trips. Tracked as the remaining half of this sighting.

---

### SIGHTING-115: test_face_embedding_validation.py fails to collect (stale import)
**Status**: OPEN (found 2026-07-13 during spec-099 tilt wiring)
**Severity**: Low (one test file; unrelated to tilt work — does not touch it)
**Reported**: 2026-07-13
**Persona**: SW Engineer

**Problem**: `tests/pipeline/test_face_embedding_validation.py:30` imports
`sim_bench.pipeline.steps.filter_quality_gate`, which does not exist (only
`filter_quality.py` does). Collection errors out, interrupting any `pytest tests/pipeline/`
run. The file is unchanged since commit 01d292c; the module was evidently renamed/removed
without updating this test.
**Suspicion**: `filter_quality_gate` → `filter_quality` rename (or the gate step folded in)
left this import dangling. **Repro**: `.venv/Scripts/python -m pytest tests/pipeline/test_face_embedding_validation.py --co`.
**Fix (proposed, not done)**: update the import to the current step, or delete the test if
the gate step is gone. Left for the owner of that step to adjudicate (propose-don't-fix).

### SIGHTING-116: test_person_penalty_strategy expects stale penalty value (0.02 vs 0.22)
**Status**: OPEN (found 2026-07-13 during spec-099 review)
**Severity**: Low (one test; unrelated to tilt — code path untouched by spec-099)
**Reported**: 2026-07-13
**Persona**: SW Engineer

**Problem**: `tests/pipeline/test_scoring_strategy.py::test_person_penalty_strategy` asserts a
body-orientation penalty of `0.1 * (1 - 0.8) = 0.02` but the current `PersonPenaltyComputer`
returns `0.22`. `person_penalty.py` / `scoring_strategy.py` are unchanged by spec-099, so this is a
stale test vs an evolved penalty formula/weights, not a regression.
**Repro**: `.venv/Scripts/python -m pytest tests/pipeline/test_scoring_strategy.py::test_person_penalty_strategy`.
**Fix (proposed, not done)**: re-derive the expected value from the current penalty config, or
update the test to construct the computer with an explicit weight. Owner: person-penalty author.

Note: `tests/pipeline/test_face_pipeline_e2e.py` also ERRORs (face-detection model / data
fixtures) — pre-existing environment dependency, same triage bucket.

### SIGHTING-114: Adjudicate page crashes on HEIC images (PIL.UnidentifiedImageError)
**Status**: RESOLVED (2026-07-08)
**Severity**: High (blocked the 82-adjudication gate at image 12)
**Reported**: 2026-07-08 by user, mid-adjudication
**Persona**: Senior SW Engineer

**Problem**: `st.image(path)` in `app/occlusion_review/main.py` crashed with
`PIL.UnidentifiedImageError` when the worklist reached a `.heic` file (124 of the 776
negatives are HEIC, from the Austria/Germany albums). Streamlit decodes image bytes via
PIL, which cannot read HEIC unless `pillow_heif` registers its opener. `explain.py` and
`occlusion_bench/saliency.py` already registered it; the app's display path did not —
the recurring HEIC blind spot (same class as the Track-D skip bug).

**Root cause**: pillow_heif registration was done per-module ad hoc instead of once at
app entry. **Prevention**: registration moved to app entry (`main.py` import time), and
the adjudicate image render is wrapped so a single unreadable file can never block the
queue (decision buttons render above the image and stay usable).

---

### SIGHTING-113: 3 pre-existing test failures on the unification/spec-040 base (not spec-093/094/095)
**Status**: OPEN
**Severity**: Medium (blocks a clean full-suite before merge)
**Reported**: 2026-07-03 (found running the suite to verify the Image Analysis Studio)
**Persona**: Senior SW Engineer

**UPDATE 2026-07-09** (spec-097 Stage-1 suite run, `tests/pipeline` + `tests/architecture`,
279 passed): two ADDITIONAL pre-existing items surfaced (these files previously weren't
reached because full runs aborted at the item-1 collection error):
4. **5 ERRORs** `tests/pipeline/test_face_pipeline_e2e.py` — class fixture passes
   `det_size`/`det_thresh` to `InsightFaceDetectFacesConfig` (`extra="forbid"`): the test
   was never updated when the config schema changed. Test drift, same class as item 1.
5. **FAIL** `tests/pipeline/test_face_recognition_benchmark.py::test_intra_person_similarity`
   — Person 00000 mean similarity 0.407 < 0.5 threshold (real-data drift; item-3 territory).
Also: item 3 (`test_app_cluster_equivalence`) PASSED in this run — may be flaky or fixed
en route; keep watching. None of the 5 touch spec-097 files (occlusion step/penalty/scorer);
spec-097's own 14 tests are green.

**UPDATE 2026-07-12** (spec-098 A4 verification — hard evidence for item 3):
`scripts/run_profile.py --profile profile_4.json --src D:\Budapest2025_Google` on BASELINE code
(spec-098 stashed) produced 7 clusters `[26,20,12,7,3,2,2]` (run `4b6d2fdb`), NOT the 15-cluster
`[35,24,14,…]` shape of reference run `6437d335` that the e2e_budapest suite pins. The headless
pipeline path cannot reproduce the v2 app's fresh-run baseline on this branch regardless of
spec-098. Scenario B (loading the stored reference run) still passes. Also 3 e2e_budapest scenarios
(A: "Load profile" locator timeout before any clustering; C: parent_run_id mismatch; F: quality-tab
plotly chart never renders) fail identically on baseline code — UI-level pre-existing breakage,
verified by stash-and-rerun. → the fresh-run E2E baseline needs re-anchoring once item 3 is fixed.

**UPDATE 2026-07-11** (spec-098 review run, `tests/quality_assessment`):
6. **ERROR (collection)** `tests/quality_assessment/test_learned_clip.py` —
   `ModuleNotFoundError: sim_bench.quality_assessment.clip_aesthetic`. The module was
   archived by commit `30e3791` (2026-01-19, "Archive legacy quality assessment system")
   but the test's import was never updated; it aborts collection for the whole
   `tests/quality_assessment` package (spec-098's `test_noise_robust.py` runs green when
   selected directly). Same class as item 1. → update/remove the test (also check
   `test_learned_prompts_only.py` and the 8 other clip_aesthetic references in
   examples/scripts/agent).

**Problem Description**: On branch `specs/093-095-analysis-studios` (off `unification/spec-040`),
the proper test packages run **354 passed, 2 failed, 1 error** (7 min). All 3 trace to the
spec-079 clustering-unification base work (commit `419185f`), NOT the analysis-studio commits —
verified: no 093/094/095 commit touches these files or their targets.

1. **ERROR** `tests/pipeline/test_face_embedding_validation.py` — `ModuleNotFoundError:
   sim_bench.pipeline.steps.filter_quality_gate`. That module **exists on `main`** but was deleted
   by the spec-079 unification; the test's top-level import was never updated. → update/remove the test.
2. **FAIL** `tests/pipeline/test_scoring_strategy.py::test_person_penalty_strategy` —
   `assert 0.22 == 0.02`; `PersonPenaltyStrategy` math drifted from the test's expectation
   (scoring code untouched by studio work). → reconcile expected value or the penalty formula.
3. **FAIL** `tests/architecture/test_app_cluster_equivalence.py::test_same_profile_yields_same_clusters`
   — app-vs-pipeline clustering no longer produce identical clusters (spec-079 territory). → investigate
   determinism / the two paths.

**Also**: `pytest tests/` as a WHOLE cannot run — ~30 script-style files under `tests/` do
module-level `sys.exit(1)` / hit live services (e.g. `test_full_e2e_flow.py` needs the backend on
:8000). One `SystemExit` at collection aborts the entire run (INTERNALERROR). These should be moved
to a `scripts/` or `tests/manual/` area or guarded so the suite is collectable headless.

---

### SIGHTING-112: universal_cache keys are path-string-sensitive (separator mismatch → no cache reuse)
**Status**: FIXED (2026-07-03)
**Severity**: Medium
**Reported**: 2026-07-03 (found verifying the Image Analysis Studio end-to-end)
**Persona**: Senior SW Engineer

**Problem Description**:
`universal_cache` keys a feature by the raw `image_path` STRING. The same image scored via a
folder typed as `D:\Budapest2025_Google` (batch script, backslash) vs `D:/Budapest2025_Google`
(studio text input, forward slash) produces DIFFERENT keys — so no cache is shared and the
studio recomputed everything (musiq at ~190 s/img over 6 images ≈ 19 min hang).

Evidence: `SELECT DISTINCT image_path FROM universal_cache WHERE feature_type='quality_musiq'`
returns both `D:\Budapest2025_Google\file.jpg` (122, from the batch) and
`D:/Budapest2025_Google\file.jpg` (6, from the studio — note forward-slash folder + backslash
filename from `os.path.join` on Windows). 122 backslash vs 6 forward-slash keys for the same images.

**Root cause**: no path normalization before building the `CacheKey`. The key is whatever string
the caller passed, which depends on how the folder was typed + `os.path.join`'s OS separator.

**Impact**: cache is fragile — same album, different separator ⇒ full recompute. Affects EVERY
cached step (score_quality, score_ava, geo steps), not just the studio.

**Proposed fix**: normalize the path once at the cache boundary — e.g. `CacheKey.__post_init__`
does `image_path = str(Path(image_path).resolve())` (or `.as_posix()`), OR `discover_images`
returns normalized paths. One-line-ish at the seam; add a test asserting `D:\x\a.jpg` and
`D:/x/a.jpg` map to the same key. Note: changing the key format invalidates existing rows
(one-time recompute) — acceptable, or migrate.

**Resolution (2026-07-03)**: `CacheKey.__post_init__` now applies `os.path.normpath` to
`image_path` (separators only, CASE PRESERVED — so existing Windows rows still match; `normcase`
would have lowercased and orphaned them). Chosen over `.resolve()` (which stats the filesystem
per key). Bonus: the studio's forward-slash keys now normalize to the SAME backslash form the
batch stored, so the studio immediately reuses the 122 already-cached Budapest scores — verified:
musiq over 6 studio-path images went from ~19 min recompute → **0.1 s cache hit**. Tests:
`tests/pipeline/test_cache_key_normalization.py` (4). 36 cache-using tests green, no regression.

---

### SIGHTING-111: Three conflicting OpenCV variants installed in .venv
**Status**: FIXED (2026-06-29)
**Severity**: Medium
**Reported**: 2026-06-29 (found during spec-093 Task 0 pyiqa spike)
**Persona**: Senior SW Engineer

**Problem Description**:
`.venv` has THREE packages that all ship the same `cv2` module and overwrite each
other's files:
- `opencv-python` 4.11.0.86
- `opencv-contrib-python` 4.9.0.80
- `opencv-python-headless` 4.11.0.86 (re-pinned from 4.13 by the pyiqa install)

Because they install into the same `cv2/` dir, the active build is whichever pip
wrote last — non-deterministic across reinstalls, and pip metadata is inconsistent.
This is what caused the `WinError 5: cv2.pyd Access is denied` mid-install when apps
were running (the file was being swapped while loaded).

**Suspicion / root cause**: incremental installs over time each pulled a different
opencv flavor; nothing pinned a single one in `setup.cfg`.

**Reproduction**: `.venv/Scripts/pip list | findstr opencv` -> 3 rows.

**Proposed fix (separate task, has blast radius - every `cv2` import)**:
1. `grep` for GUI calls (`cv2.imshow`, `cv2.namedWindow`, `cv2.waitKey`) to decide
   headless-vs-GUI. This is a server/Streamlit app -> likely none -> headless is fine.
2. Uninstall all three; reinstall exactly ONE (`opencv-contrib-python` if contrib
   modules are used and GUI is needed; else `opencv-python-headless`).
3. Pin it in `setup.cfg`. Run the test suite + a cv2-using pipeline step.

**Resolution (2026-06-29)**:
Collapsed to ONE variant: **`opencv-contrib-python==4.11.0.86`** (the superset).
Steps: uninstalled all three, deleted the leftover `site-packages/cv2/` dir, fresh
install, refreshed editable `sim-bench` metadata, widened `setup.cfg` pin to
`>=4.8,<4.12`.

Key learning — **no single opencv package satisfies every dependent's declared
name**: `mediapipe` + our own pkg want `opencv-contrib-python`; `facexlib`,
`sixdrepnet`, `ultralytics` want `opencv-python`; `pyiqa`, `albucore`,
`albumentations` want `opencv-python-headless`. They all merely `import cv2`, which
ANY variant provides, so the superset (contrib) is functionally correct for all.
`pip check` still emits cosmetic name-mismatch lines for the headless/plain
declarers — **expected and harmless**; verified by importing cv2, mediapipe,
ultralytics, insightface, facexlib, pyiqa (all OK). Chose contrib over headless
because `mediapipe` (core dep) declares contrib and contrib is a strict superset.

---

### SIGHTING-110: Configure & Run status poll ReadTimeout during heavy pipeline steps
**Status**: FIXED (2026-06-26, spec-091 Phase 1)
**Severity**: High
**Reported**: 2026-06-26
**Persona**: Senior SW Engineer

**Problem Description**:
The Configure & Run progress fragment (`_pipeline_progress_fragment`, polls every 2s)
crashed with `ReadTimeout (read timeout=30)` / `ApiError` while a pipeline ran. The
pipeline executes in the API process (FastAPI BackgroundTask → threadpool); a heavy
CPU/IO step holds the GIL / blocks long enough that the status request can't complete
within the 30s read timeout.

Aggravated by spec-088: the re-enabled "Export for analysis" step
(`face_cluster_export._generate_crops_from_bboxes`) re-opened each full source photo
**per face** to write crops — the biggest avoidable blocking work, run on every pipeline
because the toggle is on.

**Fix (Phase 1)**:
- Root reduction: the export now reuses the in-memory `face.aligned_face` crop produced
  by `align_faces` (no per-face source decode) — see `_crop_from_aligned` /
  `_crop_from_source`. tests/pipeline/test_export_crop_reuse.py.
- Band-aid: `_pipeline_progress_fragment` catches `ApiError` and shows "still working,
  retrying" instead of crashing; the fragment retries on its next tick.

**Deferred (spec-091 Phase 1 remainder)**: caching aligned crops to disk so `align_faces`
itself doesn't recompute across runs — touches the clustering input, needs the budapest
e2e gate to verify embeddings/clustering are unchanged. Not shipped in this pass.

### SIGHTING-109: loading a profile doesn't restore config_* sliders (e.g. min_sharpness)
**Status**: FIXED (2026-06-26)
**Severity**: High
**Reported**: 2026-06-26
**Persona**: Senior SW Engineer

**Problem Description**:
Saving a profile writes the value correctly (verified: `default11.json` has
`config.filter_quality.min_sharpness = 0.05`), but **loading** the profile leaves
the Sharpness slider on the old value (0.2, the API setting) instead of 0.05.

Root cause: spec-087's load (`_apply_profile_to_session`) used a "delete the
`config_*` widget keys and stage the profile config in `_pending_profile_config`,
then let the sliders re-initialise from `value=`" trick (`_resolve_saved_config`).
That does NOT reliably override an existing keyed widget in Streamlit — the slider
keeps its prior session value, so the loaded value never reaches the UI.

**Symptoms**:
- Load a profile → quality/detection/selection sliders show their previous values,
  not the profile's. Only the `rc_*` clustering widgets (set directly) restored.

**Fix (applied)**:
Load now **directly sets each `config_*` widget's session_state key** from the
profile's nested config via an explicit `widget_key -> (config path)` map
(`_WIDGET_FROM_CONFIG`). A keyed Streamlit widget always honours its session value,
so the loaded value reliably shows. Removed the fragile `_pending_profile_config` /
`_resolve_saved_config` indirection. Save path (full-config stash) unchanged.
Tests: `tests/streamlit/test_profile_save_load.py` updated to assert the widget
keys are set on load.

### SIGHTING-108: adaptive merge-threshold params are inert (merge always uses the fixed threshold)
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-06-26
**Persona**: Senior SW Engineer

**Problem Description**:
Five profile parameters that imply adaptive per-cluster merge thresholds have NO
effect — the conservative merge always uses the fixed `merge_exemplar_threshold`:
`use_adaptive_merge_threshold`, `merge_exemplar_percentile`,
`merge_global_percentile`, `merge_threshold_alpha`, `merge_threshold_beta`.

Evidence (`face_cluster/merge.py`):
- `_merge_clusters_internal` (~:288-290): comment "Fixed exemplar threshold (no
  adaptive computation)"; `cluster_thresholds = {}`; `global_threshold =
  self.config.merge_exemplar_threshold`.
- `_evaluate_merge_evidence` (:576-583): `merge_threshold = self.config.merge_exemplar_threshold`;
  `T_a = T_b = T_global_val = None`. The adaptive percentiles/alpha/beta are never read.

This is a config-knob-without-a-producer (the SIGHTING-060/061 class): the UI/profile
expose tunables that silently do nothing, so a user "tuning" them changes no behaviour.

**Symptoms**:
- Changing any of the 5 adaptive params has zero effect on clustering output.
- The FCParams descriptions/UI imply adaptive thresholds are used.

**Suspicion / Fix**:
Either (a) implement the adaptive threshold (compute T_local from intra-cluster
exemplar distances at `merge_exemplar_percentile`, T_global at
`merge_global_percentile`, blend `alpha*T_local + beta*T_global`, gate on it when
`use_adaptive_merge_threshold`), or (b) remove the 5 dead knobs from FCParams/UI.
Until then the parameter guide labels them "currently inactive".

### SIGHTING-107: Albumify "Export for analysis" toggle is dead (no FC export ever written)
**Status**: FIXED (2026-06-25, spec-088) — code-review passed (no blockers); real-run verification is the user's check
**Severity**: High
**Reported**: 2026-06-25
**Persona**: Senior SW Engineer

**Problem Description**:
The Configure & Run "Export for analysis" checkbox does nothing in the current
Albumify pipeline. No `face_clustering_*` export dir is written, so Albumify runs
can never be opened in the Face Clustering app's analysis tabs.

Root cause: the export only ever ran inside the monolithic `cluster_people` step
(`export_for_analysis()` is called ONLY at `cluster_people.py:291`, and
`context.fc_export_dir` is set ONLY inside it at `face_cluster_export.py:159`).
spec-079 replaced `cluster_people` with the unified 8-step chain
(`configs/pipeline.yaml:37-44`: quality_gate → … → assign_people_clusters), which
has **no export**. So the flag is sent (`cluster_people.export_for_analysis=true`)
but (a) no step reads it, and (b) `_broadcast_clustering_config` funnels the
clustering block through `FCParams` (no `export_for_analysis` field) and drops it.

**Evidence**: every run of album `Budapest2025_Google_run15` has
`pipeline_results.fc_export_dir = NULL`; the run's stored `step_configs` contains
`export_for_analysis: true` AND `assign_people_clusters` (unified) but no
`cluster_people` step.

**Symptoms**:
- `results/` has no `face_clustering_*` dir for recent albums.
- Cannot diagnose Albumify clustering in the FC app (no loadable export).

**Suspicion / Fix (spec-088)**:
Add a thin export step at the end of the unified chain that calls the existing
`export_for_analysis()` with `context.face_records` / `core_indices` /
`cluster_result` / `merged_cluster_result` / `merge_log` (all already populated),
gated by the toggle. Route the flag to that step (add to `FCParams` or a dedicated
step config) so it survives the broadcast.

**Related**: separate observation (needs its own investigation once export works) —
run15 produced 6 people / 93 faces with a 62-face mega-cluster, suggesting
over-merging vs the FC app on the same profile.

### SIGHTING-106: Configure & Run profile Save/Load drops all non-clustering params (e.g. sharpness)
**Status**: FIXED (2026-06-25, spec-087) — code-review passed, no blockers
**Severity**: High
**Reported**: 2026-06-25
**Persona**: Senior SW Engineer

**Problem Description**:
In Albumify "Configure & Run", saving a profile (e.g. "default8") via the profile
bar's **Save** button does NOT persist quality/detection/selection params. The user
changed `min_sharpness` to 0.1 and saved; the value was silently dropped.

Root cause (verified): the profile bar saves/loads only a fixed set of `rc_*`
clustering keys.
- `app/streamlit/components/pipeline_runner.py:24-31` — `_RC_PARAM_KEYS` is `rc_*` only
  (copied from the face_clustering Recluster tab, which has no quality params).
- `:135` (Save) — `params = {k: st.session_state[k] for k in _RC_PARAM_KEYS if ...}` —
  the sharpness widget key `config_min_sharpness` (`:241`) is not in the set → dropped.
- `:124-126` (Load) — only restores keys in `_RC_PARAM_KEYS`.

Meanwhile the authoritative `config` dict (`:375-438`) holds the full settings
(`filter_quality.min_sharpness`, etc.) and is used by **Run Pipeline** (`:453`) and the
separate, working **Save Settings** button (`:464` → `_save_user_settings`). Two parallel
config representations; the profile bar uses the thin one.

**Symptoms**:
- Edit a `config_*` field (sharpness, IQA, face size, det conf, max-per-cluster, dup
  threshold, ...), Save a profile, reload it → the field reverts. Only `rc_*` clustering
  params round-trip.

**Suspicion / Fix — Option B (chosen): one config representation, not two.**
Make profile Save/Load use the SAME full `config` blob that "Save Settings" already
builds and persists (the `user_settings.config` shape), instead of the hand-listed
`_RC_PARAM_KEYS` subset. End state: one config shape, one apply path, no key list to
drift (same class as spec-085).

Concrete steps:
1. **Build `config` before the profile bar renders** (or extract a `build_config()` helper
   called first). Today `config` is defined at `:375`, *after* the profile bar (`:118-141`),
   so the Save handler can't see it — that's why it fell back to session_state keys.
2. **Save** → `store.save(name, config)` (the full nested dict), not the `rc_*` subset.
3. **Load** → apply the saved `config` through the SAME code path that applies
   `user_settings.config` to the widgets at render (`:161` `saved_config = ...`), so there's
   a single config→widget mapping, not a second one that can drift.
4. Add a test: save a profile with `min_sharpness=0.1`, reload, assert it round-trips
   (and at least one non-quality field too).

**Design risks to decide during the fix (don't silently ignore):**
- **Cross-app profile interop:** the comment at `:22-23` says profiles are shared with the
  face_clustering Recluster tab, which reads top-level `rc_*` keys. If Albumify profiles
  switch to the nested `config` shape, that app won't find the clustering params.
  **DECISION (2026-06-25): option (b) — store BOTH** the flat `rc_*` keys (cross-app interop,
  unchanged) AND the full nested `config` blob (new). Save writes both; Albumify Load reads
  the nested `config`; the face_clustering app keeps reading `rc_*`. Neither app breaks.
- This is bug-shaped but the fix is a small refactor; if it grows, promote to a spec.

**Steps to Reproduce**:
1. Configure & Run → load a profile → change Sharpness to 0.1 → name "default8" → Save.
2. Reload "default8" → sharpness is not 0.1.

### SIGHTING-105: tests/test_selection_export.py imports a deleted module
**Status**: OPEN
**Severity**: Low
**Reported**: 2026-06-25
**Persona**: Senior SW Engineer

**Problem Description**:
4 of 7 tests in `tests/test_selection_export.py` fail with
`ModuleNotFoundError: No module named 'sim_bench.album.selection'`. The
`BestImageSelector` class and the `sim_bench.album.selection` module no longer
exist anywhere in the repo (selection logic moved to
`sim_bench/album/services/selection_service.py` and the pipeline
`select_best` step). The test was never updated after that refactor.

Discovered while running regression for spec-084 (Results metrics) — NOT caused
by it; the 3 non-importing tests in the file still pass.

**Symptoms**:
- `pytest tests/test_selection_export.py` → 4 failed (import error), 3 passed.

**Suspicion / Fix**:
Either repoint the tests at `selection_service` / `SelectBestStep`, or delete the
dead tests if the coverage is now provided by `tests/api/test_results_metrics.py`
+ pipeline tests. Decide during a test-triage pass; out of scope for spec-084.

---

### SIGHTING-104: People & Faces shows gray avatars; person detail shows no bbox
**Status**: FIXED (2026-06-25)
**Severity**: High
**Reported**: 2026-06-25
**Persona**: Senior SW Engineer

**Problem Description**:
The People & Faces grid renders the gray placeholder `👤` for every person
instead of the cropped face (screenshot: D:\people_faces.PNG), and the person
detail view never draws the face bounding box.

Root cause is a single format mismatch. `people_service._bbox_to_xywh`
(people_service.py:24-26) receives the spec-079 `FaceRecord.bbox` tuple, which is
in **pixels** `(x1,y1,x2,y2)`, and stores `[x1, y1, x2-x1, y2-y1]` — still
pixels (DB shows `[1719.0, 730.0, 511.0, 776.0]`). Every consumer assumes
**normalized [0,1]**:
- `people_browser.py:138` `_crop_face` multiplies bbox by image dims → pixel*dims
  is off-canvas → degenerate crop → `_load_face_thumbnail` returns None → gray.
- `people_browser.py:188` feeds `{"x":1719,...}` to `draw_face_bboxes` as
  normalized → box drawn off-canvas → invisible.
Legacy rows store ratios `[0.49, 0.15, ...]` and DO render, confirming the
producer-side regression introduced by the spec-079 unified chain.

**Symptoms**:
- All person thumbnails gray in the grid.
- No bounding box on the person detail's representative image.

**Fix (applied)**:
Source: added `_normalized_bbox(face)` in `people_service.py` (prefers spec-040
`bbox_*_ratio`; else normalizes the pixel bbox via `image_*_px`; else raw
reshape). Both write sites (`_get_thumbnail_info` + `create_from_clusters`) now
use it, so new rows persist [0,1]. `_bbox_to_xywh` docstring corrected — it only
reshapes, it never normalized. Consumer safety net: `people_browser._crop_face`
and the detail-view overlay detect pixel-scale (`max(bbox) > 1.5`) and normalize,
so existing pixel-format DB rows render WITHOUT a re-run/backfill. Verified by
cropping the real Budapest image with the real DB bbox -> correct face crop.
Tests: `tests/api/test_people_service_bbox.py` (6 tests, green).
Prevention: bbox-format contract documented inline at both boundaries + unit
test asserting normalized output.

**Steps to Reproduce**:
1. Run the Budapest pipeline (spec-079 chain), open People & Faces.
2. Observe gray avatars; query `people.thumbnail_bbox` → values > 1.

---

### SIGHTING-103: Results page slow — thumbnails re-encoded from disk every rerun
**Status**: FIXED (2026-06-25)
**Severity**: Medium
**Reported**: 2026-06-25
**Persona**: Senior SW Engineer

**Problem Description**:
The Results page (and cluster score tables) felt very slow. Streamlit reruns the
entire script on every widget interaction. `_image_to_base64_thumbnail` in
`components/metrics.py:15` and `components/gallery.py:185` was **uncached**, so
every rerun re-opened, EXIF-transposed, cropped, resized, JPEG-encoded and
base64-encoded every image on the page from disk (N disk reads + N encodes per
interaction). Compounding (not fixed here): base64 strings embedded in
`st.dataframe`, no pagination, and API results refetched each rerun.

**Symptoms**:
- Multi-second lag on any click in Results, scaling with image count.

**Suspicion / Fix**:
FIXED: added `@st.cache_data(show_spinner=False)` to both thumbnail encoders.
Follow-ups (deferred to the Results spec): pagination/lazy load, cache
`get_images`/`get_clusters` by job_id, and dedupe the 3 copies of the encoder.

**Steps to Reproduce**:
1. Open Results with a large album; click any radio/toggle; observe lag.

### SIGHTING-099: universal_cache never invalidates on schema/model_version change
**Status**: FIXED (2026-06-20)
**Severity**: High
**Reported**: 2026-06-20
**Persona**: Senior SW Engineer

**Problem Description**:
`sim_bench/pipeline/cache_handler.py::load_from_cache` invalidates a cache row
ONLY when the source image's mtime changes. It reads `model_version` into the
returned metadata but NEVER compares it — so when a step's output schema changes,
old rows are still served as valid hits forever.

Concrete impact (the spec-079 "20-vs-8" mystery): spec-070 added head `pose`
(yaw/pitch/roll) to `insightface_detect_faces` output. The Budapest
`feature_type='insightface_detection'` rows are dated 2026-02-19 — BEFORE pose
existed — so they carry no `pose` key. Both apps reload them → every
`FaceRecord.pose` is `None` → the pose quality gate silently no-ops. The spec's
Stage 0c diagnosis ("Albumify's producer never populates pose") is therefore
WRONG: the producer code DOES populate pose; the cache serves pre-pose data.

**Symptoms**:
- Re-running detection after a schema change does not refresh cached features.
- Quality gates that depend on a newly-added attribute silently disable.

**Suspicion / Fix**:
Make `load_from_cache` treat a `model_version` mismatch as a miss (steps pass a
version/schema tag that bumps when output schema changes), or scope-clear
`insightface_detection` on schema bumps. Prevention: any step that changes its
serialized output schema MUST bump its cache `model_version`.

**Steps to Reproduce**:
1. Inspect a Budapest `insightface_detection` cache row's JSON — no `pose` key.
2. Run any pose-gated pipeline on Budapest — 0 faces rejected by the pose gate.

**Resolution (2026-06-20)**:
`base.py::_process_with_cache` now reads an expected `model_version` from the
step's cache metadata and treats any stored row whose `model_version` differs
(including the legacy `None`) as a miss → recompute. `insightface_detect_faces`
declares `DETECTION_OUTPUT_VERSION = "det-v2-pose"`. Stale rows auto-invalidate;
future schema changes just need a version bump. The 122 pre-pose Budapest rows
were also cleared once to force the immediate re-detect.

---

### SIGHTING-100: Albumify vs FC v2 identity-count divergence is multi-confound (not pose)
**Status**: FIXED (2026-06-21)
**Severity**: Medium
**Reported**: 2026-06-20
**Persona**: ML Engineer

**Problem Description**:
spec-079 framed the 8-vs-24 identity divergence as a single producer-pose bug.
Empirically (2026-06-20, Budapest+profile_5) it is NOT pose (see SIGHTING-099 —
both apps read pose-less cache). With the shared 8-step clustering chain wired
into Albumify, `assign_people_clusters` produced 12 clusters / 110 faces while FC
v2's reference is 8 / 72, and Albumify's post-clustering `identity_refinement`
(which FC v2 does not run) then reported 24 / 204. `identity_refinement` only
ATTACHES noise faces to existing clusters, so it cannot itself multiply cluster
count — meaning the over-split originates in the shared chain under the stale
cache, AND the final "identity" count is redefined by Albumify-only downstream
steps. Confounds to isolate: (a) stale pose cache, (b) any residual gate/config
delta, (c) image discovery (HEIC), (d) downstream identity_refinement /
cluster_by_identity redefining the count.

**Suspicion / Fix**:
After SIGHTING-099 is fixed (fresh pose), re-run BOTH apps and compare the
SHARED chain output (`assign_people_clusters`) only — that is the real
equivalence target, not the post-refinement Person rows. Decide whether
Albumify's reported identities should come from the shared chain or from
identity_refinement. Tracked under spec-079.

**Resolution (2026-06-20)** — ROOT CAUSE FOUND + shared chain now 8==8:
`_diff_core_and_config.py` proved it was NOT pose, config, or the face set. With
the **stale embedding cache** present, both apps gave 12; after clearing the 431
stale `face_embedding` rows (model_version=None) BOTH apps' shared chain gives
**identical 8 / 110 core / same core set / same per-step config**. Cause: cached
embeddings (computed Feb-Apr) differed from live computation → different kNN graph
→ over-split. Production asymmetry: FC v2 (`run_pipeline`) ran cacheless (fresh →
8); Albumify (`PipelineService`) ran cached (stale → 12). Fixed permanently by
versioning the embedding cache (`EMBEDDING_OUTPUT_VERSION`, SIGHTING-099 mechanism).
RESIDUAL: Albumify's full pipeline still reports 6 identities / 318 faces because
`identity_refinement` (an Albumify-only post-step FC v2 never runs) over-attaches —
it produces a 238-face mega-cluster across ~80 images ([238,48,20,7,3,2]). The
shared CLUSTERING is equivalent; identity_refinement is the only remaining
(mis-tuned) difference. Standalone repro:
`tests/pipeline/test_identity_refinement_overattach_budapest.py`.
A runtime probe RULED OUT an embedding-keying bug: all 318 embedding lookups
resolve correctly (the `original_path` attr exists on people_clusters faces;
fixing it changes nothing). The cause is the attachment LOGIC: with correct
embeddings it still attaches ~246 faces (> the 38 noise → it pulls in
quality_gate-rejected faces) under loose thresholds (centroid 0.38 / reject 0.45),
collapsing crowd/group-shot faces into one centroid. Tuning/logic task, not
architecture.

**TRUE ROOT CAUSE + FIX (2026-06-21)** — it was NOT thresholds, pose, or the
cache. It was the spec-079 unification (replacing the monolithic `cluster_people`
step with the 8-step chain ending in `assign_people_clusters`) leaving two
classes of breakage in the Albumify-only post-clustering steps:

1. **ORDERING**: `identity_refinement`, `cluster_by_identity`,
   `select_best_per_person` all declared `depends_on=["cluster_people"]`. With
   that step gone, the executor (orders by dependencies, not list order) had no
   constraint to run them after clustering, so `identity_refinement` ran at
   execution position 8 — BEFORE `assign_people_clusters` (position 25) — on a
   raw pre-assignment cluster structure, producing the 238 mega-cluster. Fix:
   add `assign_people_clusters` to each `depends_on` (keep `cluster_people` for
   legacy pipelines; the builder ignores a dependency not present in a run).
2. **FACE-TYPE**: those steps + `people_service.create_from_clusters` were
   written for the legacy face type — `face.original_path`, a `BoundingBox`
   object bbox, and a mutable `face.cluster_id`. The unified chain produces
   `FaceRecord` (`image_path`, tuple `(x1,y1,x2,y2)` bbox, frozen/extra-forbid).
   Fix: type-tolerant path access (`original_path or image_path`), a
   `_bbox_to_xywh` normalizer (handles tuple/dict/object), and a guarded
   `cluster_id` set.

RESULT (Budapest+profile_5, end-to-end): Albumify now produces **7 identities /
75 faces `[26,22,13,7,3,2,2]`** vs FC v2's `[26,20,12,7,3,2,2]` — anchor PASS.
The 3-face delta is the legitimate leftover-rescue identity_refinement is meant
to do. A permanent attach diagnostic (`context.refinement_attach_diagnostics`)
was added to the step. Regression test:
`tests/pipeline/test_identity_refinement_overattach_budapest.py`.

---

### SIGHTING-101: e2e_budapest Scenario A selectors are stale (app healthy, gate blocked)
**Status**: FIXED 2026-10-18 via SIGHTING-136 (combobox selector + wait for the loaded profile; A green)
**Severity**: Medium
**Reported**: 2026-06-20
**Persona**: QA / Test Engineer

**Problem Description**:
`tests/face_clustering/e2e_budapest/test_scenario_a_fresh_run.py` times out on
`page.get_by_role("button", name="Profiles").click()` (30 s) even though the app
renders correctly — the failure screenshot
(`_failure_artifacts/1781979399.png`) shows the Run tab active, the "Profiles"
expander visible, and Source/Album already filled. The selector no longer matches
the `st.expander` header (Streamlit renders it as `<details><summary>`, not a
`button` role in the current version). The test also still expects a button named
**"Run pipeline"**, but the Run tab's button is now labelled **"Run"**
(`run_tab.py:125`). Both are stale-UI drift, NOT a pipeline/runner regression.

**Impact**: the binding V2 baseline gate cannot currently run Scenario A, so it
can't certify the spec-079 FC v2 runner refactor end-to-end via the UI. The
backend path IS verified headlessly: `run_v2_pipeline` reproduces the reference
shape exactly (Budapest+profile_5 -> 8 clusters [26,20,12,7,3,2,2]).

**Suspicion / Fix**:
Refresh Scenario A selectors to the current UI. PARTIALLY DONE 2026-06-20:
expander now opened via `get_by_text("Profiles", exact=True)` and the button
renamed "Run pipeline" -> "Run" (both verified via failure screenshots:
`1781979399.png` = pre-fix, `1781979600.png` = expander now open). STILL BROKEN:
the `st.selectbox("Load profile")` option pick — `get_by_role("option",
name="profile_4")` does not select (selectbox stays "(none)", "Load" stays
disabled), another Streamlit-version DOM drift. Needs a robust selectbox-option
interaction. Audit the other scenarios (B-K) for the same drift — this is harness
rot from the spec-080 nav rework + a Streamlit upgrade, not a product regression.

**Steps to Reproduce**:
1. `.venv/Scripts/python -m pytest -m budapest tests/face_clustering/e2e_budapest/test_scenario_a_fresh_run.py`
2. Times out clicking "Profiles" though the app is healthy.

---

### SIGHTING-102: Albumify pushes `min_face_size` to `insightface_score_pose`, which forbids it
**Status**: FIXED (2026-06-22)
**Severity**: High (Albumify pipeline cannot start)
**Reported**: 2026-06-22
**Persona**: Senior SW Engineer

**Problem Description**:
Running any Albumify pipeline crashes at spec validation:
```
PipelineSpecError: Pipeline spec invalid:
 - invalid config for 'insightface_score_pose': 1 validation error for
   InsightFaceScorePoseConfig
   min_face_size  Extra inputs are not permitted [type=extra_forbidden, input_value=50]
```
`app/streamlit/components/pipeline_runner.py` fans `min_face_size` out to four
InsightFace steps, including `insightface_score_pose`. But the pose scorer works
from the 5-point landmarks detection already produced — it has no crop and no
size gate, so `InsightFaceScorePoseConfig` (spec-040, `extra="forbid"`) defines
only `device` and rejects the extra key. `step_configs` hands each step ONLY its
own sub-dict, validated against its own typed model (`spec.py:80`), so the stray
key lands directly in the pose config and fails.

**Root cause**: spec-079 unification regression. When Albumify moved onto the
shared `execute_spec` primitive, the typed configs (spec-040) became strict, but
`pipeline_runner.py` still fanned `min_face_size` to the pose step the way the
old loose pipeline tolerated. `configs/pipeline.yaml`'s `insightface_score_pose`
block was already correct (`device:` only).

**Symptoms**:
- "Run Pipeline" in Albumify immediately fails; pipeline never starts.
- Only the pose step is named in the error (detect/expression/eyes legitimately
  accept `min_face_size`).

**Suspicion / Fix**:
FIXED — removed the `"insightface_score_pose": {"min_face_size": ...}` entry from
the config dict in `pipeline_runner.py`. Face size is still filtered upstream at
`insightface_detect_faces.min_face_size` (skip at detection) and
`filter_faces.min_bbox_ratio` (the actual rejector), so the pose step loses
nothing. Prevention: when a step's typed config goes `extra="forbid"`, audit
every frontend that builds its `step_configs` for stray keys the loose pipeline
used to swallow.

**Steps to Reproduce**:
1. Start Albumify (`.venv/Scripts/streamlit run app/streamlit/main.py`) + API.
2. Configure + click "Run Pipeline" → `PipelineSpecError` on `insightface_score_pose`.

---

### SIGHTING-098: `steps/configs/__init__.py` violates the empty-`__init__` convention
**Status**: OPEN
**Severity**: Low
**Reported**: 2026-06-19
**Persona**: Senior SW Engineer

**Problem Description**:
CLAUDE.md mandates "`__init__.py` kept empty except `face_cluster/__init__.py`".
`sim_bench/pipeline/steps/configs/__init__.py` instead holds ~3.7 KB of real
content: 16 re-export imports, the `STEP_CONFIG_MODELS` registry dict, and an
`__all__`. The registry is genuine logic (step_name -> config model), not a
convenience re-export, so it should live in a named module.

**Symptoms**:
- `__init__.py` is the canonical home for a lookup table that other code
  (`tests/architecture/test_typed_step_configs.py`, introspection tooling)
  imports — exactly what the convention exists to prevent.

**Suspicion / Fix**:
Isolated refactor (no behavior change): move `STEP_CONFIG_MODELS` + its imports
to `sim_bench/pipeline/steps/configs/registry.py`; leave `__init__.py` empty;
repoint callers to `...configs.registry`. Tracked as spec-079 **Refactor R**.

**Steps to Reproduce**:
1. Open `sim_bench/pipeline/steps/configs/__init__.py` — non-empty (~3.7 KB).

---

### SIGHTING-097: stale test imports removed `filter_quality_gate` module
**Status**: OPEN
**Severity**: Low
**Reported**: 2026-06-07
**Persona**: Senior SW Engineer

**Problem Description**:
`tests/pipeline/test_face_embedding_validation.py` fails at collection with
`ModuleNotFoundError: No module named 'sim_bench.pipeline.steps.filter_quality_gate'`.
spec-053 consolidated `filter_quality_gate` + `quality_gate_faces` into a single
`quality_gate` step; this test was never updated. Pre-existing (the import dates to
commit 01d292c), independent of spec-079.

**Symptoms**:
- `pytest tests/pipeline/` aborts collection on this one module.

**Suspicion**:
Stale import. Fix: update the test to `quality_gate` (`QualityGateStep`) or retire it
if its scenario is now covered by the consolidated step's tests.

**Steps to Reproduce**:
1. `.venv/Scripts/python -m pytest tests/pipeline/test_face_embedding_validation.py`

---

### SIGHTING-096: Albumify and FC v2 produce different clusters from an identical profile
**Status**: OPEN
**Severity**: High
**Reported**: 2026-06-06
**Persona**: Senior SW Engineer

**Problem Description**:
Running the SAME profile (`profile_5.json`) on the SAME source (`D:\Budapest2025_Google`)
through each app's backend gives different identity clusterings:
- **FC v2** (`scripts/run_profile.py`, via `run_v2_pipeline` → 8 unified clustering
  steps): **8 clusters**, sizes `[26,20,12,7,3,2,2]`, 72 faces assigned. Exactly
  reproduces reference run `a588521b993540e78f40935ecdb21b58`.
- **Albumify** (`scripts/capture_albumify_baseline.py`, via API services →
  `cluster_people` step → `face_cluster_bridge.build_fc_config`): **20 identities**,
  sizes `[29,13,11,7,6,4,3,3,2×12]`, 100 faces assigned.

**Symptoms**:
- `scripts/diff_fcconfig.py` (profile_5) shows the two FCConfigs differ in exactly
  **3 fields**, all quality gates: `blur_min` 150→0.0, `min_face_area` 50→None,
  `cluster_diameter_cap_enabled` True→False.
- Neutralizing those 3 gates (`profile_5_nogates.json`) moves FC v2 only **8→10**
  clusters, NOT to 20. Under nogates the two FCConfigs are behaviorally identical,
  yet FC v2 = 10 and Albumify = 20. So the gap is TWO layers, not one.

**Suspicion / Root cause (confirmed) — two independent layers**:
- **Layer A — config mapping (8→10).** Albumify is untyped dicts all the way down.
  The profile→step overlay copies a knob only if its name exists on
  `ClusterPeopleConfig` → drops 15 FCParams knobs; then the hand-rolled, DEPRECATED
  `face_cluster_bridge.build_fc_config` doesn't forward `min_face_area` /
  `cluster_diameter_cap_enabled` and PINS `blur_min=0.0` (Albumify's InsightFace
  chain has no blur-scoring step, so `FaceRecord.blur_score` is always 0 — honoring
  150 would reject every face). The blur one is a PIPELINE gap, not a config fix.
- **Layer B — producer chain (10→20), DOMINANT.** Stage 0b (`scripts/localize_gap.py`)
  ran BOTH clustering recipes on identical face_records: bridge and the 8 unified steps
  agree sub-stage for sub-stage (FC v2 faces → 10/86 both; Albumify faces → 20/100 both).
  So the clustering CODE is equivalent — NOT the divergence. The gap is the **face set**:
  FC v2's producer chain yields core set 133, Albumify's yields 186 (from 340 vs 337 raw
  faces). Albumify runs `filter_faces` + `filter_quality` + scene steps FC v2 doesn't, so
  a different face population (and likely different alignment/embeddings) reaches the
  identical clusterer. FIX = unify the producer chain, NOT route clustering onto unified
  steps (that changes nothing). Deleting the bridge stays worthwhile as cleanup only.

**Steps to Reproduce**:
1. `.venv/Scripts/python scripts/run_profile.py --profile ~/.sim_bench/profiles_v2/profile_5.json --src "D:\Budapest2025_Google" --album B` → 8 clusters
2. `.venv/Scripts/python scripts/capture_albumify_baseline.py` → 20 identities
3. `.venv/Scripts/python scripts/diff_fcconfig.py` → 3 differing gate fields

**Resolution**:
(open — tracked by spec-079 unified-config plan; see specs/079-albumify-shared-core/CONFIG_DIVERGENCE.html)

---

### SIGHTING-095: run_db exporter golden hash diverged for `run_metadata`
**Status**: RESOLVED 2026-09-11 — stale golden, re-baselined (not a data regression).
**Resolution**: Only the `run_metadata` fingerprint diverged; all 12 data artifacts
(faces/clusters/embeddings/assignments/decisions/scenes) were byte-identical. Verified the
divergence is confined to the metadata *envelope*: `run_metadata` stores `schema_version` +
`config_json`, and `PipelineConfig` gained fields after the golden was written 2026-05-29 (commit
7c48c2e "fc-app-v2 area-% gate"), growing the serialized config. Reverting only `schema_version`
did NOT reproduce the golden, confirming `config_json` growth. No clustering behavior changed.
Re-baselined per the test's documented procedure (delete `_golden_hashes.txt`, re-run once).
**Severity**: Low
**Reported**: 2026-06-06
**Persona**: Senior SW Engineer

**Problem Description**:
`tests/run_db/test_split_equivalence.py::test_exporter_output_matches_golden_hashes`
fails on `db:run_metadata` (live `6aa8e84c…` != golden `2505867e…`). All other
exported tables match. The divergence is **deterministic** (same live hash every
run), and reproduces with `sim_bench/run_db/store.py` reverted — so it predates
spec-083 and is not caused by it.

**Symptoms**:
- 1 failed / 6 passed in `tests/run_db/`.
- Only `db:run_metadata` differs; `db:images`, crops, etc. all match.

**Suspicion**:
A field in the exported `run_metadata` changed since the golden was snapshotted
(schema_version bump or a new/renamed column), so the golden needs regenerating —
or the exporter stamps a non-fixed value. Confirm which field differs, then
either fix the exporter to be deterministic or `_write_golden` a fresh snapshot.

**Steps to Reproduce**:
1. `.venv/Scripts/python -m pytest tests/run_db/test_split_equivalence.py::test_exporter_output_matches_golden_hashes`

---

<!-- Format:
### SIGHTING-XXX: Brief title
**Status**: OPEN / IN PROGRESS / RESOLVED
**Severity**: Critical / High / Medium / Low
**Reported**: YYYY-MM-DD
**Persona**: Who should fix this (e.g., Senior SW Engineer, ML Engineer)

**Problem Description**:
What is the issue?

**Symptoms**:
- Observable behavior

**Suspicion**:
Possible root cause

**Steps to Reproduce**:
1. Step 1
2. Step 2

**Resolution**:
(filled when resolved)

**Findings**:
(what was learned - also add to LEARNINGS.md)
-->

### SIGHTING-094: Albumify `cluster_people` config surface omits FC v2 exemplar/attach/split knobs → over-fragments (20 identities vs FC v2 15 on Budapest)
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-06-05
**Persona**: ML Engineer
**Related**: spec-079 Stage 0 (equivalence anchor), `specs/079-albumify-shared-core/CLUSTERING_EXPLAINED.html`

**Problem Description**:
Running Albumify's pipeline on `D:\Budapest2025_Google` with profile_4's
clustering knobs overlaid onto `cluster_people` yields **20 identities / 100
assigned faces**, vs the FC v2 reference run's **15 / 107**. Same algorithm
(`face_cluster_knn`), same `distance_threshold`, but Albumify leaves ~12 size-2
clusters that FC v2 merged into its large clusters (top sizes 29,13,11 vs
35,24,14).

**Symptoms**:
- Identity count 20 (band is 12–18); over-fragmented tail of size-2 clusters.
- `scripts/capture_albumify_baseline.py` reports `ANCHOR: MISS`.

**Suspicion**:
`ClusterPeopleConfig` (sim_bench/pipeline/steps/configs/cluster_people.py)
exposes a SUBSET of `FCParams`. The 15 skipped knobs include the exemplar
selectors `N_exemplars_max`, `exemplars_d10_threshold`,
`exemplar_suppression_radius` (and `d10_k`, attach/split knobs). Merging is
exemplar-driven; with exemplars chosen by defaults, the adaptive merge under-
merges → more clusters. Merge *thresholds* were applied; exemplar *inputs* were
not. Keeping `identity_refinement` may also contribute.

**Steps to Reproduce**:
1. `.venv/Scripts/python scripts/capture_albumify_baseline.py`
2. Observe IDENTITIES=20 vs FC v2=15; 15 knobs skipped (printed).

**Resolution**:
(open) Likely fix: widen `ClusterPeopleConfig` to surface the exemplar (and
optionally attach/split) knobs so profile_4 fully binds; then re-baseline.
Tracked as a follow-up to spec-079's repository work, not a blocker for it.

**Findings**:
- 2026-06-06 A/B (scripts/experiment_clustering_ab.py): within one run,
  `people_clusters` (pre-refinement) = 20 clusters and `refined_people_clusters`
  (post `identity_refinement`) = 20 clusters with IDENTICAL sizes. So
  **identity_refinement is ruled OUT** as the cause; the count is set entirely by
  `cluster_people`. This isolates the gap to the clustering config surface
  (exemplar/merge knobs), strengthening the original suspicion. Albumify
  under-merges: FC v2's top clusters (35/24/14) are merges of Albumify's pieces
  (29/13/11 + several size-2). Next: expose exemplar knobs, re-run, confirm.

### SIGHTING-093: v2 pipeline does not persist excluded-face dispositions (filter_decisions empty; unassigned faces unstored; pose toggle unreachable)
**Status**: OPEN
**Severity**: High
**Reported**: 2026-06-05
**Persona**: Senior SW Engineer / ML Engineer

**Problem Description**:
A fresh v2 run records the disposition of only 107 of 340 faces. The pipeline
computes why each face was excluded but never persists it, so the
Excluded-Faces / Quality features have no data source. Full trace in
`specs/069-excluded-faces-tab/INVESTIGATION.md`.

**Symptoms** (run `v2_budapest_20260605`, profile_4):
- `filter_decisions` table = 0 rows on a fresh v2 run (Quality tab always empty).
- `cluster_assignments` = 107 rows only; the 233 unassigned faces have no row.
- All 340 faces have blur/area/det_score; pose is None for all (not computed).

**Suspicion / root causes**:
- **G1**: `QualityGateStep.process` drops `result.verdicts` — only writes
  core/holdout indices. The Albumify export path persists verdicts
  (`face_cluster_export.py:146`); the v2 path does not.
- **G2**: noise / unattached faces get no `cluster_assignments` row.
- **G3 (pose)**: `use_pose_estimation` is read by `quality_gate.py:82` and
  SixDRepNet is installed, but `FCParams` exposes only `require_pose`, so no
  profile/CLI flag can enable pose computation (defaults False).

**Proposed Resolution (predecessor to spec-069 gate-breakdown)**:
- G1: persist `verdicts` -> `filter_decisions` in the v2 quality_gate path. (open)
- G2: write noise assignments (or have readers derive `all_faces − assigned`). (open)
- **G3 (pose): RESOLVED 2026-06-05.** NOT via `use_pose_estimation` (that's the
  abandoned SixDRepNet path — LEARNINGS.md:207). The correct source is
  InsightFace buffalo_l `face.pose` ([pitch,yaw,roll]), computed at detection.
  The detector wrapper (`InsightFaceDetection`) dropped it. Fix (4 edits):
  `types.py` add `pose` field; `face_analyzer._create_face_detection` capture +
  remap to (yaw,pitch,roll); `insightface_detect_faces._serialize_face` carry
  it through cache; `_build_face_records` set `FaceRecord.pose` (faces_writer
  already persists yaw/pitch/roll). Verified: `v2_budapest_20260605b`
  with_pose=340/340, yaw range [-88,85] median ~0. spec-070 (overlays)
  unblocked.

**Follow-up observed (NEW, separate from pose)**: clearing the detection cache
+ re-running produced 10 clusters / 86 assigned vs the prior run's 15 / 107.
Embeddings are structurally identical (340x512, 3 zero rows) in both, so it's
not missing embeddings — re-detection yields slightly different crops ->
different embedding values -> clustering shifts. Reproducibility concern worth
its own look; tracked here, NOT caused by the pose change (pose is inert with
require_pose=False).

**Findings**: (see INVESTIGATION.md)

### SIGHTING-092: Budapest e2e Scenario F (Quality) has no quality data in the reference run
**Status**: FIXED 2026-10-18 via SIGHTING-136 (option a: F reads the new fresh reference run, which has filter_decisions)
**Severity**: Medium
**Reported**: 2026-06-05
**Persona**: Senior SW Engineer

**Problem Description**:
Scenario F (`test_scenario_f_quality.py`) asserts the Quality tab shows
220–240 rejected faces over the reference run `6437d335…`. But that run is a
legacy `fc_app` producer run that predates per-gate `filter_decisions`
(a v2 / spec-032 feature). `QualityService.summary()` therefore returns
`n_items=0, n_decisions=0, n_rejected=0`, and the tab correctly renders the
empty state. F's premise is unmeetable against this run — it is NOT a tab bug.

**Symptoms**:
- spec-068 telemetry: `tab.done name=quality n_items=0 n_decisions=0 n_rejected=0`.
- Quality tab shows "No filter_decisions recorded for this run."
- F times out waiting for the per-gate Plotly chart / rejected-count metric.

**Suspicion**:
Reference run lacks `filter_decisions` rows. Either the run was produced
before the gate-logging feature, or the v2 `QualityService` cannot read the
legacy run's gate data. (Telemetry + the AppTest empty-state info point at
"data absent", not a read bug — confirm before fixing.)

**Steps to Reproduce**:
1. `.venv/Scripts/python -m pytest -m budapest -k quality tests/face_clustering/e2e_budapest/`
2. Observe timeout; check the newest `logs/*/fc_app_v2.log` for the
   `tab.done name=quality n_items=0` line.

**Proposed Resolution (needs decision)**:
- (a) Add a v2-produced reference run that has `filter_decisions`, point F at
  it (and add its expected reject band to conftest); OR
- (b) Redefine F to assert the empty-state contract (info banner present, 0
  rejected) — weaker, but valid for a no-quality-data run.
Do NOT fudge the 220–240 band. Tracked as spec-067 T12.

**Findings**:
(open)

### SIGHTING-091: Budapest e2e Scenarios B-F can't click a row in History's `st.dataframe`
**Status**: OPEN (proposed resolution: spec-067 → `specs/067-history-tab-dom-native-row-pick/`)
**Full analysis**: `specs/067-history-tab-dom-native-row-pick/ANALYSIS.html` — modules, class diagram, LOC, testability map, resolution options A/B/C with recommendation.
**Severity**: Medium (blocks 4 of 6 e2e scenarios; not a product bug)
**Reported**: 2026-05-30
**Persona**: Senior SW Engineer

**Problem Description**:
Scenarios B/C/D/E/F all do:
```python
short = REFERENCE_RUN_ID[:8]
page.get_by_role("gridcell", name=short).first.click(timeout=15_000)
```
This times out. The History tab table is rendered as `st.dataframe(on_select="rerun", selection_mode="single-row")` — Streamlit's modern dataframe widget is glide-data-grid based (canvas), and does NOT expose cells as standard ARIA `gridcell` role with the cell text as the accessible name. The cell content IS visually rendered (verified in `_failure_artifacts/*.png` screenshots) but is invisible to Playwright role-based selectors.

**Symptoms**:
- `playwright._impl._errors.TimeoutError: Locator.click: Timeout 15000ms exceeded. Call log: - waiting for get_by_role("gridcell", name="6437d335").first`
- Screenshot shows the dataframe rendered correctly with the row visible.

**Suspicion**: Streamlit dataframe row selection requires either (a) clicking the checkbox column's accessible label (e.g. "Select row N"), (b) targeting the row's bounding box by coordinate, or (c) using a Streamlit-specific Playwright fixture. Need empirical investigation against the running app.

**Reproduction**:
1. `.venv/Scripts/python -m pytest -m budapest tests/face_clustering/e2e_budapest/test_scenario_b_load_reference.py -v --tb=line`
2. Times out at the gridcell click; screenshot in `_failure_artifacts/`.

**Not a product bug**: the v2 app's History tab works correctly in a real browser. This is an e2e-test design gap.

**Possible resolutions** (in order of preference):
1. Replace `st.dataframe` row-select with `st.radio`/buttons per row in the History tab (also resolves the broader a11y issue) — small UI change, makes the tab e2e-testable by construction. Probably worth a 1-day spec.
2. Find a Playwright selector pattern that works with glide-data-grid's row-select checkbox column.
3. Use `at.dataframe(0).select_row(n)` via Streamlit's `AppTest` API instead of Playwright for the row-pick step — but loses browser-level coverage.

---

### SIGHTING-090: `test_executor_step_io_logging` fails only in full-suite run (test pollution)
**Status**: RESOLVED 2026-12-20 — root cause: Alembic `fileConfig` in two tests disabled every existing logger; both opt out now, guard test added
**Severity**: Low
**Reported**: 2026-05-30
**Persona**: Senior SW Engineer

**Problem Description**:
`tests/pipeline/test_executor_step_io_logging.py::test_executor_logs_in_out_for_each_successful_step` and `::test_executor_logs_validation_failure_with_input_shape` fail in the full pytest run but pass when run in isolation OR when running just `tests/pipeline/` (after ignoring the known-broken-collection files).

**Symptoms**:
- Isolation: 8/8 pass.
- `pytest tests/pipeline/ --ignore=tests/pipeline/test_face_embedding_validation.py --ignore=tests/pipeline/test_face_pipeline_e2e.py`: 119 passed (these 2 included).
- Full suite (alphabetical order, with documented ignores): both fail.

**Suspicion**:
Logging state pollution from an upstream test. Both failing tests use `caplog.at_level(logging.INFO, logger="sim_bench.pipeline.executor")`. If an earlier test sets `propagate=False` on `sim_bench.pipeline.executor` or removes its handler, `caplog` won't see the records. The full suite first runs `tests/architecture/`, `tests/clustering/`, `tests/face_clustering/`, `tests/manual/`, `tests/quality_assessment/` before reaching `tests/pipeline/` — one of those modules is likely the culprit. Could also be SQLAlchemy's logger taking over the root.

**Steps to Reproduce**:
1. `.venv/Scripts/python -m pytest tests/ -q --tb=no --ignore=tests/test_full_e2e_flow.py --ignore=tests/test_quality_assessment.py --ignore=tests/test_clip_aesthetic.py --ignore=tests/quality_assessment/test_learned_clip.py --ignore=tests/test_quality_benchmark.py --ignore=tests/pipeline/test_face_pipeline_e2e.py --ignore=tests/pipeline/test_face_embedding_validation.py`
2. Both tests listed in the FAILED section.
3. Re-run just `tests/pipeline/test_executor_step_io_logging.py` → 8/8 pass.

**Suggested investigation**:
- Add `caplog.set_level(logging.NOTSET)` + reset propagate in a conftest autouse fixture under `tests/pipeline/`, see if it isolates.
- Or bisect upstream: `pytest tests/face_clustering/ tests/pipeline/test_executor_step_io_logging.py -p no:randomly` → fails? Then narrow to a specific file.

**Resolution**: 2026-12-20 (spec-120 W6a fix round, coordinator asked to apply the proposed fix):
`cfg.attributes["configure_logger"] = False` in `tests/architecture/test_orm_models_in_sync_with_alembic.py` and in
`tests/face_clustering/repositories/test_alembic_baseline.py` (`command.stamp`, the same flaw). Prevention:
`tests/architecture/test_alembic_keeps_loggers.py` (every `alembic.command` caller must opt out; the check test leaves
`sim_bench.*` loggers enabled). Verified: the suspect + both log tests 3/3, and the full suite (see spec-120
updates.md 2026-12-20 fix round). Learning in `docs/project/LEARNINGS.md`.

**Findings**: 2026-12-20 (spec-120 W6a full-suite run): root cause found. `tests/architecture/test_orm_models_in_sync_with_alembic.py`
calls `alembic.command.check(cfg)` without `cfg.attributes["configure_logger"] = False`, so `alembic/env.py` runs
`logging.config.fileConfig(alembic.ini)`, whose default `disable_existing_loggers=True` sets `disabled = True` on every
logger already created (all of them: pytest imports every test module at collection). Any later `caplog` test on such
a logger sees nothing. Today it fails `tests/public_api/test_limits.py::ut_SpendCap::test_spend_cap_and_alert` and
`tests/serving/test_queue_watcher.py::ut_QueueKick::test_a_modal_failure_never_reaches_the_caller` in the full suite
(2 failed, 2066 passed). Reproduce: `pytest tests/architecture/test_orm_models_in_sync_with_alembic.py
"tests/public_api/test_limits.py::ut_SpendCap::test_spend_cap_and_alert"` -> fails; same result on `4d01093`
(before W6a), so not caused by W6a. **Proposed fix (one line, checked then reverted):** add
`cfg.attributes["configure_logger"] = False` after `cfg.set_main_option(...)` in that test (as `ensure_schema` already
does): the trio then passes 3/3. Prevention: an autouse fixture that fails a test leaving any `sim_bench.*` logger
`disabled`.

---

### SIGHTING-089: History tab run-detail panel is blank for every v2 run
**Status**: RESOLVED 2026-05-30 — read summary from `run_metadata` table via RunStore; legacy JSON parser kept as fallback for older runs. Regression test: `test_summary_from_run_metadata_populates_fields_for_v5_run`. Verified against the user's real Budapest run: `n_faces=340, n_core=186, n_clusters_base=15`.
**Severity**: Medium (UX degradation — not a crash; user sees blanks where the legacy panel showed numbers)
**Reported**: 2026-05-30 by Claude (spec-061 audit Phase 1, finding F06)

**What the user sees**

Open the v2 app → **History** tab → click any row produced by `fc_app_v2` (every recent run). The detail panel below shows the run's basic info (album, status, dates) but every numeric / timing field is **empty or zero**:

  - Face count: blank
  - Core face count: blank
  - Clusters (base): blank
  - Clusters (merged): blank
  - Noise count: blank
  - Stage durations: empty (no per-step timings)
  - Merges applied: blank
  - Merge threshold: blank

Click the same panel on an **older v4 run** (or any run from the legacy app): all fields populated.

**Where the bug is — concrete**

The History tab reads run summary stats out of `<run_dir>/pipeline_run.json`. Specifically:

```python
# face_cluster/views/history.py:524-559 — _summary_from_pipeline_run
summary_block = prun.get("summary")              # ← v5 doesn't write "summary"
stages_block = prun.get("stages")                # ← v5 doesn't write "stages"
merge_meta = prun.get("merge_metadata")          # ← v5 doesn't write "merge_metadata"
merge_log = prun.get("merge_log")                # ← v5 doesn't write "merge_log"

return RunSummary(
    n_faces=summary_block.get("n_faces"),        # → None
    n_core=summary_block.get("n_core"),          # → None
    n_clusters_base=...                          # → None (all of them)
    ...
)
```

The v5 writer at `sim_bench/run_db/artifact_writers/pipeline_run_writer.py:25-38` writes only 9 keys to `pipeline_run.json`: `run_id`, `source_album`, `producer`, `parent_run_id`, `started_at`, `finished_at`, `status`, `schema_version`, `db_path`. None of the four keys the History reader expects exist in v5 output.

No crash because `.get()` returns `None`. The reader silently produces a `RunSummary` with every numeric field `None` / empty dict. The UI then renders blanks.

**Where the data actually lives**

All of it is in the per-run DB's `run_metadata` table — written by the v5 exporter, readable via `RunStore.metadata()`. That returns a `RunMetadata` dataclass with: `n_images`, `n_faces`, `n_core`, `n_clusters_base`, `n_clusters_final`, `n_merges`, `n_iterations`, `config`, `merge_thresholds`, `merge_iter_summary`, `started_at`, `finished_at`. **Every field the History panel needs is already there — the reader is just looking in the wrong file.**

Stage durations are the one gap — v5 doesn't record per-stage timings anywhere (the legacy `pipeline_run.json["stages"]` block was per-step start/end). That part stays blank until a separate writer change adds them; everything else can be populated from `run_metadata`.

**The fix (planned)**

In `face_cluster/views/history.py`, replace the call site:

```python
# Today (broken for v5):
prun = json.loads((out_dir / "pipeline_run.json").read_text())
summary = _summary_from_pipeline_run(prun)

# After fix:
from sim_bench.run_db.store import RunStore
try:
    meta = RunStore(out_dir).metadata()
    summary = _summary_from_run_metadata(meta)
except Exception:
    summary = _summary_from_pipeline_run(prun)   # legacy fallback for old runs
```

Add a new ~15-line helper:

```python
def _summary_from_run_metadata(meta: RunMetadata) -> RunSummary:
    """v5: read summary stats from the run_metadata DB table.
    Stage durations are still blank — v5 doesn't record them."""
    return RunSummary(
        n_faces=meta.n_faces,
        n_core=meta.n_core,
        n_clusters_base=meta.n_clusters_base,
        n_clusters_merged=meta.n_clusters_final,
        n_noise=None,                            # v5 doesn't expose this directly
        stage_durations={},                      # not recorded in v5
        merge_count=meta.n_merges,
        merge_candidate_threshold=(meta.merge_thresholds or {}).get("merge_candidate_threshold"),
    )
```

Try-RunStore-first means: v5 runs get full data from the DB; older v4-and-earlier runs fall through to the existing JSON parser. No writer change; no breaking change to legacy runs.

**Estimated effort**: 1 hour. Touches 1 production file (history.py) + 1 unit test (existing `test_history_service_*` suite gets one new case asserting v5 runs populate the fields).

**Why no unit test caught this**

The History service's synthetic tests build a fixture run by writing a fake `pipeline_run.json` with all four legacy keys present (so `_summary_from_pipeline_run` finds what it wants). That's the wrong fixture shape for v2 — real v2 runs never produce those keys. The fix here also wants a regression test that builds a fixture with **only** v5 keys + a populated `run_metadata` table; the existing fixture's JSON-shape needs to follow what the v5 writer actually emits.

**Findings (cross-ref)**

- Surfaced by spec-061 read-path audit, finding F06.
- Pattern matches SIGHTING-078 / -079 / -080: a v2 code path written against pre-spec-040 layout assumptions.

---

### SIGHTING-088: 3 smoke scripts under tests/ break pytest collection
**Status**: OPEN
**Severity**: Low (infra; blocks "run full pytest" without `--ignore`)
**Reported**: 2026-05-29 by Claude during post-spec-057 test triage
**Persona**: Anyone touching the test infra

**Problem Description**:
- `tests/test_full_e2e_flow.py` — `sys.exit(1)` at module import when backend isn't on `localhost:8000`. Kills pytest collection for the whole directory.
- `tests/test_quality_assessment.py` — prints `✗` / `✓` at import; on a Hebrew Windows locale (cp1255) this raises `UnicodeEncodeError`.
- `tests/pipeline/test_face_pipeline_e2e.py` — imports OK as a script, collection-fails under pytest (cause not yet investigated).

**Suspicion**:
These were authored as runnable scripts and accidentally placed under `tests/`. CLAUDE.md already mandates ASCII-only CLI output and Windows test compatibility — both apply here.

**Resolution candidates**:
- Move to `scripts/` directory, OR
- Wrap import-time logic in `if __name__ == "__main__":`, OR
- Add to `pytest.ini` / `pyproject.toml` `[tool.pytest.ini_options].addopts = "--ignore=tests/test_full_e2e_flow.py ..."`.

---

### SIGHTING-087: AVA training tests write a CSV referencing image files they don't create
**Status**: OPEN
**Severity**: Low (test infrastructure; nothing in prod broken)
**Reported**: 2026-05-29 by Claude during post-spec-057 test triage
**Persona**: ML Engineer / whoever owns AVA training

**Problem Description**:
- `tests/test_ava_training.py::test_dataset` — `FileNotFoundError: 'C:\\...\\Temp\\.../images/1.jpg'`. The fixture writes `annotations.csv` listing image rows but never writes the JPEGs they point to.
- `tests/test_ava_training.py::test_full_training_loop` — `ValueError: num_samples should be a positive integer value, but got num_samples=0`. Cascade from the above — empty dataset ⇒ `RandomSampler` rejects.

**Resolution candidates**:
- Generate placeholder JPEGs in the fixture (`PIL.Image.new('RGB', (224, 224)).save(...)`), OR
- Mark with `@pytest.mark.requires_ava_data` and skip in CI.

---

### SIGHTING-086: photo_analysis prompts config grew 55 → 57; two test assertions out of date
**Status**: OPEN
**Severity**: Medium (false-fail; trivial fix once we confirm the 2 new prompts were intentional)
**Reported**: 2026-05-29 by Claude during post-spec-057 test triage
**Persona**: Whoever maintains the CLIP-tagging prompts config

**Problem Description**:
- `tests/test_photo_analysis.py::test_clip_tagger` — `assert summary['total_prompts'] == 55, got 57`.
- `tests/test_photo_analysis.py::test_config_file_exists` — same `assert total == 55, got 57`.

**Suspicion**:
The prompts YAML grew by 2 entries; assertions never updated.

**Resolution**:
Audit the 2 new prompts; if intentional, bump the assertions to 57.

---

### SIGHTING-085: HDBSCAN-PCA factory + defaults drift breaks tests/clustering/test_mutual_knn
**Status**: OPEN
**Severity**: Medium (test/code disagreement; one of them is wrong)
**Reported**: 2026-05-29 by Claude during post-spec-057 test triage
**Persona**: Clustering / ML Engineer

**Problem Description**:
- `test_basic_clustering` — `assert stats['params']['pca_components'] == 64` → fails with `20 == 64`. PCA-components default changed.
- `test_factory_loading` — `load_clustering_method({'algorithm': 'hdbscan_pca'})` raises `ValueError: Unknown clustering algorithm: hdbscan_pca`. Registered names: `dbscan, kmeans, hdbscan, hierarchical, hybrid_hdbscan_knn, hybrid_closest_face, mutual_knn, mutual_knn_two_stage, hybrid_hdbscan_knn_tcore2all, hybrid_hdbscan_knn_merge_twotier, hybrid_hdbscan_knn_attach_strong1`.

**Suspicion**:
The `hdbscan_pca` strategy was renamed or merged into one of the `hybrid_hdbscan_knn_*` variants; the test wasn't updated.

**Resolution candidates**:
- If the algorithm was intentionally removed: delete the two tests (or update them to the new name).
- If the algorithm should still exist: re-register it in `sim_bench/clustering/base.py::_REGISTRY` (or wherever the dispatch lives) and document the PCA-components default.

---

### SIGHTING-084: 4 test files import from sim_bench modules that don't exist
**Status**: OPEN
**Severity**: Medium (8 tests across 4 files; collection or runtime failures)
**Reported**: 2026-05-29 by Claude during post-spec-057 test triage
**Persona**: Whoever owns each module's deletion (need git blame)

**Problem Description**:
- `tests/test_selection_export.py` (4 tests) → `sim_bench.album.selection` missing.
- `tests/test_clip_aesthetic.py` (collection error) → `sim_bench.quality_assessment.clip_aesthetic` missing.
- `tests/quality_assessment/test_learned_clip.py` (collection error) → same `sim_bench.quality_assessment.clip_aesthetic` missing.
- `tests/test_quality_benchmark.py` (collection error) → `sim_bench.quality_assessment.benchmark` missing.
- `tests/pipeline/test_face_embedding_validation.py` (collection error) → `sim_bench.pipeline.steps.filter_quality_gate` missing.

**Resolution per file** (decision tree):
1. If feature still exists at a different path → update test imports.
2. If feature was deliberately retired → delete the test file (and confirm via git log that the deletion was intentional).
3. If feature is planned but not yet built → mark tests `@pytest.mark.skip(reason="<spec-XXX> pending")`.

---

### SIGHTING-083: person_penalty scoring strategy returns 0.22 where test expects 0.02 (11× off)
**Status**: OPEN
**Severity**: High (probably a real scoring-strategy regression; affects album selection quality if shipped)
**Reported**: 2026-05-29 by Claude during post-spec-057 test triage
**Persona**: ML / Album-selection owner

**Problem Description**:
`tests/pipeline/test_scoring_strategy.py::test_person_penalty_strategy`:
```
assert 0.22 == pytest.approx(0.02, rel=0.01)
Obtained: 0.22  Expected: 0.019999999999999997 ± 2.0e-04
```

**Suspicion**:
Person-penalty formula gained an extra factor of ~10, OR the test fixture changed (e.g., different cluster sizes) without the assertion being updated. Off by exactly one order of magnitude is suspicious — could be a missing division by 10, or units mixed (percent vs fraction).

**Resolution**:
Bisect `sim_bench/pipeline/scoring/` against the test's input fixture. One of `test_person_penalty_strategy`'s expected value, or the strategy implementation, is wrong.

---

### SIGHTING-082: `HybridHDBSCANKnn._validate_features` doesn't ndim-check before `np.linalg.norm`
**Status**: OPEN
**Severity**: High (silent bug — caller intended to get a useful error, gets a confusing numpy stack trace instead)
**Reported**: 2026-05-29 by Claude during post-spec-057 test triage
**Persona**: Clustering owner

**Problem Description**:
`tests/clustering/test_hybrid_hdbscan_knn.py::TestInputValidation::test_1d_array_raises`:
```
Expected: ValueError matching "2D"
Got:      numpy.exceptions.AxisError: axis 1 is out of bounds for array of dimension 1
```

In `sim_bench/clustering/hybrid_hdbscan_knn.py:_validate_features`, the function calls `np.linalg.norm(features, axis=1)` (line 355) before checking `features.ndim`. A 1-D array trips numpy before the function's own validation can raise.

**Resolution**:
Add as the very first check inside `_validate_features`:
```python
if features.ndim != 2:
    raise ValueError(f"features must be 2D (n_samples, n_features), got {features.ndim}D")
```

---

### SIGHTING-081: Face-recognition pipeline produces embeddings uncorrelated with ground truth
**Status**: OPEN
**Severity**: Critical (entire face-pipeline output appears unusable for similarity work — distance-matrix correlation with ground truth is 0.006 where ≥0.9 was expected)
**Reported**: 2026-05-29 by Claude during post-spec-057 test triage
**Persona**: ML Engineer / Face-pipeline owner

**Problem Description**:
Five tests across three files fail in the same direction — measured similarity / distance for known same-person face pairs is far below threshold:

| Test | Symptom |
|---|---|
| `tests/test_face_pipeline_full.py::TestPipelineVsGroundTruth::test_distance_matrix_correlation` | Pearson correlation pipeline-vs-ground-truth = **0.006** (threshold 0.9) |
| `tests/test_face_pipeline_full.py::TestFullPipeline::test_pipeline_embeddings_match_ground_truth` | 15 faces with same-face cosine sim ≈ 0 (some negative) |
| `tests/test_face_pipeline_full.py::TestFullPipeline::test_pipeline_preserves_identity_structure` | 55 same-person pairs measure cosine-distance > 1.0 (impossible for unit vectors) |
| `tests/test_ground_truth_fresh.py::TestGroundTruthFresh::test_same_person_distances` | 20 same-person pairs at distance ≥ 0.46 |
| `tests/pipeline/test_face_recognition_benchmark.py::TestSimilarityMetrics::test_intra_person_similarity` | Person 00000 mean similarity 0.407 (threshold 0.5) |

**Suspicion**:
A single root cause likely explains all 5. Candidates:
1. **Wrong model variant loaded.** The fresh insightface model load printed in the trace shows `buffalo_l/w600k_r50.onnx` for recognition. If the test fixtures were captured against a different model (e.g., `arcface_r100`), every assertion would fail.
2. **Embeddings written un-normalized.** Cosine-distance > 1.0 is mathematically impossible for unit vectors, so embeddings either aren't L2-normalized at write time or are being read with the wrong dtype/shape.
3. **Alignment / preprocessing drift.** A different crop size, BGR/RGB swap, or scale would produce embeddings in a different region of the 512-D sphere → ground-truth comparisons all miss.

**Why this matters**:
This is the substrate every downstream feature depends on. If face embeddings are broken at the pipeline level, clustering, similarity search, and selection-export results are all suspect — even if those features' own unit tests pass against synthetic data.

**Steps to reproduce**:
```
.venv/Scripts/python -m pytest tests/test_face_pipeline_full.py -v
```

**Resolution candidates**:
1. `git log` on `sim_bench/embedding/` and `sim_bench/pipeline/steps/face_*` since the last time these tests passed.
2. Compare the current insightface model version + alignment params against the ground-truth fixture's captured version.
3. Add an assertion that embedding L2-norm ≈ 1.0 right after extraction.

---

### SIGHTING-080: History tab "Load Run" rejects every v2 run as "missing required artifacts (faces.csv, ...)"
**Status**: RESOLVED 2026-05-29
**Severity**: High (every v2 run was un-loadable from History tab — blocked the whole History → Analysis flow)
**Reported**: 2026-05-29 by user — *"Run is incomplete (status: complete). Cannot load — required artifacts (faces.csv, clusters.csv, embeddings.npy) are missing or status is not 'complete'."*

**Problem Description**:
`face_cluster/views/history.py:_REQUIRED_ARTIFACTS` was a hardcoded legacy-CSV
list — `(faces.csv, clusters.csv, embeddings.npy)`. spec-040 Phase 4 (schema v5)
replaced the CSV trio with a single sqlite `face_clustering.db` at the run dir's
top level. v2 runs (producer = `fc_app_v2`) write the v5 layout exclusively.
The History tab's load-check used the legacy list, so every v2 run failed the
artifact check even though `load_pipeline_result` could open it via RunStore.

The user's error message contained the contradiction in plain sight: "status:
complete" + "Cannot load — required artifacts ... missing." Both were technically
correct — the run was complete, AND the v4 CSVs were missing — but the artifact
list being checked was wrong for the era.

**Symptoms**:
- Open v2 app → History tab → expand any v2 run → "Load Run" button disabled
  with the contradictory warning.
- The same run dir opens fine when handed to `ClusterAnalysisRepository` directly
  (the v5 DB exists; RunStore validates it).

**Suspicion**:
Hardcoded artifact list never got updated when spec-040 v5 schema landed.
Synthetic tests for HistoryService used CSV-style fixtures (matched
`_REQUIRED_ARTIFACTS` by accident), so the test suite never noticed.

**Steps to Reproduce**:
1. Run any v2 pipeline (`fc_app_v2` producer).
2. Open v2 app → History tab → expand the just-completed run.
3. Observe: "Load Run" button disabled, error claims artifacts missing.

**Resolution**:
Replaced `_REQUIRED_ARTIFACTS` constant with
`_run_dir_has_loadable_artifacts(out_dir)` function that matches the three
layouts `load_pipeline_result` actually handles:
  1. v5 (current): `face_clustering.db` at top level.
  2. v4 transitional (spec-030): `_v4/face_clustering.db`.
  3. Legacy CSV: `faces.csv` + `clusters.csv` + `embeddings.npy`.

Updated error messages in both `history.py:load_run` and
`load_button.py` to be honest about what's checked. New regression test
suite `tests/face_clustering/views/test_history_service_v5_artifacts.py`
pins all three layouts + partial / pathological cases.

**Findings**:
This is the second instance in a week of v2 code paths failing because
they were ported assuming a layout that's no longer the default
(SIGHTING-078 was the same shape — RunStore's "final" resolver expected
merge_decisions semantics from before the no-op merge round became
common). Pattern: every spec-040-touched component needs an explicit
audit against the v5 reality. The new AppTest harness
(`tests/face_clustering/test_v2_app_smoke.py`) catches the symptoms
end-to-end; the layout-check test catches the unit-level cause.

---

### SIGHTING-079: v2 Cluster Analysis tab stuck on "Analysing cluster…" — AsyncHandle never reaches UI
**Status**: RESOLVED 2026-05-29 (sync compute + st.spinner; AsyncHandle retained as library primitive)
**Severity**: High (tab is functionally unusable — user sees only loading text)
**Reported**: 2026-05-29 (immediately after SIGHTING-078 fix landed and revealed the next layer)
**Persona**: Senior SW Engineer (spec-045 owner)

**Problem Description**:
After SIGHTING-078's RunStoreError fix, the Cluster Analysis tab renders but
shows only "Analysing cluster…" and "Computing graph diagnostics…" indefinitely.
Cluster metrics, face grid, and graph debug never appear. AppTest confirms:
`metrics: 0` after multiple script reruns spaced 2 seconds apart.

**Symptoms**:
- User selects a cluster from the picker; UI never advances past the loading caption.
- AppTest shows `at.metric` count stays 0 across reruns.
- Background thread (AsyncHandle's daemon Thread) DOES complete — the
  ClusterView is computed and stored in handle.result.

**Suspicion**:
`ClusterAnalysisService.compute_detail_async()` is called on every Streamlit
script rerun. Each call cancels any prior in-flight handle and starts a NEW
one in "running" state. The `render_cluster_metrics` component polls the
handle once, sees "running", renders the caption, and returns. **Nothing in
Streamlit triggers a subsequent rerun to check if the handle finished.** The
legacy code (`app/face_clustering/state.py::_AsyncState`) had a
`time.sleep + st.rerun()` polling loop in the tab body; spec-045's port
introduced `AsyncHandle[T]` but didn't include the polling.

**Steps to Reproduce**:
1. Load any completed v2 run dir into session_state.
2. Open the Cluster Analysis tab.
3. Pick a cluster.
4. Observe: "Analysing cluster…" sticks forever. Metrics never appear.

**Resolution (shipped 2026-05-29)**:
Added synchronous `ClusterAnalysisService.compute_detail(cluster_id) -> ClusterView`
and `compute_debug(cluster_id) -> ClusterDebugView` (sibling methods alongside
the async variants, which are kept as library primitives). 6 components
(cluster_metrics / face_grid / nearest_clusters / cluster_debug + 2 untouched)
now take concrete typed inputs instead of AsyncHandles. Tab body wraps each
sync call in `st.spinner("Analysing cluster…")` + try/except logging.

Verified end-to-end via AppTest against the user's actual failing run dir
(`e51497605...`): `metrics=9, exceptions=0, errors=0`, face thumbnails with
role tags + distances rendered. AppTest regression case
`test_cluster_analysis_metrics_actually_render` asserts `metrics >= 5` — the
exact signal that would have caught this before commit.

**Findings**:
- AppTest is the right test surface — `at.metric` count would have caught
  this immediately. Spec-045's existing Service tests called `handle.wait()`
  synchronously, which always shows `state == "done"`. They never tested
  through Streamlit's request/response lifecycle. spec-060 Phase 2 closes
  this gap permanently.
- AsyncHandle pattern is a legitimate primitive but it requires explicit
  polling in the caller. Streamlit's auto-rerun on widget interaction is
  NOT a polling mechanism — it doesn't fire when a background thread
  completes.

---

### SIGHTING-078: `RunStore.clusters("final")` crashes when merger ran but merged nothing
**Status**: OPEN (worked around in spec-045 Repository; root fix belongs in RunStore)
**Severity**: Medium
**Reported**: 2026-05-29
**Persona**: Senior SW Engineer (face_cluster owner)

**Problem Description**:
`RunStore._resolve_iteration("final")` computes the final iteration as
`SELECT MAX(iteration) FROM merge_decisions`. When a merger ran one iteration
but didn't actually merge anything (`actually_merged=0` for every candidate
pair — common on well-clustered runs), the `clusters` and `cluster_assignments`
tables stay at the previous iteration but `merge_decisions` gains rows at the
new iteration. `RunStore.clusters("final")` then queries the `clusters` table
at the merge_decisions max iteration, finds zero rows, and raises
`RunStoreError: no clusters recorded for iteration N`.

**Symptoms**:
- User opens v2 Cluster Analysis tab against a completed run.
- Tab crashes (or, post-spec-045-fix, shows a friendly error).
- Direct DB inspection: `clusters` rows only at iteration=0; `merge_decisions`
  rows at iteration=1 with all `actually_merged=0`; `run_metadata.n_iterations=1`.

**Suspicion**:
`iteration_count()` reads the wrong table. The notion of "final iteration"
should be the latest one for which there are actual `clusters` rows, not the
latest merge round considered. The current logic conflates "merger ran" with
"merger produced output."

**Steps to Reproduce**:
1. Run a fresh v2 pipeline on a small Budapest subset.
2. Observe `merge_decisions` table has rows at iteration=1, all `actually_merged=0`.
3. `RunStore(run_dir).clusters("final")` raises `RunStoreError`.

**Workaround (shipped in spec-045)**:
`ClusterAnalysisRepository.get_cluster_result("final")` now resolves the
iteration locally against the `clusters` table (via its own `_resolve_iteration`)
and passes the integer to `RunStore.clusters(int)`, bypassing RunStore's broken
"final" resolver. Regression test:
`tests/face_clustering/repositories/test_cluster_analysis_repo_synthetic.py::test_get_cluster_result_final_when_merger_ran_but_merged_nothing`.

**Resolution**:
(pending) RunStore should be fixed at source. Options:
- Change `iteration_count()` to read from `clusters` instead of `merge_decisions`
  (or take MAX of both).
- Make `RunStore.clusters("final")` fall back to the latest iteration that
  actually has rows when the resolved one is empty.

**Findings**:
Spec-045's synthetic test fixture had zero `merge_decisions` rows, so this
shape was untested. The 2026-05-29 user-reported crash on Budapest is what
surfaced it. Lesson: synthetic fixtures must include the "merger ran but merged
nothing" case for any test that touches the iteration-resolution code path.

---

### SIGHTING-077: v2 Run button silently greyed while typing in Album / Source fields
**Status**: RESOLVED
**Severity**: Low (UX confusion, no data loss)
**Reported**: 2026-05-29
**Persona**: Frontend / Streamlit

**Problem Description**:
User reported that in `face_clustering_app_v2`, the Run button only became clickable after they checked `cluster_diameter_cap_enabled`. Cap state has no code-level connection to the Run button; the real cause was a Streamlit text-input commit quirk.

**Symptoms**:
- Run button greyed out after typing source dir + album name.
- Clicking any other widget (the cap checkbox happened to be the nearest) re-enabled the button.

**Root cause**:
`st.text_input` commits its value only on blur/Enter — not on every keystroke. `run_tab.py:120` computed `run_disabled = not (src and album.strip())` from the un-committed return values. Until focus left the field, `album` was still `""` and the button stayed disabled. Any other widget interaction forced a focus change → commit → rerun → button enabled. The cap checkbox was just the closest "kick."

**Resolution**:
`app/face_clustering_v2/tabs/run_tab.py` — removed the `disabled=` gate on the Run button. Validation now runs inside the click handler with an explicit `st.error("Source directory and album name are both required.")` when either is empty. Users see a clear error instead of a silently-greyed button.

**Findings (for LEARNINGS.md)**:
- Don't gate Streamlit buttons on un-committed text_input values — the commit-on-blur lag produces a "filled-in fields, dead button" UI bug. Either wrap in `st.form` (atomic commit), or always-enable + validate on click.

---

### SIGHTING-076: Test suite was writing to the production action_log DB
**Status**: RESOLVED (spec-051)
**Severity**: High (silent data pollution of user-owned DB)
**Reported**: 2026-05-28
**Persona**: Test infra / Data layer owner

**Problem Description**:
User opened the v2 app Clusters tab; picker auto-selected the most recent `fc_app_v2` row; clicking it produced `face_clustering.db not found at C:\...\pytest-of-Jonathan Hexner\pytest-413\test_params_path_does_not_emit0\out\...`. The path is unmistakably a pytest temp directory.

Investigation found **18 orphan rows** in the user's real `~/.sim_bench/sim_bench.db`, all written by tests that constructed `RunHistoryRepository()` with no `db_path` (which defaults to the real DB via `_paths.default_db_path()`). Three test files contributed:
- `tests/face_clustering/test_run_v2_pipeline_kwargs.py` — never had any isolation fixture; polluted since spec-041 landed.
- `tests/face_clustering/test_fc_app_v2_e2e.py` — had a fixture targeting `run_history_db.get_db_path`, which became dead code in spec-048 Phase 7 when `_resolve_db_path` started importing from `_paths` directly. Silent ineffectiveness window: 2026-05-28 AM → PM.
- `tests/face_clustering/test_run_v2_script.py` — same issue, same window.

**Resolution (spec-051)**:
1. Session-scoped autouse fixture `isolate_action_log_db` in `tests/conftest.py` redirects `_paths.default_db_path` to a per-session tmp file. No test can hit the production DB without explicit opt-out (and the only opt-out pattern is constructing the Repository with an explicit `db_path` argument).
2. Arch test `test_action_log_db_isolation.py` ensures the fixture stays session-scoped and autouse.
3. Picker (run_picker.py) now marks orphan entries with `[missing]` prefix + footnote count; Clusters tab blocks orphan selection with a warning instead of a traceback.
4. One-shot cleanup script `scripts/cleanup_orphan_action_log.py` with `--dry-run` (default) and `--apply --yes-i-counted N` modes.

**Findings (for LEARNINGS.md)**:
- Any test that constructs a domain-layer object using its default constructor is implicitly trusting that the defaults are test-safe. They almost never are. Session-wide autouse fixtures that redirect risky defaults to tmp paths are cheaper than auditing every test.
- Tests that monkeypatch an attribute that gets bypassed by a later refactor go silently ineffective. The arch-test guard against this class of bug is "snapshot a key counter before + after the test suite and assert delta = 0."

---

### SIGHTING-075: v2 app MVP-completeness gap — clusters tab crashes, no per-run dirs, no way to load a specific run
**Status**: RESOLVED (spec-050)
**Severity**: High (every v2 user session hit this)
**Reported**: 2026-05-28
**Persona**: ML / App owner

**Problem Description**:
First real session against the v2 app surfaced three issues at once:

1. Clusters tab crashed with `'RunStore' object has no attribute 'list_clusters'`. The tab called `store.list_clusters()` and `store.list_assignments(...)` — neither method exists on the actual `RunStore` class. The tab was never exercised end-to-end against a real RunStore.
2. Every Run wrote into a fixed `~/.sim_bench/runs/v2_latest/` directory. Each run silently clobbered the previous one. There was no per-run identity captured at the UI layer (no album, no run_id flowing through to the action_log).
3. After a Run, there was no way to load a specific historical run other than pasting the directory path manually. No surface told the user which dirs corresponded to which run, what album, what counts.

All three are MVP-completeness gaps — the v2 Streamlit chain (Run → Clusters → History) shipped without integrated UI coverage.

**Resolution**: spec-050 ships:
- New `face_cluster/run_layout.py::allocate_run_dir` — fresh `runs/<uuid4-hex>/` per run; `run_id == dir name`.
- Run tab now requires an album name; allocates the dir; writes `v2_last_run_dir` to session state *before* the pipeline runs (so failures still leave a recoverable pointer).
- New `app/face_clustering_v2/components/run_picker.py` — selectbox of the 20 most recent v2 runs from `action_log`, labelled `{started} — {album} — {n_faces}f/{n_clusters}c — {status} ({run_id_short})`. Default-selects the entry matching the latest run.
- `clusters_tab.py` rewritten against the real `RunStore` API (`clusters("latest")`, `faces()`, `crop_path()`). Picker above an Advanced free-text override.
- New AppTest `test_v2_run_picker_e2e.py` (3 cases) covering the Clusters tab end-to-end — this is the test that would have caught all three symptoms before they shipped.

**Findings (for LEARNINGS.md)**:
- "MVP shipped, fix the rest in a later spec" is fine **only** when the unfilled gaps are documented in the MVP's REVIEW or a sighting. spec-040 shipped without filing the integration-coverage gap explicitly, so it became invisible until a user hit it.
- A Streamlit tab that calls a backend method should have at least one AppTest exercising that call — even a 5-line "import the tab, monkeypatch the backend, render once, assert no exception" is enough to catch API drift like `list_clusters`.

---

### SIGHTING-070: spec-040 legacy-vs-v2 clustering equivalence broken — v2 chain crashes in `attach_holdout_faces`
**Status**: OPEN
**Severity**: Critical (spec-040 unification's central acceptance test is red across all 4 config variants)
**Reported**: 2026-05-28
**Persona**: ML / Pipeline owner (spec-040 author)

**Problem Description**:
All 8 parametrized cases in `tests/face_clustering/test_legacy_vs_v2_equivalence.py` fail. The v2 chain raises during the `attach_holdout_faces` step with:
```
Step 'attach_holdout_faces' failed: Validation failed:
Required context key is empty: holdout_indices
```
This means the v2 chain's upstream step (likely `filter_quality_gate` or `cluster_people`) is not producing the `holdout_indices` context key that `attach_holdout_faces` consumes. The legacy chain works; v2 does not.

**Symptoms**:
- `test_legacy_and_v2_agree_on_real_fixture[default|merge_on|tighter_threshold|larger_K]` — 4 failures
- `test_legacy_and_v2_produce_same_cluster_count[default|merge_on|tighter_threshold|larger_K]` — 4 failures
- All 8 fail with the same `holdout_indices` empty-key error inside the v2 runner.

**Suspicion**:
spec-040 phases 3/4 (unified clustering steps + schema v5) restructured the step chain. `filter_quality_gate` (or whichever step produces the holdout split) is either:
- not emitting `holdout_indices` to context, OR
- emitting an empty list and a downstream validator treats empty as "missing".

The Pandera/context-validation gate at `attach_holdout_faces` is doing its job — surfacing a real producer/consumer mismatch.

**Steps to Reproduce**:
1. `.venv/Scripts/python -m pytest tests/face_clustering/test_legacy_vs_v2_equivalence.py::test_legacy_and_v2_agree_on_real_fixture -v`
2. Observe: 4/4 FAIL with the same `holdout_indices` error.

**Files involved**:
- Failing test: `tests/face_clustering/test_legacy_vs_v2_equivalence.py:297`
- Suspect step: `sim_bench/pipeline/steps/attach_holdout_faces.py` (consumer)
- Suspect producer: `sim_bench/pipeline/steps/filter_quality_gate.py` or one of the chain steps in `sim_bench/pipeline/steps/all_steps.py`
- v2 entry: `face_cluster/fc_app_runner.py::FCAppRunner.run()`

---

### SIGHTING-071: `ClusterPeopleStep` quality gate not enforced on blur (holdout test fails)
**Status**: RESOLVED (2026-05-29) — re-diagnosed: production code was fine; the two failing tests were stale.
**Severity**: High → Low after re-diagnosis (production was never broken at this site; the BLUR_MIN production bug at a different site was SIGHTING-068, resolved separately by spec-053)
**Reported**: 2026-05-28

**Resolution (2026-05-29)**:
Both failing tests (`test_quality_gating_holdout`, `test_faces_to_face_records_bridge`) were calling code paths that spec-040's pipeline unification had already removed:
- The blur gate moved out of `ClusterPeopleStep._run_face_cluster_knn` into the standalone `quality_gate` step. The real-production blur-gate bug (a separate site, in the v2 chain's `quality_gate_faces` step) was SIGHTING-068 and is now fixed by spec-053's consolidated step + `QualityGater.calc()` pattern. Coverage: `tests/face_clustering/test_quality_gate_step.py::test_blur_gate_actually_filters_when_min_is_high`.
- `_faces_to_face_records` was deleted; face-to-record conversion happens in producer steps now.
Both stale tests deleted; replacement coverage already exists in the spec-053 test surface.

**Original description (kept for history):**
**Persona**: ML / Pipeline owner

**Problem Description**:
`tests/face_clustering/test_cluster_faces_knn_method.py::ut_FaceClusterKNNMethod::test_quality_gating_holdout` expects that when faces have `blur_score=0` (default) and config sets `blur_min=50`, ALL faces should be held out (label `-1`). Instead the step returns full cluster labels `[0,0,0,0,0,1,1,1,1,1]` — quality gate not enforced.

**Symptoms**:
```
AssertionError: Expected all holdout labels, got [0 0 0 0 0 1 1 1 1 1]
```

**Suspicion**:
`ClusterPeopleStep._run_face_cluster_knn` either:
- ignores the `blur_min` field of the passed config dict, OR
- reads it from a different source (FCParams default?) and overrides the test's value, OR
- the blur-gate check moved into a different step in spec-040 unification but the test is still hitting the legacy code path.

Related: `test_faces_to_face_records_bridge` (in same file) also fails — likely a refactor of `ClusterPeopleStep._faces_to_face_records` static method shape.

**Steps to Reproduce**:
1. `.venv/Scripts/python -m pytest tests/face_clustering/test_cluster_faces_knn_method.py -v`
2. Both `test_quality_gating_holdout` and `test_faces_to_face_records_bridge` FAIL.

**Files involved**:
- Failing tests: `tests/face_clustering/test_cluster_faces_knn_method.py:131` and `:154`
- Suspect: `sim_bench/pipeline/steps/cluster_people.py::ClusterPeopleStep`

---

### SIGHTING-072: `PipelineConfig` adaptive-threshold fields not removed (contract violation)
**Status**: RESOLVED (spec-054 — 2026-05-29) — test was stale.
**Severity**: Medium (test claim drifts from code; either the test is stale or the cleanup wasn't completed)
**Reported**: 2026-05-28

**Resolution (spec-054)**: grep confirmed the 5 fields (`merge_threshold_alpha`, `_beta`, `use_adaptive_merge_threshold`, `merge_exemplar_percentile`, `merge_global_percentile`) are live in production code — `face_cluster/analysis.py:405,503` reads `cfg.merge_threshold_alpha`; `app/shared/merge_controls.py` exposes all 5 as UI controls. The test encoded an abandoned cleanup intent that the codebase chose not to pursue. Test deleted; replaced with an 8-line comment in `tests/face_clustering/test_merge.py` explaining the decision.

**Original description (kept for history):**
**Persona**: ML / Pipeline owner

**Problem Description**:
`tests/face_clustering/test_merge.py::ut_SimplifiedMerger::test_adaptive_threshold_fields_removed` asserts that `PipelineConfig` no longer has the adaptive-threshold fields `merge_use_adaptive_threshold`, `merge_threshold_alpha`, `merge_threshold_beta`, `merge_exemplar_percentile`, `merge_global_percentile`. Today `PipelineConfig` still has at least `merge_threshold_alpha`, `merge_threshold_beta`, `merge_exemplar_percentile`, `merge_global_percentile`, plus `use_adaptive_merge_threshold`.

**Symptoms**:
```
AssertionError: assert not True
  where True = hasattr(PipelineConfig(...), 'merge_threshold_alpha')
```

**Suspicion**:
The simplification of `SimplifiedMerger` (per the test's name) was meant to remove these fields from `PipelineConfig` too. Either the field removal was dropped during a merge, or the test was written ahead of the cleanup and the cleanup never landed.

**Decision needed**:
- If adaptive threshold IS still in use → delete this test (it encodes a constraint we no longer want).
- If adaptive threshold should be removed → drop the 5 fields from `PipelineConfig` and update any callers.

**Files involved**:
- Failing test: `tests/face_clustering/test_merge.py:122`
- Suspect: `face_cluster/config.py::PipelineConfig` (or wherever PipelineConfig is defined)

---

### SIGHTING-073: v4 merge-stage E2E round-trip broken on real images
**Status**: RESOLVED (spec-054 — 2026-05-29) — test was stale; data round-trip itself was fine.
**Severity**: High → Low after re-diagnosis. The data round-trip itself worked correctly; only the hardcoded `schema_version == 4` assertion was stale.
**Reported**: 2026-05-28

**Resolution (spec-054)**: assertion `meta.schema_version == 4` updated to `meta.schema_version == SCHEMA_VERSION` (constant import). The production code correctly writes the current schema version (5 after spec-040 Phase 4 bumped it); the test was just asserting the old literal. To prevent future silent rot, spec-054 also added `SCHEMA_HISTORY: dict[int, str]` in `face_cluster/db/schema.py` documenting v3, v4, v5, with an arch test (`tests/architecture/test_schema_history.py`) that forces the next `SCHEMA_VERSION` bump to add a history entry.

**Original description (kept for history):**
**Persona**: ML / Pipeline owner

**Problem Description**:
`tests/face_clustering/test_merge_stage.py::ut_MergeStageE2E::test_v4_full_round_trip_real_images` runs the full chain: real JPEGs → face detect → embed → cluster → merge → `RunExporter` → disk → `RunStore` reader, asserting bit-identical (or float-close) round-trip. Docstring states "this is the test that proves Phases 1+2 work end-to-end on real data". Currently fails.

**Symptoms**:
Test setup runs (CUDA warning emitted: `Specified provider 'CUDAExecutionProvider' is not in available provider names`). Actual assertion failure not captured in this triage — needs to be re-run with `-v` for the specific delta.

**Suspicion**:
Either schema v5 changes broke the writer/reader round-trip, or the merger output shape changed and the test's expected shape is stale. Could also be CUDA-vs-CPU determinism — but the test claims "bit-identical or float-close" so CPU-only should still pass.

**Steps to Reproduce**:
1. `.venv/Scripts/python -m pytest tests/face_clustering/test_merge_stage.py::ut_MergeStageE2E::test_v4_full_round_trip_real_images -v`

**Files involved**:
- Failing test: `tests/face_clustering/test_merge_stage.py:204`
- Suspect: `face_cluster/run_store.py::RunStore`, the schema v5 writes from spec-040 Phase 4

---

### SIGHTING-074: `test_no_null_image_paths_raises_warning` fails only inside the full suite (test ordering)
**Status**: SKIPPED (test marked `@pytest.mark.skip`, 2026-05-29) — production behaviour fine; root cause still open.
**Severity**: Low (only one test affected; passes in isolation on every branch state)
**Reported**: 2026-05-28

**Action taken (2026-05-29)**: Test marked `@pytest.mark.skip(reason="SIGHTING-074: ...")` so the full suite stops reporting it as a failure. Production code untouched (the warning is still emitted in real runs). Re-enable when someone identifies which fixture mutates `caplog` / root-logger state without restoring it.
**Persona**: Test infra

**Problem Description**:
`tests/face_clustering/test_export.py::test_no_null_image_paths_raises_warning` PASSES when run in isolation but FAILS inside `pytest tests/face_clustering`. Some earlier test in the run mutates global logging/warnings state and the `caplog`-based assertion fails to see the expected warning. Reproduces on both `unification/spec-040` HEAD and the pre-spec-048 stash state.

**Symptoms**:
- Pass alone: `pytest tests/face_clustering/test_export.py::test_no_null_image_paths_raises_warning` → PASS.
- Fail in suite: full `pytest tests/face_clustering` → FAIL.

**Suspicion**:
Module-level `logging.basicConfig`, `warnings.filterwarnings`, or a fixture that sets `caplog.set_level` and forgets to undo it. Could also be a streamlit `st.cache_*` or AppTest fixture interfering with logger config.

**Steps to Reproduce**:
1. In isolation: passes.
2. Full suite: fails.

**Files involved**:
- Failing test: `tests/face_clustering/test_export.py:53`
- Suspect: any fixture in `tests/face_clustering/conftest.py` or sibling tests that uses `caplog` / `logging.basicConfig`.

---

### SIGHTING-069: Quality gate has no per-gate rejection diagnostics
**Status**: RESOLVED (initial fix)
**Severity**: Medium (diagnostics — bad bugs surface but take 30 min to root-cause without this)
**Reported**: 2026-05-25
**Persona**: ML Engineer / Pipeline owner

**Problem Description**:
When `QualityGater.select_core_set` returns 0 core candidates, the log line is
just `"Quality gating: 0 core, N holdout faces"` — no breakdown of which gate
fired. The user (and the next person debugging this) has to grep per-face
DEBUG logs or read source to figure out whether blur, pose, area, or det_score
was the rejector. This session hit the same class of failure twice:
- 2026-05-24 morning: pose gate rejecting all 340 faces (`require_pose=True`)
- 2026-05-24 evening: blur gate rejecting all 340 faces (`blur_min=50`, no producer for blur)

In both cases the WARNING came from the gate-specific code (pose has one,
blur didn't), not from a generic "0 core" diagnostic.

**Fix landed in spec-041 follow-up**:
`face_cluster/quality.py::select_core_set` now tracks per-gate rejection
counts during the loop and emits a single WARNING when `n_core == 0`:

```
Quality gate rejected ALL 285 candidates. Per-gate rejection
(faces failing each gate; a face may fail multiple): blur=285/285, area=12/285
```

The sorted-by-count format puts the dominant rejector first.

**Follow-up tracked separately**: structurally, gates that depend on producer
outputs that don't exist (pose, blur) should be auto-disabled with a WARNING,
not just produce 0 core. SIGHTING-067 (pose) and SIGHTING-068 (blur) cover
the data-side fixes. This sighting covered the diagnostic gap, now closed.

---

### SIGHTING-068: Blur gate is inert — `face.blur_score` is always 0.0 (no producer step)
**Status**: RESOLVED (spec-053 — 2026-05-29)
**Severity**: Medium (symmetric to SIGHTING-067; `blur_min > 0` causes "0 core faces" on any real album under the InsightFace pipeline)

**Resolution (spec-053)**: the consolidated `quality_gate` step calls `QualityGater.calc(...)`, which internally composes `compute_blur_scores → [compute_pose_scores] → select_core_set` in the correct order. The bug class — a step author forgetting `compute_blur_scores` — is now impossible by construction because the only public entry point on the helper is `calc()`. The two old steps that exposed the bug (`filter_quality_gate` and `quality_gate_faces`) are deleted; both Albumify and FC App v2 now use the single consolidated step. Verified by `tests/face_clustering/test_quality_gate_step.py::test_blur_gate_actually_filters_when_min_is_high`.

**Original description (kept for history):**
**Reported**: 2026-05-25
**Persona**: ML Engineer / Pipeline owner

**Problem Description**:
`face_cluster.quality.QualityGater._add_blur_gate` reads `face.blur_score` and
applies `blur_min`. But the v2 producer chain (and the Albumify chain through
the bridge) has **no blur scorer**:

- `insightface_detect_faces._serialize_face` writes `{face_index, bbox, confidence, landmarks, person_bbox, face_occluded}` — no blur.
- `align_faces`, `detect_face_orientation`, `extract_face_embeddings` — none compute blur.
- `FaceRecord.blur_score` defaults to `0.0`.

Result: with `FCParams.blur_min = 50.0` (the default), the gate rejects every face. With `blur_min = 0.0`, the threshold is inert.

The legacy bridge (`face_cluster_bridge.build_fc_config`) papers over this by hardcoding `blur_min=0.0` regardless of the caller's config, with an explicit comment pointing at the 100%-rejection regression that motivated the pin. v2 inherited the gate code but not the pin.

**Symptoms**:
- v2 Run with `blur_min > 0` (e.g., the FCParams default of 50.0) and `require_pose=False`:
  ```
  face_cluster.quality - INFO - Quality gating: 0 core, 340 holdout faces
  ```
- Without the diagnostic from SIGHTING-069, the gate identity is invisible — looks like the same crash as the pose case.

**Immediate paper-over (landed)**:
`select_core_set` detects when `n_with_blur == 0 AND blur_min > 0`, emits a
WARNING, and overrides `blur_min` to 0 for this run via a new
`self._effective_blur_min` attribute. Symmetric to the pose vacuous-pass:

```
WARNING — Blur gate: NOT WIRED — face.blur_score is 0.0 for all 340 faces
(no producer step computes blur today). Threshold blur_min=50.0 would reject
every face; bypassing it for this run. Add an insightface_score_blur step to
enable.
```

Pipeline now runs end-to-end with default settings — no more silent
"0 core faces" mystery.

**Real fix (deferred)** — same three options as SIGHTING-067:
- **A** (Laplacian variance on the aligned crop): the `QualityGater.compute_blur_scores` method already exists with a working Laplacian implementation. Wire it as a new `insightface_score_blur` step BEFORE quality gating. ~30 LOC.
- **B**: extend `insightface_score_pose` to also compute blur from the same face crop (shares I/O). One step, two scores.
- **C**: leave the paper-over in place and remove `blur_min` from the FCParams UI as a "not implemented" knob until A or B lands. Cheap but dishonest.

Pick A unless someone has a reason to prefer B.

**Workaround until fixed**: set `blur_min = 0.0` in the FCParams profile (this is what profile_1.json does).

**Test that would catch a regression**: integration test on a real album asserting `n_core > 0` when `blur_min > 0` is configured AND there's at least one face. If a future change populates `blur_score` (so the threshold becomes effective) AND the threshold is too strict, the test fails — same regression-protection pattern as SIGHTING-067.

---

### SIGHTING-067: Pose gate is inert — `FaceRecord.pose` is never populated on either path
**Status**: OPEN
**Severity**: Medium (pose-based quality filtering is silently disabled on both Albumify AND v2 today; `require_pose=True` causes "0 core faces" on any real album)
**Reported**: 2026-05-24
**Updated**: 2026-05-24 — full audit across Albumify, v2, and the legacy MediaPipe path
**Persona**: ML Engineer / Pipeline owner

**Problem Description**:
`face_cluster.quality.QualityGater._add_pose_gates` reads `face.pose` (a `Tuple[float, float, float]` of yaw/pitch/roll) to decide whether each face passes the angular thresholds. `FaceRecord.pose` is **`None` for every face**, on both the v2 pipeline AND the legacy Albumify-through-bridge path.

Consequence — line 287 of `quality.py`:
```python
if face.pose is None:
    passed = not self.config.require_pose
```
- `require_pose=True` → every face rejected by the pose gate → `core_indices = []` → `build_face_knn_graph` aborts with "Required context key is empty: core_indices".
- `require_pose=False` → every face vacuously passes; thresholds inert.

**Why both paths are broken** — full audit:

There are at least three "pose" things in the codebase. None of them currently reach `FaceRecord.pose`:

| Pose surface | Where it lives | Populated? | Reaches `FaceRecord.pose`? |
|---|---|---|---|
| `context.face_pose_scores` (scalar 0-1 frontal score keyed by face_key) | written by `insightface_score_pose` step (active in Albumify) | Yes | No — it's a scalar from 5-point landmark geometry, not yaw/pitch/roll |
| `face.pose = PoseEstimate(yaw, pitch, roll, frontal_score)` | written by `score_face_pose` (MediaPipe) and `score_face_quality` | Yes, but only on `CroppedFace` / `FaceForClustering` objects | No — different type from `FaceRecord` |
| `face_cluster_bridge.faces_to_face_records` pose plumbing (lines 111-118) | reads `if_face["pose_scores"]` or `if_face["scores"]["pose"]` as a `{yaw, pitch, roll}` dict | Code is correct but **the upstream key is never written** | No — dead code path |

The bridge's pose-plumbing code looks for `pose_scores` (a `{yaw, pitch, roll}` dict) inside the per-face dicts of `context.insightface_faces`. But `insightface_detect_faces._serialize_face` only writes `{face_index, bbox, confidence, landmarks, person_bbox, face_occluded}` — no `pose_scores`, no `scores.pose`. The bridge's `getattr(face, "pose", None)` also returns None because `FaceForClustering` doesn't carry pose either. So the path through the bridge is **structurally dead**: the code is correct, the data never arrives.

The `detect_face_orientation` step in the v2 producer chain is named confusingly — it computes the 0°/90°/180°/270° image rotation needed to make the face upright (for alignment), not the head-pose yaw/pitch/roll angles.

The `face_cluster.quality.PoseEstimator` class instantiates SixDRepNet on-demand when `use_pose_estimation=True` is passed to `QualityGater`, but **no caller in the codebase passes that flag today** (the unified clustering chain instantiates `QualityGater(_build_fc_config(config))` only).

**Symptoms**:
- Loading any "strict pose" profile and hitting Run produces:
  `Run failed: ... build_face_knn_graph failed: Validation failed: Required context key is empty: core_indices`
- The previously-misleading log line `"Pose angle filter: ACTIVE (InsightFace 1k3d68)"` claimed pose was being filtered when in practice pose was never present.
  (Fixed in spec-041 follow-up: now emits a `WARNING: Pose gate NOT WIRED …` line.)
- Same behavior on Albumify and v2 — `require_pose=True` causes 0 core faces on both.

**Steps to Reproduce**:
1. In v2 Run tab, set `require_pose=True`, yaw_max=30, pitch_max=30, roll_max=30.
2. Run on any album.
3. Observe "Quality gating: 0 core, N holdout" in the log.
4. Repeat on Albumify with `cluster_people.require_pose: true` in the config — same result.

**Suggested Resolutions** — pick one:

- **A** (cheapest, fixes both paths at once): extend `insightface_score_pose._store_results` to also write the *actual* yaw/pitch/roll dict back into `context.insightface_faces[path]["faces"][i]["pose_scores"]`. The bridge's existing plumbing code (`face_cluster_bridge.py:111-118`) will pick it up unmodified. Mirror the same write to v2's `_build_face_records` via a new `extract_face_pose` producer step that reads the same data. Requires InsightFace to expose yaw/pitch/roll on its `Face` object — confirm the buffalo_l pack's output structure.

- **B** (independent of InsightFace internals): add a new `extract_face_pose` step using SixDRepNet on the aligned crop. The `face_cluster.quality.PoseEstimator` class already exists — wire it into the producer chain instead of the gate. ~50 LOC.

- **C** (no new producer step): make the existing `insightface_score_pose` produce `(yaw, pitch, roll)` tuples from the landmarks geometry itself (today it only outputs a scalar derived from those landmarks). The math for `yaw` is already inline in `_compute_pose_score`; extend with pitch and roll, store as dict.

Pick A or C if we want the cheapest fix that exercises Albumify too. Pick B if we don't trust the landmark-based math.

**Workaround until fixed**: set `require_pose=False` in the FCParams profile (this is the default in `profile_1.json`). The pose threshold knobs (yaw_max/pitch_max/roll_max) are then inert — pose-based quality filtering is silently disabled.

**Test that would catch a regression of this finding**: integration test on a real album that asserts `n_core > 0` when `require_pose=True` is configured. If the next person flips `require_pose=True` and re-runs without doing one of A/B/C, the test fails loud.

---

### SIGHTING-066: Scene side has no structured persistence — no `images`, no `scene_clusters`, no scene-embedding npy
**Status**: OPEN
**Severity**: Medium (structural symmetry violation; analyst can't query "show me all images in scene cluster 3")
**Reported**: 2026-05-17 (during DB doc review)
**Persona**: SW Architect

**Problem Description**:
The faces side of the per-run DB is structured (faces, face_scores, embeddings.npy, clusters, cluster_assignments, merge_decisions). The scenes side has nothing equivalent:

| Faces side | Scenes side today |
|---|---|
| `faces` (per-face metadata) | — only `scene_cluster_id` denormalized onto `faces` |
| `face_scores` (pose/eyes/expression/frontal) | — image scores (IQA/AVA/sharpness/composite) denormalized onto `faces` (SIGHTING-065) |
| `embeddings.npy` + `embedding_face_ids.npy` | scene embeddings only as opaque <code>universal_cache.data_blob</code> rows — cross-run cache but not queryable per-run |
| `clusters` (size, diameter, origin, parent_ids) | — `cluster_scenes` step writes <code>context.scene_clusters</code> (in-memory dict, dropped at run end) |
| `cluster_assignments` (per-iteration membership) | — image→scene mapping implicit via the denormalized <code>scene_cluster_id</code> on each face row |

**Symptoms**:
- "Show me all images in scene cluster 3" requires deduplicating across `faces` rows (one row per face, not per image).
- Images with zero detected faces (e.g. landscapes) have no row anywhere in the per-run DB.
- Cluster-level scene info (size, exemplar image, average IQA) can't be answered without re-aggregating.
- Re-running `cluster_scenes` with a different threshold loses provenance — the old assignment is gone.

**Suspicion**:
spec-030 prioritized the face side because the FC App is identity-centric. The scene side was treated as "image metadata" and dumped onto faces. Two years of features later, scene-cluster questions are common but the data model didn't follow.

**Recommended Fix** (parallel to spec-040 Phase 4):
- New `images` table — image_path PK, image_id, n_faces, iqa, ava, sharpness, composite_score, created_at. Already in spec-040 Phase 4 per SIGHTING-065; expand to cover scene-related fields.
- New `scene_clusters` table — `scene_cluster_id PK, iteration, size, method (hdbscan/kmeans/...), exemplar_image_path, avg_intra_distance, created_at`.
- New `scene_cluster_assignments` table — `image_path FK images, scene_cluster_id, iteration, distance_to_centroid`.
- New `scene_embeddings.npy` + `scene_embedding_image_paths.npy` (parallel to faces side bulk storage).
- Remove `scene_cluster_id` from `faces` (it now lives on `images`); `RunStore.image_detail()` JOINs through `images.scene_cluster_id`.

**Folding into spec-040 Phase 4**:
The schema v5 work already adds the `images` table. Extending it to also add `scene_clusters`, `scene_cluster_assignments`, and `scene_embeddings.npy` is the same migration commit. Pandera schemas added in lockstep. Closes this sighting + completes structural symmetry between faces and scenes.

---

### SIGHTING-065: Image-level fields denormalized onto every `faces` row (no `images` table)
**Status**: OPEN
**Severity**: Medium (design smell; not a data bug)
**Reported**: 2026-05-16 (during DB doc review)
**Persona**: SW Architect

**Problem Description**:
The per-run `face_clustering.db` has no dedicated `images` table. Image-level fields (`iqa_score`, `ava_score`, `sharpness_score`, `scene_cluster_id`) are denormalized onto every row of the `faces` table — added by spec-033 P-C C-3 so `RunStore.image_detail(path)` could do a single JOIN. The result: every face of the same image carries duplicate copies of these fields; updating an image score requires updating N face rows; an image with zero detected faces has nowhere to record its IQA score.

**Symptoms**:
- Redundant storage (N face rows × 4 image-level columns each).
- "Where is the image-level data?" question has no clean answer — it's distributed.
- No way to record information about images that have no detected faces (e.g., scenery photos that still got an IQA score).

**Suspicion**:
The shortcut was taken to keep `image_detail()` to one query. An `images` table + a join would be the right design.

**Recommended Fix**:
- Add an `images` table: `(image_path PK, image_id, iqa_score, ava_score, sharpness_score, scene_cluster_id, n_faces, created_at)`.
- Remove the 4 denormalized columns from `faces`.
- `RunStore.image_detail()` does one extra JOIN — still single-call, still cheap.
- Migrate as a non-additive schema change (bumps SCHEMA_VERSION).
- Update both <code>docs/architecture/db_schemas.html</code> and <code>db_global.html</code> in the same PR.

---

### SIGHTING-064: `area` column unit confusion — propose `area_ratio` canonical column
**Status**: OPEN
**Severity**: Medium (consumer confusion; SIGHTING-060 is the underlying unit-drift)
**Reported**: 2026-05-16 (during DB doc review)
**Persona**: SW Engineer

**Problem Description**:
`faces.area` (and bbox_x/y/w/h) are in mixed units across the two pipelines: px / px² on FC App standalone, fraction / fraction² on Albumify. Consumers reading the column must know which producer wrote it. SIGHTING-060 documents the underlying bug; this sighting proposes the structural fix.

**Recommended Fix**:
- Add `area_ratio REAL NOT NULL` to `faces`, defined as `bbox_w_fraction * bbox_h_fraction` ∈ [0, 1] regardless of producer.
- Keep `area` for backward compatibility, but mark it deprecated in the docs and remove it after one release.
- Same treatment for bbox: add `bbox_x_ratio, bbox_y_ratio, bbox_w_ratio, bbox_h_ratio` and deprecate the raw columns.
- Update Pandera schema with `Check.in_range(0.0, 1.0)` on the new ratio columns — catches unit confusion at write time.
- Update <code>docs/architecture/db_schemas.html</code> in the same PR.

---

### SIGHTING-063: Bridge pose-lookup operator precedence (dead branch, latent bug)
**Status**: OPEN
**Severity**: Low (no current observable failure — both lookup paths return None today)
**Reported**: 2026-05-15 (from spec-033 REVIEW.md, FR-033-7)
**Persona**: SW Engineer

**Problem Description**:
`sim_bench/pipeline/steps/face_cluster_bridge.py:80` reads:
```python
pose_scores = if_face.get("pose_scores") or if_scores.get("pose") if isinstance(if_face, dict) else None
```
The ternary binds only to the second operand: it parses as `if_face.get("pose_scores") or (if_scores.get("pose") if isinstance(if_face, dict) else None)`. Almost certainly not what was intended. Today both `.get()` calls return None (no upstream step produces a 3-tuple pose under either key), so the bug is invisible.

**Suspicion**:
Author intended `(if_face.get("pose_scores") or if_scores.get("pose")) if isinstance(if_face, dict) else None`. The `if_face.get(...)` outside the ternary will error if `if_face` is ever not a dict.

**Steps to Reproduce**: would require an `if_face` that's not a dict — doesn't happen in current code paths.

**Recommended Fix**: parenthesize correctly, or delete the dead branch entirely. The pose-lookup logic should be revisited as part of spec-037 anyway (which adds a real pose step), so this can be folded into that PR.

---

### SIGHTING-062: Duplicate `filter_decisions` rows possible on Albumify runs (spec-033 P-C C-3 + spec-032 wiring)
**Status**: OPEN
**Severity**: Medium (silent data corruption risk; protected by SQLite PRIMARY KEY which would surface as a write failure)
**Reported**: 2026-05-15 (from spec-033 REVIEW.md, FR-033-5)
**Persona**: SW Engineer

**Problem Description**:
After spec-033 P-C C-3 wired `filters=context.filters` into `RunExporter.export()`, two write paths on the Albumify pipeline now contribute to `filter_decisions`:
1. `sim_bench/pipeline/steps/filter_quality.py:79` records `image_quality` decisions via `context.filters.record(...)`.
2. `sim_bench/pipeline/steps/face_cluster_export.py:151` forwards the same `FilterContext` to `RunExporter`, which inserts every recorded decision into `filter_decisions`.

If any other step also calls `context.filters.record(...)` for the same `(item_id, filter_name)` pair, the table's `PRIMARY KEY (item_id, filter_name)` raises `IntegrityError` on INSERT — which today is caught by the try/except at `face_cluster_export.py:118-138` and logged as a non-fatal warning. The user never sees it.

**Symptoms** (potential, not observed yet):
- Silent log warning "v4 dual-write failed: UNIQUE constraint failed: filter_decisions.item_id, filter_decisions.filter_name"
- Missing v4 artifacts on affected runs

**Steps to Reproduce**:
1. Run a full Albumify pipeline on a 5-image fixture.
2. Grep the run log for "UNIQUE constraint failed".
3. Inspect `_v4/face_clustering.db` for completeness.

**Recommended Fix**:
- Short-term: tighten the try/except at `face_cluster_export.py:118` so PK violations fail loud (don't get masked as warnings).
- Medium-term: assert in `FilterContext.record(...)` that re-recording the same `(item_id, filter_name)` is explicit (the docstring says it replaces, but writes accumulate — verify).
- Resolution may be that this is benign because `FilterContext` already dedupes by replacing; the verification is the cheap part.

---

### SIGHTING-061: spec-033 P-C C-1 regression — bridge gate-unblock + missing blur step → 100% face rejection
**Status**: RESOLVED (workaround landed same day; root fix needs an `insightface_score_blur` step)
**Severity**: Critical (blocks identity_refinement on every Albumify run)
**Reported**: 2026-05-15
**Resolved**: 2026-05-15
**Persona**: ML Engineer

**Problem Description**:
After spec-033 P-C C-1 removed the bridge's hardcoded force-disables for the five quality gates, every face on an Albumify run got rejected at the blur gate, leaving `people_clusters` empty and crashing `identity_refinement` with "Required context key is empty: people_clusters".

**Symptoms** (from `logs/2026-05-15_11-18-44/api.log`):
- 428 faces, 200 candidates after top-k.
- `Quality gating: 0 core, 428 holdout faces`.
- `face_cluster_knn: no faces passed quality gating, all noise`.
- `Excluded 428 noise faces (label=-1) from people clusters`.
- Pipeline fails at `identity_refinement`.

**Root Cause**:
`face_cluster_bridge.build_fc_config` post-P-C honored `cluster_people.blur_min: 50.0` from `configs/pipeline.yaml`. But the active InsightFace pipeline has no blur-scoring step — `insightface_faces[path]["faces"][i]` has no `blur_score` field. The bridge plumbed nothing, so every `FaceRecord.blur_score` stayed at 0.0 and the gate rejected all 428 faces.

**Fix**:
`face_cluster_bridge.build_fc_config` now pins `blur_min=0.0` regardless of config, with a docstring explaining "InsightFace pipeline has no blur step yet; re-enable when `insightface_score_blur` lands and the bridge plumbs it." Architecture test `test_bridge_pose_and_det_gates_read_from_config` checks the docstring explanation is still present.

**Findings** (added to LEARNINGS.md):
- "Plumb fields through the boundary" only works if the upstream producer actually computes the field. Removing a downstream force-disable without auditing upstream computation = silent 100% rejection.
- The right pattern: bridge pins permissive defaults for any gate whose upstream signal isn't yet computed in this pipeline. Honest. Reversible the moment the signal exists.
- Bidirectional plumbing audit checklist: for every field the bridge claims to recover, verify (a) the upstream step writes it, (b) under the dict key the bridge reads.

---

### SIGHTING-060: `face.area` unit drift — three producers write three different units to the same field
**Status**: OPEN
**Severity**: High
**Reported**: 2026-05-11
**Persona**: Senior SW Engineer
**Related**: SIGHTING-059 Issue 2; spec-030

**Problem Description**:
Three independent producers in the codebase populate the `face.area` field with three different units. Downstream consumers (quality gate, UI, slider label) each assume whichever unit is convenient, with no explicit unit declaration anywhere in the data. Result: on Albumify-produced runs the UI renders "Area 0 px²" for face_26 because the column is actually a fraction (0.001) being cast to int.

**Concrete evidence — three producer sites**:
| File | Line | Code | Unit |
|---|---|---|---|
| `face_cluster/embedding.py` | 99 | `area = (x2 - x1) * (y2 - y1)` | **raw pixels** |
| `sim_bench/pipeline/steps/face_cluster_bridge.py` | 49 | `area = float(bbox.get("w", 0) * bbox.get("h", 0))` | **fraction of image area** (bbox.w/h are normalized 0..1) |
| `sim_bench/pipeline/steps/filter_quality_gate.py` | 111 | `area = w_px * h_px` | **raw pixels** |

**Concrete evidence — consumers each assume their own unit**:
- `face_cluster/quality.py:300-304` — compares `face.area >= threshold` directly; threshold comes from a slider labeled "px"
- `app/face_clustering/tabs/face_analysis_tab.py` — renders `int(area) px²` in the UI
- `app/face_clustering/tabs/run_tab.py:90` — `min_face_area px (0=off)` slider, default 0
- `face_cluster/views/face_view.py:64` — uses `face.area < 1000` as a sanity check (assumes pixels)

**Symptoms**:
- On the reference run `face_clustering_20260510_231628`, every face's area is a fraction 0.0001..0.45, but the Face Analysis tab shows "Area 0 px²" for all of them.
- The FC App's `min_face_area` slider is effectively dead unless the user happens to use the FC App's standalone runner (then area is pixels and the slider works).
- The Albumify `min_face_ratio` default (0.005) doesn't appear to be filtering face_26 (area=0.001) — separate sub-bug requiring confirmation of which config path actually ran.

**Suspicion**:
- The two pipelines (Albumify and FC standalone) were developed independently and converged on the same field name with different unit conventions.
- No place in the schema/types declares the unit, so the bug was invisible until a multi-producer scenario (Albumify exporting for FC App) made it manifest.

**Resolution direction** (to be finalized in design):
- Either: (a) standardize on ONE unit across all 3 producers, OR
- (b) add an explicit `area_unit` column (`"px"` or `"image_ratio"`) carried alongside `area`, and make every consumer dispatch on it.
- Recommended: (a) — fewer moving parts, kills the bug at the source. Pixels is the more intuitive unit and is what the user expects ("min face size in pixels").
- Either way also fix the unrelated sub-bug: figure out why `detect_faces.min_face_ratio: 0.005` did not filter face_26 on this run.

**Steps to Reproduce**:
1. Run Albumify on any album with merge_enabled (gives `mode=main_app_export`).
2. Open the resulting `face_clustering_<ts>/faces.csv`. Note `area` column max is < 1.0.
3. Open the FC App, navigate to Face Analysis tab, find any face. UI shows "0 px²".

**Findings (preliminary)**:
- This is a classic "no schema, no contract" multi-writer bug. Same shape as SIGHTING-058 (merge_log.json field divergence between Albumify and FC App writers). Pattern: when two apps write to the same data store independently, drift is the default outcome, not the exception.
- Long-term prevention: every field with a unit should carry the unit, OR every producer should be invoked through a single typed writer (the `RunExporter` pattern from spec-030).

---

### SIGHTING-059: Multiple data-integrity defects on Albumify face_clustering runs (cluster 6 has no crops, area shown as 0px², blur=0 for everyone, merge gate fields missing)
**Status**: OPEN
**Severity**: Critical
**Reported**: 2026-05-10
**Persona**: ML Engineer + Senior SW Engineer
**Reference run**: `results/album/face_clustering_20260510_231628/` (mode=`main_app_export`, source `D:\Budapest2025_Google`, 428 faces, 14 clusters, merge enabled)

**Problem Description**:
User reports four distinct defects on a fresh Albumify-produced run, suggesting multiple writers are still emitting incomplete/incorrect data despite SIGHTING-058 / spec-030 work. (Note: spec-030 Phase 3 is on a feature branch, not merged to main — so the user is hitting Phase 1+2 state where v4 is dual-written but the legacy artifacts the UI still reads remain authoritative.)

**Symptoms — verified by tracing `faces.csv`, `merge_log.json`, `embeddings.npy`**:

1. **Cluster 6 has no thumbnails in the UI.**
   - `face_46` (from `20250822_123354.jpg`) and `face_47` (from `20250822_123400.jpg`) are assigned to cluster 6, `is_core=True`, all four quality gates `pass=True`, `quality_rejection_reason=NaN`.
   - But `crop_path = NaN` in faces.csv and **no `face_0046_*` / `face_0047_*` exist in `crops/`**. Other cluster faces (e.g. face_26 → `face_0026_aligned.jpg`) do have crops.
   - So the UI is faithfully showing "no crop", but the data is missing it. Crop generation is silently dropping a subset of faces that survive quality.

2. **face_26 (from `20250822_122626.jpg`) shows "Area 0px²" in the UI but is in cluster 4.**
   - faces.csv records `area = 0.001019` — the column is a **fraction of image area** (overall column ranges 0.0001 → 0.45).
   - The Run-tab control is labeled `min_face_area px (0=off)`. Either the column unit is wrong, or the slider/label is wrong. Whichever it is, the UI rendering "0 px²" is the int-cast of a 0–1 float.
   - The filter is also disabled by default (slider value 0), so face_26 was never going to be filtered regardless.

3. **`blur_score = 0.0` for ALL 428 faces.**
   - `faces['blur_score'].describe()` → min=0, max=0, std=0. The blur step is either no-op or its results are clobbered before export.
   - `det_score` is `NaN` for every face also.

4. **Merge log is missing the four gate `*_pass` booleans.**
   - For C4–C6 row in `merge_log.json`: `support_pass`, `margin_pass`, `diameter_pass`, `distance_pass` are all absent. Same for `centroid_dist`, `d_cross_min`, `d_cross_p25` (only `p25_cross_dist` is present).
   - The UI is forced to recompute pass/fail or render "REJECTED 4/4" via fallback logic — which mis-renders cases like the user's old C0/C1 complaint.
   - The 28-field contract documented in spec-030 is **not** what's actually on disk.

5. **Recluster tab has a "Load profile" picker; Run tab does not.**
   - `app/face_clustering/tabs/recluster_tab.py:58 _render_profile_bar` — selectbox of all profiles in `~/.sim_bench/profiles/`.
   - `app/face_clustering/tabs/run_tab.py` — no equivalent. User must re-enter every parameter for a fresh run instead of loading a tuned profile.

6. **Cluster 4 (28 faces) is internally incoherent.**
   - Pairwise cosine distances inside cluster 4: **mean=0.471, max=0.867, min=0.115**. Anything > ~0.4 is "different person" — so cluster 4 is a chain-merged blob of multiple people, not one identity. (Reported separately by user as "merge distances don't seem real". Distances themselves *are* real; it's that the clustering thresholds let a chain through.)
   - C4 vs C6 cross distances: mean=0.682, min=0.499 — they're correctly far apart. The merge decision rejected them. But the rejected pair is still being surfaced because C4 itself is bloated.

**Suspicion**:
- (1) Crop step iterates a different subset than quality step — face passes quality but its `crop_path` never populates. Likely an indexing/filter mismatch in `face_cluster/pipeline.py` crop stage when faces survive quality but fail some downstream check before crop persistence.
- (2) `area` column unit drift: somewhere the column was changed from pixel² to fraction (or never was pixels), but UI label and slider unit are stale. Need to grep producers.
- (3) Blur step likely runs but its result is overwritten when faces.csv is rebuilt by a later stage, OR the blur stage was disabled in pipeline.yaml and no test caught it. det_score=NaN suggests the same — fields not being persisted from detection.
- (4) Two writers for merge_log.json with different schemas — one writes `support_pass` and one doesn't. Spec-030 Phase 3 (single RunExporter) addresses this; on main it's still split.
- (5) Pure UI gap — easy to add.
- (6) The clustering parameters at run time were too loose for this album, OR the merge gates aren't catching the chain because per-pair gates can't see global cluster cohesion.

**Steps to Reproduce**:
1. Run Albumify on `D:\Budapest2025_Google` with merge_enabled=True (run dir: `results/album/face_clustering_20260510_231628/`).
2. Open FC App, deep-link to the run.
3. Cluster Analysis tab → cluster 6: thumbnails missing.
4. Face Analysis tab → face_26: area "0 px²".
5. Merge Analysis tab → C4 vs C6: gate badges show pass-state without underlying `*_pass` booleans.

**Resolution**:
TBD — see investigation plan in this sighting.

**Findings (preliminary)**:
- v4 dual-write present (`_v4/` subdir with `face_clustering.db`, npy, crops) but legacy `merge_log.json`/`faces.csv` remain authoritative on main → defects in legacy producers still leak through.
- Need to bring Phase 3 (single-reader cutover) to main *or* fix the legacy producers in place.
- Defects (1)/(2)/(3) are **producer bugs**, not display bugs — none of spec-030's reader work fixes them.

---

### SIGHTING-058: Albumify-produced face clustering runs render with broken merge values in FC App
**Status**: SPEC READY (spec-030)
**Severity**: Critical
**Reported**: 2026-05-09
**Persona**: Senior SW Architect
**Spec**: `specs/030-storage-ownership-refactor/`
**Architecture audit**: `specs/030-storage-ownership-refactor/architecture_audit.html`

**Problem Description**:
On run `face_clustering_20260508_000446`, the FC App's Merge Analysis tab shows nonsense values for pair C0 vs C1: `gates=4/4 REJECTED`, `Support 191/0`, `Margin: inf`, `Diameter 0.972/n/a`, and "Actual merges: 0" — even though `run_metadata` on disk records 4 merges actually executed (14 → 10 clusters).

**Root Cause** (after architecture audit):
Six logical information types are written to 21 storage locations across 14 files per run. The DB `merge_decisions` table has 12 columns; `merge_log.json` has 28 fields per row. The loader prefers DB when present; Albumify writes both, FC App writes JSON only. Result: Albumify-produced runs feed the loader the lossy DB copy, which is missing `actually_merged`, `required_support`, `max_allowed_diameter`, `cluster_a_size`, `cluster_b_size`, `unique_support`, `T_a/T_b/T_global`, `p25_cross_dist`, and three `margin_*` fields. The UI prints defaults (`0`, `None`, `n/a`) for those fields and treats the missing `actually_merged` as falsy → all 4 actual merges are misclassified as REJECTED candidates.

Compounding factors:
- `face_cluster/loader.py` has 9 separate `if x.exists()` fallback branches.
- UI components in `app/face_clustering/` bypass the loader and `pd.read_csv` files directly.
- `face_cluster/export.py:193-196` renames `clusters.csv` → `clusters_stage_base.csv` mid-export and writes a new `clusters.csv` with different semantics.
- Margin gate disabled (`merge_margin=0`) renders as literal "inf" because no display contract for the disabled state.

**Symptoms**:
- "C0 vs C1 4/4 REJECTED" with all four gate badges green.
- "Support 191/0??", "Diameter 0.972/n/a", "Margin: inf".
- "Actual merges: 0" despite 4 merges on disk.
- Bug only appears on runs created by Albumify (mode `main_app_export`); FC-App-created runs render correctly because they don't write the lossy DB.

**Resolution**:
Spec-030 — eliminate duplication at the source rather than patching the reader. Single `RunExporter` writer used by both apps, single `RunStore` reader used by all consumers, full-fidelity DB schema (all 17 merge_decisions fields), no fallback chains. Legacy artifacts (`merge_log.json`, `merge_metadata.json`, `crop_manifest.json`, `export_summary.json`, `faces_merged.csv`, `clusters_merged.csv`, `clusters_stage_base.csv`, DB embeddings BLOB column) deleted. UI semantics fix: three-state outcome label (MERGED/PASSED/REJECTED), margin badge "disabled" when 0.

**Findings (preliminary, will move to LEARNINGS.md on resolution)**:
- Duplication is the disease, schema mismatch is the symptom.
- `if x.exists()` fallback chains are unrecoverable design debt.
- One owner per fact; pick the store that fits the data shape.
- Single writer + single reader interface turns layout changes into refactors instead of archaeology.

---

### SIGHTING-057: ConservativeMerger logs ALL passing candidates as "merged" instead of only the executed one
**Status**: RESOLVED
**Severity**: Critical
**Reported**: 2026-05-05
**Persona**: ML Engineer

**Problem Description**:
`merge_clusters_with_logging()` records multiple entries as `action: "merged"` per iteration. The merger is supposed to pick ONE best merge per iteration, execute it, then re-evaluate. But the log contains ALL candidates that passed the 4 gates in that iteration, not just the winner.

**Evidence**:
- Iteration 1: 5 entries with `action: "merged"` (should be exactly 1)
- C0+C1 appears as "merged" in both iter 1 AND iter 2, but with different cluster_a_size (22 vs 24)
- This means C0+C1 passed gates in iter 1 but wasn't the actual merge — C0+C11 was

**Impact**:
1. FC app shows inflated "4 actual merges" when really fewer happened
2. FC app Merge Analysis shows incorrect iteration grouping
3. Per-iteration cluster_assignments in the DB may be wrong (all passing candidates treated as merged)
4. Leads to incorrect merges being displayed (cluster 0 with faces from 2 different people)

**Root cause**: Need to check `merge.py:merge_clusters_with_logging()` — likely logs evidence for all candidates before selecting the best one, and marks all passing candidates as "merged" instead of only the winner.

---

### SIGHTING-056: Code quality — buried imports, hardcoded constants, oversized files
**Status**: OPEN
**Severity**: High
**Reported**: 2026-05-03
**Persona**: Senior SW Engineer

**Problem Description**:
Systemic code quality issues across the codebase:

1. **Buried imports**: 20+ files have `import` statements inside functions instead of at module top. Examples: `cache_handler.py` imports `sqlalchemy.or_` inside `load_from_cache()`, `cluster_people.py` imports 6 face_cluster modules inside `_run_face_cluster_knn()`.

2. **Hardcoded constants**: `BATCH_SIZE = 200`, `PAGE_SIZE = 20`, thumbnail sizes, etc. scattered across files instead of in config or central constants module.

3. **Oversized files**: `face_service.py` (758 lines), `api_client.py` (725 lines), `cluster_people.py` (600+ lines). These should be split by responsibility.

**Root cause**: Rapid feature development without refactoring. Each fix adds code at the point of need without considering module structure.

**Fix approach**:
1. Move all imports to module top (except genuine lazy imports for optional dependencies)
2. Create `sim_bench/constants.py` for shared constants (batch sizes, page sizes, thumbnail dims)
3. Split oversized files by responsibility
4. Run a linter (ruff/flake8) and enforce import ordering

---

### SIGHTING-055: Face Clustering App — deep-link from main app doesn't work properly
**Status**: OPEN
**Severity**: High
**Reported**: 2026-05-01
**Persona**: Senior SW Engineer

**Problem Description**:
When opening the Face Clustering App via deep-link (e.g., `http://localhost:8502/?load_run=results\album\face_clustering_20260501_112856`):
- Shows "No merged result available. Enable merge_enabled in Pipeline Config and re-run or recluster."
- Cluster Analysis shows "(no crop)" instead of face images
- The export from main app doesn't include crop images needed by standalone app

**Root cause**: The main app's `_export_for_analysis` in `cluster_people.py` exports `faces.csv`, `clusters.csv`, `embeddings.npy` but does NOT export face crop images. The standalone Face Clustering App expects crop images to exist for display.

---

### SIGHTING-054: Scene Clustering tab — completely unreadable, no images shown per cluster
**Status**: OPEN
**Severity**: Critical
**Reported**: 2026-05-01
**Persona**: Frontend Developer

**Problem Description**:
The Scene Clustering tab in Explore is unreadable. It should show the actual images that belong to each cluster and which ones were selected, but instead shows cluster IDs and numbers without any visual content.

**Needed**: For each scene cluster, show a grid of the images in that cluster with selected/rejected badges. The user needs to SEE why images were grouped together and which ones were chosen.

---

### SIGHTING-053: Bounding boxes still not visible anywhere in the app
**Status**: OPEN
**Severity**: Critical
**Reported**: 2026-05-01
**Persona**: Frontend Developer

**Problem Description**:
Despite `bbox_overlay.py` being created and code added to `people_browser.py`, bounding boxes are NOT appearing in the People & Faces person detail view. The bbox coordinates use normalized (0-1) values but the overlay function expects pixel coordinates. The conversion math (`int(person.thumbnail_bbox[0] * 1000)`) is wrong — it should use the actual image dimensions.

**Also needed**: Bounding boxes in Explore/Face Detection tab, in the image detail popup, and in Results gallery for multi-face images.

---

### SIGHTING-052: Explore page — all tabs useless without visual inspection
**Status**: OPEN
**Severity**: Critical
**Reported**: 2026-05-01
**Persona**: UX Designer / Senior SW Engineer

**Problem Description**:
All Explore tabs show text-only tables with filenames and numbers. No images, no thumbnails, no visual way to understand what happened. Users cannot drill down or visually inspect pipeline decisions.

**Symptoms**:
- Image Quality tab: filename + IQA number + "Selected Yes/No". No image thumbnail.
- Selection tab: filename + composite score. No image to see WHY it was selected.
- All tabs are tables of numbers with no visual context.

**Root cause**: Explore tabs were built as data tables without integrating image thumbnails or click-to-inspect functionality. The image detail popup exists but is not wired into these tables.

**Fix needed**:
- Every table row that references an image needs a thumbnail column
- Clicking a row should open the image detail popup with full metadata
- Face-related tabs need face crop thumbnails with bounding boxes
- This is the difference between "data dump" and "visual exploration tool"

---

### SIGHTING-051: Explore page — step_decisions not populated for fresh runs
**Status**: OPEN
**Severity**: High
**Reported**: 2026-05-01
**Persona**: Senior SW Engineer

**Problem Description**:
After a fresh pipeline run (Budapest2025_Google_run2), the Explore page shows "No structured decisions from pipeline" and falls back to raw image data tables.

**Symptoms**:
- Warning: "No step decisions available for this run"
- Fallback tables shown instead of decision records

**Suspicion**:
The `step_decisions` data is emitted by pipeline steps into `context.step_decisions`, serialized in `pipeline_service.py`, and stored in `PipelineResult.step_decisions` JSON column. Either:
1. The DB migration didn't run (new column not added)
2. The serialization is failing silently
3. The API isn't returning the field
4. The `result_service.py` `list_results()` method doesn't include `step_decisions`

**Investigation**: Check if `step_decisions` column exists in DB, check if it's populated after run, check API response.

---

### SIGHTING-050: People & Faces — View button does nothing
**Status**: OPEN
**Severity**: High
**Reported**: 2026-05-01
**Persona**: Frontend Developer

**Problem Description**:
In People & Faces page, clicking "View" on a person does nothing — no navigation, no expansion, no detail.

**Root cause**: The `on_person_click` callback calls `_on_person_click(person_id)` which sets `st.session_state.selected_person_id` and calls `st.rerun()`. But the page may not be checking this state correctly, or the `render_person_detail` component may not match the person_id format.

---

### SIGHTING-049: People & Faces — "Person ?" displayed as name
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-05-01
**Persona**: Frontend Developer

**Problem Description**:
In Face Clustering tab of Explore, people are listed as "Person ?" instead of showing cluster index or a meaningful identifier.

**Root cause**: Code uses `getattr(p, 'person_index', '?')` which returns '?' when `person_index` is not an attribute of the Person model, or when the attribute is None.

---

### SIGHTING-048: Explore page — Selection/Quality tabs show no images, just text tables
**Status**: OPEN (duplicate of SIGHTING-052)
**Severity**: Critical
**Reported**: 2026-05-01

---

### SIGHTING-047: Main app — Performance: laggy UI and API timeouts
**Status**: OPEN
**Severity**: Critical
**Reported**: 2026-04-30
**Persona**: Senior SW Engineer / Frontend Developer

**Problem Description**:
The main app is very laggy overall and hits API timeouts. Multiple pages are slow to load or fail to load.

**Symptoms**:
- Faces page hits timeouts
- General sluggishness across the app
- API errors from slow responses

**Investigation needed**:
- Profile which API endpoints are slow (faces, people, results?)
- Check if large data payloads (all faces for an album) are being loaded at once instead of paginated
- Check if image thumbnail loading is blocking the UI
- Check if uncached API calls are made on every rerun

---

### SIGHTING-046: Main app — Image detail popup needed (click image to see all metadata)
**Status**: OPEN
**Severity**: High
**Reported**: 2026-04-30
**Persona**: Frontend Developer

**Problem Description**:
Similar to the face_clustering app, clicking on any image should show full metadata: which cluster it belongs to, IQA score, face pose, face score, distance to closest other cluster, selection reason, etc. Currently no way to drill into individual image details from the gallery.

**Symptoms**:
- No click-through from gallery to image detail
- No way to understand WHY a specific image was selected or rejected

**Design reference**: Face Clustering App's face popup shows all face metadata on click.

---

### SIGHTING-045: Main app — Pipeline step observability: no way to understand what each step did
**Status**: OPEN
**Severity**: High
**Reported**: 2026-04-30
**Persona**: Senior SW Engineer / UX Designer

**Problem Description**:
For every pipeline feature (scene clustering, face clustering, image quality, image scoring, selection) there must be a way to explore what happened. Currently the user gets a final result with no ability to understand intermediate decisions.

**Needed per step**:
- **Scene clustering**: Which images were grouped together and why? Similarity scores.
- **Face clustering**: Already has deep-dive via face_clustering app — need to expose in main app or link to it.
- **Image quality (IQA/AVA)**: Score distribution, which images failed and why.
- **Face scoring**: Pose, expression, eyes — per-face breakdown.
- **Selection**: Why was each image selected or rejected? Score breakdown, comparison with cluster peers.

**Design note**: The face_clustering app already has excellent observability (11 tabs). The main app needs similar observability for ALL pipeline steps, not just face clustering.

---

### SIGHTING-044: Main app — Metrics table doesn't explain selection/rejection reasons
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-30
**Persona**: Frontend Developer

**Problem Description**:
The Metrics Table tab shows per-image scores but doesn't explain WHY an image was selected or filtered. Users can't tell what threshold caused rejection or what score combination led to selection.

**Needed**:
- Column showing selection/rejection reason (e.g., "IQA below 0.2", "Best in cluster 5", "Duplicate of IMG_0142")
- Highlight which score(s) were decisive
- Filter by reason

---

### SIGHTING-043: Main app — Comparisons tab unclear purpose (6 comparisons, so what?)
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-30
**Persona**: UX Designer

**Problem Description**:
The Comparisons tab shows "6 comparisons performed" with Siamese/duplicate check results, but the user doesn't understand what actionable insight this provides. The tab exists for debugging but has no context or explanation.

**Needed**:
- Explanation of what comparisons are (tiebreakers between top candidates, duplicate detection)
- Context: which cluster/person the comparison affects
- Outcome: what decision was made based on the comparison
- Consider merging this into per-image detail rather than a standalone tab

---

### SIGHTING-042: Main app — People section shows non-people (false positive face clusters)
**Status**: OPEN
**Severity**: High
**Reported**: 2026-04-30
**Persona**: ML Engineer

**Problem Description**:
The People page shows entries that are clearly not people (e.g., patterns, objects detected as faces). Need to understand how these false positives arrive and provide a way to flag them.

**Investigation needed**:
- Are these false positive face detections (InsightFace SCRFD)?
- Or are they real faces that were clustered incorrectly?
- What det_score thresholds are being used?
- Should there be a "Not a Person" action (already exists in Face Management but not in People page)

---

### SIGHTING-041: Main app — People vs Faces pages: unclear distinction
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-30
**Persona**: UX Designer

**Problem Description**:
The app has both a "People" page and a "Faces" page (Face Management). The distinction between them is unclear to users.

**Current state**:
- **People**: Browse detected people (clustered identities), rename, merge, view photos
- **Faces**: Individual face management — assign borderline faces, fix mistakes, batch operations

**Needed**: Either merge these into one page with clear sections, or make the distinction obvious in navigation (e.g., "People" for browsing, "Face Corrections" for fixing).

---

### SIGHTING-040: Main app — Sub-Clusters page: images too large, low resolution, no bounding boxes
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-30
**Persona**: Frontend Developer

**Problem Description**:
The Sub-Clusters tab shows face-based sub-clusters within scene clusters, but the images are too large, low resolution, and don't show which face in the image caused it to be placed in a particular sub-cluster.

**Needed**:
- Smaller thumbnails (consistent sizing)
- Bounding box overlay showing which face is relevant
- Better resolution (or at least consistent quality)

---

### SIGHTING-039: Main app — Face browsing needs bounding boxes to show which face is meant
**Status**: OPEN
**Severity**: High
**Reported**: 2026-04-30
**Persona**: Frontend Developer

**Problem Description**:
When browsing faces (in People, Sub-Clusters, or any face-related view), the full image is shown without indicating which face in the image is being referenced. For images with multiple faces, this makes it impossible to understand the clustering.

**Needed**:
- Bounding box overlay on the relevant face
- Or face crop thumbnail alongside the full image
- Applied everywhere faces are displayed (People detail, Sub-Clusters, Face Management)

---

### SIGHTING-038: Main app — Face clustering results don't load in standalone Face Clustering App
**Status**: OPEN
**Severity**: High
**Reported**: 2026-04-30
**Persona**: Senior SW Engineer

**Problem Description**:
Pipeline exports face clustering artifacts to `results/{album}/face_clustering_{timestamp}/` but there's no easy way to load this in the standalone Face Clustering App. The deep-link mechanism (fc_export_dir) was implemented but:
1. The standalone app may not support loading from arbitrary paths via URL parameter
2. The export format may not match what the standalone app expects
3. Consider embedding the face clustering analysis UI directly inside the main app instead of requiring a separate app

**Options to investigate**:
1. Fix the deep-link: ensure standalone app can load from `?load_run=path`
2. Embed face clustering analysis tabs directly in the main app (preferred — single app experience)
3. Both: embed overview in main app, link to standalone for deep analysis

---

### SIGHTING-037: Main app — face_cluster_knn produces one giant cluster (all faces = 1 person)
**Status**: RESOLVED
**Severity**: Critical
**Reported**: 2026-04-30
**Persona**: ML Engineer / Senior SW Engineer

**Problem Description**:
After running the pipeline with `face_cluster_knn` method, the View Results page shows exactly 1 person containing all faces. The clustering algorithm is grouping all faces into a single cluster instead of separating identities.

**Symptoms**:
- View Results > People shows 1 person
- All faces assigned to the same cluster
- No fc_export_dir deep-link visible (suggesting export may not have run)

**Suspicion**:
Multiple possible causes:
1. **Old run data**: Previous run with blur_min=50.0 rejected all faces → all labels=-1 → one noise cluster. Fixed noise filtering, but user may still see old results.
2. **KNN graph too connected**: If K=5 + distance_threshold=0.35 creates one giant connected component across all identities, clustering produces one cluster. Need to verify embeddings are correct and diverse.
3. **Pipeline didn't complete**: If select_best or another step fails, the result may not be saved properly, showing stale data from a previous run.

**Steps to Reproduce**:
1. Start apps with `restart_apps.bat`
2. Select album, run pipeline with face_cluster_knn (default)
3. Check View Results > People — expect multiple people, see only 1

**Investigation needed**:
- Check pipeline run logs for `face_cluster_knn: N clusters` line
- Verify embeddings are not all identical (zero vectors, same vector)
- Check if pipeline completed or failed mid-run
- Test with known dataset where expected cluster count is known

---

### SIGHTING-036: Main app — fc_export_dir deep-link not appearing in View Results
**Status**: OPEN
**Severity**: High
**Reported**: 2026-04-30
**Persona**: Senior SW Engineer

**Problem Description**:
The "Open in Face Clustering App" deep-link does not appear in the View Results tab after running the pipeline with face_cluster_knn method. The full chain was implemented (context → DB → API → UI) but user does not see it.

**Symptoms**:
- No info box with "Open in Face Clustering App" link in View Results
- No export artifacts on disk

**Suspicion**:
The `_export_for_analysis` function only runs after successful clustering with core faces. If quality gating rejects all faces (blur_min bug, now fixed) or clustering produces no clusters, the export is skipped. Also the pipeline must complete successfully for results to be saved to DB — if select_best crashes, the result row may never be written with fc_export_dir.

**Steps to Reproduce**:
1. Run pipeline with face_cluster_knn + export_for_analysis checked
2. Check View Results tab for deep-link
3. Check `results/` directory for export artifacts

**Chain verification needed**:
- Does `_export_for_analysis` run? (check logs for "Exported face clustering artifacts")
- Does `pipeline_service.py` save `fc_export_dir` to DB?
- Does `result_service.py` return it in `list_results()`?
- Does `results.py` read `latest.get("fc_export_dir")`?

---

### SIGHTING-035: Main app — Merge Parameters controls cause page jump/tab collapse
**Status**: OPEN
**Severity**: Critical
**Reported**: 2026-04-30
**Persona**: Frontend Developer

**Problem Description**:
Modifying ANY Merge Parameters option (inside the "Merge Parameters" expander within "Advanced Configuration") causes the entire tab to minimize and the page to restart/jump. This is separate from SIGHTING-032 (general slider jump) — the merge params are specifically worse, possibly because they are in a nested expander rendered by `render_merge_params()` from `app/shared/merge_controls.py`.

**Symptoms**:
- Moving any merge parameter slider → tab minimizes, page jumps to top
- Makes merge parameter tuning completely unusable
- Worse than regular Advanced Configuration sliders

**Suspicion**:
1. **Nested expander issue**: "Merge Parameters" expander is inside "Advanced Configuration" expander, inside `@st.fragment`. Nested expanders may not preserve state correctly in fragments.
2. **Widget key prefix collisions**: `render_merge_params(key_prefix="fc_")` generates keys like `fc_merge_candidate_threshold`. If these conflict with face_clustering app's `rc_` prefix keys somehow (shared module), state could be corrupted.
3. **Too many widgets in fragment**: 15+ merge params + 15+ other params = 30+ widgets in one fragment. Fragment rerun with 30 widgets may cause visible DOM churn.
4. **`@st.fragment` + conditional rendering**: The merge params expander only appears when `fc_merge_enabled` checkbox is checked. Adding/removing a large block of widgets in a fragment may cause layout instability.

**Steps to Reproduce**:
1. Go to Run Pipeline tab
2. Open Advanced Configuration
3. Check "merge_enabled" checkbox
4. Open "Merge Parameters" expander
5. Move any slider — observe tab collapse

**Investigation plan**:
- Test if issue occurs without `@st.fragment` (full page rerun)
- Test with `st.form` instead of fragment for merge params section
- Check if nested expanders in fragments is a known Streamlit issue
- Profile fragment rerun time with merge params

---

### SIGHTING-034: Main app — Save Settings not working; needs DB-backed profiles
**Status**: PARTIALLY RESOLVED (ProfileStore added for face clustering params; full pipeline config profiles still needed)
**Severity**: High
**Reported**: 2026-04-30
**Persona**: Senior SW Engineer

**Problem Description**:
The "Save Settings" button in the pipeline runner either doesn't persist settings correctly or the UI doesn't reflect saved values on reload. User wants DB-backed profiles (like face_clustering app's `ProfileStore`) with ability to save/load multiple named presets.

**Symptoms**:
- Clicking "Save Settings" — unclear if it works
- No ability to name/manage multiple presets
- No preset selector dropdown

**Suspicion**:
Current implementation uses `client.save_user_config(user_id, ...)` which calls an API endpoint. The endpoint may not exist, may not persist correctly, or may not round-trip all config values. The face_clustering app uses `ProfileStore` backed by SQLite — this pattern should be reused.

**Investigation needed**:
- Verify the `save_user_config` / `get_user_config` API endpoints exist and work
- Check if all config values round-trip correctly (especially nested dicts like merge params)
- Design: should main app use same `ProfileStore` or its own config_profiles table?

---

### SIGHTING-033: Main app — irrelevant clustering parameters shown for face_cluster_knn method
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-30
**Persona**: Frontend Developer

**Problem Description**:
When `face_cluster_knn` is selected as the clustering method, the config dict still includes parameters from other methods (HDBSCAN, agglomerative, mutual_knn) with their default values. These get sent to the API and may confuse users or cause unexpected behavior.

**Symptoms**:
- Config dict always includes `cluster_selection_epsilon`, `pca_components`, `k`, `similarity_threshold` regardless of selected method
- These params are not used by face_cluster_knn but pollute the config

**Steps to Reproduce**:
1. Select face_cluster_knn method
2. Run pipeline
3. Check config dict in pipeline run — contains params from other methods

---

### SIGHTING-032: Main app UI — slider/control interaction causes page to jump/collapse
**Status**: OPEN (partially mitigated)
**Severity**: Critical
**Reported**: 2026-04-30
**Persona**: Frontend Developer

**Problem Description**:
In the main Album App pipeline runner, every time a slider is moved or a control is clicked inside the "Advanced Configuration" expander, the page jumps — the expander collapses or the view scrolls to a different level.

**Partial mitigation applied**:
- Added `@st.fragment` to isolate config UI reruns
- Cached `_load_user_settings()` to eliminate API latency on fragment reruns
- Fixed fc_K variable overwrite bug

**Remaining symptoms**:
- Merge Parameters controls still cause severe jumps (see SIGHTING-035)
- General Advanced Configuration sliders improved but occasional jumps remain

**Suspicion**:
Streamlit fragment reruns with nested expanders and many widgets cause DOM instability. May need `st.form` approach or sidebar layout.

**Steps to Reproduce**:
1. Start main app
2. Go to Results page, select an album
3. Open "Advanced Configuration" expander
4. Move any slider
5. Observe: expander may collapse / page may jump

---

### SIGHTING-031: Main app UX — pipeline runner buried in Results page, poor navigation
**Status**: OPEN
**Severity**: High
**Reported**: 2026-04-30
**Persona**: UI/UX Designer, Frontend Developer, Lead SW Engineer

**Problem Description**:
The main Album App has fundamental UX issues:
- "Run Pipeline" is located inside the "Results" page — unintuitive (you go to results to START a run?)
- Navigation doesn't follow user workflow (select album → configure → run → view results)
- Similar UX debt to what the face clustering app had before its rework

**Symptoms**:
- New users can't find how to run a pipeline
- Configuration and results are mixed in the same page
- No clear workflow progression

**Suspicion**:
Organic growth without UX planning. Needs a design review to restructure navigation around user workflows. Suggested approach: joint review between UI, frontend, and product roles.

**Steps to Reproduce**:
1. Start main app
2. Try to run a pipeline for an album
3. Notice you have to navigate to "Results" to find the pipeline runner

---

### SIGHTING-030: Exemplar recalculation after merge is incomplete — bridge nodes never discovered
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-30
**Persona**: ML Engineer

**Problem Description**:
After two clusters are merged, exemplar recalculation in `_merge_two_clusters` only considers the union of the two existing exemplar sets as candidates. It never evaluates non-exemplar nodes in the merged cluster. This means a node that would be an excellent bridge (close to a third cluster) is invisible to the exemplar gate if it was never an exemplar in its original small cluster.

**Symptoms**:
- In Austria24_4 recluster_6, C1 vs C10 fails Gate A by exactly 0.005 (exemplar_dist=0.575 vs threshold=0.570) in all 5 iterations. C1 grows from 135 → 138 → 140 → 143 but the exemplar distance to C10 never closes — because none of the newly added nodes (from C6, C12, C16) were ever exemplars, so they never enter the candidate pool.
- Generally: persistent near-miss pairs where the threshold "almost" passes across multiple iterations may indicate this blind spot.

**Suspicion**:
`_merge_two_clusters` lines 754–772: `combined_exemplars = list(set(exemplars_a + exemplars_b))`. This is a union of prior exemplars only. A proper re-exemplar pass should rank all nodes in the merged cluster by d10 and select the top N — the same logic used in the initial exemplar selection stage.

**Steps to Reproduce**:
1. Run clustering on Austria24_4, recluster_6
2. Inspect merge_log.json — find C1 vs C10 entries across iterations 1–5
3. Observe exemplar_dist=0.575 in all iterations despite C1 growing

**Resolution**:
Replaced the `combined_exemplars = exemplars_a + exemplars_b` shortcut in `_merge_two_clusters`
with `_ClusterStatHelper.select_exemplars(merged_nodes, ...)` — full d10 ranking + greedy
suppression over ALL nodes in the merged cluster. Uses the helper already present in `merge.py`.
Change is ~13 lines → 5 lines. Four unit tests added in `tests/face_clustering/test_merge.py`
(`ut_MergeTwoClusters`), all passing. Validation on Austria24_4 pending next recluster.

**Status**: RESOLVED
**Resolved**: 2026-04-30

---

### SIGHTING-029: Merge Analysis UI — iterations collapsed, hides repeated evaluations
**Status**: RESOLVED
**Severity**: Low
**Reported**: 2026-04-30
**Resolved**: 2026-04-30
**Persona**: Senior SW Engineer

**Problem Description**:
The Merge Analysis tab presents one row per cluster pair without separating by iteration. When the iterative merger re-evaluates the same pair in successive iterations (e.g., C1 vs C10 appears in 5 iterations with C1 growing 135→138→140→143), only the first-iteration entry is visible. This makes it appear the pair was only evaluated once, hiding the full decision history.

**Symptoms**:
- User sees C1(sz=135) vs C10 REJECT and concludes C1 was never updated after merging
- Iteration-by-iteration size growth of the winning cluster is invisible
- No way to see whether a rejection reason changed or persisted across iterations

**Steps to Reproduce**:
1. Open Merge Analysis tab for Austria24_4 / recluster_6
2. Find C1 vs C10 — shows size=135
3. Check merge_log.json directly — same pair appears in iterations 1–5 with sizes 135, 138, 140, 140, 143

**Design Notes for Fix**:
- Add iteration number as a visible column in the Merge Analysis table
- Allow filtering/grouping by iteration (e.g., iteration selector or expandable iteration sections)
- Or: show latest-iteration entry by default with a "show all iterations" expander per pair

**Resolution**:
- `MergeDecisionRow` gained `iteration: int` field.
- `_parse_merge_log` removes `seen_rejected` dedup — keeps ALL rejection entries across iterations.
- Added `_latest_per_pair()`, `_build_pair_history()`, `_build_iter_timeline()` helpers.
- `MergeAnalysisView` now carries `n_iterations`, `iter_timeline`, `all_rejection_rows`, `pair_history`.
- Default "Latest" view shows the last iteration entry per pair (fixes C1 showing size=135).
- New Iteration Timeline strip above the pair list shows what was merged at each step.
- "Iteration" selectbox (Latest / All / 1…N) added to gallery controls.
- Multi-iter badge (`N iters`) in pair header; history table in expander body.
- "Iterations run" metric added to summary.
- 13 unit tests in `tests/face_clustering/test_merge_iter_view.py`, all passing.

---

### SIGHTING-028: Label Verification tab UX regression — row images gone, per-row decisions gone
**Status**: OPEN
**Severity**: High
**Reported**: 2026-04-27
**Persona**: Senior SW Engineer

**Problem Description**:
The Label Verification tab was redesigned to use `st.dataframe` for performance, but this introduced two severe UX regressions that make the tab unusable for its core purpose (visually reviewing face pairs and assigning labels).

**Symptoms**:
1. **Images no longer visible per row** — face thumbnails for each cluster were removed from the table rows. The only way to see them is to click a row and scroll down to the detail panel below. This makes it impossible to browse and compare pairs efficiently.
2. **Per-row Merge/Reject/Ignore buttons are gone** — the table uses row selection + bulk action buttons. Users can no longer click a single inline button per row; they must select a row in the dataframe, scroll down, and click a button in a separate panel. The interaction flow is broken.

**Suspicion**:
Root cause is the switch from per-row `st.columns` rendering (with inline images + buttons) to `st.dataframe`. `st.dataframe` does not support embedded interactive widgets (buttons) or multi-image cells natively. The performance fix (avoiding 150+ widgets) and the UX requirement (inline images + buttons per row) are in direct conflict with the current approach.

**Steps to Reproduce**:
1. Open Label Verification tab
2. Load any dataset
3. Observe: table shows only text columns, no face thumbnails in rows
4. Observe: no Merge/Reject/Ignore buttons per row

**Design Notes for Fix**:
- The core tension: inline images + buttons per row → many widgets → slow. `st.dataframe` → fast → no inline widgets.
- Possible approaches to reconcile:
  a. Return to per-row rendering but eliminate `st.rerun()` from button handlers — let `@st.fragment` handle reruns naturally without calling `st.rerun()` at all. This was never actually tested.
  b. Hybrid: `st.dataframe` for the filter/sort/select UX, with a separate fixed-height image strip that shows thumbnails for the current page (rendered outside the dataframe).
  c. Accept that inline images are expensive and show a fixed number of rows (e.g., 10) with full per-row rendering, paginated tightly.
- Before fixing, benchmark approach (a) — removing `st.rerun()` from inside the fragment may be sufficient to get acceptable performance with per-row rendering.

**Resolution**:
(pending)

---

### SIGHTING-027: Merge decisions unreliable for small clusters — no statistical reliability gating
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-27
**Persona**: ML Engineer

**Problem Description**:
The merge pipeline evaluates all candidate pairs with the same fixed thresholds regardless of cluster size. Features like `p10_cross_dist`, `support_fraction`, and `diameter_expansion` are computed from `n_cross_pairs = size_a × size_b` face pairings. For small clusters (e.g., size 2 vs size 3 → 6 pairs), these statistics are highly noisy and unreliable. A p10 of 0.58 from 6 pairs is nearly meaningless; the same value from 400 pairs is a strong signal.

The current `ConservativeMerger` does not distinguish two fundamentally different rejection reasons:
1. **Truly far apart** — clusters are different people; hard reject, should not retry.
2. **Insufficient statistics** — clusters may be the same person but there are too few faces to be confident; soft reject, should retry after neighboring merges grow the clusters.

**Symptoms**:
- Visual inspection of cluster pairs in the Label Verification tab confirms `p10_cross_dist ≈ 0.60` is a reliable separator — but only for pairs where both clusters have enough faces for stable statistics.
- Small clusters (size 1–3) produce highly variable p10/support values; the merge pipeline treats them identically to large clusters.
- Post-merge reclusters have near-zero candidate pairs, suggesting the base merge stage was too conservative on small clusters that later grew.

**Observations**:
- `p10_cross_dist ≈ 0.60` is the empirical threshold separating merges from rejects across all inspected datasets.
- Statistical reliability (variance of p10) scales with `n_cross_pairs = size_a × size_b`. The ~10th observation (p10) requires at least 10 pairs to be meaningful; i.e., `n_cross_pairs >= ~20` for basic stability.
- The existing `ConservativeMerger` is already iterative (one merge per iteration, recomputes stats after each merge) — the infrastructure for multi-phase merging already exists.
- The support gate partially captures this (`required_support = max(size * frac, min_count)`) but doesn't prevent evaluation of unreliable statistics in the first place.

**Hypothesis**:
A two-phase merge would improve quality:
- **Phase 1** (tight + statistically reliable): merge only pairs where `n_cross_pairs >= 20` AND `p10 < ~0.40`. Grows clusters until no more high-confidence merges remain.
- **Phase 2** (borderline): re-evaluate all pairs — including Phase 1 soft-rejects — now with larger clusters providing stable statistics. Use `p10 < 0.60` or ML model score.

The `ConservativeMerger` already loops and recomputes per-cluster stats after each merge; adding a phase parameter and `n_cross_pairs` minimum gate is the minimal change needed.

**Steps to Reproduce**:
1. Load any canonical run in the Label Verification tab (e.g., Germany_12).
2. Sort pairs by cluster size (size_a × size_b ascending).
3. Observe that small-cluster pairs (n_cross_pairs < 10) show inconsistent p10 values for visually similar faces.
4. Compare against large-cluster pairs where p10 clearly separates same-person from different-person.

**Resolution**: (open)

---

### SIGHTING-026: Quality gate passes poor-quality faces — det_score unused as filter criterion
**Status**: RESOLVED — 2026-04-24
**Severity**: Medium
**Reported**: 2026-04-24
**Persona**: ML Engineer

**Problem Description**:
Poor-quality faces (e.g., face_0548 — partial, occluded, or borderline detections) were passing quality gating and entering the clustering pipeline. The InsightFace SCRFD detector provides a detection confidence score (`det_score`, range 0–1) for every detected face, already captured in `FaceRecord.det_score` and exported to `faces.csv`, but was never evaluated as a quality gate.

**Symptoms**:
- face_0548 (user-reported example) described as poor quality but not filtered out
- `QualityGater._evaluate_gates()` evaluated only: blur, pose_yaw, pose_pitch, area — `det_score` absent
- Faces with det_score < 0.6 visible in faces.csv for existing runs

**Root Cause**:
`det_score` gate was never added to `_evaluate_gates()` when spec-012 added the field to `FaceRecord`. The field was computed and persisted but the quality module was never updated to consume it.

**Resolution**:
- Added `det_score_min: Optional[float] = None` to `PipelineConfig` (default off for backward compat)
- Added `_add_det_score_gate()` to `QualityGater`; wired into `_evaluate_gates()` and `_top_k_verdict()`
- `"det_score"` is first in rejection priority order (most fundamental gate)
- Permissive pass when `face.det_score is None` (legacy data without det_score)
- Added `det_score_min` number input to Run tab UI (Stage 3 section)
- Added 6 unit tests covering all gate states (all pass)
- Files: `face_cluster/config.py`, `face_cluster/quality.py`, `app/face_clustering/tabs/run_tab.py`, `tests/face_clustering/test_quality_gating.py`

**Findings**:
- "Decisions computed then discarded" was the systemic cause — see LEARNINGS 2026-04-22 entry
- Recommended starting value for new runs: `det_score_min=0.7`
- Remaining candidate improvements (not implemented): eye-region blur, embedding norm gate, landmark geometry check

---

### SIGHTING-025: Apply + Remerge can silently overwrite an existing sibling run directory
**Status**: RESOLVED — 2026-04-23
**Severity**: Medium
**Reported**: 2026-04-22
**Persona**: Senior SW Engineer

**Problem Description**:
During investigation of `D:\sim-bench\results\Noa2_5_1\`, the directory `merge_remerge_1` was written at least twice — first as the product of "Apply + Remerge" on `base` (~8:51 PM), and again at 9:02 PM as the product of another Apply + Remerge on `merge_snap_1`. The first version was clobbered in place; its `pipeline_run.json`, `merge_log.json` (originally 41 KB, now `[]`) and intermediate state are gone. The user also has no visible warning when this happens.

**Symptoms**:
- Two consecutive sessions both produced `merge_remerge_1/` — the later one overwrote the earlier without prompting.
- `merge_log.json` shrank from ~41 KB of real per-pair decisions to `[]` (the later remerge found 0 candidates).
- `session.json` / `run_history_db` lose a node — the run graph is silently lossy.

**Suspicion**:
- The Apply + Remerge action names output directories by fixed convention (`merge_remerge_<n>`) without checking for existence or branching on conflict.
- `_invalidate_run_caches()` + overwrite-in-place are chosen over rename/suffix-bump.

**Desired behavior**:
1. Refuse to overwrite an existing run directory, or auto-rename with a `_2`, `_3`, ... suffix.
2. Show the user the final output path before writing.
3. Record both runs in the session graph so history stays lossless.

**Steps to Reproduce**:
1. Run Apply + Remerge from any base run → creates `merge_remerge_1/`.
2. From that run, do another manual merge / remerge action that would produce `merge_remerge_1` again.
3. Observe the original folder contents replaced with no prompt.

**Fix direction**:
- `session_manager` should allocate a unique output dir name before dispatching the action. Central naming helper used by all session actions.

---

### SIGHTING-024: No cluster provenance/history — unclear whether a large cluster came from base clustering or merging
**Status**: PARTIALLY RESOLVED
**Severity**: High
**Reported**: 2026-04-22
**Persona**: ML Engineer / End User

**Problem Description**:
In `D:\sim-bench\results\Noa2_5_1\merge_remerge_1`, a suspiciously large cluster was observed but there is no way to tell how it was formed — was it a single base-clustering output, the result of an auto-merge, a manual merge, or produced by a remerge pass? There is also no way to revert it.

**Symptoms**:
- Cluster appears to pool faces of multiple identities (suspected over-merge or incorrect base clustering).
- `merge_log.json` is effectively empty (2 bytes), so merge provenance is not captured in the run artifacts.
- User cannot answer: "at which stage did this cluster get this big?" (base → auto-merge → manual-merge → remerge).
- No per-cluster "undo" or split affordance in the UI.

**Suspicion**:
- Run artifacts snapshot only the final state. Intermediate cluster snapshots (post-base, post-auto-merge, post-manual-merge, post-remerge) are not persisted per run.
- `merge_log.json` writer may only append when merges happen in that specific stage, losing cross-stage history across `remerge` invocations.
- The UI shows `clusters_merged.csv` with no link back to parent cluster IDs or the merge decision that produced it.

**Desired behavior**:
1. **Provenance field per cluster**: every cluster row carries `origin ∈ {base, auto_merge, manual_merge, remerge}` plus parent cluster IDs and a reference into `merge_log.json`.
2. **Stage snapshots**: persist `clusters_stage_{base,auto_merge,manual_merge,remerge_N}.csv` so the UI can show a timeline.
3. **Split UI**: per-cluster "History" panel showing the chain of operations that built it, and a "Split back to parents" action (at least one level of undo) for manual and auto merges.
4. **Timeline view**: a run-level view listing stages, counts of clusters, and merges applied per stage.

**Steps to Reproduce**:
1. Open `D:\sim-bench\results\Noa2_5_1\merge_remerge_1` in the face clustering app.
2. Find the large cluster; observe that `merge_log.json` is empty and no stage snapshots exist.
3. Try to determine how the cluster was formed or undo it — not possible.

**Resolution** (spec 012, 2026-04-22, partial):
- `clusters.csv` now carries `origin` (`base`/`auto_merge`/`manual_merge`/`remerge`) and `parent_cluster_ids` columns.
- `clusters_stage_base.csv` snapshot written before merge overwrites `clusters.csv`.
- `manual_merge_snapshot.py` writes `origin="manual_merge"` with parent IDs.
- "Provenance" expandable panel added to Cluster Analysis tab.
- Remaining: split/undo UI and cross-run timeline view are deferred to spec 013.

**Fix direction**:
- Extend `face_cluster/export.py` (or stage writers) to emit stage snapshots + a `cluster_origin` column.
- Ensure `remerge()` appends to, rather than overwrites, `merge_log.json` and records the stage.
- Add a "Cluster History" expander in `app/face_clustering.py` and a split/undo action wired to stored parents.

---

### SIGHTING-023: Exemplars view truncates — need "Show all exemplars" option
**Status**: RESOLVED
**Severity**: Medium
**Reported**: 2026-04-22
**Persona**: Frontend Engineer

**Problem Description**:
When inspecting a cluster in the face clustering app (`app/face_clustering.py`), only a limited number of exemplar faces are rendered. For large or mixed clusters the user needs to see the full exemplar set to judge identity consistency and spot contaminants.

**Symptoms**:
- Cluster detail view shows a fixed, small number of exemplars (top-K).
- No toggle/button to expand to the full ranked exemplar list.
- Hard to audit large clusters (see also SIGHTING-024) because only a slice is visible.

**Desired behavior**:
- Add a "Show all exemplars" toggle / "Load more" button on each cluster card.
- Order by exemplar score (descending) and show score + face_id next to each thumbnail.
- Keep the default truncated view for performance, but make the full set reachable in one click.

**Steps to Reproduce**:
1. Open `D:\sim-bench\results\Noa2_5_1\merge_remerge_1`.
2. Select any cluster with many faces.
3. Observe capped exemplar grid with no way to expand.

**Fix direction**:
- In the cluster gallery component, add `show_all_exemplars` state per cluster; when true, iterate the full ranked exemplar list from the analysis view instead of slicing.

---

### SIGHTING-022: Quality gating opaque — poor-quality faces enter pipeline without visible criteria/thresholds
**Status**: RESOLVED
**Severity**: High
**Reported**: 2026-04-22
**Persona**: ML Engineer

**Problem Description**:
In `D:\sim-bench\results\Noa2_5_1\merge_remerge_1` (e.g. Cluster 8), clearly low-quality faces made it into clustering. There is no per-face breakdown of which quality criteria were evaluated, what thresholds were used, and which gate each face passed/failed, so it is impossible to diagnose why a bad face entered or tune thresholds accordingly.

**Symptoms**:
- Cluster 8 contains faces that a human would reject on sight (blur / pose / occlusion / size).
- `faces.csv` does not expose per-gate decisions or the thresholds in force for the run.
- The UI does not show, per face: blur score, pose (yaw/pitch/roll), size, landmark confidence, detector score, and the pass/fail verdict of each gate with threshold.

**Suspicion**:
- `face_cluster/quality.py` computes a verdict but does not persist the per-criterion values and thresholds alongside each face.
- Pipeline config (`configs/pipeline.yaml` quality section) is not snapshotted into the run directory in a discoverable way.
- Some gates may be effectively disabled (threshold too permissive) without surfacing this to the user.

**Desired behavior**:
1. For every face, persist every quality metric (blur, yaw, pitch, roll, size_px, det_score, landmark_conf, …) and a per-gate verdict with the threshold used, in `faces.csv` or a sidecar `quality_report.csv`.
2. Snapshot the active quality thresholds into the run directory (e.g. `quality_config.json`).
3. Add a "Quality report" panel per face in the app showing metric, threshold, and pass/fail for each gate; highlight faces that entered despite being close to a threshold.
4. Add a run-level summary: counts of faces rejected per gate, and counts of faces that passed by a thin margin.

**Steps to Reproduce**:
1. Open `merge_remerge_1`, inspect Cluster 8.
2. Observe obviously bad faces; then try to determine which quality criteria they passed and with what thresholds — not possible from current artifacts/UI.

**Fix direction**:
- Extend `face_cluster/quality.py` to return a structured `QualityReport` per face and write it to disk.
- Dump the quality config block into the run directory alongside `pipeline_run.json`.
- Add a per-face expander in `app/face_clustering.py` that renders the report.

**Resolution** (spec 012, 2026-04-22):
- `QualityVerdict` + `GateResult` dataclasses added to `face_cluster/types.py`.
- `QualityGater.select_core_set()` now returns per-face verdicts; each gate's value and pass/fail persisted to `faces.csv` as `quality_<gate>_value` / `quality_<gate>_pass` columns; `quality_rejection_reason` records the first failing gate name.
- `quality_config.json` written to every run directory with the exact thresholds in force.
- `quality_summary` (rejected-per-gate counts, near-threshold counts) merged into `pipeline_run.json`.
- "Quality Report" expandable panel added to Face Analysis tab; graceful N/A on legacy runs.

---

### SIGHTING-021: Merge Analysis shows too many pairs — no transitive reduction, impractical UX
**Status**: RESOLVED
**Severity**: High
**Reported**: 2026-04-19
**Persona**: ML Engineer / End User

**Problem Description**:
The Merge Analysis tab in the face clustering app presents ALL pairwise merge candidates for manual review. On a 753-face, 39-cluster dataset (Austria24_2), this produced **226 candidate pairs across 23 pages**. The user approved 33 and rejected 193 — a tedious session where only 1 rejection was meaningful (a cluster with no actual faces, which also raises a filtering concern).

**Symptoms**:
1. **No transitive reduction**: If user approves A+B and A+C, B+C is still shown as a separate pair. Since A,B,C will all end up in the same merged cluster, asking about B+C is redundant.
2. **Too many low-value pairs**: Most of the 193 rejections were obvious non-merges that the algorithm's multi-evidence criteria would have rejected anyway. Only near-misses (3/4 gates passing) are worth human review.
3. **Faceless cluster appeared as candidate**: At least one candidate cluster contained no recognizable faces. Unclear how it passed filtering. Could be a crop_manifest issue or quality gate issue.
4. **Iterative remerge not reducing workload**: The remerge pipeline (spec 007) is supposed to re-evaluate on post-merge state, but it crashed (SIGHTING-021a below) so the user never saw reduced candidates.

**Desired behavior**:
- **Transitive grouping**: Group merge candidates into connected components. If {A,B,C} are all proposed candidates, show ONE decision: "Merge clusters A, B, C?" instead of 3 separate pairs.
- **Auto-approve high-confidence**: Pairs where all 4 gates (exemplar, support, margin, diameter) pass should be auto-merged or shown as "recommended" with one-click bulk approve.
- **Show only near-misses for review**: Focus human attention on pairs that passed 3/4 gates — the borderline cases where human judgment matters.
- **Better ordering**: Show highest-confidence merges first, not in arbitrary order.

**Reproduction**: Run pipeline on D:\Austria24, open Merge Analysis tab, count pages.

**Fix direction**:
1. In `MergeAnalysisView.compute()`, group candidates by connected component (union-find on proposed pairs). Present component-level decisions instead of pair-level.
2. Add a "Smart Approve" mode: auto-approve all 4/4-gate-pass pairs, show 3/4-gate-pass pairs for review.
3. Investigate faceless cluster — check crop_manifest and quality gate for empty/corrupt entries.

**Resolution** (2026-04-20):
- `face_cluster/merge.py`: `CandidateGroup` + `group_merge_candidates()` — pure algorithm, union-find grouping, cohesion classification (pipeline-ready interface for future integration).
- `face_cluster/analysis_views.py`: `MergeGroup` wrapper, `_build_merge_groups()`, `MergeAnalysisView` extended with `merge_groups`, `n_auto_approve`, `n_review`, `n_auto_reject`.
- `app/face_clustering.py`: Group gallery with per-group expand, Smart Approve button, group/flat toggle, smart pre-fill on load.
- Cohesion promotion: groups with >= 80% cohesion and min_gates >= 3 promoted to auto_approve even if not all pairs are 4/4.
- 12 new unit tests, all 106 face_clustering tests pass.
- Items 1 and 2 implemented. Item 3 (faceless cluster investigation) tracked separately as needed.

---

### SIGHTING-021a: Remerge pipeline crashes with KeyError in merge stage
**Status**: IN PROGRESS
**Severity**: Critical
**Reported**: 2026-04-19
**Persona**: Senior SW Engineer

**Problem Description**:
Clicking "Apply Approved Merges" triggers `save_manual_merge_snapshot()` + `PipelineConfig.remerge()`. The remerge pipeline crashes in the merge stage with `KeyError: <cluster_id>`.

**Root Cause Identified**:
Two bugs in `_load_source_remerge()`:
1. (Fixed 2026-04-18) `cluster_stats={}` — empty dict passed to `ClusterResult`. Merge stage accesses `cluster_stats[cluster_id]` → `KeyError`. Fixed by computing stats from distance matrix.
2. (Fixed 2026-04-18) `merge.py` used `cluster_stats[cluster_id_a]` — changed to `.get(cluster_id_a, {})` for defense.

**Why user still sees the error**: Streamlit caches imported modules in-process. The user must **restart the Streamlit app** (`Ctrl-C` and relaunch) for code changes to take effect. The `.pyc` cache was also stale (cleared).

**Verification**:
- Log confirms: `results/merge_remerge_1/logs/run_20260418_235733.log` — "Proposed 30 merge candidates" then crash.
- Traceback shows the NEW `.get()` source text but EXECUTES old `[]` bytecode (Python shows current file content in tracebacks, not what was compiled).
- Tests pass: `test_pipeline_remerge.py` (8 tests) all green after the fix.

**Steps to verify fix**: Restart Streamlit, re-run Apply Approved Merges on Austria24_2.

---

### SIGHTING-020: test_heuristic_pose_never_gates conflicts with intentional quality.py change
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-18
**Persona**: Senior SW Engineer / ML Engineer

**Problem Description**:
`test_quality_gating.py::ut_QualityGater::test_heuristic_pose_never_gates` creates a face with pose=(90, 85, 0) and asserts it passes quality gating when `use_pose_estimation=False`. The test's intent: InsightFace heuristic landmark-based pose values are unreliable (claim: produce 50-85° pitch for frontal faces) and must not gate faces.

However, `quality.py:215` now hardcodes `apply_pose_angles = True` with the comment "Pose angles come from InsightFace's 1k3d68 model — reliable for gating." This was an intentional design change. The result: the test fails because pose IS applied.

**Symptoms**:
```
AssertionError: Heuristic pose must not gate faces
assert 0 in []
```

**Suspicion**:
Two conflicting design intents:
1. Test author: InsightFace heuristic pose inflates pitch (50-85° for frontal) → unreliable → don't gate
2. quality.py change author: InsightFace 1k3d68 is reliable enough for gating → always gate

The real-world evidence: person_2's test images have InsightFace poses (roll=35.8°, yaw=-30.3°) that caused them to be quality-gated. Whether these are genuine tilts or heuristic artifacts is unclear.

**Steps to Reproduce**: `pytest tests/face_clustering/test_quality_gating.py::ut_QualityGater::test_heuristic_pose_never_gates`

**Resolution needed**: Design decision — should InsightFace 1k3d68 pose values be used for quality gating when `use_pose_estimation=False`?

---

### SIGHTING-019: Manual merge approval is one-shot — no iterative re-evaluation
**Status**: RESOLVED
**Severity**: High
**Reported**: 2026-04-17
**Resolved**: 2026-04-17
**Persona**: ML Engineer / Senior SW Engineer

**Problem Description**:
After clicking "Apply Approved Merges", the app applies the user's decisions in one shot and stops. It never re-evaluates candidates on the newly merged clusters. This means transitive merges — where cluster AB (result of merging A+B) is now close enough to merge with C — are never surfaced. The user only gets one round of review, regardless of how many more merges would become apparent after the first round.

The `ConservativeMerger` handles this correctly (iterative inner loop at `merge.py:109`), but `apply_manual_merges` is a one-shot union-find with no follow-up candidate evaluation. The Merge Analysis tab also never re-computes candidates on `st.session_state.merge_approval_result`.

**Symptoms**:
- Clusters that should have been merged are never shown as candidates because their `min_exemplar_dist` only drops below `merge_candidate_threshold` after another cluster is merged first
- Pairs don't appear in Near Misses because they were never proposed — exemplar distance is above `merge_candidate_threshold` (default 0.45) before the first-round merges happen
- User must do a full Recluster with relaxed `merge_candidate_threshold` to see additional candidates, losing their manual labels in the process

**Suspicion**:
The fix requires: after "Apply Approved Merges", re-compute `MergeAnalysisView` on the post-merge `ClusterResult` (using the same distance matrix) and present a fresh round of candidates for review. This loop should repeat until no new candidates are proposed.

**Steps to Reproduce**:
1. Run pipeline, open Merge Analysis tab
2. Approve a set of merges and click "Apply Approved Merges"
3. Notice that no new candidates are offered — even if the merged clusters are now close to additional clusters

**Fix direction**:
Add a "Re-evaluate candidates" button in the Merge Analysis tab (or make "Apply Approved Merges" automatically trigger a new candidate evaluation round). Re-run `MergeAnalysisView.compute()` on `st.session_state.merge_approval_result` using the original distance matrix. Loop until stable.

**Resolution** (2026-04-17):
Implemented spec 007 (config-driven pipeline + iterative manual merge). "Apply Approved Merges" now:
1. Calls `save_manual_merge_snapshot()` to write a self-contained snapshot of the current merge state
2. Runs `PipelineConfig.remerge(snapshot_dir, ...)` in an `_AsyncState` background thread
3. The remerge pipeline re-runs ConservativeMerger on the snapshot clusters, discovering transitive merge candidates
4. On completion, the Merge Analysis tab reloads fresh candidates from the new result
This fully replaces the old one-shot `apply_manual_merges` call.

---

### SIGHTING-018: Manual merge result not visible in Clusters (Merged) tab
**Status**: RESOLVED
**Severity**: High
**Reported**: 2026-04-14
**Persona**: Senior SW Engineer

**Problem Description**:
After clicking "Apply Approved Merges" in the Merge Analysis tab, the resulting `ClusterResult` is stored only in `st.session_state.merge_approval_result`. It is never routed to the Clusters (Merged) tab, so the user cannot browse the merged clusters with face images. "Save Decisions" writes `merge_decisions.json` to disk but nothing reads it back to re-apply the merges — the file is currently inert.

**Symptoms**:
- Clicking "Apply Approved Merges" shows only a cluster size table (no face images) on the Merge Analysis tab
- Clusters (Merged) tab still shows the heuristic merge result, not the manually approved one
- Page refresh loses the applied result entirely
- No path exists to visually browse manually-merged clusters

**Suspicion**:
The Clusters (Merged) tab reads from `result.merged_cluster_result` (loaded from disk). The manual result lives only in session state and is never written to disk or passed to that tab's rendering logic.

**Fix direction**:
Wire `st.session_state.merge_approval_result` into the Clusters (Merged) tab so it takes precedence over `result.merged_cluster_result` when present. Show a banner indicating the displayed result is the manually approved version. Optionally persist by writing the result to disk on "Save Decisions".

**Steps to Reproduce**:
1. Load a run with merge results in Merge Analysis tab
2. Approve some merge pairs and click "Apply Approved Merges"
3. Navigate to Clusters (Merged) tab — heuristic result still shown, not manual result

---

### SIGHTING-017: Embed cache tied to output_dir -- missed on every new run
**Status**: OPEN
**Severity**: Medium
**Reported**: 2026-04-14
**Persona**: Senior SW Engineer

**Problem Description**:
The embed cache (InsightFace detection + 512-d ArcFace embeddings) is stored at `{output_dir}/.embed_cache/`. Since `output_dir` changes per experiment run, the cache is never reused -- embedding re-runs from scratch every time even when the source images are identical.

**Symptoms**:
- Every new run with a different output directory repeats the full embed stage (~minutes for large albums)
- Cache only hits if the user manually re-enters the exact same output directory

**Suspicion**:
Cache location should be keyed off the **image directory** (which is stable across runs), not the output directory (which changes per experiment). Options: `{image_dir}/.face_embed_cache/`, or a shared location like `~/.sim_bench/embed_cache/{fingerprint}/`.

**Steps to Reproduce**:
1. Run pipeline with image_dir=`D:\photos`, output_dir=`results\run_001`
2. Run pipeline again with same image_dir, output_dir=`results\run_002`
3. Observe embed stage runs again despite identical source images

**Resolution**:
(pending)

---

### SIGHTING-016: exemplar_face_ids in clusters.csv are core-set indices, not face_ids
**Status**: RESOLVED
**Severity**: Critical
**Reported**: 2026-04-08
**Persona**: Senior SW Engineer

**Problem Description**:
`clusters.csv` writes `exemplar_face_ids` as raw values from `cluster_result.exemplars`, which are graph-local node indices (0..n_core-1). The export function correctly remaps cluster membership through `core_indices` (lines 52-62) but does NOT remap exemplar indices (line 94/99). This means the exemplar_face_ids column contains meaningless numbers that happen to look like face_ids.

**Symptoms**:
- Cluster Analysis tab shows exemplar crops that don't belong to the cluster
- Cluster 5 in Germany_8: actual members are face_id 47, 458. Exemplars in CSV: 26, 292 (which are core-set indices, not face_ids)
- Confirmed across all clusters in the run: `written_in_cluster? False` for 8/10 tested clusters

**Suspicion**:
`export.py` line 94: `exemplar_ids = cluster_result.exemplars.get(cluster_id, [])` — these are graph-local indices. Line 99: `json.dumps(exemplar_ids)` — writes them without mapping through `core_indices` then to `face.face_id`.

**Steps to Reproduce**:
1. Run pipeline with K=15 on Google_Germany (output: results/Germany_8)
2. Open clusters.csv, look at cluster 5: exemplar_face_ids = [26, 292]
3. Open faces.csv, filter cluster_id=5: actual members are face_id 47, 458
4. Check: core_faces[26].face_id = 47, core_faces[292].face_id = 458 — confirms index-space mismatch

**Root cause**:
Same class of bug as SIGHTING-015. The `cluster_result_for_export` snapshot is in graph-local coordinates. Export remaps the cluster membership mapping but not the exemplar list.

### SIGHTING-015: Live-run clusters contain random faces — graph-local index not remapped to face-list index
**Status**: RESOLVED
**Severity**: Critical — all live-run cluster assignments are wrong
**Reported**: 2026-04-07
**Persona**: Senior SW Engineer

**Problem Description**:
When running the pipeline from the app (not loading from history), `cluster_result.clusters` maps cluster_id to graph-local node indices (0..n_core-1) instead of indices into the full `faces` list. The app and all analysis views (`ClusterView`, `FaceView`, `ClusterDebugView`) treat these as face-list indices, causing every cluster to display the wrong faces.

**Symptoms**:
- Cluster 6 (user-reported example): shows face_0292 and face_0026 with distance 0.96 — impossible given threshold 0.35
- Face Analysis tab shows neighbors from wrong clusters
- Cluster metrics (diameter, distances) are computed on wrong faces
- Bug only affects live runs; history loads are correct because `loader.py` remaps correctly

**Root Cause**:
`ConnectedComponentsClusterer.cluster()` stores graph-node indices in `clusters` dict. `export.py` converts via `core_indices[graph_node]` for CSV output (correct). `loader.py` rebuilds from CSV (correct). But `pipeline.py` returns the raw `ClusterResult` to the app without converting — the two code paths (live vs loaded) produce different index semantics.

**Fix**:
In `pipeline.py`, after exemplar selection (which needs graph-local indices for the distance matrix) and before export, remap:
- `cluster_result.clusters`: `core_indices[node]` for each node
- `cluster_result.exemplars`: same remapping
- `cluster_result.labels`: rebuild as full-length array indexed by face-list position

Export receives a separate copy with raw indices since it does its own `core_indices` mapping.

**Reproduction**:
1. Run pipeline from app (not history load)
2. Open Cluster Analysis for any cluster
3. Check if face crops match — they won't (random faces from other identities)

**Verification**:
After fix, `cluster_result.clusters[cid]` contains face-list indices matching what `loader.py` produces. Both live-run and history-load paths now use the same index convention.

---

### SIGHTING-014: ModuleNotFoundError face_cluster in Streamlit despite venv active [CLOSED]
**Status**: CLOSED
**Severity**: High — blocks all app usage
**Reported**: 2026-04-04
**Persona**: Senior SW Engineer

**Problem Description**:
`streamlit run app/face_clustering.py` raises `ModuleNotFoundError: No module named 'face_cluster'` even with the venv activated. `python -c "import face_cluster"` succeeds from the project root.

**Root Cause**:
The editable install finder (`__editable___sim_bench_0_1_0_finder.py`) was generated when `face_cluster/` did not yet exist (or `pip install -e .` was not re-run after `face_cluster/` was added). Its `MAPPING` only contains `{'sim_bench': '...'}`. `face_cluster` is absent.

`python` from the project root works because Python adds the current working directory to `sys.path`. Streamlit adds the script directory (`app/`) to `sys.path`, not the project root — so `face_cluster` is not found.

**Fix**:
1. Add `face_cluster` explicitly to `setup.cfg` `packages` so it survives future `find:` misses
2. Re-run `pip install -e .` to regenerate the editable finder with updated MAPPING
3. Add post-install check to CI / dev setup docs

**Resolution**:
`setup.cfg` updated to list packages explicitly; `pip install -e .` re-run; CLAUDE.md updated with rule: re-run `pip install -e .` whenever a new top-level package directory is added.

---

### SIGHTING-013: App Crashes on Cluster Analysis — crop_manifest Format Assumption Wrong [CLOSED]
**Status**: CLOSED
**Severity**: High
**Reported**: 2026-04-04
**Persona**: Senior SW Engineer

**Problem Description**:
`_crop_for_face()` in `app/face_clustering.py` called `entry.get("crop_path", "")` on the manifest entry, assuming the format was `{face_id: {"crop_path": "..."}}`. The actual format written by `face_cluster/crops.py` is `{face_id: "relative/path/string"}`. This caused `AttributeError: 'str' object has no attribute 'get'` on every render of the Cluster Analysis and Face Analysis tabs.

**Symptoms**:
- App crashed with `AttributeError` immediately on switching to Cluster Analysis after a run
- Traceback pointed to `_crop_for_face` → `entry.get("crop_path", "")`

**Root Cause**:
`_crop_for_face` was written by assuming the manifest schema without reading `face_cluster/crops.py`. The two modules had an implicit, undocumented contract. No test exercised the actual read path from manifest → PIL Image.

**Resolution**:
- Fixed `_crop_for_face`: `return _load_crop(str(output_dir / entry))`
- Fixed same assumption in `_load_result_from_dir` (History tab)
- Added `test_crop_manifest_format_is_flat_string` regression test — asserts entry is `str`, resolves to existing file
- 19/19 tests passing

---

### SIGHTING-012: face_id Not Globally Unique — Crops Overwrite, Browse Shows Wrong Images [CLOSED]
**Status**: CLOSED
**Resolved**: 2026-04-03
**Severity**: Critical
**Reported**: 2026-04-03
**Persona**: Senior SW Engineer

**Problem Description**:
`face_id` resets to 0 on every call to `InsightFaceEmbedder.detect_and_embed()`. The pipeline calls this method once per image. Face IDs are therefore only unique within a single image — not across the run. With 1230 images the maximum face_id equals the maximum number of faces detected in any single image (11 in Google_Germany). Result: 1103 faces share only 12 unique IDs, crops overwrite each other, and the cluster browser shows the same 12 images across all 125 clusters.

**Symptoms**:
- `crop_manifest.json` has 12 entries for a 1230-image album
- `faces.csv` has 1103 rows but `face_id` only ranges 0–11
- Cluster browser shows repetitive images (same 12 crops across all clusters)
- `face_id` value counts are heavily skewed: face_id=0 appears 543 times

**Root Cause**:
`face_id_counter = 0` is declared as a local variable inside `detect_and_embed()` in `face_cluster/embedding.py:70`. It resets to 0 on every invocation. The pipeline at `face_cluster/pipeline.py:188` calls `embedder.detect_and_embed([str(img_path)])` once per image in a loop.

**Why E2E Test Didn't Catch It**:
- Test data is 9 solo-portrait images (1 face per image) — all face_ids=0
- Clustering uses list index, not face_id, so clusters are correct
- Purity/completeness tests use `image_path` for identity lookup, not face_id
- No test asserts face_id uniqueness

**Fix**:
In `face_cluster/pipeline.py`, after the embed loop, reassign face_ids sequentially:
```python
for new_id, face in enumerate(faces):
    face.face_id = new_id
```
Add a test asserting `len({f.face_id for f in result.faces}) == len(result.faces)`.

**Resolution**: Fixed in `face_cluster/pipeline.py` — after embed loop, reassign face_ids sequentially with `for new_id, face in enumerate(faces): face.face_id = new_id`. Added `test_face_ids_are_globally_unique` regression test in `tests/face_clustering/test_pipeline_e2e.py`. 24/24 tests passing.

**Steps to Reproduce**:
1. Run `FaceClusteringPipeline` on any album with more than 1 image
2. Check `faces.csv` — face_id column has repeated values

---

### SIGHTING-011: Playwright E2E Tests Connect to Wrong Port [RESOLVED]
**Status**: ✅ RESOLVED
**Severity**: Low
**Reported**: 2026-04-02
**Persona**: Senior SW Engineer

**Problem Description**: Playwright tests hardcode `http://localhost:8501` but Streamlit picks the next free port on each launch. When another Streamlit session is already running (or port 8501 is in use), the app starts on 8502 and tests fail with `ERR_CONNECTION_REFUSED`.

**Symptoms**: `playwright._impl._errors.Error: Page.goto: net::ERR_CONNECTION_REFUSED at http://localhost:8501/`

**Suspicion**: Hardcoded `APP_URL = "http://localhost:8501"` in `tests/face_clustering/test_streamlit_e2e.py`.

**Steps to Reproduce**: Start any Streamlit app on 8501, then run `pytest tests/face_clustering/test_streamlit_e2e.py -m e2e`.

**Resolution**: Fixed — `APP_PORT = 8502` updated. Long-term: make configurable via `--base-url` or env var `STREAMLIT_TEST_PORT`.

---

### SIGHTING-010: Empty clusters.csv — Core Index Mapping Bug in export.py [RESOLVED]
**Status**: ✅ RESOLVED
**Severity**: Critical
**Reported**: 2026-04-02
**Resolved**: 2026-04-07 (SIGHTING-015 fix)
**Persona**: Senior SW Engineer

**Problem Description**: Running the pipeline on `D:\Google_Germany` produces an empty `clusters.csv`. Even when clustering succeeds, all faces in `faces.csv` show `cluster_id = -1`.

**Root Cause Identified**: `cluster_result.clusters` stores **graph-node indices** (0 to n_core-1), but `export.py` maps them directly against the full `faces` list index. When not all faces pass quality gating, `core_indices = [3, 7, 11, ...]` — graph node 0 corresponds to `faces[3]`, not `faces[0]`. The export uses `face_to_cluster.get(i, -1)` where `i` is the full-list index, so all real cluster assignments are missed.

**Why E2E test passed**: The test used `blur_min=10.0`, causing all/nearly-all faces to be core, making `core_indices ≈ [0,1,2,...]`. Graph node index i == face list index i by coincidence. The bug was invisible.

**Steps to Reproduce**: Run pipeline on any dataset where quality gating rejects some faces (default `blur_min=50.0`). Check clusters.csv — empty despite valid clustering output in logs.

**Fix**: Pass `core_indices` to `export_results()`. Map graph node index `g` → `core_indices[g]` → full face list index.

---

### SIGHTING-009: CLI Script Crashes on Windows with Unicode Progress Bar [RESOLVED]
**Status**: ✅ RESOLVED
**Severity**: High
**Reported**: 2026-04-02
**Persona**: Senior SW Engineer

**Problem Description**: `scripts/run_face_clustering.py` crashes immediately at the discover stage with `'charmap' codec can't encode characters in position 15-34`.

**Root Cause**: `on_progress()` in the script uses `█` (U+2588) and `░` (U+2591) for a progress bar. Windows console uses `cp1252` (charmap) encoding by default, which cannot encode these Unicode block characters. The exception propagates into the `try/except` block inside `pipeline.run()`, which wraps it as `PipelineStageError("discover", ...)`.

**Steps to Reproduce**: `python scripts/run_face_clustering.py --images test_data/face_clustering/source_images --output results/test` on Windows.

**Fix**: Replace Unicode block chars with ASCII `#` and `-` in the progress bar.

---

### SIGHTING-008: Face Clustering Has No Cohesive Pipeline — Collection of Disconnected Scripts [IN PROGRESS]
**Status**: 🟡 IN PROGRESS — core implementation complete (17/17 tests pass), Playwright E2E on D:\Google_Germany pending
**Severity**: Critical
**Reported**: 2026-04-01
**Persona**: Senior SW Engineer + ML Engineer

**Problem Description**:
The face clustering subsystem is a collection of scripts that cannot be driven as a unified pipeline. The user cannot point at a directory of images and get clusters out end-to-end without manually chaining disconnected scripts. The Streamlit app has no A-to-Z run capability. There is no tested path from raw images → clusters that is guaranteed to work. The immediate trigger was `export_clustering_data.py` failing with `core=0, holdout=1094` (see Immediate Failure below).

**Symptoms**:
1. `scripts/export_clustering_data.py` requires PRE-EXTRACTED embeddings as input; there is no single entrypoint that accepts an image directory
2. Quality gating silently rejects ALL faces when SixDRepNet unavailable and landmark-based pose thresholds are strict — no fallback, no warning to user
3. `face_cluster/crops.py` and `face_cluster/export.py` referenced in RECOVERY_PLAN.md as required stages do NOT EXIST
4. No `face_cluster/pipeline.py` — no `FaceClusteringPipeline` class with a clean `run(image_dir, output_dir)` API
5. Streamlit apps (`face_clustering_labeling.py`, `face_clustering_debug/`) are read-only viewers with no ability to trigger the pipeline or see live progress
6. Zero A-to-Z tests covering the full detect → embed → quality-gate → cluster → export cycle on real test images
7. Immediate failure log:
   ```
   Computed pose for 0/1094 faces   ← SixDRepNet not available
   Quality gating results: core=0, holdout=1094
   Export failed: No faces passed quality gating!
   ```

**Immediate Failure Root Cause**:
`export_clustering_data.py --embeddings results/Google_Germany_FULL/embeddings.npy`:
- SixDRepNet not available → pose estimation returns 0 results for all 1094 faces
- Landmark-based heuristic poses already stored in FaceRecord; strict thresholds (`yaw_max=30°`, `pitch_max=25°`) filter out all faces in this large, varied dataset
- No fallback when external pose estimator unavailable: quality gate should gracefully degrade to blur+area only
- `blur_min=50.0` may also be too strict for faces loaded via the pre-computed embeddings path

**Structural Root Cause**:
`RECOVERY_PLAN.md` defines the correct architecture but it has NOT been implemented. Specifically missing:
- `face_cluster/crops.py` (Stage 3 in spec)
- `face_cluster/export.py` (Stage 5 in spec)
- `face_cluster/pipeline.py` (orchestrator with clean API)
- Tests in `tests/face_clustering/` for each stage

**Steps to Reproduce**:
```bash
python scripts/export_clustering_data.py \
  --embeddings results/Google_Germany_FULL/embeddings.npy \
  --output results/Google_Germany_FULL/clustering_export
# → Export failed: No faces passed quality gating!
```

**Resolution**:
See plan below — full re-implementation of face_cluster as cohesive sub-package.

**Findings**:
(to be filled after resolution)

---

### SIGHTING-007: Ground Truth Face Crop Mapping Mismatch [OPEN]
**Status**: 🔴 OPEN
**Severity**: Critical
**Reported**: 2026-03-31
**Persona**: ML/Testing Team

**Problem Description**:
The ground truth face crops in `test_data/face_crops_ground_truth/` do not correspond to the faces detected at the specified indices in `test_data/ground_truth_mapping.csv`. This breaks the full pipeline test and makes ground truth data unreliable for validation.

**Symptoms**:
1. **Full pipeline test fails with very low embedding similarity**:
   - Expected: >0.95 similarity between pipeline and ground truth embeddings
   - Actual: Many faces show <0.3 similarity, some negative
   - Examples: Face 558: -0.002, Face 557: 0.015, Face 546: 0.295

2. **Distance matrix correlation near zero**:
   - Expected: >0.90 correlation between pipeline and ground truth distance matrices
   - Actual: 0.0064 correlation (essentially random - no relationship)

3. **Visual verification confirms wrong faces**:
   ```
   Face 545: similarity 0.715 (moderate - possible match)
   Face 546: similarity 0.295 (low - wrong face)
   Face 550: similarity 0.612 (moderate)
   Face 551: similarity 0.623 (moderate)
   Face 557: similarity 0.015 (very low - completely different face)
   Face 558: similarity -0.002 (negative - completely different person)
   Face 562: similarity -0.012 (negative - completely different person)
   Face 569: similarity -0.027 (negative - completely different person)
   Face 573: similarity -0.003 (negative - completely different person)
   Face 580: similarity 0.670 (moderate - borderline)
   Face 584: similarity 0.393 (low - possibly wrong)
   Face 587: similarity 0.005 (very low - wrong face)
   Face 589: similarity 0.745 (moderate - borderline)
   Face 634: similarity 0.102 (very low - wrong face)
   Face 637: similarity 0.075 (very low - wrong face)
   ```

4. **Test results**:
   - ✓ `test_pipeline_extracts_all_faces`: PASSED (15/15 faces extracted with HEIC support)
   - ✗ `test_pipeline_embeddings_match_ground_truth`: FAILED (15/15 faces mismatched)
   - ✗ `test_pipeline_preserves_identity_structure`: FAILED (45 distance violations)
   - ✗ `test_distance_matrix_correlation`: FAILED (correlation 0.0064 instead of >0.90)

**Suspicion**:
1. **Different face detection run**: Ground truth crops may have been extracted from a different face detection run with different results (missed/extra faces causing index shift)

2. **Face ordering mismatch**: Mapping CSV may assume one ordering (e.g., confidence), but crops were created with different ordering or detection parameters

3. **Manual intervention**: Crops may have been manually created/edited/renamed without updating mapping CSV

4. **Source image version mismatch**: Source images in `test_data/source_images_ground_truth/` may differ from images used to create crops (different EXIF, different resolution, etc.)

5. **Database extraction bug**: The script (`scripts/query_face_lineage.py`) that created `ground_truth_mapping.csv` from database may have had a bug in index assignment

6. **SIGHTING-006 related**: Similar filename offset bug as SIGHTING-006 may have occurred during ground truth creation

**Steps to Reproduce**:
1. Run diagnostic script:
   ```bash
   python scripts/verify_face_index_mapping.py
   ```
   This creates side-by-side visual comparisons in `test_data/face_index_verification/`

2. Check visual comparisons - compare detected crops (left) vs ground truth crops (right)
   - Many show completely different faces or different orientations

3. Run full pipeline test:
   ```bash
   python -m pytest tests/test_face_pipeline_full.py -v -s
   ```
   - First test passes (15/15 faces extracted successfully with HEIC support)
   - Remaining 3 tests fail due to embedding mismatch

**Evidence Files**:
- `HEIC_AND_FACE_ORDERING_SUMMARY.md` - Full analysis and implementation summary
- `scripts/verify_face_index_mapping.py` - Diagnostic tool (creates visual comparisons)
- `test_data/face_index_verification/` - Visual comparisons (15 comparison images)
- `tests/test_face_pipeline_full.py` - Failing test suite
- `test_data/ground_truth_mapping.csv` - Suspect mapping file

**Impact**:

**BLOCKS**:
- Full pipeline end-to-end validation (cannot verify detect → align → embed pipeline works correctly)
- Ground truth expansion (cannot add more faces with confidence in mapping accuracy)
- Face ordering validation (cannot verify reading_order vs confidence_order produces correct results)
- Regression testing for face pipeline changes

**STILL WORKING**:
- ✅ Isolated crop test (`test_face_embeddings_ground_truth.py`) - All tests pass
- ✅ HEIC loading - All 15/15 faces extract successfully from HEIC files
- ✅ Face ordering utilities - Created and ready to use (`sim_bench/utils/face_ordering.py`)

**Resolution Options**:

**Option 1: Regenerate Ground Truth** (RECOMMENDED - cleanest solution)
1. Choose ordering convention: `reading_order` (user-requested, spatially intuitive) or `detection_order` (backward compatible)
2. Run face detection on all 15 source images with chosen ordering
3. Save aligned crops with deterministic filenames based on `(image_name, face_index)`
4. Manually label person identities (4 people, 15 faces)
5. Generate new `ground_truth_mapping.csv` with verified indices
6. Run diagnostic script to verify correspondence before committing
7. Document which ordering was used and creation timestamp

**Option 2: Reverse-Engineer Mapping** (preserves existing labels but risky)
1. For each of 15 ground truth crops, extract embedding
2. For each source image, detect all faces, extract all face embeddings
3. Find best match using cosine similarity (require threshold >0.95 to avoid ambiguity)
4. Update `ground_truth_mapping.csv` with discovered indices
5. Verify no ambiguous matches (multiple faces with high similarity)
6. Run full diagnostic to confirm correspondence

**Option 3: Investigate Original Creation Method** (forensic approach)
1. Check database `people.face_instances` for original creation metadata
2. Review `scripts/query_face_lineage.py` and `scripts/verify_ground_truth_traceability.py` for export logic
3. Check git history for when crops were created and what script was used
4. Determine if there's a systematic bug in database export or crop creation
5. Fix bug and regenerate if found

**Option 4: Manual Verification** (labor-intensive but thorough)
1. For each of 15 faces, manually open source image
2. Visually identify which detected face corresponds to ground truth crop
3. Update mapping CSV with correct indices
4. Re-run tests to verify

**Recommended Approach**: **Option 1** (Regenerate)
- Clean slate, no forensics needed
- Use deterministic `reading_order` as requested by user
- Documented creation process prevents future issues
- Can be completed in <1 hour

**Next Steps** (awaiting user decision):
1. User chooses resolution approach
2. If Option 1: Decide on ordering convention (reading_order vs detection_order)
3. Execute chosen approach
4. Verify with diagnostic script
5. Update tests and documentation
6. Add creation metadata to prevent recurrence

**Related Issues**:
- SIGHTING-006: Face Crop Filenames Don't Match Face IDs (+2 Offset) - similar filename mapping bug
- EMBEDDING_EXTRACTION_MYSTERY.md - unsolved 727-face corruption issue
- EMBEDDING_CORRUPTION_ROOT_CAUSE_ANALYSIS.md - caching and lineage issues

**Findings**:
(to be filled after resolution)

---

### SIGHTING-006: Face Crop Filenames Don't Match Face IDs (+2 Offset)
**Status**: ✅ RESOLVED
**Severity**: Critical
**Reported**: 2026-03-20
**Updated**: 2026-03-23
**Resolved**: 2026-03-23
**Persona**: Senior SW Engineer

**Problem Description**:
Regenerated embeddings from face crops have systematic +2 offset - `stored[N]` contains embedding for `face_{N+2}_aligned.jpg` instead of `face_{N}_aligned.jpg`.

**Symptoms**:
- Fresh vs stored embeddings show massive distances (0.78+)
- Comparing fresh embeddings: `stored[569]` matches `fresh[571]` (distance 0.0)
- Pattern confirmed for all test faces: `stored[N]` = `fresh[N+2]`
- FRESH metadata claims face_ids = [0,1,2,...] but crops don't match

**ROOT CAUSE IDENTIFIED** (2026-03-23):

**Location**: `scripts/benchmark_face_clustering.py:328-347`

**The Bug**:
```python
def save_face_crops(metadata: List[Dict[str, Any]], config: CropConfig) -> List[int]:
    saved_count = 0  # Counter for filenames
    for i, face_meta in enumerate(metadata):  # i = metadata index (0,1,2,...)
        if save_single_face_crop(face_meta, saved_count, config):  # ← PASSES saved_count
            saved_indices.append(i)
            saved_count += 1  # Only increments on SUCCESS
```

**Line 222**: `prefix = f'face_{index:04d}'` (uses `saved_count`, not metadata index)

**What Happens**:
1. Loop iterates metadata with index `i` (0, 1, 2, 3, ...)
2. But passes `saved_count` to `save_single_face_crop()` for the filename
3. `saved_count` only increments when crop saves successfully
4. If faces 0 and 1 fail validation (invalid bbox, missing landmarks) → NOT saved
5. `saved_count` stays at 0 when processing face 2
6. Face 2 (metadata index 2) gets saved as `face_0000.jpg` (should be `face_0002.jpg`)
7. All subsequent faces shifted: metadata[N] → saved as `face_{N-2}.jpg`

**Why +2 Specifically**:
First 2 faces in metadata failed validation checks:
- Face 0: Invalid bbox OR missing landmarks
- Face 1: Invalid bbox OR missing landmarks
- Face 2+: Valid, but saved with shifted filenames

**Impact**:
- `stored[569]` = embedding from `face_0569.jpg` = metadata[569]'s data
- But `face_0569.jpg` actually contains face from metadata[571] (because 2 faces were skipped)
- `fresh[571]` = embedding from `face_0571.jpg` = same physical face
- Distance(stored[569], fresh[571]) = 0.0 ← Perfect match!

**Verification Tools Created**:
1. `scripts/debug_sighting_006/run_debug.py` - Systematic hypothesis testing
2. `scripts/debug_sighting_006/trace_crop_save_logic.py` - Simulates save logic to find skipped faces
3. `scripts/debug_sighting_006/verify_crop_metadata_consistency.py` - Checks alignment

**Debugging Steps Completed**:
1. Created `notebooks/debug_embeddings_comparison.ipynb`
2. Compared 3 extraction methods → proved extraction code correct
3. Searched all 727 faces → found systematic +2 offset
4. Created modular debug framework with 6 hypothesis tests
5. Deep code analysis → pinpointed exact bug location (line 340)
6. Created trace script to identify which faces were skipped

**Steps to Reproduce**:
1. Run `benchmark_face_clustering.py` on dataset where first 2 faces fail validation
2. Observe: `face_0000.jpg` exists but corresponds to metadata[2], not metadata[0]
3. Run trace script: `python scripts/debug_sighting_006/trace_crop_save_logic.py --metadata <path> --crops <dir>`

**Resolution**:
✅ **FIXED** - Changed line 341 to use metadata index `i` instead of `saved_count`

**Fix Implemented** (Option 3 - Use metadata index):
```python
# Line 341: Changed from
if save_single_face_crop(face_meta, saved_count, config):

# To
if save_single_face_crop(face_meta, i, config):  # Use metadata index i
```

**Result**:
- Crop filename now matches metadata index
- If faces 0,1 fail → `face_0000.jpg` and `face_0001.jpg` don't exist (gaps OK)
- Face 2 saves as `face_0002.jpg` ✅ (not `face_0000.jpg`)
- Alignment preserved: `metadata[N]` ←→ `embeddings[N]` ←→ `face_{N:04d}.jpg`

**Validation Added**:
- `validate_crop_filenames()` function catches this bug immediately
- Runs after crop saving, before data is written to files
- Three test cases verify detection and prevention
- Tests pass: `pytest tests/test_crop_validation.py`

**Prevention**:
1. Add assertion after `save_face_crops()`:
   ```python
   assert all(crop_files[i] == f"face_{metadata[saved_indices[i]]['face_id']:04d}_aligned.jpg")
   ```
2. Use face_id from metadata for ALL filenames (never use loop counters)
3. Add test: `test_crop_filename_matches_metadata_face_id()`

**Testing Method Created**:
`tests/test_face_crop_integrity.py` - Verifies crop filenames match embeddings

---

### SIGHTING-005: Pre-clusters Contain Mixed People (Transitive Closure Problem)
**Status**: OPEN
**Severity**: Critical
**Reported**: 2026-03-06
**Persona**: ML Engineer

**Problem Description**:
Pre-merge clusters (from initial kNN + connected components clustering) already contain mixed people before any merging happens. Merge stage analysis revealed the real problem is in initial clustering, not merging.

**Specific Examples**:
- Pre-cluster 3: Contains multiple different people
- Pre-cluster 6: Contains multiple different people

**Symptoms**:
- User examining merge history to understand over-merged clusters
- Discovered that even PRE-MERGE clusters have wrong photos
- Individual faces in pre-clusters are far from exemplars (dist > 0.6 when threshold is 0.4)
- Some faces closer to OTHER clusters' exemplars than their own

**Root Cause Hypothesis**:
**Transitive Closure Problem** in kNN graph:
```
Face A → Face B → Face C
  │                  │
Person 1          Person 2

- Face A and B are similar (same person)
- Face B and C are similar (different person, but B is "bridge")
- A and C are NOT similar (different people)
- But connected components groups them together!
```

**Current Parameters**:
```python
K = 5                      # kNN neighbors
distance_threshold = 0.35  # Edge creation
min_cluster_size = 2

Process:
1. Build mutual kNN graph
2. Prune edges > 0.35
3. Connected components → clusters
```

**Why It Fails**:
1. **Threshold too loose**: 0.35 allows some cross-person connections
2. **Transitive connections**: A→B→C even if A≠C
3. **No outlier removal**: Bridge faces create wrong clusters
4. **No coherence check**: Cluster can have high diameter (0.6+)

**Investigation Needed**:
1. **Why are incorrect faces connected?**
   - What are their kNN neighbors?
   - Which edges connect them to the cluster?
   - Are they bridges between two identity groups?

2. **What metrics predict incorrect clustering?**
   - Distance to nearest exemplar?
   - Fraction of kNN neighbors outside cluster?
   - Alternative cluster assignments?

**Proposed Diagnostics**:
1. Pre-Cluster Explorer UI
2. Face-level kNN neighbor analysis
3. Graph path visualization
4. Alternative assignment analysis
5. Outlier detection metrics

**Resolution**:
Phase 1: Build diagnostics to understand problem (in progress)
Phase 2: Implement solution (TBD after analysis)

**Findings**:
(to be filled after diagnostic analysis)

---

### SIGHTING-004: Same Cluster Pair Merging Multiple Times in Merge Log
**Status**: RESOLVED
**Severity**: Medium (Design Confusion)
**Reported**: 2026-03-06
**Resolved**: 2026-03-06
**Persona**: ML Engineer

**Problem Description**:
Merge decisions log shows the same cluster pair (e.g., cluster 0 + 6) merging multiple times across different iterations. Once two clusters merge, one disappears and they become a single entity - they should never merge again. Either the merge logic has a bug (not actually merging), or the decision log is recording duplicates incorrectly.

**Symptoms**:
- User observing: "Pre-cluster 6 → Cluster 0" appearing multiple times in merge history
- Merge decisions CSV has 6,196 total decisions (1,454 merged, 4,742 rejected)
- For 727 faces going from 75→27 clusters (48 merges), why are there 1,454 "merged" decisions?
- Math doesn't add up: 48 merges should = 48 decisions, not 1,454

**Investigation Results** (via `debug_merge_duplicates.py`):
```
✅ actually_merged=True: 48 entries (correct!)
❌ actually_merged=False: 1,406 entries (valid candidates not chosen)
❌ 96 unique pairs across all iterations
❌ Example: Cluster 3 + 43 appeared 44 times (iterations 1-44)
   - Iterations 1-43: actually_merged=False (valid but not best)
   - Iteration 44: actually_merged=True (finally chosen)
```

**Root Cause**:
**Confusing terminology in decision logging.**

`action='merged'` means "this pair COULD merge" (passed validation checks), NOT "this pair DID merge".

In each iteration:
- 30-60 pairs are valid merge candidates → logged with `action='merged'`
- Only 1 pair actually executes → marked with `actually_merged=True`
- Same pair can be valid candidate in multiple iterations before finally being chosen

Example: Cluster 3 + 43
- Iterations 1-43: Valid candidate but another pair was better → `action='merged'`, `actually_merged=False`
- Iteration 44: Best candidate, actually executed → `action='merged'`, `actually_merged=True`

**Resolution**:
✅ Merge logic is CORRECT - clusters properly merge and disappear
✅ Decision logging is CORRECT - tracks all valid candidates for analysis
❌ UI was WRONG - filtered by `action='merged'` instead of `actually_merged=True`

**Fixes Applied**:
1. Updated UI to filter by `actually_merged=True` (shows only 48 actual merges)
2. Deduplicated rejected attempts (show last attempt per unique pair)
3. Added caption explaining duplicate candidates

**Findings**:
- `action='merged'` should be renamed to `action='valid_candidate'` for clarity
- Logging ALL candidates is useful for analysis (why wasn't this pair chosen?)
- UI must distinguish between "could merge" vs "did merge"
- This explains why merge analysis was unusable - showing 1,454 candidates instead of 48 merges!

---

### SIGHTING-003: pre_merge_cluster_id Column Not Being Added to faces.csv
**Status**: RESOLVED
**Severity**: High (User Error)
**Reported**: 2026-03-06
**Resolved**: 2026-03-06
**Persona**: Senior SW Engineer

**Problem Description**:
Export script runs without errors but fails to add `pre_merge_cluster_id` column to faces.csv, preventing diagnostic tabs from working in labeling app.

**Symptoms**:
- Export script completes successfully
- All diagnostic files created (merge_decisions.csv, pre_merge_clusters.csv, cluster_lineage.json)
- BUT faces.csv missing `pre_merge_cluster_id` column
- Labeling app shows: "Missing: pre_merge_cluster_id column in faces.csv"
- User has re-run export 3+ times with same result

**Suspicion**:
1. Code adds column during faces_data construction, but something prevents it from being included
2. Maybe pre_merge_result is None despite merge being enabled?
3. Maybe column is being added but saved to wrong file?
4. Maybe there's a conditional that's preventing the column from being added?

**Steps to Reproduce**:
1. Run: `python scripts/export_clustering_data.py --embeddings <path> --output <dir>`
2. Check faces.csv columns
3. Column `pre_merge_cluster_id` is missing

**Debug Process**:
Created `scripts/debug_export_issue.py` to systematically check files, columns, and logs.

**Resolution**:
**Root Cause**: User was loading OLD export directory in labeling app, not the NEW export directory.
- Export worked correctly: `results\Google_Germany\clustering_export` ✅ (column exists)
- App was loading: `results/face_clustering_training/diagnostic_test` ❌ (old data)

Debug script revealed:
```
✅ pre_merge_cluster_id column EXISTS
Sample values: [-1, -1, -1, -1, 0, -1, 1, 2, 0, -1]
Unique values: 76
```

**Solution**: User changed app to load correct directory, all tabs work.

**Findings**:
- Export code working correctly from the start
- Debug script invaluable for systematic diagnosis
- UI should show current loaded directory path more prominently
- Consider adding validation: if export_summary.json shows diagnostic files in metadata, but columns missing, show clear error

---

### SIGHTING-001: Face Alignment Not Working - Upside Down Faces Not Corrected
**Status**: IN PROGRESS
**Severity**: Critical
**Reported**: 2026-02-19
**Persona**: Senior SW Engineer
**Implementation Started**: 2026-02-19

**Problem Description**:
Face alignment is failing to properly orient faces. An upside-down face (requiring ~180° rotation) is only being rotated 6° instead of the correct angle. The entire face processing pipeline in `extract_face_embeddings.py` has severe architectural issues with mixed responsibilities.

**Symptoms**:
- Face #118 (20250822_194950.jpg) is upside down - eyes at bottom, mouth/nose at top
- System identifies landmarks correctly (knows eyes are down) but rotates only 6° instead of ~180°
- Aligned face crops show incorrectly oriented faces
- Landmarks on debug panel don't match actual facial features

**Suspicion**:
1. `roll_angle` calculation only considers eye-line angle (±90° max), not full orientation
2. 5-point alignment uses `estimateAffinePartial2D` which may not handle 180° flips
3. Mixed code paths: MediaPipe vs InsightFace detection handled in same step
4. No validation that alignment actually corrected orientation

**Architectural Issues Identified**:
1. `extract_face_embeddings.py` combines:
   - Face source detection (MediaPipe vs InsightFace)
   - Face cropping
   - Face alignment (5-point or roll-based)
   - Embedding extraction
   - Caching logic
2. No separation of concerns - can't test alignment independently
3. No unit tests for alignment correctness
4. Violates single responsibility principle
5. Multiple code paths for different face detection backends

**Steps to Reproduce**:
1. Run face clustering on album containing upside-down faces
2. Open Face Clustering Debug app
3. Go to Overview → Gallery
4. Click 🔍 on an upside-down face
5. Observe: landmarks don't match, face orientation is wrong

**Root Cause Analysis (2026-02-19)**:

1. **`compute_roll_angle()` only measures eye-line tilt, NOT face orientation**
   - Uses `atan2(dy, dx)` on eye positions → returns -180° to +180° but just for eye tilt
   - For upside-down face: eyes at bottom, but roll_angle ≈ 0° (eyes level, just upside down)
   - Missing: check if nose is BELOW eyes, mouth is BELOW nose

2. **5-point alignment can't fix upside-down faces**
   - `estimateAffinePartial2D` computes similarity transform (rotation + scale + translation)
   - For upside-down landmarks → tries to match to upright template → finds small rotation with high error
   - Would need 180° pre-rotation BEFORE 5-point alignment

3. **No validation that alignment worked**
   - No check that transformed landmarks are close to reference positions
   - Should fail loudly if alignment error is high

**Required Architecture Changes**:

```
CURRENT (broken):
insightface_detect_faces → filter_faces → score_face_frontal → extract_face_embeddings
                                              ↑                        ↑
                                         roll_angle only         alignment + crop + embed
                                         (no orientation)        (too many responsibilities)

PROPOSED (clean):
insightface_detect_faces
    → filter_faces
    → detect_face_orientation   [NEW - determines 0°/90°/180°/270° rotation needed]
    → align_faces               [NEW - applies rotation + 5-point alignment]
    → validate_alignment        [NEW - checks alignment quality, flags bad ones]
    → crop_faces                [NEW - just cropping, separate from alignment]
    → extract_face_embeddings   [SIMPLIFIED - just embedding extraction]
```

**Unit Tests Needed**:
1. `test_face_orientation_detection.py` - test with 0°, 90°, 180°, 270° rotated faces
2. `test_face_alignment.py` - test that alignment produces expected landmark positions
3. `test_alignment_validation.py` - test that bad alignments are detected

**Specific Test Case (Face #118)**:
```python
def test_upside_down_face_orientation():
    """Face with eyes at bottom, mouth at top should detect 180° rotation needed."""
    landmarks = [
        [100, 150],  # left_eye (at BOTTOM)
        [200, 150],  # right_eye (at BOTTOM)
        [150, 100],  # nose (ABOVE eyes - wrong!)
        [110, 50],   # left_mouth (at TOP - wrong!)
        [190, 50],   # right_mouth (at TOP - wrong!)
    ]
    orientation = detect_face_orientation(landmarks)
    assert orientation == 180, f"Expected 180° rotation, got {orientation}°"
```

**Resolution**:
Implementation in progress. New architecture implemented:

1. **Created `detect_face_orientation` step** (`sim_bench/pipeline/steps/detect_face_orientation.py`)
   - Analyzes 5-point landmarks to detect 0°/90°/180°/270° rotation
   - Checks vertical relationships (eyes above nose, nose above mouth)
   - Stores `orientation_angle` and `orientation_confidence` in face_info

2. **Created `align_faces` step** (`sim_bench/pipeline/steps/align_faces.py`)
   - Pre-rotates image by detected orientation angle
   - Transforms landmarks to rotated coordinates
   - Applies 5-point affine alignment to ArcFace template
   - Stores aligned crops in `context.aligned_faces`

3. **Created `validate_alignment` step** (`sim_bench/pipeline/steps/validate_alignment.py`)
   - Runs face detection on aligned crops
   - Verifies landmarks are near expected reference positions
   - Flags faces with high alignment error

4. **Created `crop_faces` step** (`sim_bench/pipeline/steps/crop_faces.py`)
   - Simple bbox cropping without alignment (for debug)

5. **Updated `extract_face_embeddings`**
   - Fixed imports (moved to top of file)
   - Now uses pre-aligned faces from `align_faces` step when available
   - Falls back to inline alignment for backward compatibility

6. **Added unit tests**
   - `tests/pipeline/test_face_orientation_detection.py` (15 tests)
   - `tests/pipeline/test_face_alignment.py` (16 tests)
   - Includes regression test for Face #118 (upside-down face)

7. **Updated pipeline.yaml**
   - Added `detect_face_orientation` and `align_faces` to default_pipeline
   - Added configuration sections for new steps

**Findings**:
- `compute_roll_angle()` measures eye-line tilt, NOT face orientation
- Face orientation requires checking spatial relationships (is nose below eyes?)
- 5-point alignment must be preceded by orientation correction for rotated faces
- Single-responsibility steps are testable and debuggable
- See `docs/LEARNINGS.md` for prevention guidelines

---

### SIGHTING-002: ML Cluster Merging Scripts Produce Different Results Than Working Notebook
**Status**: RESOLVED
**Severity**: High
**Reported**: 2026-02-28
**Resolved**: 2026-02-28
**Persona**: ML Engineer

**Problem Description**:
The ML cluster merging implementation (Phase 1 of PLAN_ML_CLUSTER_MERGING.md) has working code in `notebooks/debug_knn_graph_clustering.ipynb`, but the production scripts built to replicate this behavior produce completely different clustering results. A comparison script was also built but crashes when comparing the outputs.

**Symptoms**:
1. **Notebook works correctly**: Produces 274 faces, 25 clusters (11 after merge), 140 noise faces
2. **Export script produces wrong results**: Only 254 faces (missing 20), 24 clusters, 137 noise
3. **45.3% of faces have different cluster assignments** between notebook and script
4. **Comparison script crashes** with IndexError when trying to analyze differences (face IDs missing from one dataset)
5. Example: Notebook cluster 3 has 6 faces [12, 13, 14, 29, 35, 258], export cluster 3 has only 4 faces [12, 13, 14, 238]

**Suspicion**:
1. Export script may be using different quality gating parameters (why 20 fewer faces?)
2. Clustering pipeline may have subtle differences (order of operations, random seeds, tie-breaking)
3. ConservativeMerger may produce different results due to threshold calculation differences
4. Scripts were "reinvented" instead of extracting working code from notebook

**Steps to Reproduce**:
1. Run `notebooks/debug_knn_graph_clustering.ipynb` → exports `notebook_clustering_results.csv` (274 faces, 11 clusters after merge)
2. Run `python scripts/export_clustering_data.py --embeddings results/face_clustering_benchmark/embeddings_*.npy` → exports `faces.csv` (254 faces, different clustering)
3. Run `python scripts/compare_clustering_results.py` → crashes with IndexError

**Error Output**:
```
IndexError: single positional indexer is out-of-bounds
  File "D:\sim-bench\scripts\compare_clustering_results.py", line 68
    export_cluster = export_df[export_df['face_id'] == face_id]['cluster_id'].iloc[0]
```

**Root Cause**:
**False alarm - scripts were being compared on DIFFERENT input data.**

Investigation revealed:
1. Original comparison used `embeddings_2026-02-16_00-44-28.npy` (254 faces) for export script
2. Notebook automatically uses most recent embeddings: `embeddings_2026-02-20_10-19-23.npy` (274 faces)
3. When export script run on SAME embeddings as notebook: **0 mismatches (100% match)**

Secondary issue: Comparison script crashed with IndexError when face IDs were missing (fixed)

**Resolution**:
1. ✅ **Created `scripts/export_from_notebook_logic.py`** - Extracted exact notebook code for validation
2. ✅ **Fixed `scripts/compare_clustering_results.py`** - Handle missing face IDs gracefully
3. ✅ **Verified `scripts/export_clustering_data.py` is correct** - Produces identical results to notebook when given same input
4. ✅ **Created `scripts/compare_notebook_vs_export.py`** - Clean comparison on same embeddings

**Verification**:
```bash
# Run export on same embeddings as notebook
python scripts/export_clustering_data.py --embeddings results/face_clustering_benchmark/embeddings_2026-02-20_10-19-23.npy

# Compare results
python scripts/compare_notebook_vs_export.py
# Output: Mismatched assignments: 0 / 274 faces (0.0%)
```

**Findings**:
- Export script implementation is CORRECT - exact match with notebook
- Always compare on SAME input data when validating implementations
- Comparison scripts should handle edge cases (missing IDs, different row counts)
- See `docs/LEARNINGS.md` for prevention guidelines

**Prevention**:
When comparing notebook vs script outputs:
1. **Always use the same input data** - explicitly specify paths, don't rely on "most recent" logic
2. Document which embeddings file was used in comparison
3. Build comparison scripts that handle different-sized datasets gracefully
4. Compare metadata (file sizes, row counts) FIRST before diving into details
