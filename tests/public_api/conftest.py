"""Shared helpers for the public API tests: a locally made RSA key stands in for the sign-in provider's."""
from __future__ import annotations

import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

ISSUER = "https://clerk.albumify.test"


class Signer:
    """Makes the provider's session tokens; ``keys`` plays the provider's published key set (JWKS)."""

    def __init__(self):
        self.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.keys = SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(key=self.private.public_key()))

    def token(self, sub="user_1", email="ann@example.com", *, issuer=ISSUER, expires_in=300, key=None, **extra):
        now = int(time.time())
        claims = {"sub": sub, "iss": issuer, "iat": now, "exp": now + expires_in, **extra}
        if email is not None:
            claims["email"] = email
        return jwt.encode(claims, key or self.private, algorithm="RS256")


@pytest.fixture(scope="session")
def signer() -> Signer:
    return Signer()


def r2_signer():
    """A real ``R2ObjectStore`` on a boto3 client with test credentials: it signs links locally, sends nothing."""
    from sim_bench.storage.object_store import R2ObjectStore, r2_client
    return R2ObjectStore("albumify-test", r2_client("test", "test", account_id="acct"))


def public_app(signer: Signer, accounts, **kwargs):
    """The public API app with the test sign-in keys; ``kwargs`` go to ``create_app`` (albums, links, limits ...)."""
    from fastapi.testclient import TestClient

    from sim_bench.public_api.app import create_app
    from sim_bench.public_api.auth import AuthVerifier
    return TestClient(create_app(verifier=AuthVerifier(ISSUER, keys=signer.keys), accounts=accounts, **kwargs))
