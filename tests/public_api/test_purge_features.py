"""SIGHTING-173: purging an album or an account removes what the feature cache learnt from its photos.

The worker's feature cache (``universal_cache``, the one database) keys a staged photo by content:
``staged:<sha16>/<name>.jpg`` (faces ``...:face_<n>``). A purge (daily sweep or "delete for good now") deletes those
rows for every photo folder no other job still has a photo of (``photos.input_key``); shared photos keep them
until their last job goes. Rows of any other key (the owner's own runs on plain folders) are never touched. The daily
sweep also expires ``staged:`` rows unused for ``retention_days`` and removes the purged album's folder on the
Modal jobs Volume (``remove_scratch``, stubbed here). Albums are made the real way (``test_delete.py``'s world).
"""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from sim_bench.api.database.models import UniversalCache
from sim_bench.control.models import Photo
from sim_bench.public_api.deleter import AlbumDeleter
from tests.public_api.test_delete import ANN, BOB, DAY, LIMITS, T0, World

OWN_RUN = "D:/Trips/Rome/IMG_1.jpg"                          # an owner's run on a plain folder: never touched


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


def sessions(world):
    return sessionmaker(bind=world.db.engine, expire_on_commit=False)()


def naive(t):
    return t.replace(tzinfo=None)


def give_folders(world, job_id, folders):
    """Point the album's photos at these input-store folders (``World.album`` gives every album 0..n-1)."""
    with world.db.session() as s:
        photos = s.scalars(select(Photo).where(Photo.job_id == job_id).order_by(Photo.photo_id)).all()
        for photo, folder in zip(photos, folders):
            photo.input_key = f"inputs/{folder}/{photo.photo_id}.jpg"


def cache(world, *paths, used=None):
    """Cache rows (a face fingerprint and a score) for each path, last used at ``used`` (default: the clock)."""
    when = naive(used or world.clock)
    with sessions(world) as s:
        for path in paths:
            for feature in ("face_embedding", "iqa_score"):
                s.add(UniversalCache(image_path=path, feature_type=feature, model_name="m", data_blob=b"x",
                                     image_mtime=0.0, created_at=when, last_accessed=when))
        s.commit()


def cached(world):
    with sessions(world) as s:
        return sorted({p for p in s.scalars(select(UniversalCache.image_path))})


def staged(folder, name="IMG_0"):
    return f"staged:{folder}/{name}.jpg"


A, B, C = "a" * 16, "b" * 16, "c" * 16


@pytest.fixture
def scratch(world):
    world.removed = []
    world.deleter = AlbumDeleter(world.db, limits=LIMITS, clock=lambda: world.clock, jobs_store=world.jobs_store,
                                 uploads_store=world.uploads_store, release_inputs=lambda j, k: None,
                                 remove_scratch=world.removed.append)
    return world


