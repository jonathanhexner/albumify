# Owner review, round 1: spec-122 public website (2026-12-27)
Reviewer: non-technical owner. Read: spec.md / spec.html. Read-only review.

## (1) Do I understand what the site does for a user?
Mostly yes. The objective works: sign in, upload a trip, watch it being made, get a private album. Visitors see examples and privacy. The requirements table then becomes a build list (Next.js, Clerk, OpenAPI, test file names) and loses me. I cannot see one user's journey from start to finish, or what "done" looks like on a phone.

## (2) The 3 open questions
- Domain name: a real decision, but no options, prices or recommendation. What breaks if I decide late?
- Example trips and consent: the most real decision here. It mixes two questions: (a) which trips, (b) consent or blurred faces. I need candidate trips with thumbnails, the risk of each choice, and a recommendation.
- Privacy and terms author: real (legal risk, cost), but there is no cost, time or recommendation for "draft from us / lawyer / neither".
- Decisions hidden in the text that I want to make: 3 albums a month and the 7-day re-run window (R4, R11) are pricing choices; 30-day restore for albums and accounts (R11); the limits of 1,000 photos / 6 GB (R4); default Best 30 (R7); waiting-list behaviour (R3); split/move/undo pushed to "after launch" (R10); Save Best N and share links left out of launch (non-goals); one developer for ~21 days (risk). Were these already approved somewhere? If yes, say "owner approved <date>". If no, list them as open.
- Ones I do not care about: the page map, Clerk's own screens, the wording file, poll timing, the CI and secret checks. The team decides those (they rightly do).

## (3) Jargon with no explanation
Next.js, App Router, TypeScript, Vercel, preview per branch, Clerk, publishable key, OpenAPI, typed API client, stub API, CORS/site_origins, middleware, HEIC, 401/403/409/422/429/503, AC1-AC10, theme 1/8/13, FIT-3, W6b/W6c, T6.7a, spec-106/120, roadmap 18, Playwright, "sealed", "keeps the database awake". Several codes (AC1-AC10, themes, FIT-3) point to other docs with no one-line meaning.

## (4) What my guide page should show
- A journey strip: visitor, invite, sign-in, consent, upload, progress, album, people, delete, with a mock v7 screenshot for each step.
- Before/after: what exists today (Streamlit / local) and what launch adds.
- Timeline: W1-W6 on a calendar against the ~21 days, the 31 Dec quota wait, launch date.
- One card per decision: options, cost, risk, our recommendation, "decide by <date>".
- "What you are approving" in 3 bullets at the top.

## Complaints, ranked
| Sev | Complaint | Fix |
|---|---|---|
| High | Open questions have no options, recommendation or deadline | One card per decision with 2-3 options, cost/risk, recommendation, decide-by date |
| High | Product choices (3 albums/month, limits, 30-day restore, launch cuts) hidden inside requirements | Pull them into "Owner decisions", marked "approved <date>" or "open" |
| High | Examples question merges trip choice and people's consent | Split into two decisions; show candidate trips; recommend blur vs written consent |
| Medium | No user journey or screens; the requirements read as a build list | Add a journey diagram with mock screenshots before the table |
| Medium | Codes (AC1-AC10, theme N, FIT-3, W6b) with no meaning | Gloss inline in one clause, or a glossary box |
| Medium | Timeline only in words ("~21 days", "~31 Dec") | A W1-W6 calendar with the launch date |
| Low | Tech names in the objective (Next.js, Vercel) | Move to the engineer layer; the objective stays user-facing |
| Low | "Definition of done" is engineer-facing | Add an owner line: "3 friends make an album on their phone with no serious complaints" |
