# Learnings Log

This file tracks lessons learned from bugs and issues to prevent repeating past mistakes.

---

<!-- Add new entries at the top, newest first -->


### 2027-01-02: a shared cache is personal data too; give every derived store a delete path (SIGHTING-173)
**What happened**: the purge removed uploads, R2 objects, rows and input claims, but the feature cache (face fingerprints
keyed by photo content, shared across accounts) and the Modal jobs Volume were never in its list, so "delete" left face data.
**Prevention**: when a store keeps anything derived from a public upload, add its delete rule in the same change and a
`legal/facts.md` row naming the code; content-addressed data is deleted only when no other job still claims it
(`AlbumDeleter._unshared_folders`), with an age expiry as the safety net (needs a "last used" that reads actually move).

### 2027-01-02: never remove an agent's worktree while its background commands run
**What happened**: the integrator ran `git worktree remove --force` on `D:/albumify-lanes/web2` right after the agent reported "done", but
the agent's full `tests/public_api` run was still going in the background; the run lost its files and ended with 36 failed / 53 errors.
The merge was unaffected (CI and the branch's own tests were green) but the evidence was wasted.
**Prevention**: before removing a worktree, check for processes whose command line or cwd is in it (and the agent's note "stopped with
background work still running"); remove only when none remain. Never use `--force` on a worktree an agent may still use.

### 2027-01-02: a Next.js module-level singleton was not one per process (spec-122 W3-W5)
**What happened**: the recorded feed's memory (made albums, names) differed between the progress state route and the
pages, and the tester reset route's `instanceof RecordedFeed` failed: Next bundles pages, route handlers and server
actions in separate module layers, each with its own copy of `lib/server_feed.ts`. Separately, `DEV_COOKIE` exported
from a `"use client"` file reached the server page as a client reference, so the cookie was never read.
**Prevention**: process-wide state lives on `globalThis`; cross-layer checks go by shape, not `instanceof`; constants
shared by server and client live in plain `lib/` modules. An e2e that reads state written by another route catches it.

### 2027-01-01: a score calibrated on full-size images zeroed sharp photos at the pipeline's 768 px (SIGHTING-170)
**What happened**: "HEIC photos score 0.00" was not decoding: spec-098's `lap_var - 5 sigma^2` read downsampled grass and
leaves as noise (sigma 12-24 vs ~2 at full size), floored sharp photos to 0.0 and the filter removed them (29 Germany,
14 Slovakia). It was tuned on full-resolution crops before spec-112 made every run score 768 px copies.
**Prevention**: when the pipeline's input size changes, re-run the score's calibration at that size; reproduce a bad
score on the exact bytes the pipeline saw (the staged copy) before blaming the file format.

### 2027-01-01: a Playwright test that waits a fixed time fails when the PC is busy (SIGHTING-169)
**What happened**: a Streamlit page test waited 3 s after `goto`; with several lanes' suites on one PC the first render
took 6-12 s and the test failed, though the page was fine.
**Prevention**: wait for the page's own end marker (`wait_for_selector("text=<MARKER>", timeout=30000)`), never
`wait_for_timeout` as the readiness check; reproduce a suspected flake at the base before blaming (or clearing) a change.

### 2027-01-01: a git-ignored file must not be found relative to the code folder (SIGHTING-167)
**What happened**: RAM++ was looked up at `<code folder>/models/ram/...`; the 2.9 GB model is git-ignored, so every worktree or new checkout lacked it, and runs passed only while `ram_tags` were cached. A fresh DB failed mid-run at triage_content.
**Prevention**: one resolver (`sim_bench/model_hub/models_dir.py`: `ALBUMIFY_MODELS_DIR`, default `<repo>/models`) used by every model loader, and a pre-run check (`sim_bench/pipeline/model_check.py`) that refuses a local run naming every missing file. A cache hit can hide a missing dependency: check inputs before the run, not when the cache misses.

### 2027-01-01: Vercel "Standard Protection" leaves the production .vercel.app address open (spec-122 tester app)
**What happened**: a new Vercel project defaults to `ssoProtection = all_except_custom_domains`. A data-free probe deploy showed every deployment URL redirected to the Vercel login, but `albumify-tester.vercel.app` (production) answered 500 to anyone. Separately, `vercel curl` silently created a protection-bypass secret on the project, and the root `.gitignore` rule `lib/` (meant for Python) hid `web/lib/` from the first commit.
**Prevention**: `web/scripts/predeploy.mjs check` refuses to deploy unless protection is `all` and the project has no bypass secret; `verify` curls every domain, alias and deployment URL unauthenticated after each deploy; probe first with a build that holds no data. After adding a new source tree, run `git status --ignored <dir>` before the first commit.

### 2026-12-28: a test over random ids must show its odds are negligible (SIGHTING-166)
**What happened**: `test_job_ids_of_one_folder_in_one_second_differ` drew 50 ids with a 2-byte random suffix: they clash 1.9 % of the time, so the full suite failed about 1 run in 50 and passed when the test ran alone.
**Prevention**: suffix 3 bytes (7e-5 for the same test), a test that the longest id fits its column, and the odds written in the test's docstring. For any random-collision test, compute n*(n-1)/2/space before trusting it.

### 2026-12-20: a library's logging setup in one test silences every later log test (SIGHTING-090)
**What happened**: two `caplog` tests (spend alert, queue kick) passed alone and failed only in the full suite. `test_orm_models_in_sync_with_alembic.py` called `alembic.command.check` without `cfg.attributes["configure_logger"] = False`, so `alembic/env.py` ran `logging.config.fileConfig`, whose default `disable_existing_loggers=True` disabled every logger already created (pytest imports all modules first). Open since 2026-05-30 as "test pollution".
**Prevention**: both in-process Alembic test callers now opt out (as `ensure_schema` already did); `tests/architecture/test_alembic_keeps_loggers.py` fails any `alembic.command` caller without the opt-out. When a log test fails only in the full run, bisect with the suspect first (`pytest <suspect> <failing test>`) and check `logger.disabled`, not handlers.

### 2026-12-06: a label that claims a relation must be produced by the check for that relation (SIGHTING-161/162)
**What happened**: the album called every unpicked photo in a scene with a pick a "near-duplicate" of all its picks, while the real similarity check (`_check_near_duplicate`) was never called; scenes were visual-only, so look-alike rooms days apart shared one scene. Slovakia26: 241 near-duplicates, 23 with a winner on another day, `beaten_by` up to 8.
**Prevention**: `near_dup` / `beaten_by` now come only from `NearDuplicates` (similarity AND time, one winner), and scenes are cut at 3 h gaps. Tests assert the relation itself (a near-dup is similar and close to its winner), not counts; the real-run check counts cross-day pairs (must be 0). Dead helper methods are a smell: grep for callers when a label looks too generous.
**Also**: running a second API against a shared DB re-syncs the shared `default` config profile from that checkout's yaml at startup; a new key in an `extra="forbid"` step config then breaks runs on older servers/workers. Restore the profile after, and deploy workers before the API that adds a key.

### 2026-11-20: two records for one run need one owner for the end states (SIGHTING-157/158)
**What happened**: a run has a job row (serving/control) and a run row (API, what Albums shows). The background watchdog failed the job and the job delete removed the job, but neither touched the run row, because `serving/` cannot import the API tables. Both gaps passed every test: the tests read status through `get_status`, which syncs, not through the Albums list.
**Prevention**: every background end state (fail, delete) goes through one API-side service that updates both records (`PipelineService.fail_runs_whose_job_failed`, `delete_run`); tests assert on `list_runs()`, what the user sees. Spec-119 (one repository layer) would remove the split.

### 2026-11-15: a new test must pass in CI's package set, not only the local .venv (PR #5)
**What happened**: spec-117 added architecture tests that load `psycopg`, `modal` and (through a curate job) `ultralytics`. All passed locally (1824/0); the PR's fast lane installs only light packages and failed 4 tests. Spec-117 had never run in CI before the PR.
**Prevention**: before pushing, run the fast-lane command from `.github/workflows/tests.yml` in a fresh venv holding only that lane's packages (the local .venv hides missing ones; the first fix still missed `psutil`/the worker's heavy imports), and add a light dependency to its install step (or keep a heavy-stack test out of that lane, as the chain-order test is).

### 2026-11-14: code the worker imports lazily needs its own import test (SIGHTING-153)
**What happened**: a FastAPI import at the top of `session.py` passed 486 tests and broke every L4 run: the GPU image has no FastAPI and the worker imports that module only inside a job. The second failure (a read transaction left open across an 8.5-min step) only shows where steps are slow and the database is Postgres.
**Prevention**: import every worker module with the web stack blocked (`tests/architecture/test_worker_imports_without_fastapi.py`); any DB read before long compute ends its transaction (asserted with `session.in_transaction()`).

### 2026-11-13: on a far-away Postgres, count round trips per request, not queries (SIGHTING-152)
**What happened**: Neon is 0.16 s away; a request with one query cost 0.80 s (pool pre-ping, psycopg 3's separate `BEGIN`, the query, `ROLLBACK`). Query-count tests caught the N+1s but not this; and first page opens were dominated by thumbnails decoded from full-size originals, not by SQL.
**Prevention**: time `select 1` inside and outside a transaction before tuning queries; read requests run in autocommit (`tests/api/test_read_sessions.py`); thumbnails come from the 768 px copies (`tests/streamlit/test_thumb_sources.py`).

### 2026-11-13: a short-hash widget key broke the gallery only on some restarts (SIGHTING-151)
**What happened**: `detail_{hash(path) % 100000}` collided on ~300-photo albums and stopped the Results gallery at 231 of 302; Python's string hash changes per process, so it failed on some restarts and passed every small test.
**Prevention**: key widgets by the full identifier; test with inputs built to collide (`tests/streamlit/test_gallery_keys.py`).

### 2026-11-07: the album config drifted from the validated clustering profile
**What happened**: `pipeline.yaml` kept the code defaults (K=5) while every clustering validation used profile_4 (K=51); the album pipeline split ~4 people into 76 and nobody compared the two.
**Prevention**: a parameter validated in one place must be the one production reads; a parity test between `pipeline.yaml` and the reference profile is the follow-up.
**Also**: Streamlit `st.tabs` builds every tab on every rerun, and collapsed expanders still build their contents; page anything per-item.

### 2026-11-06: editing .py files kills a running local album run
**What happened**: the API runs `uvicorn --reload`; a code edit restarted it and the Ctrl+C reached the LocalRunner child, failing a 715-photo Slovakia26 run 6 minutes in.
**Prevention**: while a local run is in progress, edit no `.py` under the repo (tests included), or run the API without `--reload` for long runs.
**Also**: SIGHTING-146 -- a sentinel label (-1 = "no cluster") read as an ordinary id by consumers; `clustering_labels.is_noise` exists, so every consumer of a cluster id must branch on it.


### 2026-10-23: spec-115 — what only the real app and real runs caught
**What happened**: unit tests were green, yet driving the real app found: two widgets sharing the key
`jobs_run_start` (the form's number box and the Start button) blanked the page; setting a selectbox's state after
it was drawn in the same run made Re-run fail silently; a status read during copy-back hit a half-written
`run.json` and returned 500. The independent review then found three cancel races and a purge that could delete
just-uploaded photos.
**Lesson**: (1) every Streamlit page change gets a Playwright pass on the real app before it counts as done;
(2) any file another request may read is written to `.part` then renamed; (3) every cancel path needs a test for
"cancel lands before the thing it cancels has started".
Also: `import modal` switches Windows to the selector event loop, so every later Playwright test in the same pytest
process fails with `NotImplementedError` (12 failures that pass alone). Tests must not import the real `modal`;
use a stand-in module in `sys.modules`.

### 2026-10-23: SIGHTING-141 — a unit test that asserted the bug
**What happened**: every face crop since spec-091 had red and blue swapped. `_crop_from_aligned` assumed `align_faces`
returns BGR and flipped it; `align_faces` warps the RGB `image_cache` array. Its unit test fed a hand-made "BGR"
array and asserted the swap, so the test passed while the real chain was wrong. Found by comparing PC-cut crops
with worker crops (spec-115 T2.1), not by any test.
**Lesson**: a colour/format contract between two steps must be tested through both steps (real producer -> real
consumer), not with a hand-made input that encodes the consumer's assumption.

### 2026-10-23: spec-112 A2 — the job runner never used the feature cache (for two reasons)
**What happened**: every job run (local child process and L4) recomputed every feature. `run_pipeline`
built its `PipelineContext` without a `cache_handler` (only the older API pipeline service attached
one), and each run worked on a fresh temp copy of its inputs while the cache is keyed by image path.
Found only because a "the second run should be faster" check came out flat.
**Lesson**: (1) check that every entry point actually attaches a cache, with a timing or hit-count check,
not by reading the step code; (2) a temp copy of inputs silently changes every path-keyed thing downstream.

### 2026-10-23: SIGHTING-140 — a data purge was checked on the fast CI lane only; the nightly lane went red for 6 days
**What happened**: the 2026-10-16 photo purge took the test photos out of the repo. The PR's fast lane passed (it
already skips model tests), so it merged; the nightly full lane then failed every night on 41 tests that read those
photos, and nobody looked until the owner saw it on 10-23. 9 more tests in the same classes "passed" on zero photos.
**Lesson**: (1) a change that removes repo data must run the full lane by hand (`workflow_dispatch`) before merge;
(2) a test that reads a fixture folder should fail on an empty folder, not pass over nothing; (3) data that
cannot be public goes to the private `albumify-test-data` repo with a `private_data` mark, not out of CI —
skipping it in CI just hides the test (owner, 2026-10-23).

### 2026-10-18: Streamlit AppTest leaves `sys.modules['__main__']` pointing at its temporary script
After an `AppTest.from_function` test, every later test that starts a child process (spawn re-imports `__main__`)
crashed with exitcode 1: 6 `test_step_isolation` failures that only appeared in the full run. Restore `__main__`
(and any module attribute the app function patches) in a fixture. Order-dependent failures: run the new test file
right before the failing one to confirm.

### 2026-10-18: a stale test baseline can hide behind a test that never reaches its assert (SIGHTING-136)
Budapest scenario A failed on a selector for 4 months, so nobody saw that its expected 15 clusters had gone stale
(the pose and blur gates started working; today's correct answer is 8). Fixing the click path exposed two more layers:
a Load-then-Run race that silently ran the defaults, and a recluster that zeroed blur scores. Compare a backend-only
run with the UI run on the same settings: if they differ, the UI or the test is wrong, not the pipeline.

### 2026-10-17: a killed process cannot record its own failure (SIGHTING-137)
`JobService.run` catches every exception and fails the job, so "never stuck in running" looked guaranteed. A process
killed for low memory runs no code at all: the job stayed `running` forever and could not be re-run. Any status that
means "a process is working on this" needs the process identity stored next to it (`host:pid:start-time`, the start
time catching a reused pid) and a check by someone else (`reap_orphans` on list/read). Tests cover try/except paths;
the kill path needs its own test.

### 2026-10-16: photos in a public repo -- three leak forms, and a guard for each
The public repo carried ~3,400 personal photos: image files (report samples, test_data face crops, app
screenshots), notebook outputs, and HTML with base64-inlined pictures. Counting image files alone missed the last two;
the first rewrite also missed notebooks because the `nbformat` key sits at the END of the file. Rule: photos never in
git; `scripts/check_no_photos.py` (pre-commit + CI) checks all three forms. Verify a history rewrite by scanning
the rewritten objects for every form, not just file extensions.

### 2026-10-16: SIGHTING-132 -- a "replaced" step that is still registered is not replaced
spec-079 removed `cluster_people` from the yaml but left it registered, and three steps kept it in `depends_on`
with a comment saying the builder ignores absent dependencies. `PipelineBuilder` auto-adds them, so the old step
ran in every default run, overwrote the new people, and (ranked last) pushed two steps after `select_best`.
Rule: when a step is replaced, delete it (spec-113) or test that the built default plan does not contain it;
never trust a comment about builder behavior without a test of the built plan.

### 2026-10-11: spec-112 -- a fake that is shaped like the docs, not like the producer, hides the bug
Unit tests built `people_clusters` from FaceRecord-like fakes with `face_id`, so mapping faces to people
by `face_id` passed. The real run's `people_clusters` came from the deprecated `cluster_people` (legacy face
objects: `original_path` + `face_index`, no `face_id`) and every face loaded with no person. Rule: before
mapping a context field, read which step *actually* produced it in a real run log (`executor: X -> out[...]`),
and give fakes the producer's shape. The People tab showing empty crops was the only signal -- the counts
(987 faces, 118 people) all looked right. That same look exposed SIGHTING-132.

### 2026-10-09: spec-109 — "the GPU is slow" was a pure-Python protobuf parser (and the dev box paid it too)
**What happened**: the first L4 run of the pipeline was no faster than CPU. Device fixes (six places
ignoring `device=cuda`) made per-image cost 0.88 s but left ~175 s of fixed cost per run, 134 s of it in
InsightFace. Guesses in order: model download (no — cached), ORT session creation (no — <1 s/model
measured), thread oversubscription (no). The truth came from timing `onnx.load` locally: protobuf
3.20.3 has no C++ wheel for Python 3.11, so `google.protobuf` parses in pure Python; InsightFace's
constructors `onnx.load()` their 144/174 MB models -> 38 s + MemoryError. protobuf 4.25 (upb): 1.1 s.
**Lesson**: (1) when a fixed cost survives every "obvious" cause, time the constructor's INTERNAL steps
in isolation (one probe function, four numbers) instead of re-running the pipeline; (2) a
compatibility pin (`protobuf<4` for MediaPipe) can silently switch a C library to a pure-Python
fallback on a newer interpreter — check `api_implementation.Type()` after any protobuf/py bump;
(3) the dev box had paid this on every run for months; "1.1 s/img detect over 57 images" was mostly load.
**Prevention**: CLAUDE.md now forbids protobuf 3.x; requirements pin `protobuf>=4.25,<5`,
`mediapipe>=0.10.14`; SIGHTING-129 records the measurement; `scripts/modal_curate_driver.py` prints
per-step times so a regression is visible on the next run.

### 2026-10-09 — A "reproducible result" claim needs two runs, not one green run
Two consecutive worker runs over the identical staged images returned the same four picks with the
same scores — and different scene ids and pick order (SIGHTING-126). The chain: a step's output dict
order varies run to run, HDBSCAN numbers clusters by row order, downstream iterates that dict. The
decision was stable; only its presentation was not, which is the kind of difference a single run can
never show. Lesson: an idempotence AC has to be exercised by actually re-running, and the fix belongs
at the layer that owes the stable contract (the album), not in the clusterer, whose ids are
inherently arbitrary.

### 2026-10-09 — Default cache paths are the quiet cost on serverless
Three downloaders (HuggingFace, torch.hub, InsightFace) default to a path under `$HOME`. On a
scale-to-zero container `$HOME` dies with the container, so buffalo_l and the torch.hub checkpoints
were re-downloaded on every cold start while the mounted Volumes sat unused. Nothing fails, nothing
logs an error — it just costs seconds and bandwidth per run. Worth auditing every new model loader
for where it caches, and committing the Volume afterwards.


### 2026-10-09: GPU configuration must reach both the estimator and its input tensor
**What happened**: staged GPU fixes still dropped GeoCalib's device in a wrapper; RAM++ moved its model but not its input, producing empty tags behind the triage error handler. A rebuilt container also resolved PyArrow incompatible with NumPy 1.26.
**Lesson**: CUDA visibility and a successful pipeline result do not prove every model ran successfully. Trace wrappers and tensor placement, compare semantic outputs, and inspect warning logs.
**Prevention**: four offline CPU/CUDA device-routing regression cases; PyArrow pinned to the working venv version; Modal driver output and worker INFO logging enabled for real-data retries.

### 2026-10-09: spec-110 — "it imports" is not "it runs": four container-only failures, each one layer deeper
**What happened**: the Modal worker image was validated by importing every package + the pipeline
modules (green). The first real `curate` run on 12 Slovakia images then failed four times, each at a
deeper layer: (1) `score_ava`'s typed config forbade the `device` knob its own JSON schema advertises
(SIGHTING-123); (2) `score_iqa` lazily imports `skimage.restoration` which needs `PyWavelets` — an
import inside a function, invisible to module-level import checks; (3) `select_best` loads the Siamese
checkpoint whose pickled training config holds a `WindowsPath` → `cannot instantiate 'WindowsPath'`
on Linux; (4) before all that, `app.run()` refused to start because the same Modal app also declared a
GPU function on an unbillable account. Also: Git Bash rewrote the Volume path `/` into
`C:/Program Files/Git/`, and the Modal CLI crashed on a `✓` glyph without `PYTHONUTF8=1`.
**Lesson**: (1) module import checks catch only top-level imports — lazily imported deps and pickled
objects only surface on a real run with real weights; budget for several short iterations and make each
one cheap (CPU container, 12 images). (2) Any checkpoint saved on Windows can carry `WindowsPath`
objects; load through a portable loader. (3) Keep free-tier-runnable functions in their own Modal app so
billing gates on one function don't block the others. (4) On Windows, use PowerShell or the Python API
for anything with a POSIX remote path.
**Prevention**: `checkpoint_io.load_checkpoint` (+ test) aliases the foreign Path class during load;
`curate` validates each device flip against the typed config; `curate_cpu` lives on `cpu_app`;
README documents `PYTHONUTF8=1` and the Git Bash path trap; SIGHTING-123 asks for a schema-vs-typed-config
architecture test.

### 2026-10-02: spec-108 — an 8B VLM (MiniCPM-V) is not practically runnable on this CPU dev box
**What happened**: wiring MiniCPM-V 4.5 locally via an isolated `.venv-vlm` (to dodge the
transformers 4.51-vs-4.57 conflict) worked for everything EXCEPT the actual inference. Sequence of
real-world friction: (1) transformers version conflict → solved with a separate venv; (2) model needs
`torchvision` (not an obvious dep) → added; (3) HF cache on Windows has no symlinks + `hf_xet`
permission errors → partial/corrupt shard; (4) the 16 GB download filled **C: to 100%** (cache
defaults to `~/.cache` on C:) → relocated to D:; (5) once all 4 shards loaded (`ready: true`
confirmed), a single CPU caption **never finished inside the runner's wall-clock** — an 8B VLM on CPU
is minutes/call and swaps a 16 GB model on a 32 GB box.
**Lesson**: (1) isolating a version-conflicting heavy model in its own venv + subprocess is the right
pattern and works (the seam/plumbing proved out via `--stub`), but (2) **"local VLM" on a CPU dev box
means "loads, doesn't realistically infer"** — plan for an 8B VLM to run on a GPU worker, not the dev
machine. (3) Pin the HF cache OFF the system drive from the start (`HF_HUB_CACHE`); a 16 GB default to
C: will fill it. (4) Prove the plumbing with a stub BEFORE the multi-GB download — we did, so the code
was validated independent of the model.
**Prevention**: `vlm_worker.py` sets `HF_HUB_CACHE=D:\hf_cache\hub` + disables xet by default; the
caption steps are opt-in (`enabled=false`) so no env without the model/GPU is affected; live VLM
validation is a spec-109 GPU-worker gate, not a dev-box one.

### 2026-10-01: spec-107 — a unit-green pipeline step was defeated by an ALPHABETICAL tie-break in the builder
**What happened**: the new `triage_metadata`/`triage_content` steps worked perfectly in isolation (sets
aside all junk) but the end-to-end verify FAILED — 7 set-aside items still reached the curated album.
Root cause was two layers down in `PipelineBuilder`: (1) `_resolve_dependencies` returned the step list
from a `set()` (arbitrary order), and (2) `_topological_sort` tie-broke ready steps **alphabetically**
(`queue.sort()`). Together, independent steps ran in alphabetical order regardless of `pipeline.yaml`,
so `score_ava`/`score_iqa` ran BEFORE `triage_*` and scored the screenshots before triage could remove
them. `pipeline.yaml` order was silently being ignored for every same-dependency-level step; triage was
just the first feature whose correctness *depended* on that order.
**Lesson**: (1) explicit `depends_on` edges are NOT the only thing that determines run order — a
topological sort's TIE-BREAK is load-bearing, and "alphabetical" is an arbitrary, surprising default
that silently diverges from the author's declared list. (2) A step that must run before others cannot
rely on being listed first unless the builder honors list order (or you add hard deps — which
`auto_resolve` would then drag into every pipeline that includes the consumer, polluting
`minimal_pipeline` with RAM++). (3) Unit-green ≠ correct: only the real-data E2E caught it.
**Prevention**: `_resolve_dependencies` now preserves the author's order; `_topological_sort`
tie-breaks by position in that order, so `pipeline.yaml` order is meaningful.
`tests/pipeline/test_builder.py::test_independent_steps_keep_declared_order` fails if anyone reverts to
alphabetical. Keep the "run it end-to-end on real data" step in every feature's acceptance.

### 2026-07-22: spec-103 — additive metadata fusion over-merges; a ONE-SIDED short-range boost is the safe shape
**What happened**: fusing capture-time into scene clustering as an ADDITIVE distance
(`w_v·visual + w_t·time`) over-merged: its symmetric time term *pushed apart* visually-similar shots a
few minutes apart AND *pulled together* visually-different ones. Eyeballing three trips showed a 4-min-apart
pair wrongly glued. The fix (Path A, validated) is a MULTIPLICATIVE one-sided boost
`d = visual · (1 - boost·exp(-dt/τ))`, τ≈60s: time only ever SHRINKS distance for near-simultaneous
photos, never grows it, so past ~2-3 min looks decide. Also: a hand-rolled single-linkage
connected-components clusterer *chained* (49-photo, 112-min, diameter-1.01 "scene"); feeding the same
one-sided distance to the EXISTING production HDBSCAN (density-based) killed the chaining without a new
clusterer.
**Lesson**: (1) a metadata prior should modulate the primary signal one-sidedly (pull-only), not enter as
a symmetric additive term that can override it in both directions. (2) Prefer improving the *distance* fed
to the existing clusterer over building a parallel clusterer — single-linkage chaining is a real failure
mode HDBSCAN already resists. (3) "Perfect" auto-grouping is unattainable (a scene is subjective) → ship a
good default + a user tightness knob.
**Prevention**: `SceneDistanceBuilder` ships the one-sided form; `ut_SceneDistance_never_pushes_apart` fails
if anyone reintroduces a term that increases distance. The additive `SceneDistanceFuser` is retained only
for the experiment sweep, explicitly labeled superseded.

### 2026-07-13: spec-100 — the learned model works where classical failed, but a dry-run saved the env, and coverage is content-bound
**What happened**: GeoCalib recovered injected tilt at 0.25–0.45° MAE (vs classical's 5% coverage) AND stopped flagging the slanted-scenery false positives — the confidence signal (`roll_uncertainty`) abstains honestly on kaleidoscope/mirror shots (10–30° unc). BUT on the family-vacation album it's only confident on ~28% of photos (few architectural verticals), so the ≥70% coverage gate missed. Also: a naive `pip install geocalib` would have silently upgraded numpy 1.26→2.4 and swapped opencv-contrib→opencv-python — a `--dry-run` caught it; safe recipe = `kornia kornia_rs "numpy<2"` then `geocalib --no-deps`.
**Lesson**: (1) coverage of a learned-prior detector is bound by scene content, not just model quality — validate on the album type you'll ship to. (2) Always `pip install --dry-run` a torch-ecosystem package before committing; greedy resolvers upgrade pinned foundational deps. (3) Low coverage ≠ unsafe for a tie-breaker penalty if the confidence gate abstains honestly.
**Prevention**: spec-100 T0 codified the dry-run-first dependency gate; any new pyiqa-adjacent install repeats it.

### 2026-07-12: spec-099 — benchmark the detector BEFORE wiring the penalty (tilt negative result)
**What happened**: a classical tilt estimator hit 0.32° MAE on injected rotations — looked shippable — but its confident real-album flags were upright photos with slanted *scenery* (tunnel perspective, illusion art). Camera-tilt vs world-tilt is unresolvable from pixels alone.
**Lesson**: angular precision on synthetic degradations ≠ semantic correctness on real photos; always eyeball the detector's confident REAL positives before letting it move any score. Phase-0 gates that can kill a spec cheaply (one day, no pipeline wiring) are worth their cost — this one prevented a penalty that would punish upright photos.
**Prevention**: any future penalty spec keeps the "Phase 0 = standalone benchmark with real-positive inspection" structure; tilt revisit requires a gravity reference or learned horizon model.

### 2026-07-12: spec-098 — a plausible fix that isn't measured is a guess (median blur was not enough)
**What happened**: the "obvious" noise fix (median-blur before Laplacian) only cut noise-inflation 39×→11× on real SIDD noise — the first validation re-run FAILED its own acceptance gates (62% vs ≥95%). The passing formula needed a second, measured idea (subtract the noise's own σ² contribution), found via two quick parameter sweeps against real data.
**Second lesson**: changing a metric's formula silently invalidates every absolute threshold tuned against it — the face blur gate (blur_min=150) over-rejected 4× until re-calibrated (→73.3) from paired old/new scores in the run DBs.
**Prevention**: (1) define acceptance gates BEFORE the fix and re-run the same real-data benchmark after; (2) grep for absolute thresholds on any score whose formula changes; (3) when a baseline check fails, stash-and-rerun on baseline code before attributing — 3 E2E failures + the unreproducible 15-cluster anchor all predated the change.

### 2026-07-09: spec-096 verdict — real positives are the entire game for rare-defect detection
**Root cause of every plateau**: data, not modeling. Prompt engineering (3 ensembles), hand-crafted features (3 rounds), synthetic training (2 attempts) all failed or stalled; meanwhile 5 new REAL positives moved the CLIP probe +0.10 scene PR-AUC (0.76→0.86) and lifted the worst fold 0.61→0.79.
**Lessons**: (1) learned boundary in embedding space ≫ zero-shot text, confirmed at whole-image AND crop level; (2) validate synthetic data by EYEBALLING what the model actually trains on (the "whole-photo positive crops" bug survived until the report's example images exposed it); (3) an LLM validator (Haiku, 0.17 as detector) is still worth its cost as a label-miner — it found the dark-occluder class and the one hidden positive.
**Prevention**: for the next rare-defect detector (subject motion blur, lens flare…), start with a capture session + adjudication loop, not with features or prompts.

### 2026-07-08: HEIC is a recurring blind spot — register pillow_heif at APP ENTRY, not per-module (SIGHTING-114)
**Root cause**: PIL (and thus Streamlit's `st.image`) cannot decode HEIC without `pillow_heif.register_heif_opener()`. Registration was added ad hoc to individual modules (`explain.py`, `saliency.py`, Track D) as each broke — so every NEW image code path (this time the adjudicate page's display) crashed on the 124 `.heic` files, blocking the user mid-adjudication at image 12.
**Lesson**: Second HEIC failure of this class (Track D silently skipped .heic; now the review UI crashed on it). Any path that opens dataset images must assume HEIC.
**Prevention**: register the opener once at app/process entry (done in `app/occlusion_review/main.py`); wrap per-image UI renders in try/except so one unreadable file degrades to a warning instead of blocking a whole worklist.

### 2026-07-05: Finger-occlusion detection needs a trained model — 5 whole-image/heuristic approaches all fail
**Root cause**: A finger over the lens is a LOCALIZED corner defect on an otherwise good photo. Whole-image scorers see the (good) main subject and ignore the corner; hand-crafted rules can't separate a blurry warm finger blob from a warm smooth WALL.
**What was tried (all on the 2 `examples/finger_occlusion/` images vs the 122 Budapest album)**:
1. No-reference IQA (BRISQUE/MANIQA/MUSIQ/HyperIQA/CLIP-IQA/NIQE) — rate the finger photos MIDDLE-to-GOOD (HyperIQA put them in the top 6%). Don't flag it.
2. CLIP-prompt "clear vs finger-over-lens" (`clip_occlusion`, whole-image) — finger P(clear) 0.37/0.32 >= some clean images. Tiling (worst 3x3 tile) only marginal.
3. Classical 4-cue (relative-blur outlier + low-texture + warm/skin + large border-connected blob) — FLAGS the fingers, and correctly rejects cool lakes/sky (warmth cue), but WARM SMOOTH WALLS (beige/white museum walls) score higher than the fingers.
4. + per-cell edge-free cue — measured no help: a flat wall INTERIOR is as edge-free (~0.001-0.003) as a finger.
5. + ring-around-blob sharpness cue (reject blobs surrounded by sharp in-focus frames) — removed the worst wall (27->20 flagged) but 4 warm-wall/night-shot false positives still outrank the fingers (rank 6th/10th of 124).
**Lesson**: Each hand-crafted cue nudges but none cleanly separates finger-over-lens from warm smooth surfaces — the boundary is too subtle for rules. Stop adding cues (diminishing returns).
**Prevention / next step**: Use a LEARNED boundary — cheapest is CLIP image embeddings + a logistic-regression linear probe on ~40-80 labeled finger/clean images (zero-shot CLIP prompts fail, but the embedding still encodes it). `clip_occlusion` is kept in the studio (spec-094) labeled "experimental (does not reliably flag occlusion)".

### 2026-06-29: Multiple OpenCV PyPI variants silently corrupt the cv2 install
**Root cause**: `opencv-python`, `opencv-contrib-python`, `opencv-python-headless` are separate PyPI names but all unpack into the SAME `site-packages/cv2/` dir — last installer wins. Different deps pull different variants (mediapipe→contrib, ultralytics/facexlib→plain, pyiqa/albumentations→headless), so three accumulated. The live build was headless (GUI:NONE) even though pip listed the GUI package as installed — pip metadata != disk truth. Also caused a `WinError 5: cv2.pyd Access denied` when swapping while an app held it loaded.
**Lesson**: No single opencv package satisfies all dependents' declared *names*, so `pip check` will always warn — but functionally they all just `import cv2`, which any one variant provides. Install exactly ONE (the superset `opencv-contrib-python`); treat the residual name-mismatch warnings as cosmetic after verifying the real importers load.
**Prevention**: One opencv pinned in `setup.cfg` (`opencv-contrib-python>=4.8,<4.12`); SIGHTING-111 documents the diagnosis + the "name vs import" rule. When a heavy ML dep is added, `pip check` for opencv duplication.

### 2026-06-25: bbox unit mismatch (pixels vs [0,1]) silently degrades to a placeholder
**Root cause**: spec-079's `FaceRecord.bbox` is in PIXELS; `people_service._bbox_to_xywh` only reshaped it (its docstring lied — said "normalize") while every Streamlit consumer multiplies by image dims, assuming [0,1]. Pixel×dims goes off-canvas → PIL crop collapses → `_load_face_thumbnail` returns None → gray avatar for ALL people. No exception, no log — just a silently wrong image.
**Lesson**: A geometry value crossing a module boundary needs its UNIT in the contract, not just its shape. "xywh" is ambiguous; "xywh normalized [0,1]" is not. Helpers named "normalize" must actually normalize.
**Prevention**: `_normalized_bbox` is now the single normalizer (uses spec-040 `bbox_*_ratio`/`image_*_px`); consumers guard `max(bbox) > 1.5`; `tests/api/test_people_service_bbox.py` asserts [0,1] output. SIGHTING-104.

### 2026-06-06: `st.dataframe` row-select is NOT "click the thumbnail" (3× user frustration)
**Root cause**: v2 used `st.dataframe(on_select="rerun", selection_mode="single-row")` + `ImageColumn` for "clickable thumbnails." Glide-data-grid renders on a canvas and only the ~20px row-select **checkbox column** fires the selection event — clicking the thumbnail or any data cell does nothing. Users reported "I can't click on faces/images" three separate times because the only working target was invisible.
**Lesson**: For click-to-open in this Streamlit app, use a real `st.button("Open")` under each thumbnail (the `face_grid.py` pattern), not dataframe row-select. Bonus: real buttons are Playwright-addressable, so the click path gets actual e2e coverage (scenarios J/K) — the canvas never could.
**Prevention**: spec-083 added `face_pick_grid` / `image_pick_grid`; auto-memory `feedback_clickable_buttons.md`.

### 2026-05-15: Long pointless explanations are unacceptable
**Root cause**: Repeated user feedback ("I didn't understand anything", "this isn't simple", "you're again opting for long unclear explanations") on responses that buried the answer under recap, framing, and symmetric "what was supposed / what actually" templates.
**Lesson**: Direct answer first. One short paragraph or tight bullets. No restating the question. No "let me explain". Caveats only if asked.
**Prevention**: Pasted to auto-memory (`feedback_concise.md`) so future sessions inherit it.

### 2026-05-15: "Plumb the field through" needs an upstream producer
**Root cause**: spec-033 P-C C-1 removed the bridge's hardcoded force-disable of `blur_min` on the assumption that `face_cluster_bridge.faces_to_face_records` could recover `blur_score` from `context.insightface_faces`. It can't — the active InsightFace pipeline has no blur-scoring step. So every FaceRecord's `blur_score` stayed 0.0 and `cluster_people.blur_min=50.0` from `configs/pipeline.yaml` rejected 100% of faces (SIGHTING-061).
**Lesson**: A boundary fix that "stops dropping the field" is only valid if a producer is actually writing the field somewhere upstream. Removing the downstream force-disable BEFORE verifying upstream computation = silent total failure. The pose 3-tuple has the same issue (only a scalar `pose_score` exists; the bridge can't synthesize yaw/pitch/roll), saved only by the fact that the QualityGater is permissive when pose=None.
**Prevention**: When unlocking a gate at a boundary, audit both ends: (a) does an upstream step compute the field? (b) does the bridge read it under the right dict key? If either is missing, the bridge must pin a permissive default with a docstring explaining what's missing. Architecture test asserts the docstring stays in place so the pin can't be "fixed back" without the upstream step landing first.

### 2026-05-09: Strict-write contracts catch real producer-side bugs
**Root cause**: While building the new `RunExporter` for spec-030, the strict-key check (`merge_log[i] keys must equal MergeDecisionRow.field_names()`) refused to accept the on-disk `merge_log.json` from `face_clustering_20260508_000446`. Investigation found 4 rows in the terminal iteration missing `actually_merged` — the early-return path in `merge.py:_select_best_merge` skipped the stamping step when no valid merges existed. SIGHTING-057's fix had stamped `actually_merged` only on the winner-selection branch, leaving the no-winner branch incomplete.
**Lesson**: A strict-write that rejects unknown / missing keys is a contract enforcer, not a nuisance. The first thing it caught was a real bug that would otherwise have stayed hidden behind a `dict.get(key, default)` call. Default values mask producer bugs as long as the consumer happens to be tolerant.
**Prevention**: Keep `_strict_validate_merge_log` strict. Resist any request to add `dict.get` defaults to the writer. The fix is to make the producer correct, not the writer permissive.

### 2026-05-09: Duplication is the disease, schema mismatch is the symptom
**Root cause**: SIGHTING-058 first appeared as "DB schema is missing 5 columns vs the JSON". The instinct was to add the columns or "prefer JSON". Both miss the point. The architecture wrote the same logical data (merge log) to two places (JSON + SQLite) with no declared owner; whichever copy the loader picks would have its own drift over time. Fixing the symptom would have left the structure that produces the symptom.
**Lesson**: When the same fact is written to two stores, one of them is structurally wrong — pick the one that matches the data shape (relational → SQL; bulk numeric → npy; blob → file) and delete the other. Existence-check fallbacks (`if foo.exists(): use foo else bar`) are a tell that no one declared an owner.
**Prevention**: spec-030 proposes a single `RunExporter` (writer) and `RunStore` (reader); Phase 4 deletes legacy artifacts; tests guard against new `if .exists()` chains in `RunStore` and against direct file reads in `app/`.

### 2026-05-02: Do not report a feature as done when you know it's unfinished
**Root cause**: Bounding boxes were discussed 3+ times, planned for 4 locations (popup, People, Explore, Results), but only implemented in 1 (People detail). Each time, reported "done" knowing the other 3 were skipped. The CLAUDE.md rules allowed this because they checked for bugs but not for known-incomplete work.
**Lesson**: If you know a feature needs to be in 4 places and you only did 1, say "25% done" — do not say "done." Either finish the work or be explicit about what's missing.
**Prevention**: Added rule 7 to CLAUDE.md Delivery Quality.

### 2026-05-01: Never return to user with partial fixes — fix everything in one pass and verify end-to-end
**Root cause**: Repeatedly shipped fixes that addressed one symptom but left others broken, requiring 10+ iterations for simple sightings. Example: fixed person naming but didn't check bounding boxes. Fixed step_decisions in DB but not in API schema. Added thumbnails to Explore but not to Scene Clustering.
**Lesson**: When the user reports N issues, fix ALL N in one pass. Then restart the app, run Playwright against the real app, take screenshots, and visually verify every fix before reporting. The user should never be the one discovering that a fix didn't work.
**Prevention**: Added "Delivery Quality" section to CLAUDE.md with a 6-step checklist that must be completed before reporting completion to the user.

### 2026-05-01: Exploration UIs are useless without image thumbnails
**Root cause**: Built Explore tabs as pandas DataFrames with filenames and numbers. No thumbnails, no click-to-inspect, no visual context. Users need to SEE the images to understand pipeline decisions.
**Lesson**: Every UI that references an image must show that image inline. The face_clustering app already does this correctly (face crops in every table, popup on click). Should have reused that pattern.
**Prevention**: Before shipping any image-related UI, verify: (1) can the user SEE the image? (2) can they CLICK for details? If no, the UI is incomplete.

### 2026-05-01: Step decisions not reaching Explore page despite being emitted
**Root cause**: Added `step_decisions` to `get_result()` but `list_results()` (which Explore actually calls) may not include it. The field exists in DB but the API method the UI calls doesn't return it.
**Lesson**: When adding a field to the data pipeline, trace the FULL path from write to read. Verify every API method that could return this data. Write an integration test that runs the pipeline AND reads the result back.

### 2026-04-30: config.get("key", default) is useless when the YAML explicitly sets the key
**Root cause**: Fixed `blur_min` by changing `config.get("blur_min", 0.0)` default from 50 to 0. But `pipeline.yaml` had `blur_min: 50.0`, so `config.get()` found the YAML value and returned 50. The "fix" did nothing — quality gating still rejected 100% of faces for 3 iterations of debugging.
**Lesson**: When a bridge between subsystems must FORCE-DISABLE a parameter (not just default it), hardcode the value directly instead of using `config.get()`. `config.get(key, default)` only uses the default when the key is ABSENT, not when it has an inappropriate value. Write a test that exercises the full pipeline chain (quality gating → graph → clustering → labels) and assert non-trivial output.
**Prevention**: Added `test_multiple_identities_produce_multiple_clusters` that runs the full `_run_face_cluster_knn` with synthetic data and asserts multiple clusters. This test caught the bug immediately when the previous "fix" didn't.

### 2026-04-30: In Streamlit, variable defaults must come BEFORE conditional widget blocks
**Root cause**: `fc_K = 5` was placed AFTER the `fc_K = st.slider(...)` conditional block, overwriting the slider value. The config dict always had `K=5` regardless of user input.
**Lesson**: In Streamlit's top-to-bottom execution model, initialize all variable defaults at the top of the section, then let conditional widget blocks override them. Never set defaults after widget rendering. This class of bug is invisible in the UI (slider shows correct value) but causes wrong behavior (config uses wrong value).
**Prevention**: Added AppTest-based regression test (`test_fc_K_slider_value_reaches_config_dict`) that captures the actual config dict via `_start_pipeline` interception and asserts the value matches the slider.

### 2026-04-30: Bridge functions between subsystems must disable quality gates that depend on unavailable inputs
**Root cause**: `_faces_to_face_records` in `cluster_people.py` correctly defaulted `blur_score=0.0` (unavailable from main pipeline), but `FCConfig` defaulted `blur_min=50.0`, silently rejecting 100% of faces. The step returned all-noise with no exception — just a WARNING log invisible in the UI.
**Lesson**: When bridging two subsystems, explicitly audit which quality thresholds depend on fields the source system doesn't populate, and default those thresholds to "disabled" (0.0, None) in bridge context. Silent degenerate output (0 clusters, all noise) is harder to diagnose than a crash.
**Prevention**: Add post-step sanity checks (degenerate output alerts) to pipeline engine; surface as warnings in UI. File: feature request "Pipeline Protective Layer".

### 2026-04-27: st.dataframe is incompatible with per-row inline images + action buttons
**Root cause**: Replacing per-row `st.columns` rendering with `st.dataframe` eliminates the ability to embed images and interactive buttons inline. The performance problem (too many widgets) and the UX requirement (inline images + per-row buttons) are in direct conflict — switching to `st.dataframe` solved one but broke the other.
**Lesson**: Before replacing a rendering approach for performance reasons, explicitly verify that the replacement supports all required interactive features. `st.dataframe` is appropriate for read-only browsable data; labeling UIs with per-row actions need a different strategy.
**Prevention**: The correct fix is to benchmark removing `st.rerun()` from fragment button handlers first (the cheapest change), before redesigning the rendering model.

### 2026-04-27: p10_cross_dist ~ 0.60 is the empirical merge/reject threshold
**Observation**: Inspecting cluster pairs in the Label Verification tab, p10_cross_dist ≈ 0.60 reliably separates merge candidates from rejects. P10 is robust because it discards the noisiest 90% of cross-pair distances (bad poses, occlusions) and focuses on the closest subset.
**Implication**: p10 < 0.60 alone is a strong single-feature baseline. The ML model's value is in the edge cases — where size, intra-cluster compactness (inter_over_intra), or distribution shape (p10_over_p50) override the simple threshold.
**Action**: Added P10_THRESHOLD = 0.60 to both EDA notebooks with distribution plots and F1 sweep. Added derived features: p10_over_p50, inter_over_intra.

### 2026-04-25: Features should measure pair relationship, not dataset properties
**Root cause**: t_local and t_global measure how spread out clusters are (a property of the dataset/algorithm), not how similar two clusters are to each other. The ML model used them as proxies for "which dataset is this" rather than learning merge-relevant patterns. Similarly, blur, pose, and area features describe face quality, not inter-cluster distance.
**Prevention**: Restrict ML features to those that directly measure the relationship between two clusters: distance metrics (min_exemplar_dist, min_cross_dist, percentiles), merge consequences (post_merge_diameter, diameter_expansion), and evidence breadth (support_fraction).

### 2026-04-25: t_global is constant per run — leaks run identity into ML models
**Root cause**: `t_global` (median of per-cluster P90 intra-exemplar distances) is computed once per run and broadcast to every pair. In multi-run training, the model uses it as a run identifier, not a per-pair merge signal. Similarly, duplicate runs (identical merge decisions under different names) inflate training data without adding information.
**Prevention**: Use ratio features (`dist_over_t_global`) instead of raw `t_global`. Hash merge decisions to deduplicate runs before training. Always validate that features vary per pair, not just per run.

### 2026-04-25: Relative notebook paths break when notebooks move to subdirectories
**Root cause**: `eda_merge_explore.ipynb` used `Path("../results/Germany_18")` — correct when the notebook was in `notebooks/` but wrong after moving to `notebooks/face_clustering/`. All crops appeared "missing" because the path resolved to a non-existent directory.
**Prevention**: Use `PROJECT_ROOT = Path("../../")` relative to the notebook's known depth. Always verify resolved paths with `path.resolve()` and print them for debugging.

### 2026-04-25: Merge labeling must use transitive closure, not direct merge-log lookup
**Root cause**: The merge pipeline iteratively merges clusters — if A+B merge (iter 1) and then A+C merge (iter 2), the merge log records (A,B) and (A,C) but not (B,C). Feature computation uses pre-merge cluster IDs, so pair (B,C) exists in the feature matrix but gets incorrectly labeled as "reject" (false negative).
**Prevention**: Use union-find on merged pairs to build transitive closure before labeling. Any pair whose clusters end up in the same identity group should be labeled positive.

### 2026-04-24: Hardcoded magic numbers in view layers mask config-driven behavior
**Root cause**: `merge_threshold = 0.45` was hardcoded in `cluster_view.py` and `run_overview.py` instead of reading the actual `merge_candidate_threshold` from the run's config. User's config had 0.84 but UI showed 0.450, causing incorrect merge candidate flags.
**Prevention**: View/analysis modules must never hardcode thresholds — always read from `result.summary["config"]`. When adding a configurable threshold, grep for hardcoded values in all consumers. Consider adding a contract test that verifies view outputs change when config values change.

### 2026-04-24: Quality gate fields computed and persisted but never consumed by gating logic
**Root cause**: `det_score` was captured in `FaceRecord`, exported to `faces.csv`, and visible in the UI, but `QualityGater._evaluate_gates()` was never updated to include it as a gate. The field lived in two different modules (types + quality) with no mechanical link forcing them to stay in sync.
**Prevention**: When adding a new per-face quality metric to `FaceRecord`, immediately add a corresponding gate entry to `_evaluate_gates()` — or add a comment explaining why it is intentionally not gated. Never let a quality signal be "computed but not gated" silently.
**Lesson**: "Decisions computed then discarded" (see 2026-04-22 entry) applies to consumers too: a persisted field that is displayed but not acted on is a latent quality regression.

### 2026-04-23: App refactors invalidate test import paths and AppTest APP_PATH simultaneously
**Root cause**: Refactoring `app/face_clustering.py` (monolith) to `app/face_clustering/` (package) changed 3 categories of test dependency: (1) `APP_PATH` constant in AppTest tests, (2) import paths for functions that moved to submodules, (3) `patch()` target strings. All three failed silently until the test suite was run.
**Prevention**: After any app restructuring, grep for old module path in `tests/` before declaring the refactor done. E2E browser tests that require a live server must be excluded from the default pytest run via `addopts = "-m 'not e2e'"` and a registered mark.
**Lesson**: `AppTest` from `streamlit.testing.v1` runs in the same process — `patch()` works — but only if the patch target matches the module's actual import binding (patch where used, not where defined).

### 2026-04-23: Output-path uniqueness must be enforced at the allocation site, not at the call site
**Root cause**: Every action-dispatch in the app independently computed output paths using convention-based naming (e.g. `merge_remerge_<n>`). No central actor checked for existence, leading to silent overwrites (SIGHTING-025).
**Prevention**: `allocate_run_dir` is now the single path-allocation authority; it atomically reserves paths via a DB table with a UNIQUE constraint. All dispatch paths call it instead of computing their own paths.
**Lesson**: "Unique path" logic must be in a single function with an atomic reservation contract — never duplicated across callers.

### 2026-04-22: "Decisions computed then discarded" is a recurring bug pattern
**Root cause**: Spec 012 identified that `QualityGater`, `D10ExemplarSelector`, and `InsightFaceEmbedder` all compute rich per-face data (gate verdicts, d10 values, det_score) that is consumed transiently but never persisted. The same pattern led to SIGHTING-022 and SIGHTING-024. Each new pipeline stage must expose its verdict in output files, not just use it internally.
**Prevention**: Rule: every pipeline stage that makes a decision must write evidence for that decision to the stage's output file before returning. No stage should have side-effect-only decisions.

### 2026-04-22: Apply + Remerge with relaxed config silently absorbs noise into manually-merged clusters
**Root cause**: In `Noa2_5_1/merge_remerge_1`, the user approved 14 pairs that correctly merged 8 base clusters (183 core faces). The subsequent "Apply + Remerge" ran `pipeline.recluster` with much looser config than the base run (`distance_threshold=0.35 → 0.5`, `K=5 → 50`, `merge_exemplar_threshold=0.35 → 0.52`). The loose kNN graph absorbed ~160 previously-noise faces — including face 765, top exemplar of base cluster 9 (a different identity) — into the mega-cluster, which grew 183 → 343. The user had **no visibility** that (a) config changed vs the parent run, or (b) the cluster's membership grew dramatically from non-approved sources.
**Prevention**: (1) Show config **diff** vs parent run in the History tab before any Apply + Remerge. (2) Flag clusters whose size changes >50% between runs. (3) Record per-face "joined_via" lineage (original clustering vs remerge kNN absorption) so the user can distinguish deliberate merges from threshold-driven absorption.
**Also surfaced**: Our 4-gate heuristic was pessimistic on the correct merges (e.g. `1↔10` with `n_gates_passed=1, margin_gap=-0.21` was a legitimate same-person pair). Gate evidence is a weak signal near the decision boundary — ML model (spec 010/011) is the right direction; user annotations on confirmed merges should feed back as positive training pairs.

### 2026-04-22: Run directory naming collides across sessions; no overwrite protection
**Root cause**: Apply + Remerge names its output `merge_remerge_<n>` by fixed convention. When invoked twice from different parent runs within the same album, the second invocation silently overwrites the first. `merge_log.json` went from 41 KB of real decisions to `[]` as a result.
**Prevention**: Central run-naming helper that checks for existence and auto-suffixes (`_2`, `_3`, ...); all session actions must route through it rather than constructing directory names locally. See SIGHTING-025.

### 2026-04-21: ML feedback loops require explicit source tracking, not just label filtering
**Root cause risk**: When ML model pre-fills decisions and those decisions are saved to the training DB unmodified, the model trains on its own predictions — a feedback loop that degrades diversity. A pure label filter (`decisions == "approve"`) does not distinguish human from ML-sourced decisions.
**Prevention**: Track decision source (`"human"` vs `"ml"`) in a parallel `merge_decision_sources` dict. Training DB writes filter on `sources.get(key) == "human"` only. When a user overrides an ML suggestion, the source changes to `"human"` and that pair IS saved — this is the correct signal. Undecided pairs (absent from decisions) are also excluded automatically since they have no source key.

### 2026-04-21: `compute_ml_merge_view` must surface `pair_features` for downstream rendering
**Root cause**: Feature contribution display in gallery cards requires the per-pair `ClusterPairFeatures` objects computed inside `compute_ml_merge_view`. Initially these were discarded after prediction. Adding `pair_features: Optional[Dict] = None` to `MergeAnalysisView` and populating it in the function avoids re-computing features on demand in render code (which would be expensive and duplicate logic).
**Prevention**: Any async compute function that produces intermediate data needed by the rendering layer should include that data in its return value, not require a second compute call. Store expensive results as session state once, read many times.

### 2026-04-20: Snapshot writers must apply user decisions before writing, not just store them as metadata
**Root cause**: `save_manual_merge_snapshot` saved `approved_pairs` in `pipeline_run.json` metadata but wrote `faces.csv` from the unmodified `merged_cluster_result` (ConservativeMerger output). The remerge pipeline loaded this file and ran ConservativeMerger again from the same state, rejecting the same pairs the user had approved.
**Fix**: Apply `approved_pairs` via union-find to produce new cluster assignments BEFORE writing any output files. Metadata storage is for audit/lineage, not for deferred execution.
**Prevention**: Any writer that accepts user decisions must apply those decisions to the data state immediately. "Save for later" patterns that pass decisions through a pipeline stage without applying them first are a recurring bug class. Add a test that reads the writer's output and asserts the decisions are visible in the data (not just in metadata).


### 2026-04-18: Remerge _load_source_remerge must populate cluster_stats before merge stage runs
**Root cause**: `_load_source_remerge` in pipeline.py set `cluster_stats={}` when constructing the `ClusterResult` from a snapshot. The merge stage's `_evaluate_merge_evidence` accesses `cluster_result.cluster_stats[cluster_id_a]` without `.get()`, causing `KeyError(cluster_id)`. The error message was just the cluster ID integer (e.g., "1"), making it cryptic: "Stage 'merge': 1".
**Fix**: Compute `cluster_stats` (diameter, median_dist, etc.) from the distance matrix for each cluster in `_load_source_remerge`. Also made merge.py defensive: `cluster_result.cluster_stats.get(cluster_id_a, {}).get('diameter', 0.0)`.
**Prevention**: Any code path that constructs a `ClusterResult` must populate all fields that downstream stages depend on. `cluster_stats={}` is never safe — downstream code assumes the dict is keyed by cluster_id.

### 2026-04-18: E2E tests that run FaceClusteringPipeline pollute the production DB
**Root cause**: Every `FaceClusteringPipeline().run(...)` call writes to `~/.sim_bench/sim_bench.db` because `run_history_db.get_db_path()` had no test override. 200 stale pytest-temp-dir entries accumulated, appearing in the app's History tab with non-existent output paths ("remerged", "remerged_ex", etc.).
**Fix**: Added `tests/face_clustering/conftest.py` with session-scoped autouse fixture patching `get_db_path` to a temp DB. Deleted 200 stale entries from production DB. `test_pipeline_history_hook.py` per-test monkeypatch correctly overrides the session fixture.
**Prevention**: Any module writing to a shared singleton (DB, cache) must have its path injectable. New pipeline-running tests must verify they write to isolated storage — add conftest pattern to all future test suites that exercise the pipeline.

### 2026-04-17: E2E test assertions must account for quality gate effects on test data
**Root cause**: `test_produces_three_clusters` asserted exactly 3 clusters for 3 persons, but 2 of person_2's 3 images have poses outside production thresholds (roll=35.8°, yaw=-30.3°). Only 1 core face from person_2 survived, which can't form a cluster (min_cluster_size=2). The test was always wrong for this data.
**Fix**: Changed assertions to "one cluster per person with ≥ 2 core faces" — derived from the data rather than assuming all persons have enough quality images.
**Prevention**: E2E test data must include ≥ 2 frontally-facing images per person (yaw<30°, pitch<25°, roll<25°). Add a test fixture validator that checks core-face counts before running clustering assertions.

### 2026-04-17: Pipeline runs never recorded in history DB
**Root cause**: `start_action("pipeline_run")` / `complete_action` were never called in the app's worker done/error blocks; only `merge_apply` and `model_load` were wired up.
**Fix**: Added `start_action` before `_AsyncState.start()` and `complete_action`/`fail_action` in the render-thread done/error blocks. Stored action_id in session_state; cleared to `None` after recording to prevent double-writes.
**Prevention**: When adding a new DB-tracked action type, immediately wire up start+complete+fail in the same PR. Add an integration test that asserts the action appears in `list_actions` after a run.

<!-- Format:
### YYYY-MM-DD: Brief title
**Root cause**: What caused the issue
**Prevention**: How to avoid in future
-->

### 2026-04-17: Stale done-worker silently hijacks History-loaded result
**Root cause**: Recluster tab promotion condition `pipeline_result.output_dir != output_dir_str` fires on every rerun, including after History loads a different run. First attempted fix (clearing `recluster_worker` in `_invalidate_run_caches()`) introduced a regression: Run tab's done-handler also calls `_invalidate_run_caches()` when `pipeline_result is None`, clearing a freshly-started recluster worker.
**Correct fix**: Track `recluster_promoted_dir` separately; only promote a recluster result once per unique output dir. Never add an active worker to `_invalidate_run_caches()` — use per-result tracking instead.
**Prevention**: Promotion logic for any worker must be idempotent (one-shot per result). Use a `promoted_dir` flag in session_state rather than comparing against live widget values.

### 2026-04-11: Questions are not implementation requests
**Root cause**: User asked "do changes require a full rerun?" — a pure question. Claude treated it as an implicit request and added a fallback code change, then reverted it when corrected, compounding the problem.
**Prevention**: CLAUDE.md now has an explicit rule: never write/modify/revert code unless the user specifically asks. Answer questions with answers.

### 2026-04-08: Every index that goes into a CSV must be a real ID, not a positional index
**Root cause**: `export.py` remapped cluster membership from graph-local indices to face-list indices (lines 52-62), but wrote `exemplar_face_ids` raw from `cluster_result.exemplars` without the same remap. Same class of bug as SIGHTING-015 — two index spaces (graph-local 0..n_core-1 vs face_ids) coexist, and any consumer that skips the translation gets wrong data.
**Prevention**: (1) Any value written to a CSV column with "id" in the name must be verified as a real entity ID, not a positional index. (2) Contract test: for every writer, assert that IDs in the output exist in the reference data (e.g., exemplar_face_ids are members of the cluster). (3) The pattern of "remap clusters but forget exemplars" suggests the remap logic should be a single function applied to the entire ClusterResult, not separate per-field code in the export.

### 2026-04-07: Code added between stages must be inside error handling — or it becomes invisible on crash
**Root cause**: SIGHTING-015 fix added a remap block between exemplars and export stages, outside any try/except. It used `np.full()` but `numpy` was never imported. NameError killed the process; `pipeline_run.json` stayed `status: "running"`, `error: null`. No stage recorded the failure. Telemetry showed exemplars "done" and export never started — but no error.
**Prevention**: (1) Never put code between stage try/except blocks — either fold it into an adjacent stage or make it its own stage. (2) Use a single `_execute_stage()` runner so there's no way to forget wrapping. (3) Add a `_finalize()` safety net that marks any still-"running" record as "failed". (4) Declare all stages upfront as "pending" so you can see which never started.

### 2026-04-07: History tab must validate run completeness before allowing load
**Root cause**: Pipeline run Germany_6 crashed after exemplars stage but before export. `pipeline_run.json` existed with `status: "running"`, so History tab listed it. User clicked "Load" and got cryptic `FileNotFoundError: faces.csv not found`. No indication the run was incomplete.
**Prevention**: Always check both run status AND required output files before enabling load actions. Show explicit warning with missing file list and disable the button. Never trust `pipeline_run.json` presence alone as proof of a successful run.

### 2026-04-07: Two code paths producing the same data must use the same index convention
**Root cause**: `pipeline.py` returned `ClusterResult` with graph-local node indices (0..n_core-1). `loader.py` rebuilt it from CSV with face-list indices. Both paths feed the same analysis views, but one was wrong. All live-run cluster displays showed random faces; history loads were correct. Bug was invisible for months because most testing used history loads.
**Prevention**: When two code paths produce the same data structure, add an assertion that validates the invariant (e.g., `assert all(idx < len(faces) for nodes in clusters.values() for idx in nodes)`). The loader should be the reference implementation — test that `pipeline.run()` output matches `load_pipeline_result(output_dir)` in a round-trip test.

### 2026-04-05: Check what a model already produces before building a replacement
**Root cause**: InsightFace buffalo_l has always run `1k3d68` and returned `face.pose`. Instead of reading that field, embedding.py implemented a broken 5-point heuristic. The heuristic was so wrong that the quality gate was disabled entirely. The fix was one line.
**Prevention**: When integrating a model, print all attributes it returns before writing any downstream logic. Never assume a model only produces what the docs highlight.

### 2026-04-04: Persist model outputs at export time — never re-run a model to reload results
**Root cause**: `export.py` saved cluster assignments and crops but not embeddings. `_load_result_from_dir` in the app then had to re-run InsightFaceEmbedder (minutes of work) to reconstruct embeddings for analysis views. This was not an intentional design — it was an omission that was patched with a workaround instead of fixed at the root.
**Prevention**: Any output that a downstream consumer (app, analysis, training) will need must be written to disk by the export stage. If a consumer is re-computing what a producer already computed, that is a sign of a missing export. Rule added: export stage owns all persistent data; consumers load, never recompute.

### 2026-04-04: Session state must never be written from a background thread
**Root cause**: `_run_pipeline` wrote to `st.session_state` from inside a daemon thread. Streamlit's session state is tied to the render context; writes from background threads cause `ScriptRunContext` warnings and may silently fail under concurrent renders.
**Prevention**: Background thread stores result in `worker.result`. Render thread reads `worker.is_done` and applies results to session_state. This is now codified in the CLAUDE.md async pattern.

### 2026-04-04: Reader must be tested against writer — never assume a file format
**Root cause**: `_crop_for_face()` assumed `crop_manifest.json` had format `{id: {crop_path: ...}}`. Actual format written by `crops.py` is `{id: "path_str"}`. No test exercised the read path. The writer and reader were never co-tested: tests verified the writer (crops.py), and tests verified the analysis layer (analysis_views.py), but nothing tested that the app UI could actually load a crop image from the manifest.
**Prevention**: (1) For every file format shared between a writer module and a reader module, add a contract test that writes via the writer and reads via the reader in the same test. (2) Any function that reads a persistent file format is not tested until the test opens the actual file and validates the data type of each field — not just that the file exists. (3) CLAUDE.md rule: "Before writing any code that reads a file written by another module, read that module's writer first."

### 2026-04-03: Test data shape must match production data shape — solo portraits hide multi-face bugs
**Root cause**: `face_id_counter` is a local variable inside `detect_and_embed()`, resetting to 0 per call. Pipeline calls it once per image. Bug was invisible in 9 solo-portrait E2E tests because (a) 1 face/image means face_id=0 always, (b) clustering uses list index not face_id, (c) purity/completeness tests use `image_path` not face_id. 1230 real photos exposed it immediately — only 12 unique IDs across 1103 faces.
**Prevention**: E2E test data must include at least one group photo (multiple faces per image). Always add a `face_id uniqueness` assertion. After any pipeline fix, validate on real album data before declaring done — not just synthetic single-face data.

### 2026-04-01: Optional dependencies that fail silently can reject 100% of data
**Root cause**: `QualityGater` used SixDRepNet for pose estimation. When unavailable, all faces got `pose=None`. The pose check only ran when `pose is not None`, so it was silently skipped — but the bug was that landmark-based heuristic poses (stored earlier in FaceRecord) had inflated pitch/yaw values that failed strict thresholds, causing all 1094 faces to be rejected. No fatal error, just `core=0`.
**Prevention**: (1) When an optional dependency is unavailable, log a clear one-time WARNING stating which filter is being skipped. (2) Add a `require_pose` config flag — default False so the pipeline degrades gracefully. (3) After quality gate, assert `len(core_indices) > 0` immediately and raise with a helpful message listing which thresholds were active. Never let the pipeline silently produce zero core faces.

### 2026-04-01: A "library" without a single entrypoint is not a library — it's a collection of scripts
**Root cause**: face_cluster/ had 10+ modules with good algorithms but no `FaceClusteringPipeline` class. Every consumer (scripts, notebooks, apps) had to re-implement the orchestration sequence, each time slightly differently. Two required stages (`crops.py`, `export.py`) were referenced in the spec but never built. Result: working parts that don't compose.
**Prevention**: For any ML sub-package, define the public API first (`pipeline.py` with a single `run()` method) before implementing stages. The pipeline class is the integration test for the entire sub-package. If it can't be written in <150 lines, the stage APIs aren't clean enough.

### 2026-03-30: Embedding corruption - regeneration script loaded cached data instead of computing fresh
**Root cause**: User reported clustering showing wrong similarities (face 545 similar to 546 instead of 569/573). Investigation revealed stored embeddings in `.npy` file were corrupted (likely face ID offset during original extraction). Critical bug: `regenerate_embeddings_from_crops.py` script had hidden code path that loaded pre-existing embeddings instead of computing fresh from image pixels - ALL 3 regeneration attempts produced IDENTICAL corrupted output (100% match). Only an isolated test in clean directory (no pre-existing .npy files) produced correct embeddings, proving face crops were fine and extraction works correctly.
**Prevention**: (1) **Never trust "regenerate" scripts without verification** - check that output differs from input by comparing embeddings numerically. (2) **Add mandatory validation after extraction**: randomly sample 10 faces, re-compute embeddings fresh, assert cosine similarity > 0.95 between stored and fresh. (3) **Fix regeneration script**: remove ANY code paths that can load cached/pre-existing embeddings - force fresh computation from image pixels only. (4) **Content-based verification**: Store crop image hash alongside embedding, validate they match when loading. (5) **Visual inspection in release process**: Generate HTML report showing face crops + distance matrices for manual spot-checks. (6) **Run validation tests on production data**, not just synthetic test data. See detailed analysis: `docs/EMBEDDING_CORRUPTION_ROOT_CAUSE_ANALYSIS.md`

### 2026-03-23: Never use loop counters for file identifiers
**Root cause**: SIGHTING-006 - `save_face_crops()` used `saved_count` (incremental counter) for crop filenames instead of metadata index. When first 2 faces failed validation, all subsequent faces saved with -2 offset: metadata[2] → face_0000.jpg (should be face_0002.jpg). Created permanent mismatch between array indices and filenames.
**Prevention**: (1) Always use stable identifiers from source data (face_id, metadata index), never incremental counters that skip failures. (2) Add validation immediately after saving to verify filename → data correspondence. (3) Add unit tests that simulate partial failures. (4) Document in code: "Use index from metadata, not saved_count - preserves alignment even when some saves fail."

### 2026-03-06: Transitive closure in kNN graphs creates mixed clusters
**Root cause**: Connected components on kNN graph groups A-B-C even if A≠C. Face B acts as "bridge" between two different people if it's similar enough to both (within threshold). Initial clustering (kNN + connected components) created mixed-identity pre-clusters before any merging happened.
**Prevention**: (1) After connected components, check cluster coherence (diameter, outlier detection), (2) Add post-clustering pruning stage to remove bridges/outliers, (3) Build diagnostics showing kNN neighbors and graph paths to understand WHY incorrect faces clustered together, (4) Consider tighter initial threshold or two-stage clustering (strict → merge).

### 2026-03-06: Don't skip diagnostics when debugging complex ML pipelines
**Root cause**: When merge analysis showed over-merged clusters, initially assumed merge stage was the problem. Built merge diagnostics, only to discover the real issue was earlier (initial clustering). Wasted time optimizing wrong stage.
**Prevention**: For multi-stage ML pipelines, always validate EACH stage's output before proceeding. (1) Check pre-merge clusters first, (2) Then check merge decisions, (3) Build diagnostics for each stage, not just final output. When output is wrong, trace backward through pipeline to find where error originates.

### 2026-02-28: Always compare outputs on identical inputs before declaring a mismatch
**Root cause**: Notebook used most recent embeddings (auto-selected), export script was run manually on older embeddings file. Comparison showed 45% mismatch, concluded "export script is broken". Actually both scripts were correct - just different inputs.
**Prevention**: When validating that script replicates notebook: (1) Run both on EXACT same input file (explicitly specify path, don't rely on "most recent"), (2) Compare row counts and metadata FIRST before comparing content, (3) Document which input file was used in output metadata. Comparison scripts should gracefully handle missing face IDs and different dataset sizes.

### 2026-02-27: Merge analysis - users need cluster-to-cluster distances, not just failure criteria
**Root cause**: User asked "why didn't clusters merge?" I provided `get_merge_decisions_df()` showing which criteria failed (Exemplar, Support, Margin, Diameter). User said "useless". They actually needed: (1) distance matrix BETWEEN CLUSTERS, (2) exemplar distances for all cluster pairs, (3) min/mean/max pairwise distances between cluster pairs. The merge_decisions_df only shows proposed candidates (exemplar_dist < 0.45), not WHY pairs weren't even proposed.
**Prevention**: For "why didn't X happen?" questions, provide the input data first (distances), then decision logic second (criteria). Create `get_cluster_distances()` returning DataFrame with: C1, C2, Exemplar_Dist (for proposal threshold), Min_Dist, Mean_Dist, Max_Dist. This shows "Cluster 4 and 23: exemplar_dist=0.52 > 0.45 → not proposed" directly. Mark this as the PRIMARY method for merge analysis in docstring.

### 2026-02-20: kNN + threshold + connected components prevents over-merging
**Root cause**: HDBSCAN density-based clustering can over-merge when embeddings form one large dense region (no clear density valleys). Parameter tuning (epsilon, min_samples) had no effect because the "wrong" merges happened at high density.
**Prevention**: Add post-clustering split phase: for each large cluster, build kNN graph, prune edges below similarity threshold, find connected components. This ensures every face pair in a cluster is connected through strong similarity paths - weak transitive chains get broken.

### 2026-02-20: Landmark labels are PERSON-relative, not image-relative
**Root cause**: After rotating face image, landmarks were being swapped `[1,0,2,4,3]` to "maintain left/right semantics". But L_eye/R_eye labels refer to the PERSON's left/right eye, not image position. The affine transform correctly maps person's left eye to reference template's left eye position regardless of where it is in the image.
**Prevention**: Never swap landmark indices after rotation. Landmark labels = anatomical identity. Only transform COORDINATES, not LABELS.

### 2026-02-19: Eye-line angle ≠ face orientation
**Root cause**: `compute_roll_angle()` uses `atan2(dy, dx)` on eye positions. This measures eye-line tilt, NOT whether face is upside-down. An upside-down face with level eyes returns roll_angle ≈ 0°.
**Prevention**: Face orientation requires checking spatial relationships: is nose BELOW eyes? is mouth BELOW nose? Implement `detect_face_orientation()` that returns 0°/90°/180°/270°.

### 2026-02-19: Single Responsibility - alignment/cropping/embedding must be separate steps
**Root cause**: `extract_face_embeddings.py` does detection format conversion + cropping + alignment + embedding extraction. Can't test any piece independently. Bug in alignment can't be isolated.
**Prevention**: One step = one responsibility. Create separate `align_faces`, `crop_faces` steps. Each step should be independently testable with unit tests.

### 2026-02-19: Always build debug panels showing all pipeline stages
**Root cause**: Face landmarks didn't match aligned crops because coordinates were from different stages (original image vs transformed output).
**Prevention**: For any ML pipeline, build visualization showing: (1) original input, (2) each intermediate transform, (3) final output. Catches coordinate system mismatches immediately.

### 2026-02-19: Document coordinate systems explicitly
**Root cause**: Confusion between pixel coords, normalized coords, and reference template coords led to landmark-face mismatch.
**Prevention**: Every function that handles coordinates should document: input coord system, output coord system, and any transforms applied. Use type hints like `landmarks_px` vs `landmarks_norm`.

### 2026-02-19: No "backward compatibility" fallbacks in pre-deployment code
**Root cause**: After refactoring face alignment into separate steps, added excessive if/else fallback logic "for backward compatibility" in extract_face_embeddings. This violated single responsibility and added untested code paths.
**Prevention**: In pre-deployment, the pipeline is deterministic. If step A produces output for step B, step B should require that output - no fallbacks. Fallbacks create untested paths and hide integration bugs.

### 2026-02-19: Session context loss leads to incomplete fixes
**Root cause**: After context compaction, specific details about UI bugs (which tabs were broken, what errors were shown) were lost. Made changes to backend code but didn't verify the actual UI issues the user reported.
**Prevention**: Before making fixes, explicitly confirm the specific symptoms with user. After fixing, ask user to test and report results. Don't assume "error handling" fixes unknown bugs.

## 2026-02-27: Store Metadata Paths, Don't Guess Them

**Problem**: Face clustering labeling app couldn't find face_crops directory when export location differed from source location (e.g., `results/training/Budapest_merged` vs `results/Budapest/face_crops`).

**Failed Approaches** (3 iterations):
1. Heuristic path guessing (check parent, check parallel dirs)
2. String matching on "training" in path parts
3. More complex heuristics with name suffix removal

**Why They Failed**: 
- Export directory names are arbitrary (`_merged`, `_test`, `_v2`, etc.)
- Heuristics are fragile and impossible to cover all cases
- No way to guess the original source from modified export names

**Root Cause**: Missing metadata - export didn't store where it came from

**Correct Solution**: Store source paths in metadata
- Added `embeddings_source` and `embeddings_dir` to export_summary.json
- Streamlit app reads from metadata FIRST
- Fallback to heuristics only for legacy exports
- Clear error message with re-export instructions if metadata missing

**Key Learning**: 
- **Always store paths as metadata** rather than reconstructing via string manipulation
- **Fail fast with helpful errors** - tell user how to fix (re-export) vs silent failures
- **Test end-to-end** - trace through actual usage patterns, not just happy paths
- **Heuristics are tech debt** - they work until they don't, then debugging is painful

**Prevention**: When exporting/transforming data that references external files, always save:
1. Source path (where data came from)
2. Timestamp (for cache invalidation)
3. Version (for format compatibility)

**Related**: Similar pattern needed for cache keys, model checkpoints, dataset configs
