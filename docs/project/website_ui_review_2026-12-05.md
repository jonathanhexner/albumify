# Albumify mock: UI review and recommended organization

Reviewer stance: one design, opinionated. Screens referenced by their screenshot name (desk_album, phone_person, ...).

**The one-sentence verdict:** the mock treats an album as a *page inside the account*. It needs to be a *place you enter*: once you open an album, the whole frame (rail, header, bottom bar) belongs to that album, and the account shrinks to an avatar.

---

## 1. Top issues, ranked

| # | What is wrong | Where | Why it hurts | Fix |
|---|---|---|---|---|
| 1 | Inside an album, the left rail still shows global items (Albums, New album, Account, How it works) plus the monthly usage meter, while the album's own sections (Photos / People / Left out / Developer) are tabs buried 360px down the page. | desk_album, desk_people, desk_leftout, desk_devtab | Two navigation systems on one screen, and the useless one has the prime position. Exactly the owner's complaint. | **Album mode** (section 2): the rail swaps to album sections. Global items collapse to the avatar menu + a back arrow. |
| 2 | "Adjust" is a 5-card wall (≈700px tall) inserted *above* the grid, pushing every photo off screen. | desk_album_adjust | You cannot see the effect of a slider because the photos are below the fold. A taste control with no visible feedback is a guess. | Right-side **Adjust drawer** (360px) beside a live grid; levels 1-3 inside, level 4 behind a confirm step, level 5 as a disabled teaser line. |
| 3 | Best 10 / 30 / All appears twice (segmented control under the tabs *and* "How many" in Adjust; the Adjust one adds Best 60, the bar does not). | desk_album_adjust | Same control in two places with different options = which one is true? | One **size switch** in the album header bar: `10 · 30 · 60 · All 302`. Remove "How many" from Adjust. |
| 4 | Album hero block (eyebrow date + run id, 48px serif title, stats row, Rename, red Delete) is ~200px tall and repeats on every album tab. | all album screens | Pushes the photo grid down on every section; a red destructive button is permanently in view next to the album you love. | Compact **album header bar** (56px, sticky): title + dates + count on one line. Rename / Delete / Re-run move into a `⋯` overflow menu. Run id only in Developer. |
| 5 | Character encoding is broken everywhere: "â†", "Â·", "â€"" instead of ←, ·, —, ✓. | every screen (back buttons, dates, job checkmarks, carousel arrows) | Reads as broken software; on the job screen the done ticks are garbage. | The file has no `<meta charset="utf-8">`; add it as the first line of `<head>`. |
| 6 | Person page leads with a text box + "Save name" button + three equal pills (Merge / Fix wrong photos / Not a person). | desk_person | Naming is a one-time action, fixing is rare; both outrank the photos. "Not a person" sits at equal weight with naming. | Title is click-to-edit inline ("Person 4 ✎"). One primary "Fix" button opens **fix mode**; Merge and Not a person live in `⋯`. |
| 7 | People list mixes "4 big" and "Smaller groups" with no hint which need attention; to merge you must open a person first. | desk_people | Merging is *the* People chore, yet it takes 3+ clicks per pair. | Add **Select** mode on the People grid: tick 2+ faces → "Merge" action bar. Smaller groups get a "Needs a look" label. |
| 8 | "Other photos of Person 4" (132) on the person page is full of near-duplicates. | desk_person | Long, repetitive scroll; it's really a "Left out" view filtered to one person. | Collapse near-duplicate stacks into one tile with a "+6" badge (same stack component as Left out). |
| 9 | Left out shows the same caption under every tile ("A stronger shot of this moment was kept"). | desk_leftout | Caption carries zero information per photo; it is already the group heading. | Drop per-tile captions; group headings carry the reason. Per tile show a hover "Add back" (+) button and a stack count. |
| 10 | Left out never shows *what* was kept instead. | desk_leftout | The user cannot judge the engine's choice without the winner beside it. | For near-duplicates, each stack's first tile is the kept photo with a gold star; the skipped ones follow. |
| 11 | Developer details in the photo viewer are a narrow orange table with labels wrapping mid-word ("composi/te", "sharpne/ss"). | desk_photo_dev, phone_photo_dev | Unreadable; the viewer side panel is 300px and labels are monospace. | Side panel 380px; developer block is a collapsible "Details for developers" section with a 2-column grid (label 40%, value 60%, no wrap, ellipsis + tooltip). |
| 12 | Photo viewer is a page inside the frame (rail + header stay), photo letterboxed in a 650px box. | desk_photo | Photo apps open photos full-bleed; here the photo is the smallest thing on screen. | Full-screen **lightbox overlay** (black, covers rail and header), info panel on the right toggled with "i". |
| 13 | "Show why" checkbox floats beside the size switch with no visible result in the grid. | desk_album | Unclear what it does; a checkbox is the wrong control for a view toggle. | Move into the header bar as a small toggle "Reasons" (icon: speech bubble); when on, each tile gets a one-line reason overlay at the bottom. |
| 14 | Upload button "New album" is in the top bar *and* the rail *and* as a dashed card on Albums. | desk_albums, every global screen | Three entries for one action; in album mode it's noise. | Global mode: rail item only (dashed card only as the empty state). Top-bar button removed. Album mode: none. |
| 15 | Mock toolbar takes 2 rows on desktop and 5 rows (≈180px) on phone. | all | The reviewer sees less of the product than of the tool; on phone the product starts at y=200. | One floating button (section 5). |

