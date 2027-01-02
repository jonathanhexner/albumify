"""spec-122 W0 T0.2 (R4): an upload carries on after the phone slept or the page reloaded.

    POST /v1/uploads/{id}/resign {"missing": [i, ...]}  new signed links for those files, by index
    POST /v1/uploads/{id}/complete {"name": ...}        optional: the trip name changed while the photos were sent

Production limits (configs/public.yaml). The store is the local folder store with signed URLs faked (as in
``test_uploads.py``); the real R2 signature is ``tests/storage/test_object_store.py``.
"""
from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from sqlalchemy import update

from sim_bench.control.models import Account, Job, Upload
from sim_bench.public_api.accounts import AccountDeleted, ConsentRequired
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.upload_links import UploadLinks
from sim_bench.public_api.uploads import FileIn, UploadIncomplete, UploadRefused
from tests.public_api.conftest import public_app
from tests.public_api.test_uploads import MB, NOW, World, photos

LIMITS = load_limits()
BOB = ("user_2", "bob@example.com")


@pytest.fixture
def world(control_db_url, tmp_path):
    w = World(control_db_url, tmp_path)
    w.links = UploadLinks(w.db, w.store, LIMITS, clock=lambda: w.clock)
    return w


def job_name(world, job_id):
    with world.db.read_session() as s:
        return s.get(Job, job_id).name


class ut_Resign:
    def test_new_links_for_the_missing_files_only_with_the_first_size_and_type(self, world):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(3) + [photos(1, size=2 * MB, ext=".heic")[0]])
        world.clock = NOW + timedelta(hours=4)                   # past the first links' 180 minutes
        out = world.links.resign(acc, ticket.upload_id, [1, 3, 1])
        assert [f.index for f in out.files] == [1, 3]            # each once, in the order asked
        assert [f.name for f in out.files] == ["IMG_0001.jpg", "IMG_0000.heic"]
        assert [f.content_type for f in out.files] == ["image/jpeg", "image/heic"]
        again = world.store.signed[-2:]
        assert again == [(f"{ticket.upload_id}/0001.jpg", 4 * MB, "image/jpeg", 180 * 60),
                         (f"{ticket.upload_id}/0003.heic", 2 * MB, "image/heic", 180 * 60)]
        assert out.expires_at == world.clock + timedelta(minutes=180)

    def test_the_files_sent_with_new_links_complete_the_upload(self, world):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(3))
        world.store.put(f"{ticket.upload_id}/0000.jpg", b"x" * 4 * MB)
        with pytest.raises(UploadIncomplete) as e:
            world.uploads.complete(acc, ticket.upload_id)
        assert e.value.indices == [1, 2]                         # what the website asks to re-sign
        for f in world.links.resign(acc, ticket.upload_id, e.value.indices).files:
            world.store.put(f"{ticket.upload_id}/{f.index:04d}.jpg", b"x" * 4 * MB)
        assert world.uploads.complete(acc, ticket.upload_id) == ticket.upload_id

    def test_another_users_upload_is_not_found(self, world):
        ticket = world.uploads.create(world.account(), photos(2))
        n = len(world.store.signed)
        with pytest.raises(KeyError):
            world.links.resign(world.account(*BOB), ticket.upload_id, [0])
        with pytest.raises(KeyError):
            world.links.resign(world.account(), "up-nonexistent", [0])
        assert len(world.store.signed) == n                     # nothing signed for anyone

    def test_a_completed_upload_gets_no_new_links(self, world):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(2))
        world.send(ticket)
        world.uploads.complete(acc, ticket.upload_id)
        with pytest.raises(UploadRefused) as e:
            world.links.resign(acc, ticket.upload_id, [0])
        assert (e.value.status, e.value.code) == (409, "upload_done")

    def test_an_upload_older_than_retention_or_swept_is_gone(self, world):
        acc = world.account()
        old, swept = world.uploads.create(acc, photos(1)), world.uploads.create(acc, photos(1))
        with world.db.session() as s:
            s.execute(update(Upload).where(Upload.id == swept.upload_id).values(originals_deleted_at=NOW))
        with pytest.raises(UploadRefused) as e:
            world.links.resign(acc, swept.upload_id, [0])
        assert (e.value.status, e.value.code) == (410, "upload_gone")
        world.clock = NOW + timedelta(days=LIMITS.retention_days)          # exactly 7 days: still allowed
        assert len(world.links.resign(acc, old.upload_id, [0]).files) == 1
        world.clock = NOW + timedelta(days=LIMITS.retention_days, seconds=1)
        with pytest.raises(UploadRefused) as e:
            world.links.resign(acc, old.upload_id, [0])
        assert (e.value.status, e.value.code) == (410, "upload_gone")

    @pytest.mark.parametrize("indices", [[], [2], [-1], [0, 5]])
    def test_an_index_outside_the_upload_is_refused(self, world, indices):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(2))
        with pytest.raises(UploadRefused) as e:
            world.links.resign(acc, ticket.upload_id, indices)
        assert (e.value.status, e.value.code) == (422, "bad_request")

    def test_a_deleted_account_or_withdrawn_consent_gets_no_links(self, world):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(1))
        with pytest.raises(ConsentRequired):
            world.links.resign(world.accounts.withdraw_consent(acc.id), ticket.upload_id, [0])
        acc = world.accounts.record_consent(acc.id)
        with world.db.session() as s:
            s.get(Account, acc.id).deleted_at = NOW
        with pytest.raises(AccountDeleted):
            world.links.resign(world.accounts.get(acc.id), ticket.upload_id, [0])

    def test_logs_name_the_upload_never_a_file(self, world, caplog):
        acc = world.account()
        ticket = world.uploads.create(acc, [FileIn("Secret beach.jpg", MB)])
        with caplog.at_level(logging.DEBUG):
            world.links.resign(acc, ticket.upload_id, [0])
        assert ticket.upload_id in caplog.text and "Secret beach" not in caplog.text


