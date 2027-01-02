# spec-122 review, round 2: senior web engineer (2026-12-27)
Round 1: all 7 High and 9 Medium were addressed. H1, H3, H5, H6, M2, M4 and M6 are fixed correctly. The rest are partly fixed (H2, H7, M8) or became stale or wrong in the rewrite (H4, L3). Checked against `sim_bench/public_api/*`, `storage/object_store.py`, `serving/upload_stager.py` and spec-120 tasks.md.

## High
| # | Finding | Fix |
|---|---|---|
| H1 | **R4 "resumes after ... a reload" cannot be done.** After a reload the browser has lost access to the `File` objects (IndexedDB cannot keep a picked file on iOS Safari, and the File System Access API, which could, does not exist there). Only sleep or tab suspension can resume without the user's help. The R4 real check "screen locked midway" also stalls by design, because iOS stops JS while the phone is locked. | R4: after sleep, resume by itself. After a reload, ask the user to pick the same photos again, match them by name + size + lastModified, and send only the missing ones. The real check becomes "lock midway, unlock, it finishes". |
| H2 | **The share plan is in the Definition of done but has no task, days or owner.** The 27-32 days do not include it, so launch is understated. | Either link the share plan's spec and its estimate, or move "share built" out of this DoD into the launch gate in ROADMAP. |
| H3 | **W0 work is missing from Modified files.** `storage/object_store.py` `presigned_get` takes no `ResponseContentDisposition`, which "Save photo" needs. `limits.py` `QuotaGuard.used_this_month` counts completed *uploads* and never looks at job status, so T0.4 means changing it. Beta-terms acceptance is listed under `uploads.py`, but consent lives in `accounts.py`/`app.py` and needs an `Account` column plus a Neon migration (`control/models.py`). `DELETE /v1/me/consent` also belongs in `accounts.py`. | Add rows for `object_store.py`, `limits.py`, `accounts.py` and `control/models.py` + migration, and move "terms" off `uploads.py`. W0 changes spec-120, so also add T0.x rows to spec-120 tasks.md, or the API spec will not know about them. |

## Medium
| # | Finding | Fix |
|---|---|---|
| M1 | **Wrong claim.** Modified files says "PATCH/DELETE not yet allowed". `app.CORS_METHODS` already holds PATCH, and spec-120 T6.9 already adds DELETE. | Change it to "DELETE comes with spec-120 T6.9" and drop it from T0.3. |
| M2 | **Re-run is now built.** `UploadService.rerun` exists (`uploads.py:252`), so "re-run (W6b, being built)" and round-1 H4 are out of date. A contract test between the stub and the OpenAPI is still not a task. | Mark re-run as built. T1.3: the stub is generated from the real OpenAPI, plus a contract test. |
| M3 | **R6/R11 need fields nobody plans.** "Restorable until <date>" needs `deleted_at` (or `restorable_until`) on `AlbumOut`. "Deleting the account stops a running album" goes against spec-120 T6.8 (delete answers 409 while an album is running) and T6.9 (it only hides albums). Spec-120 T6.8 also says "every read skips deleted albums", which conflicts with `?deleted=1`. | Add the field and the stop-a-running-job behaviour to W0/T0.3 and to spec-120 T6.8/T6.9, or drop "stops a running album". |
| M4 | **"Warns before the phone locks" cannot be done.** A web page cannot tell that the phone is about to lock. | Show "keep this screen on" copy and use the Wake Lock API where it exists. |
| M5 | **The class diagram has no upload routes.** `Uploader --> ApiClient`, but `ApiClient` has no `createUpload`, `resign`, `complete`, `developer` or `deleteAccount`. | Add them to the diagram and to the new-files row. |
| M6 | **The estimate text does not match tasks.md.** The tasks.md days add up to best 23 / likely **31** / worst **40**. The spec says "27-32", and tasks.md calls that the "likely" figure. W0 (3 days) is spec-120 work, so it may be counted twice. | State it as 23 / 31 / 40, and say whether W0's days sit in spec-120's budget. |

## Low
| # | Finding | Fix |
|---|---|---|
| L1 | Polling has no stop for a stuck job (round-1 M7 asked for "stop after 30 min unchanged"), and there is no one-poller-across-tabs rule. | Add both to R5 and T3.3. |
| L2 | The CSP origins, 401-retry-once and Deployment Protection for previews (round-1 M5/M6/M9) are not written down. T1.1 still says "preview per branch" without saying that uploads only work from staging. | Add one line each to T1.1, T1.2 and T1.2a. |
| L3 | "Vercel paid plan" is a running cost, yet it is not in the Owner decisions table. The invite script ("added by script") has no file or task. | Add an owner-decision row, and add `scripts/invite.py` (wrapping `AccountRepo.invite`) to the new files + T1.4. |
| L4 | The name for the trip comes from `pipeline_runs`/`albums.name` (spec-120 T6.7a). The optional `name` has to reach that row. | T0.2 depends on T6.7a; say so. |
