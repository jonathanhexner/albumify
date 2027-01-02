# spec-128 Hardening before launch: updates
Roadmap: [Stage D, SHIP GATE](../../ROADMAP.html) · [spec](spec.html) · [tasks](tasks.html)

## 2027-01-02: W1-W4 built (security fixes, odd uploads, copy names, audits), commit a4147c26

```
 upload --door (R1: codes)--> R2 --stage_upload: open_photo (JPEG/PNG/WebP/HEIF only) -> >180 MP? skip
                                            -> PixelBudget.hold(w*h) (400 MP at once) -> 768 input + view copy
                                            -> view/<CopyNames hash>.jpg  (R11: no file name)
 API: current_account -> AccountThrottle (R8) ; every answer nosniff / no-store / no-referrer ; docs off
 share open: miss limit keyed by caller() = site-forwarded viewer only with ALBUMIFY_SITE_KEY (R9)
```

| Claim | Evidence |
|---|---|
| R1 odd files refused at the door with their codes, nothing stored | `tests/public_api/test_odd_uploads.py`: 14 passed |
| R2 odd content staged or skipped with a reason (random bytes, truncated, PDF/HTML/MP4/TIFF/PSD/GIF named as photos, HEIC, PNG, WebP, CMYK, 16-bit, RGBA, no EXIF, two time zones, a photo twice) | `tests/serving/test_odd_uploads_staging.py::ut_OddContent`: 20 passed |
| R3 over 180 MP "too many pixels" (PIL's bomb refusal worded the same); read workers never hold more than the budget; a giant runs alone | `test_odd_uploads_staging.py::ut_PixelBudget`: 4 passed |
| R7 every route x another user's ids -> 404, owner reaches the same ids, every route has a row | `tests/public_api/test_authz_matrix.py`: 39 passed (18 routes by id, 10 without a foreign id) |
| R8 headers, docs off, per-account 429 | `tests/public_api/test_api_hardening.py::ut_Headers, ut_Docs, ut_AccountThrottle` |
| R9 F1 viewer address only with the site key | `test_api_hardening.py::ut_ViewerAddress` (3); `web/tests/unit/shared.test.ts` (vitest 34 passed with contract) |
| R10 F2 insert race answers the one link, never 500 | `test_api_hardening.py::ut_ShareRace` (2); whole file 13 passed |
| R11 copies named by `CopyNames`; older names still load; migration dry run / apply / probe-only | `tests/storage/test_copy_names.py` (3), `tests/storage/test_migrate_copy_names.py` (3), `tests/control/test_loader_builder.py::test_view_keys_named_without_the_file_name_are_found`; stager, renders, loader and job-service tests updated to the rule |
| Stager on both Pillow versions | `test_upload_stager.py` + `test_odd_uploads_staging.py` + `test_detail_copy.py`: 69 passed on Pillow 11.3 (local venv) and 69 passed on Pillow 13.0 / pillow-heif 1.9 (the new staging image's versions, overlaid) |
| R12 secrets | `scripts/secret_scan.py --env D:/sim-bench/.env --since origin/main`: PASS, 0 hits; pattern grep (private keys, sk_live/test, AKIA, ghp_, xox, AIza, postgres URLs with passwords): only the test fakes |
| R12 dependencies | `pip-audit` (throwaway venv on D:, `--no-deps` over the Modal pins): light images (API + staging) Pillow 11.3.0 had 77 advisories, pillow-heif 1.2.1 one -> moved to Pillow 13.0.0 / pillow-heif 1.9.0 (one advisory left: ImageMath INT32_MIN / -1, never called) and uploads opened only by the JPEG/PNG/WebP/HEIF decoders. GPU image: Pillow 11.3 (77), torch 2.4.0 (24), transformers 4.57.1 (11), protobuf 4.25.3 (4), pyarrow 21.0.0 (2): left as they are, the worker reads only our own 768 px JPEGs and our own model files; upgrading moves picks (Gate 1) and protobuf is pinned < 5 for mediapipe (CLAUDE.md) -> TODO. `npm audit` (web): 0 |
| Review gate v2 | `python -m scripts.review_gate --base origin/main`: 23 modules, 0 FAIL, 17 WARN (parameters, existing Modal telemetry) |
| R13 spend alert and cap seen firing (probe ballast, removed after) | `scripts/hardening/fire_cleanup.py --spend --apply`, 11:56: ballast $39.85 -> `WARNING spend alert: this month's public spend reaches $40.04 of the $50.00 cap (80 %)`; ballast $50.86 -> `WARNING spend cap: $51.00 spent ...`, a new upload refused ("reached its processing limit ... try again on 2027-02-01"), dispatcher sees the month over the cap: True; ballast removed, counted spend back to $0.14. **Gap:** the alert is a log line only (no one is told) |

Decisions taken here (minor): GIF/TIFF/PSD bytes under a photo name are now "not a readable photo" (the site
accepts JPEG/HEIC/PNG/WebP only); the GPU image keeps its pins (see above); the album id stays the copies' folder
(spec D1).

## 2027-01-02: drafted, build started
Written from the owner's Stage D brief (decisions 21, 22, 32, 36, 37). Live state checked first (read only): the
live database holds three accounts, all probes (`@albumify.invalid`); this month's counted spend $0.14; both Modal
apps deployed from main (spec-123 routes live).
