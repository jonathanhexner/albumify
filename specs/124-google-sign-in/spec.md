# spec-124 — Google sign-in that lets you choose the account
**Status:** In Progress · **Created:** 2026-12-28 · **Roadmap:** Stage C (before spec-122 W1) · **Resolves:** SIGHTING-165

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective
"Continue with Google" must always let the person pick which Google account to use, and must never show "Access blocked".
Today Clerk signs in with whichever account the browser has open and uses Clerk's shared test client, which Google blocks.
A script checks this against the real Clerk app in seconds, so the website (spec-122) starts on a sign-in we know works.

## 2. Requirements
| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ◐ partly done | Google is always asked to show the account picker: the redirect to Google carries `prompt=select_account` | `tests/public_api/test_signin_probe.py::ut_Judge::test_no_account_picker_is_a_problem`; real: `scripts/check_google_signin.py` prints `PASS account picker` |
| R2 | ◐ partly done | Sign-in uses Albumify's own Google client, not Clerk's shared one: the redirect's `client_id` equals `google_client_id` in `configs/signin.yaml` | `ut_Judge::test_another_client_id_is_a_problem`; real: the script prints `PASS own Google client` |
| R3 | ◐ partly done | Google comes back to our Clerk app: the redirect's `redirect_uri` is on the Clerk host of `clerk_issuer` | `ut_Judge::test_a_foreign_redirect_uri_is_a_problem`; real: the script prints `PASS returns to Clerk` |
| R4 | ● done | Only the basic scopes are asked for (`openid`, `email`, `profile`), so Google needs no app review and work accounts are not refused for scope | `ut_Judge::test_extra_scopes_are_a_problem`; real: the script prints `PASS basic scopes` |
| R5 | ● done | Google and email sign-in (a link or a one-time code) are both switched on in the Clerk app: email is the way in when Google refuses an account | `ut_Judge::test_email_link_off_is_a_problem`, `ut_Judge::test_an_email_code_also_counts`; real: the script prints `PASS Google on`, `PASS email sign-in on` |
| R6 | ● done | The check needs no secret: only the public issuer and the public client id; the Google client secret lives only in the Clerk dashboard, never in the repo | `ut_NoSecrets::test_no_google_client_secret_in_the_repo`; review of `configs/signin.yaml` |
| R7 | ● done | Every failure is named in plain ASCII and the script exits 1; Clerk unreachable or answering oddly is a failure, never a pass | `ut_Probe::test_clerk_unreachable_fails`, `ut_Probe::test_an_odd_answer_fails`, `ut_Cli::test_exit_code_and_ascii_output` |
| R8 | ○ planned | Google's consent screen is published ("In production"), so a Google account that is not on a test list can sign in | real: owner signs in with a second personal account not on any list (updates.md) |
| R9 | ○ planned | With two Google accounts open in one browser, the picker shows both, and each becomes its own Clerk user | real: owner, two accounts, Clerk dashboard Users shows two users (updates.md) |
| R10 | ○ planned | A work or school account either signs in, or Google shows its admin's message; in both cases email sign-in still lets that address in | real: owner, one work account (updates.md) |
| R11 | ○ planned | The website keeps all of this: spec-122's sign-in test runs the same judge on the site's own Google button | spec-122 R1 check `web/tests/e2e/signin.spec.ts` (pointer added to spec-122) |

**Definition of done:** the script passes on the real Clerk app, R8-R10 are recorded with the owner's real accounts, unit tests green, REVIEW.md with no High.
Cost: none (Google sign-in client and Clerk free plan). Data: no existing users to move (no public sign-ups yet).

