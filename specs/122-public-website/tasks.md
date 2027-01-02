# spec-122 — Tasks

**Spec:** [spec.md](spec.html) · [updates](updates.html) · roadmap stage: **C** · see [ROADMAP.md](../../ROADMAP.html)

Days are best / likely / worst: in all 23 / 31 / 40, plus share links (spec-123, 4-6). Round 1 (engineer) raised the total: the stub service, Clerk/storage/domain setup, upload resume, security headers, privacy text, example albums and the friends' trial were missing.

## W0: Album-service support, in spec-120 (2 / 3 / 4 days)
Built 2027-01-02 on `lane/122-w0-service-support` (see updates.md for the evidence). Plus, from the W3-W5 review
(F7): `POST /v1/albums/{id}/purge` ("delete for good now", R11).
- [x] T0.1 A machine `code` on every error body; `GET /v1/me` returns the limits — R4 R14 · `sim_bench/public_api/errors.py` (`CODES`, 40 codes, exported to `web/contract/errors.json`; FastAPI's own 404 / 405 / 422 and a crash carry one too); `AccountOut.limits` from `limits.upload_limits` (the same dict as `web/contract/limits.json`) — `tests/public_api/test_error_codes.py`, `test_consent.py::ut_LimitsOnMe`; `web/tests/unit/copy.test.ts` (every code has the site's words)
- [x] T0.2 `POST /v1/uploads/{id}/resign` (missing files by index); optional trip `name`; beta-terms acceptance recorded with consent; `DELETE /v1/me/consent` — R3 R4 · `UploadLinks.resign` (`upload_links.py`: 404 not yours, 409 `upload_done`, 410 `upload_gone` past `retention_days`, 422 index); `complete(name=)` replaces the trip name; 409 `upload_incomplete` lists `missing_indices`; `record_consent` also sets `terms_accepted_at`; `withdraw_consent` (uploads, re-signs, completes, re-runs wait for consent again) — `tests/public_api/test_upload_resume.py`, `test_consent.py`
- [x] T0.3 `GET /v1/albums?deleted=1` with `deleted_at` (amends spec-120 T6.8); a download link for Save photo; `links_expire_at` on people (PATCH is already allowed from browsers; DELETE comes with T6.9) — R6 R8 R10 · the deleted list was built in spec-120 T6.8; `GET /v1/albums/{id}/photos/{pid}/save` -> `{url, filename, expires_at}` (the 2048 px copy made without location, else the display copy; `Content-Disposition: attachment`); `PersonOut.links_expire_at` — `tests/public_api/test_save_link.py`
- [x] T0.4 A failed album does not count toward the month: `QuotaGuard.used_this_month` joins the job and leaves out failed ones; test in `tests/public_api/test_quota.py` — R4 · spend still counts every run (it is what they cost)
- [x] T0.5 `Account.terms_accepted_at`; a download option on `presigned_get`; an optional contact column on `ContentReport`; an album that finishes after its account was deleted is hidden by the worker (amends T6.9); matching rows in spec-120 tasks.md — R3 R8 R11 · both columns added by `_add_missing_columns` (`test_consent.py::ut_W0Migration`); `presigned_get(download_as=)` refuses a name that would break the header; `ReportIn.contact` (`test_reports.py::ut_ReportContact`); the finish-hidden part was built with spec-120 T6.9 (`test_delete.py::test_a_running_album_finishes_then_stays_hidden`); spec-120 tasks.md row T6.11
- [x] T0.6 (review F7) `POST /v1/albums/{id}/purge`: "delete for good now", deleted or not; 409 `busy` while it or a re-run reading its originals is being made; its `uploads` row stays bare while it counts this month, a later month's sweep removes it — R11 · `AlbumDeleter.purge_album`; `tests/public_api/test_purge.py`

