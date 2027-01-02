# Dana (casual phone user): mock v7 + four new screens, 2026-12-20

Tester: user agent "Dana" (38, not technical, phone only, ~400 family photos). Saved from the agent's final message
(the agent could not write files). Script `dana_walkthrough.py`, `log.json`, 61 screenshots in `shots/` (not in git).

**Result:** 24/24 features tried; 18 found in some form; 9 worked as Dana expected. Issues: 5 High, 8 Medium, 4 Low.

Caveats: the mock has no viewport meta (renders as a shrunk 980 px page on a phone; added in the test browser);
the real Slovakia26 data (`slovakia.json`, `a/*.jpg`) is not next to the mock and file:// cannot fetch it, so Left
out, Scenes, merge, not a person, re-run drawer and Developer tab were unreachable; the 2-minute fake progress was
skipped with the mock's "M" panel.

## Issues

| Id | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| DANA-1 | High | Photo view, album, Account | No way to download, save or share photos; "Download album" opens the mock's open-questions list | "Save to phone" in the photo view; "Download Best N" for the album |
| DANA-2 | High | Delete dialog (phone) | Dialog runs off the right edge; typed name is case-sensitive | Fit 390 px, ignore case, say "kept 30 days, you can restore it" |
| DANA-3 | High | Delete, My albums | Says "removed for good", album stays listed, no Restore | Build the "Deleted · kept until … · Restore" card into v7 |
| DANA-4 | High | Progress → open album | Shows another trip's name and counts; "Open the album" opens Budapest | Progress and ready screens use the uploaded album |
| DANA-5 | High | Mock as a whole | No viewport tag; data files missing, 7 of 24 features unreachable | Add the tag; ship the data with the mock or a hosted copy |
| DANA-6 | Medium | Album (touch) | Reasons only on hover | Reasons visible without hover |
| DANA-7 | Medium | Best 30 (phone) | One photo per row, ~8,000 px scroll | 2-3 columns |
| DANA-8 | Medium | Re-run | "Choose again on the GPU" is jargon and inert; cost and 7-day limit hidden | "Make another version (uses 1 of your 3 albums)" |
| DANA-9 | Medium | People | No Select, merge or "not a person"; long-press opens the person | Long-press starts selecting |
| DANA-10 | Medium | Upload | Android Chrome can't pick folders; nothing about the screen locking | Phone-fit copy, warn about the screen lock |
| DANA-11 | Medium | Photo view | "27 of 33" inside Best 30; no swipe; not-picked thumbnails can't open | Count within the tier; swipe |
| DANA-12 | Medium | Several | Tap targets 13-20 px | 44 px targets |
| DANA-13 | Medium | Retention copy | "everything goes" vs 30 days; "All 3 albums" vs 2 of 3; 7 vs 4 days | One consistent story |
| DANA-14 | Low | Copy | Jargon: GPU, Clerk, near-duplicates, 2048 px, a "Mock:" line | Plain words |
| DANA-15 | Low | Overlays | "?" chips and the "M" button cover content | Move them |
| DANA-16 | Low | Copy | "1 files", "0.0 GB" | Fix plurals and units |
| DANA-17 | Low | Signoff drawings | Different style from v7; Smaller groups folded; "Not a person" doesn't say which group; dates differ | Draw them in v7's style |

## Contradictions with owner decisions

Best N shows 10/30/All (Slovakia code 10/30/60/All); no sign of the 2048 px view and v7 still says full-size copies
exist only for picks; v7 lists split / move / undo / "Someone new" (post-launch); small groups called "Needs a
look" and folded shut; re-run says "4 more days" and hides the cost; every delete says "removed for good", no Restore,
Account doesn't say a deleted album still counts.

## Top 3 for Dana

1. Let her get photos out: Save to phone, Download Best N (DANA-1).
2. Make delete safe and honest: phone-fit dialog, no case-sensitive typing, kept 30 days, Restore card (2, 3, 13).
3. Make the album work on a phone: 5-50 switch, 2-3 columns, reasons without hover, swipe, her own trip (4, 6, 7, 11).