class ut_CompleteName:
    def test_a_name_given_at_complete_replaces_the_first(self, world):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(2), name="Rome")
        world.send(ticket)
        job = world.uploads.complete(acc, ticket.upload_id, name="  Rome   and Naples ")
        assert job_name(world, job) == "Rome and Naples"

    def test_no_name_keeps_the_first_and_an_empty_one_names_it_by_dates(self, world):
        acc = world.account()
        kept, cleared = world.uploads.create(acc, photos(1), name="Rome"), world.uploads.create(acc, photos(1),
                                                                                            name="Oslo")
        world.send(kept)
        world.send(cleared)
        assert job_name(world, world.uploads.complete(acc, kept.upload_id)) == "Rome"
        assert job_name(world, world.uploads.complete(acc, cleared.upload_id, name="  ")) is None

    def test_a_name_too_long_is_refused_before_anything_changes(self, world):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(1), name="Rome")
        world.send(ticket)
        with pytest.raises(UploadRefused) as e:
            world.uploads.complete(acc, ticket.upload_id, name="x" * (LIMITS.max_album_name + 1))
        assert (e.value.status, e.value.code) == (422, "bad_name")
        with world.db.read_session() as s:
            assert s.get(Job, ticket.upload_id) is None and s.get(Upload, ticket.upload_id).name == "Rome"

    def test_a_name_after_success_changes_nothing(self, world):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(1), name="Rome")
        world.send(ticket)
        world.uploads.complete(acc, ticket.upload_id)
        assert world.uploads.complete(acc, ticket.upload_id, name="Oslo") == ticket.upload_id
        assert job_name(world, ticket.upload_id) == "Rome"

    def test_consent_withdrawn_before_complete_queues_nothing(self, world):
        acc = world.account()
        ticket = world.uploads.create(acc, photos(1))
        world.send(ticket)
        with pytest.raises(ConsentRequired):
            world.uploads.complete(world.accounts.withdraw_consent(acc.id), ticket.upload_id)
        with world.db.read_session() as s:
            assert s.get(Job, ticket.upload_id) is None


class ut_ResumeRoutes:
    @pytest.fixture
    def client(self, world, signer):
        return public_app(signer, world.accounts, uploads=world.uploads, limits=LIMITS, clock=lambda: world.clock)

    @staticmethod
    def auth(signer, who=("user_1", "ann@example.com")):
        return {"Authorization": f"Bearer {signer.token(*who)}"}

    def start(self, client, signer, n=3):
        files = [{"name": f"IMG_{i}.jpg", "size": MB, "content_type": "image/jpeg"} for i in range(n)]
        r = client.post("/v1/uploads", json={"files": files, "name": "Rome"}, headers=self.auth(signer))
        assert r.status_code == 201, r.text
        return r.json()["upload_id"]

    def test_resign_then_complete_with_a_new_name_over_http(self, world, client, signer):
        world.account()
        upload_id = self.start(client, signer)
        world.store.put(f"{upload_id}/0000.jpg", b"x" * MB)
        r = client.post(f"/v1/uploads/{upload_id}/complete", headers=self.auth(signer))
        assert r.status_code == 409 and r.json()["code"] == "upload_incomplete"
        assert r.json()["detail"]["missing_indices"] == [1, 2]
        r = client.post(f"/v1/uploads/{upload_id}/resign", json={"missing": [1, 2]}, headers=self.auth(signer))
        assert r.status_code == 200, r.text
        body = r.json()
        assert [(f["index"], f["name"], f["content_type"]) for f in body["files"]] == [
            (1, "IMG_1.jpg", "image/jpeg"), (2, "IMG_2.jpg", "image/jpeg")]
        assert body["files"][0]["url"].startswith("https://r2.test/uploads/") and body["expires_at"]
        for f in body["files"]:
            world.store.put(f"{upload_id}/{f['index']:04d}.jpg", b"x" * MB)
        r = client.post(f"/v1/uploads/{upload_id}/complete", json={"name": "Naples"}, headers=self.auth(signer))
        assert r.status_code == 200 and r.json() == {"job_id": upload_id, "status": "queued"}
        assert job_name(world, upload_id) == "Naples"
        r = client.post(f"/v1/uploads/{upload_id}/resign", json={"missing": [0]}, headers=self.auth(signer))
        assert r.status_code == 409 and r.json()["code"] == "upload_done"

    def test_refusals_over_http(self, world, client, signer):
        world.account()
        world.account(*BOB)
        upload_id = self.start(client, signer)
        r = client.post(f"/v1/uploads/{upload_id}/resign", json={"missing": [0]})
        assert r.status_code == 401 and r.json()["code"] == "sign_in_again"
        r = client.post(f"/v1/uploads/{upload_id}/resign", json={"missing": [0]}, headers=self.auth(signer, BOB))
        assert r.status_code == 404 and r.json()["code"] == "not_found"
        for body in ({"missing": []}, {"missing": [9]}, {"missing": [0], "extra": 1}, {}):
            r = client.post(f"/v1/uploads/{upload_id}/resign", json=body, headers=self.auth(signer))
            assert r.status_code == 422 and r.json()["code"] == "bad_request", body
        r = client.post(f"/v1/uploads/{upload_id}/complete", json={"nmae": "x"}, headers=self.auth(signer))
        assert r.status_code == 422 and r.json()["code"] == "bad_request"
        r = client.post(f"/v1/uploads/{upload_id}/complete", json={"name": "x" * 81}, headers=self.auth(signer))
        assert r.status_code == 422 and r.json()["code"] == "bad_name"
