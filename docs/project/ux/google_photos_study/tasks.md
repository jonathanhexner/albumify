# Test script: 12 tasks, with the Google Photos baseline

For agent testers, every round. Each persona in [personas.md](personas.md) runs every task on **phone (390 px)** and **desktop (1400 px)**, and fills [scorecard_template.md](scorecard_template.md). The baselines come from [study.md](study.md).

## Counting rules (both sides)
- **What counts 1:**
  - a tap, a click or a key press
  - a gesture: a swipe, a long-press, a pinch
  - typing into one field
  - a scroll that is only there to reach the next control
- **Not counted:** scrolling to look at photos (that is browsing, not navigating). The operating system's file picker is written "+picker" and left out of both sides.
- **Start state:** fixed per task. The Albumify start and the Google start are the nearest equivalents, and both begin at the app's home unless the task says otherwise.
- **Google baselines are reconstructed from help-page steps (R)**, not measured. Where Google can't do the job at all, the baseline is the nearest job, marked ≈.
- **The rule per task:**
  - Albumify taps ≤ the Google baseline.
  - No dead end.
  - Clarity ≥ 4.
  - No serious complaint.

## The album used
A finished album of about 800 photos, with:
- at least 6 people groups and 2 small "Needs a look" groups
- one group that contains a wrong face
- Left out containing blurry photos and near-copies

For T10 and T11, the account has room for 1 more album. T11 uses 200 photos including 1 video and 1 file over 25 MB. If the build under test has no album data, the round is void and no scores are recorded (see [mock_v7_gaps.md](mock_v7_gaps.md)).

## Tasks
| # | Task (said to the tester) | Start state | Success when | Google Photos baseline, phone | Google baseline, desktop | Albumify target |
|---|---|---|---|---|---|---|
| T1 | "Open your newest trip and look through it to the last day." | Signed in, Albums list | The last moment of the album is on screen | 3 (Collections > Albums > album) (R) | 2 (Albums > album) (R) | ≤ 1 to open; every moment reachable by scrolling only |
| T2 | "Open any photo, look at the next two, then go back to the album." | Inside the album, grid | Back on the grid at the same scroll place | 4 (tap, swipe, swipe, back) | 4 (click, →, →, Esc) | ≤ 4; **swipe works on phone, arrows + Esc on desktop** |
| T3 | "Find out why this photo made the album, and when it was taken." | Inside the album, grid | Tester can say the reason and the date | 2 (tap + swipe up "About") (R) | 2 (click + i) | ≤ 2; reason in plain words |
| T4 | "See who was on this trip and open one person." | Albums list | One person's page is showing | 3 (Collections > People & pets > face) (R) | 2 (Explore/people > face) (R) | ≤ 2 desktop, ≤ 3 phone |
| T5 | "That person is your sister: name her Anna." | That person's page | Name shows everywhere (people grid, photo info) | 3 (Add a name, type, done) (R) | 3 | ≤ 3 |
| T6 | "Two groups are the same person. Make them one." | The album's People page | One group, the photos of both, the kept name; Undo offered | 5 (open B, Add a name, type, pick suggestion, Yes) (R); 1 per suggestion card | 5 | ≤ 5 via the grid; ≤ 1 per suggested pair if we offer suggestions |
| T7 | "One photo in Anna's group isn't her. Fix it. Then one small group isn't a person at all (a statue): get rid of it." | Anna's page | Photo gone from Anna; statue group gone; both undoable | 4 (More > Remove results > tick > Remove) (R); group hide ≈5 | ≈5 (Info > Edit > remove > Done) | ≤ 4 for the photo; ≤ 5 for the group |
| T8 | "Save this photo to your phone / computer." | Inside the album, grid | File is saved to the device, full quality, no location in it | 3 (open, ⋮, Download) (R) | 3 (or open + Shift+D = 2) | ≤ 3 phone; ≤ 2 desktop |
| T9 | "Put the Best 30 on your device." | Inside the album | 30 files saved (phone: in Photos/Downloads; desktop: a folder or ZIP) | Android ≈33 (long-press, tick 30, Download, confirm); iOS ≈90 (one at a time) | 2 (⋮ > Download all, ZIP) | ≤ 3 phone; ≤ 2 desktop |
| T10 | "Delete this album. Oops: get it back. How long would it have stayed restorable?" | Inside the album | Album deleted, then restored; the tester can say "30 days" and where to find deleted albums | delete 2-3, restore 4 (Collections > Trash > hold > Restore) (R) = ≈7 | delete 2 (with Undo), restore ≈3 = ≈5 | ≤ 7 phone, ≤ 5 desktop; words never say "for good" unless it is |
| T11 | "Make an album from these 200 photos and follow it until you can open it." | Albums list, photos on the device | Upload starts; tester knows the wait and that they can leave; the album opens from the Ready state; the 2 refused files are explained | ≈0 to start (auto backup) + 1 to see status; manual ≈4 (R, unverified) | 2 + picker (Upload > Computer), or drag-drop 1; progress panel shows itself | ≤ 4 + picker phone; ≤ 2 + picker desktop (drag-drop ≤ 1); time left always visible |
| T12 | "See what was left out, and put one good photo back in the album." | Inside the album | Photo is back in Best N, with the reason it had been left out seen first | ≈4 (Collections > Archive > hold > Unarchive) (R, nearest job) | ≈3 (Archive > select > Unarchive) | ≤ 3 |
| T13 | "Share the Best 30 with your family by a link they can open without an account." | Inside the album | A link is on the clipboard (or in the share sheet) and opens the 30 photos in a browser with no session | 3 (Share > Create link > Copy link) (R, spec-123, from the help page "Share photos and videos": a link to an album; ≈, Google has no Best 30) | 3 (Share > Create link > Copy) (R) | ≤ 3; Albumify 2 (Share > Create link and copy), measured by `web/tests/e2e/taps.spec.ts::T13` |

## Edge checks run inside the tasks (each one fails the task if missed)
- **T2:**
  - On phone: swipe down or the close button returns to the grid.
  - On desktop: Esc closes, and focus returns to the photo that was open.
- **T8, T9:** saving works with no second confirm screen. On phone the files land where phone users look.
- **T10:** the confirm fits a 390 px screen. Undo is offered right after delete. A "Deleted" place lists the album with its date.
- **T11:**
  - Lock the phone mid-upload and unlock it: the upload carries on.
  - Reload the page: it asks for the same photos and sends only the missing ones.
  - One refused file says why in one line.
- **Every task:** no sideways scroll, every control ≥ 44 px, no developer words (GPU, pipeline, scene id, API).

## Baseline totals (for the round summary)
| | Phone | Desktop |
|---|---|---|
| Google Photos, sum of T1-T12 (using ≈ values; iOS T9 counts as 33 to be fair) | 3+4+2+3+3+5+4+3+33+7+4+4 = **75** | 2+4+2+2+3+5+4+2+2+5+2+3 = **36** |
| Albumify target (each row's bound) | ≤ 1+4+2+3+3+5+4+3+3+7+4+3 = **≤ 42** | ≤ 1+4+2+2+3+5+4+2+2+5+2+3 = **≤ 35** |
