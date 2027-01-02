# Re-recorded trip albums with the SIGHTING-170 sharpness fix (2027-01-02)

**Goal:** re-record Slovakia, Germany and Budapest on the cloud GPU worker with current main (score cache `rule_based_v3`) so sharp
photos wrongly removed as blurry come back; score against owner labels; redeploy the private tester.

**Method:** owner API run path, runner=modal_gpu, worker albumify-curator v10 (checked: wrote 462 `rule_based_v3` rows); exported via
the public API to `D:\albumify-recorded-v2\` (v1 layout); `-m scripts.score_review --db neon` against the 2026-11-13 Slovakia labels.

| Trip | Picks v1 -> v2 | Removed as blurry | Sharpness 0.00 | Back in album (picked) |
|---|---|---|---|---|
| Slovakia | 336 -> 373 | 89 -> 36 | 14 -> 0 | 53 (32) |
| Germany | 387 -> 437 | 138 -> 71 | 31 -> 1 | 67 (42) |
| Budapest | 46 -> 48 | 26 -> 26 | 0 -> 0 | 0 |

None newly removed. **Slovakia Gate 1:** Best 10 6/7 -> 10/10; Best 30 21/24 (88%) -> 24/26 (92%); all picks 74% both; gate fail ->
incomplete (4 Best 30 photos never labelled). Of the owner's 20 wanted photos removed in v1: v2 picks 5, keeps 6 unpicked, still removes 9.

Cost ~$0.25 (worker 10.5 min). Tester redeployed on v2 (ALBUMIFY_RECORDED_DIR; verify 7/7 addresses behind the Vercel login).
Samples: `samples/` (untracked); full sets `D:\albumify-recorded-v2\<trip>\img\`.
