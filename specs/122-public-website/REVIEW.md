# spec-122 — Code review

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · [updates](updates.html) · checklist: `docs/guides/CODE_REVIEW_CHECKLIST.md`

## W1 (amended 2027-01-01): skeleton, recorded feed, tester app v0

Reviewed 2027-01-01 on `lane/122-web-skeleton` against `spec/120-public-api-accounts`. Scope: `web/` (new),
`.github/workflows/tests.yml` (web-unit job), `.gitignore`, `docs/architecture/classes.html`, spec-122 docs.
W1 rows not in this slice stay open: T1.2 Clerk wiring with real keys, `scripts/check_web_secrets.py`, T1.3 stub +
OpenAPI contract test, T1.4 consent screens, T1.5a `scripts/invite.py`, `configs/public.yaml` origins, `r2_cors.py`.

### Part 1: how it works

```
 page (server component)            client component              storage
 app/albums/**  --serverFeed()-->  AlbumFeed  <|-- ApiClient  (live public API, Clerk token, 401 retry)
        |                                     <|-- RecordedFeed (D:\albumify-recorded JSON, renames in memory)
        |                                              |
        |                                          LinkSigner <|-- LocalSigner -> /tester-img/ route (dev, e2e)
        |                                                      <|-- R2Signer    -> signed R2 link, 1 h (tester app)
        v
 AlbumFrame (sticky header, Best switch, rail / bottom bar)
   FaceStrip, MomentGrid(groupMoments) --> PhotoView(useSwipe, keys, Save -> /albums/[id]/save/[photo] -> saveLink)
 people/, people/[pid] (NameEditor -> server action renamePerson), left-out/
 words: lib/copy.ts t()/forError() over wording/en.json; client words pre-filled by lib/view_words.ts
```

Dependency direction: `app/` -> `components/` -> `lib/`; `lib/` imports no React and no `app/`; only
`lib/server_feed.ts` knows both feeds; pages never import `ApiClient` or `RecordedFeed` directly (checked by grep).

### Part 2: findings per checklist section

**§1 Structure: pass.** 45 modules, largest `PhotoView.tsx` 140 source lines; one responsibility per file; no function
over 4 parameters (`max-params` warn: 0); no dead code (the duplicate `fill` helper found in review moved to
`lib/fill.ts`).

**§2 Code quality: pass.** ESLint `complexity <= 10` and `max-depth 3` clean (one 11 fixed during build by splitting
`Caption` out of `PhotoView`). try/catch: 3 blocks, each at an I/O boundary (`orNotFound` rethrows all but 404;
save route and rename action log with ids and answer a status / site words). No silent defaults: the feed switch
is explicit (`ALBUMIFY_FEED=recorded`, anything else = live, which fails loudly without `ALBUMIFY_API_URL`);
`signerFromEnv` names every missing R2 variable.

