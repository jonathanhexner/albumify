"""spec-120 R13 (W6c): delete an album or the account with a 30-day restorable copy, restore it, purge it.

Production limits (configs/public.yaml: restore_days 30) and wording (configs/wording/en.yaml). Albums are made the
real way (upload, complete: ``RunRecords.create`` writes the job, run spec, planned steps, album and run rows), then
given what a finished run leaves: photos with staged inputs, a face, a person, a user edit, a content report and
objects under ``jobs/<id>/``. The local folder stores stand in for R2; ``release_inputs`` records the Modal claim
it would drop. "Nothing left" is checked by reading every row of every table, job tables and API tables alike.
"""
from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from sim_bench.api.database.models import Base
from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.control.models import (ContentReport, ControlBase, Face, Job, Person, Photo, Upload,
                                      UserEdit)
from sim_bench.public_api.accounts import AccountDeleted, AccountRepo
from sim_bench.public_api.album_repo import PublicAlbumRepo
from sim_bench.public_api.auth import Claims
from sim_bench.public_api.deleter import ACCOUNT_DELETED, BUSY, TOO_LATE, AlbumDeleter, DeleteRefused
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.uploads import FileIn, UploadService
from sim_bench.public_api.wording import load_wording
from sim_bench.serving.dispatcher import JobDispatcher
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.conftest import public_app

LIMITS, WORDING = load_limits(), load_wording()
T0 = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)           # a mid-month day: the uploads count in December
DAY = timedelta(days=1)
ANN, BOB = ("user_ann", "ann@example.com"), ("user_bob", "bob@example.com")


def jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (600, 400), (90, 120, 200)).save(buf, "JPEG", quality=85)
    return buf.getvalue()


class SigningStore(LocalObjectStore):
    def presigned_put(self, key, size, content_type, expires_s=3600):
        return f"https://r2.test/uploads/{key}"


class World:
    def __init__(self, url, tmp_path):
        self.db = ControlDB(url)
        Base.metadata.create_all(self.db.engine)          # the API tables beside the job tables, as on Neon
        self.clock = T0
        now = lambda: self.clock                           # noqa: E731
        self.accounts = AccountRepo(self.db, clock=now)
        self.uploads_store = SigningStore(tmp_path / "uploads")
        self.jobs_store = LocalObjectStore(tmp_path / "jobs")
        self.released = []
        self.uploads = UploadService(self.db, self.uploads_store, LIMITS, clock=now)
        self.repo = PublicAlbumRepo(sessionmaker(bind=self.db.engine, expire_on_commit=False), limits=LIMITS,
                                    wording=WORDING, clock=now)
        self.deleter = AlbumDeleter(self.db, limits=LIMITS, clock=now, jobs_store=self.jobs_store,
                                    uploads_store=self.uploads_store,
                                    release_inputs=lambda job_id, keys: self.released.append((job_id, keys)))

    def account(self, who=ANN):
        self.accounts.invite(who[1])
        return self.accounts.record_consent(self.accounts.get_or_create(Claims(*who)).id)

    def fresh(self, acc):
        return self.accounts.get(acc.id)

    def album(self, acc, status="succeeded", n=2):
        """An uploaded album, finished as a run leaves it: photos (staged inputs), a face, a person, an edit, a
        content report, display / view / face objects."""
        ticket = self.uploads.create(acc, [FileIn(f"IMG_{i}.jpg", 1) for i in range(n)])
        data = jpeg()
        with self.db.session() as s:
            up = s.get(Upload, ticket.upload_id)
            up.files = [{**f, "size": len(data)} for f in up.files]
            for f in up.files:
                self.uploads_store.put(f"{up.id}/{f['key']}", data)
        job_id = self.uploads.complete(acc, ticket.upload_id)
        with self.db.session() as s:
            s.get(Job, job_id).status = status
            for i in range(n):
                s.add(Photo(job_id=job_id, photo_id=f"IMG_{i}", input_key=f"inputs/{i:016x}/IMG_{i}.jpg",
                            display_key=f"display/IMG_{i}.jpg", view_key=f"view/IMG_{i}.jpg", in_album=True,
                            status="pick", scene_id=0, composite=0.5, taken_at=f"2026-07-1{i}T10:00:00"))
            s.add(Person(job_id=job_id, person_id="person_1", cluster_id=1, face_count=1, position=0))
            s.add(Face(job_id=job_id, face_id=1, photo_id="IMG_0", person_id=1, bbox=[0, 0, 9, 9],
                       crop_key="faces/1.jpg"))
            s.add(UserEdit(job_id=job_id, ts=self.clock, kind="rename", payload={"person_id": "person_1"}))
            s.add(ContentReport(account_id=acc.id, job_id=job_id, photo_id="IMG_0", reason="x",
                                created_at=self.clock))
        for rel in ("display/IMG_0.jpg", "view/IMG_0.jpg", "faces/1.jpg", "results/album.json"):
            self.jobs_store.put(f"{job_id}/{rel}", b"x")
        return job_id

    def status(self, job_id, status):
        with self.db.session() as s:
            s.get(Job, job_id).status = status

    def rows_naming(self, value):
        """Every row of every table (job tables and API tables) that mentions ``value`` anywhere."""
        found = []
        with self.db.engine.connect() as conn:
            for table in [*ControlBase.metadata.sorted_tables, *Base.metadata.sorted_tables]:
                for row in conn.execute(select(table)):
                    if value in repr(tuple(row)):
                        found.append((table.name, tuple(row)))
        return found


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


