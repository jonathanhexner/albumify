# Gate 1 baseline (spec-125), 2027-01-01

**Goal:** a yardstick that scores any run against the owner's own labels, and its first numbers on Slovakia26 run `52776cc5`.

**Method:** `scripts/score_review.py` on the run read from the local DB, against the 2026-11-13 `picks_review.json`, using the
app's Best N cut (at most 2 picks per scene). Plus a blind agent review of the Best 30 (no owner labels seen).

**Result**

| Cut | Kept | Rate |
|---|---|---|
| Best 10 | 10/10 | 100% |
| Best 30 | 28/30 | 93% |
| All picks | 219/299 | 73% (3 picks never judged) |

- **Gate 1 on Slovakia: pass** (Best 10 all kept, Best 30 >= 90%).
- Owner wanted 248 photos; the run picked 219 of them; 29 missed (20 removed by the sharpness filter).
- Agent vs owner on Best 30: 27/30 agree; the agent caught both owner drops (2/2) and dropped 3 the owner kept
  (2 near-duplicates, 1 plain facade): stricter than the owner, so its flags are hints only.

**Files:** `slovakia26/score.md` (full list of misses), `agent_flags_slovakia_best30.json`. Sample images in `img/` stay on
disk, untracked. Germany and Budapest follow once their recorded runs finish and the owner labels them.
