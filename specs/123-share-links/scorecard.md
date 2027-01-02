# Gate v2 scorecard

Scope: changed since merge base with `origin/main`. 38 modules. Verdict: **PASS** - 0 FAIL, 7 WARN, 0 INFO in the changed modules.

## Modules

| Module | SLOC | Max CC | Max nest | Try (swallowed) | Dup lines | Leaks | Boundaries logged | FAIL | WARN | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `sim_bench/control/models.py` | 173 | 0 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/app.py` | 250 | 10 | 2 | 2 (0) | 0 | 0 | 23/23 | 0 | 2 | pass |
| `sim_bench/public_api/deleter.py` | 263 | 9 | 2 | 6 (3) | 0 | 0 | - | 0 | 5 | pass |
| `sim_bench/public_api/errors.py` | 154 | 8 | 1 | 5 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/limits.py` | 192 | 9 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/share_routes.py` | 112 | 5 | 2 | 0 (0) | 0 | 0 | 5/5 | 0 | 0 | pass |
| `sim_bench/public_api/share_schemas.py` | 68 | 3 | 0 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/shared_view.py` | 74 | 9 | 2 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/public_api/shares.py` | 150 | 8 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `sim_bench/utils/rate_limit.py` | 35 | 6 | 1 | 0 (0) | 0 | 0 | - | 0 | 0 | pass |
| `web/app/albums/[id]/page.tsx` | 71 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/app/albums/[id]/share/actions.ts` | 34 | n/a | 1 | 2 (0) | 0 | - | - | 0 | 0 | pass |
| `web/app/albums/[id]/share/page.tsx` | 57 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/app/s/open/route.ts` | 9 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/app/s/page.tsx` | 37 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/app/s/save/route.ts` | 12 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/app/s/share_answer.ts` | 29 | n/a | 2 | 1 (0) | 0 | - | - | 0 | 0 | pass |
| `web/components/Icon.tsx` | 28 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/components/MomentGrid.tsx` | 101 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/components/PhotoView.tsx` | 148 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/components/SharePanel.tsx` | 214 | n/a | 1 | 1 (0) | 0 | - | - | 0 | 0 | pass |
| `web/components/SharedAlbum.tsx` | 127 | n/a | 1 | 2 (0) | 0 | - | - | 0 | 0 | pass |
| `web/lib/api.ts` | 118 | n/a | 2 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/lib/feed.ts` | 53 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/lib/headers.ts` | 41 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/lib/recorded.ts` | 274 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/lib/share_registry.ts` | 47 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/lib/shared.ts` | 139 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/lib/types.ts` | 183 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/next.config.ts` | 15 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/proxy.ts` | 17 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/tests/e2e/recorded.ts` | 133 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/tests/e2e/share.spec.ts` | 120 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/tests/e2e/taps.spec.ts` | 166 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/tests/unit/contract.test.ts` | 121 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/tests/unit/legal.test.ts` | 74 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/tests/unit/proxy.test.ts` | 14 | n/a | 0 | 0 (0) | 0 | - | - | 0 | 0 | pass |
| `web/tests/unit/shared.test.ts` | 157 | n/a | 1 | 0 (0) | 0 | - | - | 0 | 0 | pass |

## Findings

- WARN [params] `sim_bench/public_api/app.py:92` create_app: 10 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/app.py:230` rename_person: 5 parameters (limit 4); group them in a typed request object
- WARN [params] `sim_bench/public_api/deleter.py:97` __init__: 8 parameters (limit 4); group them in a typed request object
- WARN [except] `sim_bench/public_api/deleter.py:267` 6 try blocks in one module (limit 5): is error handling spread too thin?
- WARN [except] `sim_bench/public_api/deleter.py:331` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/public_api/deleter.py:372` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)
- WARN [except] `sim_bench/public_api/deleter.py:380` broad except that only logs and carries on: fine off the main path, a FAIL on load-bearing code (reviewer decides)

## Outside the changed modules (context)

- INFO [leak] `sim_bench/pipeline/base.py:155` imports sim_bench.pipeline.steps.configs._validate, breaking contract 'pipeline engine imports no domain code'
- INFO [leak] `sim_bench/pipeline/cache_handler.py:12` imports sim_bench.api.database.models, breaking contract 'pipeline engine imports no domain code'

## SOLID (reviewer fills: 1-5 each, none below 3, every 3 gets a TODO ticket)

| Module | S | O | L | I | D | Evidence (one line per letter) |
|---|---|---|---|---|---|---|
| `sim_bench/control/models.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/app.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/deleter.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/errors.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/limits.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/share_routes.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/share_schemas.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/shared_view.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/public_api/shares.py` | _ | _ | _ | _ | _ | _ |
| `sim_bench/utils/rate_limit.py` | _ | _ | _ | _ | _ | _ |
| `web/app/albums/[id]/page.tsx` | _ | _ | _ | _ | _ | _ |
| `web/app/albums/[id]/share/actions.ts` | _ | _ | _ | _ | _ | _ |
| `web/app/albums/[id]/share/page.tsx` | _ | _ | _ | _ | _ | _ |
| `web/app/s/open/route.ts` | _ | _ | _ | _ | _ | _ |
| `web/app/s/page.tsx` | _ | _ | _ | _ | _ | _ |
| `web/app/s/save/route.ts` | _ | _ | _ | _ | _ | _ |
| `web/app/s/share_answer.ts` | _ | _ | _ | _ | _ | _ |
| `web/components/Icon.tsx` | _ | _ | _ | _ | _ | _ |
| `web/components/MomentGrid.tsx` | _ | _ | _ | _ | _ | _ |
| `web/components/PhotoView.tsx` | _ | _ | _ | _ | _ | _ |
| `web/components/SharePanel.tsx` | _ | _ | _ | _ | _ | _ |
| `web/components/SharedAlbum.tsx` | _ | _ | _ | _ | _ | _ |
| `web/lib/api.ts` | _ | _ | _ | _ | _ | _ |
| `web/lib/feed.ts` | _ | _ | _ | _ | _ | _ |
| `web/lib/headers.ts` | _ | _ | _ | _ | _ | _ |
| `web/lib/recorded.ts` | _ | _ | _ | _ | _ | _ |
| `web/lib/share_registry.ts` | _ | _ | _ | _ | _ | _ |
| `web/lib/shared.ts` | _ | _ | _ | _ | _ | _ |
| `web/lib/types.ts` | _ | _ | _ | _ | _ | _ |
| `web/next.config.ts` | _ | _ | _ | _ | _ | _ |
| `web/proxy.ts` | _ | _ | _ | _ | _ | _ |
| `web/tests/e2e/recorded.ts` | _ | _ | _ | _ | _ | _ |
| `web/tests/e2e/share.spec.ts` | _ | _ | _ | _ | _ | _ |
| `web/tests/e2e/taps.spec.ts` | _ | _ | _ | _ | _ | _ |
| `web/tests/unit/contract.test.ts` | _ | _ | _ | _ | _ | _ |
| `web/tests/unit/legal.test.ts` | _ | _ | _ | _ | _ | _ |
| `web/tests/unit/proxy.test.ts` | _ | _ | _ | _ | _ | _ |
| `web/tests/unit/shared.test.ts` | _ | _ | _ | _ | _ | _ |
