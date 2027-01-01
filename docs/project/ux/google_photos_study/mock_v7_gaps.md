# Mock v7 vs Google Photos: where we are worse today

Walked 2027-01-01. The file is `D:\sim-bench-117\docs\project\website_mock.html` (v7). I walked it with Playwright at **390 × 844** (touch) and **1400 × 900**, and read its code for the flows that only run with album data.
- Taps are counted by the rules in [tasks.md](tasks.md). Google baselines come from [study.md](study.md).
- **Screenshots:** `D:\sim-bench-117\docs\project\ux\google_photos_study\screenshots\` (phone_* and desk_*).
- **Photo check:** as opened from the repo, the mock shows **only drawn placeholder pictures and drawn faces, no real photos**. Its real-photo mode needs `slovakia.json` plus contact sheets `a/N.jpg` next to the file, and neither exists in the repo. The screenshots are therefore safe to keep in this folder. They are untracked (.gitignore covers images); don't force-add them.

**Verdict: the floor is not met.** 5 of 12 tasks fail on phone (T2, T4, T8, T9, T10) and 5 of 12 on desktop (T4, T8, T9, T10, T11). Three of the failures are dead ends: Save photo, Save Best N and Restore.

## Per task
M = the mock's taps; GP = Google Photos baseline (R = reconstructed from help-page steps).
| Task | Phone: M vs GP | Desktop: M vs GP | Result | What's worse than Google |
|---|---|---|---|---|
| T1 open album, browse | 1 vs 3 | 1 vs 2 | ✔ pass | Phone grid is **one photo per row**: Best 30 is about 8 screens (page height 7,092 px); Google's grid shows ~4 columns |
| T2 photo, next ×2, back | 4 vs 4 | 4 vs 4 | ✘ phone | **Swipe does nothing** (measured: a swipe left stayed on "22 of 62"); only the ‹ › buttons work. No swipe-down to close, no pinch zoom. Desktop: arrows + Esc work ✔ |
| T3 why + when | 1 vs 2 | 1 vs 2 | ✔ pass | Better than Google: "Why this photo" shows on open. But grid reasons are hidden by default (desktop "Reasons" toggle) and **can't be shown at all on phone** (the spec says visible without hover) |
| T4 open a person | 4 vs 3 | 3 vs 2 | ✘ both | Phone: **the album bar (Photos · People · Left out) isn't sticky.** It sits at the end of the page (measured at y = 7,012), and the header scrolls away too. Desktop: one more click than Google's people page |
| T5 rename | 3 vs 3 | 3 vs 3 | ✔ pass | No name suggestions as you type. Two different rename forms: "Add a name" + "Save name" in the demo album, a ✎ title in the data album |
| T6 merge | 5 vs 5 (grid) · 4 (person ⋯) | same | ✔ pass* | Better than Google: Undo exists, Google can't undo a merge. Missing: Google's 1-tap **Same / Different / Not sure** for the "Needs a look" groups. *Data album only (see G6) |
| T7 wrong photo; statue group | 2-3 vs 4 · 2 vs 5 | same | ✔ pass* | "Not this person" / "Move to…" chips on tiles are about 22 px high, well under 44. *Data album only |
| T8 save one photo | **dead end** vs 3 | **dead end** vs 2 | ✘ both | **No Save/Download in the photo view at all**; the spec requires "Save photo" |
| T9 save Best 30 | **dead end** vs ≈33 | **dead end** vs 2 | ✘ both | Album ⋯ → "Download album" opens the mock's *Open questions* panel. The spec requires "Save Best N" |
| T10 delete, restore, how long | 4 + **dead end** vs ≈7 | 4 + **dead end** vs ≈5 | ✘ both | Confirm says **"Every photo, face group and name in it is removed for good"** and asks for the name to be typed. There is no Undo, no Deleted list and no Restore. Account says deleting "can't be undone". Both contradict the spec's 30-day restore, and Ruth can't answer "how long" |
| T11 upload 200, follow to Ready | 4 + picker vs ≈4 | 3 + picker vs 2 (drag-drop 2 vs 1) | ✘ desktop | Extra "Make album" confirm after the checks. Phone: "Make album" is below the fold (y ≈ 1,100), so a scroll is needed. Progress is **better** than Google (steps, time left, "You can close this page", "Email me") |
| T12 left out, add one back | 3-4 vs 4 | 2 vs 3 | ✔ pass* | "+ Add back" on a tile shows only on hover, so it is invisible on a phone (you must open the photo). On phone, reaching the "Left out" tab needs the scroll to the page end (see T4). *Data album only |

## Gaps ranked by severity
| # | Sev | Gap | Tasks | Fix (pick so the count is ≤ Google) |
|---|---|---|---|---|
| G1 | **serious** | No "Save photo" in the photo view | T8 | A visible **Save** button in the photo bar (phone bottom bar, desktop top-right) + **Shift+D**. That makes 2 taps, better than Google's 3 |
| G2 | **serious** | "Save Best N" is a dead end | T9 | Album header: **"Save Best 30"** (follows the size switch). Phone: one file each, via the share sheet (see R8). Desktop: one ZIP. 1-2 taps, beating Google's ≈33 on phone |
| G3 | **serious** | Delete is "for good", with no Undo, Deleted list or Restore; the words contradict R11 | T10 | Words: "Moved to Deleted. You can restore it until 31 Jan." Add an **Undo** snackbar, and a **Deleted** section in Albums with **Restore** (spec R6/R11). Keep typing the name only for "Delete for good now". Fix the Account copy ("can be undone for 30 days") |
| G4 | **serious** | Phone photo view can't be swiped | T2 | Swipe left/right, swipe down to close, pinch to zoom, tap to hide the bars. Keep the ‹ › buttons for desktop |
| G5 | **serious** | Phone album frame not sticky: the header and the Photos · People · Left out bar scroll away | T4, T12, T1 | Make both sticky (R7 says "compact sticky header"; the bottom bar has `position: sticky` but sits at the end of the page). Then T4 is 3 on phone |
| G6 | **serious (for testing)** | From the repo, the mock has no album data, so merge, not a person, fix faces, Left out and Scenes can't be reached. The demo album shows only Photos · People, and T6, T7 and T12 are dead ends for an agent tester | T6, T7, T12 | Ship a **drawn-data album** (placeholder pictures, no real photos) that uses the data album's code paths, so agent rounds can test them. Until then T6, T7 and T12 were scored from the code |
| G7 | minor | Desktop: reaching one person is 3 clicks vs Google's 2 | T4 | A **face strip** on the album's Photos page ("In this album: ○○○○ See all"). Then it's album + face = 2 |
| G8 | minor | Upload has one more click than Google (the "Make album" confirm); drag-drop is 2 vs 1 | T11 | Start sending as soon as files pass the checks, with the cost line and **Cancel** shown inline. Or make the one confirm the picker's own button ("Upload 242 photos"). Allow a drop onto the Albums page |
| G9 | minor | Controls under 44 px: header back/forward 34, avatar 28 × 34, the Best switch 32 tall, photo Close/Info 40, tile ⋯ 26, tile chips about 22 | all | 44 px minimum (R15); Google uses 48 dp |
| G10 | minor | Developer words and odd words: "runs on a GPU in the cloud", "Choose again on the GPU" (album menu), "queued behind 0 other albums", "Scenes", "About 15 minutes on a GPU" | T11, menus | "Re-run in another style", "Your album is next", "moments". No GPU anywhere a user reads |
| G11 | minor | Phone grid has one photo per row (long scroll); people grid has 2 columns | T1, T4 | 3 columns for photos and 3 for faces at 390 px, with the reason as one line under each photo |
| G12 | minor | Hover-only controls (tile "+ Add back", grid reasons) can't be seen on touch | T12, T3 | Always visible on touch (`@media (hover:none)` covers only the ⋯ today) |
| G13 | minor | No 1-tap same/different confirm for small groups | T6 | A "Needs a look" card: big face, "Is this Anna?" **Yes / No / Skip** (the Google Photos cards and Facebook tag review) |
| G14 | minor | Rename gives no suggestions, and the two forms differ | T5 | One inline ✎ name field; suggest names already used in this album |
| G15 | minor | Error and empty states missing: monthly limit reached (with reset date), offline / connection lost mid-upload, expired photo link, no faces found (People empty), nothing left out, and the album page for a deleted album | T11, all | One line each, in the shape state word + reason + one fix (see study.md §l). Words in `web/wording/en.json` (R14) |
| G16 | minor | Best sizes are 10 / 30 / All; the spec says 5 / 10 / 20 / 30 / 50 / All | T1, T9 | Match the spec |
| G17 | minor | Upload words: "Drop photos here, or choose a folder" on phone; "3 of 3 albums used after this one" next to "uses 1 of your 3 albums" | T11 | Phone: "Choose photos". One usage sentence only |
| G18 | minor | Desktop keys: arrows and Esc only. No `i` (info), no Shift+D, no photo multi-select | T2, T3, T8 | Add `i` and Shift+D (Google's keys). Multi-select can wait, since Save Best N covers the need |
| G19 | minor (mock only) | No `<meta name="viewport">`, so a real phone renders the mock at 980 px | all | Add it to the mock. The Next.js site has one by default |
| G20 | minor | Account says "Your albums are private. There is no sharing link.", but share links ship at launch (spec-123) | T10 (Ruth) | Update when spec-123 lands |

## Design critique (impeccable `critique`, read-only)
- **How it was run:**
  - The skill's setup wants a `PRODUCT.md`. None exists, and this task may not write outside this folder, so its `teach` step was skipped.
  - The deterministic detector (`npx impeccable --json`, run on a copy) found **0 patterns**, because the mock draws its screens in JavaScript and the static HTML is nearly empty.
  - The heuristic review below is one reviewer's pass, not the skill's two isolated assessments.
- **Nielsen heuristics, 0-4 each:**

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 3 | Progress screen is strong; the album frame scrolls away on phone |
| 2 | Match with the real world | 2 | GPU, scenes, "Choose again on the GPU" |
| 3 | User control and freedom | 2 | Undo on people edits is good; delete is permanent, no restore, no swipe |
| 4 | Consistency and standards | 2 | Google patterns missing (swipe, Download in ⋮, Trash); two rename forms |
| 5 | Error prevention | 3 | Upload checks and typed confirm; typed confirm is too heavy for a soft delete |
| 6 | Recognition over recall | 3 | Reasons shown in the photo view; hidden in the grid |
| 7 | Flexibility and efficiency | 2 | No Save shortcut, no `i`, no multi-select |
| 8 | Aesthetic and minimalist | 3 | Calm and readable; phone tiles oversized |
| 9 | Error recovery | 2 | Failed-job screen is good; no restore; missing error states |
| 10 | Help and documentation | 3 | "How it works", inline question chips |
| | **Total** | **25 / 40** | Typical product, not yet excellent |

- **What works:**
  - The progress screen: named steps, time left, "You can close this page", "Email me".
  - "Why this photo" on open.
  - People edits with Undo.
  - Left out grouped by reason, with the kept near-copy first.
- **Biggest opportunity:** close G1 to G5. Once they are closed, Albumify beats Google on T1, T3, T7, T9 and T12 and ties the rest.
