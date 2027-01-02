# spec-123 — Code review

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · [updates.md](updates.html) · checklist:
`docs/guides/CODE_REVIEW_CHECKLIST.md` · gate v2 scorecard: [scorecard.md](scorecard.md).
Scope: branch `lane/123-share-links` against `origin/main` (82712e3b), W1-W6. Reviewed 2027-01-02.

**Verdict: accept.** 0 FAIL in §1-§9; 4 follow-ups (TODO.md, spec-123 F1-F4), none high severity.

## Part 1 — How it works

```
OWNER (signed in)                                   VIEWER (no account)
album header "Share" -> /albums/<id>/share          https://site/s#<token>      (token after '#': never sent)
  SharePanel --server action--> serverFeed()          SharedAlbum (browser) reads location.hash
    ApiClient PUT/GET/DELETE /v1/albums/<id>/share      POST /s/open {token}   POST /s/save {token, n}
          |                                               app/s/*/route.ts -> lib/shared.ts (sealed: no feed,
          v                                               no client, no session) -> LiveShared
  share_routes._owner_router                                  POST /v1/shared/album | /v1/shared/save (body)
    ShareLinks.get / put / revoke  ---- share_links ----  share_routes._viewer_router
      (owner in the query; 409 not finished;              _open: ShareLinks.resolve(token) (expired, deleted,
       422 setting; new token only when none)                     unknown = None -> 404 link_off)
                                                              RateLimiter: misses per caller, reads per link
  AlbumDeleter.delete_album / delete_account               SharedAlbumReader.calc -> PublicAlbumRepo.album/photos
    remove the album's / account's links                    (Best N picks - hidden, renumbered; named people)
  purge: ON DELETE CASCADE                                 SharedAlbumOut (closed whitelist), links 30 min
Every share answer: X-Robots-Tag noindex, Cache-Control no-store, Referrer-Policy no-referrer (API middleware,
Next headers). Logs: log_boundary("share <kind>", token_tag) -- never the token or a photo name.
Tester build: RecordedFeed writes ShareRegistry (globalThis); RecordedShared reads it + the recorded files.
```

| Module | Change |
|---|---|
| `control/models.py` | ✚ `ShareLink` (`share_links`, PK `job_id` FK cascade, unique `token`) |
| `public_api/shares.py` (new) | `ShareLinks`, `ShareSettings`, `ShareState`, `ShareTarget`, `ShareRefused`, `token_tag`, `new_token` |
| `public_api/shared_view.py` (new) | `SharedAlbumReader.calc`, views, `saved_name` |
| `public_api/share_routes.py`, `share_schemas.py` (new) | five routes, headers middleware, limiters; closed schemas |
| `utils/rate_limit.py` (new) | `RateLimiter` (generic sliding window) |
| `public_api/app.py`, `errors.py`, `limits.py`, `deleter.py`, `configs/public.yaml` | router installed, PUT in CORS; `link_off`, `share_answers`; `share_*` limits; links removed on delete |
| `web/lib/{types,feed,api,recorded}.ts`, `share_registry.ts`, `shared.ts` | `ShareDesk`; tester links; sealed viewer source |
| `web/app/albums/[id]/share/*`, `components/SharePanel.tsx` | owner page |
| `web/app/s/*`, `components/SharedAlbum.tsx`; `PhotoView`, `MomentGrid` (`onSave`) | viewer |
| `web/proxy.ts`, `next.config.ts`, `lib/headers.ts`, `wording/en.json`, `globals.css`, `Icon.tsx` | public route, headers, words, styles |
| `specs/122-public-website/legal/{privacy,facts,review}.md` | sharing section, F31 + F36-F39 |

## Part 2 — Findings per checklist section

