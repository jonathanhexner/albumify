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
