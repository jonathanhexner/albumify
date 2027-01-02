# Avi (photo enthusiast, desktop first): mock v7 + four new screens, 2026-12-20

Tester: user agent "Avi" (45, serious hobby photographer, 1,000-photo trips). Saved from the agent's final message
(the agent could not write files). Scripts `avi_walkthrough.py`, `avi_scene_check.py`; 47 screenshots, `log.json`,
`log_phone.json` in this folder (not in git).

**Result:** 24/24 attempted; 20 found (3 partly); 6 worked as Avi expected. Issues: 6 High, 12 Medium, 8 Low.
Caveat: without `slovakia.json` and its contact sheets, Scenes, Left out, Developer tab, re-run, merge, not a person,
smaller groups and face boxes silently fall back to the fake albums (8 of 24 features unreachable).

| Id | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| AVI-1 | High | Whole mock | 8 of 24 features unreachable; Slovakia album missing; screens fall back silently | Same screens on fake albums or a fake `slovakia.json`; say "needs data" |
| AVI-2 | High | Best N | 10/30/All (60 on Slovakia path); welcome text and gold stars assume 10/30 | 5/10/20/30/50/All everywhere |
| AVI-3 | High | Delete | "removed for good", stays listed, no Restore, no 30-day row; quota question still "open" | Rewrite dialogs; Deleted card with Restore; 30-day row; move to decided |
| AVI-4 | High | Reasons | Random templates contradict the photo ("clear faces" with no people, "only photo of this place" twice) | Reasons from the photo's facts; rule: name faces only if detected |
| AVI-5 | High | Upload → job → album | 242 → 245 → 238 photos; "Open the album" opens Budapest | Drive job/done from the upload; explain drops; open the right album |
| AVI-6 | High | Best 30 | Summit day (88 photos) missing while a 15-photo scene has one; 5 from one scene despite "max 2" | Apply caps to fake data; "not in Best N because…" per missing day |
| AVI-7 | Medium | Quota | "2 of 3 albums · 1,193 photos" doesn't match the cards; "All 3 albums" with 4 listed | Show creation date; compute quota from cards |
| AVI-8 | Medium | Estimates | Four different time claims; upload time not measured | One estimate function; measured or hedged upload time |
| AVI-9 | Medium | Full view | No 2048 px sign; "smaller copies"; G7 says displays for picks only; walks "Rank 7 of 62" | Displays for all; navigate within Best N; "Rank 7 of 30" |
| AVI-10 | Medium | Left out | 4 unopenable thumbnails; "Blurry" contradicts the dev note | Open them; make Left out reachable |
| AVI-11 | Medium | Developer view | Toggle does nothing; no per-step timings | Scores + decisions; "Run steps" card |
| AVI-12 | Medium | Person page | 33 photos on card, 8 shown, some of others | Only that person's photos with count |
| AVI-13 | Medium | People scope | Split / move / someone new / undo shown as launch; "Needs a look" not "Smaller groups"; count ambiguous | Mark after launch; one name; clear count |
| AVI-14 | Medium | Re-run | "Choose again on the GPU", inert; no state for 3 of 3 or after day 7 | "Re-run with another style"; quota + days left; disabled with reason |
| AVI-15 | Medium | Scenes | Scene totals don't add up (772 of 812 …) | "Other / set aside: N" or fix data |
| AVI-16 | Medium | Example album | Signed-out browsing flips to signed in | Keep signed-out state |
| AVI-17 | Medium | Sign-off facts | "Jun 2026" vs August photos; "Sat 14 Jun" is a Sunday; 29 vs 95 scenes; Budapest dates differ | Use the run's real facts |
| AVI-18 | Medium | Sign-off people screen | "2 selected · MERGE" with no select; floating "Not a person"; rename on one only | Ticked cards, action bar, pencil on every name |
| AVI-19 | Low | Upload | 25 MB per-file limit not in owner decisions; RAW not mentioned; "0.0 GB"; "See which" inert | Confirm limit; fix labels |
| AVI-20 | Low | Phone album | Reasons button hidden; subtitle cut off | Show; wrap |
| AVI-21 | Low | Styles | Sign-off screens dark/teal vs website light/blue/gold | One style |
| AVI-22 | Low | Gold star | No legend | Add legend |
| AVI-23 | Low | Download album | Opens the open-questions dialog | Real download or remove |
| AVI-24 | Low | Privacy | No page; 30-day copy not covered | Privacy page |
| AVI-25 | Low | Mock quirks | No viewport tag; "M" button covers the Photos tab | Fix |
| AVI-26 | Low | Email sign-in | No "check your inbox" step | Add it |

## Top 3 for Avi
1. Trustworthy, reachable "why": reasons from the photo's facts, Left out side by side, why a day is missing (4, 6, 9, 10).
2. One consistent set of numbers across screens: Best sizes, counts, one estimate, quota from cards (2, 5, 7, 8, 15).
3. A mock where expert features click, scoped to launch (1, 3, 11, 13, 14).
