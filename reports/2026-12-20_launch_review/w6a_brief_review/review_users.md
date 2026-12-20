# W6a brief: user review of the four phone mocks, 2026-12-20

Reviewed: `specs/120-public-api-accounts/w6a_brief.html`, section "What the website will show with it" (album grid,
full view, progress, account usage). Opened in Chromium (Playwright) at phone 390x844 (is_mobile, has_touch) and
desktop 1400x900, light and dark. 20 screenshots in `users/` (disk only, not in git): `{phone,desktop}_{light,dark}_mocks.png`
and `..._mock1..4.png`.

Rendering notes: the mocks are drawn in fixed dark "phone" colours, so light and dark look the same inside the phone
(fine). The brief has no viewport meta tag, so on a real phone it renders as a 980 px page shrunk to fit: the drawings
are tiny (reason text 8.5 px, Best buttons 34x25 px). That is a brief problem, not a website problem (see DANA-W-7).

Owner decisions checked: Best 5/10/20/30/50 + All, default 30 (shown); tap opens 2048 px copy, location removed
(shown as "full quality"; location not mentioned); display copies for every photo (implied by All); owner-only links
that expire after 1 hour (not shown anywhere); 3 albums / 3,000 photos a month (shown).

Code check behind AVI-W-1: the pipeline's real pick reasons are `"Best in cluster (score 0.78)"`, `"Rank 2 in cluster
(...)"`, `"Outranked (...)"` (`sim_bench/pipeline/steps/select_best.py:396-404`). Nothing in the code turns them into
"Sharpest of 4 nearly the same" or "Everyone's eyes open", and no W6a task (T6.1-T6.4) adds that.

---

## Dana (38, not technical, phone only, ~400 family photos)

Overall: the album screen is now what she wanted: a big "30" already on, three photos a row, a short reason under each.
Her main need is still missing: she cannot get a photo to her family.

| Id | Sev | Screen | Problem | Fix |
|---|---|---|---|---|
| DANA-W-1 | High | Full view | No Save or Share button. Saving the best photos to send to family is why she came; the brief leaves it "not decided". | Put "Save to phone" in the full view (the 2048 px copy makes it possible), and "Save Best N" on the album. Decide before launch. |
| DANA-W-2 | Medium | Full view | Links expire after 1 hour and work only for her. If she copies a photo's address and sends it in WhatsApp, her family gets an error and she won't know why. | Ties to DANA-W-1: give a real Save button, and if a link is ever copied show "Only you can open this link. To send a photo, use Save." |
| DANA-W-3 | Medium | Album grid | Best size buttons are short (25 px tall in the drawing, about 40 px at real size) and six sit in one row. Earlier DANA-12 asked for 44 px targets. | Buttons at least 44 px tall in the website spec. |
| DANA-W-4 | Low | Progress | "You can close this page; we'll keep going." does not say how she will know it is done, or where to find it again. | "We'll email you when it's ready. It will be in My albums." (or whatever the website will do). |
| DANA-W-5 | Low | Album grid | "29 scenes, at most 2 photos from each": "scenes" is our word, not hers. | "From 29 moments of the trip, up to 2 photos each", or drop the line for the casual view. |
| DANA-W-6 | Low | Usage | Does not say what happens when the 3 albums are used, or whether a deleted album still counts (earlier DANA-13). | One line: "After 3 albums you can start again on 1 Jan. Deleted albums still count this month." |
| DANA-W-7 | Low | Album grid (drawing) | Reason text under photos is very small (8.5 px in the drawing); the brief itself has no viewport tag, so on a phone everything is shrunk. | Website: reason text at least 12-13 px. Brief: add the viewport tag. |

Counts: High 1, Medium 2, Low 4.

---

## Avi (45, serious hobby photographer, 1,000 photos)

Overall: Best sizes, "12 of 30" and a reason on every photo are what he asked for. He does not trust the reasons or the
numbers yet: the reasons sound like judgements the app does not make, and the four screens disagree with each other.

| Id | Sev | Screen | Problem | Fix |
|---|---|---|---|---|
| AVI-W-1 | High | Album grid, full view | The reasons ("Everyone's eyes open", "Best light at the lake", "Best of the summit") are not what the pipeline produces. Real reasons are "Best in cluster (score 0.78)". No W6a task writes plain-language reasons, so the website will show either the raw text or invented claims. "Best light" claims a lighting judgement nothing measures. | Add a task: turn each pick's real decision into a short true sentence (e.g. "Sharpest of 4 near-identical photos", "Only photo of this moment", "Best faces of 3"). Only use claims the scores back up. Change the mock to those sentences. |
| AVI-W-2 | Medium | Full view | Says "full quality", but it is a 2048 px copy, and originals are deleted after 7 days. A photographer will take "full quality" to mean the original. The owner decision says "high quality". | Label "High quality (2048 px)". Somewhere visible: "Originals are kept for 7 days." |
| AVI-W-3 | Medium | Usage vs album, progress | Numbers disagree across screens: Usage says 1 of 3 albums and 242 of 3,000 photos, but the grid shows a 715-photo album (High Tatras) and progress shows a 242-photo album (Crete) still running. Both cannot be this month's only album. | Use one story in the four mocks: e.g. High Tatras done (715) + Crete running (242) = 2 of 3 albums, 957 of 3,000 photos. |
| AVI-W-4 | Medium | Full view | Shows a scene name ("Old town, morning"), but the API example has `scene_name: null` and nothing in W6a names scenes. | Show what the API gives (date and time, "scene 7 of 29") or add scene naming to a task. |
| AVI-W-5 | Medium | Album grid ("All") | With All on, nothing marks which photos were picked and which were not, and a not-picked photo has no "why it was left out". The full-view counter in All mode is not defined ("12 of 715"?). | In All: mark picks (badge or outline), show "Not picked: a sharper one was chosen" style reasons (the pipeline has these), counter "12 of 715". |
| AVI-W-6 | Low | Full view | No camera details (shutter, focal length) or score. He'd like to see them but accepts the developer view for that. | Optional "Details" fold, later. |
| AVI-W-7 | Low | Album grid (drawing) | The 6th tile ("Sharpest of 3") is drawn wider than the others and breaks the grid line. | Fix the drawing (`min-width:0` on grid items). |

