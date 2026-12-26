# Owner review, round 2: spec-122 public website (2026-12-27)
**Round-1 fixed:** product choices pulled out with approval dates (High) ✔ · examples split into "which trips" and "how people agree" ✔ (but still no candidate trips) · owner line in Definition of done ✔ · tech names out of the objective ✔ · a glossary line ✔ (partly, see jargon) · user path ✔ (partly: one line of text, no diagram or screens). **Not fixed:** timeline calendar, recommendations, decide-by dates.
**Open questions:** all 4 are real and clearly worded. Consent and privacy now give options; domain and trips do not. None says what you recommend, what it costs, or a date: "needed by W2" is not a date to me.
- Domain: 2-3 candidate names, price a year, your pick; what breaks if I decide late (links, sign-in setup?).
- Example trips: 3-4 candidates with a thumbnail and who is in them; your pick.
- Consent: risk and effort of each of the 3 options; your pick (I'd guess "only trips without people" is safest for launch, say so if true).
- Privacy text: lawyer cost and days; whether invite-only beta really is safe on our draft alone.
**New things I noticed:** the work grew from ~21 to 27-32 days, with no word on why or a launch date. "Album wording left to the team; AI wording after launch" has a date but no status word. The share plan is now "in scope at launch" but is its own plan: how many extra days?
**Jargon left:** Next.js, TypeScript, publishable key, Referrer-Policy, content policy, HEIC, Playwright, CI, mock v7, W0-W6 / W6b / W6c, G4 / G5, "roadmap decision 18", spec-106/118/120 links with no one-line meaning. Fine in the engineer columns, but the Objective, user path and Owner decisions should use none of them.

| Sev | Complaint | Fix |
|---|---|---|
| High | Open questions have no recommendation, cost or calendar date | Add columns "Options", "Our pick", "Cost", "Decide by <date>" to the 4 open rows |
| High | No candidate trips to choose from | List 3-4 trips with a thumbnail (on disk, not git), people in them, our pick |
| High | Time grew to 27-32 days with no launch date or reason | One line: why it grew, and the target launch date |
| Medium | Timeline still only words | W0-W6 on a calendar strip with the ~31 Dec cloud wait and launch |
| Medium | User path is one text line, no screens | Journey diagram with a mock screenshot per step |
| Medium | Share plan's size unknown though it gates launch | State its days and that it is in the launch date |
| Low | Plan steps W0-W6 and codes G4/G5, decision 18 unexplained | Gloss each in one clause where used |
| Low | One decision row has no status word | Write "approved 2026-12-27" (or "open") |
