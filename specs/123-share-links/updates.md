# spec-123 Share links: updates
Roadmap: [Stage C, launch](../../ROADMAP.html) (decision 18) · [spec](spec.html) · [tasks](tasks.html)

## 2027-01-02: built W1-W6, Implemented on the branch (awaiting merge)
Everything in the spec is built on `lane/123-share-links`: the `share_links` table and `ShareLinks` service, the
viewer's reads (`SharedAlbumReader`), five routes with limits, no-index headers and `log_boundary` telemetry, the
web client, the owner's share page, the signed-out viewer `/s#token`, words, the privacy draft and its facts.
Decisions taken during the build: the token sits after `#` (never in a logged URL); a change without
`expires_in_days` keeps the link's end; the viewer saves through `onSave` (a POST), not a link with the token in it.

### How it was verified
| Claim | Evidence |
|---|---|
| Owner routes, isolation, link ends, whitelist, people, limits, headers, save, logs (R1-R9) | `tests/public_api/test_share_links.py`: 38 passed; `tests/public_api/test_rate_limit.py`: 7 passed |
| Existing API still right (route matrix, CORS, error codes, contract) | `test_auth.py`, `test_cors.py`, `test_error_codes.py`, `test_web_contract.py`, `test_request_log.py`: 71 + 5 passed |
| Full API and serving suites | `pytest tests/public_api tests/serving`: 816 passed in 57 min (SQLite) |
| Web types, lint, unit (sealed viewer, tester links, contract, proxy, legal) | `tsc --noEmit` clean, `eslint .` clean, `vitest run`: 187 passed |
| Owner and viewer on phone and desktop (R10, R11, R7) | `npx playwright test`: 115 passed, 1 skipped (the existing phone drag-and-drop skip); `share.spec.ts` 8/8 |
| Taps vs Google (R13) | `taps.spec.ts::T13`: phone 2, desktop 2 vs Google 3 |
| Screens look right at 390 and 1400 px | screenshots `D:\pytest-tmp\share_shots\*.png` (on disk, not in git: they show photos); the viewer grid's spacing fixed after the first look |
| Review gate v2 | `python -m scripts.review_gate --base origin/main`: 38 modules, 0 FAIL (one CC 11 fixed), 7 WARN in pre-existing code |
| PRD | `scripts/prd_lint.py specs/123-share-links/spec.md --render`: 0 errors (page height warning) |

## 2027-01-02: drafted
Spec written from the owner's brief (decisions 18, 34, 36-38) and the code on `origin/main` 82712e3b: the public API
(`sim_bench/public_api`), the website (`web/`), the Google Photos study and the spec-122 legal drafts. Building
starts at once (brief: write and build; decisions 36-37 working mode).
