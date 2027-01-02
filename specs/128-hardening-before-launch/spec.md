# spec-128 — Hardening before launch
**Status:** In Progress · **Created:** 2027-01-02 · **Roadmap:** Stage D, harden + ship (SHIP GATE) · **Carries:** [spec-123](../123-share-links/spec.html) F1-F3 (owner choice C5) · **Gate:** [spec-106](../106-albumify-web-showcase/spec.html) AC1-AC10

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective
Prove the album service holds up before strangers use it: odd files, a 1,000-photo trip, many readers at once, another user's ids, and the clean-up and spend alarm seen working on real cloud data (probe accounts only).
Fix what the passes find, incl. spec-123 F1-F3 (photo file names inside signed storage links). Launch waits for Gate 1 (decision 32); this spec makes the engineering half of the SHIP GATE checkable.
No public URL here (going public needs the owner): AC1-AC10 are checked on the private tester app and the live API, and the rest is listed for the owner.

## 2. Requirements
**Words used here:** *probe account* = an account whose email ends `@albumify.invalid`, never a person · *live API* = `albumify-api` on Modal · *copy* = the 768 px display or 2048 px view JPEG a signed link points at · *sweep* = the daily Modal clean-up (`sweep`).

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ○ planned | Odd files at the door: zero-byte, over 25 MB, over 1,000 files, over 6 GB, video / live-photo `.mov` `.mp4`, a wrong content type: each refused before anything is stored, with its machine code | `tests/public_api/test_odd_uploads.py::ut_RefusedAtCreate` |
| R2 | ○ planned | Odd files at staging: corrupt or truncated JPEG, a PDF or MP4 renamed `.jpg`/`.heic`, real HEIC, PNG/WebP, CMYK, the same photo twice, no EXIF date, mixed time zones: each staged or skipped with a plain reason, never a failed album while one photo is readable | `tests/serving/test_odd_uploads_staging.py::ut_OddContent` |
| R3 | ○ planned | A photo over `max_megapixels` is skipped with "too many pixels", and the read workers never decode more than `staging_megapixels` at once, so a set of giant images cannot run the 4 GB staging container out of memory (AC5) | `tests/serving/test_odd_uploads_staging.py::ut_PixelBudget` |
| R4 | ○ planned | A crafted odd set runs on the cloud from a probe account: the album finishes, every refused or skipped file has its reason | real: `scripts/hardening/odd_set_trial.py` on the live stack (updates.md) |
| R5 | ○ planned | A 1,000-photo trip (Google_Germany + Slovakia26 subsets) runs end to end on the cloud from a probe account: wall time, GPU cost, and the album read answers in < 1 s warm | real: `scripts/public_upload_trial.py --src ... --n 1000` + `scripts/hardening/load_pass.py --album` (updates.md) |
| R6 | ○ planned | Load pass: 20-50 concurrent readers of shared albums and health for minutes against the live API: 0 errors (5xx or dropped), p95 recorded, Neon connections under its limit | real: `scripts/hardening/load_pass.py` report (updates.md) |
| R7 | ○ planned | Every route, asked with another user's ids, answers 404 (403 for the waiting list, 401 without a token); a new route without a row in the matrix fails the test | `tests/public_api/test_authz_matrix.py::ut_EveryRoute` |
| R8 | ○ planned | API answers carry `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` on `/v1/`, `Referrer-Policy: no-referrer`; OpenAPI docs off on the live API; a signed-in account over `account_requests_per_minute` gets 429 | `tests/public_api/test_api_hardening.py` |
| R9 | ○ planned | spec-123 F1: the share miss limit keys on the viewer's address the site forwards, trusted only with the site key (`ALBUMIFY_SITE_KEY`); without it, the caller's own address as today | `tests/public_api/test_api_hardening.py::ut_ViewerAddress`, `web/tests/unit/shared.test.ts` |
| R10 | ○ planned | spec-123 F2: two first `PUT .../share` at once both answer the one link (no 500) | `tests/public_api/test_api_hardening.py::ut_ShareRace` |
| R11 | ○ planned | spec-123 F3: display and view copies are stored under names made from the album and the staged photo's content hash (`copy_key`), never the file name; older copies keep working; a migration renames an album's copies (dry run by default) | `tests/storage/test_copy_names.py`, `tests/serving/test_upload_stager.py`, real: `scripts/hardening/migrate_copy_names.py` on probe albums |
| R12 | ○ planned | Secrets scan clean; `pip-audit` (deployed image pins) and `npm audit` (web) report no high/critical left unexplained | real: `scripts/secret_scan.py`, `pip-audit`, `npm audit` output (updates.md) |
| R13 | ○ planned | The 7-day originals deletion, the 30-day purge and the spend alert seen firing on probe rows (their dates moved, nobody else's), through the deployed sweep and API; a pre-check stops if any non-probe row would be touched | real: `scripts/hardening/fire_cleanup.py` evidence (updates.md) |
| R14 | ○ planned | AC1-AC10 checked on the private tester app + live API; each marked pass, fail, or "needs the owner" (public URL, domain, Clerk production keys) | `specs/128-hardening-before-launch/ac_matrix.md` |
| R15 | ○ planned | Gates: review gate v2 0 FAIL on the branch; affected suites green; REVIEW.md with the scorecard | `scripts/review_gate.py`, `specs/128-hardening-before-launch/REVIEW.md` |

**Definition of done:** R1-R15 checked; cloud spend ≤ $5/day; nothing real deleted or made public; both Modal apps healthy after the deploy; REVIEW.md 0 High.

## 3. Plan
```mermaid
flowchart TD
  S1["<b>○ W1: Security fixes</b><br/><i>public_api/app.py, api_hardening.py (new), share_routes.py, shares.py, limits.py, public.yaml; web/lib/shared.ts, app/s/*</i>"] --> C1{{"check R7 R8 R9 R10"}}
  C1 --> S2["<b>○ W2: Odd uploads</b><br/><i>serving/upload_stager.py, pixel_budget.py (new), modal_app.py; limits.py</i>"] --> C2{{"check R1 R2 R3"}}
  C2 --> S3["<b>○ W3: Copies under random names</b><br/><i>storage/copy_names.py (new); upload_stager.py, local_renders.py, loader.py; scripts/hardening/migrate_copy_names.py (new)</i>"] --> C3{{"check R11"}}
  C3 --> S4["<b>○ W4: Audits</b><br/><i>secret_scan, pip-audit, npm audit; pins if needed</i>"] --> C4{{"check R12"}}
  C4 --> S5["<b>○ W5: Deploy + cloud passes</b><br/><i>both Modal apps from the branch; scripts/hardening/ odd_set_trial, load_pass, fire_cleanup (new); public_upload_trial.py</i>"] --> C5{{"check R4 R5 R6 R13"}}
  C5 --> S6["<b>○ W6: AC matrix + review</b><br/><i>ac_matrix.md, REVIEW.md, scorecard.md</i>"] --> C6{{"check R14 R15"}}
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S1,S2,S3,S4,S5,S6 todo
  class C1,C2,C3,C4,C5,C6 check
```

## 4. Class diagram
```mermaid
classDiagram
  direction TB
  class CopyNames {
    ✚ job_id: str
    ✚ files: dict
    ✚ key(folder, photo_id) str
    ✚ found(folder, listed) dict
  }
  class PixelBudget {
    ✚ max_pixels: int
    ✚ hold(pixels)
  }
  class UploadStager {
    ✎ calc(inputs) StageResult
    ✎ _read(originals, f) _Read
    ✎ _accept(f, one, batch)
  }
  class LocalRenders {
    ✎ calc(inputs) LocalRendersResult
    ✎ _render_photo(run, photo_id, src, faces)
  }
  class ResultsLoader {
    ✎ _photo_rows(job_id, album, bundle, warnings) list
    ✖ _listed(job_id, folder) dict
  }
  class Limits {
    ✚ max_megapixels: float
    ✚ staging_megapixels: float
    ✚ account_requests_per_minute: int
  }
  class ShareLinks {
    ✎ put(account, job_id, settings) ShareState
  }
  class ApiHardening {
    <<API>>
    nosniff, no-store, no-referrer headers
    docs off unless ALBUMIFY_API_DOCS
    per-account request limit
  }
  class ShareRoutes {
    <<API>>
    viewer address from the site key
  }
  UploadStager --> PixelBudget
  UploadStager --> CopyNames
  LocalRenders --> CopyNames
  ResultsLoader --> CopyNames
  ApiHardening --> Limits
  ShareRoutes --> ShareLinks
  style CopyNames fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style PixelBudget fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ApiHardening fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style UploadStager fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style LocalRenders fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style ResultsLoader fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style Limits fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style ShareLinks fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
  style ShareRoutes fill:#FFF1D6,stroke:#C98A1B,stroke-width:2px
```

## 5. New files
| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `sim_bench/storage/copy_names.py` | `CopyNames` | a copy's storage name from the album id and the staged photo's key, never the file name; finds an album's copies (new names first, older names still read) | `key`, `found` | `job_id`, `files` | ○ |
| `sim_bench/serving/pixel_budget.py` | `PixelBudget` | bounds the pixels being decoded at once across the read workers | `hold` | `max_pixels` | ○ |
| `sim_bench/public_api/api_hardening.py` | (functions) | security headers on every answer, docs off in production, per-account request limit | `install_api_hardening`, `docs_urls`, `AccountThrottle` | — | ○ |
| `scripts/hardening/odd_set_trial.py` | (script) | builds the crafted odd set and runs it through the live upload path from a probe account | `build_set`, `main` | — | ○ |
| `scripts/hardening/load_pass.py` | (script) | concurrent reads of shared albums and health against the live API; p50/p95/max, errors, Neon connections | `main` | — | ○ |
| `scripts/hardening/fire_cleanup.py` | (script) | moves probe rows' dates, pre-checks nothing else is due, runs the deployed sweep, records the before/after; fires the spend alert with a probe ballast row | `main` | — | ○ |
| `scripts/hardening/migrate_copy_names.py` | (script) | renames an album's stem-named copies to `copy_key` names and updates the rows (dry run by default) | `main` | — | ○ |

## 6. Modified files
| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `sim_bench/serving/upload_stager.py` | `UploadStager` | view copy at `view/<file name>.jpg`; any decode at once | view copy at `CopyNames.key`; "too many pixels" skip; decodes inside `PixelBudget.hold` | R2 R3 R11 | ○ |
| `sim_bench/control/local_renders.py` | `LocalRenders._render_photo` | display at `display/<file name>.jpg` | display at `CopyNames.key` | R11 | ○ |
| `sim_bench/control/loader.py` | `ResultsLoader._photo_rows` | photo id = listed file stem | `CopyNames.found`: new names, then older stem names | R11 | ○ |
| `sim_bench/public_api/limits.py`, `configs/public.yaml` | `Limits` | no pixel or request limit | `max_megapixels`, `staging_megapixels`, `account_requests_per_minute` | R3 R8 | ○ |
| `sim_bench/public_api/app.py` | `create_app`, `current_account` | docs on; no headers; no request limit | `install_api_hardening`; docs per env; throttle after sign-in | R8 | ○ |
| `sim_bench/public_api/share_routes.py` | `_caller` | `request.client.host` | the site-forwarded viewer address when the site key matches | R9 | ○ |
| `sim_bench/public_api/shares.py` | `ShareLinks.put` | a first-PUT race answers 500 | the loser reads the winner's link | R10 | ○ |
| `sim_bench/serving/modal_app.py` | `stage_upload` | stager without pixel limits | limits from `configs/public.yaml` | R3 | ○ |
| `web/lib/shared.ts`, `web/app/s/open/route.ts`, `web/app/s/save/route.ts` | `LiveShared` | posts the token only | also the viewer's address and the site key (server side only) | R9 | ○ |
| `scripts/public_upload_trial.py` | `upload`, `main` | one `--src` | several `--src`, timing and cost printed | R5 | ○ |

## Decisions, risks, non-goals
- **D1 F3 names (minor, decided here):** `copy_key` = `<folder>/<sha256(album id | staged key)[:32]>.jpg`. The staged key holds the photo's content hash, so the name cannot be guessed from a file name. The album id stays in the path: purge deletes one prefix per album, and the id is random and opens nothing without its owner's sign-in. Face crops are already named by number.
- **D2 Cut-over:** new albums get new names; the loader still reads older names, so existing albums keep working. Only probe accounts hold public albums today (checked 2027-01-02), so the migration runs on them; the owner's own runs are never shared.
- **D3 Probe data only:** every cloud step uses `@albumify.invalid` accounts; the clean-up step refuses to run if a non-probe row would be due.
- **Risk:** the rate limits live in memory per container; several containers multiply them (documented; a shared limit is after launch).
- **Non-goals:** the public URL, domain, Clerk production keys (owner); Gate 1 (spec-125); SIGHTING-173 feature-cache purge beyond what the sweep does (spec-122 F15).
