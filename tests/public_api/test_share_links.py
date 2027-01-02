"""spec-123: share links. An album's owner makes one link; anyone with it sees the album's Best N (minus hidden
photos) without an account; the link ends at once when turned off, expired, or its album or account is deleted.

    GET / PUT / DELETE /v1/albums/{id}/share       the owner's link (R1, R3)
    POST /v1/shared/album {token}                  what the link shows (R2, R5)
    POST /v1/shared/save  {token, n}               a link that downloads one of its photos (R8)

Production limits and wording (configs/public.yaml, configs/wording/en.yaml); the album world of
``album_world.py`` (album a1: picks p00 p10 p20 p21 p22 p90; Leo is in p22 (no face picture) and p23 (left out)).
Photo links are signed by a real boto3 client with test credentials (``conftest.r2_signer``): signing is local.
"""
from __future__ import annotations

import json
import logging
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import List
from urllib.parse import parse_qs, unquote, urlparse

import pytest
from sqlalchemy import func, select

from sim_bench.control.models import Job, ShareLink
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.share_routes import SHARE_HEADERS
from sim_bench.public_api.shares import TOKEN_BYTES, token_tag
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.album_world import ANN, BOB, EMAILS, make_world
from tests.public_api.conftest import public_app, r2_signer

NOW = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)
LIMITS = load_limits()
PICKS_A1 = {"p00", "p10", "p20", "p21", "p22", "p90"}
LEFT_OUT_A1 = {"p01", "p02", "p03", "p23", "p95", "p99"}
ALBUM_KEYS = {"name", "best", "n_shown", "expires_at", "links_expire_at", "photos", "people"}
PHOTO_KEYS = {"n", "reason", "scene", "taken_at", "display_url", "view_url"}


class Clock:
    def __init__(self, now: datetime = NOW):
        self.now = now

    def __call__(self) -> datetime:
        return self.now


class Site:
    """The public API on the album world, as Ann, Bob or a viewer with no account."""

    def __init__(self, control_db_url, signer, limits=LIMITS):
        self.clock = Clock()
        self.world = make_world(control_db_url)
        self.client = public_app(signer, self.world.accounts, albums=self.world.repo, links=r2_signer(),
                                 limits=limits, clock=self.clock)
        self.signer = signer

    def _auth(self, who):
        return {"Authorization": f"Bearer {self.signer.token(sub=who, email=EMAILS[who])}"}

    def owner(self, method, path, who=ANN, **kw):
        return self.client.request(method, path, headers=self._auth(who), **kw)

    def share(self, job="a1", who=ANN, **settings):
        return self.owner("PUT", f"/v1/albums/{job}/share", who, json={"best": 30, **settings})

    def token(self, job="a1", who=ANN, **settings) -> str:
        r = self.share(job, who, **settings)
        assert r.status_code == 200, r.text
        return r.json()["token"]

    def open(self, token):
        return self.client.post("/v1/shared/album", json={"token": token})

    def save(self, token, n):
        return self.client.post("/v1/shared/save", json={"token": token, "n": n})


@pytest.fixture
def site(control_db_url, signer):
    return Site(control_db_url, signer)


def photo_names(url: str) -> str:
    return urlparse(url).path.rsplit("/", 1)[-1].split(".")[0]


def shown(body) -> List[str]:
    return [photo_names(p["display_url"]) for p in body["photos"]]


def gone(r) -> bool:
    return (r.status_code, r.json()["code"]) == (404, "link_off")


