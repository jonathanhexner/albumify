"""SIGHTING-173: a purged public album's working folder on the Modal jobs Volume (``albumify-jobs``: results/ with
the face fingerprints, faces/, album.json) is removed. A local folder stands in for the mounted Volume."""
from __future__ import annotations

import pytest

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.serving.job_scratch import JobScratch

PUBLIC, PURGED, OTHER_PURGED = "up-20270101-164912-b947a2", "up-20270102-000136-7ce25f", "up-20261128-232647-8156e1"
OWNER_RUNS = ["slovakia26", "61f3b9a8-e41d-428e-ae07-75a8fd4842b3"]       # the owner's own runs: never touched


def folder(root, job_id):
    d = root / job_id
    (d / "results").mkdir(parents=True)
    (d / "results" / "embeddings.npy").write_bytes(b"x")
    (d / "faces").mkdir()
    (d / "faces" / "1.jpg").write_bytes(b"x")
    (d / "album.json").write_text("{}")
    return d


class ut_JobScratch:
    def test_remove_deletes_the_whole_folder(self, tmp_path):
        d = folder(tmp_path, PUBLIC)
        assert JobScratch(tmp_path).remove(PUBLIC) is True and not d.exists()
        assert JobScratch(tmp_path).remove(PUBLIC) is False                # asked again: nothing to do

    @pytest.mark.parametrize("bad", ["..", ".", "", "../x", "a/b", "a\b"])
    def test_never_leaves_the_root(self, tmp_path, bad):
        with pytest.raises(ValueError):
            JobScratch(tmp_path / "jobs").remove(bad)

    def test_orphans_are_public_folders_whose_job_row_is_gone(self, tmp_path, control_db_url):
        db = ControlDB(control_db_url)
        JobRepo(db).create(PUBLIC, runner="modal_gpu", owner_id="user_ann")
        root = tmp_path / "jobs"
        for job_id in [PUBLIC, PURGED, OTHER_PURGED, *OWNER_RUNS]:
            folder(root, job_id)
        assert JobScratch(root).remove_orphans(db) == sorted([PURGED, OTHER_PURGED])
        assert sorted(p.name for p in root.iterdir()) == sorted([PUBLIC, *OWNER_RUNS])

    def test_no_volume_folder_is_nothing_to_do(self, tmp_path, control_db_url):
        assert JobScratch(tmp_path / "missing").remove_orphans(ControlDB(control_db_url)) == []
