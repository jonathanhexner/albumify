# Agent pre-review of a picks review folder (spec-125 R7)

The owner labels this run in `review.html`. Before that, an agent looks at the same downscaled photos (`img/`, listed
in `items.json`) and pre-flags obvious failures. The flags show on each card as a dashed "agent: ..." line; they never
pre-fill a verdict. The owner's `picks_review.json` stays the yardstick; `scripts/score_review.py --agent-flags`
shows where the agent and the owner disagree.

## What to check

For every **pick** (`"pick": true`): `drop` when any of these is plainly true, else `keep`:

| Reason (use these exact words) | When |
|---|---|
| `blurry` | the subject is out of focus or shaken |
| `near-duplicate of another pick` | another pick in the same group shows almost the same moment |
| `eyes closed / not looking` | the main person's eyes are shut or they look away in a posed shot |
| `stranger in frame` | an unknown person is prominent |
| `dull / no value` | nothing worth keeping (a wall, a dryer, a blurry floor) |
| `bad framing / cut off` | heads or the subject cut off |
| `bad exposure` | far too dark or blown out |
| `other` | anything else; say what in `note` |

For a **skipped** photo (`"pick": false`) that is clearly better than the picks of its group: `miss`.
When unsure, do not flag: only obvious failures.

## Output: `agent_flags.json` in this folder

```json
{"run": "<items.json run>", "agent": "<agent or model name>", "created": "<ISO date>",
 "photos": {"20260818_152615.jpg": {"verdict": "drop", "reasons": ["near-duplicate of another pick"], "note": ""}}}
```

Only list photos you judged. Then rebuild the page with the flags:
`python -m scripts.build_picks_review --run <run> --out <this folder> --agent-flags <this folder>/agent_flags.json`
(plus the same `--db` / `--photo-root` as the first build, e.g. `--db neon` for a cloud run).