**§3 Naming and package structure: pass.** `lib/` (logic, framework-free except `server_feed`, `load`),
`components/`, `app/` per Next convention. TS modules export named symbols (the project's `__all__` rule is Python).

**§4 Layering and coupling: pass.** One writer for renames (the feed); the live client and the recorded feed are
swappable behind `AlbumFeed` by construction. Moment grouping exists once (`lib/moments.ts`).

**§5 Testability: pass.**

| Kind | Count | Where |
|---|---|---|
| Static | tsc, ESLint (complexity 10), review gate v2, photo guard | CI `web-unit` + local |
| Unit (vitest) | 35 in 4 files | `web/tests/unit/{api,recorded_feed,moments,copy}.test.ts` |
| E2E on real data (Playwright) | 16 tests x 2 projects (phone 390 touch, desktop 1400) = 32 | `web/tests/e2e/{screens,taps}.spec.ts` on the recorded Budapest album |

- Mocks: `api.test.ts` stubs `fetch` and the token source (no live service in CI; the live route set lands with
  W0). `recorded_feed.test.ts` uses a made-up JSON fixture (no photos in git). E2E uses no mocks.
- Failure walk-through: swipe doing nothing (mock gap G4) -> `taps.spec.ts::T2` phone (real touch events);
  no Save (G1) -> `T8` (checks a JPEG download > 50 KB); frame scrolling away (G5) -> `screens::album frame stays`;
  1-photo rows (G11) -> visual + `T1`; hover-only reasons (G12) -> `screens::reason under every photo`;
  controls under 44 px (G9) -> `screens::44 px targets` on 6 pages x 2 themes x 2 sizes; developer words (G10) ->
  `copy.test.ts`; faces that don't load (G4 of spec-120) -> `screens::people`; Vercel image service -> `screens::photo view`.
- E2E skips as a whole file when `D:\albumify-recorded` is absent (verified: 32 skipped).

**§6 Boundary contracts: pass-with-follow-up.** The feed interface is typed from `sim_bench/public_api/schemas.py`
by hand; T1.3's OpenAPI-generated types and contract test remain open (F5). Route inputs are checked:
`/tester-img/` allows only `<trip>/img/{display,view,faces}/<name>.jpg` (e2e tries `..`); rename names are cleaned
and bounded (60) in the feed and by the live service.

**§7 Documentation: pass.** spec.md amended (PRD lint 0 errors), tasks.md T1.7-T1.11, updates.md entry,
`docs/architecture/classes.html` row "Website (spec-122 W1)", LEARNINGS entry (Vercel protection, bypass secret,
`lib/` ignore). No DB column, pipeline step or data-flow change. CHANGES_LOG text is at the end of the updates entry
(the lane does not edit CHANGES_LOG.md or ROADMAP.md).

**§8 Risk register: pass-with-follow-up.**
- Privacy (decision 39): project protection is Vercel Authentication **all**; the probe deploy proved the default
  (`all_except_custom_domains`) leaves `albumify-tester.vercel.app` open, so `predeploy.mjs check` refuses anything
  but `all` and any bypass secret; `verify` curls every address after each deploy (4 of 4 behind login).
  R2 objects are private (unsigned GET = 400), links expire after 1 hour.
- Renames in the recorded feed live in one server instance's memory; a Vercel cold start forgets them (F3).
- Hot path: recorded bodies are read once per instance and cached; every photo link is signed per request
  (HMAC, microseconds).

**§9 Gate v2 scorecard.** `python -m scripts.review_gate --base spec/120-public-api-accounts`: **45 modules, 0 FAIL,
0 WARN, verdict PASS** (TypeScript: nesting max 2, no empty catch; tests counted in the module list, rows omitted here).

| Module | SLOC | Max nest | Try | Verdict |
|---|---|---|---|---|
| `web/lib/recorded.ts` | 110 | 1 | 0 | pass |
| `web/lib/moments.ts` | 78 | 2 | 0 | pass |
| `web/lib/api.ts` | 72 | 1 | 0 | pass |
| `web/lib/signer.ts` | 57 | 0 | 0 | pass |
| `web/lib/types.ts` | 68 | 0 | 0 | pass |
| `web/lib/{copy,errors,feed,headers,load,server_feed,view_words,fill}.ts` | 11-37 | <= 1 | load 1 | pass |
| `web/components/PhotoView.tsx` | 140 | 1 | 0 | pass |
| `web/components/MomentGrid.tsx` | 99 | 1 | 0 | pass |
| `web/components/AlbumFrame.tsx` | 74 | 0 | 0 | pass |
| `web/components/{NameEditor,useSwipe,SaveAll,FaceStrip,Icon,SignIn,TesterRibbon}.tsx` | 7-61 | <= 1 | 0 | pass |
| `web/app/**` (9 pages, 2 routes, 1 action, layout, error, not-found) | 4-57 | <= 1 | 2 | pass |
| `web/{proxy,next.config,playwright.config,vitest.config}.ts` | 6-27 | 0 | 0 | pass |

SOLID (1-5; none below 3, so no tickets are required by the rule):

| Module | S | O | L | I | D | Evidence |
|---|---|---|---|---|---|---|
| `lib/feed.ts` | 5 | 5 | 5 | 4 | 5 | one interface; new sources add a class, pages unchanged; 7 methods, all used by screens |
| `lib/api.ts` | 5 | 4 | 5 | 4 | 5 | HTTP only; a new route is one method; substitutes for `AlbumFeed`; fetch + token injected |
| `lib/recorded.ts` | 4 | 4 | 5 | 4 | 5 | reads recorded bodies (+ in-memory renames); `LinkSigner` injected; passes the same feed tests' shape |
| `lib/signer.ts` | 5 | 5 | 5 | 5 | 4 | one `sign`; local and R2 interchangeable; `signerFromEnv` reads env directly |
| `lib/server_feed.ts` | 5 | 4 | 5 | 5 | 4 | the one composition root; a third feed = one branch |
| `lib/moments.ts` | 5 | 4 | 5 | 5 | 5 | pure grouping + labels from the digits; no I/O |
| `lib/copy.ts` | 5 | 4 | 5 | 5 | 4 | words only; imports the JSON directly (one language by decision) |
| `lib/{types,errors,headers,load,fill,view_words}.ts` | 5 | 4 | 5 | 5 | 5 | data types / one helper each |
| `components/AlbumFrame.tsx` | 5 | 4 | 5 | 4 | 5 | frame only; sections from a table; content via children |
| `components/MomentGrid.tsx` | 4 | 4 | 5 | 4 | 5 | grid + the photo-layer hook (history, focus); view itself delegated |
| `components/PhotoView.tsx` | 4 | 4 | 5 | 4 | 5 | view + keys + preload as separate hooks; swipe in `useSwipe`; words passed in |
| `components/useSwipe.ts` | 5 | 5 | 5 | 5 | 5 | pure `gestureOf` + a pointer hook taking callbacks |
| `components/{NameEditor,SaveAll,FaceStrip,Icon,SignIn,TesterRibbon}.tsx` | 5 | 4 | 5 | 5 | 4 | one job each; `NameEditor` takes the action as a prop |
| `app/**` pages and routes | 5 | 4 | 5 | 5 | 5 | read through `serverFeed()` only, render components |

Judgement rules: no domain logic in generic blocks (`signer`, `headers`, `fill` know nothing of albums); telemetry:
the save route and rename action log start / failure with album and photo / person ids; page renders rely on
Next's request log (no custom boundary in the Python sense).

### Part 3: verdict and follow-ups

**Verdict: accept W1 slice, 0 High.** Handoff not blocked. The spec stays **In Progress** (W0, W2-W6 and the open
W1 rows above are not built).

| # | Sev | Follow-up | Where |
|---|---|---|---|
| F1 | Medium | A person's page can't list their photos: the public API has no per-person photo route (spec-120 gap G2) | TODO.md |
| F2 | Low | Photo view: focus trap in the dialog and a custom pinch-zoom (browser pinch only) | W6 T6.1 |
| F3 | Low | Recorded-feed renames are per server instance (a cold start on Vercel forgets them) | accepted for tester v0 |
| F4 | Low | Save Best N is sequential downloads; the phone share-sheet variant and the desktop ZIP | W4 T4.3 |
| F5 | Medium | OpenAPI-typed client + stub + contract test; `ApiClient.saveLink` waits for the W0 download route | T1.3, T0.3 |
| F6 | Low | impeccable critique needs `PRODUCT.md` (its setup gate); run `/impeccable teach` with the owner | TODO.md |

## W3-W5 slice (2027-01-02): upload, progress, albums with Deleted, delete story, account basics

Reviewed 2027-01-02 on `lane/122-web-screens` against `origin/main` 824a047f (3 commits, 74 files).
Scope: `web/lib/{uploader,upload_run,transport,poller,states,simulator,shelf,numbers,limits,dev_view}.ts` (new),
`web/lib/{api,errors,feed,recorded,server_feed,copy,types}.ts` (changed), new screens and routes under
`web/app/{upload,account,tester/reset,albums/actions.ts,albums/[id]/state}` and `web/components/**`,
`scripts/export_web_contract.py` + `web/contract/*.json` (generated), tests, `docs/architecture/classes.html`.

### Part 1: how it works

```
 browser (client)                                      server (Next)                    album service / storage
 NewAlbum --files--> handoff --> UploadFlow
   useUploadRun -> UploadRun(checkFiles, UploadSession[localStorage], Uploader)
        start/resign/finish ---- server actions (app/upload/actions.ts) --> Feed.createUpload / resign / completeUpload
        Transport.put(file) ------------------------------------------------------------> R2 signed PUT (live)
                          (SimulatedTransport in the tester build: nothing leaves the device)
 AlbumProgress -> ProgressPoller(+browserTabShare) --GET /albums/[id]/state--> Feed.album(id)
 AlbumMenu / DeletedShelf / Snackbar -> DeleteDialog -- server actions (app/albums/actions.ts) --> AlbumShelf
 Feed = AlbumFeed & AlbumShelf & UploadDesk  <|-- ApiClient (live, OpenAPI-checked)
                                              <|-- RecordedFeed (+ UploadSimulator, DeletionLedger; reset)
 one Feed per process on globalThis (Next module layers); words: lib/copy.ts; numbers: lib/numbers.ts
```

Dependency direction unchanged: `app/` -> `components/` -> `lib/`; the new `lib/` modules import no React (the
upload and progress logic is framework-free and unit-tested); only `server_feed.ts` knows both feeds; the reset
route reaches the recorded feed by shape, never by importing `RecordedFeed`.

### Part 2: findings per checklist section

**§1 Structure: pass.** Largest new module `web/lib/uploader.ts` 256 SLOC (check, session, sender: three parts of
one job, under the 300 limit); every other new module <= 161. No function over 4 parameters (ESLint `max-params`
warnings: 0). No dead code: a first `Estimate` stub and a duplicated `Sending` body were rewritten before commit.

**§2 Code quality: pass.** ESLint complexity <= 10 and depth <= 3 clean (two functions split during the build:
`Ticket.Sending`, `SendBar`). try/catch: 5 new, each at an I/O boundary (server actions, state route), each logs with
the ids and answers site words or a status; none swallowed. No silent defaults: the live `limits()` refuses with
`limits_unavailable` instead of guessing numbers, and the upload page says so in words.

**§3 Naming and package structure: pass.** Logic in `lib/`, screens in `components/` (upload pieces under
`components/upload/`), routes in `app/`. Names follow the spec's class diagram where it names them (`Uploader`,
`UploadSession`, `ProgressPoller`); `StateWords` became `states.ts` helpers because the words live in `en.json`.

