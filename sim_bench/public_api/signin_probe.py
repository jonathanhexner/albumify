"""Check where "Continue with Google" really sends a person (spec-124 R1-R7).

    SignInConfig       the public Clerk issuer and Albumify's public Google client id (``configs/signin.yaml``)
    GoogleRedirect     the link to Google that Clerk hands out, taken apart: client id, prompt, return address, scopes
    ProbeResult        one line per check that passed, one per problem
    GoogleSignInProbe  asks the real Clerk app through its public Frontend API, the same calls Clerk's own sign-in
                       button makes: ``/v1/dev_browser`` (development apps only), ``/v1/environment`` and
                       ``/v1/client/sign_ins`` with ``strategy=oauth_google``. Nothing is signed in or stored; the
                       half-started sign-in expires on its own. No secret is needed.

Clerk answering oddly or not at all is a problem, never a pass (R7).
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
from urllib.parse import parse_qs, urlsplit

import httpx
import yaml

logger = logging.getLogger(__name__)

__all__ = ["SignInConfig", "GoogleRedirect", "ProbeResult", "GoogleSignInProbe", "ProbeError", "CONFIG_PATH"]

CONFIG_PATH = Path(__file__).resolve().parents[2] / "configs" / "signin.yaml"
GOOGLE_HOSTS = ("accounts.google.com",)
# Basic sign-in scopes; Google accepts them without an app review and in both spellings
BASIC_SCOPES = {"openid", "email", "profile",
                "https://www.googleapis.com/auth/userinfo.email", "https://www.googleapis.com/auth/userinfo.profile"}
DEV_SUFFIX = ".clerk.accounts.dev"


class ProbeError(Exception):
    """Clerk could not be reached, or answered in a shape this probe does not know."""


@dataclass(frozen=True, slots=True)
class SignInConfig:
    clerk_issuer: str          # e.g. https://<name>.clerk.accounts.dev (development) or https://clerk.<domain>
    google_client_id: str      # Albumify's own Google client: public, shown to every visitor by Google

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> "SignInConfig":
        """The file, with ``CLERK_ISSUER`` / ``GOOGLE_CLIENT_ID`` from the environment winning (the API reads the same
        ``CLERK_ISSUER``)."""
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        issuer = os.environ.get("CLERK_ISSUER") or data.get("clerk_issuer") or ""
        client_id = os.environ.get("GOOGLE_CLIENT_ID") or data.get("google_client_id") or ""
        return cls(clerk_issuer=str(issuer).rstrip("/"), google_client_id=str(client_id).strip())

    @property
    def frontend_api(self) -> str:
        """Clerk's Frontend API lives on the issuer's host."""
        return self.clerk_issuer.rstrip("/")

    @property
    def is_development(self) -> bool:
        return urlsplit(self.clerk_issuer).hostname.endswith(DEV_SUFFIX) if self.clerk_issuer else False

    @property
    def account_portal(self) -> str:
        """Clerk's hosted sign-in pages: ``<name>.accounts.dev`` in development, ``accounts.<domain>`` in production."""
        host = urlsplit(self.clerk_issuer).hostname or ""
        if host.endswith(DEV_SUFFIX):
            return "https://" + host[: -len(DEV_SUFFIX)] + ".accounts.dev"
        return "https://" + ("accounts." + host[len("clerk."):] if host.startswith("clerk.") else host)


@dataclass(frozen=True, slots=True)
class GoogleRedirect:
    url: str
    host: str
    client_id: str
    prompt: str
    redirect_uri: str
    scopes: List[str]

    @classmethod
    def parse(cls, url: str) -> "GoogleRedirect":
        parts = urlsplit(url)
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        return cls(url=url, host=parts.hostname or "", client_id=q.get("client_id", ""), prompt=q.get("prompt", ""),
                   redirect_uri=q.get("redirect_uri", ""), scopes=q.get("scope", "").split())


@dataclass(slots=True)
class ProbeResult:
    passed: List[str] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems and bool(self.passed)


