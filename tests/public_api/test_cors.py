"""spec-120 T6.3b (R11): the browser may call the API, and reach the R2 bucket, from the website's addresses only.

The API's CORS settings and the bucket rule both come from ``configs/public.yaml`` (``site_origins``). The bucket
rule is set through moto (an in-memory S3), never the real bucket."""
from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from sim_bench.control.db import ControlDB
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.app import create_app
from sim_bench.public_api.auth import AuthVerifier
from sim_bench.public_api.limits import load_limits
from tests.public_api.conftest import ISSUER

LIMITS = load_limits()
SITE = LIMITS.site_origins[0]


def client(signer, url, limits=LIMITS):
    return TestClient(create_app(verifier=AuthVerifier(ISSUER, keys=signer.keys), accounts=AccountRepo(ControlDB(url)),
                                 limits=limits))


def preflight(c, origin, method="GET", headers="authorization"):
    return c.options("/v1/albums", headers={"Origin": origin, "Access-Control-Request-Method": method,
                                            "Access-Control-Request-Headers": headers})


class ut_Cors:
    def test_preflight_allows_site_origin_only(self, signer, control_db_url):
        c = client(signer, control_db_url)
        ok = preflight(c, SITE)
        assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == SITE
        assert "authorization" in ok.headers["access-control-allow-headers"].lower()
        other = preflight(c, "https://evil.example")
        assert "access-control-allow-origin" not in other.headers

    @pytest.mark.parametrize("method,allowed", [("GET", True), ("POST", True), ("PATCH", True), ("DELETE", True),
                                                ("PUT", False)])
    def test_only_the_api_methods(self, signer, control_db_url, method, allowed):
        r = preflight(client(signer, control_db_url), SITE, method)
        assert (r.status_code == 200) is allowed

    def test_a_simple_request_from_another_origin_gets_no_allow_header(self, signer, control_db_url):
        c = client(signer, control_db_url)
        assert c.get("/health", headers={"Origin": SITE}).headers["access-control-allow-origin"] == SITE
        assert "access-control-allow-origin" not in c.get("/health", headers={"Origin": "https://evil.example"}).headers

    def test_origin_regex_for_preview_addresses(self, signer, control_db_url):
        lim = replace(LIMITS, site_origin_regex=r"https://albumify-[a-z0-9]+\.vercel\.app")
        c = client(signer, control_db_url, lim)
        assert preflight(c, "https://albumify-pr12.vercel.app").headers["access-control-allow-origin"] \
            == "https://albumify-pr12.vercel.app"
        assert "access-control-allow-origin" not in preflight(c, "https://albumify-pr12.vercel.app.evil.io").headers


class ut_BucketRule:
    def test_bucket_rule_allows_signed_put_and_get_from_the_site(self):
        import boto3
        from moto import mock_aws

        from scripts.r2_cors import apply_rules, cors_rules

        rules = cors_rules(LIMITS)
        with mock_aws():
            s3 = boto3.client("s3", region_name="us-east-1")
            s3.create_bucket(Bucket="albumify")
            got = apply_rules(s3, "albumify", rules)
        rule = got["CORSRules"][0]
        assert rule["AllowedOrigins"] == list(LIMITS.site_origins)
        assert sorted(rule["AllowedMethods"]) == ["GET", "PUT"] and rule["AllowedHeaders"] == ["Content-Type"]

    def test_no_origins_is_refused(self):
        from scripts.r2_cors import cors_rules
        with pytest.raises(ValueError, match="site_origins"):
            cors_rules(replace(LIMITS, site_origins=()))

    def test_dry_run_changes_nothing(self, capsys, monkeypatch):
        from scripts import r2_cors
        monkeypatch.setattr(r2_cors, "admin_client", lambda: pytest.fail("a dry run must not connect"))
        assert r2_cors.main([]) == 0
        assert SITE in capsys.readouterr().out
