# Albumify — Roadmap

**This is the single roadmap file. Read it first every session; every spec below links back here.**
Last revised: 2026-10-09, reconciled to the saved CPU/GPU runs and current worker code. Links point to rendered HTML. **Open scope decisions still await the owner's revision.**

Readable view: `ROADMAP.html` (generated — run `.venv/Scripts/python scripts/md2html.py ROADMAP.md` after editing this file).

---

## Goal

Ship Albumify as a finished portfolio piece: a public URL where a stranger uploads a bounded set of photos and gets back a good, honestly-framed curated album, live, from the real pipeline on a scale-to-zero GPU worker.

Two kinds of "done": **it runs reliably** (engineering, known path) and **the picks are good** (the bet, must be measured).

## Stages and gates

```
STAGE A  prove the picks ──► GATE 1 (go/no-go: quality)
STAGE B  finalize engine ──► gate: folder -> album.json, one command
STAGE C  build service   ──► blocked until host + content-safety decided
STAGE D  harden + ship   ──► SHIP GATE: cold public URL, stranger upload, AC1-AC10
         narrative (parallel, low effort)
```

| Stage | What | Gate | Status (2026-10-09) |
|---|---|---|---|
| A — Prove the picks | spec-102 real trips (Slovakia26, Budapest, Austria, Germany), judged against the owner's keeper list | GATE 1: "would I show these picks to a recruiter" | **No human verdict.** Harness and trip reports exist; PhotoTriage/CUFED are not this gate (owner decision 2026-10-09). |
| B — Finalize the engine | global top-K cap; fix only what A flags; lock production profile; album.json contract | one command: folder → valid album.json, predictable size | Partly done ahead of A: album.json normalizer (106 P0), triage (107), semantic tags + theme (108 P0/P1). Top-K cap not built. |
| C — Build the service | containerized worker (110) → GPU (109) → control-plane API + job state machine → Next.js front end → showcase seed | host + content-safety decided | Modal auth and L4 smoke passed; full CPU/GPU pipeline ran on 12 real photos with matching picks/theme. **2026-10-09:** storage-reference `curate_job(job_id)` + persisted normalized `album.json` built; **AC3 met on Modal** (48-photo GPU run: 13 picks, 25 dropped-with-reason, 7 scenes, full theme). Idempotence (AC4) failed on that run only on pick order — cause fixed (SIGHTING-126), one re-run closes it. Open: AC5 model-cache reuse, persistent deployment, and SIGHTING-128 (album omits photos dropped before scoring). API and front end not started. |
| D — Harden, polish, ship | adversarial uploads, cold-start budget, cost alarm, TTL privacy, both themes, AC1–AC10 on public URL, REVIEW.md | SHIP GATE | Not started. |
| Narrative (parallel) | "how it works" explainer, honest vs-VLM panel (N=1 caveat), short technical write-up | — | Not started. |

## Current position

