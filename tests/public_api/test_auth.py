"""spec-120 R1: every public route except /health needs a valid sign-in token from the provider."""
from __future__ import annotations

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from sim_bench.control.db import ControlDB
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.api.database.models import Base
from sim_bench.public_api.app import create_app
from sim_bench.public_api.auth import AuthError, AuthVerifier, bearer_token
from sim_bench.public_api.deleter import AlbumDeleter
from sim_bench.public_api.uploads import UploadService
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.conftest import ISSUER


@pytest.fixture
def verifier(signer):
    return AuthVerifier(ISSUER, keys=signer.keys)


class ut_AuthVerifier:
    def test_a_valid_token_gives_the_user_and_a_lower_case_email(self, verifier, signer):
        claims = verifier.verify(signer.token(sub="user_9", email="Ann@Example.COM"))
        assert (claims.subject, claims.email) == ("user_9", "ann@example.com")

    @pytest.mark.parametrize("case", ["missing", "expired", "other_issuer", "other_key", "tampered", "no_email",
                                      "hs256_with_public_key", "garbage"])
    def test_a_bad_token_is_refused(self, verifier, signer, case):
        good = signer.token()
        token = {
            "missing": None,
            "expired": signer.token(expires_in=-60),
            "other_issuer": signer.token(issuer="https://evil.example"),
            "other_key": signer.token(key=rsa.generate_private_key(public_exponent=65537, key_size=2048)),
            "tampered": good.rsplit(".", 2)[0] + "." + jwt.utils.base64url_encode(b'{"sub":"admin"}').decode()
                        + "." + good.rsplit(".", 1)[1],
            "no_email": signer.token(email=None),
            "hs256_with_public_key": jwt.encode({"sub": "x", "iss": ISSUER, "iat": int(time.time()),
                                                 "exp": int(time.time()) + 60, "email": "a@b.c"},
                                                "not-the-key", algorithm="HS256"),
            "garbage": "not.a.token",
        }[case]
        with pytest.raises(AuthError):
            verifier.verify(token)

    def test_bearer_header_parsing(self):
        assert bearer_token("Bearer abc") == "abc"
        assert bearer_token("bearer  abc ") == "abc"
        assert bearer_token("Basic abc") is None
        assert bearer_token("Bearer ") is None
        assert bearer_token(None) is None


class ut_PublicAppAuth:
    @pytest.fixture
    def client(self, verifier, control_db_url, tmp_path):
        accounts = AccountRepo(ControlDB(control_db_url))
        Base.metadata.create_all(accounts.db.engine)     # the API tables beside the job tables, as on Neon
        accounts.invite("ann@example.com")
        uploads = UploadService(accounts.db, LocalObjectStore(tmp_path / "uploads"))
        deleter = AlbumDeleter(accounts.db, jobs_store=LocalObjectStore(tmp_path / "jobs"),
                               uploads_store=uploads.store)             # the purge route needs its stores
        return TestClient(create_app(verifier=verifier, accounts=accounts, uploads=uploads, deleter=deleter))

    def test_health_needs_no_token(self, client):
        assert client.get("/health").status_code == 200

    # path, method, the answer with a valid token (past sign-in: 422 = no body sent, 404 = no such upload or album;
    # complete is 403 first: this account never agreed to face grouping, spec-122 W0)
    ROUTES = [
        ("/v1/me", "get", 200), ("/v1/me/consent", "post", 200), ("/v1/me/consent", "delete", 200),
        ("/v1/uploads", "post", 422), ("/v1/uploads/x/complete", "post", 403), ("/v1/uploads/x/resign", "post", 422),
        ("/v1/albums/x/photos/ph/save", "get", 404), ("/v1/albums/x/purge", "post", 404),
        ("/v1/albums", "get", 200), ("/v1/albums/x", "get", 404), ("/v1/albums/x/photos", "get", 404),
        ("/v1/albums/x/people", "get", 404), ("/v1/albums/x/developer", "get", 404),
        ("/v1/albums/x/people/p", "patch", 422), ("/v1/albums/x/people/merge", "post", 422),
        ("/v1/albums/x/people/p/not-a-person", "post", 404), ("/v1/albums/x/rerun", "post", 422),
        ("/v1/albums/x", "delete", 404), ("/v1/albums/x/restore", "post", 404), ("/v1/me", "delete", 200),
        ("/v1/me/restore", "post", 200), ("/v1/reports", "post", 422),
        ("/v1/albums/x/share", "get", 404), ("/v1/albums/x/share", "put", 422), ("/v1/albums/x/share", "delete", 404)]
    # spec-123: what a share link shows is read without an account (the token is the key)
    NO_SIGN_IN = {("/health", "get"), ("/v1/shared/album", "post"), ("/v1/shared/save", "post")}

    @pytest.mark.parametrize("path,method,signed_in", ROUTES)
    def test_every_other_route_needs_a_valid_token(self, client, signer, path, method, signed_in):
        call = getattr(client, method)
        assert call(path).status_code == 401
        assert call(path, headers={"Authorization": "Bearer junk"}).status_code == 401
        assert call(path, headers={"Authorization": f"Bearer {signer.token(expires_in=-60)}"}).status_code == 401
        assert call(path, headers={"Authorization": f"Bearer {signer.token()}"}).status_code == signed_in

    def test_every_route_is_covered(self, client):
        """A new route, or a new method on a path, must be added to the 401 test above (or be /health)."""
        routes = {(r.path, m.lower()) for r in client.app.routes if getattr(r, "include_in_schema", False)
                  for m in r.methods}
        names = {"x": "{job_id}", "p": "{person_id}", "ph": "{photo_id}"}

        def template(path: str) -> str:
            parts = [names.get(part, part) for part in path.split("/")]
            return "/".join(parts).replace("/uploads/{job_id}", "/uploads/{upload_id}")

        tested = {(template(path), method) for path, method, _ in self.ROUTES}
        assert routes - self.NO_SIGN_IN == tested

    @pytest.mark.parametrize("path,body", [("/v1/shared/album", {}), ("/v1/shared/save", {"n": 1})])
    def test_share_links_open_without_a_token(self, client, path, body):
        """spec-123 R2: no sign-in asked; an unknown link is 404 link_off, a missing body 422, never 401."""
        assert client.post(path, json={"token": "x" * 32, **body}).json()["code"] == "link_off"
        assert client.post(path).status_code == 422
