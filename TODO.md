# TODO - Open Tasks

**Format:** `[STATUS] Task description | Date | Owner`

**Status values:**
- `[ ]` TODO - Not started
- `[>]` IN_PROGRESS - Currently working
- `[x]` DONE - Completed
- `[!]` BLOCKED - Waiting on something

## spec-123 share links — REVIEW.md follow-ups (2027-01-02)
- [ ] spec-123 F1: the miss limit keys on `request.client.host`, which behind Vercel -> Modal is the site's address, so it acts as one site-wide limit (20 unknown links a minute); forward the viewer's address from the site with a shared secret, or move the limit to the site (`sim_bench/public_api/share_routes.py::_caller`). Real links are never blocked by it. | 2027-01-02 | Claude
- [ ] spec-123 F2: two first `PUT /v1/albums/{id}/share` at the same moment race on the `share_links` primary key; the loser answers 500. Catch the IntegrityError and answer the winner's link (`shares.py::ShareLinks.put`). | 2027-01-02 | Claude
- [ ] spec-123 F3 (owner choice C5): signed photo addresses carry the storage key `jobs/<album id>/view/<file name>.jpg`; store display/view copies under random names so a shared link names no file. | 2027-01-02 | Claude
- [ ] spec-123 F4: after deploy, run the share flow on the live stack (Clerk on, real API, a phone not the owner's): create, open signed out, turn off; `scripts/check_share_live.py` or a Playwright run against staging (spec-122 W6). | 2027-01-02 | Claude

## spec-122 W1 (tester v0) — REVIEW.md follow-ups (2027-01-01)
- [ ] spec-122 F1: a person's page can't list their photos; the public API needs a per-person photo route (or people on each photo, spec-120 gap G2), then `web/app/albums/[id]/people/[pid]` shows them. | 2027-01-01 | Claude
- [ ] spec-122 F5: OpenAPI-typed `web/lib/api.ts` + stub service + contract test (T1.3); `ApiClient.saveLink` waits for the W0 download route (T0.3). | 2027-01-01 | Claude
- [ ] spec-122 F6: `/impeccable teach` with the owner to write `PRODUCT.md`, then run the impeccable critique on the tester screens (its setup gate refused without it). | 2027-01-01 | Claude
- [x] spec-122 F7: W0 routes for the live upload and delete: `POST /v1/uploads/{id}/resign`, `POST /v1/albums/{id}/purge`, `limits` on `GET /v1/me`, optional `name` on upload complete; then drop them from `PENDING_W0` in `web/tests/unit/contract.test.ts`. | 2027-01-02 | Claude (done 2027-01-02, W0 lane: all five routes, `PENDING_W0` removed)
- [ ] spec-122 F11: run the Postgres parity (`-m needs_neon`) over the W0 tests and check a real R2 save link downloads as a file (Content-Disposition) after the deploy. | 2027-01-02 | Claude
- [ ] spec-122 F12: owner decision: on withdrawing face grouping, keep existing albums' face data (built), remove it, or let new albums be made without people (the account card already says "Albums are made without people"). | 2027-01-02 | Owner
- [ ] spec-122 F14 (W2): owner answers the legal choices C1-C8 and approves the drafts (`specs/122-public-website/legal/review.html`); then flip each draft's `Status:` line, fill name / country / contact, rerun `node web/scripts/legal_words.mjs` + `legal_review.mjs` + md2html (T2.5). F12 is choice C2; the Account card now says what happens today ("stops new albums"). | 2027-01-02 | Owner
- [ ] spec-122 F15 (W2): SIGHTING-173: remove a purged album's feature-cache rows (face fingerprints) and its Modal job folder; expire `staged:` cache rows (choice C1). | 2027-01-02 | Claude
- [ ] spec-122 F16 (W2): waiting-list screen (403 `waiting_list` from `GET /v1/me`) and `configs/public.yaml` `site_origins` (T1.4 rest). | 2027-01-02 | Claude
- [ ] spec-122 F17 (W2): the real example albums after the owner's pick and consent: fixed files in a public storage folder (`ALBUMIFY_SHOWCASE_DIR` / `_TRIPS`), `scripts/check_no_photos.py` over `web/` (T2.2 rest). | 2027-01-02 | Owner + Claude
- [ ] spec-122 F10: split `web/lib/uploader.ts` (check / session / sender) if it grows past ~300 lines (SOLID S=3). | 2027-01-02 | Claude

## spec-125 W1-W3 — REVIEW.md follow-ups (2027-01-01)
- [ ] spec-125 F1: pass capture time into `TierPick.taken_at` in `score_review._tier_picks` so score ties break like the app (no effect on Slovakia; matters for burst shots with equal scores). | 2027-01-01 | Claude
- [ ] spec-125 F2: `PicksReviewBuilder._photo_entry` names thumbnails by stem, so `a.jpg` + `a.heic` in one run share one thumbnail; name by key when stems collide, or fail loudly. | 2027-01-01 | Claude
- [ ] spec-125 F3: build the Germany and Budapest labelling pages when their recorded runs finish (`--db D:/albumify-recorded/db/albumify.db`); the Budapest attempt `e3e0f783` failed at `triage_content` ("checkpoint url or path is invalid"). | 2027-01-01 | Claude
- [x] spec-125 F4 (done 2027-01-01 by the integrator): save the baseline `report.html` + `summary.md` and the `reports/EXPERIMENTS.md` entry (text in the lane hand-off; the implementing agent could not write report files). | 2027-01-01 | Claude

## spec-126 review gate v2 — REVIEW.md follow-ups (2027-01-01)
- [ ] spec-126 F1 (SOLID S=3): split `scripts/review_gate_lib/telemetry.py` into boundary detection (`boundaries.py`: routes, Modal, job handlers) and log coverage (`missing_parts`), so a new boundary kind does not touch the log rules. | 2027-01-01 | Claude
- [x] spec-126 F2 (done 2027-01-01, spec-120 gate v2 pass): `sim_bench/utils/boundary_log.py` `log_boundary`, `public_api/request_log.py` middleware; the 22 telemetry FAILs fixed. Was: a shared boundary-logging helper (`log_boundary(kind, id)` context manager in a generic module, name already in `TELEMETRY_WRAPPERS`) so routes do not each grow 3 log lines; then fix the 22 new-boundary telemetry FAILs of the baseline (`public_api/app.py` routes first). Needs a spec. | 2027-01-01 | Claude
- [x] spec-126 F3 (done 2027-01-01, spec-120 gate v2 pass: every baseline FAIL fixed, not only the worst 10). Was: ticket the baseline's worst 10 (`specs/126-review-gate-v2/updates.md`), starting with `serving/run_output.build_image_metrics` (complexity 43) and `public_api/deleter.py:247` importing the frozen owner API. | 2027-01-01 | Owner
- [x] spec-126 F4 (done 2027-01-01): `.claude/agents/spec-implementer.md` still says "walk all 8 sections"; make it 9 (agent config, left for the owner to change). | 2027-01-01 | Owner

## spec-120 gate v2 — REVIEW.md follow-ups (2027-01-01, SOLID threes and WARNs)
- [ ] spec-120 G1 (SOLID 3, `sim_bench/pipeline/context.py`): `PipelineContext` imports face_cluster `FilterContext`; the gate pass took `pipeline.context` out of the engine contract (pyproject) instead. Lift it: move the generic decision log out of `face_cluster/filter_context.py` and inject the filter registry, then list `pipeline.context` in the engine contract again. Owner may prefer to keep the reclassification. | 2027-01-01 | Owner
- [ ] spec-120 G2 (SOLID I=3, gate WARN "params"): group the >4-parameter functions into typed request objects: `scripts/picks_review/run_source._from_results`, `album/normalizer.classify`, `control/jobs.JobRepo.create`, `control/run_steps.end`, `pipeline/run.run_pipeline`, `public_api/deleter.AlbumDeleter.__init__`, `serving/curate_job.run_pipeline`, `serving/db_progress.__init__` (64 WARNs left, list in `specs/120-public-api-accounts/scorecard_gate_v2.md`). | 2027-01-01 | Claude
- [ ] spec-120 G3 (SOLID D=3, `sim_bench/album/best_picker.py`): `PickInputs.scores` is the pipeline context, because `sim_bench/pipeline/scoring` strategies read it; give the strategies typed score maps so the helper takes plain data. | 2027-01-01 | Claude
- [ ] spec-120 G4 (SOLID S/O=3, frozen owner API): `api/services/pipeline_service.py` facade and the 7 unlogged routes of `api/routers/pipeline.py`; add `install_boundary_logging` to the owner app only if the owner API is touched again. | 2027-01-01 | Owner
- [ ] spec-120 G5 (SOLID S=3): `public_api/app.py` (20 route closures in `create_app`: move to `APIRouter` modules per area), `public_api/uploads.py` (split create/complete from re-run), `serving/job_service.py` (split cancel/delete from the run flow), `serving/modal_app.py` (manifest: accept, or move image definitions once the tests stop reading its source). | 2027-01-01 | Claude
- [ ] spec-120 G6 (SOLID D=3, `public_api/people_edits.py`): the `PeopleEdits` mixin reads its host's `_sessions`, `_clock`, `limits`, `wording`; make it a class the repo holds (and adapt `test_people.py`'s `_editable` patch). | 2027-01-01 | Claude
- [x] spec-120 G7 (done 2027-01-01, `fix/170-heic-telemetry`: logs "skipped N of M files: <reason> xN", test `test_skipped_files_are_logged_as_counts_never_names`): `UploadStager` logs a skipped file's name (`serving/upload_stager.py`, "job %s: skipped %s"), against the telemetry rule "no photo file names"; log the count and reasons only (the job log row keeps the names for the user). | 2027-01-01 | Claude

