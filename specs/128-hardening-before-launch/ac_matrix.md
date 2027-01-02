# spec-128 R14 — AC1-AC10 (spec-106 plan §11) before the public URL
**Checked:** 2027-01-02 on the private tester app (`albumify-tester`, behind Vercel's login, recorded albums) and the
live API (`albumify-api` on Modal) with probe accounts. **Going public needs the owner** (roadmap decision 21), so
every AC that says "on the public URL, from a device that is not the owner's" stays open for that last step.

Verdicts: **pass** = holds today on what exists · **pass (private)** = holds on the tester app / live API, to repeat
on the public URL · **open (owner)** = needs the public URL, a domain or Clerk production keys · **gap** = a fix is needed.

| AC | What it asks | Verdict | Evidence | What is left |
|---|---|---|---|---|
| AC1 | Loads and works first try, cold; example trips render, no console errors | pass (private) | Tester app: 10 of 10 addresses private (`node web/scripts/predeploy.mjs verify`, 2027-01-02); spec-122 Playwright 105 passed over the recorded albums at 390 / 1400 px; live API `/health` cold start answers (load pass) | owner: public URL + domain; real example trips + consent (spec-122 F17) |
| AC2 | A stranger's upload (≤150 photos) returns album, people, why-picked, from the live pipeline | pass (private) | odd-set trial and the 1,000-photo trial ran the live path (R2 PUT -> Modal staging -> L4 -> Neon) from probe accounts and read back through `PublicAlbumRepo` (updates.md) | owner: Clerk production keys; a second person's device through the website |
| AC3 | Every job state designed (queued, rejected, timeout, failed, expired) | pass (private) | `web/tests/e2e/progress.spec.ts`, `web/lib/states.ts`, error codes `web/contract/errors.json` (each with site words, `tests/public_api/test_error_codes.py`); originals-gone re-run 410 (`test_rerun.py`) | repeat on the public URL |
| AC4 | Bounds enforced server-side: clean typed rejections, no 500s, no runaway compute | pass | `tests/public_api/test_odd_uploads.py` (12 door cases with codes), `test_authz_matrix.py` (no 5xx on any route), per-account 429 (`test_api_hardening.py`), share 429 under a 50-thread burst with 0 errors (load pass phase B), quota + spend cap (`test_quota.py`, R13 cap seen refusing) | — |
| AC5 | Never OOMs: an adversarial max-N upload completes or fails cleanly | pass (private) | 180 MP cap + 400 MP decode budget (`test_odd_uploads_staging.py::ut_PixelBudget`); odd-set trial with three 169 MP images and one 185 MP on the 4 GB staging container; the 1,000-photo run | — |
| AC6 | Progress is truthful (real worker step events) | pass (private) | `run_steps` rows written by the worker (spec-120 W5), read back by the trials (`public_upload_trial.py` prints them); `progress.spec.ts` | — |
| AC7 | Data honesty: numbers match the run; vs-VLM carries its N=1 caveat; no determinism over-claim | open | numbers come from the run rows (`test_album_reads.py`); the vs-VLM panel is not on the site yet (Narrative stage) | the narrative page with its caveat (roadmap Narrative) |
| AC8 | Privacy: uploads and results expire on TTL and are purged | pass (private), with a known gap | R13: originals deleted by the deployed sweep after the 7-day rule; a deleted album purged everywhere after 30 days (updates.md); `test_retention.py`, `test_purge.py` | SIGHTING-173 rest (spec-122 F15) and the privacy text (owner, C1-C8) |
| AC9 | Responsive, both themes, no sideways scroll, album interactive quickly | pass (private) | `web/tests/e2e/screens.spec.ts` (390 px, both schemes, no sideways scroll, 44 px targets); album read < 1 s warm (R5, updates.md) | repeat on the public URL from a phone |
| AC10 | Idle-cheap and capped: worker scales to zero; budget alarm + caps bound spend | pass, with a gap | Modal apps at 0 tasks when idle (`modal app list`); spend alert and cap seen firing (R13); quota and rate limits | **gap:** the alert is a log line only; nobody is told. Owner: set Modal's workspace budget alert, or choose an alert channel (email) for a follow-up |

**Needs the owner to close the SHIP GATE:** the public URL (going public), the domain (by 15 Feb), Clerk production
keys and the Google sign-in settings (spec-124), the legal text (C1-C8), the example trips + consent, the
`ALBUMIFY_SITE_KEY` value in the Modal secret and on Vercel (R9 turns on then), and a real alert channel (AC10).
Also before launch by decision 32: Gate 1 on all three trips (spec-125).