---

## 2. Information architecture

### (a) Global mode (outside any album)

Desktop, left rail 240px (collapses to 72px icon rail below 1100px):

| Order | Icon (word) | Label | Opens |
|---|---|---|---|
| 1 | photo-stack | Albums | Albums list (home) |
| 2 | upload | New album | Upload page |
| 3 | person | Account | Account + privacy |
| 4 | help-circle | How it works | How it works page |
| — | (bottom of rail) | Usage meter: "1,193 of 3,000 photos · 2 of 3 albums · resets 1 Jan" | Account |

Top bar (64px): logo left; avatar right. Nothing else. (Remove "2 of 3 albums this month" and the top New album button; the meter in the rail covers it.)

Phone: bottom nav, 3 items: Albums · New · Account. "How it works" goes inside Account.

### (b) Album mode (inside one album)

Entering any album (from Albums, from job "Open album", from a link) switches the frame. The rail is replaced, not extended.

```
DESKTOP — album mode (1300px)
+--------------------------------------------------------------------------------------+
| [←] Slovakia  18–29 Aug 2026 · 30 of 715 photos      [10|30|60|All] [Reasons] [Adjust] [⋯] (J) |  <- album header bar, 56px, sticky
+----------------+---------------------------------------------------------+-----------+
| RAIL 220px     |  GRID (fluid)                                           | ADJUST    |
|                |                                                         | DRAWER    |
| [grid]  Photos |  Thu 20 Aug   4 of 67                                   | 360px,    |
| [faces] People |  [###][#####][##][##]                                   | only when |
|      8         |                                                         | open      |
| [eye-off] Left |  Fri 21 Aug   4 of 75                                   |           |
|   out   413    |  [#######][#######]                                     |           |
| -------------- |                                                         |           |
| [code] Developer (only when developer view on)                           |           |
|                |                                                         |           |
|                |                                                         |           |
| (bottom)       |                                                         |           |
| Kept until     |                                                         |           |
| you delete ·   |                                                         |           |
| originals gone |                                                         |           |
| in 4 days      |                                                         |           |
+----------------+---------------------------------------------------------+-----------+
```

Exact placement:

