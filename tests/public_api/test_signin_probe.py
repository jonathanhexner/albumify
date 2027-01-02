"""spec-124 R1-R7: the Google sign-in check, against a fake Clerk Frontend API (no network)."""
from __future__ import annotations

import subprocess
from pathlib import Path
from urllib.parse import urlencode

import httpx
import pytest

from scripts.check_google_signin import main, report
from sim_bench.public_api.signin_probe import GoogleRedirect, GoogleSignInProbe, ProbeResult, SignInConfig

ISSUER = "https://happy-fox-12.clerk.accounts.dev"
OURS = "123-abc.apps.googleusercontent.com"
CLERKS = "999-shared.apps.googleusercontent.com"
REPO = Path(__file__).resolve().parents[2]


def google_url(client_id=OURS, prompt="select_account", back=ISSUER + "/v1/oauth_callback",
               scope="openid email profile", host="accounts.google.com"):
    q = {"client_id": client_id, "redirect_uri": back, "response_type": "code", "scope": scope, "state": "s"}
    if prompt:
        q["prompt"] = prompt
    return f"https://{host}/o/oauth2/auth?" + urlencode(q)


def environment(google=True, email=("email_link",)):
    return {"user_settings": {
        "social": {"oauth_google": {"enabled": google, "strategy": "oauth_google"}},
        "attributes": {"email_address": {"enabled": True, "first_factors": list(email), "verifications": list(email)}}}}


class FakeClerk:
    """Answers the three Frontend API calls the probe makes and records them."""

    def __init__(self, env=None, redirect=None, status=200, odd=False):
        self.env = env or environment()
        self.redirect = redirect or google_url()
        self.status, self.odd, self.calls = status, odd, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append((request.method, request.url.path, dict(request.url.params)))
        if request.url.path == "/v1/dev_browser":
            return httpx.Response(200, json={"token": "dvb_1"})
        if self.status >= 400:
            return httpx.Response(self.status, text="nope")
        if self.odd:
            return httpx.Response(200, json=["not", "an", "object"])
        if request.url.path == "/v1/environment":
            return httpx.Response(200, json=self.env)
        if request.url.path == "/v1/client/sign_ins":
            return httpx.Response(200, json={"response": {"first_factor_verification": {
                "strategy": "oauth_google", "external_verification_redirect_url": self.redirect}}})
        return httpx.Response(404)


def probe(fake, client_id=OURS):
    return GoogleSignInProbe(SignInConfig(ISSUER, client_id), client=httpx.Client(transport=httpx.MockTransport(fake)))


class ut_Parse:
    def test_the_google_link_is_taken_apart(self):
        r = GoogleRedirect.parse(google_url(prompt="consent select_account"))
        assert (r.host, r.client_id, r.prompt, r.scopes) == (
            "accounts.google.com", OURS, "consent select_account", ["openid", "email", "profile"])
        assert r.redirect_uri == ISSUER + "/v1/oauth_callback"

    def test_account_portal_and_development_from_the_issuer(self):
        dev = SignInConfig(ISSUER, OURS)
        assert (dev.is_development, dev.account_portal) == (True, "https://happy-fox-12.accounts.dev")
        prod = SignInConfig("https://clerk.albumify.app", OURS)
        assert (prod.is_development, prod.account_portal) == (False, "https://accounts.albumify.app")

    def test_environment_wins_over_the_file(self, tmp_path, monkeypatch):
        f = tmp_path / "signin.yaml"
        f.write_text(f'clerk_issuer: "{ISSUER}/"\ngoogle_client_id: "{OURS}"\n', encoding="utf-8")
        monkeypatch.delenv("CLERK_ISSUER", raising=False)
        monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
        assert SignInConfig.load(f) == SignInConfig(ISSUER, OURS)
        monkeypatch.setenv("CLERK_ISSUER", "https://clerk.albumify.app")
        assert SignInConfig.load(f).clerk_issuer == "https://clerk.albumify.app"


