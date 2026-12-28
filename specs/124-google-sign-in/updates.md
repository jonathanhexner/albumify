# spec-124 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap stage: **C** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** In Progress 2026-12-28

## 2026-12-28 — W1-W2 built; the real check confirms the cause

Built the probe, config and script. The check against the real Clerk app (`mighty-tuna-4814`, development):

```
PASS Google on
PASS email sign-in on
PASS goes to Google
PASS basic scopes
FAIL no account picker ...
FAIL no google_client_id in configs/signin.yaml ... (Clerk uses '787459168867-0v2orf...')
FAIL Google returns to 'clerk.shared.lcl.dev', not our Clerk host
NOT OK: 3 problem(s)
```

**Deviation:** R5 accepts an email one-time code as well as an email link: the real app has `email_code`, not
`email_link`, and either signs a person in without Google. Roadmap decision 11 said "email link"; no owner decision is
needed, because the code is the Clerk default and works on phones where a link opens another browser.
Also found: Facebook and LinkedIn are on (Clerk defaults, not planned); the guide recommends turning them off.

| Claim | Evidence |
|---|---|
| R1-R7 logic | `tests/public_api/test_signin_probe.py`: 27 passed (fake Clerk on `httpx.MockTransport`, no network) |
| R1 R2 R3 on the real app | **Fail today**, as reported by the owner: script output above |
| R4 R5 on the real app | PASS: script output above |
| R6 | `ut_NoSecrets`: no `GOCSPX-` secret in git; `configs/signin.yaml` holds only the two public keys |
| R8-R11 | not yet: owner steps A-D in `brief.html`, then spec-122 |

**Next:** owner does steps A-B in [brief.html](brief.html) (~15 min) and sends the Client ID; the script must print
7 PASS; then the two-account trial (step D).

## 2026-12-28 — Drafted and approved

Owner, trying Google sign-in on the Clerk app: "I don't have an option to switch accounts in google. it's using a
different account and it shows it's blocked." Then: "why don't we have this fixed? this is such a basic capability",
and "create dedicated PRD, then go with it" (approval to build).

Cause, from the setup notes: the Clerk app (created 2026-12-18) runs Google sign-in on Clerk's shared development
client, with the account picker off. No sign-in of ours has been built or tested yet (the website is spec-122), so
nothing caught it. Filed as SIGHTING-165.
