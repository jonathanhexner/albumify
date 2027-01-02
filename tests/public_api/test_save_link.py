"""spec-122 W0 T0.3, T0.5 (R8, R10): "Save photo" and photo links the website can refresh in time.

    GET /v1/albums/{id}/photos/{photo_id}/save   a link that downloads the 2048 px copy (made without location at
                                                 staging) as a file; the display copy when the album has no view
                                                 copies; 404 not yours / no such photo / failed, 409 being made
    GET /v1/albums/{id}/people                   each person says when its face-crop link expires

Links are signed by a real boto3 S3 client with test credentials (``conftest.r2_signer``): signing is local.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, unquote, urlparse

import pytest

from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.names import download_name
from tests.public_api.album_world import ANN, BOB, EMAILS, make_world
from tests.public_api.conftest import public_app, r2_signer

NOW = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)
LIMITS = load_limits()


@pytest.fixture
def site(control_db_url, signer):
    world = make_world(control_db_url)
    client = public_app(signer, world.accounts, albums=world.repo, links=r2_signer(), limits=LIMITS,
                        clock=lambda: NOW)

    def get(path, who=ANN):
        return client.get(path, headers={"Authorization": f"Bearer {signer.token(sub=who, email=EMAILS[who])}"})
    return get


def query(url):
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


class ut_SaveLink:
    def test_downloads_the_view_copy_as_a_named_file(self, site):
        r = site("/v1/albums/a1/photos/p00/save")
        assert r.status_code == 200, r.text
        body = r.json()
        assert "/jobs/a1/view/p00.jpg?" in body["url"]
        assert unquote(query(body["url"])["response-content-disposition"]) == 'attachment; filename="p00.jpg"'
        assert body["filename"] == "p00.jpg"
        assert datetime.fromisoformat(body["expires_at"]) == NOW + timedelta(minutes=LIMITS.link_minutes)
        assert query(body["url"])["X-Amz-Expires"] == str(LIMITS.link_minutes * 60)

    def test_a_left_out_photo_can_be_saved_too(self, site):
        assert "/jobs/a1/view/p23.jpg?" in site("/v1/albums/a1/photos/p23/save").json()["url"]

    def test_the_display_copy_when_there_are_no_view_copies(self, site):
        assert "/jobs/noview/display/p00.jpg?" in site("/v1/albums/noview/photos/p00/save").json()["url"]

    def test_not_yours_missing_failed_or_being_made(self, site):
        for path, who, status, code in [("/v1/albums/b1/photos/p00/save", ANN, 404, "not_found"),
                                        ("/v1/albums/a1/photos/p00/save", BOB, 404, "not_found"),
                                        ("/v1/albums/a1/photos/nope/save", ANN, 404, "not_found"),
                                        ("/v1/albums/own/photos/p00/save", ANN, 404, "not_found"),
                                        ("/v1/albums/fail1/photos/p00/save", ANN, 404, "not_found"),
                                        ("/v1/albums/run1/photos/p00/save", ANN, 409, "not_ready")]:
            r = site(path, who)
            assert (r.status_code, r.json()["code"]) == (status, code), path

    def test_the_owner_of_b1_can(self, site):
        assert site("/v1/albums/b1/photos/p00/save", BOB).status_code == 200


class ut_DownloadName:
    @pytest.mark.parametrize("photo_id,key,name", [
        ("IMG_0412", "view/IMG_0412.jpg", "IMG_0412.jpg"),
        ('a"b;c\\d', "view/x.JPG", "a_b_c_d.jpg"),
        ("Strand (א) 1", "display/y.jpeg", "Strand_1.jpeg"),
        ("..", "view/z", "photo.jpg"),
        ("../../etc/passwd", "view/p.png", "etc_passwd.png"),
    ])
    def test_plain_ascii_no_quotes_no_path(self, photo_id, key, name):
        assert download_name(photo_id, key) == name

    def test_a_long_id_is_cut(self):
        assert len(download_name("x" * 500, "view/a.jpg")) == 100 + len(".jpg")

    def test_the_store_refuses_a_name_that_would_break_the_header(self):
        with pytest.raises(ValueError):
            r2_signer().presigned_get("a1/view/p.jpg", 60, download_as='x".jpg')


class ut_PeopleLinkExpiry:
    def test_each_person_says_when_its_face_link_expires(self, site):
        people = site("/v1/albums/a1/people").json()
        assert people and all(datetime.fromisoformat(p["links_expire_at"]) ==
                              NOW + timedelta(minutes=LIMITS.link_minutes) for p in people)