class ut_OwnerRoutes:
    def test_no_link_until_one_is_made(self, site):
        r = site.owner("GET", "/v1/albums/a1/share")
        assert r.status_code == 200
        assert r.json() == {"active": False, "token": None, "best": LIMITS.best_default, "people": False, "hidden": [],
                            "created_at": None, "expires_at": None}

    def test_made_with_a_192_bit_token(self, site):
        assert TOKEN_BYTES * 8 >= 128
        body = site.share().json()
        assert body["active"] is True and len(body["token"]) == 32
        assert set(body["token"]) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")
        assert datetime.fromisoformat(body["created_at"]) == NOW and body["expires_at"] is None
        assert site.token("a2") != body["token"]
        assert site.owner("GET", "/v1/albums/a1/share").json()["token"] == body["token"]

    def test_changing_keeps_the_token(self, site):
        first = site.token()
        body = site.share(best=10, people=True, hidden=["p00", "nope", "p00", "p10"], expires_in_days=7).json()
        assert body["token"] == first
        assert (body["best"], body["people"], body["hidden"]) == (10, True, ["p00", "p10"])
        assert datetime.fromisoformat(body["expires_at"]) == NOW + timedelta(days=7)
        assert site.share(best=20, expires_in_days=None).json()["expires_at"] is None   # back to "until turned off"

    def test_leaving_out_the_expiry_keeps_the_end(self, site):
        site.share(expires_in_days=30)
        site.clock.now = NOW + timedelta(days=3)
        r = site.owner("PUT", "/v1/albums/a1/share", json={"best": 10, "people": True})
        assert datetime.fromisoformat(r.json()["expires_at"]) == NOW + timedelta(days=30)
        assert r.json()["best"] == 10

    @pytest.mark.parametrize("settings", [{"best": 7}, {"best": True}, {"expires_in_days": 5},
                                          {"expires_in_days": 0}, {"colour": "red"}])
    def test_only_offered_settings(self, site, settings):
        r = site.share(**settings)
        assert (r.status_code, r.json()["code"]) == (422, "bad_request")

    def test_only_a_finished_album(self, site):
        for job, code in [("run1", "not_ready"), ("fail1", "album_failed")]:
            r = site.share(job)
            assert (r.status_code, r.json()["code"]) == (409, code), job

    def test_turned_off_and_on_again_is_a_new_link(self, site):
        old = site.token()
        assert site.owner("DELETE", "/v1/albums/a1/share").status_code == 204
        assert site.owner("DELETE", "/v1/albums/a1/share").status_code == 204          # none left: still 204
        assert site.owner("GET", "/v1/albums/a1/share").json()["active"] is False
        assert gone(site.open(old))
        new = site.token()
        assert new != old and site.open(new).status_code == 200 and gone(site.open(old))

    def test_a_deleted_account_makes_no_link(self, site):
        assert site.owner("DELETE", "/v1/me").status_code == 200
        r = site.share("a2")
        assert (r.status_code, r.json()["code"]) == (409, "account_deleted")


class ut_Isolation:
    def test_another_account_cannot_read_change_or_turn_off(self, site):
        token = site.token()
        for method, kw in [("GET", {}), ("PUT", {"json": {"best": 5}}), ("DELETE", {})]:
            r = site.owner(method, "/v1/albums/a1/share", BOB, **kw)
            assert (r.status_code, r.json()["code"]) == (404, "not_found"), method
        assert site.owner("GET", "/v1/albums/a1/share").json()["best"] == 30
        assert site.open(token).status_code == 200

    def test_nobodys_album_and_missing_albums(self, site):
        for job in ("own", "nope"):
            assert site.share(job).status_code == 404

    def test_a_token_opens_only_its_own_album(self, site):
        ann, bob = site.token("a1"), site.token("b1", BOB)
        a, b = site.open(ann).json(), site.open(bob).json()
        assert a["name"] == "Trip a1" and b["name"] == "Trip b1"
        assert all("/jobs/a1/" in p["display_url"] for p in a["photos"])
        assert all("/jobs/b1/" in p["display_url"] for p in b["photos"])
        assert site.save(ann, 1).json()["url"].split("?")[0].count("/jobs/a1/") == 1


class ut_SharedView:
    def test_only_the_whitelisted_fields(self, site):
        body = site.open(site.token()).json()
        assert set(body) == ALBUM_KEYS
        assert all(set(p) == PHOTO_KEYS for p in body["photos"])
        assert body["people"] == [] and body["best"] == 30 and body["n_shown"] == len(body["photos"])
        without_links = json.dumps({**body, "photos": [{k: v for k, v in p.items() if not k.endswith("_url")}
                                                       for p in body["photos"]]})
        for secret in (ANN, EMAILS[ANN], '"a1"', "job_id", "photo_id", "owner", "p00", "Leo", "score", "decisions",
                       "n_photos", "left"):
            assert secret not in without_links, secret

    def test_only_picks_never_left_out(self, site):
        body = site.open(site.token(best=50)).json()
        assert set(shown(body)) == PICKS_A1
        assert not set(shown(body)) & LEFT_OUT_A1
        assert [p["n"] for p in body["photos"]] == list(range(1, 7))

    def test_the_same_best_n_and_reasons_as_the_owner_sees(self, site):
        owner = site.owner("GET", "/v1/albums/a2/photos?best=20").json()["photos"]
        body = site.open(site.token("a2", best=20)).json()
        assert [(p["reason"], p["scene"], p["taken_at"]) for p in body["photos"]] == \
               [(p["reason"], p["scene"], p["taken_at"]) for p in owner]
        assert shown(body) == [p["photo_id"] for p in owner]

    def test_hidden_photos_are_left_out_and_not_replaced(self, site):
        body = site.open(site.token("a2", best=10, hidden=["s00_0", "s03_1"])).json()
        owner = [p["photo_id"] for p in site.owner("GET", "/v1/albums/a2/photos?best=10").json()["photos"]]
        assert shown(body) == [p for p in owner if p not in {"s00_0", "s03_1"}]
        assert body["n_shown"] == len(owner) - 2 and [p["n"] for p in body["photos"]] == list(range(1, 9))

    def test_links_are_short_lived(self, site):
        body = site.open(site.token()).json()
        assert datetime.fromisoformat(body["links_expire_at"]) == NOW + timedelta(minutes=LIMITS.share_link_minutes)
        expires = parse_qs(urlparse(body["photos"][0]["view_url"]).query)["X-Amz-Expires"][0]
        assert expires == str(LIMITS.share_link_minutes * 60)