**§4 Layering and coupling: pass.** The feed interface is split by job (`AlbumFeed`, `AlbumShelf`, `UploadDesk`) so a
page depends on what it uses. One writer per fact: usage numbers come only from `me().usage` through `numbers.ts`;
the delete rules live in one place per feed (the service / `DeletionLedger`). The recorded feed keeps its writes in
memory, never in the recording (D:\albumify-recorded stays read-only).

**§5 Testability: pass.**

| Kind | Count | Where |
|---|---|---|
| Static | tsc, ESLint, gate v2, photo guard | local + CI `web-unit` |
| Unit (vitest) | 97 in 11 files (62 new) | `uploader` 11, `upload_run` 7, `poller` 9, `transport` 3, `recorded_actions` 11, `numbers` 4, `contract` 10, `api` +6, `copy` +1 |
| Python | 3 new (`tests/public_api/test_web_contract.py`); with `tests/architecture` and wording 177 passed | pytest |
| E2E (Playwright, real recorded data) | 75 passed + 1 skipped across 390 and 1400 px, run twice | `upload`, `progress`, `albums`, `actions`, `account`, `taps` (T9-T11), `screens` (+ /upload, /account) |

- Mocks: storage and the album service are fakes in unit tests (`FakeStorage`, injected `RunDeps`, a fake clock and
  timers for the poller); the e2e uses no mocks (the recorded feed is the tester build itself).
