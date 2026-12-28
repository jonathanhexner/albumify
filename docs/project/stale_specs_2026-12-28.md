# Stale specs parked — 2026-12-28

**Owner decision 28 (ROADMAP, 2026-12-28):** specs still marked In Progress but not active become Parked.
Only the status value changed; every spec keeps its text. Where the roadmap says a spec continues in another,
it is marked Superseded instead. Active specs 120, 122, 124 were not touched; 118 (Code Review, launch slice
merged into spec-120) and 119 (Proposal, parked by the owner 2026-11-27, wording unchanged) were left as they are.

**Counts:** 22 specs changed: 21 Parked, 1 Superseded (106 by spec-122). Also 5
tasks/updates headers of already-Implemented specs aligned with their spec.md (they still said In Progress).
Where the spec dir has `updates.md`, a dated entry was added. Format chosen so readers that stop at `(` show
"Parked 2026-12-28" and lane matchers see "parked" first.

## Specs

| Spec | Old status | New status | Reason |
|---|---|---|---|
| [010-ml-merge-interface](../../specs/010-ml-merge-interface/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | face-clustering ML merge UI; no work since mid-2026, not on the launch path |
| [017-merge-label-verification](../../specs/017-merge-label-verification/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | merge label verification; inactive since mid-2026 |
| [022-trip-detection](../../specs/022-trip-detection/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | trip detection slice 1 done; geo/time scenes parked in spec-118 backlog / spec-103 |
| [023-image-detail-and-fc-integration](../../specs/023-image-detail-and-fc-integration/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | image detail + FC integration; inactive since mid-2026 |
| [025-cache-coherency-tracking](../../specs/025-cache-coherency-tracking/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | cache coherency tracking; inactive since mid-2026 |
| [026-face-clustering-db](../../specs/026-face-clustering-db/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | face clustering DB; inactive since mid-2026 |
| [030-storage-ownership-refactor](../../specs/030-storage-ownership-refactor/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | storage ownership refactor; inactive since mid-2026 |
| [034-pipeline-context-contract](../../specs/034-pipeline-context-contract/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | pipeline context contract; inactive since mid-2026 |
| [040-unified-pipeline-framework](../../specs/040-unified-pipeline-framework/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | unified pipeline framework; partial, inactive since mid-2026 |
| [067-history-tab-dom-native-row-pick](../../specs/067-history-tab-dom-native-row-pick/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | v2 History tab row pick; inactive since 2026-06 |
| [079-albumify-shared-core](../../specs/079-albumify-shared-core/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | Albumify shared core; last change 2026-07-17 (not in the owner's list, same state) |
| [084-results-metrics-transparency](../../specs/084-results-metrics-transparency/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | Results metrics transparency; inactive since 2026-06 |
| [089-fc-import-run-button](../../specs/089-fc-import-run-button/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | FC import run button; inactive since 2026-06 |
| [090-albumify-run-picker](../../specs/090-albumify-run-picker/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | Albumify run picker; inactive since 2026-06 |
| [097-occlusion-scoring-in-pipeline](../../specs/097-occlusion-scoring-in-pipeline/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | occlusion scoring stage 1 done 2026-07-09; rest inactive |
| [102-albumify-vs-vlm](../../specs/102-albumify-vs-vlm/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | VLM A/B; ROADMAP: after launch (narrative) |
| [103-scene-clustering-geo-time-fusion](../../specs/103-scene-clustering-geo-time-fusion/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | geo-time scenes; ROADMAP: parked (spec-118 after-launch backlog) |
| [106-albumify-web-showcase](../../specs/106-albumify-web-showcase/spec.html) | In Progress | Superseded 2026-12-28 by spec-122 (was: In Progress) | ROADMAP: control plane done by 115-117 + 120; front end and AC1-AC10 continue in spec-122 |
| [108-album-semantic-layer](../../specs/108-album-semantic-layer/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | P0-P1 done and used; ROADMAP: P2 captions v1.5, park |
| [109-parallel-gpu-execution](../../specs/109-parallel-gpu-execution/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | ROADMAP: goals met in use; close pending (owner call) |
| [110-containerized-worker-modal-cpu](../../specs/110-containerized-worker-modal-cpu/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | ROADMAP: goals met in use; close pending (owner call); AC4 = SIGHTING-154 |
| [111-ai-verification-layer](../../specs/111-ai-verification-layer/spec.html) | In Progress | Parked 2026-12-28 (was: In Progress) | ROADMAP: v1.5 after launch, park |

## Headers aligned (tasks.md / updates.md of Implemented specs)

| File | Old status | New status | Reason |
|---|---|---|---|
| [094-image-analysis-studio/tasks.md](../../specs/094-image-analysis-studio/tasks.html) | In Progress | Implemented 2026-07-03 (was: In Progress) | spec.md already Implemented; header lagged |
| [112-live-db-storage-runner/tasks.md](../../specs/112-live-db-storage-runner/tasks.html) | In Progress | Implemented 2026-11-20 (was: In Progress) | spec.md already Implemented; header lagged |
| [112-live-db-storage-runner/updates.md](../../specs/112-live-db-storage-runner/updates.html) | In Progress | Implemented 2026-11-20 (was: In Progress) | spec.md already Implemented; header lagged |
| [116-one-run-path/tasks.md](../../specs/116-one-run-path/tasks.html) | In Progress | Implemented 2026-11-20 (was: In Progress) | spec.md already Implemented; header lagged |
| [117-neon-r2-one-database/tasks.md](../../specs/117-neon-r2-one-database/tasks.html) | In Progress | Implemented 2026-11-20 (was: In Progress) | spec.md already Implemented; header lagged |

## Left as they are (judgment calls)

| Spec | Status line | Why not changed |
|---|---|---|
| 041, 068, 070, 071, 093, 099 | Code Review (May-July 2026) | Decision 28 covers "In Progress"; these are stale reviews, not in progress. Product Desk shows them as stalled (no change in 30+ days). Owner may park them too |
| 031, 032 | DRAFT — awaiting approval | Drafts, not in progress |
| 118 | Code Review 2026-12-06 | Launch slice merged into spec-120 2026-12-18; listed as active by ROADMAP |
| 119 | Proposal, parked until after launch | Already says parked in its words |
| 021 | no Status line | Nothing to change |

Recorded: CHANGES_LOG.md 2026-12-28 [DOCS].


## Added 2026-12-28 (owner: "park the six code review specs too")

| Spec | Old status | New status |
|---|---|---|
| 041-fc-params-container | **Code Review** (pending `/code-review` slash command — user-triggered) | Parked 2026-12-28 |
| 068-v2-tab-render-telemetry | Code Review (impl complete 2026-06-03; tests green; /code-review pending) | Parked 2026-12-28 |
| 070-face-debug-overlays | Code Review (core implemented + verified 2026-06-05; opt-in render step deferred — see tasks.md) | Parked 2026-12-28 |
| 071-merged-clusters-align | Code Review (A+B implemented + verified 2026-06-05; user sign-off + /code-review pending) | Parked 2026-12-28 |
| 093-iqa-method-comparison | Code Review (backend Slices 1-2 done + REVIEW.md PASS; Slice 3 superseded by spec-094) | Parked 2026-12-28 |
| 099-tilt-detection-penalty | Code Review — 2026-07-13 Phases 1–2 implemented + REVIEW.md ACCEPT (no §1–§7 fail). | Parked 2026-12-28 |
