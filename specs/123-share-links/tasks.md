# Tasks: Share links (123)
**Status:** Implemented 2027-01-02 on `lane/123-share-links` (awaiting merge; REVIEW.md 0 high findings) · [spec](spec.html) · [updates](updates.html) · Roadmap: [Stage C, launch](../../ROADMAP.html)

## Design Notes
- **D1 One row per album** (`share_links`, key `job_id`, FK to `jobs` with `ON DELETE CASCADE`): one link per album by construction; a purge removes it with the job.
- **D2 Token:** `secrets.token_urlsafe(24)` = 192 bits, 32 URL-safe characters; stored as is (the owner must be able to copy it again, as in Google Photos), unique index. Logs name a link by `token_tag` = first 8 hex of SHA-256. A token that does not look like one (length, alphabet) is refused before the database.
- **D3 Ended links look the same:** turned off, expired, unknown, malformed, album or account deleted, album not finished: all `404 link_off`. No oracle for guessing.
- **D4 The viewer's answer is built, not filtered:** `SharedAlbumOut` has only name, best, n_shown, expires_at, links_expire_at, photos (n, reason, scene, taken_at, display_url, view_url) and people (name, crop_url, n_photos). Photo file names, album ids and the owner never enter it.
- **D5 Token after `#`:** `/s#<token>`; the page reads `location.hash` and posts it to `/s/open` (its own server route), which posts it to the album service. No server sees a token in a URL.
- **D6 Rate limits** (`RateLimiter`, in memory per process): per token tag `share_reads_per_window` (120 / 60 s); per caller address `share_misses_per_window` (20 / 60 s) counted on misses only, so guessing is slowed and real links keep working.
- **D7 Tester build:** the recorded feed writes links into `ShareRegistry` (globalThis, like the feed itself); the sealed `SharedSource` reads the registry and the recorded files, never the feed.
- **D8 People on:** only people with a name the owner gave, in the shown photos, a face picture from a shown photo (core face first). Unnamed groups, small or not, never.

## Phase W1: Link table and service
- [x] T1.1 `ShareLink` in `sim_bench/control/models.py` (table `share_links`)
- [x] T1.2 `Limits` share fields + `configs/public.yaml`
- [x] T1.3 `sim_bench/public_api/shares.py`: `ShareLinks.get/put/revoke/resolve`, `token_tag`, `new_token`
- [x] T1.4 `AlbumDeleter.delete_album` / `delete_account` remove links
- [x] T1.5 Tests `tests/public_api/test_share_links.py::ut_OwnerRoutes, ut_Isolation, ut_LinkEnds` (R1 R3 R4)

**Checkpoint:** `pytest tests/public_api/test_share_links.py -k "Owner or Isolation or LinkEnds"`

## Phase W2: Shared view, limits, routes
- [x] T2.1 `sim_bench/utils/rate_limit.py` `RateLimiter` + `tests/public_api/test_rate_limit.py`
- [x] T2.2 `sim_bench/public_api/shared_view.py` `SharedAlbumReader.calc`
- [x] T2.3 `share_schemas.py`, `share_routes.py`; `errors.py` `link_off`; `app.py` includes the router
- [x] T2.4 Tests `ut_SharedView, ut_SharedPeople, ut_RateLimit, ut_Headers, ut_SharedSave, ut_ShareLogs` (R2 R5-R9)

**Checkpoint:** `pytest tests/public_api/test_share_links.py tests/public_api/test_rate_limit.py tests/public_api/test_error_codes.py`

## Phase W3: Contract and web client
- [x] T3.1 `python -m scripts.export_web_contract` (openapi.json, errors.json)
- [x] T3.2 `web/lib/types.ts`, `feed.ts` (`ShareDesk`), `api.ts`, `share_registry.ts`, `recorded.ts`
- [x] T3.3 `web/tests/unit/contract.test.ts` covers the share routes; `web/tests/unit/shared.test.ts` (tester links) (R15)

**Checkpoint:** `pytest tests/public_api/test_web_contract.py`; `npm test`

## Phase W4: Owner share page
- [x] T4.1 `web/app/albums/[id]/share/page.tsx` + `actions.ts`, `web/components/SharePanel.tsx`
- [x] T4.2 Share in the album header (`web/app/albums/[id]/page.tsx`)
- [x] T4.3 `web/tests/e2e/share.spec.ts::owner`; `taps.spec.ts::T13` (R10 R13)

**Checkpoint:** `npx playwright test share taps -g "T13|owner"`

## Phase W5: Viewer page, sealed source
- [x] T5.1 `web/lib/shared.ts`, `web/app/s/page.tsx`, `/s/open`, `/s/save`, `web/components/SharedAlbum.tsx`
- [x] T5.2 `PhotoView` / `MomentGrid` take `onSave`; `proxy.ts` `/s(.*)`; `next.config.ts` headers for `/s`
- [x] T5.3 `web/tests/unit/shared.test.ts` (sealed), `proxy.test.ts`; `share.spec.ts::viewer` (R11 R12 R7)

**Checkpoint:** `npm test`; `npx playwright test share`

## Phase W6: Words, privacy draft, review
- [x] T6.1 `web/wording/en.json` share words, `errors.link_off`; How it works and Account lines
- [x] T6.2 `specs/122-public-website/legal/privacy.md` Sharing section, `facts.md` F31 + F36-F39; `node scripts/legal_words.mjs`
- [x] T6.3 `docs/project/ux/google_photos_study/tasks.md` T13; `docs/architecture/db_schemas.html`, `classes.html`
- [x] T6.4 Gates: `python -m scripts.review_gate --base origin/main`, `pytest tests/public_api tests/serving`, `npm test`, Playwright; `REVIEW.md` (R14)

**Checkpoint:** every gate green; REVIEW.md with the gate v2 scorecard.
