# How Google Photos does Albumify's jobs

Written 2027-01-01 for ROADMAP decision 34. **Google Photos is the yardstick; the owner's floor is "I'm not accepting anything worse":** no Albumify task may take more taps, hit a dead end, or be less clear than Google Photos.

**Method and limits.** Public sources only: Google's help pages (support.google.com/photos), Google and Meta announcements, and tech press with screenshots (9to5Google, Android Police, GuidingTech). No Google account was used and no photos were uploaded. No Google screenshots are copied here; every claim links to its source.
- **Tap counts are reconstructed** from the numbered help-page steps, not measured on a device. Each is marked (R).
- Wording that no public source showed is marked **not found**. A tester with a real phone should confirm these before round 1 (see "Open checks" at the end).

**Counting rule** (the same one [tasks.md](tasks.md) uses):
- Every tap, click, key press or gesture (swipe, long-press) counts 1.
- Typing into a field counts 1.
- The operating system's file picker counts as "+picker" on both sides and is left out of the comparison.
- A scroll that is only there to reach a control counts 1.

Sources used throughout:

| Key | Source |
|---|---|
| H-album | [Create and edit albums (6128849)](https://support.google.com/photos/answer/6128849?hl=en) · [desktop](https://support.google.com/photos/answer/6128849?hl=en&co=GENIE.Platform%3DDesktop) |
| H-faces | Search by people, things & places / face groups (6128838): [Android](https://support.google.com/photos/answer/6128838?hl=en&co=GENIE.Platform%3DAndroid) · [iOS](https://support.google.com/photos/answer/6128838?hl=en&co=GENIE.Platform%3DiOS) · [Desktop](https://support.google.com/photos/answer/6128838?hl=en&co=GENIE.Platform%3DDesktop) |
| H-dl | Download photos or videos (7652919): [Android](https://support.google.com/photos/answer/7652919?hl=en&co=GENIE.Platform%3DAndroid) · [iOS](https://support.google.com/photos/answer/7652919?hl=en&co=GENIE.Platform%3DiOS) · [Desktop](https://support.google.com/photos/answer/7652919?hl=en&co=GENIE.Platform%3DDesktop) |
| H-del | Delete & restore (6128858): [en](https://support.google.com/photos/answer/6128858?hl=en) · [en-GB](https://support.google.com/photos/answer/6128858?hl=en-GB) · [Desktop](https://support.google.com/photos/answer/6128858?hl=en&co=GENIE.Platform%3DDesktop) · Restore [9343482](https://support.google.com/photos/answer/9343482?hl=en) |
| H-backup | Back up photos (6193313): [page](https://support.google.com/photos/answer/6193313?hl=en) · Backup status/errors [6174018](https://support.google.com/photos/answer/6174018?hl=en) |
| P-viewer | [9to5Google: Android viewer redesign, Aug 2025](https://9to5google.com/2025/08/25/google-photos-viewer-redesign-android/) |
| P-info | [9to5Google: how to check an image's data, 2022](https://9to5google.com/2022/07/20/google-photos-how-to-check-an-images-data/) |
| P-upload | [9to5Google: web upload UI, Sept 2023](https://9to5google.com/2023/09/26/google-photos-upload-web-ui/) |
| P-trash30 | [9to5Google: trash now 30 days, down from 60, Sept 2026](https://9to5google.com/2026/09/08/google-photos-trash-bin-now-deletes-media-after-30-days-down-from-60-days/) |
| P-coll | [9to5Google: Collections redesign, Oct 2026](https://9to5google.com/2026/10/27/google-photos-collections-redesign/) |
| P-block | [9to5Google: block faces, 2024](https://9to5google.com/how-to-block-faces-in-google-photos/) |
| P-merge | [Android Police: "same or different" face prompts, 2019](https://www.androidpolice.com/2019/04/26/google-photos-has-been-asking-users-to-help-improve-its-facial-recognition-grouping/) |
| P-keys | [GuidingTech: keyboard shortcuts](https://www.guidingtech.com/google-photos-keyboard-shortcuts/) (third party; the in-app list is Shift+?) |

## Summary: Google Photos baseline per job
| Job | Phone (app) | Desktop web | Key pattern to match |
|---|---|---|---|
| (a) open an album | 3 (R) | 2 (R) | grid scrolls down; long-press starts selecting |
| (b) photo, next, back | 1 + swipe per photo + 1 | 1 + arrow key per photo + Esc | **swipe** (phone), **arrow keys + Esc** (desktop) |
| (c) info panel | 2 (tap + swipe up) | 2 (open + `i`) | "About" sheet / right-hand panel |
| (d) open a person | 3 (2 from the new carousel) | ~2 | circular face grid, named people first |
| (e) rename | 3 from the person page (name field, type, done) | 3 | "Add a name" at the top; your other names suggested as you type |
| (f) merge | 5 from the People page by naming; 1 per suggestion card | same | "Same" / "Different" / "Not sure" cards; **merges can't be undone** |
| (g) remove a wrong face | 4 from the person page (+1 per extra photo) | ~5 via Info > Edit | "Remove results"; hiding is a reversible toggle |
| (h) save one photo | 3 from the grid | 3 (or open + Shift+D = 2) | "Download" in the ⋮ menu |
| (i) save many / an album | Android: long-press + N + Download + confirm; iOS: one at a time | album ⋮ > "Download all" = 2 from the album (ZIP) | one ZIP on desktop |
| (j) delete + restore | delete 2; restore 4 | delete 2 (with Undo); restore ~3 | **30-day Trash** for everything since Sept 2026; Undo snackbar |
| (k) upload + progress | automatic backup (0); status via the profile icon (1) | "Upload" > "Computer" = 2 + picker, or drag-drop | bottom-left panel with time left and "Stop" |
| (l) empty / errors | named states: "Waiting for Wi-Fi", "Backup paused", "Out of storage" | same | state word + reason + one fix |

---

## (a) Open an album and browse
- **Phone (R, H-album):** bottom nav **"Collections"** → **"Albums"** (or the Albums carousel) → tap the album. That is **3 taps** from the Photos tab.
  - Since the Oct 2026 redesign, Collections is a stack of carousels ("Pinned", "On this device", "Albums", "People & pets", "Places", "Documents"). Each carousel has **"View all"** (P-coll), so the album can also be 2 taps.
- **Desktop (R):** *"On the left, click **Albums**"* → click the album. **2 clicks.**
- **Words:**
  - Filter chips: "All", "Shared with me", "My albums".
  - "Sort by": "Album title", "Last modified", "Most recent photo".
  - The album's ⋮ menu: "Edit album", "Delete album".
- **Patterns:**
  - A dense, justified grid that scrolls down, grouped by date.
  - Long-press (phone), or the checkmark or `x` key (desktop), starts selection mode.
  - There are no reasons and no ranking: an album is just a set of photos.

## (b) Open a photo, swipe to the next, go back
- **Phone:**
  - Tap a thumbnail (1). **Swipe left/right** for the next/previous photo (1 per photo). Back arrow or system Back returns to the grid (1).
  - Swiping down also closes the photo; pinch zooms. These are the platform's standard gestures, not quoted from a help page.
- **Android viewer since Aug 2025 (P-viewer):**
  - The date, time and place sit on top of the photo. Top right: star and ⋮.
  - Bottom bar: **Share · Edit · Add to · Trash**.
  - The ⋮ menu holds Download, Slideshow, Print and more.
- **Desktop:** click a thumbnail, use the **Left/Right arrow keys** or the on-screen arrows, and press **Esc** to go back (P-keys: *"ESC goes back and closes the current photo"*).
- **Baseline:** open, next twice, back = **4 actions** on both phone and desktop.

## (c) See why / what: the info panel (closest thing to Albumify's "why this photo")
- **Phone:** open the photo, then **swipe up**. A sheet named **"About"** opens, *"focused on Location and Details"* (P-viewer). **2 actions** from the grid.
- **Desktop:** click the **info (i)** button or press **`i`**. A panel opens on the right. **2 actions.**
- **Contents (P-info):**
  - Date and time, with a pencil to edit.
  - A map, if the photo has a location.
  - **"People & Pets"**, with a pencil to add or remove faces.
  - Camera and settings, and file size and resolution.
  - Backup state ("Not enough storage to back up" + "Back up now", H-backup).
- **Lesson for Albumify:**
  - Google never says *why* a photo matters, so our reason line has no baseline. It only has to be clear.
  - The pattern to match: the facts are **one gesture away**, and **people in the photo are listed and editable right there**.

## (d) Find people, open a person
- **Phone (R, H-faces):** **"Collections"** → **"People & pets"** → tap a face. **3 taps**, or 2 from the redesigned carousel (P-coll). The Search tab also has a faces row with "View all".
- **Desktop (R):** the people page (photos.google.com/people, reached from Explore/Search) → click a face. **About 2 clicks.**
- **Pattern:** a grid of circular face crops, with named people first and their names under the circles.
  - Face groups are **library-wide**, whereas Albumify's are per album. A fair comparison therefore starts both sides from the app's home (see T4).

## (e) Rename a person
- **All platforms (H-faces):**
  - *"At the top of a face group, tap **Add a name**"* → *"Enter a name or nickname"* → done.
  - That is **3 actions** from the person's page (tap, type, confirm), and about 6 from the app's home.
- **Pattern:**
  - Typing suggests the names you already use. Third-party guides say contacts are suggested too (not confirmed on a Google page).
  - Once set, the name is edited in the same header field.
- **Exact "Edit name" wording:** not found.

## (f) Merge two people / same-or-different confirm
- **Merge by naming (H-faces):**
  - Give group B the same name as group A, picked from the suggestions. *"Google Photos asks whether to merge them"*, and you tap **"Yes"**.
  - That is about **5 actions** from the People page: open B, "Add a name", type, pick the suggestion, "Yes".
- **Suggestion cards (H-faces, P-merge):**
  - *"tap **Same** if they match, **Different** if they don't, or **Not sure**"*. **1 tap per card.**
  - The 2019 version showed the main face next to the faces Google was unsure about, under the title "Confirm match or tell Photos they're different people".
- **There is no select-two-and-merge on the grid.**
- **Undo:** *"Once you merge face groups, this action can't be undone"* (H-faces, iOS/Desktop).
- **Title wording "Same or different person?":** not found on an official page. Only the button words above are confirmed.

## (g) Remove a wrong face, "not this person"
- **Phone and desktop (H-faces):**
  - Steps: open the face group → **More (⋮)** → **"Remove results"** → tick photos → **"Remove"**. It *"doesn't delete it from your library"*.
  - **4 actions** from the person page, +1 for each extra photo.
- **One photo, from its info panel:**
  - Phone: "People & pets" → "Add faces" / "Add more faces" / "Remove from this photo". iOS also has "Select other face group".
  - Desktop: **Info → People → "Edit"** → "Available to add" / the Remove icon → **"Done"**. About 5-6 clicks.
- **Hide a whole group:**
  - Phone: "Hide & show people" (iOS: "Hide & show faces"). About 5 taps; this path comes from community threads.
  - Desktop: "Show and hide faces".
  - **Hiding is a reversible toggle.**
- **Hide from Memories (P-block):** open the person → ⋮ → **"Hide face from memories"** → "Show less" / "Block face entirely". Blocked faces also leave People & pets.
- **Face grouping off:** deletes the face groups, models and labels, and removes the People row (H-faces). The setting is **"Face Groups"**, under "Group similar faces".
- **Strings not found:** "Faces we couldn't place" and "Show more faces". Don't cite them.

## (h) Save / download one photo
- **Android and iPhone (H-dl):** open the photo → **More (⋮)** → **"Download"**. **3 taps** from the grid.
  - *"If the photo is already on your device, this option won't appear."*
- **Desktop:** More → **"Download"** (3 clicks), or open + **Shift+D** (2, P-keys).
- The label is **"Download"**. "Save to device" does not appear on the help pages.

## (i) Download many / an album
- **Desktop:**
  - Tick photos (checkmark or `x`) → More or Shift+D → **"Download"**. The photos come as **one ZIP**.
  - A whole album: ⋮ → **"Download all"**. That is **2 clicks from the album**, 3 from the Albums list.
  - These two paths come from third-party guides; the official page only documents single photos. A guide says ZIPs over 2 GB are split.
- **Android:** multi-select Download arrived in 2025 (Android Authority teardown; not on the official page). Long-press, tick N, "Download", confirm. It shows a mobile-data warning the first time and has **no "select all"**. Saving 30 photos is about 33 taps.
- **iPhone:** the help page documents single photos only, so 30 photos means about 90 taps.
- **Whole library:** Google Takeout (archives, links expire).
- **Lesson:** on a phone, Google is weak at "save many". A one-tap **"Save Best 30"** would be a clear win, provided it exists.

## (j) Delete and restore from Trash (30 days)
- **Retention:** *"Photos and videos that you delete will stay in your trash for 30 days before they are permanently deleted."* This applies to **all items since about 4 Sept 2026** (P-trash30).
  - The older "60 days if backed up, 30 if not" rule is out of date. UK English says "bin".
- **Delete:**
  - Phone: long-press → **"Trash"** (UK: "Bin") → **"Move to bin"**. 2-3 taps.
  - Desktop: select → **"Move to trash"** → snackbar with **"Undo"** (*"To undo, click Undo at the bottom"*). **2 clicks.** `#` also deletes.
- **Where Trash lives:** **Collections → Trash** on phone, the Trash icon in the left nav on desktop.
- **Restore:** *"tap Collections ... Trash"* → *"Touch and hold the photo"* → **"Restore"**. **4 taps** on phone, about 3 on desktop. Possible *"if you moved it to Trash less than 30 days ago."*
- **Delete for good:**
  - Empty the whole Trash: "Empty Trash" → **"Delete permanently"**.
  - If Trash is full, a "Delete permanently" prompt replaces the move to Trash.
- **Deleting an album:** ⋮ → **"Delete album"**. *"Photos and videos in the album will still be in your Google Photos library."* The confirm wording was not found.
- **Lesson:**
  - Google's delete is cheap (2 taps) because it is **safe**: Undo plus 30 days.
  - Nothing is typed, and the words never say "for good" unless it really is for good.

## (k) Upload a batch and see progress
- **Desktop (P-upload):**
  - **"Upload"** → **"Computer"** opens the file picker (2 + picker). The same menu has "Google Drive" and "Add from other places". Dragging into the window also works (0 clicks).
  - A **panel bottom-left** shows the time left, a **"Stop"** button and **"Show more"** (the queued items). When done it offers "Add to album".
  - "Uploading X of Y": not found.
- **Phone (H-backup):** backup is **automatic**, so there are 0 taps to start.
  - **Where status shows:** at the top of the library, or behind the profile picture.
  - **How progress is counted:** *"measured by how many items remain to upload."*
  - **Status words:** **"Preparing backup" / "Getting ready to back up"**, **"Backing up photos"**, **"Backup complete"** (*"You have no more items waiting to back up"*), **"Backup paused"**, **"Backup is off"**.
  - **Per-item badges:** "Uploading", "In Queue or Paused", "Permanent failure".
- **Screen off / app closed:**
  - **iOS:** *"Keep the Photos app open and your phone plugged in for best results"* and *"do not switch to another app"*. Standby mode continues the backup.
  - **Android:** "Overnight backup" needs the app open, the phone unlocked and plugged in.
- **Lesson:** Google tells the truth about needing the app open. It gives **time left** and **items left**, and one **Stop** button.

## (l) Empty states and errors
| Situation | Google's words | Source |
|---|---|---|
| Storage full | "Backup stopped" / "Out of storage" / "Account storage is full" | H-backup (6174018) |
| Almost full | "Backup paused" / "Account storage almost full" | 6174018 |
| No network | "Waiting for connection" / "Waiting for Wi-Fi", plus *"Change your settings or connect to a Wi-Fi or mobile network."* | 6174018 |
| One photo over quota | "Not enough storage to back up" + "Back up now" | 6174018 |
| Unsupported file | *"If you try to back up a file type not listed here, it may not work"* (vague) | H-backup |
| Trash full | a "Delete permanently" prompt instead of a move to Trash | H-del |
| Empty album / empty Trash / no results / offline page | **not found**; check on a device | — |

**Pattern:** a short **state word** ("paused", "waiting"), the **reason**, and **one fix** in the same line. Albumify's error words (R14) should follow this shape.

## Desktop keyboard (third party, P-keys)
- **Arrows:** next / previous photo.
- **Esc:** back.
- **`i`:** info.
- **`x`:** select.
- **Shift+D:** download.
- **`#`:** delete.
- **Shift+A:** archive.
- **`/`:** search.
- **Shift+?:** the in-app list of shortcuts.

---

## Secondary reference 1: Spotify, making waiting short and clear (progress screen only)
Source: [Spotify: Listen offline](https://support.spotify.com/us/article/listen-offline/). Spotify's design blog has no official page on skeleton screens. [Fluent 2's shimmer guidance](https://fluent2.microsoft.design/components/android/core/shimmer/usage) warns that shimmer doesn't show how long is left, so it shouldn't be used for long waits.
- **The wait is a named state with a reason.** "Manage Downloads" splits items into **"Downloading"**, **"Waiting / Needs attention"** (the reason is shown, e.g. waiting for Wi-Fi) and **"Recent downloads"**.
- **One way out, one tap.** "Download all with mobile data" skips the Wi-Fi wait. Queued items resume by themselves.
- **Finished is a visible mark** (the green arrow, "Downloaded"). Partly done is its own state ("tracks not downloaded").
- **Offline items are greyed, not hidden:** *"Anything you haven't downloaded is now grayed out and unavailable."*
- **For Albumify's progress screen:**
  1. One plain state word per stage (R5 already has these).
  2. A reason when we wait ("Waiting: 2 albums ahead of yours").
  3. One action while waiting ("Email me", "Open Albums").
  4. Never a spinner without a time.
  5. Finished looks finished from the Albums list (the card changes).

## Secondary reference 2: Facebook, confirming who is in a photo (people tagging only)
Sources: [Meta, Nov 2021: face recognition shut down](https://about.fb.com/news/2021/11/update-on-use-of-face-recognition/) · [Tag review](https://www.facebook.com/help/247746261926036) · [Timeline review](https://www.facebook.com/help/124970597582337) · [Remove a tag](https://www.facebook.com/help/140906109319589). The help pages render through JavaScript, so their steps come from search extracts.
- **No automatic face suggestions since Nov 2021:** *"People will no longer be able to turn on face recognition for suggested tagging"*, and more than a billion face templates were deleted. Tagging is manual: tap the photo → "Tag" → tap a face → type a name (friends autocomplete) → "Done".
- **Tag review:** when it is on, a tag someone adds to your post stays hidden until you **approve** it from a notification (approve / ignore).
- **Remove a tag:** open the photo → ⋯ → **"Remove tag"** → "OK". 3 taps. Only the link to you goes; the photo stays.
- **For Albumify's people screens:**
  1. Confirm one face at a time: the face crop large, the person's name, and two buttons (**"Yes, that's Anna" / "No"**). This suits the "Needs a look" groups.
  2. Removing a person from one photo is 2-3 taps from the photo itself.
  3. Say plainly that faces are grouped only inside this album and never matched to names. Facebook's shutdown shows users care about this.

## Open checks (need a real device; do before round 1)
1. The delete-photo and delete-album confirm dialog words, phone and web.
2. The phone Undo snackbar words.
3. The empty Trash, empty album and offline page words.
4. The "Same or different" card title.
5. That phone multi-select Download exists on the tester's Android version.
6. A spot check of 3 tap counts (T2, T8, T10 in tasks.md) on a real phone. If they are lower than written here, the baseline drops.