def reads_find(world, acc, job_id):
    """What each read and edit finds of the album (None = 404)."""
    return {"listed": job_id in {a.job_id for a in world.repo.list(acc.id)},
            "album": world.repo.album(acc.id, job_id) is not None,
            "photos": world.repo.photos(acc.id, job_id) is not None,
            "people": world.repo.people(acc.id, job_id) is not None,
            "developer": world.repo.developer(acc.id, job_id) is not None,
            "rename": world.repo.rename_person(acc.id, job_id, "person_1", "Ann") is not None,
            "not_a_person": world.repo.mark_not_a_person(acc.id, job_id, "person_9") is not None}


class ut_DeleteAlbum:
    def test_a_deleted_album_is_hidden_from_every_read_and_edit(self, world):
        acc = world.account()
        job = world.album(acc)
        assert all(v for k, v in reads_find(world, acc, job).items() if k != "not_a_person")
        assert world.deleter.delete_album(acc.id, job) == T0
        assert not any(reads_find(world, acc, job).values())
        with pytest.raises(KeyError):                                   # W6b review note: re-run 404 too
            world.uploads.rerun(world.fresh(acc), job, "minimal")

    def test_deleting_again_gives_the_first_time(self, world):
        acc = world.account()
        job = world.album(acc)
        world.deleter.delete_album(acc.id, job)
        world.clock = T0 + DAY
        assert world.deleter.delete_album(acc.id, job) == T0

    @pytest.mark.parametrize("status", ["queued", "staging", "running", "loading"])
    def test_an_album_being_made_cannot_be_deleted(self, world, status):
        acc = world.account()
        job = world.album(acc, status=status)
        with pytest.raises(DeleteRefused) as e:
            world.deleter.delete_album(acc.id, job)
        assert (e.value.key, e.value.status) == (BUSY, 409)
        assert world.repo.album(acc.id, job) is not None

    def test_a_failed_album_can_be_deleted(self, world):
        acc = world.account()
        job = world.album(acc, status="failed")
        assert world.deleter.delete_album(acc.id, job) is not None

    def test_another_users_album_is_not_found_and_unchanged(self, world):
        ann, bob = world.account(ANN), world.account(BOB)
        job = world.album(ann)
        assert world.deleter.delete_album(bob.id, job) is None
        assert world.deleter.restore_album(bob.id, job) is None
        assert world.repo.album(ann.id, job) is not None

    def test_the_quota_still_counts_a_deleted_album(self, world):
        acc = world.account()
        jobs = [world.album(acc) for _ in range(LIMITS.albums_per_month)]
        for job in jobs:
            world.deleter.delete_album(acc.id, job)
        assert world.uploads.quota.used_this_month(acc.id) == (3, 6)
        from sim_bench.public_api.limits import QuotaExceeded
        with pytest.raises(QuotaExceeded):
            world.uploads.create(acc, [FileIn("a.jpg", 1)])


