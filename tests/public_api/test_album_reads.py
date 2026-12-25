"""spec-120 R10, R11 (W6a): album reads through the public API, with production limits from configs/public.yaml.

Best N from spec-118's ranking (up to 2 per moment), one reason rule, 409 while an album is being made, an empty
answer for a failed album, people thumbnails and small groups, developer data, signed links that expire, this
month's usage on /v1/me, and 404 for everyone else. Links are signed by a real boto3 S3 client with test
credentials: signing is local, nothing is sent anywhere.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from sim_bench.album.tiers import AlbumTiers, TierInputs, TierPick
from sim_bench.control.models import Upload
from sim_bench.public_api.album_repo import ALL
from sim_bench.control.jobs import NO_READABLE_PHOTO, TRANSITIONS
from sim_bench.public_api.album_repo import DONE, STATES
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.wording import load_wording
from tests.public_api.album_world import A1_PHOTOS, ANN, BOB, EMAILS, big_photos, make_world
from tests.public_api.conftest import public_app, r2_signer

NOW = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)
LIMITS = load_limits()
WORDING = load_wording()                       # production words: configs/wording/en.yaml


class Site:
    def __init__(self, url, signer):
        self.world = make_world(url)
        self.signer = signer
        self.client = public_app(signer, self.world.accounts, albums=self.world.repo, links=r2_signer(),
                                 limits=LIMITS, clock=lambda: NOW)

    def get(self, path, who=ANN):
        token = self.signer.token(sub=who, email=EMAILS[who])
        return self.client.get(path, headers={"Authorization": f"Bearer {token}"})


@pytest.fixture
def site(control_db_url, signer):
    return Site(control_db_url, signer)


def photos(site, job="a1", best="30", who=ANN):
    r = site.get(f"/v1/albums/{job}/photos?best={best}", who)
    assert r.status_code == 200, r.text
    return r.json()


class ut_BestSizes:
    @pytest.mark.parametrize("n", LIMITS.best_sizes)
    def test_each_best_size_follows_the_ranking(self, site, n):
        body = photos(site, "a2", n)
        got = [p["photo_id"] for p in body["photos"]]
        picks = [TierPick(pid, comp, scene, taken) for pid, st, scene, comp, taken, _ in big_photos() if st == "pick"]
        assert got == [p.photo_id for p in AlbumTiers(max_per_scene=2).calc(TierInputs(picks, top=n)).best]
        assert len(got) == n and not body["short"] and body["best"] == n
        assert [p["rank"] for p in body["photos"]] == list(range(1, n + 1)) and all(p["picked"] for p in body["photos"])
        per_moment = Counter(p["scene"] for p in body["photos"])
        assert max(per_moment.values()) <= (2 if n <= 40 else 3)          # 20 moments x 2 = 40, then filled
        assert body["n_scenes"] == len(per_moment) and body["n_scenes_total"] == 20
        assert (body["n_photos"], body["n_picks"]) == (70, 60)

    def test_default_is_the_configured_best_default(self, site):
        r = site.get("/v1/albums/a2/photos")
        assert LIMITS.best_default == 30
        assert r.status_code == 200 and r.json()["best"] == 30 and len(r.json()["photos"]) == 30

    def test_fewer_picks_than_n_sets_short(self, site):
        body = photos(site, "a1", 10)
        assert body["short"] and len(body["photos"]) == 6 and body["n_picks"] == 6

    def test_all_is_picks_in_rank_order_then_the_rest_by_score(self, site):
        body = photos(site, "a1", ALL)
        ids = [p["photo_id"] for p in body["photos"]]
        assert ids == ["p00", "p20", "p21", "p22", "p10", "p90", "p01", "p02", "p03", "p23", "p95", "p99"]
        assert [p["rank"] for p in body["photos"]] == [1, 2, 3, 4, 5, 6] + [None] * 6
        assert body["best"] == "all" and body["n_photos"] == 12 and body["n_scenes_total"] == 3

    @pytest.mark.parametrize("best", ["7", "0", "top", "-5", "30.5"])
    def test_another_size_is_422(self, site, best):
        assert site.get(f"/v1/albums/a1/photos?best={best}").status_code == 422


class ut_Reasons:
    def test_every_photo_has_a_reason(self, site):
        reasons = {p["photo_id"]: p["reason"] for p in photos(site, "a1", ALL)["photos"]}
        assert reasons == {
            "p00": "Best of 4 nearly the same",
            "p01": "A better one was kept", "p02": "A better one was kept", "p03": "A better one was kept",
            "p10": "Only photo of this moment",
            "p20": "Best of this moment", "p21": "2nd best of this moment", "p22": "One of the best of this moment",
            "p23": "Not in the top picks for this moment",
            "p90": "Only photo of this moment",                      # in no moment
            "p95": "Set aside: looks like a screenshot, document or download",
            "p99": "Left out before choosing",
        }

    def test_reasons_come_from_the_one_rule_and_never_claim_what_nothing_measures(self, site):
        seen = {p["reason"] for job in ("a1", "a2") for p in photos(site, job, ALL)["photos"]}
        fixed = set(WORDING.fixed_reasons()) | {WORDING.pick(k, 0, 0) for k in range(1, 100)}
        assert seen <= fixed
        for word in ("face", "light", "smil", "express", "eyes", "sharp", "blur"):
            assert not any(word in r.lower() for r in seen | fixed), word

    def test_scene_and_capture_time(self, site):
        by_id = {p["photo_id"]: p for p in photos(site, "a1", ALL)["photos"]}
        assert (by_id["p20"]["scene"], by_id["p20"]["taken_at"]) == (2, "2026-08-10T10:00:00")
        assert by_id["p90"]["scene"] is None and by_id["p95"]["scene"] is None


class ut_Progress:
    def test_a_running_album_shows_its_steps_and_reads_answer_409(self, site):
        r = site.get("/v1/albums/run1")
        assert r.status_code == 200
        prog = r.json()["progress"]
        assert prog["state"] == "running" and (prog["done"], prog["total"], prog["fraction"]) == (2, 4, 0.5)
        assert [s["step"] for s in prog["steps"]] == ["discover_images", "score_iqa", "cluster_faces", "select_best"]
        assert [s["status"] for s in prog["steps"]] == ["completed", "completed", "running", "pending"]
        for route in ("photos", "people", "developer"):
            r = site.get(f"/v1/albums/run1/{route}")
            assert r.status_code == 409 and r.json()["detail"]["status"] == "running", route

    def test_a_finished_album_is_done(self, site):
        a = site.get("/v1/albums/a1").json()
        assert (a["state"], a["status"], a["n_picks"], a["n_photos"], a["name"]) == ("done", "succeeded", 6, 12,
                                                                                         "Trip a1")
        assert a["progress"]["fraction"] == 1.0 and a["error"] is None

    def test_every_job_status_has_a_state(self):
        assert set(STATES) == set(TRANSITIONS)                      # a new job status needs its website state
        assert STATES["succeeded"] == DONE

    def test_a_failed_album_has_its_error_and_empty_reads(self, site):
        a = site.get("/v1/albums/fail1").json()
        assert a["state"] == "failed" and a["error"] == "We could not prepare your photos. Please upload them again."
        assert a["progress"]["steps"] == [{"step": "discover_images", "status": "failed"}]
        body = photos(site, "fail1", 30)
        assert body["photos"] == [] and body["n_photos"] == 0
        assert site.get("/v1/albums/fail1/people").json() == []
        assert site.get("/v1/albums/fail1/developer").json() == {"photos": [], "steps": []}

    def test_the_stored_error_text_never_reaches_the_site(self, site):
        """RULE-1: the stored error can hold storage URLs and machine paths; the answer has fixed words only."""
        raw = "ConnectionError: https://acct.r2.cloudflarestorage.com/albumify/jobs/x?X-Amz-Signature=s /root/inputs"
        site.world.album("fail2", ANN, status="failed", error=raw, failed_step="score_iqa",
                         steps=[("discover_images", "completed"), ("score_iqa", "failed")], step_error=raw)
        site.world.album("fail3", ANN, status="failed", failed_step=NO_READABLE_PHOTO,
                         error="preparing the photos failed: none of the uploaded files is a readable photo")
        bodies = [site.get(p).text for p in ("/v1/albums", "/v1/albums/fail2", "/v1/albums/fail2/developer")]
        assert site.get("/v1/albums/fail2/developer").json() == {"photos": [], "steps": []}     # failed: empty
        for body in bodies:
            assert "cloudflarestorage" not in body and "/root/" not in body and "ConnectionError" not in body
        assert site.get("/v1/albums/fail2").json()["error"] == (
            "Something went wrong while making your album. Please try again.")
        assert site.get("/v1/albums/fail3").json()["error"] == "None of the uploaded files is a photo we can read."

    def test_the_list_has_no_progress(self, site):
        albums = site.get("/v1/albums").json()
        assert [a["job_id"] for a in albums] == ["a2", "fail1", "run1", "a1", "noview"]
        assert "title" not in albums[0] and albums[0]["name"] == "Trip a2"
        assert all(a["progress"] is None for a in albums)


class ut_People:
    def test_people_thumbnails_and_small_groups(self, site):
        r = site.get("/v1/albums/a1/people")
        assert r.status_code == 200
        people = {p["person_id"]: p for p in r.json()}
        assert [p["person_id"] for p in r.json()] == ["person_1", "person_2", "person_3"]       # most faces first
        p1, p2, p3 = people["person_1"], people["person_2"], people["person_3"]
        assert (p1["face_count"], p1["image_count"], p1["small"], p1["name"]) == (5, 4, False, None)
        assert "/jobs/a1/faces/3.jpg?" in p1["crop_url"]            # a core face, then the most confident one
        assert (p2["name"], p2["small"]) == ("Leo", True) and "/jobs/a1/faces/7.jpg?" in p2["crop_url"]
        assert p3["small"] and p3["crop_url"] is None                # no face of theirs has a crop

    def test_small_is_below_the_configured_size(self, site):
        assert LIMITS.small_group_faces == 3
        assert {p["face_count"]: p["small"] for p in site.get("/v1/albums/a1/people").json()} == {
            5: False, 2: True, 1: True}


class ut_Links:
    def test_photo_links_are_signed_and_expire(self, site):
        body = photos(site, "a1", ALL)
        assert datetime.fromisoformat(body["links_expire_at"]) == NOW + timedelta(minutes=LIMITS.link_minutes)
        for p in body["photos"]:
            for name, folder in (("display_url", "display"), ("view_url", "view")):
                url = urlparse(p[name])
                q = parse_qs(url.query)
                assert url.path.endswith(f"/jobs/a1/{folder}/{p['photo_id']}.jpg"), p[name]
                assert q["X-Amz-Expires"] == [str(LIMITS.link_minutes * 60)] and q["X-Amz-Signature"][0]
                assert q["X-Amz-Algorithm"] == ["AWS4-HMAC-SHA256"]

    def test_an_album_without_view_copies_has_no_view_url(self, site):
        body = photos(site, "noview", ALL)
        assert body["photos"] and all(p["view_url"] is None and p["display_url"] for p in body["photos"])


class ut_Developer:
    def test_developer_data(self, site):
        r = site.get("/v1/albums/a1/developer")
        assert r.status_code == 200
        d = r.json()
        by_id = {p["photo_id"]: p for p in d["photos"]}
        assert len(by_id) == len(A1_PHOTOS)
        p01 = by_id["p01"]
        assert p01["status"] == "near_dup" and p01["beaten_by"] == ["p00"] and p01["scores"]["composite"] == 0.8
        assert p01["decisions"] == [{"step": "score_iqa", "reason": "kept"}]
        assert by_id["p99"]["reason_detail"] == "IQA 0.05 < 0.20" and by_id["p99"]["in_album"] is False
        assert [(s["step"], s["status"], s["duration_ms"]) for s in d["steps"]] == [
            ("discover_images", "completed", 1000), ("score_iqa", "completed", 1000),
            ("select_best", "completed", 1000)]


    def test_a_step_error_is_told_in_fixed_words(self, site):
        site.world.album("dev2", ANN, photos=A1_PHOTOS[:2], step_error="OSError: /root/inputs/0123/a.jpg",
                         steps=[("discover_images", "completed"), ("caption_scenes", "failed")])
        steps = site.get("/v1/albums/dev2/developer").json()["steps"]
        assert [s["error"] for s in steps] == [None, "This step failed"]           # pins the words and "/root/" not in str(steps)


class ut_Usage:
    def test_me_shows_this_months_usage(self, site):
        with site.world.db.session() as s:
            for i, (n, done) in enumerate([(100, NOW - timedelta(days=3)), (857, NOW - timedelta(hours=1)),
                                           (500, datetime(2026, 11, 30, 23, 0, tzinfo=timezone.utc)), (40, None)]):
                s.add(Upload(id=f"up-{i}", account_id=ANN, files=[], n_photos=n, total_bytes=0, runner="modal_gpu",
                             created_at=NOW - timedelta(days=5), completed_at=done))
        r = site.get("/v1/me")
        assert r.status_code == 200
        assert r.json()["usage"] == {"albums_used": 2, "albums_limit": 3, "photos_used": 957, "photos_limit": 3000,
                                     "resets_on": date(2027, 1, 1).isoformat()}


class ut_OnlyYours:
    @pytest.mark.parametrize("route", ["", "/photos", "/photos?best=all", "/people", "/developer"])
    def test_every_new_route_404s_for_another_user(self, site, route):
        assert site.get(f"/v1/albums/a1{route}").status_code == 200
        assert site.get(f"/v1/albums/a1{route}", who=BOB).status_code == 404
        assert site.get(f"/v1/albums/own{route}").status_code == 404           # the owner's own run
        assert site.get(f"/v1/albums/missing{route}").status_code == 404

    @pytest.mark.parametrize("route", ["/v1/albums", "/v1/albums/a1", "/v1/albums/a1/photos", "/v1/albums/a1/people",
                                       "/v1/albums/a1/developer"])
    def test_no_sign_in_is_401(self, site, route):
        assert site.client.get(route).status_code == 401