## W1: Skeleton, sign-in, safety (3 / 4 / 5 days)
- [ ] T1.1 `web/` Next.js App Router + TypeScript, pinned versions; Vercel project, preview per branch, production from `main`; `.gitignore` — R1
- [ ] T1.2 Clerk (Google + email link, Clerk's screens, the token template that adds the email), a fresh token per request, `web/middleware.ts` with the public route list; only the publishable key in the browser; `scripts/check_web_secrets.py` in CI — R1
- [ ] T1.2a Security headers (content policy, no-referrer), image service off for storage; staging address; `scripts/r2_cors.py` for production and staging — R1; test `web/tests/e2e/headers.spec.ts`
- [ ] T1.3 `web/lib/api.ts` `ApiClient` typed from the API's OpenAPI; ◐ (W3 lane) OpenAPI copy in `web/contract/` + contract test both sides done; (W0) every client route is in the service's OpenAPI, no pending list left; the stub service is open; a stub API for tests (`web/tests/stub/`) with a contract test that it matches the OpenAPI — R1; test `web/tests/unit/api.test.ts`
- [ ] T1.4 Waiting-list screen; first-visit consent (face grouping + beta terms); `configs/public.yaml` `site_origins` — R3; test `web/tests/e2e/signin.spec.ts` · ◐ (W2 lane) consent screen, gate and withdraw built (T2.4); waiting list and `site_origins` open
- [ ] T1.5 `web/lib/copy.ts` + `web/wording/en.json`: words for every API status and upload refusal; empty states — R14; test `web/tests/unit/copy.test.ts`
- [ ] T1.5a `scripts/invite.py` (add or remove an invited email) — R3
- [ ] T1.6 CI: type check, unit tests, Playwright against the stub in `.github/workflows/tests.yml` — R1 R15

**Amendment 2027-01-01 (owner decisions 30, 34, 39): recorded feed and the private tester app v0**
- [x] T1.7 `web/lib/feed.ts` `AlbumFeed` (the interface pages use), `web/lib/recorded.ts` `RecordedFeed` (reads `D:lbumify-recorded`, trip list from `api/albums.json`, missing trips skipped), `web/lib/signer.ts`; `ALBUMIFY_FEED=recorded` — R1; tests `web/tests/unit/recorded_feed.test.ts`, `web/tests/unit/api.test.ts`
- [x] T1.8 v0 screens on the feed: Albums list; Album (Best 5/10/20/30/50/All, moments, reason under each photo, sticky header, side rail / bottom bar, face strip); Photo view (swipe, keys, swipe down to close, why picked, Save photo, Shift+D, `i`); People and a person's page (rename in place); light/dark, 390/1400 px, 44 px — R7 R8 R10 R15; test `web/tests/e2e/screens.spec.ts`
- [x] T1.9 Taps for Google Photos tasks T1-T5 and T8 measured on phone and desktop, failing above Google's baseline — R15; test `web/tests/e2e/taps.spec.ts`
- [x] T1.10 Tester deploy: `web/scripts/predeploy.mjs` (bodies into git-ignored `web/.tester-data/`, images to a private R2 prefix, R2 variables set on Vercel unprinted); Vercel project `albumify-tester` with Vercel Authentication checked before each deploy; unauthenticated curl of every address = 401 or login — R1; real: curl results in updates.md
- [x] T1.11 ESLint (complexity <= 10) and the web unit-test job in `.github/workflows/tests.yml`; `scripts/review_gate.py` clean — R1
- [x] T1.12 (lane 2027-01-02) Taps for Google Photos tasks T9 (save Best 30), T10 (delete, restore, how long), T11 (upload, follow to Ready; desktop drag-drop too) in `web/tests/e2e/taps.spec.ts` — R15
- [x] T1.13 (lane 2027-01-02) Tester build plays an upload end to end (`UploadSimulator`, `SimulatedTransport`), keeps delete / restore in memory (`DeletionLedger`), and offers Start over — R1 R4 R11

## W2: Public pages and examples (2.5 / 3.5 / 5 days)
Built 2027-01-02 on `lane/122-w2-public-pages` (see updates.md for the evidence).
- [x] T2.1 Landing (3 steps, examples, the way in), How it works, Privacy and Beta terms under a "Draft, not approved" banner, `SiteFooter` with the privacy link on every page; `/`, `/terms` public in `proxy.ts` — R2; tests `web/tests/e2e/public_pages.spec.ts` (9 x 2), `web/tests/unit/wording_coverage.test.ts`, `proxy.test.ts`
- [ ] T2.2 Example albums from `web/lib/showcase.ts` (never imports the signed-in client), fixed album files; photos in a public storage folder, never in git; `scripts/check_no_photos.py` covers `web/` — R13; test `web/tests/e2e/showcase_sealed.spec.ts` · ◐ `ShowcaseSource` + `/showcase/[slug]` + the sealed-import test built; the tester build shows one recorded trip; the real examples, their public storage folder and the photo guard over `web/` wait for the owner's pick and the agreement of the people in them
- [x] T2.3 Legal drafts for the owner: `legal/privacy.md`, `terms_beta.md`, `consent_faces.md`, `facts.md` (F1-F35, claim -> code), `choices.md` (C1-C8), `review.html` (generated by `web/scripts/legal_review.mjs` + `scripts/md2html.py`); words copied by `web/scripts/legal_words.mjs` — R2 R3 (owner decision 38); test `web/tests/unit/legal.test.ts`
- [x] T2.4 Consent screen `/welcome` (two boxes, both checked on the server, `POST /v1/me/consent`), gate on Albums and Upload (`requireConsent`), withdraw on Account (`DELETE /v1/me/consent`, neutral words, TODO for C2) — R3; tests `web/tests/e2e/consent.spec.ts` (4 x 2), `web/tests/unit/consent.test.ts`, `contract.test.ts` (16 routes)
- [ ] T2.5 After the owner's answers: flip the drafts' `Status:` lines (banner goes), fill name / country / contact, apply C1 / C2 if picked (the Account note and consent text change with C2) — R2 R3

## W3: Upload and progress (5 / 6.5 / 8 days)
- [x] T3.1 `web/lib/uploader.ts` `Uploader` + `UploadSession`: limits from the service checked first, reasons per refused file, parallel sends with retry and the exact file type, progress saved in the browser, resume with new links, screen kept awake — R4; test `web/tests/unit/uploader.test.ts`
- [x] T3.2 Upload page: phone and desktop pickers, drop zone, cost line ("uses 1 of your 3 albums"), trip name pre-filled from photo dates — R4; test `web/tests/e2e/upload.spec.ts`
- [x] T3.3 `web/lib/poller.ts` `ProgressPoller` (5 s, 30 s after 3 unchanged, paused when hidden, stops at done/failed) + `web/lib/states.ts` — R5; tests `web/tests/unit/poller.test.ts`, `web/tests/unit/states.test.ts`
- [x] T3.4 Progress view on `/albums/[id]` for every state; opens this upload's album; counts that add up — R5; test `web/tests/e2e/progress.spec.ts`

## W4: Albums, album mode, photo, left out (5 / 6.5 / 8 days)
- [x] T4.1 Albums list with state cards and "Deleted, restorable until …" — R6; test `web/tests/e2e/albums.spec.ts`
- [ ] T4.2 Album mode (`AlbumHeader`, side rail / bottom bar): `BestSizeSwitch` 5/10/20/30/50/All, `PhotoGrid` by moment, reason lines; `web/lib/links.ts` `LinkRefresher` — R7; tests `web/tests/unit/links.test.ts`, `web/tests/e2e/album.spec.ts`
- [ ] T4.3 `Lightbox`: 2048 px copy, swipe/keys, why picked or left out, Save photo, Save Best N, Report this photo — R8; test `web/tests/e2e/photo.spec.ts`
- [ ] T4.4 Left out view, kept photo first for near-copies — R9

## W5: People, actions, account (3 / 4 / 5.5 days)
- [ ] T5.1 `PeopleGrid`: Smaller groups, rename, merge select mode, not a person; "after launch" labels — R10; test `web/tests/e2e/people.spec.ts`
- [ ] T5.2 `ConfirmDialog` and actions: re-run with cost, delete with restore, delete my account — R11; test `web/tests/e2e/actions.spec.ts` · ◐ delete / restore / Undo / delete for good (typed name) built as `DeleteDialog`; re-run and delete my account open
- [ ] T5.3 Account page and the developer tab — R12; tests `web/tests/e2e/account.spec.ts`, `web/tests/unit/numbers.test.ts` · ◐ account basics (usage, developer switch, face grouping shown, sign out placeholder) built; the developer tab on each album open

## W6: Phone, dark, access, friends' trial (2.5 / 3.5 / 4.5 days)
- [ ] T6.1 `web/tests/e2e/layout.spec.ts`: 390 and 1400 px, light and dark, 44 px targets, no sideways scroll, keyboard; `web/tests/e2e/a11y.spec.ts` automated accessibility check — R15
- [ ] T6.2 Against the real API once; three test users on a phone; AC1-AC10 on the production URL — R15
