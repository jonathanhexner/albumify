# W6a brief: owner (CEO) clarity review, round 2

Re-checked 2026-12-20 in Chromium (Playwright) at 1400x900 and 390x844, light and dark, clicking every tab. Screenshots: `ceo/round2/`.

**Fixed since round 1:** 13 of 15 round-1 findings are fixed.
- The tabs now hide the other layers.
- "How we'll know it works" is on the top layer.
- The owner question is a visible box on the top layer.
- The chips are in plain words.
- The cost figure is corrected.
- The class diagram is readable in dark mode.
- The top flowchart is vertical and fits at phone width.
- Scene names are gone from the mocks.
- The time-left estimate is gone; the 409 rule is in T6.2/T6.4; spec R14 now lists the 2048 px copies.
- A "Words used" section defines the terms.
- The album-grid photos line up.

The other 2 are partial: CEO-8 (the flowchart fits, but its text is still small on a phone, CEO2-3) and CEO-14 (the banner now says "Round 2: running", CEO2-2).

**Other checks:** the page never scrolls sideways (1400 / 390), nothing in the 4 phone mocks is cut off, and there are no console errors. Task days add up to 5.5, matching the chip.

| id | severity | where | problem | fix |
|---|---|---|---|---|
| CEO2-1 | High | Architect tab, sequence diagram | **It shows "Syntax error in text" (mermaid's bomb image)** at both widths, light and dark. The svg's `aria-roledescription` is `error`. The cause is the semicolon in `A->>A: one reason per photo; sign links (1 hour)`: in sequence diagrams `;` ends a statement. Replacing it with a comma made it render (tested on a scratch copy). | Change `;` to `,` (or "and") in that message. Add a render check that fails when any svg has `aria-roledescription="error"`, because a check on `innerText` cannot see svg text. |
| CEO2-2 | Low | Header "Round 2: running" | The banner still describes a review in progress. | Replace it with the round-2 outcome before sending. |
| CEO2-3 | Low | Top flowchart | On a phone the whole diagram now fits, but its text is about 7 px. On desktop it is about 790 px tall, so the owner question and the mocks start below the first screen. | Cap the diagram's height on desktop (for example a `max-width` of about 640 px on the svg) so it shows smaller. The phone text size is acceptable. |
| CEO2-4 | Low | Progress mock "step 21 of 38" | The list shows 5 user steps but the counter says 38. To a reader the two numbers disagree. The plan (T6.2) gives `done/total` over the raw run steps and leaves grouping into phases to the website. | Show a bar only or "about half done", or add "(38 internal steps)" to the caption. |
| CEO2-5 | Low | "How we'll know it works", line 2: "(the step's limit is 30)" | "The step's limit" is not explained. | Write "(the cloud job is stopped at 30 minutes)" or drop the bracket. |
| CEO2-6 | Low | spec.md R11 vs tasks.md W6a | R11 still says "'not a person' groups left out", but the W6a preamble says W6a adds no "not a person" filter (W6b adds it). The brief avoids the point. This is a plan inconsistency, not a brief error. | In R11, mark "not a person left out" as arriving with W6b. |
| CEO2-7 | Low | Header and tabs, plan-file references | Plan files and the review page are now plain `D:\...` paths, no longer links. The owner cannot click through. | Make them relative links (`spec.html`, `tasks.html`) or link the published artifact pages. |

**High and Medium remaining:** one High (CEO2-1, broken sequence diagram, a one-character fix). No Medium. Six Low.