class ut_RestoreAlbum:
    def test_restored_on_day_29_as_it_was(self, world):
        acc = world.account()
        job = world.album(acc)
        before = world.repo.photos(acc.id, job)
        world.deleter.delete_album(acc.id, job)
        world.clock = T0 + 29 * DAY
        assert world.deleter.restore_album(acc.id, job) == job
        assert world.repo.photos(acc.id, job) == before
        assert world.repo.album(acc.id, job).deleted_at is None

    def test_allowed_on_day_30_too_late_on_day_31(self, world):
        acc = world.account()
        on_time, late = world.album(acc), world.album(acc)
        world.deleter.delete_album(acc.id, on_time)
        world.deleter.delete_album(acc.id, late)
        world.clock = T0 + 30 * DAY                                     # exactly 30 days: still allowed
        assert world.deleter.restore_album(acc.id, on_time) == on_time
        world.clock = T0 + 31 * DAY
        with pytest.raises(DeleteRefused) as e:
            world.deleter.restore_album(acc.id, late)
        assert (e.value.key, e.value.status) == (TOO_LATE, 410)

    def test_restoring_an_album_not_deleted_changes_nothing(self, world):
        acc = world.account()
        job = world.album(acc)
        assert world.deleter.restore_album(acc.id, job) == job
        assert world.repo.album(acc.id, job).deleted_at is None

    def test_the_deleted_list_shows_what_can_still_be_restored(self, world):
        acc = world.account()
        old, new, kept = world.album(acc), world.album(acc), world.album(acc)
        world.deleter.delete_album(acc.id, old)
        world.clock = T0 + 10 * DAY
        world.deleter.delete_album(acc.id, new)
        world.clock = T0 + 31 * DAY
        listed = world.repo.list(acc.id, deleted=True)
        assert [a.job_id for a in listed] == [new]                      # old is past its 30 days
        assert listed[0].deleted_at == T0 + 10 * DAY
        assert listed[0].restore_until == T0 + 40 * DAY
        assert listed[0].rerun_until is None and listed[0].rerun_styles == []
        assert [a.job_id for a in world.repo.list(acc.id)] == [kept]