| § | Verdict | Findings |
|---|---|---|
| 1 Structure | pass | Every new module < 160 SLOC with one responsibility (scorecard). Share routes live in their own router module so `app.py` stays at 250 SLOC; `current_account` and `link_store` are passed in (no circular import). New functions ≤ 4 params except `SharedAlbumOut.of` (4) — within limit. No dead code (eslint, tsc clean). |
| 2 Code quality | pass | No bare except; the one web `try` (`copyText`) logs and shows "Couldn't copy" (user-visible fallback, not load-bearing). Nesting ≤ 2. No silent defaults at boundaries: `ShareIn` defaults are the documented product defaults (Best 30, no expiry, people off). The "expiry left out = keep" rule is explicit (`model_fields_set`) and tested (`ut_OwnerRoutes::test_leaving_out_the_expiry_keeps_the_end`). |
| 3 Naming / packages | pass | `shares.py` (the link), `shared_view.py` (what it shows), `share_routes.py`, `share_schemas.py` — one family, consistent with `schemas.py` / `album_views.py`. `__all__` on every new Python module. |
| 4 Layering / coupling | pass | `utils/rate_limit.py` imports nothing domain (import-linter clean in gate). Viewer reads reuse `PublicAlbumRepo.album/photos` (same ranking and reasons as the owner: `ut_SharedView::test_the_same_best_n_and_reasons_as_the_owner_sees`) instead of a second ranking. Single writer: only `ShareLinks` writes `share_links`, except `AlbumDeleter` deletes rows on delete (documented two-way writer in both docstrings; delete-only). Web: the viewer path imports no feed/client/session (`shared.test.ts` walks imports transitively). |
| 5 Testability | pass-with-follow-up | Inventory below. Real E2E: Playwright on the recorded Budapest album (real photos, real Next server, tester feed) at 390 and 1400 px. The live stack (Clerk + deployed API) is not exercised before deploy: **F4**. Failure-mode walk-through below. Mocks: the R2 signer is a real boto3 client signing locally (no network); `LiveShared` uses a fake `fetch` to assert what is sent (no Authorization, token only in body) — a real API would not show the request shape. |
| 6 Boundary contracts | pass | `ShareIn`, `SharedOpenIn`, `SharedSaveIn` have `extra="forbid"`, bounded fields (token ≤ 64, n 1..max_photos, hidden ≤ max_photos ids of ≤ 255 chars). Settings checked against `Limits` (`ShareRefused` 422). Token format checked before the database. `SharedAlbumOut` is a closed whitelist, pinned by `ut_SharedView::test_only_the_whitelisted_fields`; the web contract test pins the client to the OpenAPI copy (`contract.test.ts`, 19 routes, 4 new schemas). Config → producer: `share_link_minutes` is used by both signers (`ut_SharedView::test_links_are_short_lived`, `ut_SharedSave`). |
| 7 Docs | pass | spec.md (PRD lint 0 errors; 1 height warning, diagram-heavy), tasks.md, updates.md, REVIEW.md; `db_schemas.html` (`share_links`), `classes.html` (share row). `data_flow.html`: no pipeline change. CHANGES_LOG and ROADMAP text handed to the owner (lane rule: not edited here). |
| 8 Risk register | pass-with-follow-up | See below: miss limit is site-wide behind the proxy (**F1**), first-PUT race (**F2**), file names inside signed storage addresses (**F3**, owner choice C5). Backwards compat: new table only (`create_all` adds it on Neon at API start); no existing column changes. Hot path: an open costs 4-5 queries (resolve 1, album 2, photos 1, people 0-1) ≈ 0.7 s on Neon — acceptable for a page opened a few times per family; not on any existing path. |
| 9 Gate v2 | pass | `python -m scripts.review_gate --base origin/main`: 38 modules, **0 FAIL**, 7 WARN, all in pre-existing code (`create_app` / `rename_person` / `AlbumDeleter.__init__` params; `deleter.py` try count and its three log-and-continue purge helpers, documented as never fatal). One FAIL found and fixed during review: `SharedAlbumReader.calc` CC 11 → split `_shown`. |

### Test inventory

| Kind | Where | Count |
|---|---|---|
| Unit / API (Python) | `tests/public_api/test_share_links.py` (9 classes: OwnerRoutes, Isolation, SharedView, SharedPeople, LinkEnds, RateLimit, Headers, SharedSave, ShareLogs) | 38 |
| Unit (Python) | `tests/public_api/test_rate_limit.py` | 7 |
| Changed (Python) | `test_auth.py` (+3 owner routes in the 401 matrix, 2 no-sign-in routes), `test_cors.py` (PUT allowed, HEAD not) | +7 |
| Unit (web) | `web/tests/unit/shared.test.ts` (sealed imports ×5, LiveShared, tester links, token parsing, names) | 16 |
| Changed (web) | `contract.test.ts` (3 routes, 4 schemas), `proxy.test.ts` (+6 cases), `legal.test.ts` (+3 privacy claims) | +14 |
| E2E (Playwright, recorded album) | `web/tests/e2e/share.spec.ts` (owner, viewer, named people, ended link) × phone + desktop | 8 |
| E2E taps | `web/tests/e2e/taps.spec.ts::T13` × phone + desktop: **2 taps vs Google 3** | 2 |

