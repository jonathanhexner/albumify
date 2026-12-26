# spec-122 review, round 1: senior web engineer (2026-12-27)
Checked against `sim_bench/public_api/{app,schemas,uploads,limits,auth,accounts}.py`, `configs/public.yaml`, `scripts/r2_cors.py`, spec-120.

## High
| # | Finding | Fix |
|---|---|---|
| H1 | **Album state names are wrong.** API `AlbumOut.state` / `ProgressOut.state` = `queued, staging, running, loading, done, failed`; R5 says `queued, preparing, choosing, saving, ready, failed`. A poller that "stops at ready" never stops. | Add an API-state -> UI-label table to R5 (`staging`->preparing, `running`->choosing, `loading`->saving, `done`->ready) in a `lib/albumState.ts`; poller stops on `done`/`failed`. |
| H2 | **No resume after a stall.** Signed PUTs live 180 min and no route re-signs an existing upload; an iPhone tab suspended mid-upload (screen lock, app switch) loses the ticket. The 409 `missing` list is by file *name* (two `IMG_0001.JPG` from different folders are ambiguous). | Add to "Needed from spec-120": `POST /v1/uploads/{id}/urls` (re-sign missing files, by index/key) and `missing` by key. Site: persist ticket + done set in IndexedDB, Wake Lock while sending, "keep this screen on" copy, resume on `visibilitychange`, retry PUT on network/5xx with backoff, re-sign on 403. |
| H3 | **403 is ambiguous.** Waiting list and "consent first" are both 403 with free-text `detail`; `detail` is a string on some routes, an object on others. `SiteCopy.forStatus(code)` cannot tell them apart, and R14 ("no API words shown") forces string matching. | API: a machine `code` in every error body (`waitlisted`, `consent_required`, `quota_albums`, `quota_photos`, `spend_cap`, `too_many`, `too_big`, `bad_type`, `incomplete`, `not_ready`, `rerun_expired`). List it under "Needed from spec-120"; `forRefusal(code)`. |
| H4 | **Re-run route is a 500 today.** `app.py:172` calls `UploadService.rerun`, which does not exist in `uploads.py`. R11 depends on it. | Keep R11 blocked on spec-120 W6b; generate the test stub from the real OpenAPI plus a contract test so the stub cannot drift. |
| H5 | **Vercel previews cannot upload.** `r2_cors.py` drops `site_origin_regex` (bucket rules take no regex), so PUTs to R2 from preview deploys fail CORS. R1's "preview per branch" works for API calls, not for uploads. | Say it: real-upload checks run on a fixed staging origin listed in `site_origins`; add `scripts/r2_cors.py --apply` to the modified-files table and the W6 deploy checklist. |
| H6 | **Invite-list claim is wrong.** Decisions say "invite list kept in Clerk's dashboard"; the API checks its own `invites` table (`AccountRepo.invite`). Two lists will diverge. | Pick one and write it down: API table is the truth (owner command `invite <email>`), Clerk sign-up stays open and non-invited users see the waiting-list screen. |
| H7 | **Signed links leak; image cost.** Signed R2 URLs in `<img>`, Lightbox and "Save photo" leak via `Referer` and history; `next/image` on them caches signed URLs and burns Vercel image-optimisation quota. Cross-origin `<a download>` is ignored by browsers. | `Referrer-Policy: no-referrer` site-wide, `images.unoptimized` for R2, no URLs in analytics. Save photo needs `response-content-disposition` on the signed URL (API work, not listed) or fetch->blob via R2 CORS GET. |