class ut_DeleteAccount:
    def test_every_album_is_hidden_and_nothing_new_is_made(self, world):
        acc = world.account()
        jobs = [world.album(acc), world.album(acc, status="failed")]
        world.deleter.delete_account(acc.id)
        acc = world.fresh(acc)
        assert acc.deleted_at.replace(tzinfo=timezone.utc) == T0          # SQLite gives naive UTC back
        assert world.repo.list(acc.id) == [] and all(world.repo.album(acc.id, j) is None for j in jobs)
        with pytest.raises(AccountDeleted):
            world.uploads.create(acc, [FileIn("a.jpg", 1)])
        with pytest.raises(AccountDeleted):
            world.uploads.rerun(acc, jobs[0], "minimal")
        with pytest.raises(DeleteRefused) as e:
            world.deleter.restore_album(acc.id, jobs[0])
        assert (e.value.key, e.value.status) == (ACCOUNT_DELETED, 409)

    def test_a_running_album_finishes_then_stays_hidden(self, world):
        """spec-122 T0.5: deleting the account does not stop a run; it ends, and the album is hidden."""
        acc = world.account()
        job = world.album(acc, status="running")
        world.deleter.delete_account(acc.id)
        JobRepo(world.db).transition(job, "loading")
        JobRepo(world.db).transition(job, "succeeded")
        assert world.repo.album(acc.id, job) is None and world.repo.list(acc.id) == []
        world.deleter.restore_account(acc.id)
        assert world.repo.album(acc.id, job).state == "done"

    def test_a_queued_album_is_not_started_until_the_account_is_restored(self, world):
        acc = world.account()
        job = world.album(acc, status="queued")
        started = []
        dispatcher = JobDispatcher(world.db, start=lambda j: started.append(j) or f"call-{j}")
        world.deleter.delete_account(acc.id)
        assert dispatcher.tick() == 0 and started == []
        world.deleter.restore_account(acc.id)
        assert dispatcher.tick() == 1 and started == [job]

    def test_a_job_queued_as_the_account_was_deleted_is_not_started(self, world):
        """Review M1: an upload completed in the moment the account was deleted makes a job without deleted_at;
        the dispatcher and the queue watcher still leave it alone (no spend), the account purge removes it."""
        from sim_bench.control.models import Account
        from sim_bench.serving.queue_watcher import QueueWatcher

        acc = world.account()
        job = world.album(acc, status="queued")
        with world.db.session() as s:                           # the race: the account marked, this job missed
            s.get(Account, acc.id).deleted_at = T0
        started = []
        dispatcher = JobDispatcher(world.db, start=lambda j: started.append(j) or "call")
        assert dispatcher.tick() == 0 and started == [] and not QueueWatcher(dispatcher).has_work()
        world.clock = T0 + 31 * DAY
        assert world.deleter.purge_expired().accounts == [acc.id] and world.rows_naming(job) == []

    def test_restore_brings_back_only_the_albums_deleted_with_the_account(self, world):
        acc = world.account()
        before, with_account = world.album(acc), world.album(acc)
        world.deleter.delete_album(acc.id, before)
        world.clock = T0 + DAY
        world.deleter.delete_account(acc.id)
        world.clock = T0 + 20 * DAY
        assert world.deleter.restore_account(acc.id) == 1
        assert world.fresh(acc).deleted_at is None
        assert [a.job_id for a in world.repo.list(acc.id)] == [with_account]
        assert [a.job_id for a in world.repo.list(acc.id, deleted=True)] == [before]

    def test_restoring_the_account_is_too_late_after_30_days(self, world):
        acc = world.account()
        world.album(acc)
        world.deleter.delete_account(acc.id)
        world.clock = T0 + 31 * DAY
        with pytest.raises(DeleteRefused) as e:
            world.deleter.restore_account(acc.id)
        assert e.value.key == TOO_LATE


