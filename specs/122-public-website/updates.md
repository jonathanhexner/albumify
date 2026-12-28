# spec-122 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap stage: **C** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** Approved 2026-12-28 (owner; rounds 1-3 reviewed)

## 2026-12-28 — Owner approved the plan

Owner: "I approved the plan." Build starts after spec-120 closes (W0 lives in spec-120). Still open on the guide page:
domain, example trips, consent in examples, privacy text (needed by W2). Google sign-in settings (spec-124) join W1.

## 2026-12-27 — Review round 3 (final check) and revision

Report: `review_round3/check.md` (1 High, 5 Medium; day sums verified 23 / 31 / 40, 31 days from 5 Jan = 16 Feb).

| Finding | Fix |
|---|---|
| ROADMAP still said launch late Feb, no rows for 122/123 | ROADMAP Specs rows for 122 and 123 (to be written); Stage D moved to mid-March with a dated line |
| Hardening length unstated; risks line said 27-32 | ~3 weeks of hardening named; risks 23 / 31 / 40 + 4-6 |
| Can't tell who caused a failure | any failure after upload counts as ours; `QuotaGuard` joins the job (T0.4 + test) |
| Report, delete-account depend on unlisted spec-120 work | T7.2 report route, `ContentReport` contact column, T6.9 `DELETE /v1/me` listed |
| "Running album finishes, then hidden" unplanned | T0.5 amends T6.9; R11 says what deleting a running album shows |
| tasks.md out of step | T0.3 CORS wording; T1.3 stub contract test |

Guide page for the owner: `reports/2026-12-27_website_plan_guide/guide.html`.

## 2026-12-27 — Review round 2 (3 reviewers) and revision

Reports: `review_round2/engineer.md` (3 High), `review_round2/coverage.md` (2 High), `review_round2/owner.md` (3 High).

| Finding | Fix |
|---|---|
| Resume after a reload can't reuse picked files; iOS pauses a locked phone | R4: carries on by itself after sleep; after a reload asks for the same photos and sends only the missing ones; real check = locked and unlocked |
| Share links had no days | spec-123 (4-6 days) named in the objective, Definition of done and timeline |
| W0 changes missing from Modified files | + `accounts.py`/`models.py` (`terms_accepted_at`), `limits.py` (`QuotaGuard`), `storage/object_store.py` (download link); T0.5 adds rows to spec-120 tasks |
| Save Best N had no requirement | R8 |
| API client missing routes | `ApiClient` + createUpload, resign, completeUpload, saveLink, report, deleteForGood, deleteAccount |
| CORS claim wrong; re-run already built | corrected |
| `?deleted=1` vs "every read skips deleted"; account delete vs running album | the one read that lists deleted albums (amends spec-120 T6.8); a running album finishes, then is hidden |
| "Warn before the phone locks" impossible | removed; asks to keep the screen on |
| Estimate mismatch | 23 / 31 / 40 days from tasks.md, plus 4-6 for share links |
| Open questions without pick, cost, date | Open-decisions table with options, our pick, cost, decide-by date; timeline to launch (likely mid-March 2027) |
| Smaller items | G2 people on each photo; report contact + next step; one time estimate; examples hide people in unpicked photos; copy test checks plurals and developer terms; invite script; Vercel free plan |

Lint: 0 errors, 7 warnings (requirements served by new files; page 9,759 px: the owner reads the guide page, not this).

## 2026-12-27 — Review round 1 (3 reviewers) and revision

Reports: `review_round1/engineer.md` (7 High), `review_round1/coverage.md` (5 High), `review_round1/owner.md` (3 High).

| Finding | Fix |
|---|---|
| State names wrong (API sends queued/staging/running/loading/done/failed) | R5 maps each state to site words; `StateWords` |
| A phone upload can't recover after sleep or expired links | R4 resume via `POST /v1/uploads/{id}/resign` (W0), `UploadSession`, screen kept awake |
| 403 means two things; errors are free text | machine `code` on every error (W0); `ApiError` |
| Re-run route has no service behind it yet | listed as needed (spec-120 W6b, being built) |
| Uploads fail from preview addresses (storage takes no patterns) | fixed staging address; `scripts/r2_cors.py` in modified files |
| Invite list claimed to be in Clerk | the album service's own list, added by script |
| Photo links leak via Referer; image service cost; Save can't download cross-site | no-referrer, image service off, a download link (W0) |
| Save and share must ship at launch (roadmap 18) | Definition of done needs the share plan built too |
| Progress opened the wrong album; counts drifted | R5: opens this upload's album, counts add up |
| No album mode | R7 album mode |
| Delete story incomplete | R11: counts this month, delete for good now, name typed (case ignored), account delete stops a running album |
| Missing service gaps (spec-118 reasons, face pictures G4, blurry left out G5) | "Also needed from spec-120" |
| Owner questions had no options; owner decisions buried | Owner decisions table: 5 approved with dates, 4 open with options and when needed |
| Jargon | "Words used here" line |
| Estimate ~21 days too low | 27-32 days; W0 added |

Lint: 0 errors, 7 warnings (requirements served by new files; page 8,762 px).

## 2026-12-27 — Drafted

Owner: "start the website plan". Written from mock v7 (`docs/project/website_mock.html`), the 2026-12-05 UI review, the
round-1 launch review (23 themes; test users Avi, Dana, Miriam), the productization plan's "Public website" step,
spec-106 (front end, AC1-AC10) and spec-120 (routes, auth, CORS, upload flow, error codes). No web code exists yet.

| Claim | Evidence |
|---|---|
| Format passes | `scripts/prd_lint.py specs/122-public-website/spec.md`: 0 errors; 12 warnings (requirements served by new `web/` files, which have no Req column) |
| The lint accepts TypeScript test files | `scripts/prd_lint.py` evidence pattern + `.ts`/`.tsx`; `tests/test_prd_lint.py::ut_PrdLint::test_a_typescript_test_file_counts_as_evidence` |

Next: 3 PRD reviewers, mock v8 tried by 3 test users until no complaints, then the owner's guide page with the 3 open questions.
