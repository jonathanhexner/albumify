# W6a brief: owner (CEO) clarity review, round 3 (confirmation)

Re-checked 2026-12-20 in Chromium at 1400x900 and 390x844, light and dark, clicking every tab. Screenshots: `ceo/round3/`.

**Confirmed fixed (all 7 round-2 findings):**
- All 3 diagrams render: their svg `aria-roledescription` values are `flowchart-v2`, `sequence` and `classDiagram`, none `error`, in all 4 combinations.
- The banner shows the round-2 outcome.
- The top flowchart is capped (its svg is 719 px tall on desktop, was 787; it fits at phone width).
- The progress mock says "about half done".
- "The cloud job is stopped at 30" is in place.
- R11 marks the "not a person" filter as W6b.
- The plan links are relative.
- The reason wording in the brief and mocks matches tasks.md T6.2 ("Best of N nearly the same", "2nd best of this moment").

**Layout checks:** each tab shows only its own layer, and All shows all four. The page never scrolls sideways (1400 / 390). Nothing in the phone mocks is cut off. There are no console errors.

| id | severity | where | problem | fix |
|---|---|---|---|---|
| CEO3-1 | Medium | Usage mock, "WHAT WE KEEP" | It says **"Originals and working copies: 7 days"**, but the plan deletes only the originals at 7 days. R14 and `RetentionSweeper` cover "originals older than 7 days". The 768 px working copies (the Modal inputs, which still hold the location data) are removed only when the album is purged (R13 / T6.8). This promise to users is not backed by any task. | Change the line to "Originals: 7 days". Alternatively, add deleting the working copies at 7 days to R14 / T7.1 with a test, if that is what we want to promise. Re-run is allowed only within 7 days, so deleting them then would cost nothing. |
| CEO3-2 | Low | Top flowchart, phone | The text is still about 7 px. It is readable when zoomed and the whole diagram is visible. | Optional: none needed for sign-off. |

**High and Medium remaining:** no High. One Medium (CEO3-1, a one-line change in the mock, or a plan addition). One Low.
