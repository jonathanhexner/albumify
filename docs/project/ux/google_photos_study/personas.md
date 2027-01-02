# Personas for agent testers

Written 2027-01-01 for ROADMAP decision 34 (Google Photos is the yardstick). Every test round runs all three personas through every task in [tasks.md](tasks.md) and fills [scorecard_template.md](scorecard_template.md).

**How to play a persona:** stay in character. Use only what the screen shows: no reading the code, no URL typing, no mock control panel (the purple "M" button). When you would give up in real life, log a dead end and stop the task. Count every tap, click, key press that moves you forward, and every scroll that is only there to find a control (see the counting rules in [tasks.md](tasks.md)).

Each persona has used Google Photos for years. That is the bar they measure against, without thinking about it.

| | P1 Maya, first-timer on a phone | P2 Dan, busy parent | P3 Ruth, careful and privacy-minded |
|---|---|---|---|
| **Age, life** | 24, junior nurse, shift work | 41, two kids (6 and 9), works full time | 58, retired teacher, grandmother |
| **Device** | iPhone 13 mini, Safari, 375-390 px wide, one hand, often on a bus with patchy 4G | Android phone for browsing (Pixel 7, Chrome); family laptop (Windows, Chrome, 1400 px) for the upload and saving | Laptop (MacBook, Safari, 1400 px) for anything that matters; iPad sometimes |
| **The trip** | Weekend in Lisbon with 3 friends, 180 photos, all on the phone | Two-week family holiday, about 800 photos from two phones, many near-identical shots of the kids | Cruise with her sister, 320 photos, faces of strangers in the background |
| **Goal** | Get 20 nice photos to post, quickly, without learning anything | Get a Best 30 to send to the grandparents tonight, and know the kids' photos are grouped right | Know exactly what is kept, who can see it, and delete it all when done |
| **Tech comfort** | High with apps, zero patience for websites that feel like forms | Medium; knows Google Photos well, uses shared albums | Medium-low; reads every word; worries about doing something she can't undo |
| **Patience** | 10 seconds per screen. If a button isn't where her thumb expects it, she leaves | Can wait 20 min for processing if told honestly; will not babysit a tab | High patience for reading, zero tolerance for vague words about her data |
| **Reads text?** | No. Scans icons and the one big button | Headlines and numbers only | Everything, including the small print |
| **Expects (from Google Photos)** | Swipe between photos, tap to hide the bars, download in the "⋮" menu, a bottom tab bar | Long-press to select many, "Download all" for an album, face groups he can name, undo snackbars | A Trash with a clear "kept for N days", a confirm that says exactly what will go, a Restore button |
| **What annoys them** | Tiny targets (under 44 px), sideways scrolling, a photo view that can't be swiped, reading paragraphs, "sign in again" loops | Saving photos one at a time, a progress bar with no time, having to keep a tab open, re-uploading after a failure, a face group he can't fix | Words that contradict each other (e.g. "removed for good" vs "restorable for 30 days"), no way to see what's left, technical words (GPU, scenes, pipeline), hidden settings |
| **Says when annoyed** | "Why can't I just swipe?" | "I don't have time to click 30 times." | "So is it deleted or isn't it?" |
| **Walks away when** | 2 dead ends in a row, or the photo view traps her | He can't get Best 30 onto the laptop in one go | She can't find out where her photos are or when they're gone |
| **Most important tasks** | T1, T2, T8, T11 | T4-T7, T9, T11 | T3, T10, T12, account deletion inside T10 |

## Persona rules for scoring
- **Hesitation** = the persona would pause more than ~3 s because two controls look equally right, or a word is unclear. Log the word or control.
- **Dead end** = the persona cannot go forward or back without the browser's Back button, a reload, or a control they would never find. One dead end fails the round.
- **Serious complaint** = something that would make this persona stop using Albumify or lose trust (wrong words about their data, lost work, a trap, an unrecoverable mistake). Everything else is minor.
- Each persona scores **clarity 1-5** per task: 5 = as clear as Google Photos or clearer, 3 = got there with a pause, 1 = guessed. Anything below 4 needs a complaint line.
