# spec-122 coverage review, round 2 (2026-12-27)
Re-check of my round-1 High/Medium fixes (H1-H5, M6-M14) against the revised spec.md.
| # | Item | Verdict |
|---|---|---|
| H1 | D18 save + share at launch | partly: DoD + Non-goals now say "ships at launch", R2 privacy names share links, R8 has Save photo; but Save Best N / share links have no R#, no test, and the "share plan" has no spec dir (ROADMAP row 18 still "to plan with /prd") |
| H2 | progress opens right album, counts, back link | covered R5 |
| H3 | "Needed from" spec-118, G4, G5, G2 | partly: spec-118, G4, G5 listed; G2 (people on each pick) missing; R10 test does not assert a face crop on every card |
| H4 | delete story | covered R11 (+ R6 deleted section) |
| H5 | album mode (UI1/UI4) | covered R7; header lacks back/dates/count, menu items and section names unstated (Low) |
| M6 | reasons on touch, per-moment rule, missing day | covered R7; "faces named only when detected" dropped |
| M7 | numbers add up | partly R12: "same numbers" + `numbers.test.ts`; failed/deleted counting now decided (Team decisions); no single time estimate, no within-tier position, quota-from-listed-albums |
| M8 | one wording source (D19) | partly R14: split made explicit (service vs site words), acceptable; jargon/plural check still not in `copy.test.ts` |
| M9 | privacy + consent | covered R2/R3 ("what is kept and for how long" generic: 2048 copies, 30-day copy, backups not named) |
| M10 | report a photo | partly R8: button only; no optional contact / "what happens next"; no `report()` in ApiClient though spec-120 R15 has `POST /v1/reports` |
| M11 | developer tab contents | covered R12 |
| M12 | Adjust / add back / remove | covered: explicit Non-goals |
| M13 | person page; phone upload | covered R10/R4; count + inline rename, "no folders on Android" dropped |
| M14 | examples: agreed, hide not-picked people, G12 | partly R13: "everyone shown has agreed" only; G12 re-run not in R13 or Open |

**Dropped / new inconsistency:** ApiClient + §5 omit routes the requirements need: create upload, `resign`, download link, `report`, delete account, delete for good (R4 R8 R11). Low items not landed: star legend, 2-3 columns at 390 px, site never reads `in_album`, album rename + breadcrumb, "Email me" unticked ("No date" landed in R7).

## Remaining, ranked (cap 15 held: all fixes are clauses, no new R#)
**High**
1. H1: append to R8 "Save Best N as one download; per-album share link that opens without an account and can be turned off" + `share.spec.ts`; or add the share plan as a blocking spec dir in DoD and "Needed from" with its number.
2. ApiClient / §5 / class diagram: add `createUpload`, `resign`, `downloadLink`, `report`, `deleteForGood`, `deleteAccount`; PublicAPI box lists them.
**Medium**
3. "Needed from": add G2 people per pick; R10 test "every person card shows a face picture".
4. R8: "Report this photo" with optional contact and a "what happens next" line (spec-120 R15).
5. R12: "one time-estimate function; photo position within the chosen tier; quota counted from the albums listed".
6. R13: "people shown only in picked photos; examples re-made after the people fix (G12)".
7. R14 test: no GPU / px / near-duplicate / Clerk in user text; plurals checked.
**Low:** R7 header back/dates/count + menu items; faces named only when detected; star legend; 2-3 columns at 390 px; R10 count + inline rename; R4 Android no folders; album rename; site ignores `in_album`; "Email me" unticked.
