# spec-122 round 3 check (2026-12-27)
Round 2 status. Fixed: eng H1 (R4 resume), M4 (screen-on copy), M5 (ApiClient routes), M6 (23/31/40); coverage H1 (R8 Save Best N), H2, items 3-7. Partly fixed: eng H2, H3, M1, M2, M3 (see below). Day sums are right: best 2+3+2.5+5+5+3+2.5 = 23, likely 3+4+3.5+6.5+6.5+4+3.5 = 31, worst 4+5+5+8+8+5.5+4.5 = 40. 31 working days from Tue 5 Jan 2027 ends on 16 Feb, as stated (no holidays counted).

## Still High
| # | Finding | Fix |
|---|---|---|
| H1 | **The timeline disagrees with ROADMAP, and spec-123 does not exist.** ROADMAP Stage D still says "likely launch week of 2027-02-22 (range late Jan - early Apr)". Stage C says "Website: no spec yet". The Specs table has no row for 122 or 123, and there is no `specs/123-*` folder. The DoD, the objective and the timeline all depend on spec-123 (eng round-2 H2, partly fixed). | Add 122 and 123 rows to the Specs table. Set Stage D to "likely mid-March 2027 (late Feb - April)" and add a dated decision line. Create the spec-123 stub, or say "share plan, spec number to come". |

## Still Medium
| # | Finding | Fix |
|---|---|---|
| M1 | **Hardening has no length.** 16 Feb + ~5 days of share links = ~23 Feb. "Mid-March" therefore means about 3 weeks of Stage D, but this is never said. The Risks line still says "27-32 days" (stale). | Write "Stage D ~3 weeks (estimate)" in the timeline. Change Risks to 23/31/40 + 4-6. |
| M2 | **T0.4 cannot tell who caused a failure.** `QuotaGuard.used_this_month` (`limits.py:160`) counts `Upload.completed_at` only. `Upload` has no status. `Job` has only `status`, `error` and `failed_step`, with no "our side vs the user's photos" field. | T0.4: join `Job` on `Upload.id == Job.id` and leave out `status == 'failed'` (every failure after complete counts as ours), or add a cause field. Add a test such as `test_quota.py::test_failed_album_not_counted`. |
| M3 | **Report and delete-account depend on spec-120 work that is not listed.** `ApiClient.report` needs `POST /v1/reports`, which is spec-120 T7.2 in W7 (open; no such route in `app.py`). `ContentReport` (`control/models.py:193`) has no contact column, so R8's "optional contact address" needs one. `deleteAccount` needs T6.9 `DELETE /v1/me`. | Add W7 T7.2 and T6.9 to "Also needed from spec-120". Add `ContentReport.contact` (nullable) to W0 and Modified files. |
| M4 | **"A running album finishes, then is hidden" is not built anywhere.** spec-120 T6.9 hides every album at once. T6.8 answers 409 while an album is running. The spec only amends T6.8 for `?deleted=1`. | Add a W0 task: "after `delete_account`, the worker hides a job that finishes later" (amend T6.9). In R11, say what the site shows when deleting a running album gets a 409. |
| M5 | **tasks.md is out of step with spec.md.** T0.3 still says "PATCH and DELETE allowed from browsers" (round-2 M1). PATCH is already in `CORS_METHODS` and DELETE comes with T6.9. T1.3 still has no contract test tying the stub to the OpenAPI (round-2 M2). | Remove that clause from T0.3. T1.3: "the stub is generated from the OpenAPI, and `api.test.ts` checks it against the OpenAPI". |

Checked and correct: `presigned_get` (`object_store.py:209`) takes no download option, as stated. `Account.terms_accepted_at` is nullable, so `_add_missing_columns` adds it on SQLite and on Neon. `AlbumOut` has no `deleted_at` yet (`schemas.py` is listed). `complete` lists missing files by name (`uploads.py:212`). `rerun` exists (`uploads.py:252`).
