"""spec-122 W0 (R11): "delete for good now" -- ``POST /v1/albums/{id}/purge`` and ``AlbumDeleter.purge_album``.

An album, deleted or not, is removed at once the way the daily purge removes it (rows, copies, face crops,
originals, API run rows, reports). What stays: its ``uploads`` row while it counts in this month's quota, bare (no
file names, no name), so delete-and-retry never gets round the quota; a later month's ``purge_expired`` removes it.
Refused while the album, or a re-run reading its originals, is being made (409 ``busy``), and while the account is
deleted (409). Albums are made the real way (``tests/public_api/test_delete.py``'s world).
"""
from __future__ import annotations

import pytest

from sim_bench.control.models import Upload
from sim_bench.public_api.deleter import ACCOUNT_DELETED, BUSY, AlbumDeleter, DeleteRefused
from sim_bench.public_api.limits import QuotaExceeded
from sim_bench.public_api.uploads import FileIn
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.conftest import public_app
from tests.public_api.test_delete import ANN, BOB, DAY, LIMITS, T0, World, reads_find


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


def upload_row(world, job_id):
    with world.db.read_session() as s:
        return s.get(Upload, job_id)


def left_of(world, job_id):
    """Every row and object of the album still there, besides its uploads row."""
    rows = [(t, r) for t, r in world.rows_naming(job_id) if t != "uploads"]
    return rows, world.jobs_store.list(f"{job_id}/"), world.uploads_store.list(f"{job_id}/")


class ut_PurgeAlbum:
    def test_gone_at_once_with_a_bare_upload_row_for_the_quota(self, world):
        acc = world.account()
        job = world.album(acc)
        assert world.deleter.purge_album(acc.id, job) == job
        assert left_of(world, job) == ([], [], [])
        assert not any(reads_find(world, acc, job).values())
        assert job not in {a.job_id for a in world.repo.list(acc.id, deleted=True)}    # not restorable either
        row = upload_row(world, job)
        assert (row.files, row.name, row.n_photos) == ([], None, 2) and row.originals_deleted_at is not None
        assert world.uploads.quota.used_this_month(acc.id) == (1, 2)
        assert [j for j, _ in world.released] == [job]   # given a release (the API's purger has none: purge_inputs)

    def test_from_the_deleted_list_too(self, world):
        acc = world.account()
        job = world.album(acc)
        world.deleter.delete_album(acc.id, job)
        world.clock = T0 + DAY
        assert world.deleter.purge_album(acc.id, job) == job
        assert left_of(world, job) == ([], [], []) and world.repo.list(acc.id, deleted=True) == []

    def test_delete_and_retry_never_gets_round_the_quota(self, world):
        acc = world.account()
        for _ in range(LIMITS.albums_per_month):
            world.deleter.purge_album(acc.id, world.album(acc))
        with pytest.raises(QuotaExceeded):
            world.uploads.create(acc, [FileIn("a.jpg", 1)])

    def test_next_months_sweep_removes_the_bare_row(self, world):
        acc = world.account()
        job, other = world.album(acc), world.album(acc)
        world.deleter.purge_album(acc.id, job)
        world.deleter.purge_expired(T0 + 2 * DAY)                        # same month: kept
        assert upload_row(world, job) is not None
        world.deleter.purge_expired(T0 + 40 * DAY)                       # January
        assert upload_row(world, job) is None and world.rows_naming(job) == []
        assert upload_row(world, other) is not None                      # an album that still exists keeps its row

    def test_a_failed_album_leaves_nothing(self, world):
        acc = world.account()
        job = world.album(acc, status="failed")
        world.deleter.purge_album(acc.id, job)
        assert world.rows_naming(job) == [] and world.uploads.quota.used_this_month(acc.id) == (0, 0)

    @pytest.mark.parametrize("status", ["queued", "staging", "running", "loading"])
    def test_an_album_being_made_is_refused(self, world, status):
        acc = world.account()
        job = world.album(acc, status=status)
        with pytest.raises(DeleteRefused) as e:
            world.deleter.purge_album(acc.id, job)
        assert (e.value.key, e.value.status) == (BUSY, 409)
        assert world.repo.album(acc.id, job) is not None and world.jobs_store.list(f"{job}/")

    def test_a_rerun_still_reading_the_originals_blocks_it(self, world):
        acc = world.account()
        job = world.album(acc)
        rerun = world.uploads.rerun(world.fresh(acc), job, "minimal")   # queued: it reads job's originals
        with pytest.raises(DeleteRefused) as e:
            world.deleter.purge_album(acc.id, job)
        assert e.value.key == BUSY and world.uploads_store.list(f"{job}/")
        world.status(rerun, "succeeded")
        assert world.deleter.purge_album(acc.id, job) == job
        assert world.repo.album(acc.id, rerun) is not None                # the re-run's album stays

    def test_another_users_album_is_not_found_and_untouched(self, world):
        ann, bob = world.account(ANN), world.account(BOB)
        job = world.album(ann)
        assert world.deleter.purge_album(bob.id, job) is None
        assert world.repo.album(ann.id, job) is not None and world.jobs_store.list(f"{job}/")
        assert world.deleter.purge_album(ann.id, "no-such-album") is None

    def test_a_deleted_account_purges_nothing(self, world):
        acc = world.account()
        job = world.album(acc)
        world.deleter.delete_account(acc.id)
        with pytest.raises(DeleteRefused) as e:
            world.deleter.purge_album(acc.id, job)
        assert (e.value.key, e.value.status) == (ACCOUNT_DELETED, 409)

    def test_needs_its_stores(self, world):
        with pytest.raises(RuntimeError, match="jobs_store"):
            AlbumDeleter(world.db, limits=LIMITS).purge_album("x", "y")

    def test_a_failure_part_way_leaves_it_deleted_to_ask_again(self, world, monkeypatch):
        acc = world.account()
        job = world.album(acc)

        def broken(prefix):
            raise OSError("storage down")
        monkeypatch.setattr(world.jobs_store, "delete_prefix", broken)
        with pytest.raises(RuntimeError, match="asked again"):
            world.deleter.purge_album(acc.id, job)
        assert [a.job_id for a in world.repo.list(acc.id, deleted=True)] == [job]
        monkeypatch.undo()
        assert world.deleter.purge_album(acc.id, job) == job and left_of(world, job) == ([], [], [])


