# spec-123 — Share links
**Status:** Implemented 2027-01-02 on `lane/123-share-links` (awaiting merge; REVIEW.md 0 high findings) · **Created:** 2027-01-02 · **Roadmap:** Stage C, launch (roadmap decision 18) · **Needed by:** [spec-122](../122-public-website/spec.html) Definition of done · **Over:** [spec-120](../120-public-api-accounts/spec.html) (the album service)

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective
An album's owner makes one link that family opens without an account: the album's Best N (minus photos the owner hid), nothing else; the owner can change it or turn it off at once.
Launch needs it (decision 18, 2026-12-20; spec-122's Definition of done). It reverses spec-120's "no sharing links" and turns the privacy draft's sharing promise into fact.
Google Photos is the floor (decision 34): sharing the Best 30 takes 2 taps from the album, Google's "share album link" 3.

## 2. Requirements
**Words used here:** *token* = the random secret in a link · *owner* = the signed-in user whose album it is · *viewer* = anyone who opens the link · *album service* = the public API (spec-120) · *tester build* = the website on recorded albums (spec-122 decision 30).

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● done | One link per album, made, changed and turned off only by its owner: `GET / PUT / DELETE /v1/albums/{id}/share`; a token of 192 random bits; Best 5/10/20/30/50, optional expiry (7 / 30 / 90 days), people off, hidden photos; only a finished album (409 while being made or failed; 409 for a deleted account) | `tests/public_api/test_share_links.py::ut_OwnerRoutes` |
| R2 | ● done | Opening needs no account: `POST /v1/shared/album {token}` answers the album name and the Best N picks minus hidden ones (reason, moment, date, signed links) and nothing else: no album id, owner, photo file names, Left out, counts of the rest, people names (unless on) or developer data | `test_share_links.py::ut_SharedView` (a whitelist of every field in the answer) |
| R3 | ● done | Isolation: a token reaches only its own album; another account cannot read, change or turn off the link (404, as for any album of someone else) | `test_share_links.py::ut_Isolation` |
| R4 | ● done | A link ends at once when turned off, when it expires, when the album or the account is deleted (restoring does not bring it back) or removed for good; every ended, unknown or malformed link gives the same answer (404 `link_off`) | `test_share_links.py::ut_LinkEnds` |
| R5 | ● done | People are off by default; when the owner turns them on, only the people the owner named who are in the shared photos are shown, each with a face picture taken from a shared photo; unnamed groups never | `test_share_links.py::ut_SharedPeople` |
| R6 | ● done | Limits: each link at most `share_reads_per_window` opens a minute (429 after); each caller at most `share_misses_per_window` unknown tokens a minute (429, same shape whether a token exists or not) | `tests/public_api/test_share_links.py::ut_RateLimit`, `tests/public_api/test_rate_limit.py` |
| R7 | ● done | Not indexed, not cached, no referrer: every share answer (album service and website) says `X-Robots-Tag: noindex, nofollow`, `Cache-Control: no-store`, `Referrer-Policy: no-referrer`; the page carries `robots: noindex`; the token sits after `#` in the link, so it never reaches a server's request log | `test_share_links.py::ut_Headers`, `web/tests/e2e/share.spec.ts::viewer` |
| R8 | ● done | Photos through short-lived signed links (`share_link_minutes`, 30); a viewer saves a photo as a file named by its date, never by its file name | `test_share_links.py::ut_SharedSave` |
| R9 | ● done | Telemetry through `log_boundary`: each share route logs start, end, error and an id; a link is named by a token tag (first 8 hex of its SHA-256), never the token or a photo's file name | `test_share_links.py::ut_ShareLogs` (caplog over every route) |
| R10 | ● done | Owner screen: Share in the album header opens the share page for the Best N on screen; "Create link and copy" makes and copies it; size, expiry and people change in place; tap a photo to hide it from the link; "Turn off link" asks once | `web/tests/e2e/share.spec.ts::owner` (390 and 1400 px) |
| R11 | ● done | Viewer page `/s#<token>` opens signed out on phone and desktop: album name, photos by day and moment, the photo view (swipe, arrows, Esc), Save photo; an ended link says so in one line with no detail | `web/tests/e2e/share.spec.ts::viewer` (390 and 1400 px) |
| R12 | ● done | Sealed like the examples: the share source and the viewer page reach no album feed, no signed-in client and no session; `/s` is a public route | `web/tests/unit/shared.test.ts`, `web/tests/unit/proxy.test.ts` |
| R13 | ● done | Taps: "share the Best 30" (task T13) 2 on phone and desktop against Google's 3 | `web/tests/e2e/taps.spec.ts::T13` |
| R14 | ● done | Words: every share screen word in `web/wording/en.json`, the new `link_off` code has site words; the privacy draft and its facts say what a link shows, to whom, and how it ends (still a draft); How it works and Account no longer say sharing is missing | `web/tests/unit/copy.test.ts`, `web/tests/unit/legal.test.ts` |
| R15 | ● done | Contract: the OpenAPI and error-code copies in `web/contract/` regenerated; the web client's share routes match them | `tests/public_api/test_web_contract.py`, `web/tests/unit/contract.test.ts` |

**Definition of done:** R1-R15 checked; review gate v2 0 FAIL; `tests/public_api` and `tests/serving` green; web `npm test` and Playwright green; REVIEW.md clean. Deploy after merge (owner).

## 3. Plan
```mermaid
flowchart TD
  S1["<b>● W1: Link table and service</b><br/><i>control/models.py ShareLink; public_api/shares.py (new); limits.py + public.yaml; deleter.py</i>"] --> C1{{"check R1 R3 R4"}}
  C1 --> S2["<b>● W2: Shared view, limits, routes</b><br/><i>public_api/shared_view.py, share_routes.py, share_schemas.py (new); utils/rate_limit.py (new); errors.py; app.py</i>"] --> C2{{"check R2 R5 R6 R7 R8 R9"}}
  C2 --> S3["<b>● W3: Contract and web client</b><br/><i>scripts/export_web_contract.py output; web/lib/types, feed, api, recorded, share_registry (new)</i>"] --> C3{{"check R15"}}
  C3 --> S4["<b>● W4: Owner share page</b><br/><i>web/app/albums/[id]/share (new), components/SharePanel (new), album page header</i>"] --> C4{{"check R10 R13"}}
  C4 --> S5["<b>● W5: Viewer page, sealed source</b><br/><i>web/lib/shared.ts, app/s (new), components/SharedAlbum (new); PhotoView, MomentGrid; proxy; next.config</i>"] --> C5{{"check R11 R12"}}
  C5 --> S6["<b>● W6: Words, privacy draft, review</b><br/><i>wording/en.json; specs/122 legal privacy.md + facts.md; google_photos_study tasks.md T13; REVIEW.md</i>"] --> C6{{"check R14"}}
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S1,S2,S3,S4,S5,S6 done
  class C1,C2,C3,C4,C5,C6 check
```

## 4. Class diagram
```mermaid
classDiagram
  direction TB
  class ShareLink {
    ✚ job_id: str
    ✚ token: str
    ✚ best: int
    ✚ hidden: list
    ✚ people: bool
    ✚ created_at: datetime
    ✚ expires_at: datetime
  }
  class ShareLinks {
    ✚ get(account_id, job_id) ShareState
    ✚ put(account, job_id, settings) ShareState
    ✚ revoke(account_id, job_id) bool
    ✚ resolve(token) ShareTarget
  }
  class SharedAlbumReader {
    ✚ calc(target) SharedAlbumView
  }
  class RateLimiter {
    ✚ allow(key) bool
    ✚ limit: int
    ✚ window_s: float
  }
  class PublicAlbumRepo {
    photos(account_id, job_id, best) PhotosView
    save_key(account_id, job_id, photo_id) str
  }
  class AlbumDeleter {
    ✎ delete_album(account_id, job_id) datetime
    ✎ delete_account(account_id) datetime
  }
  class Limits {
    ✚ share_link_minutes: int
    ✚ share_expiry_days: tuple
    ✚ share_reads_per_window: int
    ✚ share_misses_per_window: int
  }
  class ShareRoutes {
    <<API>>
    GET PUT DELETE /v1/albums/id/share
    POST /v1/shared/album
    POST /v1/shared/save
  }
  class ShareDesk {
    <<interface>>
    ✚ share(id) ShareLink
    ✚ setShare(id, settings) ShareLink
    ✚ stopSharing(id) void
  }
  class SharedSource {
    ✚ album(token) SharedAlbum
    ✚ saveLink(token, n) string
  }
  class SharePage {
    <<page>>
  }
  class SharedPage {
    <<page>>
  }
  ShareRoutes --> ShareLinks
  ShareRoutes --> SharedAlbumReader
  ShareRoutes --> RateLimiter
  SharedAlbumReader --> PublicAlbumRepo
  ShareLinks --> ShareLink
  AlbumDeleter --> ShareLink
  ShareLinks --> Limits
  SharePage --> ShareDesk
  SharedPage --> SharedSource
  SharedSource --> ShareRoutes
  style ShareLink fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ShareLinks fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SharedAlbumReader fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style RateLimiter fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ShareRoutes fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ShareDesk fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SharedSource fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SharePage fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style SharedPage fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AlbumDeleter fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style Limits fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style PublicAlbumRepo fill:#EEEEEE,stroke:#888888
```

## 5. New files
| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `sim_bench/public_api/shares.py` | `ShareLinks`, `ShareSettings`, `ShareState`, `ShareTarget`, `ShareRefused` | the owner's link: make (new token), change, turn off; resolve a token to its album (ended, expired, deleted = none); `token_tag` for logs | `get`, `put`, `revoke`, `resolve`, `token_tag`, `new_token` | `best`, `expires_in_days`, `people`, `hidden` | ● |
| `sim_bench/public_api/shared_view.py` | `SharedAlbumReader`, `SharedAlbumView`, `SharedPhotoView`, `SharedPersonView` | what a link shows: Best N picks minus hidden, renumbered; named people in the shown photos only | `calc` | `photos`, `people` | ● |
| `sim_bench/public_api/share_routes.py` | — | the five share routes, each inside `log_boundary`; the no-index / no-store headers; rate limits | `share_router` | — | ● |
| `sim_bench/public_api/share_schemas.py` | `ShareIn`, `ShareOut`, `SharedOpenIn`, `SharedSaveIn`, `SharedPhotoOut`, `SharedPersonOut`, `SharedAlbumOut` | what the share routes take and answer (the viewer's answer is a closed whitelist) | `of` | — | ● |
| `sim_bench/utils/rate_limit.py` | `RateLimiter` | a sliding window per key, in memory, domain-free | `allow` | `limit`, `window_s` | ● |
| `web/lib/shared.ts` | `SharedSource` | the viewer's sealed source: the album service without a sign-in token (live), or the tester's registry over the recorded files | `album`, `saveLink`, `sharedFromEnv` | — | ● |
| `web/lib/share_registry.ts` | `ShareRegistry` | the tester build's links in memory (token -> trip, size, hidden, people), shared by the recorded feed and the sealed source | `put`, `get`, `byAlbum`, `drop`, `clear` | — | ● |
| `web/app/albums/[id]/share/page.tsx`, `actions.ts` | `SharePage` | the owner's share page and its server actions (make / change / turn off) | `saveShare`, `stopShare` | — | ● |
| `web/components/SharePanel.tsx` | component | the link, Create and copy, Send, size / expiry / people, hide photos, Turn off (asks once) | — | — | ● |
| `web/app/s/page.tsx`, `web/app/s/open/route.ts`, `web/app/s/save/route.ts`, `web/app/s/share_answer.ts` | `SharedPage` | the viewer's page (reads the token after `#`) and its two server routes (album, save link), one answer shape (no-store, noindex, `link_off`) | `POST`, `answer`, `tokenOf`, `shareRead` | — | ● |
| `web/components/SharedAlbum.tsx` | component | the viewer: loads the album for the token, moments grid, photo view, ended-link line | — | — | ● |

## 6. Modified files
| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `sim_bench/control/models.py` | `ShareLink` | no sharing | ✚ table `share_links` (job id key, cascade on the job; unique token) | R1 R4 | ● |
| `sim_bench/public_api/deleter.py` | `AlbumDeleter.delete_album`, `delete_account` | hide the album / the account's albums | also remove their links in the same transaction (a restore never revives one) | R4 | ● |
| `sim_bench/public_api/limits.py`, `configs/public.yaml` | `Limits` | no share values | ✚ `share_link_minutes` 30, `share_expiry_days` [7, 30, 90], `share_reads_per_window` 120, `share_misses_per_window` 20, `share_window_s` 60 | R1 R6 R8 | ● |
| `sim_bench/public_api/errors.py` | `CODES`, `share_answers` | no share codes | ✚ `link_off` (404); share refusals as answers | R4 R14 | ● |
| `sim_bench/public_api/app.py` | `create_app` | 24 routes | + the share router; `PUT` allowed from the site | R1 R2 R3 R5 R9 | ● |
| `web/contract/openapi.json`, `web/contract/errors.json` | contract | no share routes | regenerated by `scripts/export_web_contract.py` | R15 | ● |
| `web/lib/types.ts`, `web/lib/feed.ts`, `web/lib/api.ts`, `web/lib/recorded.ts` | `ShareDesk`, `ApiClient`, `RecordedFeed` | no sharing | ✚ `ShareDesk` in `Feed`; the client's three share calls; the tester's links in `ShareRegistry` (Start over and deleting an album drop them) | R10 R15 | ● |
| `web/components/PhotoView.tsx`, `web/components/MomentGrid.tsx` | `PhotoView`, `MomentGrid` | save link fixed to the owner's album route | an optional `onSave` (the viewer saves through `/s/save`); the owner's link unchanged | R11 | ● |
| `web/app/albums/[id]/page.tsx` | album page | Save Best N and the menu in the header | + Share (to the share page for the size on screen) | R10 | ● |
| `web/proxy.ts`, `web/next.config.ts`, `web/lib/headers.ts` | `PUBLIC_ROUTES`, `shareHeaders` | no `/s` | `/s`, `/s/(.*)` public; `/s` answers no-index, no-store | R7 R12 | ● |
| `web/wording/en.json`, `web/components/Icon.tsx`, `web/app/globals.css` | words, icons, styles | How it works: "sharing comes later"; landing: "your albums are private" | share words, `errors.link_off`, How it works and landing say what a link does; share / link icons; share page and viewer styles | R14 | ● |
| `specs/122-public-website/legal/privacy.md`, `facts.md`, `review.md` | draft | "Sharing is coming" | what a link shows and ends (F31 rewritten, F36-F39 new); the owner's review page regenerated | R14 | ● |
| `docs/project/ux/google_photos_study/tasks.md` | task list | T1-T12 | + T13 "share the Best 30" with Google's baseline | R13 | ● |
| `docs/architecture/db_schemas.html`, `docs/architecture/classes.html` | docs | no share table | the table and the new classes | R1 | ● |

## Decisions, risks, non-goals
- **Token in the fragment (`/s#token`):** browsers never send what follows `#`, so no request log (Vercel, Modal, ours) holds a token; the page reads it and posts it to its own server route, which asks the album service with the token in the body. Link previews in chat apps show the site, not the album (no name leaks to a preview bot).
- **Revoking = deleting the row:** a turned-off link is gone; turning sharing on again makes a new token, so the old link stays dead. Changing size, expiry, people or hidden keeps the token.
- **Hidden photos are not replaced:** Best 30 with 2 hidden shows 28, so the owner sees exactly what family gets.
- **Rate limits are per process** (in memory): Modal may run more than one container, so the real ceiling is a small multiple; enough for the beta, a shared store only if abuse shows up.
- **Risk: file names in image addresses.** The signed R2 link's path holds the copy's key (`jobs/<album id>/view/<photo>.jpg`): the album's random id and the photo's file name; the answer itself names neither. Fix = copies under random names (owner choice C5).
- **Expiry kept on change:** a PUT without `expires_in_days` keeps the link's end, so changing the size or hiding a photo never moves it.
- **Non-goals:** more than one link per album, links to one photo, viewers adding photos or comments, a list of who opened a link, password links, sharing people pages.
