"""spec-122 W0 T0.4 (R4): a failed album does not count toward the month.

``QuotaGuard.used_this_month`` joins each completed upload's job and leaves out the failed ones ("any failure after
the upload counts as ours"). Still counted: an album being made, a finished one, a deleted one (owner decision),
and one deleted for good this month (its bare uploads row). Spend is what the runs cost: it counts them all.
Production limits (configs/public.yaml: 3 albums, 3,000 photos a month).
"""
from __future__ import annotations

from datetime import timedelta

import pytest

from sim_bench.control.models import Job
from sim_bench.public_api.deleter import AlbumDeleter
from sim_bench.public_api.limits import QuotaExceeded, load_limits
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.conftest import public_app
from tests.public_api.test_uploads import NOW, World, photos

LIMITS = load_limits()


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


def made(world, acc, n=2, status="succeeded"):
    """An album made from a completed upload of ``n`` photos, left in ``status``."""
    ticket = world.uploads.create(acc, photos(n))
    world.send(ticket)
    job_id = world.uploads.complete(acc, ticket.upload_id)
    with world.db.session() as s:
        s.get(Job, job_id).status = status
    return job_id


class ut_QuotaLeavesOutFailures:
    def test_a_failed_album_is_not_counted(self, world):
        acc = world.account()
        made(world, acc, 2)
        made(world, acc, 5, status="failed")
        assert world.uploads.quota.used_this_month(acc.id) == (1, 2)

    @pytest.mark.parametrize("status", ["queued", "staging", "running", "loading", "succeeded"])
    def test_every_other_state_counts(self, world, status):
        acc = world.account()
        made(world, acc, 3, status=status)
        assert world.uploads.quota.used_this_month(acc.id) == (1, 3)

    def test_three_failures_still_leave_the_months_albums(self, world):
        acc = world.account()
        for _ in range(LIMITS.albums_per_month):
            made(world, acc, status="failed")
        for _ in range(LIMITS.albums_per_month):
            made(world, acc)                                     # each one check()ed at create and at complete
        with pytest.raises(QuotaExceeded):
            world.uploads.create(acc, photos(1))

    def test_a_deleted_failed_album_is_not_counted_a_deleted_good_one_is(self, world):
        acc = world.account()
        good, bad = made(world, acc), made(world, acc, status="failed")
        deleter = AlbumDeleter(world.db, limits=LIMITS, clock=lambda: world.clock)
        deleter.delete_album(acc.id, good)
        deleter.delete_album(acc.id, bad)
        assert world.uploads.quota.used_this_month(acc.id) == (1, 2)

    def test_an_upload_not_completed_costs_nothing_and_another_account_is_apart(self, world):
        ann, bob = world.account(), world.account("user_2", "bob@example.com")
        world.uploads.create(ann, photos(4))
        made(world, bob, 3)
        assert world.uploads.quota.used_this_month(ann.id) == (0, 0)
        assert world.uploads.quota.used_this_month(bob.id) == (1, 3)

    def test_last_months_albums_do_not_count(self, world):
        acc = world.account()
        made(world, acc)
        world.clock = NOW + timedelta(days=40)
        assert world.uploads.quota.used_this_month(acc.id) == (0, 0)

    def test_spend_still_counts_a_failed_run(self, world):
        acc = world.account()
        made(world, acc, 4, status="failed")
        assert world.uploads.spend.spent_this_month() > 0


class ut_QuotaOnMe:
    def test_me_shows_the_usage_without_failures(self, world, signer):
        acc = world.account()
        made(world, acc, 2)
        made(world, acc, 7, status="failed")
        client = public_app(signer, world.accounts, uploads=world.uploads, limits=LIMITS, clock=lambda: world.clock,
                            links=LocalObjectStore(world.store.root))
        usage = client.get("/v1/me", headers={"Authorization": f"Bearer {signer.token()}"}).json()["usage"]
        assert (usage["albums_used"], usage["photos_used"]) == (1, 2)
        assert (usage["albums_limit"], usage["photos_limit"]) == (LIMITS.albums_per_month, LIMITS.photos_per_month)
