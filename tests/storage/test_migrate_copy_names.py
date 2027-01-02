"""spec-128 R11: the migration moves an album's old-named copies to ``CopyNames`` names, rows first pointed at a copy
that exists; a dry run moves nothing; only probe accounts' albums unless asked for all."""
from __future__ import annotations

from scripts.hardening.migrate_copy_names import albums_to_move, migrate
from sim_bench.storage.copy_names import CopyNames
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.album_world import A1_PHOTOS, ANN, make_world


def _world(url, tmp_path):
    w = make_world(url)
    store = LocalObjectStore(tmp_path / "jobs")
    for pid, *_ in A1_PHOTOS:
        store.put(f"a1/display/{pid}.jpg", b"d" + pid.encode())
        store.put(f"a1/view/{pid}.jpg", b"v" + pid.encode())
    return w, store


class ut_Migrate:
    def test_dry_run_counts_and_moves_nothing(self, control_db_url, tmp_path):
        w, store = _world(control_db_url, tmp_path)
        res = migrate(w.db, store, ["a1"], apply=False)
        assert res.copies == 2 * len(A1_PHOTOS) and store.exists("a1/view/p00.jpg")
        assert w.repo.photos(ANN, "a1", "all").photos[0].view_key.startswith("view/p")

    def test_apply_renames_copies_and_rows_and_a_second_run_finds_nothing(self, control_db_url, tmp_path):
        w, store = _world(control_db_url, tmp_path)
        res = migrate(w.db, store, ["a1"], apply=True)
        assert res.copies == 2 * len(A1_PHOTOS) and not res.missing
        names = CopyNames("a1", {pid: f"0123456789abcdef/{pid}.jpg" for pid, *_ in A1_PHOTOS})
        photo = next(p for p in w.repo.photos(ANN, "a1", "all").photos if p.photo_id == "p00")
        assert photo.view_key == names.key("view", "p00") and photo.display_key == names.key("display", "p00")
        assert store.get(f"a1/{photo.view_key}") == b"vp00" and not store.exists("a1/view/p00.jpg")
        again = migrate(w.db, store, ["a1"], apply=True)
        assert again.copies == 0 and again.already == 2 * len(A1_PHOTOS)

    def test_only_probe_albums_unless_all(self, control_db_url, tmp_path):
        w, _ = _world(control_db_url, tmp_path)
        assert albums_to_move(w.db, everyone=False) == []          # ann and bob are example.com people
        assert "a1" in albums_to_move(w.db, everyone=True) and "own" not in albums_to_move(w.db, everyone=True)