class ut_Purge:
    def test_nothing_is_left_on_day_31(self, world):
        acc = world.account()
        job = world.album(acc)
        world.deleter.delete_album(acc.id, job)
        world.clock = T0 + 29 * DAY
        assert world.deleter.purge_expired().albums == []                # still restorable
        world.clock = T0 + 31 * DAY
        res = world.deleter.purge_expired()
        assert res.albums == [job] and res.failed == []
        assert world.rows_naming(job) == []                              # no row anywhere names it
        assert world.uploads_store.list(f"{job}/") == [] and world.jobs_store.list(f"{job}/") == []
        assert world.released == [(job, ["0000000000000000/IMG_0.jpg", "0000000000000001/IMG_1.jpg"])]
        assert world.fresh(acc) is not None                              # the account stays

    def test_other_albums_and_users_are_untouched(self, world):
        ann, bob = world.account(ANN), world.account(BOB)
        gone, kept, bobs = world.album(ann), world.album(ann), world.album(bob)
        world.deleter.delete_album(ann.id, gone)
        world.clock = T0 + 31 * DAY
        world.deleter.purge_expired()
        for job in (kept, bobs):
            assert world.rows_naming(job) and world.jobs_store.list(f"{job}/")
            assert world.uploads_store.list(f"{job}/")

    def test_an_album_counted_this_month_waits_for_the_next_month(self, world):
        """Delete-and-retry never gets round the quota: the upload row stays until its month is over."""
        world.clock = datetime(2026, 12, 1, 0, 30, tzinfo=timezone.utc)
        acc = world.account()
        job = world.album(acc)
        world.deleter.delete_album(acc.id, job)
        world.clock = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)   # 30.5 days on, still December
        res = world.deleter.purge_expired()
        assert res.held == [job] and world.uploads.quota.used_this_month(acc.id) == (1, 2)
        world.clock = datetime(2027, 1, 1, 0, 1, tzinfo=timezone.utc)
        assert world.deleter.purge_expired().albums == [job]

    def test_a_failure_part_way_is_finished_by_the_next_sweep(self, world, monkeypatch):
        acc = world.account()
        job = world.album(acc)
        world.deleter.delete_album(acc.id, job)
        world.clock = T0 + 31 * DAY
        real = world.jobs_store.delete_prefix
        monkeypatch.setattr(world.jobs_store, "delete_prefix", lambda prefix: 1 / 0)
        res = world.deleter.purge_expired()
        assert res.failed == [job] and world.rows_naming(job)          # the job row stays: tried again tomorrow
        monkeypatch.setattr(world.jobs_store, "delete_prefix", real)
        assert world.deleter.purge_expired().albums == [job] and world.rows_naming(job) == []

    def test_a_lost_inputs_claim_never_stops_the_purge(self, world):
        acc = world.account()
        job = world.album(acc)
        world.deleter.delete_album(acc.id, job)
        world.clock = T0 + 31 * DAY

        def unreachable(job_id, keys):
            raise ConnectionError("Modal down")
        deleter = AlbumDeleter(world.db, limits=LIMITS, clock=lambda: world.clock, jobs_store=world.jobs_store,
                               uploads_store=world.uploads_store, release_inputs=unreachable)
        assert deleter.purge_expired().albums == [job] and world.rows_naming(job) == []

    def test_a_reruns_purge_keeps_the_first_albums_originals(self, world):
        acc = world.account()
        first = world.album(acc)
        rerun = world.uploads.rerun(acc, first, "minimal")
        world.status(rerun, "succeeded")
        world.deleter.delete_album(acc.id, rerun)
        world.clock = T0 + 31 * DAY
        assert world.deleter.purge_expired().albums == [rerun]
        assert len(world.uploads_store.list(f"{first}/")) == 2 and world.repo.album(acc.id, first) is not None

    def test_an_account_goes_with_everything_in_it(self, world):
        acc = world.account()
        jobs = [world.album(acc), world.album(acc, status="failed")]
        never = world.uploads.create(acc, [FileIn("late.jpg", 1)]).upload_id    # started, never completed
        world.uploads_store.put(f"{never}/0000.jpg", b"x")
        world.deleter.delete_account(acc.id)
        world.clock = T0 + 31 * DAY
        res = world.deleter.purge_expired()
        assert res.accounts == [acc.id] and res.failed == []
        for value in (*jobs, never, acc.id):                          # the invite list is the owner's: it stays
            assert world.rows_naming(value) == [], value
        assert world.uploads_store.list(f"{never}/") == []
        assert all(world.jobs_store.list(f"{j}/") == [] for j in jobs)

    def test_an_account_with_an_album_still_running_waits(self, world):
        acc = world.account()
        world.album(acc, status="running")
        world.deleter.delete_account(acc.id)
        world.clock = T0 + 31 * DAY
        assert world.deleter.purge_expired().held == [acc.id] and world.fresh(acc) is not None

    def test_a_deleted_accounts_queued_album_is_purged(self, world):
        """It never started (the dispatcher skips it), so nothing holds it."""
        acc = world.account()
        job = world.album(acc, status="queued")
        world.deleter.delete_account(acc.id)
        world.clock = T0 + 31 * DAY
        assert world.deleter.purge_expired().accounts == [acc.id] and world.rows_naming(job) == []

    def test_purge_needs_its_stores(self, world):
        with pytest.raises(RuntimeError, match="jobs_store"):
            AlbumDeleter(world.db, limits=LIMITS).purge_expired()


