# Recorded albums of the 3 trips (2027-01-01)

**Goal:** owner decision 30: record exactly what the public album API (spec-120) returns for one real album per trip,
plus its images, so the website can be built before the live service. Output: `D:\albumify-recorded\` (README there).

**Result:** all 3 pass (state done; photos and people non-empty; Best 10 = 10, Best 30 = 30; 3,272 images present; no missing links).

| Trip | Run id | Ran on | Time | Photos | Picks | Moments | People | Faces |
|---|---|---|---|---|---|---|---|---|
| Slovakia | a9acd5cf-4dfe-4453-9e32-3e0cc8197627 | Modal A10G | 6.5 min (warm cache) | 715 | 336 | 100 | 8 | 1,194 |
| Germany | 4ffee023-faf2-490f-abba-f77b0a1e7826 | Modal L4 | 36.9 min | 788 | 387 | 96 | 8 | 1,098 |
| Budapest | a680ba08-617f-4ca0-84f7-becb5d915725 | this PC, CPU | 28.5 min | 122 | 46 | 13 | 6 | 345 |

**Cost:** $0.65 on Modal (estimate $0.62).

**Method:** owner API one run path (default profile); a probe account owns the runs; display copies for every photo and
2048 px view copies filled in with branch code; public API called in-process; images downloaded, links made relative.

**Failures:** RAM++ checkpoint missing in the worktree (fixed, SIGHTING-167); local RAM++ access violation (SIGHTING-127),
so the big trips moved to the cloud; Germany took 29 GPU-min vs 17.6 estimated (cold cache, RAM++ 1.46 s/photo).

**Follow-ups:** deploy the branch worker (display copies for every photo); cold-cache L4 estimate; SIGHTING-127 evidence.