## spec-120 W6c / T6.7a / W7 — REVIEW.md follow-ups (2026-12-28)
- [ ] spec-120 R1: one `_now()` / `_utc()` helper for `public_api/` and `serving/retention.py` (now 8 copies of `_now`, 2 of `_utc`; was hyg L6). | 2026-12-28 | Claude
- [ ] spec-120 R2 (F1 still open): move the people edits out of `album_repo.py` (611 LOC) into `public_api/people_edits.py`. | 2026-12-28 | Claude
- [ ] spec-120 R3: a deleted account still sees an album queued in the moment it was deleted (it is never started and is purged with the account); hide it in the reads too if the website shows it. | 2026-12-28 | Claude

## spec-118 launch slice — REVIEW.md follow-ups (2026-12-06)
- [ ] spec-118 F1: split `sim_bench/pipeline/steps/select_best.py` (635 lines) into a thin step + a `face_cluster`-style selection helper with `calc()` (spec-053 convention; pre-existing size). | 2026-12-06 | Claude
- [ ] spec-118 F2: release note — deploy the Modal worker before an API whose `pipeline.yaml` adds `cluster_scenes.max_gap_hours` (`extra="forbid"` in older workers); never start a second-branch API against the shared DB without restoring the `default` profile after. | 2026-12-06 | Claude
- [ ] spec-118 F3: decide whether a near-duplicate must also share the pick's who's-in-it group (level-2 face subcluster); today only same scene + similarity + time. | 2026-12-06 | Owner
- [ ] spec-118 F4: wire `AlbumTiers` into `PublicAlbumRepo.photos(tier="best30")` (spec-120) and into W2 `top=N`. | 2026-12-06 | Claude

## spec-115 album workbench — REVIEW.md follow-ups (2026-10-23)
- [ ] spec-115 F1: split `sim_bench/serving/modal_app.py` (worker functions vs retention) and `app/streamlit/pages/jobs.py` (run tools vs album view); both > 300 lines. | 2026-10-23 | Claude
- [ ] spec-115 F2: serve the settings diff from the API (`GET /jobs/{b}/compare` or a settings route) instead of importing `run_settings` in the Compare page. | 2026-10-23 | Claude
- [ ] spec-115 F3: retire or port `scripts/modal_curate_driver.py` to the shared input store + one-Modal-job gate. | 2026-10-23 | Claude
- [ ] spec-115 F4: real-data promote/rename click on an L4 job (spec-112 TA6.3 edits; API tests cover it). | 2026-10-23 | Claude
- [ ] SIGHTING-141 detector suspicion: measure RGB vs BGR input to InsightFace detection on a real album before changing anything. | 2026-10-23 | Claude

