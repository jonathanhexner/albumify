"""spec-120 R14 (W7 T7.1): original uploads are deleted 7 days after upload (owner re-confirmed 2026-12-28), never
while a queued or staging job still has to read them (W6b review F4: a re-run accepted on day 6.9 is staged after
day 7). Production limits (configs/public.yaml: retention_days 7, rerun_days 7). The local folder store stands in
for R2 ``uploads/``; albums are made the real way (upload, complete, re-run).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import sessionmaker

from sim_bench.api.database.models import Base
from sim_bench.control.db import ControlDB
from sim_bench.control.models import Job, Upload
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.album_repo import PublicAlbumRepo
from sim_bench.public_api.auth import Claims
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.uploads import FileIn, UploadRefused, UploadService
from sim_bench.serving.retention import RetentionSweeper, SweepInputs
from sim_bench.storage.object_store import LocalObjectStore

LIMITS = load_limits()
T0 = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)


class SigningStore(LocalObjectStore):
    def presigned_put(self, key, size, content_type, expires_s=3600):
        return f"https://r2.test/uploads/{key}"


class World:
    def __init__(self, url, tmp_path):
        self.db = ControlDB(url)
        Base.metadata.create_all(self.db.engine)
        self.clock = T0
        now = lambda: self.clock                                   # noqa: E731
        self.store = SigningStore(tmp_path / "uploads")
        self.jobs = LocalObjectStore(tmp_path / "jobs")
        self.uploads = UploadService(self.db, self.store, LIMITS, clock=now)
        self.repo = PublicAlbumRepo(sessionmaker(bind=self.db.engine, expire_on_commit=False), limits=LIMITS,
                                    clock=now)
        self.sweeper = RetentionSweeper(self.db, self.store, retention_days=LIMITS.retention_days, clock=now)
        accounts = AccountRepo(self.db)
        accounts.invite("ann@example.com")
        self.account = accounts.record_consent(accounts.get_or_create(Claims("user_ann", "ann@example.com")).id)

    def started(self, n=2):
        """An upload whose files arrived, not completed."""
        ticket = self.uploads.create(self.account, [FileIn(f"IMG_{i}.jpg", 1) for i in range(n)])
        with self.db.session() as s:
            for f in s.get(Upload, ticket.upload_id).files:
                self.store.put(f"{ticket.upload_id}/{f['key']}", b"x")
        return ticket.upload_id

    def album(self, status="succeeded"):
        job_id = self.uploads.complete(self.account, self.started())
        self.status(job_id, status)
        self.jobs.put(f"{job_id}/display/IMG_0.jpg", b"x")
        return job_id

    def status(self, job_id, status):
        with self.db.session() as s:
            s.get(Job, job_id).status = status

    def originals(self, upload_id):
        return self.store.list(f"{upload_id}/")

    def sweep(self):
        return self.sweeper.calc(SweepInputs(now=self.clock))


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


class ut_RetentionSweeper:
    def test_kept_on_day_6_deleted_on_day_8(self, world):
        job = world.album()
        world.clock = T0 + 6 * DAY
        assert world.sweep().deleted == [] and len(world.originals(job)) == 2
        world.clock = T0 + 8 * DAY
        res = world.sweep()
        assert res.deleted == [job] and res.n_objects == 2 and world.originals(job) == []
        with world.db.read_session() as s:
            assert s.get(Upload, job).originals_deleted_at is not None
        assert world.jobs.list(f"{job}/") == [f"{job}/display/IMG_0.jpg"]          # album copies stay
        assert world.repo.album(world.account.id, job) is not None

    def test_exactly_7_days_after_upload(self, world):
        job = world.album()
        world.clock = T0 + 7 * DAY - timedelta(seconds=1)
        assert world.sweep().deleted == []
        world.clock = T0 + 7 * DAY
        assert world.sweep().deleted == [job]

    def test_a_swept_upload_is_not_listed_again(self, world):
        world.album()
        world.clock = T0 + 8 * DAY
        world.sweep()
        assert world.sweeper.due(world.clock) == [] and world.sweep().deleted == []

    @pytest.mark.parametrize("status", ["queued", "staging"])
    def test_kept_while_its_own_job_has_not_read_them(self, world, status):
        job = world.album(status=status)
        world.clock = T0 + 8 * DAY
        assert world.sweep().kept == [job] and len(world.originals(job)) == 2
        world.status(job, "running")                                   # staged: the inputs are on Modal now
        assert world.sweep().deleted == [job]

    def test_kept_while_a_rerun_accepted_on_day_7_is_queued(self, world):
        """W6b review F4: rerun_days == retention_days is allowed, so the re-run is staged after day 7."""
        first = world.album()
        world.clock = T0 + 7 * DAY - timedelta(hours=1)                # last hour of the re-run window
        rerun = world.uploads.rerun(world.account, first, "minimal")
        world.clock = T0 + 7 * DAY + timedelta(hours=1)
        res = world.sweep()
        assert res.kept == [first] and len(world.originals(first)) == 2
        world.status(rerun, "staging")
        assert world.sweep().kept == [first]
        world.status(rerun, "running")
        assert world.sweep().deleted == [first] and world.originals(first) == []

    def test_a_reruns_own_upload_row_has_no_originals_to_sweep(self, world):
        first = world.album()
        rerun = world.uploads.rerun(world.account, first, "minimal")
        world.status(rerun, "running")
        world.clock = T0 + 8 * DAY
        assert world.sweep().deleted == [first]
        with world.db.read_session() as s:
            assert s.get(Upload, rerun).originals_deleted_at is None

    def test_an_upload_never_completed_goes_7_days_after_it_started(self, world):
        upload = world.started()
        world.clock = T0 + 8 * DAY
        assert world.sweep().deleted == [upload] and world.originals(upload) == []

    def test_a_store_error_leaves_it_for_the_next_sweep(self, world, monkeypatch):
        job = world.album()
        world.clock = T0 + 8 * DAY
        monkeypatch.setattr(world.store, "delete_prefix", lambda prefix: 1 / 0)
        assert world.sweep().failed == [job]
        with world.db.read_session() as s:
            assert s.get(Upload, job).originals_deleted_at is None
        monkeypatch.undo()
        assert world.sweep().deleted == [job]

    def test_after_the_sweep_the_album_offers_no_rerun(self, world):
        """The originals are gone: the album shows no re-run and a re-run is 410, even inside rerun_days. (A 1-day
        sweeper only to sweep inside the 7-day re-run window: production has both at 7, so they never overlap; the
        check is that ``uploads.originals_deleted_at`` alone closes the window.)"""
        job = world.album()
        world.clock = T0 + 2 * DAY
        RetentionSweeper(world.db, world.store, retention_days=1).calc(SweepInputs(now=world.clock))
        view = world.repo.album(world.account.id, job)
        assert view.rerun_until is None and view.rerun_styles == []
        with pytest.raises(UploadRefused) as e:
            world.uploads.rerun(world.account, job, "minimal")
        assert e.value.status == 410

    def test_production_keeps_originals_7_days(self):
        assert LIMITS.retention_days == 7 and LIMITS.rerun_days <= LIMITS.retention_days

    def test_due_is_one_query(self, world):
        from sqlalchemy import event

        world.album()
        seen = []
        on = lambda conn, cursor, statement, *a: seen.append(statement)    # noqa: E731
        event.listen(world.db.engine, "before_cursor_execute", on)
        try:
            world.sweeper.due(T0 + 8 * DAY)
        finally:
            event.remove(world.db.engine, "before_cursor_execute", on)
        assert len(seen) == 1, seen


class ut_SweepRow:
    def test_an_older_database_gets_the_column(self, tmp_path):
        import sqlite3

        from sqlalchemy import inspect

        path = tmp_path / "old.db"
        ControlDB(f"sqlite:///{path.as_posix()}").engine.dispose()
        con = sqlite3.connect(path)
        con.execute("ALTER TABLE uploads DROP COLUMN originals_deleted_at")
        con.commit()
        con.close()
        db = ControlDB(f"sqlite:///{path.as_posix()}")
        assert "originals_deleted_at" in {c["name"] for c in inspect(db.engine).get_columns("uploads")}
