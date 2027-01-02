# Miriam (privacy-cautious parent): mock v7 + four new screens, 2026-12-20

Tester: user agent "Miriam" (52, photos of her children; reads privacy first; deletes and restores; visits the
showcase signed out). Saved from the agent's final message (the agent could not write files). Scripts `miriam_walk.py`,
`extra_how.py`; logs `walk_log.json`, `walk_log_phonefit.json`; ~100 screenshots (not in git).

**Result:** 24/24 tried; 18 found; issues 5 High, 11 Medium, 7 Low. Caveat: `slovakia.json` missing next to the
mock, so merge, not a person, smaller groups, Left out, Developer tab and re-run were judged from code and drawings.

| Id | Sev | Where | Problem | Fix |
|---|---|---|---|---|
| MIR-1 | High | Delete → Albums | "removed for good", album stays, no Restore | Hide at once; "Restorable until <date>" + Restore; reword |
| MIR-2 | High | Welcome / Sign in / Consent | No privacy, terms or How it works before sign-in; no privacy page | Public privacy page linked from all three |
| MIR-3 | High | Showcase | A stranger becomes "signed in" (avatar, private Albums, Account email reachable) | Public showcase route, no account parts; test nothing private reachable signed out |
| MIR-4 | High | Consent / Account | Face consent can't be withdrawn, no date recorded, nothing on where faces are processed or on children/friends | "Face grouping" card in Account (date, withdraw) + two lines in consent text |
| MIR-5 | High | Account / delete account / How it works | "can't be undone", "everything goes" vs the 30-day copy; when is face data really gone? | One deletion wording everywhere + "delete for good now" |
| MIR-6 | Medium | What we keep | Leaves out 2048 px copies, 30-day copy, backups | List them |
| MIR-7 | Medium | Wording | "Never used to identify anyone by name" next to "Add a name" | "We never recognise who someone is; names are only what you type" |
| MIR-8 | Medium | Showcase | "with permission" vague; not-picked shots of people visible | "Everyone shown agreed"; hide not-picked shots |
| MIR-9 | Medium | Report dialog | No contact field, nothing on what happens next | Add both |
| MIR-10 | Medium | Quota | "deleted album still counts" missing; drawing counts the wrong month | State it; fix dates |
| MIR-11 | Medium | Best N | Not 5/10/20/30/50/All | Fix |
| MIR-12 | Medium | Delete account | "All 3 albums" with 4 listed; running job not addressed | Count correctly; say the running job stops |
| MIR-13 | Medium | Mock | No viewport tag | Add |
| MIR-14 | Medium | Phone job page | Dead end, no Albums link | Add |
| MIR-15 | Medium | Re-run | Jargon; cost and 7-day limit hidden | Plain label with cost and days |
| MIR-16 | Medium | Mock | `slovakia.json` missing, 6 features unreviewable | Ship data with the mock |
| MIR-17 | Low | People | "Needs a look", collapsed | "Smaller groups", open |
| MIR-18 | Low | Rename | Breadcrumb keeps the old name | Update |
| MIR-19 | Low | Phone album | No Reasons toggle | Add |
| MIR-20 | Low | Copy | "Email me" pre-ticked; "Mock:" line | Untick; remove |
| MIR-21 | Low | Drawings | "2048 px" shown to users; MERGE looks like a tag; floating "Not a person"; no Undo | Plain labels; action bar |
| MIR-22 | Low | Upload | Album count twice, conflicting wording | One line |
| MIR-23 | Low | Data | Budapest dates differ | Fix |

## Top 3 for Miriam
1. One deletion story everywhere (hide now, Restore until a date, delete for good now, gone everywhere incl. backups by a date, face groups during the 30 days).
2. A public privacy page and a consent she can withdraw.
3. A sealed, tested, signed-out showcase; "everyone shown agreed"; contact field on reports.