- **2026-11-22 — productization re-planned; [spec-120](specs/120-public-api-accounts/spec.html) drafted.** Owner: ship first with the top 30 picks, improve picking after launch; accounts in v1; new small public API instead of exposing the current FastAPI; Next.js website. Estimate ~70 focused days ([plan](docs/project/productization_plan_2026-11-22.html)). spec-120 (accounts + public API) awaits approval; the website spec follows.
- **2026-11-20 — specs 116 + 117 Implemented (PR #5 merged, `7ddfada`).** Albumify runs on Neon + R2; GPU runs write their own results and survive this PC dropping out. Two run-lifecycle gaps found and fixed (SIGHTING-157 dead runs stuck "running", SIGHTING-158 delete left the run in Albums). Next: spec-118 (album tiers, Gate 1), waiting for owner approval.
- **2026-11-15 — specs 116 + 117 M3 closed: every check green, both reviews accepted (no High open).** Merged branch `b95e485`: full suite 1824 passed / 0 failed, Budapest 11/11, secret scan 0 hits, Neon parity 315/316 (one test time limit, fixed). Owner decisions: keep 768 px; page speed (R11) and SIGHTING-154 are follow-ups. Next: one PR 117 -> main (closes 116, 117, 112 Phase B) on the owner's OK; then spec-118 (Gate 1). Follow-ups: deploy the fix image, try cancelling a queued GPU run, review M7/M8.
- **2026-11-14 — spec-117 M2 done: Slovakia26 ran on the GPU from the app and survived the PC dropping out.** Deployed `albumify-curator`; three failures fixed on the way (SIGHTING-153: worker import, idle transaction, one-at-a-time uploads); run `f7d8ba85` finished with this PC's API and UI stopped, results in Albums. Saving dropped from 20 min to ~1 min, a local run from 24 to 4.9 min. Open: picks differ by 3 of ~330 between re-runs (SIGHTING-154), pages over 2 s (Streamlit drawing 300 photos). Next: M3 close-out (secret scan, full suite, Budapest gate, /code-review, PR 117 to main).
- **2026-11-13 — [spec-118](specs/118-album-tiers-gate1/spec.html) album tiers drafted.** Owner reviewed every pick of Slovakia26 run `52776cc5` (K=51): Best 10 10/10 kept, Best 30 28/30, all 219/299 ([report](reports/2026-11-13_slovakia26_picks_review/report.html)). The tail is weak, the top is not: show Best 10 / 30 / All and judge Gate 1 on Best 30; quality fixes (near-duplicates, dull photos, bad faces, time/geo scenes, sharpness filter) parked in spec-118 and scored against the review. Spec-117: real migration to Neon done (17 tables, counts verified); T8.1 running.
- **2026-11-06 — [spec-117](specs/117-neon-r2-one-database/spec.html) one cloud database drafted.** Reviewing the 10-23 Slovakia26 L4 run found it unusable: face clustering ran without its settings (80 people for about 4), and photos in no scene were dropped as near-duplicates (SIGHTING-146, fixed, not committed). The owner chose option A: every Albumify table on Neon, files on R2, and the L4 worker writes status, progress and results itself, so a dropped PC no longer kills a run (SIGHTING-145). Accounts set up and checked. Sharpness gate: 59 of 60 removals wrong on owner labels ([report](reports/2026-11-06_sharpness_labels/report.html)); bad picks are mostly people not looking or strangers in frame.
- **2026-10-31 — spec-116 W1-W3 built, not Implemented.** One run path works on this PC and passes every suite. Open: 768 px fails its Budapest check (sharpness gate, people; SIGHTING-144), and two L4 attempts never got a GPU (SIGHTING-145).
- **2026-10-25 — [spec-116](specs/116-one-run-path/spec.html) one run path drafted.** The owner could not find the spec-115 L4 run in Albums: it lived on the Jobs page only, with no reasons shown. Configure & Run gets a choice of where to run, and every run shows in Albums/Results/People. Then Gate 1. Near-duplicate picks filed as SIGHTING-142.
- **2026-10-23 — [spec-115](specs/115-album-workbench/spec.html) album workbench Implemented** (was spec-112 Phase A2); next: Gate 1, judged in this app (owner: a stable way to run and examine albums, locally or on the L4, comes before Gate 1; Gate 1 is then judged in that app). Run from the app, live status, re-run + compare, results-only copy-back (no pictures back from Modal), feature cache kept on a Modal Volume, input retention. Approved 2026-10-23 (inputs kept 7 days on Modal; re-run by pipeline name); W1 started.
- Last commit 2026-10-09: roadmap and rendered documentation. Latest worker fixes and run artifacts are still uncommitted.
- The last week worked Stages B and C (and the v1.5 agentic layer) **ahead of Stage A**. Gate 1 is still open.
- **Modal account blocker cleared:** auth, billing, image imports, and L4 smoke passed. Owner chose the shared GPU image for spec-110 acceptance, with CPU proof retained.
- Saved GPU retry: **142.186 s pipeline / 313.8 s driver wall**, four picks matching CPU; face detection + embeddings consume **101.850 s (72%)**. This 12-photo result does not establish the 100/300-photo latency gate.
- Next worker work (owner action): re-run `scripts/modal_curate_driver.py --src D:/Slovakia26 --start 300 --n 48 --job-id slovakia48 --twice` to close spec-110 AC4 (the ordering fix landed after the 2026-10-09 run), then once more to close AC5 (models must not re-download). Then profile face-model startup versus inference and benchmark 100/300 photos and cost. Built since: storage-reference `curate_job(job_id)` → normalized persisted `album.json`, Volume-backed model caches, and the local no-spend proof path (`--local-root`). See [109 updates](specs/109-parallel-gpu-execution/updates.html) and [110 tasks](specs/110-containerized-worker-modal-cpu/tasks.html).
- Other unblocked engineering: spec-106 P3 (control-plane API + job state machine). Spec-111 T1.4 remains a v1.5 task pending the scope decision.

## Decisions

| # | Decision | Status |
|---|---|---|
| 1 | Quality bar for Gate 1 | **Decided 2026-11-13:** Best 30 ≥ 90% kept and Best 10 all kept, owner-judged in the app (spec-118) |
| 2 | Worker host | **Decided 2026-10-04: Modal** (CPU first via spec-110, GPU via spec-109) |
| 3 | Content-safety stance for anonymous uploads | Open — rec: minimal ToS + short TTL for v1 |
| 4 | Agentic layer in v1 or v1.5 | Drifted: spec-111 P0/P1 built 2026-10-05. Needs an explicit call. |
| 5 | MVP scope: anonymous, bounded, TTL'd, no accounts | Open — rec: yes |
| 6 | GPU in v1 | **Reversed 2026-10-04:** CPU baseline 9.0 s/img makes GPU mandatory (was "WON'T v1") |
| 7 | Live DB + storage | **Decided 2026-10-10: Neon Postgres (free) + Cloudflare R2**; where the pipeline runs (local / Modal GPU / Modal CPU) is a config setting (spec-112) |

## Scope tiers

- **MUST (v1):** reliable live curation on bounded upload · quality proven · deployed URL with every job state designed · honest framing.
- **SHOULD (v1):** people view · why-picked score breakdown · showcase seed trips · "how it works" explainer.
- **COULD (v1.5):** AI verification layer (111) · album-type tuner · captions (108 P2) · thematic grouping.
- **WON'T (v1):** accounts · billing · live model training · multi-user persistence.

## Specs (PRDs)

| Spec | Title | Stage | Status | Progress & evidence |
|---|---|---|---|---|
| 121 | Product Desk (local web page replacing the CLI for product work) | Tooling (outside A-D) | Moved 2026-11-28 to its own repo, `product-desk` (D:\product-desk), developed there; sim-bench will adopt it with one `.desk/desk.yaml` | — |
| [120](specs/120-public-api-accounts/spec.html) | Accounts and a public API: signed-in users (invite list) upload up to 1,000 photos and keep their albums; quota, spend cap, durable queue, R2 uploads; old API frozen | C (next; productization plan steps 3-4) | In Progress — approved 2026-11-22; W1-W4 done (accounts, ownership/fast reads, uploads/limits, queue + staging on Modal); 2026-11-29 the trial album was not readable (SIGHTING-160), so W5 is now one run record + `run_steps` telemetry, then W6 album endpoints | [updates](specs/120-public-api-accounts/updates.html) · [plan](docs/project/productization_plan_2026-11-22.html) |
| [119](specs/119-repository-layer/spec.html) | One repository layer: every database read and write goes through a repository; the GPU worker stops importing the web API (spec-117 review M3, M2) | C (after launch) | Proposal 2026-11-14, not approved — parked until after launch (the public slice, `PublicAlbumRepo`, is built in spec-120); covers the plan's post-launch item "retire the old API" | [brief](specs/119-repository-layer/brief.html) · continues [086](specs/086-image-repository-over-rundb/spec.md) |
| [102](specs/102-albumify-vs-vlm/spec.html) | Albumify vs VLM blind A/B | A | In Progress — harness done, no verdict | [updates](specs/102-albumify-vs-vlm/updates.html) · reports: [Budapest](reports/2026-07-17_albumify_vs_vlm_budapest/report.html) · [Austria](reports/2026-07-18_albumify_vs_vlm_austria/report.html) · [Germany](reports/2026-07-18_albumify_vs_vlm_germany/report.html) · [Slovakia26](reports/2026-10-01_slovakia_analysis/report.html) |
| [104](specs/104-staged-process-isolation/spec.html) | Staged process isolation | B (enabler) | Implemented v1, merged to main 2026-09-28 | [updates](specs/104-staged-process-isolation/updates.html) · [REVIEW](specs/104-staged-process-isolation/REVIEW.html) · [capacity report](reports/2026-09-21_spec104_capacity/report.html) |
| [107](specs/107-input-triage-discard-review/spec.html) | Input triage + discard review | B | Implemented P0–P2 (2026-10-01); P3/P4 open | [updates](specs/107-input-triage-discard-review/updates.html) · [REVIEW](specs/107-input-triage-discard-review/REVIEW.html) · [Slovakia26 report](reports/2026-10-01_slovakia_analysis/report.html) |
| [108](specs/108-album-semantic-layer/spec.html) | Album semantic layer | B / v1.5 | P0–P1 done; P2 code-complete, live VLM awaits GPU | [updates](specs/108-album-semantic-layer/updates.html) · [REVIEW](specs/108-album-semantic-layer/REVIEW.html) · [RAM++ vs CLIP](reports/2026-10-01_ram_vs_clip_tagging/report.html) |
| [106](specs/106-albumify-web-showcase/spec.html) | Albumify Live Curator (the product) | C–D | In Progress — P0 done; [architecture](specs/106-albumify-web-showcase/architecture.html) · [plan](specs/106-albumify-web-showcase/plan.html) · [tasks](specs/106-albumify-web-showcase/tasks.html) | [updates](specs/106-albumify-web-showcase/updates.html) |
| [110](specs/110-containerized-worker-modal-cpu/spec.html) | Containerized worker on Modal (CPU) | C | In Progress — AC1-AC3 met (AC3 on a 48-photo Modal GPU job run); AC4 needs one re-run after the SIGHTING-126 fix; AC5 unproven; SIGHTING-128 open | [updates](specs/110-containerized-worker-modal-cpu/updates.html) |
| [118](specs/118-album-tiers-gate1/spec.html) | Album tiers: Best 10 / Best 30 / All, ranked and spread over scenes; Gate 1 judged on Best 30; review yardstick + parked quality backlog | A/C (Gate 1, after 117) | Draft 2026-11-13 — awaiting owner approval | [updates](specs/118-album-tiers-gate1/updates.html) · [tasks](specs/118-album-tiers-gate1/tasks.html) · [review](reports/2026-11-13_slovakia26_picks_review/report.html) |
| [117](specs/117-neon-r2-one-database/spec.html) | One cloud database: every Albumify table on Neon, files on R2, the L4 worker writes the database; runs survive a dropped PC | C (next, before Gate 1) | Implemented 2026-11-20 — PR #5 (`7ddfada`); Neon + R2, worker writes the DB, GPU runs survive a dropped PC | [updates](specs/117-neon-r2-one-database/updates.html) · [tasks](specs/117-neon-r2-one-database/tasks.html) |
| [116](specs/116-one-run-path/spec.html) | One run path: choose this PC or the L4 in Configure & Run; every run shows in Albums/Results/People | C (next, before Gate 1) | Implemented 2026-11-20 — merged with 117 (PR #5) | [updates](specs/116-one-run-path/updates.html) · [tasks](specs/116-one-run-path/tasks.html) |
| [115](specs/115-album-workbench/spec.html) | Album workbench: run, re-run and examine albums, local or L4 | C (next, before Gate 1) | Implemented 2026-10-23 — run/re-run/cancel albums from the app on this PC or the L4; photos up once, results only back (5 files, was 993); L4 re-run 46 s vs 437 s from the cache; review ACCEPT | [updates](specs/115-album-workbench/updates.html) · [tasks](specs/115-album-workbench/tasks.html) · [REVIEW](specs/115-album-workbench/REVIEW.html) |
| [112](specs/112-live-db-storage-runner/spec.html) | Live DB + storage, runner as config (Neon + R2) | C | Implemented 2026-11-20 — Phase A built and proven (L4); A2 done as spec-115; Phase B done as spec-117 (PR #5) | [updates](specs/112-live-db-storage-runner/updates.html) · [tasks](specs/112-live-db-storage-runner/tasks.html) |
| [113](specs/113-remove-cluster-people/spec.html) | Remove the deprecated `cluster_people` step | B (clean-up) | Implemented 2026-10-18 — removal + regression suite (4 albums PASS), review ACCEPT, Budapest gate 11/11 | [updates](specs/113-remove-cluster-people/updates.html) · [tasks](specs/113-remove-cluster-people/tasks.html) |
| [114](specs/114-compare-jobs-view/spec.html) | Compare two jobs in the app (regression results, CPU vs L4, before/after) | C | Implemented 2026-10-17 — Compare runs page; regression runs in the app's job list; review ACCEPT (F1–F6 TODO) | [updates](specs/114-compare-jobs-view/updates.html) · [tasks](specs/114-compare-jobs-view/tasks.html) |
| [109](specs/109-parallel-gpu-execution/spec.html) | GPU enablement + parallelism | C | In Progress — 12-photo GPU run matches CPU picks/theme; face stack dominates; full-size gate pending | [updates](specs/109-parallel-gpu-execution/updates.html) · [CPU baseline](reports/2026-10-04_spec109_baseline/summary.html) · [Modal explainer](specs/109-parallel-gpu-execution/modal_explainer.html) |
| [111](specs/111-ai-verification-layer/spec.html) | AI verification layer | v1.5 | In Progress — P0 + P1 core built 2026-10-05 (owner call pending on v1 vs v1.5) | [updates](specs/111-ai-verification-layer/updates.html) |
| [105](specs/105-vlm-merge-arbiter/spec.html) | VLM merge arbiter | — | Superseded by 111 checkpoint #1 | [updates](specs/105-vlm-merge-arbiter/updates.html) |
| [103](specs/103-scene-clustering-geo-time-fusion/spec.html) | Scene clustering geo/time fusion | B (optional) | In Progress — gated off by default | [updates](specs/103-scene-clustering-geo-time-fusion/updates.html) · [fusion report](reports/2026-07-21_scene_clustering_fusion/report.html) |

## Definition of done

- Public URL loads cold and works first try on a device that isn't the owner's.
- A stranger's bounded upload returns a good curated album, live.
- Curation quality validated with a number and honest framing.
- Every job state designed: queued / rejected / timeout / failed / expired.
- Never OOMs under adversarial input; spend is capped.
- AC1–AC10 (spec-106 plan.html §11) hold on the deployed URL.
- "How it works" + honest vs-VLM narrative live.
- REVIEW.md clean · CHANGES_LOG · README with one-command run and deploy.
- v1.5 ideas parked here, not half-built in v1.

## Risks

| Risk | Level | Mitigation |
|---|---|---|
| Scope creep (every subsystem has a rabbit hole) | highest | Freeze v1 scope; every task must answer "does this serve shipping?" |
| Quality shortfall on fresh photos | high | Stage A first; targeted fix to the weak pass, not a rebuild |
| First-run trust (slow/failed first upload) | med | Showcase seed + honest progress + cold-start budget |
| Cost blowup on a public endpoint | med | Scale-to-zero + caps + TTL + budget alarm |
| Solo bandwidth | med | Strict critical-path order; defer v1.5 |

## Related trackers

- `TODO.md` — task-level items and review follow-ups.
- `docs/project/SIGHTINGS.md` — open bugs.
- `CHANGES_LOG.md` — every change, newest first.