## Medium
| # | Finding | Fix |
|---|---|---|
| M1 | **"Time left" has no data.** `ProgressOut` = steps, done/total/fraction; the estimate exists only in the upload ticket. | API: `started_at` + `estimated_minutes` on `AlbumOut`, or the site keeps the ticket estimate; say which. |
| M2 | **Limits duplicated in the client** (types, 25 MB, 1,000, 6 GB, 3 albums, 3,000 photos/month, Best sizes, 7-day re-run). The 3,000 photos/month quota is missing from R4's cost line. | Expose limits in `GET /v1/me` (or `/v1/limits`); `Uploader.check` reads them; cost line shows albums **and** photos left. |
| M3 | **Trip name has no API field.** `UploadIn` has only `files`; the name is `"Upload, <date>"`. Pre-fill from dates needs EXIF from 1,000 files on a phone (`lastModified` is pick time on iOS). | Add `name` to `UploadIn` under "Needed from spec-120"; read EXIF from a sample's first 64 KB (exifr), fall back to today. |
| M4 | **HEIC.** "A converter for previews" is not viable for 1,000 HEICs on a phone. iOS may hand over JPEG (renamed, new size) or `type=""`. API accepts `.heic/.heif` and `application/octet-stream`. | No pre-upload thumbnails (count, names, sizes); always send the returned `content_type` byte-exact; PUT the `File` blob, never read it into memory. Unit tests: real HEIC, empty-`type` file, wrong-case extension. |
| M5 | **Clerk token handling unspecified.** Clerk session JWTs live ~60 s; `auth.py` needs an `email` claim added by a session-token template. | `ApiClient.token` = `getToken()` per request, one retry after a 401; T1.2 sets the template; tokens never in URLs or localStorage. |
| M6 | **No CSP / security-headers task.** | `next.config.ts` headers: CSP (`connect-src` API + R2 + Clerk, `img-src` R2 + Clerk, `frame-ancestors 'none'`), HSTS, `nosniff`; Playwright asserts them. User names only as React text; test a person named `<img src=x onerror=alert(1)>`. |
| M7 | **Polling load on Neon.** Each poll = JWT check + account lookup + album + steps queries; Neon autosuspends after ~5 min idle. | Put numbers in R5: start 5 s, x1.5 to a 60 s cap, stop after 30 min unchanged, pause when hidden, one poller per album across tabs (BroadcastChannel). |
| M8 | **Beta terms not stored; people links lack expiry.** API records only `face_consent_at`. `GET .../people` returns a list with no `links_expire_at`. | Add terms acceptance to spec-120 or drop it from R3; LinkRefresher refetches people 55 min after fetch. |
| M9 | **Vercel plan unstated.** Hobby is non-commercial only; previews are public by default. | Decide plan in Decisions; turn on Deployment Protection for previews. |

## Low
| # | Finding | Fix |
|---|---|---|
| L1 | Accessibility is only "keyboard reachable, 44 px". | axe check in Playwright, `aria-live` on progress, focus trap + Esc in Lightbox/ConfirmDialog, alt text, `prefers-reduced-motion`. |
| L2 | Wording split: reasons and `error` come from the API's `configs/wording/en.yaml`, the rest from `web/wording/en.json`. | State the API owns photo/album words, the site owns status/refusal words. |
| L3 | "W6b being built": people-edit routes exist; only re-run is missing. `CORS_METHODS` has no DELETE, so `DELETE /v1/me/consent` also needs CORS changed. | Correct the "Needed" line. |

## Estimate and design
- **~21 days is low.** The W rows sum to 21.5 likely with nothing for: stub API, Clerk/R2/domain setup, resume + IndexedDB, CSP, privacy text, showcase content, three-user rounds and fixes. Realistic **27-32 days**; W3 alone 6-8.
- **Class gaps:** `ApiClient.edit(id, change)` hides 8+ routes; list them (`consent`, `withdrawConsent`, `rename`, `merge`, `notAPerson`, `rerun`, `developer`, `delete`, `restore`, `deleted`). Add `ApiError {status, code, body}`, `UploadSession` (ticket, done set, persisted, `resume()`), `AlbumState` mapper, `Limits` from API. `LinkRefresher` needs `refresh()`, not only `due()`. Showcase needs a `ShowcaseSource` (static JSON + public URLs) that never imports `ApiClient`, so sealing holds by construction (lint rule).