## spec-112 live DB + storage (2026-10-10)

- [ ] Owner (Phase B only): P0 setup — Neon project, R2 bucket + scoped token, local `.env`, `modal secret create albumify-r2`. | 2026-10-10 | Jonathan
- [x] spec-112 Phase A A1-A5: results bundle, control DB, loader/builder, JobService + runners, /jobs API, Jobs page (63 tests). | 2026-10-10 | Claude
- [x] SIGHTING-131 dev-box commit charge at limit: cleared without a reboot; `tests/pipeline` 183 passed. Intermittent, watch for recurrence. | 2026-10-10 | Claude
- [x] Slovakia26 Modal run through `JobService` (`runner=modal_gpu`): succeeded, AC2/AC3 hold on real data. | 2026-10-11 | Claude
- [x] SIGHTING-132 fixed: `cluster_people` removed from three `depends_on` lists + builder tests. | 2026-10-16 | Claude
- [ ] spec-113 F1: drop unused `all_decisions` param of `explore._render_face_clustering_tab`. | 2026-10-16 | Claude
- [ ] spec-113 F2: `scripts/check_no_photos.py` reports unreadable files instead of skipping them. | 2026-10-16 | Claude
- [x] spec-113 F3: `scripts/albumify_regression.py` prints progress unbuffered (PASS/FAIL appeared only at the end). | 2026-10-16 | Claude | done 2026-10-17 in spec-114 (`flush=True`)
- [ ] spec-113 F5: unit tests for `scripts/check_no_photos.py` (image, notebook outputs, inlined image, allowlist). | 2026-10-16 | Claude
- [ ] spec-113 F6: `tests/pipeline/test_builder.py::TestRealRegistry` reads `configs/pipeline.yaml` from the repo root, not the CWD. | 2026-10-16 | Claude
- [ ] spec-113 T4.1 (deferred, optional): `people_clustering` group expanded by `PipelineBuilder` (O2). | 2026-10-18 | Claude
- [ ] SIGHTING-139: 8 stale app browser tests (`test_v2_app_smoke`, `test_v2_tab_telemetry`, `test_v2_run_picker_e2e`, `test_streamlit_e2e`) - open the page under test first. | 2026-10-18 | Claude
- [ ] spec-114 F1: `albumify_regression.check` takes one `source` argument instead of `album_path` + `job_id` (5 params). | 2026-10-17 | Claude
- [ ] spec-114 F2: `control.jobs.worker_alive` treats an unparsable worker string as dead instead of raising. | 2026-10-17 | Claude
- [ ] spec-114 F3: `JobRepo.set_tag` raises `KeyError` on an unknown job (like `transition`). | 2026-10-17 | Claude
- [ ] spec-114 F4: one baseline reference: `capture --album` refuses, or `check` reads the baseline job from the DB. | 2026-10-17 | Claude
- [ ] spec-114 F5: `tests/test_compare_page_e2e.py` picks jobs by tag, not the 2026-10-16 ids. | 2026-10-17 | Claude
- [ ] spec-114 F6: Compare page drops its cached comparison after edits to either job (or a Refresh button). | 2026-10-17 | Claude
- [ ] (owner) delete `~/.sim_bench/regression/` leftovers (old control.db, killed Slovakia run, 95 MB). | 2026-10-17 | Jonathan
- [ ] **Owner (spec-113 F8):** Slovakia picks 147 -> 247 after SIGHTING-132 (per-person sub-groups reach `select_best`). Accept the larger album or tune `select_best.max_images_per_cluster`. | 2026-10-16 | Jonathan
- [x] **Owner decision:** spec-113 (remove `cluster_people`) O1–O3. | 2026-10-16 | Jonathan | decided 2026-10-16 (recommendations); Implemented 2026-10-18
- [ ] Re-run Slovakia26 after SIGHTING-132 so faces carry their person (mapping fixed after the run). | 2026-10-11 | Claude
- [ ] spec-112: single-archive copy-back from Modal (993 files took 19.4 min one by one). | 2026-10-11 | Claude
- [ ] spec-112 TA6 proof (AC1-AC5 on real data, Playwright screenshots) + architecture HTMLs (data_flow, classes, db_schemas). | 2026-10-10 | Claude

## spec-110 serving worker — storage-reference curate (2026-10-09)

- [x] T2.1 job store + `JobCurator` + `SpecBuilder`; Modal `stage_job`/`curate_job`/`curate_job_cpu`/`fetch_album`; 41 tests. | 2026-10-09 | Claude
- [x] SIGHTING-126: album.json not reproducible (scene ids + pick order unstable) — canonical ordering in `album/normalizer.py`, 6 tests. | 2026-10-09 | Claude
- [x] T1.3 code side of AC5: `HF_HUB_CACHE` / `TORCH_HOME` / `INSIGHTFACE_HOME` on mounted Volumes + `models_vol.commit()`. | 2026-10-09 | Claude
- [x] AC3 met on Modal: the owner's 48-photo GPU job run wrote a valid normalized `album.json` (13 picks, 25 dropped, 7 scenes, all score fields). `reports/_modal_job_slovakia48.json`. | 2026-10-09 | Jonathan
- [>] **Needs the owner:** re-run `scripts/modal_curate_driver.py --src D:/Slovakia26 --start 300 --n 48 --job-id slovakia48 --twice` — AC4 failed on the 14:56 run only on pick order and the fix landed after it; then run once more and check the log for model downloads (AC5). | 2026-10-09 | Jonathan
- [ ] SIGHTING-128: `album.json` omits photos dropped before scoring (48 staged, 38 in the album), contradicting the show-everything principle. **Needs the owner's call** on the reason code (new `FILTERED` vs reuse `NOT_SELECTED`) since it changes the spec-106 P0 contract. | 2026-10-09 | Jonathan/Claude
- [ ] SIGHTING-127: `RamTagger(device="cpu")` segfaults on the local venv — blocks every local default-pipeline run; compare `pip freeze` with the Modal image pins, try `mean_resizing=False`. | 2026-10-09 | Claude
- [ ] T3.1 `/code-review` → `specs/110-containerized-worker-modal-cpu/REVIEW.md` before the spec can flip to Implemented. | 2026-10-09 | Claude
- [ ] Follow-up (spec-109): the feature cache (`universal_cache` in `~/.sim_bench/sim_bench.db`) is container scratch on Modal and keyed by absolute path, which the per-run scratch copy changes — so no run reuses another run's features. Decide whether the worker gets a Volume-backed cache keyed by content hash (SIGHTING-112). | 2026-10-09 | Claude