class ut_SharedPeople:
    def test_off_by_default(self, site):
        assert site.open(site.token(best=10)).json()["people"] == []

    def test_on_shows_only_named_people_in_shown_photos(self, site):
        body = site.open(site.token(best=10, people=True)).json()
        # Leo is in p22 (shown, no face picture) and p23 (left out): listed, without a picture from the left-out
        assert body["people"] == [{"name": "Leo", "n_photos": 1, "crop_url": None}]

    def test_a_named_person_gets_a_picture_from_a_shown_photo(self, site):
        assert site.owner("PATCH", "/v1/albums/a1/people/person_1", json={"name": "Maya"}).status_code == 200
        token = site.token(best=10, people=True)
        maya = next(p for p in site.open(token).json()["people"] if p["name"] == "Maya")
        assert maya["n_photos"] == 4 and "/jobs/a1/faces/3.jpg?" in maya["crop_url"]      # the surer core face, p20
        site.share(best=10, people=True, hidden=["p20"])
        maya = next(p for p in site.open(token).json()["people"] if p["name"] == "Maya")
        assert maya["n_photos"] == 3 and "/jobs/a1/faces/2.jpg?" in maya["crop_url"]      # p20 hidden: p10's

    def test_not_a_person_never(self, site):
        site.owner("PATCH", "/v1/albums/a1/people/person_1", json={"name": "Statue"})
        site.owner("POST", "/v1/albums/a1/people/person_1/not-a-person")
        names = [p["name"] for p in site.open(site.token(best=10, people=True)).json()["people"]]
        assert "Statue" not in names


class ut_LinkEnds:
    def test_unknown_malformed_and_ended_links_look_the_same(self, site):
        token = site.token()
        answers = [site.open(t) for t in ("x" * 32, "short", token[:-1] + "!", "A" * 64)]
        assert all(gone(r) for r in answers)
        assert len({r.text for r in answers}) == 1

    def test_expired(self, site):
        token = site.token(expires_in_days=7)
        site.clock.now = NOW + timedelta(days=7) - timedelta(seconds=1)
        assert site.open(token).status_code == 200
        site.clock.now = NOW + timedelta(days=7)
        assert gone(site.open(token)) and gone(site.save(token, 1))

    def test_deleting_the_album_ends_it_and_restoring_does_not_bring_it_back(self, site):
        token = site.token()
        assert site.owner("DELETE", "/v1/albums/a1").status_code == 204
        assert gone(site.open(token))
        assert site.owner("POST", "/v1/albums/a1/restore").status_code == 200
        assert gone(site.open(token))
        assert site.owner("GET", "/v1/albums/a1/share").json()["active"] is False

    def test_deleting_the_account_ends_every_link(self, site):
        tokens = [site.token("a1"), site.token("a2")]
        bob = site.token("b1", BOB)
        assert site.owner("DELETE", "/v1/me").status_code == 200
        assert all(gone(site.open(t)) for t in tokens)
        assert site.owner("POST", "/v1/me/restore").status_code == 200
        assert all(gone(site.open(t)) for t in tokens)
        assert site.open(bob).status_code == 200

    def test_a_purge_removes_the_row(self, site, tmp_path):
        from sim_bench.public_api.deleter import AlbumDeleter
        site.token("a1")
        deleter = AlbumDeleter(site.world.db, limits=LIMITS, clock=site.clock,
                               jobs_store=LocalObjectStore(tmp_path / "jobs"),
                               uploads_store=LocalObjectStore(tmp_path / "uploads"))
        assert deleter.purge_album(ANN, "a1") == "a1"
        with site.world.db.read_session() as s:
            assert s.scalar(select(func.count()).select_from(ShareLink)) == 0
            assert s.get(Job, "a1") is None

    def test_a_row_goes_with_its_job(self, site):
        site.token("a2")
        with site.world.db.session() as s:
            s.delete(s.get(Job, "a2"))
        with site.world.db.read_session() as s:
            assert s.scalar(select(func.count()).select_from(ShareLink)) == 0