### Failure-mode walk-through

| Bug class | Test that fails if it recurs |
|---|---|
| A token reaches another album | `ut_Isolation::test_a_token_opens_only_its_own_album` |
| Another account manages my link | `ut_Isolation::test_another_account_cannot_read_change_or_turn_off` |
| Turned-off / expired / deleted link still opens | `ut_LinkEnds` (revoke, expiry to the second, album delete + restore, account delete + restore, purge, cascade) |
| Left-out photos, ids, owner, scores leak | `ut_SharedView::test_only_the_whitelisted_fields`, `test_only_picks_never_left_out` |
| Faces of unnamed people / a face picture from a left-out photo | `ut_SharedPeople::test_on_shows_only_named_people_in_shown_photos`, `test_a_named_person_gets_a_picture_from_a_shown_photo` |
| Token in logs | `ut_ShareLogs::test_no_token_and_no_photo_name_in_any_log` |
| Token in a URL the browser sends | `share.spec.ts::viewer` (every request URL checked) |
| Pages indexed / cached | `ut_Headers`, `share.spec.ts::viewer` (header + meta) |
| Guessing not slowed | `ut_RateLimit::test_guessing_is_slowed_and_real_links_still_open` |
| Viewer page wired to the signed-in client | `shared.test.ts` "the share viewer is sealed" |
| Sharing slower than Google | `taps.spec.ts::T13` |

### SOLID (new / changed modules)

| Module | S | O | L | I | D | Evidence |
|---|---|---|---|---|---|---|
| `shares.py` | 4 | 4 | – | 4 | 4 | the link's life only; db / limits / clock injected |
| `shared_view.py` | 5 | 4 | – | 5 | 4 | one `calc`; reuses the owner repo through its public reads |
| `share_routes.py` | 4 | 4 | – | 4 | 4 | HTTP translation only; services on `app.state`; account and store getters passed in |
| `share_schemas.py` | 5 | 4 | – | 5 | 4 | shapes only |
| `utils/rate_limit.py` | 5 | 4 | – | 5 | 5 | generic, clock injected |
| `deleter.py` (changed) | 4 | 4 | – | 4 | 4 | two delete lines in the existing transactions |
| `web/lib/shared.ts` | 4 | 4 | 5 | 5 | 4 | `SharedSource` with two substitutable implementations |
| `web/lib/share_registry.ts` | 5 | 4 | – | 4 | 4 | the tester's links only |
| `web/components/SharePanel.tsx` | 4 | 4 | – | 4 | 4 | panel split into LinkBox / Settings / HideGrid / StopLink |
| `web/components/SharedAlbum.tsx` | 4 | 4 | – | 4 | 4 | loads and shows; grid and photo view reused |

No score below 3; no ticket needed for SOLID.

## Part 3 — Verdict and follow-ups

| Area | Verdict |
|---|---|
| API (owner + viewer routes), data, deletion | accept |
| Website (owner page, viewer, sealed source) | accept |
| Privacy draft + facts | accept (still a draft; owner approval pending, decision 38) |
| Live-stack check | accept with follow-up F4 (after deploy) |

| Ticket | Severity | Where |
|---|---|---|
| F1 miss limit is site-wide behind the proxy | low | TODO.md spec-123 F1 |
| F2 race on the first PUT answers 500 | low | TODO.md spec-123 F2 |
| F3 file names in signed storage addresses (owner choice C5) | medium | TODO.md spec-123 F3 |
| F4 share flow on the live stack after deploy | medium | TODO.md spec-123 F4 |

No §1-§9 criterion is `fail`; the spec may flip to Implemented once the owner has merged and F4 is scheduled.
