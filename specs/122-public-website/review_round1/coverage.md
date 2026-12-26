# spec-122 coverage review, round 1 (2026-12-27)
Sources: 23 themes (review.html TH), Avi/Dana/Miriam report.md, website_ui_review_2026-12-05.md (UI1-15), website_mock.html G1-G14 + 8 open questions (OQ), ROADMAP decisions D13-D20. Items that do not land in the website (TH4, 6, 10, 16-21, UI5, UI15, G10/G13 data bugs) are left out.
## Coverage
| Item | Verdict |
|---|---|
| TH2 sizes, TH3/D17 2048 px, TH9 progress+usage, TH13 poller, TH22 launch scope, D16 small groups, UI3 one size switch, UI7 select-merge, UI10 kept-first, UI12 lightbox, OQ display, OQ tripname, OQ domain | covered: R7, R8, R5/R12, R5, R10, R10, R7, R10, R9, R8, R8, Decisions, Open |
| TH10 CORS, TH12 showcase sealed, TH14 phone, TH15/D14 re-run, D15 rename/merge/not-a-person | covered: R1, R13, R15+R11, R11, R10 |
| TH1 delete story | partly R6/R11: no "still counts this month", no "delete for good now", no "running job stops" (MIR-5/12), no case-insensitive typed name (DANA-2) |
| TH5 true reasons, TH7 "up to 2 per scene" / missing day, DANA-6 reasons without hover | partly R7: text comes from the API, but no fact rule, no touch visibility, no scene/day wording |
| TH8 numbers add up, OQ failquota, OQ failquota2, OQ rank | partly R12: no single time estimate, "7 of 30" within tier, quota from listed albums; failed/deleted counting undecided |
| TH11 privacy + consent | partly R2/R3: no consent date, no children/friends + where-processed lines, privacy list lacks 2048 copies / 30-day copy / backups (MIR-4/6/7) |
| TH23 + D18 save and share **at launch** | partly R8 + non-goal: conflicts with D18 "at launch"; no slot, no privacy change, not a DoD gate |
| AVI-5 / DANA-4 / MIR-14 progress opens wrong album, counts drift, dead end | partly R5 (states only) |
| UI1 album mode, UI4 sticky compact header + ⋯ menu | missing |
| UI2 Adjust drawer, D15 "edit everything else" (add back / remove from album) | missing (neither in R# nor non-goals) |
| D13 developer view contents, AVI-11, UI11 | partly R12 (tab exists, contents unspecified) |
| D19 album texts in `configs/wording/en.yaml` | partly R14: a second wording file `web/wording/en.json` (two sources) |
| D20 AI-written lines | covered as after launch (reason slot is API text); no action |
| G1 reasons, G2 people on picks, G4 face crops 404, G5 blurry missing, G9 Best N | missing from "Needed from spec-120"; spec-118 not listed as a dependency |
| OQ report / MIR-9 report a photo + contact (spec-120 R15) | missing |
| AVI-12, UI6, UI8 person page | partly R10 (grid only) |
| DANA-10 phone upload (screen lock, no folders on Android) | partly R4 |
| MIR-8 "everyone shown agreed", hide not-picked people shots; G12 showcase run predates people fix | partly R13 / Open |
| DANA-14/16 jargon, plurals; AVI-22 star legend; UI9/13/14; DANA-7 2-3 columns; G6 undated; G11 in_album; G14 face boxes; album rename (T6.7a) + MIR-18 breadcrumb; MIR-20 email-me | missing / partly, Low |
## Fixes, ranked
**High**
1. D18: free a slot (merge R6 into R11, see below) and make new **R6**: "Save photo and Save Best N on phone and desktop; create / turn off a share link per album that opens without an account; privacy page says shared photos are visible to link holders." Test `share.spec.ts`. Remove save/share from Non-goals; if the share plan stays separate, list it in DoD as a launch blocker.
2. R5 append: "'Open the album' opens this upload's album; uploaded → analysed → in album counts shown with the reason for each drop; every state links back to Albums." Test: progress e2e asserts album id and counts.
3. "Needed from" list: add spec-118 (Best N rank, reasons, G1/G9) and API gaps G2 people per pick, G4 face crops, G5 blurry photos in left-out. R10 test: every person card shows a face crop.
4. R11 rewrite (absorbs R6): "Albums list with state per card; delete hides at once, 'Deleted, restorable until <date>' card with Restore, 'delete for good now', still counts this month; account delete stops a running job; typed name ignores case; dialogs fit 390 px."
5. R7 prepend (UI1/UI4): "Inside an album the frame belongs to it: sticky 56 px header (back, title, dates, count, size switch, Reasons, ⋯ = rename / re-run / delete), sections Photos / People / Left out / Developer as rail (desktop) or bottom bar (phone)."
**Medium**
6. R7 append: "Reasons visible without hover on touch; faces named only when detected; scene rule said as 'up to 2 per scene'; a day with no pick says why."
7. R12 append: "one time-estimate function; photo position counted within the chosen tier; quota computed from the albums listed; failed and deleted albums counted per the owner's answer" (ask OQ failquota/failquota2 now).
8. R14: wording built from `configs/wording/en.yaml` (D19), one source; add "no GPU / px / near-duplicate / Clerk in user text; plurals and units checked" to `copy.test.ts`.
9. R2/R3 append: privacy lists originals 7 d, 2048 copies, 30-day deleted copy, backups, share links; consent shows its date and says where faces are processed and covers children/friends.
10. R8 append (merges the report flow): "'Report this photo' with optional contact and what happens next" (settle OQ report).
11. R12 append (D13): "Developer tab: scores, per-step decisions, run step timings; readable 2-column details in the photo view."
12. Adjust / add back / remove from album: add to R9 ("Add back from Left out, Remove from album, both undoable") or list Adjust in Non-goals explicitly.
13. R10 append: "person page shows only that person's photos with the count; inline rename." R4 append: "warn to keep the screen on; no folder picking on Android."
14. R13 append: "everyone shown agreed; not-picked shots of people hidden; showcase albums re-run after the people fix (G12)."
**Low** (one line each in R7/R9/R15, no new R#): star legend; one New album entry; 2-3 columns at 390 px; undated photos in a "No date" group; site never reads `in_album`; album rename R# + breadcrumb (T6.7a); "Email me" unticked; Left out reasons as group headings.
Cap: net 15 stays (R6 → save/share, old R6 into R11; report into R8; Adjust into R9; Low items as clauses).