class ut_RateLimit:
    def test_one_link_read_too_often(self, control_db_url, signer):
        site = Site(control_db_url, signer, replace(LIMITS, share_reads_per_window=3))
        token = site.token()
        assert [site.open(token).status_code for _ in range(3)] == [200] * 3
        r = site.save(token, 1)
        assert (r.status_code, r.json()["code"]) == (429, "too_many_requests")
        assert r.headers["Retry-After"] == str(int(LIMITS.share_window_s))

    def test_guessing_is_slowed_and_real_links_still_open(self, control_db_url, signer):
        site = Site(control_db_url, signer, replace(LIMITS, share_misses_per_window=2))
        token = site.token()
        assert [site.open("y" * 32).status_code for _ in range(3)] == [404, 404, 429]
        assert site.open("z" * 32).json()["code"] == "too_many_requests"
        assert site.open(token).status_code == 200


class ut_Headers:
    def test_no_index_no_cache_no_referrer_on_every_share_answer(self, site):
        token = site.token()
        answers = [site.open(token), site.open("q" * 32), site.save(token, 1), site.save(token, 999),
                   site.client.post("/v1/shared/album", json={}), site.owner("GET", "/v1/albums/a1/share"),
                   site.owner("DELETE", "/v1/albums/a1/share")]
        assert [r.status_code for r in answers] == [200, 404, 200, 404, 422, 200, 204]
        for r in answers:
            for key, value in SHARE_HEADERS.items():
                assert r.headers[key] == value, (r.request.url, key)

    def test_other_routes_keep_their_headers(self, site):
        assert "x-robots-tag" not in site.owner("GET", "/v1/albums").headers


class ut_SharedSave:
    def test_downloads_the_view_copy_named_by_its_date(self, site):
        token = site.token()
        first = site.open(token).json()["photos"][0]
        r = site.save(token, 1)
        assert r.status_code == 200
        body = r.json()
        name = "".join(ch for ch in first["taken_at"] if ch.isdigit())
        assert body["filename"] == f"{name[:8]}_{name[8:14]}.jpg"
        query = {k: v[0] for k, v in parse_qs(urlparse(body["url"]).query).items()}
        assert unquote(query["response-content-disposition"]) == f'attachment; filename="{body["filename"]}"'
        assert query["X-Amz-Expires"] == str(LIMITS.share_link_minutes * 60)
        assert "/jobs/a1/view/" in body["url"]

    def test_a_photo_without_a_date_is_named_by_its_place(self, site):
        token = site.token(best=50)
        photos = site.open(token).json()["photos"]
        n = next(p["n"] for p in photos if p["taken_at"] is None)
        assert site.save(token, n).json()["filename"] == f"photo_{n:02d}.jpg"

    def test_only_photos_of_the_link(self, site):
        token = site.token(best=5)
        n_shown = site.open(token).json()["n_shown"]
        assert site.save(token, n_shown + 1).json()["code"] == "not_found"
        assert site.save(token, 0).status_code == 422


class ut_ShareLogs:
    def test_no_token_and_no_photo_name_in_any_log(self, site, caplog):
        caplog.set_level(logging.INFO)
        token = site.token(best=10, people=True, hidden=["p00"])
        site.open(token)
        site.save(token, 1)
        site.open("w" * 32)
        site.owner("GET", "/v1/albums/a1/share")
        site.owner("DELETE", "/v1/albums/a1/share")
        text = "\n".join(r.getMessage() for r in caplog.records)
        assert token not in text and "w" * 32 not in text
        assert not [p for p in PICKS_A1 | LEFT_OUT_A1 if p in text]
        tag = token_tag(token)
        for kind in ("share open", "share save", "share put", "share get", "share delete"):
            assert f"{kind} " in text, kind
        assert f"share open {tag} start" in text and f"share open {tag} end" in text
        assert f"share open {token_tag('w' * 32)} error Refusal" in text