| Thing | Where |
|---|---|
| Back to all albums | Left-arrow icon button at the far left of the album header bar (also the rail's top-left logo area is replaced by it). Tooltip "All albums". Esc does not trigger it. |
| Album title / dates / count | Header bar, left, after the arrow: title in serif 22px, then muted "18–29 Aug 2026 · 30 of 715 photos". Title click = inline rename. |
| Rail items (in order) | 1 Photos (icon: grid) → the picks grid. 2 People (icon: faces) with count badge "8" → People grid. 3 Left out (icon: eye-off) with count "413" → Left out page. Divider. 4 Developer (icon: code) → Developer page; only rendered when Developer view is on. |
| Best 10/30/60/All | Header bar, right group, segmented control. Visible on Photos only (hidden on People/Left out/Developer). Changing it updates the URL (`?n=30`). |
| Reasons toggle | Header bar, next to the size switch, Photos only. |
| Adjust | Header bar button "Adjust" (icon: sliders) opens the right-side **Adjust drawer**. It is a drawer, not a rail item and not a separate mode: it is a tool on the Photos grid. Opening it from People/Left out switches to Photos first. |
| Developer (when on) | Rail item 4 + per-photo details in the viewer panel + a tiny score chip on grid tiles (bottom-left, e.g. "0.61"). |
| Album actions | `⋯` overflow at the right of the header bar: Rename · Choose again on GPU (= Adjust level 4, opens drawer at that section) · Download album · Delete album (red, last, confirm dialog with typed album name). |
| Account in album mode | Only the avatar (32px) at the far right of the header bar. Menu: Account, How it works, Developer view on/off, Sign out. No usage meter, no New album. |
| Retention note | Rail bottom, muted 12px: "Originals deleted in 4 days". Turns amber in the last 48h. This is album-specific (the 7-day window also gates re-run), so it belongs here, not the account meter. |

---

## 3. Phone, album mode

```
PHONE — album mode (400px)
+----------------------------------+
| [←] Slovakia             [⋯] (J) |  top bar 56px; subtitle below in 12px:
|     18–29 Aug · 30 of 715        |  "18–29 Aug · 30 of 715"
| [10|30|60|All]        [Adjust ≡] |  chip row 48px, sticky, Photos only
+----------------------------------+
| Thu 20 Aug  4 of 67              |
| [##########][#####]              |
| [#####][##########]              |
| ...                              |
+----------------------------------+
| [grid]   [faces]  [eye-off] [code]|  bottom bar 64px: album sections
| Photos   People   Left out  Dev  |  (Dev only if developer view on)
+----------------------------------+
```

- Bottom bar = the album's sections (replaces global Albums/New/Account bar). Global bar comes back when you tap ←.
- Adjust = **bottom sheet** with two snap points: peek (40% height, shows the taste sliders, grid visible above and updating live) and full (90%, shows hand-picks + GPU re-run). Drag handle at top, "Done" button top-right.
- Reasons toggle moves into `⋯` on phone.
- Grid: 2 columns justified rows (keep the current row layout, target row height 120px).

---

## 4. Layout spec for album screens

### Photos
- Grid: justified rows (current), target row height 220px desktop. Day headers sticky under the header bar ("Thu 20 Aug · 4 of 67").
- Tile states: default; hover shows top-right circle checkbox (select) + bottom gradient with reason if Reasons on; selected = 3px accent ring. Gold star = "top pick" stays.
- Multi-select action bar (appears at bottom center, 56px pill): "Remove from album · Swap with similar · Cancel".
- Footer: "Show all 302 good photos" + "413 left out — see them" link (keep).

**Adjust drawer (desktop)**
- 360px, right side, pushes the grid (grid reflows narrower; it does NOT overlay), full height under the header bar, own scroll.
- Grid updates **live** for levels 2-3 (they are instant re-ranks). Changed tiles fade in with a 200ms crossfade; a small toast "6 photos changed · Undo" appears bottom-left of the grid.
- Sections, in this order, each collapsible:
  1. **Taste** (open by default): slider "Places ↔ People"; slider "Atmosphere ↔ Sharp detail"; segmented "Variety: Every scene once · Balanced · Best anywhere"; "More of" face chips (multi-select, max 3). "Reset to engine's picks" text link.
  2. **By hand**: counters "3 added · 2 removed" (each a filter link that highlights those tiles in the grid) + button "Browse 413 left out" (goes to Left out with an "Add back" mode). Explain line: "Your hand changes survive taste changes."
  3. **Choose again on GPU**: three radio cards (Keep more / Stricter / Focus on people) + primary "Make a new version". Line under: "Uses 1 of your 3 albums this month (1 left) · available 4 more days". Disabled with reason after 7 days. Result appears as a version switcher "Version 1 · Version 2" in the header bar subtitle.
  4. **Describe it** (disabled, grey): text field placeholder + "Coming after launch". Keep it one line tall.
- "How many" is NOT here (it is the header size switch).
- Close: × top-right, Esc, or clicking Adjust again. Drawer open state kept per album in the URL (`?adjust=1`).

### People
- Header shows the rail section title "People · 8" with right-side buttons "Select" and a help "?" (one-line explanation in a popover instead of a paragraph).
- Grid of round faces, 112px desktop / 88px phone, name + count. Two groups: "People" and "Needs a look" (the small groups, with a hint "Often the same person seen from the side").
- **Select mode**: tap faces to tick; bottom action bar "Merge 2 · Not a person · Cancel". Merge asks which name to keep (radio list of the selected names) and shows Undo toast.
- Unnamed people show "Add name" in muted text under the face; click = inline edit.

### Person
- Top: 96px face, name as inline-editable serif title ("Person 4 ✎"), muted line "In 4 album photos · 136 in all".
- Buttons: primary "Fix photos" · secondary "Put more of Person 4 in the album" · `⋯` (Merge with…, Not a person, Change cover face).
- Body: two sections "In the album (4)" and "Other photos (132)" with near-duplicates stacked (+N badge).
- **Fix mode** (after "Fix photos"): page gets an accent banner "Tap photos that are not Person 4" + "Done". Tiles show the face crop (not the full photo) so the wrong face is obvious. Selected → action bar "Move to… (person picker) · Not a person · Remove from Person 4". Every action → Undo toast (8s).
- Merge with…: modal with the face grid of the album's other people, one tap → confirm "Merge Person 4 into Anna?" → Undo toast.
- Back: rail "People" item stays highlighted; a breadcrumb "People / Person 4" replaces the "← People in Slovakia" pill.

### Left out
- Section title "Left out · 413" + filter chips (single row, horizontally scrollable on phone): All · Near-duplicates 241 · Weaker 89 · Blurry 56 · Signs & screenshots 27 (counts example).
- Each group: heading with the reason once ("A stronger shot of the same moment is in the album"). Near-duplicate stacks show the kept photo first (gold star, 2px gold border), then the skipped ones.
- Tile hover: "+ Add back" button bottom-right; on phone, long-press selects, action bar "Add back N".
- Added-back tiles get a green "Added" chip and a toast with Undo; counts in Adjust › By hand update.

### Photo viewer (lightbox)
- Full-screen overlay, background #0b0d12, covers header and rail. Photo fit to viewport minus panel.
- Top bar inside overlay (transparent): × close (left), position "10 of 30", right: "i" (info panel toggle), "Remove from album" / "Add back" (depends on status), `⋯` (Open full size, Swap with similar shot).
- Arrows: 48px circles at left/right edge, keyboard ← →. Phone: swipe; swipe down closes.
- Info panel: 380px right on desktop, open by default the first time; on phone a bottom sheet dragged up from the photo.
  - "Why this photo" card (gold, keep).
  - Taken, Rank (when in Best N), People in photo (face chips, tap → person).
  - "Similar shots (6)" strip: 64px thumbnails; tap → "Swap in" button.
  - **Developer details** (only when on): collapsed section "Developer details" at the bottom of the panel; expanded shows Scores (2-column grid, labels in sans 13px, values tabular mono) and Decisions as a vertical step list (step name → outcome, one line each, full text on hover). Copy-JSON icon button.

### Developer page (rail item 4)
- Full content width, no orange dashed boxes (use the normal card style with a small "DEV" tag; dashed borders read as "broken/placeholder").
- Layout: 2-column cards on desktop (≥1100px), 1 column below.
  - Row 1: **Run** (job id with copy button, runner, durations, settings) | **Funnel** (horizontal bars: Inputs 715 → Not blurry 626 → Trip photos 570 → Not a near-duplicate 329 → Picks 302 → Best 30).
  - Row 2: **Score histogram** (full width) with the cutoff line marked.
  - Row 3: **People table** (name, photos, in album, faces, cohesion) | **Theme**.
  - Row 4: **Events** log (full width, monospace table, time / level / message; time and level columns fixed 90px / 70px so they never wrap as in desk_devtab).
- Raw API counts JSON → a collapsed "Raw response" block with horizontal scroll inside it, never overflowing the card.

---

## 5. The mock toolbar, lighter

Replace the two-row purple bar with one **floating review button**:

- 48px purple circle labelled "M", fixed bottom-left (bottom-right is taken by toasts/Adjust; on phone sits 16px above the bottom bar). Draggable, position remembered in localStorage.
- Click → a 320px popover panel (phone: bottom sheet) with tabs:
  1. **Screen**: searchable list of all screens grouped (Global / Album / Photo / States), current one highlighted.
  2. **State**: Account, Job, Albums, Frame as compact selects; Developer view and API-vs-mock as switches.
  3. **Review**: Open questions (count badge), Comment, Ask.
- Badge on the button shows the number of open questions on the current screen.
- Keyboard: `` ` `` toggles the panel; `[` / `]` previous/next screen.
- Inline "? open question" pills stay but get smaller (11px, no dashed border, just a purple dot + "?") so they stop competing with product text. A switch in the panel hides them for clean screenshots.
- Developer view also stays reachable from the product (avatar menu), since it is a real feature, not a mock tool.

---

## 6. Global screens, briefly

- **Welcome**: good. Shorten the hero to two lines; the "Example albums" row should open into album mode read-only (proves the album experience). Remove "How it works" button from the top bar (already a section).
- **Albums list**: good grid. Keep the rail item always; show the dashed "+ New album" card only as the empty state (no albums yet). The in-progress album card should show a progress ring and "Ready in ~6 min" instead of a white bar on the photo. Drop the "real run" badge in production (developer view only).
- **Upload**: move trip name below the drop zone (auto-filled from photo dates/places, editable); show the quota cost before starting ("This uses 1 of 3 albums and 245 of 1,807 remaining photos"). Primary button "Make album" appears after files are chosen.
- **Job progress**: render it in album mode already (header bar with the album name, rail sections greyed out with "after it's ready"), so the place the user lands later is the place they wait. Fix the tick glyphs (issue 5). Add "Email me when it's ready" toggle.
- **Account**: fine as a single column. Move Developer view switch into the avatar menu too. Add "Delete account" at the bottom as a separate danger card (it is in the requirements but not on the screen).
