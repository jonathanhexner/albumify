# spec-122 — The public Albumify website
**Status:** In Progress (approved 2026-12-28; **amended 2027-01-01** by owner decisions 30, 34, 39: W1 gains the recorded feed and the private tester app) · **Created:** 2026-12-27 · **Roadmap:** Stage C, website (next) · **Continues:** [spec-106](../106-albumify-web-showcase/spec.html) (its front end and launch checks AC1-AC10), over [spec-120](../120-public-api-accounts/spec.html) (the album service)

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective
An invited person signs in, uploads a trip from a phone or laptop, watches it being made, and gets a private album: Best 5-50 with reasons, people, left out, save.
Visitors who are not signed in see how it works, a privacy page and example albums. This is the last big block before hardening and launch: about 31 working days (range 23-40), plus 4-6 for share links (spec-123, to be written).
The design input is the clickable mock (v7) and the round-1 review (23 themes, 3 test users); the site talks only to the album service (spec-120).

## 2. Requirements
**A user's path:** visitor → landing, privacy, example album → sign in (or waiting list) → agree to face grouping → upload → progress → album (Best N, photo, left out, people) → save, re-run, delete / restore.

**Words used here:** *W0-W6* = the build steps in section 3 · *album service* = our API that the site calls (spec-120) · *Clerk* = the sign-in provider · *Vercel* = the host that runs the site · *stub* = a fake album service for tests · *AC1-AC10* = the 10 launch checks from spec-106 (loads cold, real upload works, every state designed, limits enforced, no crash, true progress, honest claims, privacy, phone + themes, cheap when idle).

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ◐ partly done | Skeleton and safety: Next.js (TypeScript) in `web/`, Vercel's free plan (the beta is free and non-commercial; a paid plan only if it ever charges), a fixed staging address plus production; Clerk sign-in (Google + email link) with a fresh token for each request and one retry after a 401; only the publishable key in the browser; security headers (content policy, `Referrer-Policy: no-referrer` so photo links don't leak); photos load straight from storage, never through Vercel's image service. **Recorded feed** (decision 30): `ALBUMIFY_FEED=recorded` swaps the album-service client for a source with the same interface that answers from the recorded album bodies (`D:lbumify-recorded`, never in git); the **private tester app** (decision 39) runs it on Vercel behind Vercel's login on every address, without Clerk keys | `web/tests/unit/api.test.ts`, `web/tests/unit/recorded_feed.test.ts`, `web/tests/e2e/headers.spec.ts`; real: an unauthenticated curl of every tester address answers 401 or the Vercel login |
| R2 | ● done (text awaits owner approval) | Before sign-in: landing (3 steps, example albums), How it works, and a privacy page reachable from every page: what is kept and for how long, where faces are processed, friends and children in photos, consent date, that a shared link shows photos to anyone who has it | `web/tests/e2e/public_pages.spec.ts`, `web/tests/unit/legal.test.ts`; drafts and facts in `legal/` |
| R3 | ◐ partly done (consent + withdraw built; waiting-list screen open) | Sign-in states from the album service's own invite list: invited, waiting list (own screen), first visit asks for face grouping and the beta terms and both are recorded; Account can withdraw face grouping | `web/tests/e2e/consent.spec.ts`, `web/tests/unit/consent.test.ts`; waiting list: `web/tests/e2e/signin.spec.ts` |
| R4 | ◐ partly done | Upload: pick or drop photos on phone and desktop; limits read from the album service and checked first, each refused file says why; the cost line ("uses 1 of your 3 albums and 812 of your 3,000 photos this month") before sending; names and sizes listed (no HEIC preview); several files at a time with retry, exact file type sent; asks to keep the screen on while sending and keeps it awake; after the phone sleeps it carries on by itself with new links for the missing files; after a reload it asks for the same photos again, matches them by name, size and date, and sends only the missing ones; optional trip name pre-filled from photo dates | `web/tests/unit/uploader.test.ts` (resume, retry, refusal reasons), `web/tests/e2e/upload.spec.ts`; real: 1,000 photos from an iPhone, locked midway and unlocked, finishing without starting over |
| R5 | ◐ partly done | Progress: each album-service state shown in plain words (queued → "Waiting", staging → "Preparing photos", running → "Choosing", loading → "Saving", done → "Ready", failed → the fixed failure text); asks every 5 s while visible, every 30 s after 3 unchanged answers, pauses when hidden, stops at done or failed, and after 2 hours with no change shows "taking longer than expected"; one open tab asks, others listen; "Open the album" opens this upload's album; photo counts add up from upload to album, each drop explained; links back to Albums from every state; says the page can be closed (the album is made on our servers) | `web/tests/unit/poller.test.ts`, `web/tests/unit/states.test.ts`, `web/tests/e2e/progress.spec.ts` |
| R6 | ◐ partly done | Albums list: one card per album with its state; deleted albums under "Deleted, restorable until <date>" (from the album's `deleted_at`) | `web/tests/e2e/albums.spec.ts` |
| R7 | ○ planned | Album mode: inside an album the frame belongs to it (compact sticky header with the name, Best 5 / 10 / 20 / 30 / 50 / All, and the menu; sections as a side rail on desktop, a bottom bar on phone); photos grouped by moment ("up to 2 per moment"), a missing day says why, photos with no date under "No date"; the reason under each photo visible without hover; photo links fetched again before they expire | `web/tests/unit/links.test.ts`, `web/tests/e2e/album.spec.ts` |
| R8 | ○ planned | Photo view: full-screen high-quality copy, swipe or arrow keys, why picked or left out, "Save photo" downloads the copy without location, "Save Best N" saves the chosen size (one file each, as phones expect); "Report this photo" on example albums and the user's own, with an optional contact address and a line on what happens next; share links are spec-123 | `web/tests/e2e/photo.spec.ts` |
| R9 | ○ planned | Left out: every photo not picked, with its reason, blurry ones included, the kept photo first for near-copies | `web/tests/e2e/album.spec.ts::left_out` |
| R10 | ○ planned | People: face pictures, "Smaller groups" listed and never hidden; rename, merge (select mode), "not a person"; each picked photo lists who is in it; a person's page shows only their photos, with their count and rename in place; split, move a photo and undo shown as "after launch" | `web/tests/e2e/people.spec.ts` (every person card shows a face picture) |
| R11 | ◐ partly done | One delete story everywhere: deleting an album hides it, keeps a copy 30 days with Restore, says it still counts this month, offers "delete for good now"; the confirm needs the album name typed (case ignored); deleting the account hides everything and can be undone for 30 days (an album still being made finishes and is hidden with the rest); deleting an album still being made says "You can delete it once it's ready"; re-run shows its cost and the 7-day window; every dialog fits a phone screen | `web/tests/e2e/actions.spec.ts` |
| R12 | ◐ partly done | Account: this month's usage, one time estimate and a photo's place within the chosen Best N, the same numbers on every screen; developer view switch, face-grouping card, sign out, delete my account; the developer tab on each album (run, step times, scores, per-photo decisions) when switched on | `web/tests/e2e/account.spec.ts`, `web/tests/unit/numbers.test.ts` |
| R13 | ◐ partly done (sealed source + page built; real examples wait for the owner's pick and consent) | Example albums: open signed out, read-only, from their own data source that never uses the signed-in client, so nothing private is reachable by construction; everyone shown has agreed, and people in photos not picked are hidden too; the examples are re-made after the people fix; photos in a public storage folder, never in git | `web/tests/e2e/showcase_sealed.spec.ts`, `web/tests/unit/showcase.test.ts`; `scripts/check_no_photos.py` covers `web/` |
| R14 | ○ planned | Words: the album service owns photo reasons and failure texts (`configs/wording/en.yaml`); the site owns every screen word in `web/wording/en.json`; every error code from the album service maps to site words (sign in again, waiting list, consent, not found, not ready, monthly limit with reset date, spend cap, refused file); a person or album name with script in it shows as text | `web/tests/unit/copy.test.ts` (every code has words, plurals right, no developer terms), `web/tests/e2e/headers.spec.ts::script_in_a_name` |
| R15 | ○ planned | Phone and desktop, light and dark: 390 and 1400 px, 44 px touch targets, no sideways scroll, keyboard and screen reader (progress announced, focus kept in dialogs), an automated accessibility check; taps for the Google Photos tasks never above Google's (decision 34); AC1-AC10 hold on the production address from a device that is not the owner's | `web/tests/e2e/layout.spec.ts`, `web/tests/e2e/taps.spec.ts` (T1-T5, T8), `web/tests/e2e/a11y.spec.ts`; real: AC1-AC10 on production |

**Definition of done:** R1-R15 checked; three friends make an album on their own phones (upload → album → people → save → delete) with no serious complaints; share links (spec-123, owner decision of 20 Dec) are built too, because launch needs both; REVIEW.md clean.

## 3. Plan
```mermaid
flowchart TD
  S0["<b>● W0: Album-service support</b><br/><i>sim_bench/public_api (spec-120): error codes, re-sign upload, trip name, save download, limits read, deleted list, consent withdraw, delete for good</i>"] --> C0{{"check R3 R4 R14"}}
  C0 --> S1["<b>◐ W1: Skeleton, sign-in, safety, recorded feed, tester app</b><br/><i>web/ (new): proxy, lib/api, lib/feed, lib/recorded, lib/copy, stub; tests.yml; public.yaml; r2_cors; Vercel tester project</i>"] --> C1{{"check R1 R3 R14 (+ v0 screens of R6 R7 R8 R10 R15)"}}
  C1 --> S2["<b>◐ W2: Public pages, consent, examples</b><br/><i>web/app/page, how, privacy, terms, welcome, showcase/[slug], lib/showcase, lib/consent; legal drafts</i>"] --> C2{{"check R2 R13"}}
  C2 --> S3["<b>◐ W3: Upload and progress</b><br/><i>web/app/upload, lib/uploader, lib/poller, lib/states</i>"] --> C3{{"check R4 R5"}}
  C3 --> S4["<b>○ W4: Albums, album mode, photo, left out</b><br/><i>web/app/albums, components/*, lib/links</i>"] --> C4{{"check R6 R7 R8 R9"}}
  C4 --> S5["<b>◐ W5: People, actions, account</b><br/><i>components/PeopleGrid, ConfirmDialog; app/account</i>"] --> C5{{"check R10 R11 R12"}}
  C5 --> S6["<b>○ W6: Phone, dark, access, friends' trial</b><br/><i>web/tests/e2e; production</i>"] --> C6{{"check R15"}}
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S0 done
  class S1,S2,S3,S4,S5,S6 todo
  class C0,C1,C2,C3,C4,C5,C6 check
```

## 4. Class diagram
```mermaid
classDiagram
  direction TB
  class AlbumFeed {
    <<interface>>
    ✚ me() Me
    ✚ albums() Album[]
    ✚ album(id) Album
    ✚ photos(id, best) Photos
    ✚ people(id) Person[]
    ✚ renamePerson(id, pid, name) Person[]
    ✚ saveLink(id, photo) string
  }
  class RecordedFeed {
    ✚ root: string
    ✚ trips() Trip[]
    ✚ body(trip, file) json
  }
  class LinkSigner {
    ✚ sign(key, download) string
  }
  class ApiClient {
    ✚ token: () => Promise~string~
    ✚ me() Me
    ✚ limits() Limits
    ✚ albums(deleted) Album[]
    ✚ album(id) Album
    ✚ photos(id, best) Photo[]
    ✚ people(id) Person[]
    ✚ renamePerson(id, pid, name) void
    ✚ mergePeople(id, into, others) void
    ✚ notAPerson(id, pid) void
    ✚ rerun(id, style) Job
    ✚ deleteAlbum(id) void
    ✚ restoreAlbum(id) void
    ✚ setConsent(on) void
    ✚ createUpload(files, name) Upload
    ✚ resign(uploadId, missing) Links
    ✚ completeUpload(uploadId) Job
    ✚ saveLink(id, photo) string
    ✚ report(photo, reason, contact) void
    ✚ deleteForGood(id) void
    ✚ deleteAccount() void
  }
  class ApiError {
    ✚ status: number
    ✚ code: string
    ✚ resetsOn: Date
  }
  class UploadSession {
    ✚ uploadId: string
    ✚ sent: Set~number~
    ✚ save() void
    ✚ resume() void
  }
  class Uploader {
    ✚ check(files, limits) Checked
    ✚ send(session, files, onProgress) void
    ✚ parallel: number
    ✚ retries: number
  }
  class ProgressPoller {
    ✚ start(id, onChange) void
    ✚ stop() void
    ✚ nextDelay(unchanged) number
  }
  class StateWords {
    ✚ label(state) string
  }
  class LinkRefresher {
    ✚ expiresAt: Date
    ✚ due(now) boolean
    ✚ refetch() void
  }
  class ShowcaseSource {
    ✚ album(slug) Album
  }
  class SiteCopy {
    ✚ forError(err) string
    ✚ forRefusal(reason) string
  }
  class AlbumPage {
    <<page>>
  }
  class UploadPage {
    <<page>>
  }
  class ShowcasePage {
    <<page>>
  }
  class PublicAPI {
    <<API>>
    GET /v1/me
    POST /v1/uploads
    GET /v1/albums/id
    GET /v1/albums/id/photos
  }
  UploadPage --> Uploader
  UploadPage --> ProgressPoller
  Uploader --> UploadSession
  ProgressPoller --> StateWords
  AlbumPage --> LinkRefresher
  ShowcasePage --> ShowcaseSource
  Uploader --> ApiClient
  ProgressPoller --> ApiClient
  ApiClient --> ApiError
  ApiClient ..|> AlbumFeed
  RecordedFeed ..|> AlbumFeed
  RecordedFeed --> LinkSigner
  AlbumPage --> AlbumFeed
  ApiError --> SiteCopy
  ApiClient --> PublicAPI
  style ApiClient fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AlbumFeed fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style RecordedFeed fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style LinkSigner fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ApiError fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style UploadSession fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style Uploader fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ProgressPoller fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style StateWords fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style LinkRefresher fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ShowcaseSource fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SiteCopy fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AlbumPage fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style UploadPage fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ShowcasePage fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PublicAPI fill:#EEEEEE,stroke:#888888
```

## 5. New files
| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `web/package.json`, `web/next.config.ts`, `web/tsconfig.json` | — | the Next.js app, pinned versions, security headers, image service off for storage | — | — | ● |
| `web/proxy.ts` | Clerk proxy (Next 16's name for middleware) | signed-in routes need a session; public pages and examples never do; v0 built (W1); passes through when the build has no Clerk key (the tester app, guarded by Vercel's login) | — | public route list | ● |
| `web/lib/feed.ts` | `AlbumFeed` | the one interface pages read albums through; `feedFromEnv()` picks the live client or the recorded feed by `ALBUMIFY_FEED` | `me`, `albums`, `album`, `photos`, `people`, `renamePerson`, `saveLink` | — | ● |
| `web/lib/recorded.ts` | `RecordedFeed` | answers `AlbumFeed` from the recorded bodies (`api/albums.json`, `<trip>/api/*.json`); missing trips skipped; renames held in memory; links resolved by a `LinkSigner` | `trips`, `body` + the feed methods | `root` | ● |
| `web/lib/signer.ts` | `LinkSigner` | recorded image links: a local route in dev and tests, short-lived signed links to a private R2 prefix on the tester app | `sign` | — | ● |
| `web/scripts/predeploy.mjs` | — | copies the recorded bodies into `web/.tester-data/` (git-ignored), uploads the images once to the private R2 prefix, sets the R2 variables on the Vercel project without printing them | `main` | — | ● |
| `web/eslint.config.mjs` | — | TypeScript lint with a complexity limit of 10 per function | — | — | ● |
| `web/lib/api.ts` | `ApiClient`, `ApiError` | v0: the read routes + rename + save link (W1); the rest land with W3-W5. One method per album-service route with a fresh Clerk token; errors carry status and machine code | `me`, `limits`, `albums`, `album`, `photos`, `people`, `renamePerson`, `mergePeople`, `notAPerson`, `rerun`, `deleteAlbum`, `restoreAlbum`, `deleteForGood`, `deleteAccount`, `setConsent`, `createUpload`, `resign`, `completeUpload`, `saveLink`, `report` | `token`, `status`, `code`, `resetsOn` | ● |
| `web/lib/uploader.ts` | `Uploader`, `UploadSession` | check files against the service's limits, send several at a time, retry; remember progress in the browser and resume with new links | `check`, `send`, `save`, `resume` | `parallel`, `retries`, `uploadId`, `sent` | ● |
| `web/lib/poller.ts`, `web/lib/states.ts` | `ProgressPoller`, `StateWords` | ask for an album's state on the fixed schedule; plain words for each state | `start`, `stop`, `nextDelay`, `label` | — | ● |
| `web/lib/links.ts` | `LinkRefresher` | fetch photo links again before `links_expire_at` | `due`, `refetch` | `expiresAt` | ○ |
| `web/lib/showcase.ts` | `ShowcaseSource` | example albums from their own folder, picks only; imports no feed, client or session (W2) | `list`, `album`, `showcaseFromEnv` | `root`, `slugs`, `standIn` | ● |
| `web/lib/copy.ts`, `web/wording/en.json` | `SiteCopy` | v0: `t`, `forError` (W1); `forRefusal` with W3. Every screen word, one file; words for each error code and refusal | `forError`, `forRefusal` | — | ● |
| `web/app/page.tsx` | page | landing: 3 steps, example albums, the way in (W2) | — | — | ● |
| `web/app/how/page.tsx`, `web/app/privacy/page.tsx`, `web/app/terms/page.tsx` | pages | how it works, privacy, beta terms; legal texts under a draft banner until approved (W2) | — | — | ● |
| `web/app/welcome/page.tsx` + `actions.ts`, `web/lib/consent.ts`, `web/lib/consent_gate.ts`, `web/app/account/actions.ts` | `ConsentDesk` (feed) | the consent screen (face grouping + beta terms), the gate on Albums / Upload, withdraw on Account (W2, R3) | `agree`, `withdrawFaces`, `needsConsent`, `requireConsent` | — | ● |
| `web/lib/docs.ts`, `web/components/{Doc,LegalPage,DraftBanner,SiteFooter}.tsx`, `web/scripts/legal_words.mjs`, `web/scripts/legal_review.mjs` | `LegalDoc` | legal drafts (`specs/122-public-website/legal/*.md`) copied into the words file; the banner; the footer on every page; the owner's review page (W2) | `legalDoc`, `approvedOn`, `parseDraft`, `withLegal`, `reviewMd` | — | ● |
| `web/app/showcase/[slug]/page.tsx` | `ShowcasePage` | an example album, read-only, signed out (W2) | — | — | ● |
| `web/app/albums/page.tsx`, `web/app/albums/[id]/page.tsx` | `AlbumPage` | v0 (W1, recorded albums): albums list, album mode, left out, people; W3-W5 add progress, delete, developer. Albums list; one album in album mode: progress while it runs, then picks, left out, people, developer | — | — | ● |
| `web/app/upload/page.tsx` | `UploadPage` | choose photos, cost, send, resume, hand over to progress | — | — | ● |
| `web/app/account/page.tsx` | page | usage meters, developer switch, face grouping as recorded, sign out (W5 basics); "delete my account" and withdrawing face grouping come with their W0 routes (R12 stays ◐) | — | — | ● |
| `web/lib/upload_run.ts` | `UploadRun` | one upload from picked files to the album: sending starts once files pass the checks (nothing counts until complete), paused / resume / cancel, trip name from the photos' dates; framework-free (W3) | `choose`, `rename`, `retry`, `cancel`, `startOver` | `state` | ● |
| `web/lib/transport.ts` | `HttpTransport`, `SimulatedTransport` | a real PUT with the signed content type (byte progress), or the tester build's pretend send (photos stay on the device) (W3) | `put` | — | ● |
| `web/lib/simulator.ts`, `web/lib/shelf.ts` | `UploadSimulator`, `DeletionLedger` | the recorded feed's writes in memory: an upload played queued to done into an album; delete / restore / delete for good with the service's rules (busy, 30 days, too late) (W3, W5) | `createUpload`, `resign`, `completeUpload`, `album`; `delete`, `restore`, `deleteForGood`, `listDeleted` | — | ● |
| `web/lib/numbers.ts` | — | usage line, cost line, dates, sizes, waits: the same numbers on every screen (R12) | `usageLine`, `costLine`, `formatDay`, `size`, `minutes` | — | ● |
| `web/contract/openapi.json`, `web/contract/limits.json`, `scripts/export_web_contract.py` | — | the album service's OpenAPI and upload limits, generated; `--check` in `tests/public_api/test_web_contract.py`; `web/tests/unit/contract.test.ts` checks the client against them (T1.3, part) | `main`, `render`, `stale` | — | ● |
| `web/components/upload/*`, `AlbumProgress.tsx`, `AlbumMenu.tsx`, `DeleteDialog.tsx`, `DeletedShelf.tsx`, `Snackbar.tsx`, `NewAlbum.tsx`, `DevSwitch.tsx` | components | upload screen (ticket, picker, resume), progress itinerary, album menu, the one delete dialog (typed name for "for good"), Deleted shelf, Undo line, picker / page-wide drop on Albums, developer switch (W3-W5) | — | — | ● |
| `web/app/tester/reset/route.ts` | route | tester build only: Start over clears the recorded feed's memory (404 on the live feed) | `POST` | — | ● |
| `web/components/PhotoGrid.tsx`, `Lightbox.tsx`, `BestSizeSwitch.tsx`, `AlbumHeader.tsx`, `PeopleGrid.tsx`, `ConfirmDialog.tsx` | components | the album's building blocks, phone first | — | — | ○ |
| `web/tests/stub/` | stub album service | answers every route from fixed data for the Playwright tests | — | — | ○ |
| `sim_bench/public_api/errors.py` | `Refusal`, `CODES` | (W0) every error answer with a machine code; the closed code list the site's words cover (`web/contract/errors.json`); the services' refusals as HTTP answers in one place | `install_error_codes`, `answers`, `album_answers`, `deletes`, `report_answers`, `found`, `code_for_status` | `code` | ● |
| `sim_bench/public_api/upload_links.py` | `UploadLinks`, `Resigned` | (W0) new signed links for the files of an upload not sent yet, by index | `resign` | `expires_at`, `files` | ● |
| `scripts/invite.py` | — | the owner adds or removes an invited email (calls `AccountRepo.invite`) | `main` | — | ○ |
| `scripts/check_web_secrets.py` | — | fails CI if a secret key or a credentialed address appears in `web/` | `main` | — | ○ |

## 6. Modified files
| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `sim_bench/public_api/app.py`, `schemas.py` | routes, error bodies | errors are free text; 403 has two meanings; PATCH allowed from browsers, DELETE not yet (spec-120 T6.9 adds it) | a machine `code` on every error; `GET /v1/me` returns the limits; `GET /v1/albums?deleted=1` returns deleted albums with `deleted_at` (the one read that does not skip them, amends T6.8); `DELETE /v1/me/consent`; resign, purge and save routes; `name` at complete (W0) | R3 R4 R6 R14 | ● |
| `sim_bench/public_api/uploads.py` | `UploadService` | links signed once, 180 min; no trip name; missing files listed by name | resign in `UploadLinks` (new file) for the missing files, listed by index; optional `name` at complete; every refusal carries its code (W0) | R4 | ● |
| `sim_bench/public_api/accounts.py`, `sim_bench/control/models.py` | `AccountRepo`, `Account`, `ContentReport` | consent records face grouping only | ✚ `Account.terms_accepted_at` (added by `_add_missing_columns`, then on Neon), recorded with consent; withdraw face grouping; ✚ `ContentReport.contact` (W0) | R3 | ● |
| `sim_bench/public_api/limits.py` | `QuotaGuard.used_this_month`, `upload_limits` | counts every completed upload | joins the album's job and leaves out failed ones: any failure after the upload counts as ours; the upload limits the site checks in one place (W0) | R4 | ● |
| `sim_bench/storage/object_store.py` | `presigned_get` | a link that opens in the browser | ✚ an option for a link that downloads as a file, for Save (W0) | R8 | ● |
| `sim_bench/public_api/album_repo.py` | `PublicAlbumRepo` | photo links open in the browser; people pictures have no expiry time | a download link for "Save photo" (`save_key`); `links_expire_at` on people too (W0) | R8 R10 | ● |
| `sim_bench/public_api/deleter.py` | `AlbumDeleter` | deleted albums are purged 30 days later | ✚ `purge_album`: "delete for good now" (W0, review F7) | R11 | ● |
| `configs/public.yaml` | `site_origins` | empty: no browser can call the service | the production and staging addresses | R1 | ○ |
| `scripts/r2_cors.py` | storage rule | the preview pattern is dropped (storage takes no patterns) | production and staging addresses, so uploads work from both | R1 R4 | ○ |
| `.github/workflows/tests.yml` | CI | Python tests only | + `web/` type check, unit tests, Playwright against the stub, accessibility check, `check_web_secrets.py` | R1 R15 | ○ |
| `scripts/check_no_photos.py` | photo guard | checks the Python repo | also `web/public/` and `web/tests/` fixtures | R13 | ○ |
| `.gitignore` | — | Python and data | + `web/node_modules/`, `web/.next/`, Playwright output | R1 | ○ |

**Also needed from spec-120 before W4-W5:** people edits and re-run (W6b, built, in review), delete / restore and `DELETE /v1/me` (W6c, T6.8-T6.9), the report route (T7.2, with a new optional contact column on `ContentReport`, added in W0), the Best N ranking and reasons (spec-118 slice), face pictures that load (mock gap G4), the people on each picked photo (G2) and blurry photos in Left out (G5). W0's ~3 days are counted here, not in spec-120's budget; spec-120 tasks.md gets matching rows.

## Owner decisions
| Decision | Status |
|---|---|
| 3 albums and 3,000 photos a month; 1,000 photos, 25 MB each, 6 GB an upload | approved 2026-11-22 |
| Developer view for anyone; small people groups shown | approved 2026-12-05 |
| Launch edits: rename, merge, "not a person"; re-run within 7 days, uses an album; Best 5-50, default 30; delete keeps a 30-day copy | approved 2026-12-19 |
| High-quality photo view; save and share at launch | approved 2026-12-20 |
| Album wording to the team; AI wording after launch | approved 2026-12-27 |

| Open decision | Options | Our pick | Cost | Decide by |
|---|---|---|---|---|
| Domain name | a short `.app` or `.photos` name, or a `.com` with a prefix (availability to check) | a short `.app` name | about $15-20 a year | 15 Feb 2027 (staging runs on a free address until then) |
| Which trips are the examples | Slovakia26 (715 photos, about 4 people, owner reviewed every pick), Germany (797), Austria 24 (474), Budapest 2025 (122 photos, 8 people groups) | Slovakia26, plus one of Germany or Austria once we know who is in it | none | 19 Jan 2027 |
| How people in the examples agree | ask each person; blur faces of anyone not asked; only trips without people | ask the friends and family in them, blur anyone else | an evening of messages | 19 Jan 2027 |
| Privacy and terms text | our draft; our draft plus a lawyer's check; our draft for the invite-only beta, a lawyer before opening to everyone | our draft now, a lawyer before opening to everyone (**draft ready 2027-01-02**: [legal/review.html](legal/review.html), 8 choices) | a lawyer's fee later, not now | 19 Jan 2027 |

**Timeline (likely):** people edits and delete/restore finish ~5 Jan, the website W0-W6 runs ~5 Jan to ~16 Feb, share links ~5 days, then about 3 weeks of hardening (odd uploads, a 1,000-photo run, security and load checks, the friends' trial): **launch likely around 17-23 March 2027** (range late Feb to April). It moved from late Feb because round 1 found missing work: upload resume, the test stub, security, examples, privacy text and the friends' trial.

## Team decisions, risks, non-goals
- **Google sign-in (spec-124, 2026-12-28):** R1's sign-in test also runs the spec-124 judge (`GoogleSignInProbe.judge`) on the site's own Google button: account picker shown, Albumify's own Google client, basic scopes only. See [spec-124](../124-google-sign-in/spec.html).
- **Amendment 2027-01-01 (owner decisions 30, 34, 39):** the mock is this website running on recorded albums (`RecordedFeed`); Google Photos is the floor, so the `mock_v7_gaps.md` fixes (Save photo, swipe, swipe down to close, sticky album frame, 3-column phone grid, face strip, 44 px) are built in W1's v0 screens, not later; the tester app deploys after each checked build, only behind Vercel's login, and never goes public without the owner. Clerk code stays; a build without Clerk keys skips sign-in.
- **Team decisions:** page map (`/`, sign-in, welcome, `/albums`, `/upload`, `/albums/[id]`, `/account`, `/showcase/[slug]`, `/how`, `/privacy`); Clerk's own sign-in screens; English only; trip name optional; invites stay in the album service's list, added by the owner with a script; a failed album caused by our side does not count toward the month (a deleted one still does, per the owner); Vercel's free plan while the beta is free; "Report this photo" on examples and the user's own albums; the site's own words for every error, so the service's developer messages are never shown.
- **Risks:** one developer for 23 / 31 / 40 days, plus 4-6 for share links, is the longest block; real checks wait for the cloud quota (~31 Dec); phone uploads of 3-5 GB take 20-40 min at home speeds.
- **Non-goals at launch:** payments, other languages, an app, the Adjust drawer, add back / remove from album, split / move / undo, AI wording. Save Best N and share links are their own plan but ship at launch.