class ut_Routes:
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

    def test_delete_restore_and_the_deleted_list(self, world, client, signer):
        job = world.album(world.accounts.get(ANN[0]))
        h = self.auth(signer)
        assert client.delete(f"/v1/albums/{job}", headers=h).status_code == 204
        assert client.get(f"/v1/albums/{job}", headers=h).status_code == 404
        assert client.get("/v1/albums", headers=h).json() == []
        deleted = client.get("/v1/albums", params={"deleted": "true"}, headers=h).json()
        assert [a["job_id"] for a in deleted] == [job] and deleted[0]["restore_until"].startswith("2027-01-02")
        r = client.post(f"/v1/albums/{job}/restore", headers=h)
        assert r.status_code == 200 and r.json()["job_id"] == job and r.json()["deleted_at"] is None

    def test_people_edits_and_rerun_of_a_deleted_album_are_404(self, world, client, signer):
        """W6b review note: once deleted_at exists, the three people edits and the re-run answer 404."""
        job = world.album(world.accounts.get(ANN[0]))
        h = self.auth(signer)
        client.delete(f"/v1/albums/{job}", headers=h)
        assert client.patch(f"/v1/albums/{job}/people/person_1", json={"name": "A"}, headers=h).status_code == 404
        assert client.post(f"/v1/albums/{job}/people/merge", json={"into": "person_1", "others": ["person_2"]},
                           headers=h).status_code == 404
        assert client.post(f"/v1/albums/{job}/people/person_1/not-a-person", headers=h).status_code == 404
        assert client.post(f"/v1/albums/{job}/rerun", json={"style": "minimal"}, headers=h).status_code == 404
        for path in ("", "/photos", "/people", "/developer"):
            assert client.get(f"/v1/albums/{job}{path}", headers=h).status_code == 404

    def test_refusals_in_the_files_words(self, world, client, signer):
        running = world.album(world.accounts.get(ANN[0]), status="running")
        r = client.delete(f"/v1/albums/{running}", headers=self.auth(signer))
        assert r.status_code == 409 and r.json()["detail"] == {"message": WORDING.album[BUSY], "status": BUSY}
        assert client.delete(f"/v1/albums/{running}", headers=self.auth(signer, BOB)).status_code == 404
        done = world.album(world.accounts.get(ANN[0]))
        client.delete(f"/v1/albums/{done}", headers=self.auth(signer))
        world.clock = T0 + 31 * DAY
        r = client.post(f"/v1/albums/{done}/restore", headers=self.auth(signer))
        assert r.status_code == 410 and r.json()["detail"]["message"] == WORDING.album[TOO_LATE]

    def test_delete_and_restore_the_account(self, world, client, signer):
        world.album(world.accounts.get(ANN[0]))
        h = self.auth(signer)
        r = client.delete("/v1/me", headers=h)
        assert r.status_code == 200 and r.json()["deleted_at"] is not None
        assert r.json()["restore_until"].startswith("2027-01-02")
        assert client.get("/v1/me", headers=h).json()["restore_until"] is not None      # sign-in offers restore
        assert client.get("/v1/albums", headers=h).json() == []
        r = client.post("/v1/uploads", json={"files": [{"name": "a.jpg", "size": 1}]}, headers=h)
        assert r.status_code == 409 and r.json()["detail"]["status"] == ACCOUNT_DELETED
        assert client.post("/v1/me/consent", headers=h).status_code == 409
        r = client.post("/v1/me/restore", headers=h)
        assert r.status_code == 200 and r.json()["deleted_at"] is None and r.json()["restore_until"] is None
        assert len(client.get("/v1/albums", headers=h).json()) == 1
        assert client.get("/v1/albums", headers=self.auth(signer, BOB)).json() == []


class ut_Migration:
    def test_an_older_database_gets_the_w6c_columns(self, tmp_path):
        """``_add_missing_columns`` adds ``jobs.deleted_at`` and ``accounts.deleted_at``; older albums (NULL) show."""
        import sqlite3

        from sqlalchemy import inspect

        path = tmp_path / "old.db"
        ControlDB(f"sqlite:///{path.as_posix()}").engine.dispose()
        con = sqlite3.connect(path)
        for table in ("jobs", "accounts"):
            con.execute(f"ALTER TABLE {table} DROP COLUMN deleted_at")
        con.execute("INSERT INTO jobs (id, status, runner, pipeline, n_inputs, owner_id, created_at) "
                    "VALUES ('j', 'succeeded', 'modal_gpu', 'default', 1, 'user_ann', '2026-12-01 10:00:00')")
        con.commit()
        con.close()
        db = ControlDB(f"sqlite:///{path.as_posix()}")
        for table in ("jobs", "accounts"):
            assert "deleted_at" in {c["name"] for c in inspect(db.engine).get_columns(table)}
        Base.metadata.create_all(db.engine)
        repo = PublicAlbumRepo(sessionmaker(bind=db.engine, expire_on_commit=False), limits=LIMITS)
        assert [a.job_id for a in repo.list("user_ann")] == ["j"]
