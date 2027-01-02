# W6a brief: review rounds 2 and 3 (engineer, three users), 2026-12-20

Saved from the reviewers' final messages (the agents could not write files). Round 1 reports: `review_engineer.md`,
`review_users.md`, `review_ceo.md`; clarity reviewer rounds 2-3: `review_ceo_round2.md`, `review_ceo_round3.md`.
Screenshots: `users/round2/`, `users/round3/`, `ceo/round2/`, `ceo/round3/` (disk only).

## Engineer

| Round | Verdict | Counts | Notes |
|---|---|---|---|
| 1 | Not buildable without guessing | 3 High, 16 Medium, 9 Low | see `review_engineer.md` |
| 2 | Close; four small guesses left | 0 High, 4 Medium, 8 Low | 21 of 28 round-1 findings fully resolved, 4 partly, 3 open (Low). ENG2-1 "Sharpest" unproven → "Best of"; ENG2-2 n_scenes vs trip total, 0-based scene; ENG2-3 decode once needs a named helper; ENG2-4 moment size undefined; Lows: site_origins default, 409 scope, probe-copy script, stale spec rows, new-files table, R11 "(W6b)", usage split, T6.1 orientation |
| 3 | **Buildable without guessing** once ENG3-1 is fixed | 0 High, 1 Medium | All 12 ENG2 findings resolved; no new wrong facts. ENG3-1: 3rd+ picks of a moment and "A sharper one was kept" untrue → "One of the best of this moment", "A better one was kept". **Fixed** in tasks.md T6.2 after round 3. Estimate 5.5-6 days. |

## Three users (Dana, Avi, Miriam)

| Round | Dana | Avi | Miriam |
|---|---|---|---|
| 1 | 1 High, 2 Medium, 4 Low | 1 High, 4 Medium, 2 Low | 2 High, 3 Medium, 1 Low |
| 2 | 1 High (save/share, owner decision), 1 Medium (step 21 of 38), 2 Low | 0 High, 1 Medium ("Sharpest" claims more than measured), 3 Low | 0 High, 1 Medium (What we keep missed working copies, face crops), 2 Low |
| 3 | **No High or Medium** apart from save/share; 1 Low (44 px buttons, website spec) | **No High or Medium**; 1 Low (All-mode counter; now stated in the brief) | **No High or Medium**; 3 Low (working copies "7 days after last use": now worded so; delete in a later part; "Only you" line must change if sharing is approved) |

Open after round 3: save/share, an owner decision, raised as the question on the documents page.
