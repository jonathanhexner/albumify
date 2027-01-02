"""spec-120 T6.3b (R11): the browser may call the API, and reach the R2 bucket, from the website's addresses only.

The API's CORS settings and the bucket rule both come from ``configs/public.yaml`` (``site_origins``), which names no
origin until the website has its address; a developer sets ``$ALBUMIFY_SITE_ORIGINS``. These tests use the
production file with that one override, as a developer would. The bucket rule is set through moto (an in-memory S3),
never the real bucket."""
from __future__ import annotations

from dataclasses import replace

import pytest

from sim_bench.control.db import ControlDB
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.limits import SITE_ORIGINS_ENV, load_limits
from tests.public_api.conftest import public_app

DEV_SITE = "http://localhost:3000"


@pytest.fixture
def limits(monkeypatch):
    monkeypatch.setenv(SITE_ORIGINS_ENV, DEV_SITE)
    return load_limits()


def client(signer, url, limits):
    return public_app(signer, AccountRepo(ControlDB(url)), limits=limits)


def preflight(c, origin, method="GET", headers="authorization"):
    return c.options("/v1/albums", headers={"Origin": origin, "Access-Control-Request-Method": method,
                                            "Access-Control-Request-Headers": headers})


def test_production_config_names_no_origin(monkeypatch):
    monkeypatch.delenv(SITE_ORIGINS_ENV, raising=False)
    assert load_limits().site_origins == () and load_limits().site_origin_regex == ""


def test_the_environment_sets_the_origins(monkeypatch):
    monkeypatch.setenv(SITE_ORIGINS_ENV, " https://albumify.app , http://localhost:3000 ")
    assert load_limits().site_origins == ("https://albumify.app", "http://localhost:3000")


class ut_Cors:
    def test_preflight_allows_site_origin_only(self, signer, control_db_url, limits):
        c = client(signer, control_db_url, limits)
        ok = preflight(c, DEV_SITE)
        assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == DEV_SITE
        assert "authorization" in ok.headers["access-control-allow-headers"].lower()
        assert ok.headers["access-control-max-age"] == str(limits.cors_max_age_s)
        other = preflight(c, "https://evil.example")
        assert "access-control-allow-origin" not in other.headers

    def test_without_origins_no_browser_gets_in(self, signer, control_db_url, monkeypatch):
        monkeypatch.delenv(SITE_ORIGINS_ENV, raising=False)
        assert "access-control-allow-origin" not in preflight(client(signer, control_db_url, load_limits()),
                                                              DEV_SITE).headers

    @pytest.mark.parametrize("method,allowed", [("GET", True), ("POST", True), ("PATCH", True), ("DELETE", True),
                                                ("PUT", True), ("HEAD", False)])
    def test_only_the_methods_routes_use_today(self, signer, control_db_url, limits, method, allowed):
        """PATCH came with the people rename (W6b), DELETE with deleting albums and the account (W6c), PUT with
        share links (spec-123)."""
        r = preflight(client(signer, control_db_url, limits), DEV_SITE, method)
        assert (r.status_code == 200) is allowed

    def test_a_simple_request_from_another_origin_gets_no_allow_header(self, signer, control_db_url, limits):
        c = client(signer, control_db_url, limits)
        assert c.get("/health", headers={"Origin": DEV_SITE}).headers["access-control-allow-origin"] == DEV_SITE
        assert "access-control-allow-origin" not in c.get("/health", headers={"Origin": "https://evil.example"}).headers

    def test_origin_regex_for_preview_addresses_is_anchored_to_the_team(self, signer, control_db_url, limits):
        lim = replace(limits, site_origin_regex=r"^https://albumify-[a-z0-9-]+-hexner\.vercel\.app$")
        c = client(signer, control_db_url, lim)
        ok = "https://albumify-pr12-hexner.vercel.app"
        assert preflight(c, ok).headers["access-control-allow-origin"] == ok
        for bad in ("https://albumify-pr12-hexner.vercel.app.evil.io", "https://albumify-x-mallory.vercel.app"):
            assert "access-control-allow-origin" not in preflight(c, bad).headers


class ut_BucketRule:
    def test_bucket_rule_allows_signed_put_and_get_from_the_site(self, limits):
        import boto3
        from moto import mock_aws

        from scripts.r2_cors import apply_rules, cors_rules

        with mock_aws():
            s3 = boto3.client("s3", region_name="us-east-1")
            s3.create_bucket(Bucket="albumify")
            got = apply_rules(s3, "albumify", cors_rules(limits))
        rule = got["CORSRules"][0]
        assert rule["AllowedOrigins"] == [DEV_SITE]
        assert sorted(rule["AllowedMethods"]) == ["GET", "PUT"] and rule["AllowedHeaders"] == ["Content-Type"]
        assert rule["MaxAgeSeconds"] == limits.cors_max_age_s

    def test_no_origins_is_refused(self, limits):
        from scripts.r2_cors import cors_rules
        with pytest.raises(ValueError, match="site_origins"):
            cors_rules(replace(limits, site_origins=()))

    def test_dry_run_changes_nothing(self, capsys, monkeypatch, limits):
        from scripts import r2_cors
        monkeypatch.setattr(r2_cors, "admin_client", lambda: pytest.fail("a dry run must not connect"))
        monkeypatch.setattr(r2_cors, "load_env", lambda: None)   # never this machine's .env (a Neon URL) in a test
        assert r2_cors.main([]) == 0
        assert DEV_SITE in capsys.readouterr().out
