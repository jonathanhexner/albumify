"""spec-128 R7: every route of the public API, asked by one user with another user's ids, answers 404 (never the
other user's data, never a 500); the owner asking the same is not a 404, so the ids are real. A route added without a
row here fails ``test_every_route_has_a_row``.

The world: ann and bob (``album_world``), bob's finished album ``b1`` with photos and a person, bob's upload
``up-bob``, a second person ``person_2`` in ``b1`` (so bob can merge). Each case runs on a fresh world, so a write by the owner never leaks into the next case.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

import pytest
from fastapi.routing import APIRoute

from sim_bench.control.models import Person, Upload
from sim_bench.public_api.deleter import AlbumDeleter
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.uploads import UploadService
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.album_world import A1_PEOPLE, A1_PHOTOS, ANN, BOB, EMAILS, make_world
from tests.public_api.conftest import public_app, r2_signer
from tests.public_api.test_uploads import SigningStore

LIMITS = load_limits()


@dataclass(frozen=True)
class Case:
    path: str                            # with bob's ids filled in
    body: Optional[dict] = None
    owner_ok: Tuple[int, ...] = (200,)   # what bob himself gets (anything but 404 / 5xx proves the ids are real)


# (method, route template) -> the case; every route with an id of someone else's thing is here
BY_ID: Dict[Tuple[str, str], Case] = {
    ("GET", "/v1/albums/{job_id}"): Case("/v1/albums/b1"),
    ("GET", "/v1/albums/{job_id}/photos"): Case("/v1/albums/b1/photos?best=all"),
    ("GET", "/v1/albums/{job_id}/photos/{photo_id}/save"): Case("/v1/albums/b1/photos/p00/save"),
    ("GET", "/v1/albums/{job_id}/people"): Case("/v1/albums/b1/people"),
    ("GET", "/v1/albums/{job_id}/developer"): Case("/v1/albums/b1/developer"),
    ("PATCH", "/v1/albums/{job_id}/people/{person_id}"): Case("/v1/albums/b1/people/person_1", {"name": "Eve"}),
    ("POST", "/v1/albums/{job_id}/people/merge"): Case("/v1/albums/b1/people/merge",
                                                       {"into": "person_1", "others": ["person_2"]}, (200, 409, 422)),
    ("POST", "/v1/albums/{job_id}/people/{person_id}/not-a-person"): Case(
        "/v1/albums/b1/people/person_1/not-a-person"),
    ("POST", "/v1/albums/{job_id}/rerun"): Case("/v1/albums/b1/rerun", {"style": "minimal"}, (201, 409, 410)),
    ("DELETE", "/v1/albums/{job_id}"): Case("/v1/albums/b1", owner_ok=(204,)),
    ("POST", "/v1/albums/{job_id}/restore"): Case("/v1/albums/b1/restore"),     # not deleted: as it is
    ("POST", "/v1/albums/{job_id}/purge"): Case("/v1/albums/b1/purge", owner_ok=(204,)),
    ("GET", "/v1/albums/{job_id}/share"): Case("/v1/albums/b1/share"),
    ("PUT", "/v1/albums/{job_id}/share"): Case("/v1/albums/b1/share", {"best": 10}),
    ("DELETE", "/v1/albums/{job_id}/share"): Case("/v1/albums/b1/share", owner_ok=(204,)),
    ("POST", "/v1/uploads/{upload_id}/resign"): Case("/v1/uploads/up-bob/resign", {"missing": [0]}),
    ("POST", "/v1/uploads/{upload_id}/complete"): Case("/v1/uploads/up-bob/complete", owner_ok=(409,)),
    ("POST", "/v1/reports"): Case("/v1/reports", {"job_id": "b1", "photo_id": "p00", "reason": "not mine"},
                                  (201,)),
}

# routes with no id of anyone else's: what keeps them to the caller is checked in their own tests
NO_FOREIGN_ID = {
    ("GET", "/health"): "no account",
    ("GET", "/v1/me"): "the caller's own account (test_accounts.py)",
    ("DELETE", "/v1/me"): "the caller's own account (test_delete.py)",
    ("POST", "/v1/me/restore"): "the caller's own account (test_delete.py)",
    ("POST", "/v1/me/consent"): "the caller's own account (test_consent.py)",
    ("DELETE", "/v1/me/consent"): "the caller's own account (test_consent.py)",
    ("GET", "/v1/albums"): "lists the caller's albums only: test_list_shows_only_my_albums below",
    ("POST", "/v1/uploads"): "makes a new upload for the caller (test_uploads.py)",
    ("POST", "/v1/shared/album"): "a share token, no account (test_share_links.py::ut_Isolation)",
    ("POST", "/v1/shared/save"): "a share token, no account (test_share_links.py::ut_Isolation)",
}


class World:
    def __init__(self, url, signer, tmp_path):
        self.w = make_world(url)
        for who in (ANN, BOB):
            self.w.accounts.record_consent(who)
        with self.w.db.session() as s:
            s.add(Person(job_id="b1", person_id="person_2", cluster_id=2, face_count=0, label="", position=1))
            s.add(Upload(id="up-bob", account_id=BOB, n_photos=1, total_bytes=1000, runner="modal_gpu",
                         estimated_dollars=0.01, created_at=datetime.now(timezone.utc),
                         files=[{"name": "IMG_1.jpg", "key": "0000.jpg", "size": 1000,
                                 "content_type": "image/jpeg"}]))
        store = LocalObjectStore(tmp_path / "r2")
        uploads = UploadService(self.w.db, SigningStore(tmp_path / "uploads"), LIMITS)
        deleter = AlbumDeleter(self.w.db, limits=LIMITS, jobs_store=store, uploads_store=LocalObjectStore(tmp_path / "up"))
        self.client = public_app(signer, self.w.accounts, albums=self.w.repo, links=r2_signer(), limits=LIMITS,
                                 uploads=uploads, deleter=deleter)
        self.signer = signer

    def call(self, method: str, case: Case, who: str):
        auth = {"Authorization": f"Bearer {self.signer.token(sub=who, email=EMAILS[who])}"}
        return self.client.request(method, case.path, headers=auth, json=case.body)


@pytest.fixture
def world(control_db_url, signer, tmp_path):
    return World(control_db_url, signer, tmp_path)


class ut_EveryRoute:
    def test_every_route_has_a_row(self, world):
        routes = {(m, r.path) for r in world.client.app.routes if isinstance(r, APIRoute) for m in r.methods}
        missing = routes - set(BY_ID) - set(NO_FOREIGN_ID)
        assert not missing, f"routes with no authz row (spec-128 R7): {sorted(missing)}"
        assert not (set(BY_ID) | set(NO_FOREIGN_ID)) - routes, "rows for routes that no longer exist"

    @pytest.mark.parametrize("route", sorted(BY_ID), ids=lambda r: f"{r[0]} {r[1]}")
    def test_another_users_ids_are_not_found(self, world, route):
        method, case = route[0], BY_ID[route]
        r = world.call(method, case, ANN)
        assert (r.status_code, r.json()["code"]) == (404, "not_found"), r.text
        assert "b1" not in r.text.replace(case.path, "") and "Trip b1" not in r.text

    @pytest.mark.parametrize("route", sorted(BY_ID), ids=lambda r: f"{r[0]} {r[1]}")
    def test_the_owner_reaches_the_same_ids(self, world, route):
        method, case = route[0], BY_ID[route]
        r = world.call(method, case, BOB)
        assert r.status_code in case.owner_ok, r.text

    def test_list_shows_only_my_albums(self, world):
        r = world.call("GET", Case("/v1/albums"), ANN)
        assert r.status_code == 200 and "b1" not in {a["job_id"] for a in r.json()}
        assert world.w.repo.list(BOB)[0].job_id == "b1"


def test_world_has_what_the_cases_name():
    """The ids the cases use are bob's in ``album_world``: photo p00 and person_1."""
    assert A1_PHOTOS[0][0] == "p00" and A1_PEOPLE[0][0] == "person_1"