class ut_Judge:
    def test_a_good_setup_passes_every_check(self):
        result = probe(FakeClerk()).calc()
        assert result.ok, result.problems
        assert result.passed == ["Google on", "email sign-in on", "goes to Google", "account picker", "own Google client",
                                 "returns to Clerk", "basic scopes"]

    @pytest.mark.parametrize("prompt", ["", "consent", "none"])
    def test_no_account_picker_is_a_problem(self, prompt):
        result = probe(FakeClerk(redirect=google_url(prompt=prompt))).calc()
        assert not result.ok and any("no account picker" in p for p in result.problems)

    def test_another_client_id_is_a_problem(self):
        result = probe(FakeClerk(redirect=google_url(client_id=CLERKS))).calc()
        assert any("not ours" in p and "Access blocked" in p for p in result.problems)

    def test_no_client_id_configured_is_a_problem_not_a_pass(self):
        result = probe(FakeClerk(), client_id="").calc()
        assert not result.ok and any("no google_client_id" in p for p in result.problems)

    def test_a_foreign_redirect_uri_is_a_problem(self):
        result = probe(FakeClerk(redirect=google_url(back="https://evil.example/cb"))).calc()
        assert any("not our Clerk host" in p for p in result.problems)

    def test_a_link_that_is_not_google_is_a_problem(self):
        result = probe(FakeClerk(redirect=google_url(host="accounts.goog1e.com"))).calc()
        assert any("not Google" in p for p in result.problems)

    @pytest.mark.parametrize("scope", ["openid email profile https://www.googleapis.com/auth/drive", ""])
    def test_extra_scopes_are_a_problem(self, scope):
        result = probe(FakeClerk(redirect=google_url(scope=scope))).calc()
        assert any("more than basic sign-in" in p for p in result.problems)

    def test_long_scope_names_are_basic(self):
        scope = "openid https://www.googleapis.com/auth/userinfo.email https://www.googleapis.com/auth/userinfo.profile"
        assert probe(FakeClerk(redirect=google_url(scope=scope))).calc().ok

    def test_email_link_off_is_a_problem(self):
        result = probe(FakeClerk(env=environment(email=("phone_code",)))).calc()
        assert any("email sign-in (link or code) is off" in p for p in result.problems)

    def test_an_email_code_also_counts(self):
        # the real Clerk app (2026-12-28) has email_code, not email_link
        assert probe(FakeClerk(env=environment(email=("email_code",)))).calc().ok

    def test_google_off_is_a_problem_and_no_sign_in_is_started(self):
        fake = FakeClerk(env=environment(google=False))
        result = probe(fake).calc()
        assert any("Google sign-in is off" in p for p in result.problems)
        assert not any(path == "/v1/client/sign_ins" for _, path, _ in fake.calls)


class ut_Probe:
    def test_development_calls_carry_the_dev_browser_token(self):
        fake = FakeClerk()
        probe(fake).calc()
        assert [path for _, path, _ in fake.calls] == ["/v1/dev_browser", "/v1/environment", "/v1/client/sign_ins"]
        assert all(params.get("__clerk_db_jwt") == "dvb_1" for _, path, params in fake.calls if path != "/v1/dev_browser")

    def test_clerk_unreachable_fails(self):
        def down(request):
            raise httpx.ConnectError("no route", request=request)
        result = probe(down).calc()
        assert not result.ok and result.problems[0].startswith("Clerk:")

    @pytest.mark.parametrize("fake", [FakeClerk(status=500), FakeClerk(odd=True)])
    def test_an_odd_answer_fails(self, fake):
        result = probe(fake).calc()
        assert not result.ok and result.passed == [] and result.problems[0].startswith("Clerk:")

    def test_a_sign_in_without_a_google_link_fails(self):
        def no_link(request):
            if request.url.path == "/v1/client/sign_ins":
                return httpx.Response(200, json={"response": {"first_factor_verification": {}}})
            return FakeClerk()(request)
        result = probe(no_link).calc()
        assert not result.ok and "no link to Google" in result.problems[0]

    def test_no_issuer_fails_without_calling_anyone(self):
        result = GoogleSignInProbe(SignInConfig("", OURS), client=httpx.Client(
            transport=httpx.MockTransport(lambda r: pytest.fail("called")))).calc()
        assert not result.ok and "no Clerk issuer" in result.problems[0]


class ut_Cli:
    def test_exit_code_and_ascii_output(self, capsys):
        assert main([], probe=probe(FakeClerk())) == 0
        good = capsys.readouterr().out
        assert "PASS account picker" in good and "OK: Google sign-in is set up" in good
        assert main([], probe=probe(FakeClerk(redirect=google_url(client_id=CLERKS, prompt="")))) == 1
        bad = capsys.readouterr().out
        assert "FAIL no account picker" in bad and "NOT OK: 2 problem(s)" in bad
        assert (good + bad).isascii()

    def test_report_replaces_non_ascii(self):
        assert report(ProbeResult(problems=["café"])) == ["FAIL caf?", "NOT OK: 1 problem(s)"]


class ut_NoSecrets:
    def test_no_google_client_secret_in_the_repo(self):
        # Google client secrets start with GOCSPX-; the secret belongs only in the Clerk dashboard (R6)
        hits = subprocess.run(["git", "grep", "-l", "-I", "-e", "GOCSPX-[A-Za-z0-9_-]\\{10,\\}"], cwd=REPO,
                              capture_output=True, text=True)
        assert hits.returncode == 1, hits.stdout

    def test_the_config_file_holds_only_public_values(self):
        text = (REPO / "configs" / "signin.yaml").read_text(encoding="utf-8")
        keys = {line.split(":")[0] for line in text.splitlines() if line and not line.startswith(("#", " "))}
        assert keys == {"clerk_issuer", "google_client_id"}
