# Parity scorecard: round <N>, <YYYY-MM-DD>

Copy this file to `rounds/round<N>_scorecard.md` for each round. One block per persona × device. The tasks and Google baselines are in [tasks.md](tasks.md); the personas are in [personas.md](personas.md).

**Build under test:** <URL or file + version> · **Album used:** <name, photo count> · **Tester:** <agent id> · **Devices:** phone 390 × 844, desktop 1400 × 900, light / dark

## Round pass rule
A round passes only if **all three** hold for every task, persona and device:
1. **Taps ≤ the Google Photos baseline** for that task and device.
2. **No dead end.** A dead end is needing browser Back, a reload, the mock panel, or a control the persona would never find.
3. **No serious complaint.**

Clarity under 4 must carry a complaint line. One failure anywhere fails the round; list it under "Blocking" below.

## Field meanings
| Field | Fill with |
|---|---|
| Pass | ✔ / ✘ (✘ if any of the three rules fails) |
| Taps | count by the rules in tasks.md; write `n / baseline`, e.g. `3 / 3` |
| Dead ends | number, plus where ("photo view: no Save") |
| Hesitations | number, plus the word or control that caused each |
| Clarity | 1-5 (5 = as clear as Google Photos or clearer) |
| Complaint | the persona's own words, one line each |
| Severity | **serious** (stops use, loses trust, loses work, words contradict about data) / **minor** |
| Evidence | screenshot path (kept on disk, never in git) |

## P1 Maya, phone (390 px)
| Task | Pass | Taps (vs GP phone) | Dead ends | Hesitations | Clarity | Complaint | Severity | Evidence |
|---|---|---|---|---|---|---|---|---|
| T1 open album, browse | | / 3 | | | | | | |
| T2 photo, next ×2, back | | / 4 | | | | | | |
| T3 why + when | | / 2 | | | | | | |
| T4 open a person | | / 3 | | | | | | |
| T5 rename to Anna | | / 3 | | | | | | |
| T6 merge two groups | | / 5 | | | | | | |
| T7 fix a wrong photo; remove a statue group | | / 4 ; / 5 | | | | | | |
| T8 save one photo | | / 3 | | | | | | |
| T9 save Best 30 | | / 3 (target; GP ≈33) | | | | | | |
| T10 delete, restore, say how long | | / 7 | | | | | | |
| T11 upload 200, follow to Ready | | / 4 + picker | | | | | | |
| T12 left out, add one back | | / 4 | | | | | | |

## P1 Maya, desktop (1400 px)
*(Maya mostly uses her phone; run desktop only for T1, T2, T8 and T11, and mark the others "n/a".)*
| Task | Pass | Taps (vs GP desktop) | Dead ends | Hesitations | Clarity | Complaint | Severity | Evidence |
|---|---|---|---|---|---|---|---|---|
| T1 | | / 2 | | | | | | |
| T2 | | / 4 | | | | | | |
| T8 | | / 2 | | | | | | |
| T11 | | / 2 + picker | | | | | | |

## P2 Dan, phone (390 px)
| Task | Pass | Taps (vs GP phone) | Dead ends | Hesitations | Clarity | Complaint | Severity | Evidence |
|---|---|---|---|---|---|---|---|---|
| T1 | | / 3 | | | | | | |
| T2 | | / 4 | | | | | | |
| T3 | | / 2 | | | | | | |
| T4 | | / 3 | | | | | | |
| T5 | | / 3 | | | | | | |
| T6 | | / 5 | | | | | | |
| T7 | | / 4 ; / 5 | | | | | | |
| T8 | | / 3 | | | | | | |
| T9 | | / 3 | | | | | | |
| T10 | | / 7 | | | | | | |
| T11 | | / 4 + picker | | | | | | |
| T12 | | / 4 | | | | | | |

## P2 Dan, desktop (1400 px)
| Task | Pass | Taps (vs GP desktop) | Dead ends | Hesitations | Clarity | Complaint | Severity | Evidence |
|---|---|---|---|---|---|---|---|---|
| T1 | | / 2 | | | | | | |
| T2 | | / 4 | | | | | | |
| T3 | | / 2 | | | | | | |
| T4 | | / 2 | | | | | | |
| T5 | | / 3 | | | | | | |
| T6 | | / 5 | | | | | | |
| T7 | | / 4 ; / 5 | | | | | | |
| T8 | | / 2 | | | | | | |
| T9 | | / 2 | | | | | | |
| T10 | | / 5 | | | | | | |
| T11 | | / 2 + picker (drag-drop 1) | | | | | | |
| T12 | | / 3 | | | | | | |

## P3 Ruth, desktop (1400 px)
| Task | Pass | Taps (vs GP desktop) | Dead ends | Hesitations | Clarity | Complaint | Severity | Evidence |
|---|---|---|---|---|---|---|---|---|
| T1 | | / 2 | | | | | | |
| T2 | | / 4 | | | | | | |
| T3 | | / 2 | | | | | | |
| T4 | | / 2 | | | | | | |
| T5 | | / 3 | | | | | | |
| T6 | | / 5 | | | | | | |
| T7 | | / 4 ; / 5 | | | | | | |
| T8 | | / 2 | | | | | | |
| T9 | | / 2 | | | | | | |
| T10 (+ "what is kept, for how long" answered from the screens) | | / 5 | | | | | | |
| T11 | | / 2 + picker | | | | | | |
| T12 | | / 3 | | | | | | |

## P3 Ruth, phone (iPad / phone, 390 px)
*(Run T3, T8, T10 and T12 only; mark the others "n/a".)*
| Task | Pass | Taps (vs GP phone) | Dead ends | Hesitations | Clarity | Complaint | Severity | Evidence |
|---|---|---|---|---|---|---|---|---|
| T3 | | / 2 | | | | | | |
| T8 | | / 3 | | | | | | |
| T10 | | / 7 | | | | | | |
| T12 | | / 4 | | | | | | |

## Round summary
| | Phone | Desktop |
|---|---|---|
| Tasks passed | / 12 | / 12 |
| Taps, Albumify sum vs Google sum (75 phone, 36 desktop) | | |
| Dead ends | | |
| Serious complaints | | |
| Mean clarity | | |

**Blocking (any ✘):** list each one as task · persona · device · rule broken · one-line fix.

**Round result:** PASS / FAIL

**Compared with the last round:** better / same / worse per task, in one line each.
