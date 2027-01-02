# Tasks: Google sign-in that lets you choose the account (124)

**Spec:** [spec.md](spec.html) · [updates](updates.html) · [brief](brief.html)

## Design Notes
- **D1**: The probe calls Clerk's Frontend API the way Clerk's own button does: `POST /v1/dev_browser` (development
  apps only), `GET /v1/environment` (which sign-in ways are on), `POST /v1/client/sign_ins` with
  `strategy=oauth_google` (answers with the Google link in `first_factor_verification.external_verification_redirect_url`).
  Nothing is signed in and nothing is stored; the half-started sign-in expires on its own.
- **D2**: The Clerk host comes from the issuer (`https://<name>.clerk.accounts.dev` in development, `https://clerk.<domain>`
  in production). The Account Portal address for the return link is `https://<name>.accounts.dev` in development.
- **D3**: Config is two public values in `configs/signin.yaml`; `CLERK_ISSUER` in the environment overrides the file,
  the same name the API already reads (`sim_bench/public_api/app.py`).
- **D4**: HTTP through `httpx` (already installed); tests pass an `httpx.MockTransport`, no network.

## W1: Probe and judge
- [ ] T1.1 `SignInConfig.load`, `GoogleRedirect.parse`, `ProbeResult` in `sim_bench/public_api/signin_probe.py`; `configs/signin.yaml` (R2 R6)
- [ ] T1.2 `GoogleSignInProbe.environment`, `google_redirect`, `judge`, `calc` (R1-R5, R7)
- [ ] T1.3 Tests `tests/public_api/test_signin_probe.py`: `ut_Parse`, `ut_Judge`, `ut_Probe` (mock transport), `ut_NoSecrets` (R1-R7)

## W2: Script
- [ ] T2.1 `scripts/check_google_signin.py`: ASCII PASS/FAIL lines, exit 0/1, `--issuer`, `--client-id` overrides (R7)
- [ ] T2.2 Test `ut_Cli::test_exit_code_and_ascii_output` (R7)

## W3: Owner switches it on (owner, ~15 min, steps in brief.html)
- [ ] T3.1 Google Cloud console: project "Albumify", consent screen External + basic scopes + **Publish app**; OAuth client (Web) with Clerk's redirect URI (R4 R8)
- [ ] T3.2 Clerk dashboard: SSO connections -> Google -> custom credentials (client id + secret), **Always show account selector prompt** on; email link on (R1 R2 R5)
- [ ] T3.3 Client id and issuer into `configs/signin.yaml`; run the script until all PASS (R1-R5)

## W4: Two-account trial (owner, ~5 min)
- [ ] T4.1 Two personal Google accounts in one browser: picker shows both; Clerk Users shows two users (R8 R9)
- [ ] T4.2 One work account: signs in or shows the admin message; email link signs that address in (R10)

## W5: Hand over to the website
- [ ] T5.1 spec-122 R1: run the spec-124 judge on the site's Google button in `web/tests/e2e/signin.spec.ts` (R11)
- [ ] T5.2 `/code-review` -> REVIEW.md; CHANGES_LOG; ROADMAP