## spec-108 album semantic layer — REVIEW.md follow-ups (2026-10-02)

- [ ] T1 (§4): document the `album_theme` two-writer contract (infer_album_theme produces source=tags; caption_album refines source=vlm) in code + spec-034. | 2026-10-02 | Claude
- [ ] T2 (§7): update `docs/architecture/data_flow.html` + `classes.html` for the semantic-layer steps (derive_semantic_tags, infer_album_theme, caption_keepers/album), the new context fields (semantic_tags, album_theme), and the VLM classes (VLMProvider, SubprocessVLMProvider). | 2026-10-02 | Claude
- [ ] T3 (§5): live caption E2E (MiniCPM-V) on the spec-109 GPU worker — gates spec-108 P2 → Implemented. | 2026-10-02 | Claude/spec-109
- [ ] T4 (§6): typed `extra="forbid"` model for `album_theme` (and `set_aside`) when the UI consumes them. | 2026-10-02 | Claude

## spec-107 input triage — REVIEW.md follow-ups (2026-10-01, non-blocking)

- [x] F1: added `__all__` to `sim_bench/triage/metadata.py` + `content.py`. | 2026-10-01 | Claude
- [x] F2: updated `docs/architecture/data_flow.html` (triage steps + set_aside read path + builder-order note) + `classes.html` (PipelineContext fields + TriageInputs/TriageResult row); LEARNINGS entry for the builder alphabetical-tie-break bug. | 2026-10-01 | Claude
- [ ] F3: when P4 wires the UI, promote the `set_aside` entry shape to a typed Pydantic model (`extra="forbid"`). | 2026-10-01 | Claude
- [ ] spec-107 P3: behavioral tier (scene-cluster singletons + no-person; + theme-relevance from spec-108) — needs full contiguous roll. | 2026-10-01 | Claude
- [ ] spec-107 P4: discard-review UX contract (reason chips + one-click restore) for spec-106; never silent-delete. | 2026-10-01 | Claude

## spec-104 staged process isolation — SIGHTING-117 durable fix (2026-07-30)

- [x] Phase 0: add missing `extract_face_embeddings.release()` (~360 MB reclaimed, verified by probe); re-diagnose SIGHTING-117 (real cause = stacked torch model memory, not detections/crops). | 2026-07-30 | Claude
- [x] Phase 1 (v1): executor per-step process isolation behind `isolate_steps` flag (default OFF); spawn child marshals context in/out, relays progress, survives child crash. 6 tests + probe (+480MB→+1MB, ~100% reclaimed). REVIEW.md ACCEPT-with-followups. | 2026-09-15 | Claude
- [ ] spec-104 review follow-up (§5): `slow`/`needs_data` E2E running a small REAL pipeline with `isolate_steps=True` — assert output equivalence vs in-process + bounded peak RSS. | 2026-09-15 | Claude
- [ ] spec-104 review follow-up (§1/§4): extract isolation machinery into `sim_bench/pipeline/isolation.py`; share validation/logging helpers with `_execute_step`. | 2026-09-15 | Claude
- [ ] spec-104 review follow-up (§7): update `tasks.md` (v1 done); add LEARNINGS entry (torch CPU RSS not freed in-process on Windows → process death is the only free); verify `classes.html`. | 2026-09-15 | Claude
- [ ] Phase 2-4 (v2 optimization): stage-grouping (contiguous steps in one child, disjoint model set per stage), equivalence + memory gates, wire Albumify/API. See `specs/104-staged-process-isolation/tasks.md`. | 2026-09-15 | Claude

## spec-102 Albumify vs VLM experiment (2026-07-17)

- [ ] spec-102 DRAFT written (spec.md + tasks.md + EXPERT_REVIEW.md). Awaiting user approval to start T1 (harness). Open Qs: rater pool size (>=5 / >=3 / solo N=1), Claude-only vs +GPT. | 2026-07-17 | Claude

## spec-098 noise-aware quality (2026-07-11)

- [x] Implement spec-098: noise-robust sharpness + wavelet noise metric (Phases 0-2, validation reruns, headless Budapest A4, REVIEW.md; Implemented 2026-07-12). | 2026-07-11 | Claude
- [ ] Fix `tests/quality_assessment/test_learned_clip.py` + `test_learned_prompts_only.py` — import archived `clip_aesthetic`, abort package collection (SIGHTING-113 item 6). | 2026-07-12 | Claude
- [ ] Sweep for hard-coded blur thresholds outside profiles_v2 (notebooks, old configs) needing the spec-098 ×0.49 rescale (150→73.3 mapping). | 2026-07-12 | Claude

## spec-099 tilt detection (2026-07-12)

- [x] spec-099 Phase 0: classical tilt estimator + benchmark → NEGATIVE result (camera-tilt vs world-tilt unresolvable from pixels); penalty NOT shipped; spec On Hold. | 2026-07-12 | Claude
- [x] spec-100: learned tilt (GeoCalib) benchmark + Budapest report → SHIP as gated tie-breaker (option a). | 2026-07-13 | Claude
- [>] spec-099 Phases 1-2: wire GeoCalib tilt penalty into pipeline (score_tilt step, tilt_penalty in select_best, Studio column, docs, tests, REVIEW.md ACCEPT). Awaiting user calls on default-pipeline perf + e2e_budapest waiver before flip to Implemented. | 2026-07-13 | Claude
- [ ] (spec-099 review follow-up) extract shared `_lookup` path-tolerance helper across person/occlusion/tilt penalty computers. | 2026-07-13 | Claude
- [ ] (spec-099 review follow-up) architecture test pinning the `numpy<2` + geocalib `--no-deps` install invariant. | 2026-07-13 | Claude

## spec-101 auto-straighten (2026-07-17)

