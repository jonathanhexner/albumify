# spec-122 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap stage: **C** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** In Progress (approved 2026-12-28; amended 2027-01-01 by owner decisions 30, 34, 39; W1 tester v0 built; W3-W5 screens built 2027-01-02; W0 service support built 2027-01-02; W2 public pages, consent and legal drafts built 2027-01-02)


## 2027-01-02 — W2: public pages, consent screen, legal drafts for the owner

Branch `lane/122-w2-public-pages` (worktree `D:\albumify-lanes\w2`) on 4ed33a25. Owner decisions 38 (we draft, the
owner approves the final text), 34 (Google Photos floor), 39 (private tester deploys), 32 (invite-only beta).

```
 visitor  /  (3 steps, examples)  /how  /privacy  /terms        all public (proxy), footer -> /privacy everywhere
            |                                 ^ words = specs/122-public-website/legal/*.md (legal_words.mjs)
            |                                 "Draft, not approved" until a draft's Status says approved
            +--> /showcase/<slug>  ShowcaseSource (own folder, picks only; imports no feed/client/session)
 signed in  /albums/**, /upload --requireConsent--> /welcome (2 boxes) --agree()--> POST /v1/me/consent --> back
            /account  "Withdraw face grouping" --withdrawFaces()--> DELETE /v1/me/consent (note: what happens today)
```