Counts: High 1, Medium 4, Low 2.

---

## Miriam (52, privacy-cautious parent, photos of her children)

Overall: nothing on the four screens is unsafe, but nothing tells her it is safe. The good decisions (owner-only links,
1-hour expiry, location removed) are invisible to her; retention and face grouping are not mentioned at all.

| Id | Sev | Screen | Problem | Fix |
|---|---|---|---|---|
| MIR-W-1 | High | All four | No screen says who can see the photos. "Only you can see this album; photo links expire after an hour" is the owner's decision but appears only in the brief's engineering numbers. | One quiet line on the album and full view: "Only you can see these photos." Link on it to a short privacy page. |
| MIR-W-2 | High | Usage / account | Nothing says how long photos are kept: originals 7 days, display and 2048 px copies until the album is deleted, deleted albums kept 30 days. | Add "What we keep" to the account screen: each item with how long, and a "Delete everything" link. |
| MIR-W-3 | Medium | Full view | Location removal is not mentioned. She will wonder if a photo she saves still carries her home address. The brief also says the pipeline keeps its own copies with location, and she is not told that or for how long. | Full view or privacy page: "Location is removed from photos you view or save." Say how long the pipeline's copies with location are kept, and delete them with the originals. |
| MIR-W-4 | Medium | Progress | "Faces found" and "Grouping people" on photos of her children, with no word on what face data is made, who sees it, or how to turn it off. | A "What is this?" note on those steps: faces are grouped only inside your album, never shared or used to train, deleted with the album. |
| MIR-W-5 | Medium | Album grid | Reasons name people ("Noa and Avi together"). Fine for the owner, but if a Save/Share feature arrives (DANA-W-1), names must not travel with the photo. | Requirement on the future Save/Share: no names or reasons in the saved file. |
| MIR-W-6 | Low | Full view | Shows the date and time; the place name ("Old town, morning") may make her think location is kept. | If scene names are added (AVI-W-4), make sure they don't come from GPS, or say so. |

Counts: High 2, Medium 3, Low 1.

---

## Earlier issues (Dana's review of mock v7, `dana/report.md`): fixed / not fixed

| Earlier issue | Status in these four screens |
|---|---|
| Best only 10/30/All (contradiction list) | **Fixed.** 5, 10, 20, 30, 50, All; 30 on by default. |
| No sign the full view is full quality; 2048 px only for picks | **Fixed, wording off.** A 2048 px copy for every photo; the label says "full quality" where it should say "high quality" (AVI-W-2). |
| DANA-11 "27 of 33" inside Best 30; no swipe | **Fixed.** "12 of 30" and swipe. Counter in All mode not defined (AVI-W-5). |
| DANA-6 reasons only on hover | **Fixed.** A reason under every tile and "Why it's in" in full view. The reasons drawn aren't ones the pipeline makes yet (AVI-W-1). |
| DANA-4 progress shows another trip | **Half fixed.** Progress shows the album's own name and count ("Family trip, Crete", 242). The "Open the album" step that opened Budapest isn't drawn, so it can't be checked. |
| DANA-7 one photo per row | **Fixed.** Three a row on a phone. |
| DANA-1 no save or share | **Not fixed.** Still "not decided" (DANA-W-1). |
| DANA-12 tap targets 13-20 px | **Not fixed.** About 40 px tall at real size (DANA-W-3). |
| DANA-13 retention copy contradicts itself | **Not fixed, not addressed.** No retention text on any screen (MIR-W-2, DANA-W-6). |
| DANA-14 jargon (2048 px, near-duplicates) | **Mostly fixed.** "2048 px" is only in captions; "nearly the same" replaces "near-duplicates". "Scenes" remains (DANA-W-5). |
| DANA-5 mock has no viewport tag | **Still true for the brief** (DANA-W-7); low weight here because these are drawings, not the app. |

## Totals

| User | High | Medium | Low |
|---|---|---|---|
| Dana | 1 | 2 | 4 |
| Avi | 1 | 4 | 2 |
| Miriam | 2 | 3 | 1 |
| **All** | **4** | **9** | **7** |

Top changes for the brief: (1) add a task for true plain-language reasons (AVI-W-1); (2) decide Save to phone (DANA-W-1);
(3) one privacy-and-retention line on the screens plus "What we keep" on account (MIR-W-1, MIR-W-2); (4) make the four
mocks' numbers agree and say "high quality" (AVI-W-2, AVI-W-3).
