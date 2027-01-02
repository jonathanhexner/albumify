# Albumify — Roadmap

**This is the single roadmap file. Read it first every session; every spec below links back here.**
Last revised: 2026-12-04 (goal, stages, decisions and spec rows reconciled to the 2026-11-22 productization plan and spec-120 W1-W5). Links point to rendered HTML.
Interactive view (tabs: overview, original vs now, schedule, features, PRDs, system design, parallel agents, decisions, issues): [roadmap explorer](docs/project/roadmap_explorer.html) — hand-written, update it with this file.
Latest management review: [status 2026-12-04](docs/project/productization_status_2026-12-04.html) · plan of record: [productization plan 2026-11-22](docs/project/productization_plan_2026-11-22.html).

Readable view: `ROADMAP.html` (generated — run `.venv/Scripts/python scripts/md2html.py ROADMAP.md` after editing this file).

---

## Goal

**One development goal; every PRD below serves it.** Ship Albumify as a finished portfolio piece: a public website where an invited, signed-in user uploads a trip (up to 1,000 photos) and gets back a private curated album (Best 30 by default, why each photo was picked, the people in it), live, from the real pipeline on a scale-to-zero GPU worker, with spend capped and face data handled with consent.

Two kinds of "done": **it runs reliably** (engineering, known path) and **the picks are good** (the bet, must be measured). Since 2026-11-22 the order is: ship with the part that already meets the bar (the top 30), measure and tune picking after launch.

### How the PRDs serve the goal

```
GOAL: public site, signed-in upload -> private album (Best 30), live on GPU
 |
 |-- engine (built) ......... 104 isolation · 107 triage · 108 tags · 113 cleanup
 |-- run + storage (built) .. 115 workbench · 116 one run path · 117 Neon + R2 (112 done through these)
 |-- GPU worker (built) ..... 109 GPU · 110 Modal worker   (goals met in use; close pending)
 |-- public API (active) .... 120 accounts + public API (W1-W5 done, W6-W7 open)
 |-- website (next) ......... website spec, not yet written (front end of 106)
 |-- picks shown (launch) ... 118 launch slice: Best 30 + correct reasons + scenes by time + true near-duplicates
 |-- after launch ........... 118 Gate 1 + quality backlog · 119 repositories · 102 VLM A/B · 154 determinism
 '-- parked (v1.5 / later) .. 103 geo-time scenes · 108 P2 captions · 111 AI verification · 107 P3/P4
```

## Stages and gates

```
STAGE B  finalize engine ──► gate: folder -> album, one command            DONE
STAGE C  build service   ──► gate: public API + website, invite-only beta   ACTIVE
STAGE D  harden + ship   ──► SHIP GATE: public URL, AC1-AC10               NEXT
STAGE A  prove the picks ──► GATE 1 on 3 trips + quality tuning  BEFORE LAUNCH (decision 32, 2027-01-01)
         narrative (parallel, low effort)
```