| Claim | Evidence |
|---|---|
| Landing: 3 steps, the way in, examples (tester: one recorded trip, said so); no redirect to Albums | `web/tests/e2e/public_pages.spec.ts::the landing page` (phone + desktop) |
| How it works says only what the service does (7-day originals, at most 2 per moment, reasons under Left out, what it doesn't do yet) | `public_pages.spec.ts::How it works`; each claim is a row of `legal/facts.md` or `configs/public.yaml` |
| Privacy covers what is kept and for how long, where faces are processed, friends and children, the consent date, that a shared link shows photos to anyone who has it | `public_pages.spec.ts::Privacy covers ...`; `web/tests/unit/legal.test.ts` (7 topics) |
| Privacy and Beta terms show the draft under a "Draft, not approved" banner; the notes for a lawyer never reach the site | `public_pages.spec.ts` (2 x 2); `legal.test.ts::every draft is a draft`, `::the notes ... never reach the site` |
| The site shows the drafts word for word (one source: `legal/*.md`) | `legal.test.ts::wording/en.json holds the drafts as they are` (`legal_words.mjs --check` too) |
| A privacy link in the footer of every page (14 pages incl. album, people, left out, upload, account, 404) | `public_pages.spec.ts::every page has the privacy link` |
| Access basics: one h1, landmarks, heading order, alt text, named controls, labelled inputs, 44 px, no sideways scroll, light + dark, keyboard focus visible | `public_pages.spec.ts` (3 tests x 2 sizes) |
| Consent: Albums and Upload ask first; both boxes needed (browser and server); agreeing records both and returns where you were going; an agreed account never sees it; no open redirect | `web/tests/e2e/consent.spec.ts` (4 x 2); `web/tests/unit/consent.test.ts` (7) |
| Account can withdraw; the words say what happens today, neutrally (owner decision C2 pending; TODO in `app/account/page.tsx`) | `consent.spec.ts` (first test); `wording_coverage.test.ts::the withdraw note stays neutral` |
| Live client: consent routes are in the service's OpenAPI | `web/tests/unit/contract.test.ts` (16 routes) |
| Examples are sealed: `lib/showcase.ts` reaches no feed, client or session (imports followed transitively); picks only, no people; unknown / crafted slugs 404 | `web/tests/unit/showcase.test.ts` (7); `web/tests/e2e/showcase_sealed.spec.ts` (2 x 2: no request to album routes, no buttons, only a link home) |
| Public routes with Clerk on: `/`, `/how`, `/privacy`, `/terms`, `/showcase/*` open; `/welcome`, albums, upload, account need a session | `web/tests/unit/proxy.test.ts` (13) |
| Every screen word from `web/wording/en.json` | `web/tests/unit/wording_coverage.test.ts` (every literal `t()` key exists; 11 new pages/components hold no text of their own) |
| Never worse than Google Photos | `taps.spec.ts` unchanged: phone T1 1/3, T2 4/4, T3 1/2, T4 2/3, T5 3/3, T8 2/3, T9 1/3, T10 4/7, T11 1/4; desktop T1 1/2, T2 4/4, T3 1/2, T4 2/2, T5 3/3, T8 2/2, T9 1/2, T10 4/5, T11 1/2, drop 1/1 |
| Whole suites | vitest 156 passed (16 files; +54); Playwright 105 passed + 1 skipped (drop is desktop-only) at 390 and 1400 px; `tsc`, ESLint (complexity 10) clean; photo guard ok |
| Gate v2 | `python -m scripts.review_gate --base origin/main`: 35 modules, 0 FAIL, 0 WARN, PASS |
| Review | REVIEW.md W2 section: 0 High in the code; follow-ups F14-F17 (TODO.md), F15 = SIGHTING-173 (high for launch, owner choice C1) |
| Tester app deployed and private | deployment `albumify-tester-7ftuoy2io` Ready; `predeploy.mjs`: Authentication `all`; data germany, slovakia, budapest; images 0 sent, 3,272 there; `verify`: 9 of 9 addresses 302 to the Vercel login; `/`, `/privacy`, `/terms`, `/how`, `/welcome`, `/showcase/budapest`, `/tester-img/...` on the production domain also 302. Behind the login (`vercel curl`): `/` h1 + 12 signed R2 links, `/privacy` and `/terms` with the banner, `/showcase/budapest` 40 signed R2 links, `/albums` 3 cards, `/welcome` 307 (the recorded account has agreed); the bypass secret it made was revoked, `check` says private again |

**Found while drafting (not fixed here; for the owner, choice C1):** face fingerprints and photo scores of public
uploads stay in the shared feature cache (`universal_cache` on Neon, keyed `staged:<sha16>/<file name>`) with no
expiry, and no delete path removes them (`deleter.py` purges uploads, `jobs/<id>/`, rows, reports and input claims
only); the worker's `albumify-jobs` folder on Modal may keep each album's results bundle too (to confirm). The
privacy draft says so plainly until fixed. Filed as **SIGHTING-173** in `docs/project/SIGHTINGS.md` (renumber at merge if another lane took 173); summary:
`SIGHTING: public uploads' face embeddings and scores persist in universal_cache after album / account delete — symptoms: rows keyed staged:<sha16>/<name>.jpg (file name included) have no expiry; AlbumDeleter.purge_expired / purge_album never touch universal_cache; albumify-jobs volume keeps results/ and faces/ per job (purge_inputs removes only input/). Suspicion: spec-117 R12 moved the cache to the one database without a retention rule for public uploads. Repro: run a public upload, delete the album for good, SELECT count(*) FROM universal_cache WHERE image_path LIKE 'staged:%'. Persona: privacy / backend. Blocks approving the privacy text without its "Not yet removed" line.`

Decisions taken here (minor, reversible): the consent screen needs both boxes (the service refuses an upload
without both); the tester build's recorded account counts as having agreed (its terms date = its consent date), so
the screen is reached by withdrawing on Account; Start over restores it; example pages show picks only, at Best 20;
"Open Albumify" is not prefetched (a visitor's landing page never renders Albums); the legal text lives in the
drafts and is copied into `en.json`, so R14 (one words file) and "the owner approves the exact text" both hold.

Not done (open): the waiting-list screen and `site_origins` (T1.4); the real example trips, their public storage
folder and the photo guard over `web/` (T2.2, owner's pick + consent); the owner's answers (T2.5).

**Intended CHANGES_LOG entry (for the integrator):**
`2027-01-02 [FEATURE] spec-122 W2: public pages (landing with 3 steps and example albums, How it works, Privacy, Beta terms), footer privacy link on every page, first-visit consent screen (/welcome: face grouping + beta terms, POST /v1/me/consent) gating Albums and Upload, withdraw face grouping on Account (DELETE /v1/me/consent), sealed example-album source (ShowcaseSource, picks only); legal drafts for the owner (specs/122-public-website/legal/: privacy, terms_beta, consent_faces, facts F1-F35, choices C1-C8, review.html) shown under a "Draft, not approved" banner, copied word for word into web/wording/en.json by web/scripts/legal_words.mjs. Files: web/app/{page,how,privacy,terms,welcome,showcase/[slug],albums/layout,account}/*, web/components/{SiteFooter,DraftBanner,LegalPage,Doc}.tsx, web/lib/{consent,consent_gate,docs,showcase}.ts, web/lib/{api,feed,recorded,types,copy}.ts, web/proxy.ts, web/scripts/legal_{words,review}.mjs, web/wording/en.json, web/tests/**, docs/architecture/{classes,data_flow}.html, specs/122-public-website/*. Reason: spec-122 R2, R3, R13, R14; owner decisions 32, 34, 38, 39.`

**ROADMAP text (for the integrator):** spec-122 row: `W2 built 2027-01-02 (public pages, consent screen, sealed examples; legal drafts await the owner: specs/122-public-website/legal/review.html, choices C1-C8). Found: face fingerprints kept in the feature cache after delete (C1).` Open-decisions list: `38a Legal text: approve the drafts and answer C1-C8 (review.html); decide by 19 Jan 2027.`


## 2027-01-02 — W0 merged (PR #10) and deployed

| Claim | Evidence |
|---|---|
| Merged to main | PR #10, merge commit 8eda533f; CI fast-tests + web-unit green |
| Postgres parity | `pytest -m needs_neon tests/storage/test_neon_parity.py -k test_public_api_suite_passes_on_postgres`: passed (17.5 min) |
| Deployed | `modal deploy -m sim_bench.serving.modal_app` and `::cpu_app` from main: albumify-curator, albumify-curator-cpu |
| Live | `GET /health` -> `{"status":"ok"}`; `/v1/me`, `/v1/albums`, `POST /v1/me/consent` without a token -> 401 |

Open: owner decision on what withdrawing face grouping does to existing albums (desk card, website-122 `withdraw-faces`).

## 2027-01-02 — W0: album-service support (the routes and fields the website needs)

Branch `lane/122-w0-service-support` (worktree `D:\albumify-lanes\w0`) on `origin/main` 53ecc938. Closes W3-W5
review F7: every route `web/lib/api.ts` calls is now in the service's OpenAPI, with no pending list left.

```
 site (web/lib/api.ts)                    album service (sim_bench/public_api)
 me()            GET /v1/me  ----------->  + limits (limits.upload_limits: one place, = web/contract/limits.json)
 (no call yet)   POST/DELETE /v1/me/consent  face grouping + terms_accepted_at | withdraw -> uploads wait (403)
 resign(id, [i]) POST /v1/uploads/{id}/resign   UploadLinks: new signed PUTs by index (409 done, 410 too old)
 completeUpload  POST .../complete {name?}      the trip name typed while sending replaces the first
 saveLink        GET .../photos/{pid}/save      2048 px copy (no GPS), Content-Disposition: attachment
 deleteForGood   POST /v1/albums/{id}/purge     AlbumDeleter.purge_album; bare uploads row kept for the quota
 any error  <--- {"detail": ..., "code": <errors.CODES>}  -> forError(code) -> web/wording/en.json errors.<code>
 usage           QuotaGuard: failed albums no longer count (T0.4)
```

| Claim | Evidence |
|---|---|
| Every error answer carries a machine code from one closed list; 403 is two codes (`waiting_list`, `consent_required`); FastAPI's own 404 / 405 / 422 too | `tests/public_api/test_error_codes.py` (10); `web/contract/errors.json` (40 codes, generated) |
| Every code has the site's words, never the service's message (R14) | `web/tests/unit/copy.test.ts` (+2: reads `contract/errors.json`) |
| `GET /v1/me` returns the upload limits, the same as `web/contract/limits.json` | `test_consent.py::ut_LimitsOnMe` (2) |
| Re-sign by index: only the asked files, first size and type; 404 other user, 409 complete, 410 past `retention_days` or swept, 422 index, 403 consent withdrawn, 409 deleted account; no file name in logs | `tests/public_api/test_upload_resume.py::ut_Resign` (8 + 4 parametrised) and `ut_ResumeRoutes` (2) |
| Trip name at complete replaces the first; "" = by dates; too long 422 before anything changes; ignored after success | `test_upload_resume.py::ut_CompleteName` (5) |
| Consent records face grouping + beta terms once; withdraw keeps the terms, stops uploads / completes / re-signs until agreed again; older DBs get both new columns | `tests/public_api/test_consent.py` (10) |
| A failed album does not count toward the month; deleted and being made still do; spend counts every run | `tests/public_api/test_quota.py` (12) |
| Delete for good now: gone from every read and the deleted list; a bare `uploads` row keeps the quota until a later month's sweep; busy while it or a re-run reading its originals is made; another user's 404; part-way failure leaves it deleted to ask again | `tests/public_api/test_purge.py` (16) |
| Save photo: view copy (else display) as an attachment with a safe ASCII name; 404 / 409 like the reads; `links_expire_at` on people | `tests/public_api/test_save_link.py` (13) |
| Report contact kept cleaned, never logged, bounded | `test_reports.py::ut_ReportContact` (5) |
| Client matches the service: 14 routes, bodies, 11 answer schemas; no pending W0 list | `web/tests/unit/contract.test.ts`; `tests/public_api/test_web_contract.py` (3, freshness) |
| Suites | pytest `tests/public_api` 486 passed (one full run: 484 passed, 2 failed in `test_auth.py`'s route guard, which had to list the four new routes and the consent check now met first at complete; fixed, `test_auth.py` re-run 33 passed); `tests/serving` + `tests/control` 327 passed; `tests/architecture` + `tests/storage/test_object_store.py` 178 passed; vitest 102 passed (11 files), `tsc` and ESLint clean |
| Gate v2 | `python -m scripts.review_gate --base origin/main`: 21 modules, 0 FAIL, 9 WARN (8 existing parameter / except warnings; 1 new: `ReportService.report` 5 parameters), PASS |

Not run: the Postgres parity run (`-m needs_neon`) needs the Neon URL from the owner's `.env`; the new queries are
plain SQLAlchemy (outer join, `NOT EXISTS`, JSON update) that the existing Postgres code already uses. Real R2
download (Content-Disposition honoured by R2) waits for the deploy.

Decisions taken here (minor, reversible): an upload needs both face consent and the beta terms (an account from
before the terms is asked again); withdrawing face grouping changes no album already made; re-sign is refused once
an upload is older than `retention_days` (the sweep removes its files then); "delete for good now" keeps a bare
`uploads` row (no file names, no name) while it counts this month, so delete-and-retry never beats the quota.

CHANGES_LOG text (for the integrator):
`2027-01-02 [FEATURE] spec-122 W0 album-service support — sim_bench/public_api/{errors,upload_links}.py (new), app.py, schemas.py, uploads.py, accounts.py, limits.py, deleter.py, album_repo.py, album_views.py, people_edits.py, reports.py, names.py; sim_bench/control/models.py; sim_bench/storage/object_store.py; scripts/export_web_contract.py; web/contract/*.json; web/lib/{api,errors,types}.ts; web/wording/en.json; web/tests/unit/{contract,copy}.test.ts; tests/public_api/test_{error_codes,upload_resume,consent,quota,purge,save_link}.py (new), test_reports.py; docs/architecture/{classes,data_flow,db_schemas}.html. Change: machine error codes on every answer, limits on /v1/me, re-sign upload links, trip name at complete, beta terms + withdraw face grouping, save-photo download link, delete for good now, failed albums free in the quota, report contact. Reason: the website's live client (R3 R4 R8 R11 R14; W3-W5 review F7).`

## 2027-01-02 — Upload, progress, albums with Deleted, the delete story, account basics (W3-W5 slice)

Branch `lane/122-web-screens` (worktree `D:\albumify-lanes\web2`), 3 commits on `origin/main` 824a047f. Built:
R4 upload, R5 progress, R6 albums list, R11 delete / restore / delete for good, R12 account basics, and Google
Photos tap tests T9-T11. The tester build can't reach the album service, so the recorded feed plays an upload end
to end: photos stay on the device, the album walks Waiting -> Preparing photos -> Choosing -> Saving -> Ready over
45 s, then shows the smallest recorded trip (the screen says so). The live code path exists and is tested against
the service's OpenAPI.

```
 /albums --New album (picker) or drop--> /upload: checkFiles -> createUpload -> Uploader (4 at a time, retry,
   re-sign) -> completeUpload --> /albums/<id>: ProgressPoller (5 s / 30 s, hidden = paused, one tab asks)
   --Ready--> the album itself    album menu -> DeleteDialog -> Deleted shelf (Restore, Undo, for good + typed name)
```

| Claim | Evidence |
|---|---|
| Limits first, a reason per refused file, blockers send nothing | `web/tests/unit/uploader.test.ts` (11), `upload.spec.ts` (refused reasons, monthly limit blocks with the reset day) |
| Several at a time, retry, new links on expiry (403 or the phone slept past the links' time) | `uploader.test.ts` (parallel 3 of 10, 4 tries then given up, re-sign on 403, renew before sending) |
| Resume after a reload by name + size + date, only the missing ones | `upload_run.test.ts`; e2e `upload.spec.ts::after a reload...` (12 files on disk, reload mid-send, pick 6 again, then all: "12 photos received") |
| Cost line before anything counts; Cancel counts nothing | `numbers.test.ts::cost line`; `upload.spec.ts` (cost text exact; cancel: usage stays 0 of 3) |
| Progress: plain words, schedule, paused when hidden, stuck after 2 h, one tab asks | `web/tests/unit/poller.test.ts` (9, fake clock); `progress.spec.ts` (words in order, never backwards, counts "You chose 7: 1 couldn't be used, 6 were sent", safe to close, the same album opens at Ready with the name typed while sending) |
| Albums list: state cards, Deleted with "Deleted, restorable until <date>" | `albums.spec.ts` (2), `actions.spec.ts` (5: dialog fits 390 px, Esc, Undo, typed name case ignored, "You can delete it once it's ready") |
| The delete rules match the service (busy 409, 30 days, too late 410, still counts) | `web/tests/unit/recorded_actions.test.ts` (11) |
| Account: the same numbers as Albums, developer switch kept, sign out placeholder | `account.spec.ts` (3); `numbers.test.ts` |
| Live client matches the service | `web/contract/openapi.json` from `scripts/export_web_contract.py`; `tests/public_api/test_web_contract.py` (3, freshness); `web/tests/unit/contract.test.ts` (10: every route + method, body fields, response fields of 7 schemas); pending W0 routes named: `POST /v1/uploads/{id}/resign`, `POST /v1/albums/{id}/purge`, `limits` on `GET /v1/me`, `name` on complete |
| Never worse than Google Photos | `taps.spec.ts`: T9 1/3 phone, 1/2 desktop; T10 4/7, 4/5; T11 1/4 (+picker), 1/2 (+picker); T11 drag-drop 1/1; T1-T5, T8 unchanged |
| Whole suite | vitest 97 passed (11 files); Playwright 75 passed + 1 skipped (drop is desktop-only), run twice at 390 and 1400 px; without the recording: 76 skipped; `tsc`, ESLint (complexity 10) clean; pytest `tests/architecture` + web contract + wording: 177 passed |
| Gate v2 | `python -m scripts.review_gate --base origin/main`: 61 modules, 0 FAIL, 0 WARN, PASS. `--base main` (local ref is behind origin/main, so it also counts W1): 191 modules, 0 FAIL, PASS |
| Tester app deployed and private | deployment `albumify-tester-iqhpwjbip` Ready; `predeploy.mjs` check: Authentication `all`; data germany, slovakia, budapest; images 0 sent, 3,272 already there; `verify`: 8 of 8 addresses answer 302 to the Vercel login; `/upload`, `/account`, a state route and POST `/tester/reset` also 302. Behind the login (`vercel curl`): Albums lists the 3 trips with signed R2 covers, `/upload` and `/account` render; the bypass secret `vercel curl` made was revoked, `check` says private again |

Bugs found and fixed while building (no sighting: caught before any commit reached users):
- Next bundles pages, route handlers and server actions in separate module layers, so a module-level singleton
  existed once per layer: the state route saw a different `RecordedFeed` (no album names) and `instanceof` failed.
  Fix: one feed per process on `globalThis`, duck-typed reset. LEARNINGS text below.
- A value exported from a `"use client"` file (`DEV_COOKIE`) is a client reference on the server: the account page
  never read the cookie. Moved to `web/lib/dev_view.ts`.
- The Ticket assumed a fresh check after a reload and crashed the resumed upload; it now reads the saved upload.
- T1 assumed Budapest was the first album (true when only Budapest was recorded); it now reads the first card.

Decisions taken here (minor, reversible):
- Sending starts once the files pass the checks (mock v7 gap G8). Nothing counts until the last photo is sent
  (uncompleted uploads cost nothing in spec-120), and the cost line and Cancel are on screen the whole time. This is
  what keeps T11 at Google's count; a confirm button would make desktop 3 + picker against Google's 2 + picker.
- The soft delete is a one-step confirm with Undo; typing the album's name guards only "delete for good" (gap G3:
  "keep typing the name only for Delete for good now"). T10 stays at 4 taps.
- A trip name changed while the photos go is sent with `complete` (W0 must accept it; today the route ignores it).
- Tester "Start over" in the ribbon: each tester upload uses one of the month's 3 albums and deletes don't give it
  back (by rule), so the owner could block himself after 3 tries.

Not done in this slice (open): T1.3 stub service; T5.2 re-run and delete my account; T5.3 developer tab;
W0 routes (re-sign, purge, limits on `/v1/me`, name at complete); the real-phone check (1,000 photos, locked midway).
impeccable's critique still needs `PRODUCT.md` from `/impeccable teach` with the owner (F6); its shared laws were
applied by hand (one side-stripe border removed, no em dashes).

**Intended CHANGES_LOG entry (for the integrator):**
`2027-01-02 [FEATURE] spec-122 W3-W5 slice: upload screen (limits first, refusal reasons, cost line, parallel send with retry and re-sign, resume after reload, wake lock; tester build plays the send), progress view (plain-word itinerary, 5 s / 30 s poller paused when hidden, one tab asks, stuck after 2 h, opens the album at Ready), albums list with Deleted shelf, one delete story (confirm + Undo, restore, delete for good with typed name), account basics (usage, developer switch, sign out placeholder); AlbumFeed split into AlbumFeed / AlbumShelf / UploadDesk; recorded feed UploadSimulator + DeletionLedger + tester Start over; OpenAPI + limits copy (scripts/export_web_contract.py, web/contract/) with contract tests; taps T9-T11 within Google Photos. Files: web/**, scripts/export_web_contract.py, tests/public_api/test_web_contract.py, docs/architecture/classes.html, specs/122-public-website/*. Reason: spec-122 R4-R6, R11, R12; decision 34.`

**LEARNINGS text (for the integrator):**
`2027-01-02 Next.js keeps a separate copy of each module per layer (pages, route handlers, server actions): a module-level singleton is not one per process, and instanceof across layers fails. Keep process-wide state on globalThis and check by shape. Related: a constant exported from a "use client" file reaches server code as a client reference, not the value; keep shared constants in plain modules.`

## 2027-01-01 — W1 amended and built: recorded feed + private tester app v0

Owner decisions 30 (the mock is the real site on recorded albums), 34 (Google Photos is the floor) and 39 (private
tester deploys) amended W1: spec.md R1/R15 and the plan, class diagram and file tables; tasks T1.7-T1.11 added and
done. Branch `lane/122-web-skeleton`.

**Tester app (private):** https://albumify-tester.vercel.app (Vercel project `albumify-tester`, team travel-lm).
Sign in with the owner's Vercel account. Every address needs the Vercel login; it is never public.

| Claim | Evidence |
|---|---|
| Recorded feed implements the same interface as the live client | `web/lib/feed.ts` `AlbumFeed`; `web/tests/unit/recorded_feed.test.ts` (12) + `web/tests/unit/api.test.ts` (11): 35 unit tests green with `moments`, `copy` |
| Trip list from `api/albums.json`, missing trips skipped | `recorded_feed.test.ts::lists only the trips whose folder is there`; deploy ships only trips with `checks.json` ok (Budapest today; Slovakia/Germany appear on the next deploy after their export lands) |
| v0 screens on real data, 390 and 1400 px, light and dark, 44 px, no sideways scroll | `web/tests/e2e/screens.spec.ts`: 10 tests x phone/desktop on the recorded Budapest album (122 photos, 46 picks, 6 people), all green |
| Never worse than Google Photos (taps) | `web/tests/e2e/taps.spec.ts`: phone T1 1/3, T2 4/4, T3 1/2, T4 2/3, T5 3/3, T8 2/3; desktop T1 1/2, T2 4/4, T3 1/2, T4 2/2, T5 3/3, T8 2/2 (Albumify/Google) |
| Mock v7 gaps fixed in what was built | Save photo + Shift+D (G1, T8), Save Best N (G2), swipe left/right and down to close on real touch events (G4, T2), sticky header + bottom bar / rail (G5), face strip (G7), 44 px (G9), no developer words (G10, `copy.test.ts`), 3 photos a row on a phone (G11), reasons always visible (G12), Best 5/10/20/30/50/All (G16), `i` key (G18) |
| e2e skips cleanly without the recording (CI) | `ALBUMIFY_RECORDED_DIR=D:/no-such-dir npx playwright test`: 32 skipped, no server started |
| Photos never in git | images go to R2 `tester/recorded/` (250 files, private; unsigned GET = 400), JSON bodies to git-ignored `web/.tester-data/` at deploy time; `scripts/check_no_photos.py` ok |
| Private on every address | `web/scripts/predeploy.mjs check`: Vercel Authentication `all`, 0 bypass secrets; `verify` after the last deploy: 5 of 5 addresses (production domain, team alias, 3 deployment URLs) answer 302 to `vercel.com/sso-api`; `/`, an album, an image path, `/favicon.ico` on the production domain also 302 |
| Probe first | a data-free build was deployed first: deployment URLs were behind the login but the production domain answered 500 to anyone under the default `all_except_custom_domains`; protection was set to `all` before any data shipped (LEARNINGS 2027-01-01) |
| Tester app works behind the login | via `vercel curl` (its bypass secret revoked after): albums page lists Budapest with R2-signed covers, album page 30 tiles, a signed image answers 200 image/jpeg, Save redirects to a signed `attachment` link |
| Gate | `python -m scripts.review_gate --base spec/120-public-api-accounts`: 45 modules, 0 FAIL, PASS; ESLint complexity <= 10 clean; `tsc` clean; CI `web-unit` job (clean-checkout run: 35 passed) |
| Review | `REVIEW.md` W1 section: 0 High, follow-ups F1-F6 (TODO.md) |

Choices: **images in private R2, not in the deployment.** Budapest alone is 70 MB of images; three trips would be
~0.9 GB, past the free plan's upload size, and R2 signed links are what the live API returns anyway, so the tester
exercises the real link path. Clerk code stays (`web/proxy.ts`, `web/components/SignIn.tsx`); without
`NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` the build skips sign-in (Vercel's login guards it).

Open in W1: Clerk with real keys, `check_web_secrets.py`, stub + OpenAPI contract test, consent screens,
`invite.py`, site origins / CORS. A person's page can't list their photos yet (no API route; F1).

**Intended CHANGES_LOG entry (for the integrator):**
`2027-01-01 [FEATURE] spec-122 W1 (amended by decisions 30/34/39): web/ Next.js 16 app with AlbumFeed (live ApiClient + RecordedFeed over D:lbumify-recorded), LinkSigner (local route / private R2 signed links), security headers, optional Clerk; v0 screens (albums, album with Best 5-50/All and moments, photo view with swipe/keys/Save, people + rename, left out); vitest (35) + Playwright (32, tap counts vs Google Photos T1-T5, T8); web-unit CI job; ESLint complexity 10; web/scripts/predeploy.mjs (privacy check, R2 upload, Vercel env, verify); private tester app https://albumify-tester.vercel.app. Files: web/**, .github/workflows/tests.yml, .gitignore (+ !web/lib/), docs/architecture/classes.html, docs/project/LEARNINGS.md, TODO.md, specs/122-public-website/*. Reason: owner decisions 30, 34, 39.`

## 2026-12-28 — Owner approved the plan

Owner: "I approved the plan." Build starts after spec-120 closes (W0 lives in spec-120). Still open on the guide page:
domain, example trips, consent in examples, privacy text (needed by W2). Google sign-in settings (spec-124) join W1.

## 2026-12-27 — Review round 3 (final check) and revision

Report: `review_round3/check.md` (1 High, 5 Medium; day sums verified 23 / 31 / 40, 31 days from 5 Jan = 16 Feb).

| Finding | Fix |
|---|---|
| ROADMAP still said launch late Feb, no rows for 122/123 | ROADMAP Specs rows for 122 and 123 (to be written); Stage D moved to mid-March with a dated line |
| Hardening length unstated; risks line said 27-32 | ~3 weeks of hardening named; risks 23 / 31 / 40 + 4-6 |
| Can't tell who caused a failure | any failure after upload counts as ours; `QuotaGuard` joins the job (T0.4 + test) |
| Report, delete-account depend on unlisted spec-120 work | T7.2 report route, `ContentReport` contact column, T6.9 `DELETE /v1/me` listed |
| "Running album finishes, then hidden" unplanned | T0.5 amends T6.9; R11 says what deleting a running album shows |
| tasks.md out of step | T0.3 CORS wording; T1.3 stub contract test |

Guide page for the owner: `reports/2026-12-27_website_plan_guide/guide.html`.

## 2026-12-27 — Review round 2 (3 reviewers) and revision

Reports: `review_round2/engineer.md` (3 High), `review_round2/coverage.md` (2 High), `review_round2/owner.md` (3 High).

| Finding | Fix |
|---|---|
| Resume after a reload can't reuse picked files; iOS pauses a locked phone | R4: carries on by itself after sleep; after a reload asks for the same photos and sends only the missing ones; real check = locked and unlocked |
| Share links had no days | spec-123 (4-6 days) named in the objective, Definition of done and timeline |
| W0 changes missing from Modified files | + `accounts.py`/`models.py` (`terms_accepted_at`), `limits.py` (`QuotaGuard`), `storage/object_store.py` (download link); T0.5 adds rows to spec-120 tasks |
| Save Best N had no requirement | R8 |
| API client missing routes | `ApiClient` + createUpload, resign, completeUpload, saveLink, report, deleteForGood, deleteAccount |
| CORS claim wrong; re-run already built | corrected |
| `?deleted=1` vs "every read skips deleted"; account delete vs running album | the one read that lists deleted albums (amends spec-120 T6.8); a running album finishes, then is hidden |
| "Warn before the phone locks" impossible | removed; asks to keep the screen on |
| Estimate mismatch | 23 / 31 / 40 days from tasks.md, plus 4-6 for share links |
| Open questions without pick, cost, date | Open-decisions table with options, our pick, cost, decide-by date; timeline to launch (likely mid-March 2027) |
| Smaller items | G2 people on each photo; report contact + next step; one time estimate; examples hide people in unpicked photos; copy test checks plurals and developer terms; invite script; Vercel free plan |

Lint: 0 errors, 7 warnings (requirements served by new files; page 9,759 px: the owner reads the guide page, not this).

## 2026-12-27 — Review round 1 (3 reviewers) and revision

Reports: `review_round1/engineer.md` (7 High), `review_round1/coverage.md` (5 High), `review_round1/owner.md` (3 High).

| Finding | Fix |
|---|---|
| State names wrong (API sends queued/staging/running/loading/done/failed) | R5 maps each state to site words; `StateWords` |
| A phone upload can't recover after sleep or expired links | R4 resume via `POST /v1/uploads/{id}/resign` (W0), `UploadSession`, screen kept awake |
| 403 means two things; errors are free text | machine `code` on every error (W0); `ApiError` |
| Re-run route has no service behind it yet | listed as needed (spec-120 W6b, being built) |
| Uploads fail from preview addresses (storage takes no patterns) | fixed staging address; `scripts/r2_cors.py` in modified files |
| Invite list claimed to be in Clerk | the album service's own list, added by script |
| Photo links leak via Referer; image service cost; Save can't download cross-site | no-referrer, image service off, a download link (W0) |
| Save and share must ship at launch (roadmap 18) | Definition of done needs the share plan built too |
| Progress opened the wrong album; counts drifted | R5: opens this upload's album, counts add up |
| No album mode | R7 album mode |
| Delete story incomplete | R11: counts this month, delete for good now, name typed (case ignored), account delete stops a running album |
| Missing service gaps (spec-118 reasons, face pictures G4, blurry left out G5) | "Also needed from spec-120" |
| Owner questions had no options; owner decisions buried | Owner decisions table: 5 approved with dates, 4 open with options and when needed |
| Jargon | "Words used here" line |
| Estimate ~21 days too low | 27-32 days; W0 added |

Lint: 0 errors, 7 warnings (requirements served by new files; page 8,762 px).

## 2026-12-27 — Drafted

Owner: "start the website plan". Written from mock v7 (`docs/project/website_mock.html`), the 2026-12-05 UI review, the
round-1 launch review (23 themes; test users Avi, Dana, Miriam), the productization plan's "Public website" step,
spec-106 (front end, AC1-AC10) and spec-120 (routes, auth, CORS, upload flow, error codes). No web code exists yet.

| Claim | Evidence |
|---|---|
| Format passes | `scripts/prd_lint.py specs/122-public-website/spec.md`: 0 errors; 12 warnings (requirements served by new `web/` files, which have no Req column) |
| The lint accepts TypeScript test files | `scripts/prd_lint.py` evidence pattern + `.ts`/`.tsx`; `tests/test_prd_lint.py::ut_PrdLint::test_a_typescript_test_file_counts_as_evidence` |

Next: 3 PRD reviewers, mock v8 tried by 3 test users until no complaints, then the owner's guide page with the 3 open questions.
