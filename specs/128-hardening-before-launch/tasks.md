# Tasks: Hardening before launch (128)
**Status:** In Progress · [spec](spec.html) · [updates](updates.html) · Roadmap: [Stage D, SHIP GATE](../../ROADMAP.html)

## Design Notes
- **D1 Copy names** (spec D1): `CopyNames(job_id, files).key(folder, photo_id)` = `<folder>/<sha256(job_id|file key)[:32]>.jpg`, `files` = photo id -> staged file key (`JobStore.input_file_keys`). Stager, renders and loader all use it, so one rule names every copy.
- **D2 Pixel budget:** the header gives the size before the decode; a read worker holds `width*height` pixels of a shared budget while decoding (one photo larger than the whole budget still runs, alone). 180 MP = PIL's own bomb limit, said as a reason instead of "not a readable photo (DecompressionBombError)".
- **D3 Site key (F1):** the site's server sends `X-Albumify-Viewer` (first `x-forwarded-for` hop) and `X-Albumify-Site-Key`; the API trusts the viewer header only when the key equals `ALBUMIFY_SITE_KEY` (`hmac.compare_digest`). Without the env on both sides nothing changes. Setting the key in Modal and Vercel is an owner step (secret values).
- **D4 Share race (F2):** catch `IntegrityError` on the first insert, re-read the winner's row, apply the settings to it.
- **D5 Cloud order:** deploy from this branch only after the suites pass; odd set first (small, cheap), then the 1,000-photo run, then the load pass on the albums those made, then the clean-up firing on the odd-set album.
- **D6 Probe safety:** every cloud script refuses an account whose email is not `@albumify.invalid`; `fire_cleanup.py` lists every row the sweep would touch and stops if one is not a probe's.

## Phase W1: Security fixes
- [ ] T1.1 `sim_bench/public_api/api_hardening.py`: headers middleware, `docs_urls`, `AccountThrottle`; `Limits.account_requests_per_minute`; wire in `app.py` (R8)
- [ ] T1.2 F1 viewer address: `share_routes._caller`; `web/lib/shared.ts` + `app/s/{open,save}/route.ts` (R9)
- [ ] T1.3 F2 race in `shares.py::ShareLinks.put` (R10)
- [ ] T1.4 `tests/public_api/test_authz_matrix.py` (R7), `tests/public_api/test_api_hardening.py` (R8-R10)

**Checkpoint:** `pytest tests/public_api/test_authz_matrix.py tests/public_api/test_api_hardening.py tests/public_api/test_auth.py tests/public_api/test_share_links.py tests/public_api/test_cors.py`

## Phase W2: Odd uploads
- [ ] T2.1 `sim_bench/serving/pixel_budget.py` `PixelBudget`; `Limits.max_megapixels`, `staging_megapixels` (R3)
- [ ] T2.2 `UploadStager`: pixel check + budget around the decode; `modal_app.stage_upload` passes the limits (R3)
- [ ] T2.3 `tests/public_api/test_odd_uploads.py` (R1), `tests/serving/test_odd_uploads_staging.py` (R2 R3)

**Checkpoint:** `pytest tests/public_api/test_odd_uploads.py tests/serving/test_odd_uploads_staging.py tests/serving/test_upload_stager.py`

## Phase W3: Copies under random names
- [ ] T3.1 `sim_bench/storage/copy_names.py` `CopyNames` + `tests/storage/test_copy_names.py`
- [ ] T3.2 `upload_stager.py`, `local_renders.py`, `loader.py` use it; older names still read (R11)
- [ ] T3.3 `scripts/hardening/migrate_copy_names.py` (dry run default, `--apply`, probe accounts only unless `--all`)

**Checkpoint:** `pytest tests/storage/test_copy_names.py tests/serving tests/control -k "stager or render or loader or copy"`

## Phase W4: Audits
- [ ] T4.1 `scripts/secret_scan.py` over the branch; `pip-audit` on the Modal image pins; `npm audit` in `web/` (R12)

**Checkpoint:** outputs recorded in updates.md; high/critical fixed or explained.

## Phase W5: Deploy and cloud passes
- [ ] T5.1 Affected suites green, then `modal deploy` both apps from the branch; `/health` + openapi check
- [ ] T5.2 `scripts/hardening/odd_set_trial.py` (R4)
- [ ] T5.3 `scripts/public_upload_trial.py` with 2 sources, 1,000 photos (R5)
- [ ] T5.4 `scripts/hardening/load_pass.py` (R6, R5 read time)
- [ ] T5.5 `scripts/hardening/fire_cleanup.py` (R13); migration on probe albums (R11)

**Checkpoint:** each script's report in updates.md; spend log ≤ $5.

## Phase W6: AC matrix and review
- [ ] T6.1 `ac_matrix.md` (R14)
- [ ] T6.2 `python -m scripts.review_gate --base origin/main --out specs/128-hardening-before-launch/scorecard.md`; REVIEW.md (R15)