| Stage | What | Gate | Status (2026-12-04) |
|---|---|---|---|
| A — Prove the picks | Owner review of real trips; review-scoring script; quality backlog (spec-125) | GATE 1: Best 30 ≥ 90% kept and Best 10 all kept (decided 2026-11-13) | **Back before launch (decision 32, 2027-01-01): Gate 1 on all 3 trips.** Was moved after launch 2026-11-22. Evidence on one trip meets the bar: Best 10 10/10, Best 30 28/30, all picks 219/299 ([review](reports/2026-11-13_slovakia26_picks_review/report.html)). Launch shows Best 30 by default. |
| B — Finalize the engine | album contract, triage, tags, one run path, cloud storage | one command: folder → album | **Done.** Specs 104, 107 P0-P2, 108 P0-P1, 113, 115, 116, 117 merged. |
| C — Build the service | public API with accounts (120) → website (spec to write) → showcase trips | invite-only beta on a public URL | **Active.** spec-120 W1-W5 built (accounts, ownership, uploads + limits, quota, spend cap, queue + staging on Modal, one run record); W6 re-planned and approved 2026-12-19 (reads + Best 5-50 + photo links, launch edits + re-run, delete with a 30-day copy; ~9 days), W7 open; SIGHTING-164 (30 s poller used up Neon's free quota) fixed in code; the SIGHTING-160 real trial waits for the Neon reset (~31 Dec). Website: [spec-122](specs/122-public-website/spec.html) drafted 2026-12-27, waiting for the owner's go. ~34% of the plan's 70 days done. |
| D — Harden, polish, ship | odd uploads, 1,000-photo run, load + security pass, auto-delete and spend alert seen firing, AC1–AC10 on the public URL, REVIEW.md | SHIP GATE | Not started. **Likely launch around 17-23 March 2027** (range late Feb – April), moved 2026-12-27: the website plan (122) measured ~31 days plus share links (~5) and ~3 weeks of hardening. |
| Narrative (parallel) | "how it works" page (in the website plan), honest vs-VLM panel (N=1 caveat), short technical write-up | — | Not started. |

## Current position

- **2027-01-02 — spec-120 album service merged to main (PR #7).** Accounts, uploads, albums, people edits, delete + restore, retention on Neon + R2 + Modal; every real cloud check passes. Private tester app live; 3 trips recorded; Gate 1 yardstick built; sharpness fix brings back ~120 wrongly removed photos. Next: website screens (spec-122 W2+), your labels for Gate 1, usability rounds.

- **2027-01-01 — spec-118 Implemented (owner).** Launch slice merged into spec-120 on 2026-12-18; Best N is served by spec-120 R11; Gate 1 and the review yardstick move to spec-125 (Draft). The `sim-bench-118` and `sim-bench-117-m3` worktrees were removed (branches kept).
- **2026-12-28 — spec-120 W6c, T6.7a and W7 built (code + tests, SQLite only).** Delete/restore/purge, optional trip name (else named by dates), originals deleted after 7 days, photo reports, daily Modal sweep and the public API ready to deploy; code review 0 High. Next: the real checks ~31 Dec ([updates](specs/120-public-api-accounts/updates.html)), then the PR.
- **2026-12-28 — website plan (spec-122) approved by the owner.** Next: Neon trial ~31 Dec (SIGHTING-160), spec-120 W6c + W7, merge to main, then website W0-W6 from early January. Product Desk now opens this worktree (`D:/sim-bench-117/.desk/desk.yaml`).
- **2026-12-28 — [spec-124](specs/124-google-sign-in/spec.html) Google sign-in fixed in plan, check built.** Owner: Google sign-in gives no account choice and shows "Access blocked" (SIGHTING-165). Cause: the Clerk app runs on Clerk's shared Google client with the account picker off. `scripts/check_google_signin.py` checks the real app (now 4 PASS / 3 FAIL). Next: owner's ~15 min of Clerk + Google settings ([steps](specs/124-google-sign-in/brief.html)), then a two-account trial.
- **2026-12-06 — spec-118 launch slice in Code Review (uncommitted, branch `spec/118-album-tiers`).** Scenes cut at 3 h gaps and near-duplicates from a real similarity + 10-minute check: Slovakia26 re-run has 0 scenes spanning days (was 20) and 0 cross-day near-duplicates (was 23), every near-duplicate has one winner; reasons fixed (SIGHTING-149/150). Budapest gate 11/11. `AlbumTiers` (Best N) built, not yet served (W2/W3 after launch). [updates](specs/118-album-tiers-gate1/updates.html)
- **2026-12-04 — management review; PRDs reconciled.** spec-120 W5 (one run record, `run_steps`) is code-complete with 849 tests green but uncommitted, and its real 50-photo trial (closes SIGHTING-160) has not run; no commits since 2026-11-29. Every PRD's status line and updates.md checked against this roadmap ([status page](docs/project/productization_status_2026-12-04.html)). Next: trial + commit W5, owner creates the Clerk app, spec-120 W6-W7, owner decisions, then the website spec.
- **2026-11-22 — productization re-planned; [spec-120](specs/120-public-api-accounts/spec.html) drafted.** Owner: ship first with the top 30 picks, improve picking after launch; accounts in v1; new small public API instead of exposing the current FastAPI; Next.js website. Estimate ~70 focused days ([plan](docs/project/productization_plan_2026-11-22.html)). spec-120 (accounts + public API) awaits approval; the website spec follows.
- **2026-11-20 — specs 116 + 117 Implemented (PR #5 merged, `7ddfada`).** Albumify runs on Neon + R2; GPU runs write their own results and survive this PC dropping out. Two run-lifecycle gaps found and fixed (SIGHTING-157 dead runs stuck "running", SIGHTING-158 delete left the run in Albums). Next: spec-118 (album tiers, Gate 1), waiting for owner approval.
- **2026-11-15 — specs 116 + 117 M3 closed: every check green, both reviews accepted (no High open).** Merged branch `b95e485`: full suite 1824 passed / 0 failed, Budapest 11/11, secret scan 0 hits, Neon parity 315/316 (one test time limit, fixed). Owner decisions: keep 768 px; page speed (R11) and SIGHTING-154 are follow-ups. Next: one PR 117 -> main (closes 116, 117, 112 Phase B) on the owner's OK; then spec-118 (Gate 1). Follow-ups: deploy the fix image, try cancelling a queued GPU run, review M7/M8.
- **2026-11-14 — spec-117 M2 done: Slovakia26 ran on the GPU from the app and survived the PC dropping out.** Deployed `albumify-curator`; three failures fixed on the way (SIGHTING-153: worker import, idle transaction, one-at-a-time uploads); run `f7d8ba85` finished with this PC's API and UI stopped, results in Albums. Saving dropped from 20 min to ~1 min, a local run from 24 to 4.9 min. Open: picks differ by 3 of ~330 between re-runs (SIGHTING-154), pages over 2 s (Streamlit drawing 300 photos). Next: M3 close-out (secret scan, full suite, Budapest gate, /code-review, PR 117 to main).
- **2026-11-13 — [spec-118](specs/118-album-tiers-gate1/spec.html) album tiers drafted.** Owner reviewed every pick of Slovakia26 run `52776cc5` (K=51): Best 10 10/10 kept, Best 30 28/30, all 219/299 ([report](reports/2026-11-13_slovakia26_picks_review/report.html)). The tail is weak, the top is not: show Best 10 / 30 / All and judge Gate 1 on Best 30; quality fixes (near-duplicates, dull photos, bad faces, time/geo scenes, sharpness filter) parked in spec-118 and scored against the review. Spec-117: real migration to Neon done (17 tables, counts verified); T8.1 running.
- **2026-11-06 — [spec-117](specs/117-neon-r2-one-database/spec.html) one cloud database drafted.** Reviewing the 10-23 Slovakia26 L4 run found it unusable: face clustering ran without its settings (80 people for about 4), and photos in no scene were dropped as near-duplicates (SIGHTING-146, fixed, not committed). The owner chose option A: every Albumify table on Neon, files on R2, and the L4 worker writes status, progress and results itself, so a dropped PC no longer kills a run (SIGHTING-145). Accounts set up and checked. Sharpness gate: 59 of 60 removals wrong on owner labels ([report](reports/2026-11-06_sharpness_labels/report.html)); bad picks are mostly people not looking or strangers in frame.
- **2026-10-31 — spec-116 W1-W3 built, not Implemented.** One run path works on this PC and passes every suite. Open: 768 px fails its Budapest check (sharpness gate, people; SIGHTING-144), and two L4 attempts never got a GPU (SIGHTING-145).
- **2026-10-25 — [spec-116](specs/116-one-run-path/spec.html) one run path drafted.** The owner could not find the spec-115 L4 run in Albums: it lived on the Jobs page only, with no reasons shown. Configure & Run gets a choice of where to run, and every run shows in Albums/Results/People. Then Gate 1. Near-duplicate picks filed as SIGHTING-142.
- **2026-10-23 — [spec-115](specs/115-album-workbench/spec.html) album workbench Implemented** (was spec-112 Phase A2); next: Gate 1, judged in this app (owner: a stable way to run and examine albums, locally or on the L4, comes before Gate 1; Gate 1 is then judged in that app). Run from the app, live status, re-run + compare, results-only copy-back (no pictures back from Modal), feature cache kept on a Modal Volume, input retention. Approved 2026-10-23 (inputs kept 7 days on Modal; re-run by pipeline name); W1 started.
- *Older notes below are from 2026-10-09 and kept as history; spec-115/116/117 have since replaced them.*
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
| 3 | Content safety for uploads | **Decided 2026-11-22:** invite list, terms + a report button, originals deleted after 7 days (spec-120). Terms text still to write |
| 4 | Agentic layer (spec-111) in v1 or v1.5 | **Decided 2026-11-22 (plan):** v1.5, after launch |
| 5 | MVP scope | **Decided 2026-11-22 (reverses "anonymous, no accounts"):** accounts in v1 with an invite list; ≤ 1,000 photos per upload; 3 albums / 3,000 photos per account a month; private albums; rename-person the only edit; face-grouping consent + delete everything; US region |
| 6 | GPU in v1 | **Reversed 2026-10-04:** CPU baseline 9.0 s/img makes GPU mandatory. **2026-11-28:** every public upload runs on the GPU (CPU measured 16.8 s/photo) |
| 7 | Live DB + storage | **Decided 2026-10-10: Neon Postgres (free) + Cloudflare R2**; where the pipeline runs (local / Modal GPU / Modal CPU) is a config setting (spec-112) |
| 8 | Order of work | **Decided 2026-11-22:** ship with the top 30 first; Gate 1 verdict and picking quality after launch |
| 9 | Public API | **Decided 2026-11-22:** a new small public API (spec-120) on Modal; the current FastAPI stays owner-only and frozen |
| 10 | Spend | **Decided 2026-11-22:** $50 a month cap, alert at 80%, at most 2 GPU jobs at once |
| 11 | Sign-in | **Decided 2026-11-22:** Clerk (Google + email link). Clerk app created and `CLERK_ISSUER` in the Modal secret (2026-12-18) |
| 12 | Website | **Decided 2026-11-22:** Next.js on Vercel. Spec not yet written |
| 13 | Developer view | **Decided 2026-12-05:** anyone can switch it on (scores, per-step decisions, run details, a Developer tab per album). See the [website mock](docs/project/website_mock.html) |
| 14 | Re-run with a different style | **Decided 2026-12-05:** uses one of the 3 monthly albums; only within the 7 days originals are kept. **At launch** (owner 2026-12-19): spec-120 W6b |
| 15 | User edits | **Decided 2026-12-05:** users can fix face groups (merge, split off, move a photo, mark "not a person", undo) and edit everything else in the album. **Reverses spec-120 R12** ("the only edit is renaming a person"); spec-120 W6 re-planned 2026-12-19 per owner D3 "core": rename, merge, "not a person" at launch; split, move a photo, undo after |
| 16 | Small people groups | **Decided 2026-12-05:** shown, never hidden; listed under "Smaller groups" so users can merge or remove them |
| 17 | Full-size view | **Decided 2026-12-20:** tapping a photo opens a 2048 px high-quality copy of every photo (made while staging, location removed); originals still deleted after 7 days. Analysis stays at 768 px. spec-120 W6a (R10) |
| 18 | Save and share | **Decided 2026-12-20 (owner, documents page):** at launch users can save photos to their phone (each photo and Best N) **and** share them with a link family can open without an account; anyone with the link can open or forward it; the owner can turn a link off. Changes the "only you can see" promise for shared photos (privacy text). Reverses spec-120's "share links" non-goal. Team estimate 4-6 days beyond saving (API + website); to plan with `/prd` and review before building |
| 19 | Album wording | **Decided 2026-12-27:** the owner left the 14 album texts to the team ("a minor detail"). Kept as drafted, two changed after review: text 11 now says "Please try again" (it also shows when our side failed), text 7 says "best picks" to match the tab. Texts live in `configs/wording/en.yaml` |
| 20 | AI-written wording | **Owner idea 2026-12-26, after launch:** an AI writes each photo's line, starting from a guide of recommended words and free to use others when needed, using only facts Albumify measured; the fixed text stays as the fallback. Needs a plan with sample albums before any build; builds on the existing per-photo caption step (off by default) |
| 21 | Working mode | **Decided 2026-12-28 (owner, [decision page](docs/project/decisions_2026-12-28.html)):** ask once, then build. Claude finishes approved plans alone, commits and pushes to the work branch, daily update. Still asks for: merge to main, going public, deleting real data, spend over the cap, legal or privacy text |
| 22 | Cloud test spend | **Decided 2026-12-28:** Claude may spend up to $5 a day on cloud test runs (Modal, R2, Neon), logged in the daily update. Users' $50/month cap unchanged |
| 23 | Neon quota | **Decided 2026-12-28:** wait for the free-plan reset (~31 Dec); build on the local database meanwhile |
| 24 | Merge to main | **Decided 2026-12-28:** spec-120 branch merges after the real proof run (SIGHTING-160) and a clean code review; Claude opens the PR, the owner clicks merge |
| 25 | Trip name at upload | **Decided 2026-12-28 (pick accepted):** optional; empty = named by its dates. Unblocks spec-120 T6.7a |
| 26 | Originals kept | **Re-confirmed 2026-12-28:** 7 days (privacy: full-size photos carry GPS; not cost) |
| 27 | Google sign-in settings | **Decided 2026-12-28:** owner's ~15 min of Clerk + Google settings when website W1 builds sign-in (spec-124 parked until then) |
| 28 | Stale specs | **Decided 2026-12-28:** specs still marked In Progress but inactive become Parked; list in the daily update |
| 29 | Product Desk | **Decided 2026-12-28:** Albumify gets feature cards, rendered spec pages, a trimmed navigator; the old `D:/sim-bench` entry is renamed "Albumify (old branch)", not removed |
| 30 | The mock | **Decided 2027-01-01 (owner, [road ahead](docs/project/roadmap_next_2027-01.html)):** the mock is the real website (spec-122) running on recorded albums of the 3 trips; agents test what ships |
| 31 | Algorithm timing | **Decided 2027-01-01:** the algorithm lane (spec-125) starts now, in parallel with the app |
| 32 | Launch readiness | **Decided 2027-01-01 (owner: "we launch only when we're really ready, nothing half baked"):** launch waits for Gate 1 on all 3 trips (Slovakia, Germany, Budapest) plus the usability bar. No fixed launch date. Replaces decision of 2026-11-22 (Gate 1 after launch). **Tester builds early:** a private tester app for the owner as soon as possible, updated as pieces land |
| 33 | Who judges picks | **Decided 2027-01-01:** owner labels Germany + Budapest; agent reviews run too (they pre-flag obvious failures, and agent-vs-owner disagreements are shown); the owner's labels are the yardstick |
| 34 | UI yardstick | **Decided 2027-01-01:** Google Photos studied from public help pages and screenshots, no photos uploaded to Google. Hard floor: no task may be worse than Google Photos (taps, dead ends, clarity) |
| 35 | Code review gate v2 | **Owner request 2027-01-01:** every new or changed module gets a scorecard: SOLID 1-5, no domain logic in generic blocks, few if/else and try/except, telemetry at boundaries, single responsibility, small with no duplicates |
| 36 | Merge to main | **Decided 2027-01-01 (owner):** Claude merges when every check is green (full suite, review gate v2, Budapest gate, real cloud checks where relevant) and sends a one-page summary after. Replaces decision 24's owner click |
| 37 | Bugs found while working | **Decided 2027-01-01:** fix, then report: sighting + fix + test + gate, reported after. Ask first only if the fix changes what users see or how the product behaves |
| 38 | Legal text | **Decided 2027-01-01:** Claude drafts privacy, consent and terms from what the service really keeps; nothing goes live until the owner approves the final text |
| 39 | Tester app deploys | **Decided 2027-01-01:** every checked build deploys to the owner's private Vercel app without asking; every address stays behind Vercel's login (checked before each deploy). Going public still needs the owner |
| 38a | Legal text | **Open 2027-01-02:** approve the drafts and answer C1-C8 on `specs/122-public-website/legal/review.html` (by 19 Jan) |
| — | Open (2026-12-28) | domain name (by 15 Feb) · example trips + consent · privacy and terms text (by 19 Jan) · close 109/110, park 102/103/107 P3-P4/108 P2/111 |
| — | Was open (2026-12-04) | display copies for every photo or Best 30 only · trip name at upload · domain name · terms text · spec-118 launch slice vs whole · 3 showcase trips + consent · close 109/110, park 102/103/107 P3-P4/108 P2/111 |

## Scope tiers

- **MUST (v1):** invite-only accounts + sign-in · upload up to 1,000 photos with limits, quota and spend cap · live curation on the GPU with every job state designed · private album, Best 30 by default with correct reasons · people view · delete album / delete everything · 7-day retention of originals · honest framing.
- **SHOULD (v1):** showcase trips a recruiter opens without signing in · "how it works" page · photo detail (why picked or dropped).
- **COULD (v1.5):** AI verification layer (111) · album-type tuner · captions (108 P2) · thematic grouping · resume a run from its last step.
- **WON'T (v1):** billing / paid tier · sharing links · editing beyond rename-person · live model training. *(Accounts moved from WON'T to MUST on 2026-11-22.)*

## Specs (PRDs)

Grouped by how each spec serves the goal above. Every spec dir has spec.md + updates.md (rendered .html); spec-119 onward also a layered `brief.html`.

| Spec | Title | Serves the goal as | Status (2026-12-04) | Progress & evidence |
|---|---|---|---|---|
| **Active and next (critical path to launch)** | | | | |
| [120](specs/120-public-api-accounts/spec.html) | Accounts and a public API: signed-in users (invite list) upload up to 1,000 photos and keep their albums; quota, spend cap, durable queue, R2 uploads; old API frozen | C · public API (active) | **Implemented 2027-01-02** (merged to main, PR #7, 824a047f): W1-W7, gate v2 0 FAIL, full suite 2459 passed, real cloud checks pass; R2 CORS moves to the website upload screen (spec-122, owner admin token) | [updates](specs/120-public-api-accounts/updates.html) · [tasks](specs/120-public-api-accounts/tasks.html) · [brief](specs/120-public-api-accounts/brief.html) · [W4 gap review](specs/120-public-api-accounts/w4_gap_review.html) · [plan](docs/project/productization_plan_2026-11-22.html) |
| [122](specs/122-public-website/spec.html) | The public website: Next.js on Vercel over the spec-120 API: sign-in and waiting list, upload that survives a sleeping phone, progress, album mode (Best 5-50, reasons, moments), photo + save, left out, people edits, delete / restore, account, sealed example albums, privacy page | C · website (next) | **In Progress**; W0, W1, W2 and the W3-W5 slice built 2027-01-02 (tester app, public pages, consent, upload, progress, delete/restore, account); legal drafts await the owner (specs/122-public-website/legal/review.html, choices C1-C8); W6 open | [updates](specs/122-public-website/updates.html) · [tasks](specs/122-public-website/tasks.html) |
| [124](specs/124-google-sign-in/spec.html) | Google sign-in that lets you choose the account: account picker always shown, Albumify's own Google client (no "Access blocked"), checked against the real Clerk app; SIGHTING-165 | C · before 122 W1 | In Progress 2026-12-28: check built (27 tests), real check 4 PASS / 3 FAIL until the owner's Clerk + Google steps | [updates](specs/124-google-sign-in/updates.html) · [tasks](specs/124-google-sign-in/tasks.html) · [brief](specs/124-google-sign-in/brief.html) |
| [123](specs/123-share-links/spec.html) | Share links (roadmap 18): one link per album family opens without an account; Best N minus hidden photos, people off by default, turned off at once | C · launch | **Implemented 2027-01-02** (gate v2 0 FAIL, API+serving 816, web 187, Playwright 115; 2 taps vs Google 3); owner choices C1-C6 open | [updates](specs/123-share-links/updates.html) · [brief](specs/123-share-links/brief.html) |
| [121](specs/121-resume-from-checkpoints/spec.html) | Resume a run from its last checkpoint: state saved to R2 after the slow stages, key in `run_steps.checkpoint_key`; a crashed or vanished run continues instead of starting over | C · harden lane (before launch) | Draft 2026-12-06 — owner asked for it ("do both"); column already added in spec-120 W5; code after W5 is committed; ~1-2 days | [updates](specs/121-resume-from-checkpoints/updates.html) · [tasks](specs/121-resume-from-checkpoints/tasks.html) |
| [118](specs/118-album-tiers-gate1/spec.html) | Album tiers: Best 10 / Best 30 / All, ranked and spread over scenes; Gate 1 judged on Best 30; review yardstick + parked quality backlog | C · launch slice, then A · Gate 1 after launch | **Implemented 2027-01-01** (owner) — launch slice (Best 30, honest reasons, scenes by time, true near-duplicates) reviewed (0 High) and merged into spec-120 2026-12-18; Best N served by spec-120 R11; Gate 1 and the review yardstick carried to spec-125 | [updates](specs/118-album-tiers-gate1/updates.html) · [tasks](specs/118-album-tiers-gate1/tasks.html) · [review](reports/2026-11-13_slovakia26_picks_review/report.html) |
| [125](specs/125-gate1-three-trips/spec.html) | Gate 1 on three trips: review yardstick (`score_review.py`), owner labels, Gate 1 verdict (carried from spec-118 R8, R11) | A · Gate 1 before launch (decision 32) | **In Progress 2027-01-01** (W1-W3 done: yardstick, labelling pages, agent pre-review; Slovakia passes Gate 1; Germany + Budapest wait for runs and owner labels) | [updates](specs/125-gate1-three-trips/updates.html) |
| [126](specs/126-review-gate-v2/spec.html) | Code-review gate v2: scorecard for every changed module (SOLID, domain leaks, complexity, telemetry, size, duplicates) | all stages | **Implemented 2027-01-01** (owner decision 35; baseline 78 FAIL on spec-120 code) | [updates](specs/126-review-gate-v2/updates.html) |
| [127](specs/127-picks-fix-round1/spec.html) | Picks fix round 1 (Gate 1 loop): sharpest-tile blur judgement, one frame per moment, eye reads (built, off) | A · Gate 1 | **Implemented 2027-01-02** (Slovakia all picks 74.3% -> 77.7%, Best 10/30 unchanged) | [updates](specs/127-picks-fix-round1/updates.html) |
| **Built: the engine, run path and cloud storage the product stands on** | | | | |
| [117](specs/117-neon-r2-one-database/spec.html) | One cloud database: every Albumify table on Neon, files on R2, the L4 worker writes the database; runs survive a dropped PC | C (next, before Gate 1) | Implemented 2026-11-20 — PR #5 (`7ddfada`); Neon + R2, worker writes the DB, GPU runs survive a dropped PC | [updates](specs/117-neon-r2-one-database/updates.html) · [tasks](specs/117-neon-r2-one-database/tasks.html) |
| [116](specs/116-one-run-path/spec.html) | One run path: choose this PC or the L4 in Configure & Run; every run shows in Albums/Results/People | C (next, before Gate 1) | Implemented 2026-11-20 — merged with 117 (PR #5) | [updates](specs/116-one-run-path/updates.html) · [tasks](specs/116-one-run-path/tasks.html) |
| [115](specs/115-album-workbench/spec.html) | Album workbench: run, re-run and examine albums, local or L4 | C (next, before Gate 1) | Implemented 2026-10-23 — run/re-run/cancel albums from the app on this PC or the L4; photos up once, results only back (5 files, was 993); L4 re-run 46 s vs 437 s from the cache; review ACCEPT | [updates](specs/115-album-workbench/updates.html) · [tasks](specs/115-album-workbench/tasks.html) · [REVIEW](specs/115-album-workbench/REVIEW.html) |
| [112](specs/112-live-db-storage-runner/spec.html) | Live DB + storage, runner as config (Neon + R2) | C | Implemented 2026-11-20 — Phase A built and proven (L4); A2 done as spec-115; Phase B done as spec-117 (PR #5) | [updates](specs/112-live-db-storage-runner/updates.html) · [tasks](specs/112-live-db-storage-runner/tasks.html) |
| [114](specs/114-compare-jobs-view/spec.html) | Compare two jobs in the app (regression results, CPU vs L4, before/after) | C | Implemented 2026-10-17 — Compare runs page; regression runs in the app's job list; review ACCEPT (F1–F6 TODO) | [updates](specs/114-compare-jobs-view/updates.html) · [tasks](specs/114-compare-jobs-view/tasks.html) |
| [113](specs/113-remove-cluster-people/spec.html) | Remove the deprecated `cluster_people` step | B (clean-up) | Implemented 2026-10-18 — removal + regression suite (4 albums PASS), review ACCEPT, Budapest gate 11/11 | [updates](specs/113-remove-cluster-people/updates.html) · [tasks](specs/113-remove-cluster-people/tasks.html) |
| [104](specs/104-staged-process-isolation/spec.html) | Staged process isolation | B (enabler) | Implemented v1, merged to main 2026-09-28 | [updates](specs/104-staged-process-isolation/updates.html) · [REVIEW](specs/104-staged-process-isolation/REVIEW.html) · [capacity report](reports/2026-09-21_spec104_capacity/report.html) |
| [110](specs/110-containerized-worker-modal-cpu/spec.html) | Containerized worker on Modal (CPU) | C · GPU worker (built) | In Progress on paper; goals met in use — the Modal worker runs every L4 job (spec-115/117 runs, spec-120 trial); AC4 "re-run reproduces" not met as written (3 of ~330 picks differ, SIGHTING-154); recommend close with 154 as a follow-up (owner call) | [updates](specs/110-containerized-worker-modal-cpu/updates.html) |
| [109](specs/109-parallel-gpu-execution/spec.html) | GPU enablement + parallelism | C · GPU worker (built) | In Progress on paper; L4/A10 runs in use (715 photos: 16.5 min of steps uncached, 33 s cached re-run; ~$1 for spec-117 M2). 100/300-photo latency + cost table not recorded; the 1,000-photo timing moves to the plan's Harden step; recommend close (owner call) | [updates](specs/109-parallel-gpu-execution/updates.html) · [CPU baseline](reports/2026-10-04_spec109_baseline/summary.html) · [Modal explainer](specs/109-parallel-gpu-execution/modal_explainer.html) |
| [107](specs/107-input-triage-discard-review/spec.html) | Input triage + discard review | B | Implemented P0–P2 (2026-10-01); P3/P4 not needed for launch — recommend park | [updates](specs/107-input-triage-discard-review/updates.html) · [REVIEW](specs/107-input-triage-discard-review/REVIEW.html) · [Slovakia26 report](reports/2026-10-01_slovakia_analysis/report.html) |
| [108](specs/108-album-semantic-layer/spec.html) | Album semantic layer | B / v1.5 | P0–P1 done and used (tags, theme); P2 captions = v1.5 — recommend park | [updates](specs/108-album-semantic-layer/updates.html) · [REVIEW](specs/108-album-semantic-layer/REVIEW.html) · [RAM++ vs CLIP](reports/2026-10-01_ram_vs_clip_tagging/report.html) |
| [106](specs/106-albumify-web-showcase/spec.html) | Albumify Live Curator (the product) | C–D · product spec (partly superseded) | In Progress (P0 album contract done). Its control plane was delivered by 115-117 + 120; its front end moves to the website spec; its AC1-AC10 stay the ship gate. Anonymous-upload design superseded by accounts (2026-11-22) | [updates](specs/106-albumify-web-showcase/updates.html) |
| **After launch / parked** | | | | |
| [119](specs/119-repository-layer/spec.html) | One repository layer: every database read and write goes through a repository; the GPU worker stops importing the web API (spec-117 review M3, M2) | C · after launch | Proposal 2026-11-14, parked until after launch (owner, 2026-11-27); the public slice `PublicAlbumRepo` is built in spec-120 | [brief](specs/119-repository-layer/brief.html) · continues [086](specs/086-image-repository-over-rundb/spec.md) |
| [102](specs/102-albumify-vs-vlm/spec.html) | Albumify vs VLM blind A/B | A · after launch (narrative) | In Progress — harness + 4 trip reports, no human verdict; feeds the honest vs-VLM panel after launch (N=1 caveat) | [updates](specs/102-albumify-vs-vlm/updates.html) · reports: [Budapest](reports/2026-07-17_albumify_vs_vlm_budapest/report.html) · [Austria](reports/2026-07-18_albumify_vs_vlm_austria/report.html) · [Germany](reports/2026-07-18_albumify_vs_vlm_germany/report.html) · [Slovakia26](reports/2026-10-01_slovakia_analysis/report.html) |
| [111](specs/111-ai-verification-layer/spec.html) | AI verification layer | v1.5 | P0 + P1 core built 2026-10-05; v1.5 by the 2026-11-22 plan — recommend park | [updates](specs/111-ai-verification-layer/updates.html) |
| [103](specs/103-scene-clustering-geo-time-fusion/spec.html) | Scene clustering geo/time fusion | B (optional) · parked | Gated off by default; time/geo scenes are in spec-118's after-launch backlog — recommend park | [updates](specs/103-scene-clustering-geo-time-fusion/updates.html) · [fusion report](reports/2026-07-21_scene_clustering_fusion/report.html) |
| [105](specs/105-vlm-merge-arbiter/spec.html) | VLM merge arbiter | — | Superseded by 111 checkpoint #1 | [updates](specs/105-vlm-merge-arbiter/updates.html) |
| **Tooling (outside the product)** | | | | |
| 121 | Product Desk (local web page replacing the CLI for product work) | Tooling (outside A-D) | Moved 2026-11-28 to its own repo, `product-desk` (D:\product-desk), developed there; sim-bench will adopt it with one `.desk/desk.yaml` | — |

## Definition of done

- Public URL loads cold and works first try on a device that isn't the owner's.
- An invited stranger's upload (up to 1,000 photos) returns a good private album, live; delete-everything works.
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
| Quality shortfall on fresh photos | high | Best 30 by default (meets the bar on one trip); showcase trips chosen for a strong top 30; Gate 1 on more trips right after launch |
| Website is the largest block and a new stack | high | Spec it during spec-120 W6-W7 against a fixed API contract; a second person would save 3-4 weeks |
| Face data is personal data | med | Consent before upload (built), delete everything (spec-120 W6), privacy policy page (website) |
| First-run trust (slow/failed first upload) | med | Showcase seed + honest progress + cold-start budget |
| Cost blowup on a public endpoint | low | $50/month cap (built), quota per account (built), 2 GPU jobs at once, invite list |
| Solo bandwidth | med | Strict critical-path order; defer v1.5 |

## Related trackers

- `TODO.md` — task-level items and review follow-ups.
- `docs/project/SIGHTINGS.md` — open bugs.
- `CHANGES_LOG.md` — every change, newest first.