class ut_PurgeRoute:
    @pytest.fixture
    def client(self, world, signer):
        world.account(ANN)
        world.account(BOB)
        return public_app(signer, world.accounts, uploads=world.uploads, albums=world.repo, limits=LIMITS,
                          links=LocalObjectStore(world.jobs_store.root), clock=lambda: world.clock,
                          deleter=world.deleter)

    @staticmethod
    def auth(signer, who=ANN):
        return {"Authorization": f"Bearer {signer.token(sub=who[0], email=who[1])}"}

    def test_purge_over_http(self, world, client, signer):
        job = world.album(world.accounts.get(ANN[0]))
        assert client.post(f"/v1/albums/{job}/purge").json()["code"] == "sign_in_again"
        r = client.post(f"/v1/albums/{job}/purge", headers=self.auth(signer, BOB))
        assert r.status_code == 404 and r.json()["code"] == "not_found"
        r = client.post(f"/v1/albums/{job}/purge", headers=self.auth(signer))
        assert r.status_code == 204 and r.content == b""
        assert client.get(f"/v1/albums/{job}", headers=self.auth(signer)).status_code == 404
        assert client.post(f"/v1/albums/{job}/restore", headers=self.auth(signer)).status_code == 404
        assert client.post(f"/v1/albums/{job}/purge", headers=self.auth(signer)).status_code == 404

    def test_busy_in_the_files_words(self, world, client, signer):
        from sim_bench.public_api.wording import load_wording
        job = world.album(world.accounts.get(ANN[0]), status="running")
        r = client.post(f"/v1/albums/{job}/purge", headers=self.auth(signer))
        assert r.status_code == 409 and r.json()["code"] == BUSY
        assert r.json()["detail"]["message"] == load_wording().album[BUSY]