class ut_PurgeForgetsFeatures:
    def test_purge_now_removes_its_photos_rows_faces_and_detail_copies_too(self, world):
        acc = world.account()
        job = world.album(acc)
        give_folders(world, job, [A, B])
        cache(world, staged(A), f"{staged(A)}:face_0", staged(A, "IMG_0.detail"), staged(B, "IMG_1"), OWN_RUN)
        world.deleter.purge_album(acc.id, job)
        assert cached(world) == [OWN_RUN]

    def test_a_photo_another_album_still_has_keeps_its_rows(self, world):
        ann, bob = world.account(ANN), world.account(BOB)
        mine, theirs = world.album(ann), world.album(bob)
        give_folders(world, mine, [A, B])
        give_folders(world, theirs, [B, C])                  # bob uploaded the same photo B
        cache(world, staged(A), staged(B, "IMG_1"), staged(C, "IMG_1"))
        world.deleter.purge_album(ann.id, mine)
        assert cached(world) == [staged(B, "IMG_1"), staged(C, "IMG_1")]
        world.deleter.purge_album(bob.id, theirs)            # its last job gone: now it goes
        assert cached(world) == []

    def test_a_deleted_album_not_yet_purged_still_claims_its_photos(self, world):
        acc = world.account()
        first, second = world.album(acc), world.album(acc)
        give_folders(world, first, [A, B])
        give_folders(world, second, [A, C])
        world.deleter.delete_album(acc.id, second)           # restorable for 30 days: it keeps A
        cache(world, staged(A), staged(B, "IMG_1"))
        world.deleter.purge_album(acc.id, first)
        assert cached(world) == [staged(A)]

    def test_a_rerun_shares_the_photos_of_its_album(self, world):
        acc = world.account()
        job = world.album(acc)
        give_folders(world, job, [A, B])
        rerun = world.uploads.rerun(world.fresh(acc), job, "minimal")
        world.status(rerun, "succeeded")
        with world.db.session() as s:
            s.add(Photo(job_id=rerun, photo_id="IMG_0", input_key=f"inputs/{A}/IMG_0.jpg", in_album=True,
                        status="pick"))
        cache(world, staged(A), staged(B, "IMG_1"))
        world.deleter.purge_album(acc.id, job)
        assert cached(world) == [staged(A)]

    def test_the_daily_purge_of_an_account_removes_every_albums_rows(self, world):
        acc, other = world.account(ANN), world.account(BOB)
        one, two, kept = world.album(acc), world.album(acc), world.album(other)
        give_folders(world, one, [A, B])
        give_folders(world, two, [B, C])                     # shared inside the account: goes with it
        give_folders(world, kept, ["d" * 16, "e" * 16])
        cache(world, staged(A), staged(B, "IMG_1"), staged(C, "IMG_1"), staged("d" * 16), OWN_RUN)
        world.deleter.delete_account(acc.id)
        world.clock = T0 + 31 * DAY
        cache(world, staged("d" * 16, "IMG_1"))              # still in use by bob's album
        res = world.deleter.purge_expired(world.clock)
        assert res.accounts == [acc.id]
        assert cached(world) == [OWN_RUN, staged("d" * 16, "IMG_1")]   # d/IMG_0 unused 31 days: expired

    def test_a_failed_cache_delete_keeps_the_album_to_try_again(self, world, monkeypatch):
        acc = world.account()
        job = world.album(acc)
        give_folders(world, job, [A, B])
        cache(world, staged(A))
        from sim_bench.serving import feature_retention

        def broken(session, folders):
            raise OSError("database down")
        monkeypatch.setattr(feature_retention, "forget", broken)
        with pytest.raises(RuntimeError, match="asked again"):
            world.deleter.purge_album(acc.id, job)
        assert [a.job_id for a in world.repo.list(acc.id, deleted=True)] == [job]
        monkeypatch.undo()
        world.deleter.purge_album(acc.id, job)
        assert cached(world) == []


class ut_CacheExpiry:
    def test_staged_rows_unused_for_retention_days_expire_others_stay(self, world):
        assert LIMITS.retention_days == 7                    # production config
        now = T0 + 40 * DAY
        cache(world, staged(A), OWN_RUN, used=now - 8 * DAY)          # old: staged goes, the owner's run stays
        cache(world, staged(B), used=now - 6 * DAY)                   # used within the week: stays
        assert world.deleter.purge_expired(now).cache_expired == 2    # fingerprint + score of A
        assert cached(world) == [OWN_RUN, staged(B)]

    def test_a_row_without_a_last_use_falls_back_to_when_it_was_made(self, world):
        cache(world, staged(A), used=T0)
        with sessions(world) as s:
            s.execute(update(UniversalCache).values(last_accessed=None))
            s.commit()
        assert world.deleter.expire_cache(T0 + 6 * DAY) == 0
        assert world.deleter.expire_cache(T0 + 8 * DAY) == 2 and cached(world) == []

    def test_an_expiry_error_never_fails_the_sweep(self, world, monkeypatch):
        from sim_bench.serving import feature_retention

        def broken(session, cutoff):
            raise OSError("database down")
        monkeypatch.setattr(feature_retention, "expire", broken)
        assert world.deleter.purge_expired(T0 + timedelta(days=40)).cache_expired == 0


class ut_RemoveScratch:
    def test_each_purged_album_has_its_jobs_volume_folder_removed(self, scratch):
        world = scratch
        acc = world.account()
        now_job, later_job = world.album(acc), world.album(acc)
        world.deleter.purge_album(acc.id, now_job)
        world.deleter.delete_album(acc.id, later_job)
        world.deleter.purge_expired(T0 + 31 * DAY)
        assert world.removed == [now_job, later_job]

    def test_a_volume_error_never_fails_the_purge(self, scratch):
        world = scratch
        acc = world.account()
        job = world.album(acc)

        def broken(job_id):
            raise OSError("volume down")
        world.deleter._remove_scratch = broken
        assert world.deleter.purge_album(acc.id, job) == job
        assert world.repo.album(acc.id, job) is None