- Failure walk-through: resume crash after a reload -> caught by `upload.spec.ts::after a reload` (fixed); one
  singleton per module layer -> caught by the progress names and the reset route (fixed); a client-module constant
  on the server -> caught by `account.spec.ts::developer switch` (fixed); client vs service drift ->
  `contract.test.ts` + `test_web_contract.py`; a poller that never stops -> `poller.test.ts`; deleting an album being
  made -> `recorded_actions.test.ts::busy` + `actions.spec.ts`.
- Without the recording (CI): 76 skipped, no server started.

**§6 Boundary contracts: pass-with-follow-up.** The OpenAPI copy (`web/contract/openapi.json`) is generated from
`sim_bench/public_api` and kept fresh by pytest; the client's routes, methods, request fields and 7 answer schemas
are checked against it. Four W0 gaps are named in the test rather than hidden: `POST /v1/uploads/{id}/resign`,
`POST /v1/albums/{id}/purge`, `limits` on `GET /v1/me`, `name` on complete (F7). Inputs: file specs are checked in
the browser and again by the service; delete for good re-checks the typed name on the server against the album's
own name (never the client's); the reset route is 404 on the live feed.

**§7 Documentation: pass.** spec.md statuses and file tables (PRD lint 0 errors), tasks.md (T3.1-T3.4, T4.1, T1.12,
T1.13 done; T1.3, T5.2, T5.3 partly), updates.md entry with Claim -> Evidence, `docs/architecture/classes.html` row
"Website (spec-122 W3-W5)", LEARNINGS entry. No DB, pipeline or Python API change. CHANGES_LOG and ROADMAP text is
in updates.md for the integrator (this lane does not edit them).

**§8 Risk register: pass-with-follow-up.**
- Privacy (decision 39): deployed once, after `check` (Authentication `all`, 0 bypass secrets); `verify` 8 of 8
  addresses behind the login; the bypass secret that `vercel curl` creates was revoked and `check` re-run (private).
- Tester memory: made albums, deletes and renames live in one server instance (W1 F3 still applies); a made album's
  id carries its start time and photo count, so its progress survives a cold start; the list does not.
- Live upload waits for W0 (re-sign, limits, purge); until then the live upload page says uploads aren't open (F7).
- Real phone: wake lock and resume after the phone sleeps are coded and unit-tested, not yet tried on an iPhone with
  1,000 photos (the spec's real check, W6 T6.2; F8).

### §9 Gate v2 scorecard

`python -m scripts.review_gate --base origin/main`: **61 modules, 0 FAIL, 0 WARN, PASS** (source modules below; tests
omitted). `--base main`: the local `main` ref is behind `origin/main` (it predates the W1 merge), so it also counts
W1's files: 191 modules, 0 FAIL, PASS.

| Module | SLOC | Max nest | Try (swallowed) | Verdict |
|---|---|---|---|---|
| `web/lib/uploader.ts` | 256 | 2 | 1 (0) | pass |
| `web/lib/recorded.ts` | 201 | 1 | 0 | pass |
| `web/lib/upload_run.ts` | 161 | 1 | 0 | pass |
| `web/lib/poller.ts` | 140 | 1 | 0 | pass |
| `web/lib/simulator.ts` | 123 | 0 | 0 | pass |
| `web/lib/api.ts` | 102 | 2 | 0 | pass |
| `web/lib/{types,shelf,errors,numbers,transport,copy,feed,server_feed,states,dev_view,limits}.ts` | 6-132 | <= 1 | 0 | pass |
| `web/components/upload/{Ticket,UploadFlow,useUploadRun,PickButton,useWakeLock,handoff,UploadScreen}` | 8-131 | <= 1 | 0 | pass |
| `web/components/{AlbumProgress,DeleteDialog,DeletedShelf,NewAlbum,AlbumMenu,Snackbar,DevSwitch}.tsx` | 26-95 | <= 1 | 0 | pass |
| `web/app/{upload,account,albums,tester/reset,albums/[id]/state}/**` | 15-96 | <= 1 | 3 (0) | pass |
| `scripts/export_web_contract.py` | 51 | 2 | 0 | pass (CC 4) |

SOLID (1-5; none below 3, so no tickets are required by the rule):

| Module | S | O | L | I | D | Evidence |
|---|---|---|---|---|---|---|
| `lib/feed.ts` (split) | 5 | 5 | 5 | 5 | 5 | three interfaces by job; both feeds implement all; pages take what they use |
| `lib/uploader.ts` | 3 | 4 | 5 | 4 | 5 | check + session + sender in one file (one job, three parts; split if it grows, F10); `Transport`, `KeyValue`, clock, sleep injected |
| `lib/upload_run.ts` | 4 | 4 | 5 | 4 | 5 | the upload story only; every side effect through `RunDeps` |
| `lib/transport.ts` | 5 | 5 | 5 | 5 | 5 | one `put`; real and simulated interchangeable; XHR factory injected |
| `lib/poller.ts` | 4 | 4 | 5 | 4 | 5 | schedule + tab sharing (the browser share is a separate factory); timers, clock, visibility injected |
| `lib/states.ts`, `lib/numbers.ts` | 5 | 4 | 5 | 5 | 4 | pure helpers; `numbers` reads words through `t` |
| `lib/simulator.ts` | 4 | 4 | 5 | 4 | 5 | the tester's upload only; clock and tag injected; album state computed from the id |
| `lib/shelf.ts` | 5 | 4 | 5 | 5 | 5 | delete rules only; clock injected |
| `lib/recorded.ts` | 4 | 4 | 5 | 4 | 5 | reads the recording, delegates writes to the two helpers; signer injected |
| `lib/api.ts` | 5 | 4 | 5 | 4 | 5 | one method per route; fetch and token injected |
| `scripts/export_web_contract.py` | 5 | 4 | 5 | 5 | 4 | generate / check only; builds the app with placeholders |
| `components/upload/*` | 4 | 4 | 5 | 4 | 5 | screen pieces; logic in `UploadRun`; `useUploadRun` is the one bridge |
| `components/{AlbumProgress,DeleteDialog,DeletedShelf,AlbumMenu,Snackbar,NewAlbum,DevSwitch}` | 4 | 4 | 5 | 5 | 4 | one screen job each; server actions imported directly (Next convention) |
| `app/**` new pages, routes, actions | 5 | 4 | 5 | 5 | 5 | read / write through `serverFeed()` only; boundaries log start, end, error with ids |

Judgement rules: no domain logic in generic blocks (`transport`, `handoff`, `useWakeLock` know nothing of albums);
telemetry: server actions and routes log start / done / failed with album or upload ids; the client logs a refused
wake lock and the developer switch.

### Part 3: verdict and follow-ups

**Verdict: accept the W3-W5 slice, 0 High.** Handoff not blocked. The spec stays **In Progress** (W0, W2, W6 and the
open rows of T1.3, T5.2, T5.3 are not built).

| # | Sev | Follow-up | Where |
|---|---|---|---|
| F7 | Medium | W0 routes the live upload and delete need: `POST /v1/uploads/{id}/resign`, `POST /v1/albums/{id}/purge` (delete for good now), `limits` on `GET /v1/me`, optional `name` on complete; named in `contract.test.ts` `PENDING_W0` | TODO.md |
| F8 | Medium | Real-phone check of R4: 1,000 photos from an iPhone, locked midway, resumed; wake lock on iOS Safari | W6 T6.2 |
| F9 | Low | Re-run with its cost and the 7-day window; delete my account; developer tab (rest of T5.2, T5.3) | tasks.md |
| F10 | Low | Split `web/lib/uploader.ts` (check / session / sender) if it grows past ~300 lines | TODO.md |
| F6 | Low | (carried) impeccable critique needs `PRODUCT.md` from `/impeccable teach` with the owner; its shared laws were applied by hand this round (one side-stripe border removed) | TODO.md |

## W0 (2027-01-02): album-service support

Reviewed 2027-01-02 on `lane/122-w0-service-support` against `origin/main` 53ecc938. Scope:
`sim_bench/public_api/{errors,upload_links}.py` (new); `app.py`, `schemas.py`, `uploads.py`, `accounts.py`,
`limits.py`, `deleter.py`, `album_repo.py`, `album_views.py`, `people_edits.py`, `reports.py`, `names.py`;
`sim_bench/control/models.py`, `sim_bench/storage/object_store.py`, `scripts/export_web_contract.py`,
`web/contract/*.json` (generated), `web/lib/{api,errors,types}.ts`, `web/wording/en.json`, tests, architecture docs.

### Part 1: how it works

```
 route (app.py, thin)  --with answers()/album_answers()/deletes()-->  service   --refusal-->  errors.Refusal(code)
   /v1/me                 QuotaGuard (failed left out) + limits.upload_limits            install_error_codes:
   /v1/me/consent         AccountRepo.record_consent / withdraw_consent                  {"detail", "code"}
   /uploads/{id}/resign   UploadLinks.resign  (uploads store, lazily on R2)              CODES -> errors.json
   /uploads/{id}/complete UploadService.complete(name=)                                  -> web forError()
   /photos/{pid}/save     PublicAlbumRepo.save_key -> ObjectStore.presigned_get(download_as=names.download_name)
   /albums/{id}/purge     purger(): AlbumDeleter with R2 stores -> purge_album -> _purge_job(keep_count)
```

Dependency direction: `app.py` -> `errors.py` -> the services' exception types; the services never import
`errors.py` or FastAPI. `object_store.py` learns only a header-safe file name, nothing about albums.

### Part 2: findings per checklist section

**§1 Structure: pass.** Largest changed module `uploads.py` 291 SLOC (under 300; re-signing went to its own
`upload_links.py` rather than growing it); the error mapping moved out of `app.py` (246 SLOC) into `errors.py`.
One new function over 4 parameters: `ReportService.report` (5, `contact` added; WARN, kept: the five are the
report's own fields). No dead code: `app.py`'s old `_found` / `_answers` / `_album_answers` / `_deletes` removed.

**§2 Code quality: pass.** Complexity <= 10, nesting <= 2 everywhere. try blocks in `errors.py`: 4 context
managers, each re-raising as a `Refusal`, none swallowed; `deleter._purge_job`'s broad except is the existing sweep
rule, and `purge_album` turns its `False` into a `RuntimeError` (500) instead of carrying on. No silent defaults:
`Refusal` refuses an unknown code at construction; every `UploadRefused` raise names its code
(`test_error_codes.py::test_every_upload_refusal_code_is_in_the_list`).

**§3 Naming and package structure: pass.** `errors.py` (codes + refusal mapping), `upload_links.py` (re-signing),
`__all__` on both; schemas named `*In` / `*Out` as before.

**§4 Layering and coupling: pass.** One source per fact: upload limits from `limits.upload_limits` (route and
contract file; `test_consent.py::test_the_contract_file_says_the_same`); the code list from `errors.CODES` (answers
and `web/contract/errors.json`); quota only in `QuotaGuard`. `uploads.name` is written by `create` and, when a name
is given, by `complete`, in that order on the one row (documented in `complete`).

**§5 Testability: pass-with-follow-up.**

| Kind | Count | Where |
|---|---|---|
| Static | gate v2, tsc, ESLint, `scripts.export_web_contract --check` | local |
| Unit / route (pytest, SQLite, production config and wording) | 84 new | `test_error_codes` 10, `test_upload_resume` 18, `test_consent` 10, `test_quota` 12, `test_purge` 16, `test_save_link` 13, `test_reports::ut_ReportContact` 5 |
| Unit (vitest) | 102 (copy +2, contract: 14 routes, 11 schemas) | `web/tests/unit/` |
| Suites | `tests/public_api` 486 passed (one full run: 484 passed, 2 failed in `test_auth.py`'s route guard, which had to list the four new routes and the consent check now met first at complete; fixed, `test_auth.py` re-run 33 passed); `tests/serving` + `tests/control` 327 passed; `tests/architecture` + object store 178 passed | pytest |

- Mocks: storage is the local folder store with fake signed PUTs (as in spec-120); read links are signed by a real
  boto3 client with test credentials (local, nothing sent). One monkeypatch: a failing `delete_prefix` for the
  part-way purge (an outage cannot be made on demand).
- Failure walk-through: a re-sign that lets a finished album's originals be overwritten ->
  `test_a_completed_upload_gets_no_new_links`; delete-and-retry beating the quota ->
  `test_delete_and_retry_never_gets_round_the_quota`; purging originals a queued re-run still reads ->
  `test_a_rerun_still_reading_the_originals_blocks_it`; a download name breaking the header -> `ut_DownloadName`
  + the store's refusal; a service code with no site words -> `copy.test.ts`; client / service drift ->
  `contract.test.ts` + `test_web_contract.py`; another user's album or upload -> a 404 test per new route.
- Follow-up F11: the Postgres parity run (`-m needs_neon`) and a real R2 check of the download header need the
  owner's Neon URL and the deploy; not run here (no cloud spend in this lane).

**§6 Boundary contracts: pass.** New inputs `CompleteIn`, `ResignIn` are `extra="forbid"` and bounded (`name`
4 x `max_album_name`, `missing` 1..`max_photos`); `ReportIn.contact` bounded by its column. Indices are checked
again against the upload's own file list; the save name is made from the photo id by `download_name` and checked
again in `presigned_get`. The answer schemas are checked from the web side by `contract.test.ts`.

**§7 Documentation: pass.** spec.md (W0 node done, new and modified file rows; PRD lint 0 errors), tasks.md
(T0.1-T0.6), updates.md entry with Claim -> Evidence, spec-120 tasks.md T6.11; `docs/architecture/classes.html` row
"Album-service support", `db_schemas.html` (`accounts.terms_accepted_at`, `content_reports.contact`, the quota rule
on `uploads`), `data_flow.html` (the W0 block). CHANGES_LOG and ROADMAP text left for the integrator.

**§8 Risk register: pass-with-follow-up.**
- Privacy: withdrawing face grouping stops new uploads but keeps the people of albums already made (deleting an
  album removes them). Whether withdrawal should also remove existing face data, or let new albums be made without
  people, is an owner decision (F12).
- Backwards compatibility: error `detail` shapes are unchanged, `code` is added beside them; accounts from before
  the terms must agree again before their next upload (beta test accounts only).
- A restore racing a "delete for good" of the same album: the purge wins (the job row goes last); the user asked
  for both.
- Hot path: `used_this_month` gains one outer join on the primary key; every other change is off the read path.

### §9 Gate v2 scorecard

`python -m scripts.review_gate --base origin/main`: **21 modules, 0 FAIL, 9 WARN, PASS**. WARNs: parameter counts
(`create_app`, `UploadService.__init__`, `AlbumDeleter.__init__`, `PublicAlbumRepo.__init__`, `rename_person`,
`_add_rerun_upload` existing; `ReportService.report` new) and the two existing sweep excepts in `deleter.py`.

| Module | SLOC | Max CC | Max nest | Try (swallowed) | Verdict |
|---|---|---|---|---|---|
| `public_api/uploads.py` | 291 | 8 | 2 | 2 (0) | pass |
| `public_api/album_repo.py` | 251 | 9 | 2 | 1 (0) | pass |
| `public_api/app.py` | 246 | 10 | 2 | 2 (0) | pass (23/23 routes logged) |
| `public_api/schemas.py` | 225 | 3 | 0 | 0 | pass |
| `public_api/deleter.py` | 218 | 9 | 2 | 4 (2, existing) | pass |
| `storage/object_store.py` | 183 | 9 | 2 | 3 (0) | pass |
| `public_api/limits.py` | 182 | 9 | 2 | 0 | pass |
| `public_api/errors.py` | 145 | 8 | 1 | 4 (0) | pass |
| `public_api/{upload_links,accounts,reports,names,album_views,people_edits}.py`, `control/models.py` | 41-164 | <= 9 | <= 2 | <= 1 (0) | pass |
| `scripts/export_web_contract.py` | 47 | 4 | 2 | 0 | pass |
| `web/lib/{api,errors}.ts`, `web/tests/unit/{contract,copy}.test.ts` | 49-110 | n/a | <= 2 | 0 | pass |

SOLID (1-5; none below 3, so no tickets are required by the rule):

| Module | S | O | L | I | D | Evidence |
|---|---|---|---|---|---|---|
| `public_api/errors.py` | 4 | 4 | 5 | 5 | 4 | the error boundary only (codes, handlers, refusal mapping); a new refusal = one clause + one code; imports the services' exception types |
| `public_api/upload_links.py` | 5 | 4 | 5 | 5 | 5 | re-signing only; store and clock injected |
| `public_api/uploads.py` | 4 | 4 | 5 | 4 | 5 | create / complete / re-run as before; refusals carry codes |
| `public_api/app.py` | 4 | 4 | 5 | 4 | 4 | thin routes + lazy composition; error mapping moved out |
| `public_api/deleter.py` | 4 | 4 | 5 | 4 | 5 | one delete story; `purge_album` reuses `_purge_job`; stores injected |
| `public_api/accounts.py` | 5 | 4 | 5 | 5 | 5 | account and consent rows only |
| `public_api/limits.py` | 4 | 4 | 5 | 5 | 5 | config + guards + the one upload-limits view |
| `public_api/schemas.py` | 5 | 4 | 5 | 5 | 5 | wire shapes; bounds from config and columns |
| `public_api/album_repo.py` | 4 | 4 | 5 | 4 | 5 | reads; `save_key` folds the owner check into the query |
| `public_api/{album_views,people_edits,reports,names}.py` | 5 | 4 | 5 | 4 | 5 | one job each; `BadEdit.key`, `contact`, `download_name` added |
| `storage/object_store.py` | 4 | 4 | 5 | 4 | 5 | generic storage; the download option knows no domain |
| `control/models.py` | 5 | 4 | 5 | 5 | 5 | two nullable columns |
| `scripts/export_web_contract.py` | 5 | 4 | 5 | 5 | 4 | generate / check; a third file is one dict entry |
| `web/lib/{api,errors,types}.ts` | 5 | 4 | 5 | 4 | 5 | `SaveLink` type; comments; no behaviour change |

Judgement rules: no domain logic in generic blocks (`object_store` checks header safety only); telemetry: every
route through the boundary middleware (request id, route template, status); `upload_links`, `deleter`, `accounts`
log ids and counts, never a file name or contact (tested for the re-sign and the report contact).

### Part 3: verdict and follow-ups

**Verdict: accept W0, 0 High.** Handoff not blocked. The spec stays **In Progress** (W1 rows, W2, W4-W6 open).

| # | Sev | Follow-up | Where |
|---|---|---|---|
| F7 | closed | every client route is in the OpenAPI (resign, purge, limits on `/v1/me`, name at complete, save) | — |
| F11 | Medium | Postgres parity (`-m needs_neon`) for the W0 tests; a real R2 download (Content-Disposition) after the deploy | TODO.md |
| F12 | Medium | Owner: on face-grouping withdrawal keep existing albums' face data (built), remove it, or let new albums be made without people | owner decision |
| F13 | Low | Client calls for consent / withdraw, report (with contact) and delete my account: W5 T5.2 / T5.3 | tasks.md |