- [x] spec-101 IMPLEMENTED: auto-straighten (option A — terminal straighten + fixability-scaled tilt_penalty). 44 tests + real-data E2E, REVIEW ACCEPT, before/after report + outcome artifact. | 2026-07-17 | Claude
- [x] spec-101 §5 BLOCKER CLEARED: option A (terminal + fixability penalty). E2E proved early design broke ordering; reverted. Committed real-data E2E green; no dependency drag. | 2026-07-17 | Claude
- [ ] spec-101 review follow-up: `decide()` param grouping (>4 params). | 2026-07-17 | Claude
- [ ] spec-101 review follow-up: provenance wiring — DB/export/UI must map derived→original via `straightened_from` before user-visible. | 2026-07-17 | Claude
- [ ] spec-101 T4: before/after report + retained-area stats on real tilts (spec A7). | 2026-07-17 | Claude
- [ ] Exposure-score fix (defect-scoring finding #3: compressed [0.89,0.99], loses to mid-gray baseline) — needs own spec if approved. | 2026-07-11 | Claude
- [ ] Rotation detection via CLIP zero-shot on EXIF-less images (defect finding #4) — needs own spec if wanted. | 2026-07-11 | Claude

## spec-088 follow-ups (from specs/088-fc-export-in-unified-chain/REVIEW.md, 2026-06-25, non-blocking)

- [ ] Integration test: run a small pipeline with "Export for analysis" on, assert an export dir is written and loads via `face_cluster.loader.load_pipeline_result` (covers AC1/AC3, which unit tests can't). | 2026-06-25 | Claude
- [ ] Update `docs/architecture/data_flow.html` for the new `face_cluster_analysis_export` step. | 2026-06-25 | Claude

## spec-087 follow-ups (from specs/087-profile-save-full-config/REVIEW.md, 2026-06-25, non-blocking)

- [ ] Streamlit `AppTest` for the profile bar save/load/rerun wiring (unit tests cover the pure helpers; the button-handler + widget-reinit path is not automatically tested). | 2026-06-25 | Claude
- [ ] (Optional) extract the profile bar out of `pipeline_runner.py` (~500 LOC, >300 budget); optionally type the profile payload (Pydantic) if it becomes a hardened contract. | 2026-06-25 | Claude

## spec-069/070 + SIGHTING-093 follow-ups (from specs/070-face-debug-overlays/REVIEW.md, 2026-06-05)

- [x] **F1 (BLOCKER)** spec-068 fallout: 4 tabs exceeded the ≤80 LOC arch budget. RESOLVED 2026-06-05 — raised budget to 90 (documented "+telemetry" rationale) in the 4 `test_*_tab.py`; `tests/architecture` 139 passed. | 2026-06-05 | Claude
- [ ] F2/F3: extract `face_metrics_tab.py` (139 LOC) thumbnail+pagination into a `components/face_table.py` helper (<80 LOC) and add `tests/architecture/test_face_metrics_tab.py` (LOC + no-cfg.get + docstring + no-direct-DB, like siblings). | 2026-06-05 | Claude
- [ ] F4: update `docs/architecture/classes.html` (FaceMetricsService, FaceMetricRow, InsightFaceDetection.pose, overlays helpers) + `data_flow.html` (detection captures pose; Face Metrics read path). | 2026-06-05 | Claude
- [ ] F5: LEARNINGS.md entry — "a capability can be fully coded yet unreachable because FCParams doesn't expose its toggle and a wrapper silently drops the field" (the pose case). | 2026-06-05 | Claude

## spec-058 follow-ups (from REVIEW.md, low severity)

- [x] spec-058 F-1: add `test_foreign_keys_match_per_table` to `tests/face_clustering/db/test_orm_matches_schema.py` using `PRAGMA foreign_key_list` so FK drift is caught by the drift-guard. 2026-05-30.
- [x] spec-058 F-2: add "ORM models (per-run DB)" subsection to `docs/architecture/classes.html` listing the 10 new model classes + note that the per-run `Base` is separate from `face_cluster/repositories/_orm_base.py`. 2026-05-30.

## spec-059 follow-ups (from REVIEW.md, low severity)

- [x] spec-059 F-1: add `test_engine_disposed_on_repository_gc` to `tests/run_db/test_session.py` — assert the cached engine releases its connection when the owning RunStore / Repository is garbage collected. 2026-05-30 (shipped as `test_engine_dispose_releases_file_handle`).
- [x] spec-059 F-2: update `docs/architecture/classes.html` — RunStore + ClusterAnalysisRepository rows mention SQLAlchemy backing; add `sim_bench/run_db/_session.py` factory entry. 2026-05-30.
- [x] spec-059 F-3: update `docs/architecture/data_flow.html` — read-path nodes show ORM models instead of raw SQL. 2026-05-30.

---

## spec-044 follow-ups (from REVIEW.md, 2026-05-25)
- [x] F-1 docs/architecture/classes.html: add RunHistoryRepository section (spec-043 oversight) + ColumnDef row (spec-044 addition). Cross-link to architecture_standards.md §B0 / §B0.1. | 2026-05-25 | Claude
- [x] F-2 docs/architecture/db_global.html action_log section: replace "module-level functions (no class wrapper)" with RunHistoryRepository (lines ~283, 285); add producer column row to the column table (~line 297). | 2026-05-25 | Claude
- [~] F-3 OBSOLETE — superseded by spec-046. The entire ColumnDef / _COLUMNS pattern is being retired (replaced by SQLAlchemy ORM models + Alembic). | 2026-05-28 | spec-046

---

## spec-046 — SQLAlchemy + Alembic data layer  ✅ IMPLEMENTED 2026-05-28
Full plan: `specs/046-sqlalchemy-data-layer/tasks.md` — see REVIEW.md and CODE_AUDIT.html.

## spec-048 — Data layer cleanup (spec-046 follow-ups)  ✅ IMPLEMENTED 2026-05-28
Full plan: `specs/048-data-layer-cleanup/tasks.md` — see REVIEW.md.
Resolved spec-046 SMELL-1/2/3/4/5/8 and added centralized `face_cluster/_paths.py`. 6 new permanent drift-guard tests.

- [ ] F-2 follow-up (P3, ~15 min): Annotate `docs/architecture/classes.html` + `db_global.html` for the spec-046 ORM-based design (carry-over from spec-046 F-1). | 2026-05-28 | unassigned

## spec-047 (planned, depends on spec-046) — Full-system E2E gate
- [ ] Spec to be drafted. One Playwright test that runs the real pipeline against `D:\sim-bench\test_data\face_clustering`, verifies DB writes via Repository, verifies UI render. Universal ship gate for future architectural specs. | 2026-05-28 | unassigned

---

## ML Merge Interface (spec 010)
Full plan: `specs/010-ml-merge-interface/tasks.md`

### Phase 1: Setup
- [x] T001 Verify test suite passes clean before changes | 2026-04-21 | Claude

### Phase 2: Foundational (backend)
- [x] T002 Add ml_prob/ml_pred fields to MergeDecisionRow in face_cluster/analysis_views.py | 2026-04-21 | Claude
- [x] T003 Add ml_threshold field to MergeAnalysisView in face_cluster/analysis_views.py | 2026-04-21 | Claude
- [x] T004 Implement compute_ml_merge_view() in face_cluster/analysis_views.py | 2026-04-21 | Claude
- [x] T005 Implement compute_pair_feature_contributions() in face_cluster/analysis_views.py | 2026-04-21 | Claude
- [x] T006 Write ut_MLMergeView tests in tests/face_clustering/test_merge_analysis.py | 2026-04-21 | Claude
- [x] T007 Write ut_FeatureContributions tests in tests/face_clustering/test_merge_analysis.py | 2026-04-21 | Claude

### Phase 3: US1 — Three-State Decision Refactor (P1)
- [x] T008-T012 Write US1 app tests in tests/face_clustering/test_streamlit_app.py | 2026-04-21 | Claude
- [x] T013 Remove auto-pre-fill from render_merge_analysis_tab() in app/face_clustering.py | 2026-04-21 | Claude
- [x] T014-T015 Add merge_decision_sources session state + update all decision writes | 2026-04-21 | Claude
- [x] T016 Split Smart Approve into Smart Approve + Smart Reject buttons | 2026-04-21 | Claude
- [x] T017 Add three-state summary bar (Approved/Rejected/Undecided counts) | 2026-04-21 | Claude
- [x] T018 Gate Apply+Remerge on n_approved >= 1 | 2026-04-21 | Claude
- [x] T019-T021 Update _collect_all_merge_labels + session step metadata + ML badge on cards | 2026-04-21 | Claude

### Phase 4: US2 — ML Model as Merge Proposer (P1)
- [x] T022-T023 Write US2 app tests | 2026-04-21 | Claude
- [x] T024-T030 Implement ML mode: mode selector, controls, async predict, pre-fill, card badges, detail section, ML Training tab redirect | 2026-04-21 | Claude

### Phase 5-8: US3-US6 (P2-P3)
- [x] T031-T033 ML Probability Overview Panel + low-separation warning | 2026-04-21 | Claude
- [x] T034-T035 Per-pair feature contributions in ML card detail + store pair_features | 2026-04-21 | Claude
- [ ] T036-T038 Heuristic vs ML comparison mode, agreement indicator, Disagreements filter | 2026-04-21 | Claude
- [ ] T039-T040 Wider candidates badge for extended-range pairs | 2026-04-21 | Claude

### Polish
- [x] T041 Update CHANGES_LOG.md | 2026-04-21 | Claude
- [x] T042 Update docs/FEATURE_REQUESTS.md | 2026-04-21 | Claude
- [x] T043 Full test run | 2026-04-21 | Claude
- [x] T044 Append learning to docs/LEARNINGS.md | 2026-04-21 | Claude

---

## Face Clustering — Cohesive Sub-Package (SIGHTING-008) [DONE - PENDING PLAYWRIGHT E2E]
Full plan: `FACE_CLUSTERING_PLAN.md`

### Phase 1: Fix Quality Gating
- [x] Add `require_pose: bool = False` to `face_cluster/config.py` | 2026-04-01 | Claude
- [x] Fix `face_cluster/quality.py` `select_core_set()`: skip pose check when pose=None and require_pose=False | 2026-04-01 | Claude
- [x] Add `tests/face_clustering/test_quality_gating.py` (4 tests) | 2026-04-01 | Claude

### Phase 2: Missing Pipeline Stages
- [x] Create `face_cluster/crops.py`: `save_crops()` → crops + crop_manifest.json | 2026-04-01 | Claude
- [x] Add `tests/face_clustering/test_crops.py` (3 tests) | 2026-04-01 | Claude
- [x] Create `face_cluster/export.py`: `export_results()` → faces.csv, clusters.csv, export_summary.json | 2026-04-01 | Claude
- [x] Add `tests/face_clustering/test_export.py` (4 tests) | 2026-04-01 | Claude

### Phase 3: Pipeline API
- [x] Create `face_cluster/pipeline.py`: `FaceClusteringPipeline` + `PipelineResult` with progress callback | 2026-04-01 | Claude
- [x] Update `face_cluster/__init__.py` to export new classes | 2026-04-01 | Claude

### Phase 4: Script Cleanup
- [x] Update `scripts/run_face_clustering.py` to call `FaceClusteringPipeline` (≤60 lines) | 2026-04-01 | Claude
- [ ] Archive `scripts/export_clustering_data.py` → `archive/scripts/` | 2026-04-01 | Claude

### Phase 5: Unified Streamlit App
- [x] Create `app/face_clustering.py`: 3-tab app (Run Pipeline, Browse Clusters, Debug) with st.progress() | 2026-04-01 | Claude

### Phase 6: Tests
- [x] Create `tests/face_clustering/test_pipeline_e2e.py` using `test_data/face_clustering/source_images/` — 3 PASSED | 2026-04-01 | Claude
- [x] Create `tests/face_clustering/test_streamlit_app.py` using `streamlit.testing.v1.AppTest` — 3 PASSED | 2026-04-01 | Claude
- [x] Install Playwright: `pip install playwright pytest-playwright && playwright install chromium` | 2026-04-01 | Claude
- [x] Create `tests/face_clustering/test_streamlit_e2e.py` using Playwright on `D:\Google_Germany` | 2026-04-01 | Claude
- [ ] Run Playwright E2E tests against live app on `D:\Google_Germany` — requires `streamlit run app/face_clustering.py` first | 2026-04-01 | User+Claude

---

## Face Clustering Refactoring

### Phase 1: Initial Clustering (Current)

- [x] Create pipeline steps using sim_bench/pipeline framework | 2026-03-28 | Claude
  - [x] filter_quality_gate.py
  - [x] build_knn_graph.py
  - [x] cluster_connected_components.py
  - [x] select_exemplars.py
  - [x] compute_debug_distances.py
  - [x] Updated export_for_labeling.py

- [x] Create YAML config for experiments | 2026-03-28 | Claude
  - configs/face_clustering_experiment.yaml

- [ ] Update workbench app to use pipeline | 2026-03-27 | Claude
  - Use PipelineExecutor instead of manual orchestration
  - Load config from YAML

- [ ] Add debug UI with distance visualization | 2026-03-27 | Claude
  - 5 closest within cluster
  - 5 furthest within cluster
  - 5 closest outside cluster
  - Exemplar distance matrix

- [ ] Test on test_data/face_clustering | 2026-03-27 | Claude
  - Verify 3 clusters (3 people)
  - Verify no embedding/crop mismatches
  - Verify distances computed correctly

### Phase 2: Iterative Split/Merge (Later)

- [ ] Design bridge detection algorithm | TBD | Research
- [ ] Implement iterative_split_merge step | TBD | Claude
- [ ] Add stage comparison UI | TBD | Claude
- [ ] Tune thresholds using labeled data | TBD | Research

### Documentation

- [x] Organize face clustering documentation | 2026-03-28 | Claude
  - [x] Consolidate 34+ docs into face_cluster/docs/
  - [x] Create logical structure (design, algorithms, pipeline, ui, workflows, archive)
  - [x] Create entry point README with navigation
  - [x] Archive outdated docs with explanations
  - [x] Create redirect from docs/face_clustering.md

- [ ] Create missing documentation | 2026-03-28 | Claude
  - [ ] algorithms/quality_gating.md
  - [ ] algorithms/exemplar_selection.md
  - [ ] algorithms/ml_merging.md
  - [ ] pipeline/steps.md
  - [ ] pipeline/configuration.md
  - [ ] ui/labeling_app.md
  - [ ] workflows/experimentation.md

### Testing

- [ ] Implement embedding validation tests | 2026-03-28 | Claude
  - [ ] Create tests/data/face_embedding_validation/ with test images (5 synthetic + 2 real)
  - [ ] Implement test_embeddings_match_after_gating (CRITICAL)
  - [ ] Implement test_face_ids_sequential
  - [ ] Implement test_saved_crops_match_embeddings (CRITICAL)
  - [ ] Implement test_gated_faces_not_in_output
  - [ ] Implement test_no_offset_after_gating (requires synthetic data)
  - [ ] Implement test_pipeline_performance_baseline

### Cleanup

- [ ] Archive old experimental scripts | 2026-03-27 | Claude
  - scripts/debug_*.py
  - scripts/compare_*.py
  - scripts/analyze_*.py
  - scripts/trace_*.py
  - Move to archive/scripts/

- [ ] Archive old notebooks | 2026-03-27 | Claude
  - Keep: debug_knn_graph_clustering.ipynb
  - Archive rest to archive/notebooks/

- [ ] Remove duplicate/obsolete code | 2026-03-27 | Claude
  - Review face_cluster/ vs sim_bench/clustering/
  - Document which is for what

- [ ] Update README.md | 2026-03-27 | Claude
  - Add face clustering workbench instructions
  - Point to face_cluster/docs/

---

## General

- [ ] Review and update LEARNINGS.md | Ongoing | Claude
- [ ] Update CHANGES_LOG.md for major changes | Ongoing | Claude

---

## Pipeline Run Observability (spec 012)

- [x] Implement spec 014: Force Merge widget in Cluster Analysis tab | 2026-04-22 | Claude
- [x] Implement spec 012 phases 1-6: QualityVerdict types, quality gating verdicts, det_score + d10_score capture, export writers + provenance, Quality Report UI panel, Cluster Provenance UI panel | 2026-04-22 | Claude
## Run History & Annotations (spec 013)
Full plan: `specs/013-run-history-annotations/tasks.md`

### Phase 2: DB Migration (foundational)
- [x] T003 Extend action_log with source_album, run_name, parent_run_id, run_kind, comment, config_json, n_core columns | 2026-04-23 | Claude
- [x] T004 Update _HOT_FIELDS + start_action/complete_action signatures in face_cluster/run_history_db.py | 2026-04-23 | Claude
- [x] T005 Add update_comment() helper with 2048-char limit in face_cluster/run_history_db.py | 2026-04-23 | Claude
- [x] T007 Write test_history_migration.py | 2026-04-23 | Claude

### Phase 3: Overwrite Protection (US2)
- [x] T008 Create face_cluster/run_naming.py with allocate_run_dir() | 2026-04-23 | Claude
- [x] T009 Write test_run_naming.py | 2026-04-23 | Claude

### Phase 4-5: Helpers (US5, US1)
- [x] T010 Create face_cluster/config_diff.py | 2026-04-23 | Claude
- [x] T012 Create face_cluster/run_history.py with search() + distinct_albums() | 2026-04-23 | Claude

### Phase 6-10: App Changes (US1, US2, US3, US4, US5)
- [x] T014 Rewrite render_history_tab() with filter bar + st.dataframe | 2026-04-23 | Claude
- [x] T016-T018 Source-album propagation through pipeline and app dispatch paths | 2026-04-23 | Claude
- [x] T019 Replace local output-path computations with allocate_run_dir() | 2026-04-23 | Claude
- [x] T020-T021 Add comment field (History table + run header) | 2026-04-23 | Claude
- [x] T022-T024 render_run_header() with config diff expander | 2026-04-23 | Claude

### Phase 11: Run Summary (US6 — requires spec 012)
- [x] T025-T027 render_run_summary() panel — implemented in history_tab.py; renders gracefully for pre-012 runs | 2026-04-23 | Claude

### Phase 12: Polish
- [x] T028 Export new types from face_cluster/__init__.py | 2026-04-23 | Claude
- [x] T030 Append CHANGES_LOG.md entry | 2026-04-23 | Claude
- [x] T031 Close SIGHTING-025 in docs/SIGHTINGS.md | 2026-04-23 | Claude

---

## spec-032: filter context (2026-05-12)
- [x] P0: FilterContext primitive + tests | 2026-05-12 | Claude
- [x] P1: Migrate filter_quality + QualityGater + _save_crops (closes SIGHTING-059 Issue 1 at primitive level) | 2026-05-12 | Claude
- [x] P2: RunExporter writes filter_decisions table + RunStore reader | 2026-05-12 | Claude
- [x] P4: UI ↔ filter alignment static check (flagged 4 real phantoms, all documented) | 2026-05-12 | Claude
- [x] P5: no-raw-collection-iteration static check (grandfathered allow-list) | 2026-05-12 | Claude
- [ ] P3: FC App Run Summary tab surfacing filters.summary() | Claude
- [ ] P6: SIGHTING-060 area-unit fix (bbox_area_pixels canonical helper, migrate 3 producers, promote config_min_face_size to real rejector) | Claude
- [ ] P7: Remove legacy advisory fields (quality_passed, face["filter_passed"], quality_*_pass CSV columns) | Claude

## spec-031: max_diameter cap step (2026-05-11)
- [x] Phase 1: implement cap step (merged-only scope, full + exemplar thresholds, split action) | 2026-05-11 | Claude
- [ ] Phase 2 (deferred): option to expand scope to all clusters (catches base-clustering chains too) | Claude
- [ ] Phase 3 (deferred): FC App "Cluster Cap" tab to surface cap_decisions.json visually | Claude

## SIGHTING-059 — face clustering data integrity (2026-05-10)
- [x] Item 4: profile load/save in Run tab | 2026-05-10 | Claude
- [ ] Item 1: face_46/47 (cluster 6) have no crops despite passing quality | Claude
- [ ] Item 2: area column unit mismatch (fraction vs pixels label) | Claude
- [ ] Item 3a: blur_score=0.0 for ALL faces — blur step broken or stripped during export | Claude
- [ ] Item 3b: det_score=NaN for ALL faces — never persisted | Claude
- [ ] Item 3c: merge_log.json missing `*_pass` boolean fields | Claude
- [ ] HTML diagnostic report visualizing tracing of all of the above | Claude

## spec-033 — data integrity cleanup (2026-05-15)
Master plan: `specs/033-data-integrity/MASTER_PLAN.md`
- [x] P-A: UI label honesty + surface hidden min_bbox_ratio | 2026-05-15 | Claude
- [x] P-B: write spec-034 context contract | 2026-05-15 | Claude
- [x] P-G: typed step configs (Pydantic) | 2026-05-15 | Claude
- [x] P-C: storage plumbing + Pydantic FaceRecord (resolves SIGHTING-059 Items 1, 3a, 3b) | 2026-05-15 | Claude
- [x] P-H: Pandera DB I/O schemas | 2026-05-15 | Claude
- [x] P-D: RunStore.image_detail (extends spec-023) | 2026-05-15 | Claude
- [x] P-F: config parity (FC App ↔ Albumify) | 2026-05-15 | Claude
- [x] P-E: drift-prevention architecture tests (landed alongside their phases) | 2026-05-15 | Claude

## spec-040 — Unified Pipeline Framework (2026-05-16)
Branch: `unification/spec-040` (separate, depends on FR-033-1 on main first)
Spec: `specs/040-unified-pipeline-framework/`
- [x] Phase 0 (blocks branch): land FR-033-1 (E2E test) on main | 2026-05-16 | Claude
- [ ] Phase 1: unified PipelineContext (extend spec-034) | Claude
- [ ] Phase 2: Pydantic config for every face-clustering step (closes FR-033-6) | Claude
- [ ] Phase 3: replace bridge functions with real pipeline steps | Claude
- [ ] Phase 4: schema v5 (images table per SIGHTING-065; area_ratio per SIGHTING-064) | Claude
- [ ] Phase 5: retire FaceClusteringPipeline + face_cluster/config.py PipelineConfig | Claude
- [ ] Phase 6: delete face_cluster_bridge.py; architecture test prevents return | Claude
- [ ] Phase 7: collapse doc HTMLs to single-origin | Claude
- [ ] Phase 8: 2-week burn-in on labeled album; then merge | Claude

## spec-033 follow-ups (2026-05-15)
Review: `specs/033-data-integrity/REVIEW.md` | Roadmap: `specs/033-data-integrity/FOLLOW_UPS_ROADMAP.html`
- [x] FR-033-1: E2E acceptance test → `specs/035-albumify-e2e-acceptance/` | 2026-05-16 | Claude
- [ ] FR-033-2: Config-to-producer contract → `specs/036-config-producer-contract/`
- [ ] FR-033-3: InsightFace blur scoring step + lift SIGHTING-061 pin → `specs/037-insightface-blur-step/`
- [ ] FR-033-4: ExportRequest Pydantic bundle → `specs/038-export-request-pydantic/`
- [ ] FR-033-5: Verify no duplicate filter_decisions rows → SIGHTING-062
- [ ] FR-033-6: STEP_CONFIG_MODELS registry guard → `specs/039-step-config-registry-guard/`
- [ ] FR-033-7: Fix bridge pose-lookup operator precedence → SIGHTING-063
- [ ] FR-033-8: Delete or relocate `notebook_diagnostic.py` (this entry) | Claude
- [ ] spec-086-1: Lift `ImageRepository` import in `people_service.get_person_images` to module scope | Claude
- [ ] spec-086-2: Surface `_write_metric_tables` failures (counter/sighting) instead of warn-only | Claude
- [ ] spec-116 review M4: measure whether `people_clustering` in `SpecBuilder.calc` shifts the regression baselines | Claude
- [ ] spec-116 review L1/L2/L4: drop `create_from_clusters` + the unfed websocket queue; note or split `job_service.py`, `job_store.py` over 300 LOC; end the 7 pre-spec-116 runs stuck at `running` | Claude
- [ ] spec-086-3: Add `ImageRepository` + `PersonImageResponse` to `classes.html`; read-side note in `data_flow.html` | Claude
- [ ] spec-086-4: (w/ spec-085 C-full) `extra="forbid"` on the `ImageMetrics` model family | Claude

---

**Last updated:** 2026-05-15
