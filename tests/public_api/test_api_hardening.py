"""spec-128 R8-R10: the public API's answer headers, docs off, the per-account request limit, the share miss limit
keyed on the viewer the site forwards (spec-123 F1), and two first share PUTs at once (spec-123 F2)."""
from __future__ import annotations

from dataclasses import replace

import pytest
from sqlalchemy import func, select

from sim_bench.control.models import ShareLink
from sim_bench.public_api.api_hardening import DOCS_ENV, AccountThrottle
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.share_routes import SITE_KEY_ENV, SITE_KEY_HEADER, VIEWER_HEADER
from sim_bench.public_api.shares import ShareSettings
from tests.public_api.album_world import ANN, EMAILS, make_world
from tests.public_api.conftest import public_app, r2_signer

LIMITS = load_limits()
BAD_TOKEN = "A" * 32                        # well formed, opens nothing


class World:
    def __init__(self, url, signer, limits=LIMITS):
        self.w = make_world(url)
        self.client = public_app(signer, self.w.accounts, albums=self.w.repo, links=r2_signer(), limits=limits)
        self.signer = signer

    def auth(self, who=ANN):
        return {"Authorization": f"Bearer {self.signer.token(sub=who, email=EMAILS[who])}"}


@pytest.fixture
def world(control_db_url, signer):
    return World(control_db_url, signer)


class ut_Headers:
    def test_private_answers_say_nosniff_no_store_no_referrer(self, world):
        r = world.client.get("/v1/albums", headers=world.auth())
        assert r.status_code == 200
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["Cache-Control"] == "no-store"
        assert r.headers["Referrer-Policy"] == "no-referrer"
        assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]

    def test_errors_and_health_carry_them_too(self, world):
        r = world.client.get("/v1/albums")                       # 401
        assert r.status_code == 401 and r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["Cache-Control"] == "no-store"
        h = world.client.get("/health")
        assert h.headers["X-Content-Type-Options"] == "nosniff" and "Cache-Control" not in h.headers

    def test_a_routes_own_cache_header_is_kept(self, world):
        r = world.client.post("/v1/shared/album", json={"token": BAD_TOKEN})
        assert r.status_code == 404 and r.headers["X-Robots-Tag"] == "noindex, nofollow"


class ut_Docs:
    def test_docs_and_openapi_are_not_served(self, world):
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert world.client.get(path).status_code == 404, path

    def test_served_only_when_asked(self, control_db_url, signer, monkeypatch):
        monkeypatch.setenv(DOCS_ENV, "1")
        assert World(control_db_url, signer).client.get("/openapi.json").status_code == 200

    def test_the_contract_is_still_made_from_the_code(self, world):
        assert "/v1/albums" in world.client.app.openapi()["paths"]


class ut_AccountThrottle:
    def test_over_the_minute_the_account_gets_429_others_do_not(self, control_db_url, signer):
        world = World(control_db_url, signer, limits=replace(LIMITS, account_requests_per_minute=3))
        codes = [world.client.get("/v1/albums", headers=world.auth()).status_code for _ in range(4)]
        assert codes == [200, 200, 200, 429]
        r = world.client.get("/v1/albums", headers=world.auth())
        assert r.json()["code"] == "too_many_requests" and r.headers["Retry-After"] == "60"
        assert world.client.get("/v1/albums", headers=world.auth("user_bob")).status_code == 200

    def test_the_throttle_counts_per_account(self):
        t = AccountThrottle(2)
        assert [t.allow("a"), t.allow("a"), t.allow("a"), t.allow("b")] == [True, True, False, True]


class ut_ViewerAddress:
    """F1: behind the website every viewer arrives from the site's address; the miss limit must count viewers."""

    def _misses(self, world, headers, n):
        return [world.client.post("/v1/shared/album", json={"token": BAD_TOKEN}, headers=headers).status_code
                for _ in range(n)]

    def test_with_the_site_key_each_viewer_has_its_own_limit(self, world, monkeypatch):
        monkeypatch.setenv(SITE_KEY_ENV, "s3cret")
        n = LIMITS.share_misses_per_window
        site = {SITE_KEY_HEADER: "s3cret"}
        assert self._misses(world, {**site, VIEWER_HEADER: "203.0.113.1"}, n + 1)[-1] == 429
        assert self._misses(world, {**site, VIEWER_HEADER: "203.0.113.2"}, 1) == [404]

    def test_a_wrong_or_missing_key_is_the_callers_own_address(self, world, monkeypatch):
        monkeypatch.setenv(SITE_KEY_ENV, "s3cret")
        n = LIMITS.share_misses_per_window
        wrong = {SITE_KEY_HEADER: "guess", VIEWER_HEADER: "203.0.113.1"}
        assert self._misses(world, wrong, n + 1)[-1] == 429
        assert self._misses(world, {SITE_KEY_HEADER: "guess", VIEWER_HEADER: "203.0.113.9"}, 1) == [429]

    def test_without_a_key_on_the_service_the_header_is_ignored(self, world, monkeypatch):
        monkeypatch.delenv(SITE_KEY_ENV, raising=False)
        n = LIMITS.share_misses_per_window
        assert self._misses(world, {VIEWER_HEADER: "203.0.113.1"}, n + 1)[-1] == 429
        assert self._misses(world, {VIEWER_HEADER: "203.0.113.2"}, 1) == [429]


class ut_ShareRace:
    """F2: two first PUTs for one album at the same moment: the one that loses the insert answers the one link."""

    def test_the_loser_of_the_insert_changes_the_winners_link(self, world, monkeypatch):
        import sim_bench.public_api.shares as shares_mod
        real_new, made = shares_mod.new_token, []

        def other_request_wins() -> str:
            """This request found no link; the other one commits its link now, before this one inserts."""
            if not made:
                with world.w.db.session() as s:
                    link = ShareLink(job_id="a1", token=real_new(), created_at=world.w.repo._clock(), best=30,
                                     people=False, hidden=[])
                    s.add(link)
                    s.flush()
                    made.append(link.token)
            return real_new()

        monkeypatch.setattr(shares_mod, "new_token", other_request_wins)
        state = world.client.app.state.shares.put(world.w.accounts.get(ANN), "a1", ShareSettings(best=10))
        assert state.token == made[0] and state.best == 10
        with world.w.db.read_session() as s:
            assert s.scalar(select(func.count()).select_from(ShareLink).where(ShareLink.job_id == "a1")) == 1

    def test_over_http_the_race_is_never_a_500(self, world, monkeypatch):
        import sim_bench.public_api.shares as shares_mod
        real_new = shares_mod.new_token

        def other_request_wins() -> str:
            monkeypatch.setattr(shares_mod, "new_token", real_new)
            with world.w.db.session() as s:
                s.add(ShareLink(job_id="a1", token=real_new(), created_at=world.w.repo._clock(), best=30,
                                people=False, hidden=[]))
            return real_new()

        monkeypatch.setattr(shares_mod, "new_token", other_request_wins)
        r = world.client.put("/v1/albums/a1/share", json={"best": 20}, headers=world.auth())
        assert r.status_code == 200 and r.json()["best"] == 20