## 3. Plan
```mermaid
flowchart TD
  S1["<b>● W1: Probe and judge</b><br/><i>sim_bench/public_api/signin_probe.py (new), configs/signin.yaml (new)</i>"] --> C1{{"check R1 R2 R3 R4 R5 R6 R7"}}
  C1 --> S2["<b>● W2: Script</b><br/><i>scripts/check_google_signin.py (new)</i>"] --> C2{{"check R7"}}
  C2 --> S3["<b>○ W3: Owner switches it on</b><br/><i>Google Cloud console: client + published consent screen; Clerk dashboard: own credentials, account picker</i>"] --> C3{{"check R1 R2 R3 R4 R5 on the real app"}}
  C3 --> S4["<b>○ W4: Two-account trial</b><br/><i>owner's browser, Clerk Account Portal</i>"] --> C4{{"check R8 R9 R10"}}
  C4 --> S5["<b>○ W5: Hand over to the website</b><br/><i>specs/122-public-website/spec.md</i>"] --> C5{{"check R11"}}
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class S1,S2 done
  class S3,S4,S5 todo
  class C1,C2,C3,C4,C5 check
```

## 4. Class diagram
```mermaid
classDiagram
  direction TB
  class SignInConfig {
    ✚ clerk_issuer: str
    ✚ google_client_id: str
    ✚ load(path) SignInConfig
  }
  class GoogleRedirect {
    ✚ client_id: str
    ✚ prompt: str
    ✚ redirect_uri: str
    ✚ scopes: List~str~
    ✚ parse(url) GoogleRedirect
  }
  class ProbeResult {
    ✚ passed: List~str~
    ✚ problems: List~str~
    ✚ ok: bool
  }
  class GoogleSignInProbe {
    ✚ config: SignInConfig
    ✚ calc() ProbeResult
    ✚ environment() dict
    ✚ google_redirect() GoogleRedirect
    ✚ judge(env, redirect) ProbeResult
  }
  class AuthVerifier {
    +issuer: str
    verify(token) Claims
  }
  GoogleSignInProbe --> SignInConfig
  GoogleSignInProbe --> GoogleRedirect
  GoogleSignInProbe --> ProbeResult
  SignInConfig ..> AuthVerifier : same issuer
  style SignInConfig fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style GoogleRedirect fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style ProbeResult fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style GoogleSignInProbe fill:#E3F3E5,stroke:#3E8A4B,stroke-width:2px
  style AuthVerifier fill:#F1F3F2,stroke:#8A948F
```

## 5. New files
| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `sim_bench/public_api/signin_probe.py` | `SignInConfig`, `GoogleRedirect`, `ProbeResult`, `GoogleSignInProbe` | ask the real Clerk app (its public Frontend API) where "Continue with Google" sends a person, and judge that link | `load`, `parse`, `calc`, `environment`, `google_redirect`, `judge` | `clerk_issuer`, `google_client_id`, `client_id`, `prompt`, `redirect_uri`, `scopes`, `passed`, `problems` || ● |
| `configs/signin.yaml` | — | the public Clerk issuer and Albumify's public Google client id (no secrets) | — | `clerk_issuer`, `google_client_id` || ● |
| `scripts/check_google_signin.py` | — | one command: print PASS / FAIL per check, exit 1 on any failure | `main` | — || ● |
| `specs/124-google-sign-in/brief.html` | — | layered brief with the owner's click-by-click steps for Google Cloud and Clerk | — | — || ● |

## 6. Modified files
| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `specs/122-public-website/spec.md` | R1 | Clerk sign-in (Google + email link), no check of where Google sends the person | R1 also runs the spec-124 judge on the site's Google button | R11 || ● |
| `docs/project/SIGHTINGS.md` | — | — | SIGHTING-165: no account picker, "Access blocked" | R1 R2 || ● |
| `ROADMAP.md` | Specs table, Current position | no spec-124 | row for 124, before spec-122 W1 | — || ● |

## Decisions, risks, non-goals
- **Decision:** the check reads Clerk's public Frontend API (the same calls Clerk's own sign-in button makes); no browser, no Google login, so it runs in seconds and in CI.
- **Decision:** the account picker is Clerk's "Always show account selector prompt" setting on the Google connection; our own Google client is required for production anyway.
- **Risk:** a work account's admin can still refuse outside apps; Albumify cannot override that. R10 makes the email link the way in.
- **Risk:** Clerk can change its Frontend API answer; the probe then fails loudly (R7), never passes silently.
- **Non-goal:** Apple or Microsoft sign-in; building the website's sign-in page (spec-122 W1).