class GoogleSignInProbe:
    """Config in ``__init__``; ``calc()`` asks Clerk and judges the answer. ``client`` is any ``httpx.Client``
    (tests pass one on an ``httpx.MockTransport``)."""

    def __init__(self, config: SignInConfig, *, client: Optional[httpx.Client] = None, return_url: Optional[str] = None,
                 timeout_s: float = 15.0):
        self.config = config
        self.client = client or httpx.Client(timeout=timeout_s)
        self.return_url = return_url or config.account_portal + "/sign-in/sso-callback"
        self._dev_token: Optional[str] = None

    # -- the one entry point -------------------------------------------------------------------------------
    def calc(self) -> ProbeResult:
        if not self.config.clerk_issuer:
            return ProbeResult(problems=["no Clerk issuer: set clerk_issuer in configs/signin.yaml or CLERK_ISSUER"])
        try:
            env = self.environment()
            redirect = self.google_redirect() if _google_on(env) else None
        except ProbeError as exc:
            logger.warning("sign-in probe: %s", exc)
            return ProbeResult(problems=[f"Clerk: {exc}"])
        return self.judge(env, redirect)

    # -- Clerk calls -----------------------------------------------------------------------------------------
    def environment(self) -> dict:
        """Which sign-in ways the Clerk app has switched on."""
        return self._call("GET", "/v1/environment")

    def google_redirect(self) -> GoogleRedirect:
        """Start a Google sign-in the way Clerk's button does and return where it sends the browser."""
        body = self._call("POST", "/v1/client/sign_ins",
                          data={"strategy": "oauth_google", "redirect_url": self.return_url,
                                "action_complete_redirect_url": self.config.account_portal})
        sign_in = body.get("response", body)
        url = ((sign_in or {}).get("first_factor_verification") or {}).get("external_verification_redirect_url")
        if not url:
            raise ProbeError("the sign-in answer has no link to Google (first_factor_verification."
                             "external_verification_redirect_url)")
        return GoogleRedirect.parse(url)

    # -- the checks -----------------------------------------------------------------------------------------
    def judge(self, env: dict, redirect: Optional[GoogleRedirect]) -> ProbeResult:
        r = ProbeResult()

        def check(good: bool, ok_text: str, bad_text: str) -> None:
            (r.passed if good else r.problems).append(ok_text if good else bad_text)

        check(_google_on(env), "Google on", "Google sign-in is off in the Clerk app")
        check(_email_sign_in_on(env), "email sign-in on", "email sign-in (link or code) is off in the Clerk app (the "
                                                          "way in when Google refuses an account)")
        if redirect is None:
            return r
        check(redirect.host in GOOGLE_HOSTS, "goes to Google", f"the Google button goes to {redirect.host!r}, not Google")
        check("select_account" in redirect.prompt.split(), "account picker",
              "no account picker: Google signs in whichever account the browser has open (Clerk: SSO connections -> "
              "Google -> Always show account selector prompt)")
        want = self.config.google_client_id
        if not want:
            r.problems.append("no google_client_id in configs/signin.yaml: cannot tell our Google client from Clerk's "
                              f"shared one (Clerk uses {redirect.client_id!r})")
        else:
            check(redirect.client_id == want, "own Google client",
                  f"Google client is {redirect.client_id!r}, not ours ({want!r}): Clerk's shared development client "
                  "is shown as 'Access blocked' (Clerk: Google -> Use custom credentials)")
        back = urlsplit(redirect.redirect_uri).hostname or ""
        check(back == urlsplit(self.config.frontend_api).hostname, "returns to Clerk",
              f"Google returns to {back!r}, not our Clerk host")
        extra = sorted(set(redirect.scopes) - BASIC_SCOPES)
        check(bool(redirect.scopes) and not extra, "basic scopes",
              f"asks Google for more than basic sign-in: {extra or 'no scopes'}")
        return r

    # -- plumbing -------------------------------------------------------------------------------------------
    def _call(self, method: str, path: str, data: Optional[dict] = None) -> dict:
        params = {}
        if self.config.is_development:
            params["__clerk_db_jwt"] = self._dev_browser()
        try:
            resp = self.client.request(method, self.config.frontend_api + path, params=params, data=data,
                                       headers={"Origin": self.config.account_portal})
        except httpx.HTTPError as exc:
            raise ProbeError(f"{method} {path} failed: {exc.__class__.__name__}: {exc}") from exc
        if resp.status_code >= 400:
            raise ProbeError(f"{method} {path} answered {resp.status_code}: {resp.text[:200]}")
        try:
            body = resp.json()
        except ValueError as exc:
            raise ProbeError(f"{method} {path} did not answer JSON") from exc
        if not isinstance(body, dict):
            raise ProbeError(f"{method} {path} answered {type(body).__name__}, not an object")
        return body

    def _dev_browser(self) -> str:
        """Development Clerk apps want a 'dev browser' token on every Frontend API call."""
        if self._dev_token is None:
            try:
                resp = self.client.post(self.config.frontend_api + "/v1/dev_browser",
                                        headers={"Origin": self.config.account_portal})
                body = resp.json() if resp.status_code < 400 else {}
            except (httpx.HTTPError, ValueError) as exc:
                raise ProbeError(f"POST /v1/dev_browser failed: {exc}") from exc
            token = body.get("token") or body.get("id") if isinstance(body, dict) else None
            if not token:
                raise ProbeError(f"POST /v1/dev_browser answered {resp.status_code} without a token")
            self._dev_token = token
        return self._dev_token


def _google_on(env: dict) -> bool:
    social = ((env.get("user_settings") or {}).get("social") or {})
    return bool((social.get("oauth_google") or {}).get("enabled"))


def _email_sign_in_on(env: dict) -> bool:
    """A link or a one-time code by email: either signs a person in without Google."""
    email = (((env.get("user_settings") or {}).get("attributes") or {}).get("email_address") or {})
    ways = set(email.get("first_factors") or []) | set(email.get("verifications") or [])
    return bool(email.get("enabled")) and bool(ways & {"email_link", "email_code"})
