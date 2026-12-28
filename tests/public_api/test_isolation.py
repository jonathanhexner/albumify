"""spec-120 R4 (a user reaches only their own albums) and R11 (every public read takes at most two queries besides
the sign-in account lookup).

W6a: the world is built on the job tables (photos with moments, faces, job_people, run_steps, the ``albums`` row),
which is what the public reads now use. Job tables and API tables in one database, as on Neon (spec-117 R2)."""
from __future__ import annotations

import pytest
from sqlalchemy import event

from sim_bench.public_api.album_repo import ALL
from tests.public_api.album_world import ANN, BOB, make_world


@pytest.fixture
def world(control_db_url):
    return make_world(control_db_url)


READS = {
    "album": lambda r, u, j: r.album(u, j),
    "photos_best": lambda r, u, j: r.photos(u, j, 30),
    "photos_all": lambda r, u, j: r.photos(u, j, ALL),
    "people": lambda r, u, j: r.people(u, j),
    "developer": lambda r, u, j: r.developer(u, j),
}


class ut_Isolation:
    def test_each_user_lists_only_their_albums_newest_first(self, world):
        assert [a.job_id for a in world.repo.list(ANN)] == ["a2", "fail1", "run1", "a1", "noview"]
        assert [a.job_id for a in world.repo.list(BOB)] == ["b1"]
        assert world.repo.list("user_carol") == []

    @pytest.mark.parametrize("call", sorted(READS))
    def test_another_users_album_is_not_found(self, world, call):
        do = READS[call]
        assert do(world.repo, ANN, "a1") is not None                 # own: found
        assert do(world.repo, BOB, "a1") is None                     # someone else's
        assert do(world.repo, ANN, "own") is None                    # the owner's runs are nobody's here
        assert do(world.repo, ANN, "missing") is None

    def test_rename_reaches_only_your_own_person(self, world):
        repo = world.repo
        assert repo.rename_person(BOB, "a1", "person_1", "Mallory") is None
        assert repo.rename_person(ANN, "b1", "person_1", "Wrong album") is None
        assert repo.rename_person(ANN, "a1", "person_1", "  Grandma   Rose ") == "Grandma Rose"
        assert {p.person_id: p.name for p in repo.people(ANN, "a1")}["person_1"] == "Grandma Rose"
        assert {p.person_id: p.name for p in repo.people(BOB, "b1")}["person_1"] is None     # bob's own is untouched
        with pytest.raises(ValueError):
            repo.rename_person(ANN, "a1", "person_1", "   ")
        with pytest.raises(ValueError):
            repo.rename_person(ANN, "a1", "person_1", "x" * 81)


class ut_QueryCounts:
    """R11: on Neon each query is a ~0.16 s round trip; at most 2 per read (the sign-in lookup is not counted)."""

    @pytest.fixture
    def count(self, world):
        seen = []

        def on(conn, cursor, statement, *a):
            if statement.lstrip().upper().startswith(("SELECT", "UPDATE", "INSERT", "DELETE")):
                seen.append(statement)
        event.listen(world.engine, "before_cursor_execute", on)
        yield seen
        event.remove(world.engine, "before_cursor_execute", on)

    @pytest.mark.parametrize("call,limit", [("list", 1), ("list_deleted", 1), ("album", 2), ("photos_best", 2), ("photos_all", 2),
                                            ("people", 2), ("developer", 2), ("rename", 3), ("merge", 6),
                                            ("merge_two", 6), ("not_a_person", 3)])
    def test_at_most_two_queries(self, world, count, call, limit):
        """Edits are not reads (W6b): a rename or "not a person" is find (rows locked), change, its user_edits row;
        a merge is find, the faces of the groups, move them, change the one kept, delete the others (one statement
        however many), its user_edits row."""
        repo = world.repo
        edits = {"list": lambda: repo.list(ANN), "list_deleted": lambda: repo.list(ANN, deleted=True), "rename": lambda: repo.rename_person(ANN, "a1", "person_2", "Leon"),
                 "merge": lambda: repo.merge_people(ANN, "a1", "person_1", ["person_2"]),
                 "merge_two": lambda: repo.merge_people(ANN, "a1", "person_1", ["person_2", "person_3"]),
                 "not_a_person": lambda: repo.mark_not_a_person(ANN, "a1", "person_3")}
        (edits.get(call) or (lambda: READS[call](repo, ANN, "a2" if call.startswith("photos") else "a1")))()
        assert len(count) <= limit, count

    def test_the_rerun_lookup_is_one_query(self, world, count, tmp_path):
        """A re-run reads the album, its upload, the upload holding the originals and any re-run of it still on
        its way in one query (the store listing of the originals is not a database query)."""
        from datetime import datetime, timezone

        from sim_bench.control.models import Account, Upload
        from sim_bench.public_api.uploads import UploadService
        from sim_bench.storage.object_store import LocalObjectStore

        now = datetime.now(timezone.utc)
        with world.db.session() as s:
            s.add(Upload(id="a1", account_id=ANN, files=[], n_photos=0, total_bytes=0, runner="modal_gpu",
                         estimated_dollars=0.0, created_at=now, completed_at=now))
        uploads = UploadService(world.db, LocalObjectStore(tmp_path / "up"), world.repo.limits)
        count.clear()
        src = uploads._rerun_source(Account(id=ANN, email="ann@example.com"), "a1", "minimal")
        assert src.first.id == "a1" and src.running is None
        assert len(count) == 1, count

    def test_photos_of_a_big_album_is_one_query(self, world, count):
        """1,000 photos read in one round trip: the photos and the owner check together."""
        world.album("k1", ANN, photos=[(f"x{i:04d}", "pick" if i % 3 == 0 else "near_dup", i // 10, i / 1000,
                                        None, []) for i in range(1000)])
        count.clear()
        view = world.repo.photos(ANN, "k1", ALL)
        assert view.n_photos == 1000 and len(count) == 1, count
