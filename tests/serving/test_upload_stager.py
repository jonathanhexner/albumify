"""spec-120 R10: an upload's originals in R2 -> 768 px inputs with EXIF, then the GPU run is started.

Real image bytes made with PIL (JPEG with EXIF date + GPS, PNG, HEIC), the local folder store standing in for R2.
"""
from __future__ import annotations

import io
from datetime import datetime, timezone

import pytest
from PIL import Image

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.control.models import Account, Upload
from sim_bench.serving.input_store import InputStore
from sim_bench.serving.staging import downsample
from sim_bench.serving.upload_stager import StageInputs, UploadStager, launch_upload_job, photo_stem
from sim_bench.storage.object_store import LocalObjectStore

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
TAKEN = "2026:07:14 10:31:05"


def jpeg(w=2000, h=1500, colour=(200, 120, 40), exif=True) -> bytes:
    img = Image.new("RGB", (w, h), colour)
    buf = io.BytesIO()
    if exif:
        ex = Image.Exif()
        ex[0x0132] = TAKEN                                   # DateTime
        ex.get_ifd(0x8825)[2] = (48.0, 8.0, 30.0)            # GPS latitude
        img.save(buf, "JPEG", quality=90, exif=ex.tobytes())
    else:
        img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def png(w=1200, h=1600) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (10, 200, 90)).save(buf, "PNG")
    return buf.getvalue()


def heic(w=1600, h=1200) -> bytes:
    from pillow_heif import from_pillow
    buf = io.BytesIO()
    from_pillow(Image.new("RGB", (w, h), (90, 30, 200))).save(buf, format="HEIF")
    return buf.getvalue()


class Upl:
    """The R2 ``uploads/`` store with one upload in it."""

    def __init__(self, tmp_path, job_id="up-1"):
        self.store = LocalObjectStore(tmp_path / "uploads")
        self.inputs = InputStore(tmp_path / "inputs")
        self.job_id, self.files = job_id, []

    def add(self, name, data):
        key = f"{len(self.files):04d}{name[name.rfind('.'):].lower() if '.' in name else ''}"
        self.store.put(f"{self.job_id}/{key}", data)
        self.files.append({"name": name, "key": key, "size": len(data), "content_type": "image/jpeg"})
        return self

    def stage(self):
        return UploadStager(self.store, self.inputs).calc(StageInputs(self.job_id, self.files))


class ut_UploadStager:
    def test_originals_become_768px_inputs_with_exif(self, tmp_path):
        up = Upl(tmp_path).add("IMG_0001.jpg", jpeg()).add("scan.png", png()).add("phone.HEIC", heic())
        res = up.stage()
        assert len(res.keys) == 3 and res.n_new == 3 and res.skipped == []
        assert [k.split("/")[1] for k in res.keys] == ["IMG_0001.jpg", "scan.jpg", "phone.jpg"]
        assert res.originals == dict(zip(res.keys, ["IMG_0001.jpg", "scan.png", "phone.HEIC"]))
        assert res.sizes == dict(zip(res.keys, [[2000, 1500], [1200, 1600], [1600, 1200]]))
        with Image.open(up.inputs.path(res.keys[0])) as img:
            assert img.format == "JPEG" and max(img.size) == 768
            ex = img.getexif()
            assert ex[0x0132] == TAKEN and ex.get_ifd(0x8825)[2] == (48.0, 8.0, 30.0)
        for k in res.keys[1:]:
            with Image.open(up.inputs.path(k)) as img:
                assert img.format == "JPEG" and max(img.size) == 768
        assert res.manifest == {"inputs": res.keys, "originals": res.originals, "sizes": res.sizes}

    def test_same_bytes_as_a_folder_run(self, tmp_path):
        """An uploaded photo gets the same staged bytes as the same file staged from a folder."""
        data = jpeg()
        (tmp_path / "a.jpg").write_bytes(data)
        res = Upl(tmp_path).add("a.jpg", data).stage()
        assert Upl(tmp_path).inputs.path(res.keys[0]).read_bytes() == downsample(tmp_path / "a.jpg")
        assert res.keys[0] == InputStore(tmp_path / "x").key_for(tmp_path / "a.jpg")

    def test_a_photo_staged_before_is_not_redone(self, tmp_path):
        data = jpeg()
        Upl(tmp_path, "up-1").add("a.jpg", data).stage()
        res = Upl(tmp_path, "up-2").add("a.jpg", data).stage()
        assert res.n_new == 0 and len(res.keys) == 1

    def test_unreadable_files_are_skipped_not_fatal(self, tmp_path):
        up = Upl(tmp_path).add("good.jpg", jpeg()).add("fake.jpg", b"MZ\x90\x00 this is an exe").add(
            "cut.jpg", jpeg()[:200])
        res = up.stage()
        assert len(res.keys) == 1
        assert [n for n, _ in res.skipped] == ["fake.jpg", "cut.jpg"]
        assert all("not a readable photo" in why for _, why in res.skipped)

    def test_nothing_readable_is_an_error(self, tmp_path):
        with pytest.raises(ValueError, match="none of the uploaded files"):
            Upl(tmp_path).add("fake.jpg", b"not a photo").stage()

    def test_same_names_get_unique_ids_and_same_content_is_staged_once(self, tmp_path):
        a, b = jpeg(colour=(1, 2, 3)), jpeg(colour=(200, 2, 3))
        res = Upl(tmp_path).add("IMG_0001.jpg", a).add("IMG_0001.jpg", b).add("copy.jpg", a).stage()
        assert [k.split("/")[1] for k in res.keys] == ["IMG_0001.jpg", "IMG_0001_2.jpg"]
        assert res.skipped == [("copy.jpg", "the same photo is in the upload twice")]

    @pytest.mark.parametrize("name,stem", [("IMG_0001.JPG", "IMG_0001"), ("..\\..\\x.jpg", "x"),
                                           ("a/b/c.jpg", "c"), ("Trip day 1 (א).heic", "Trip day 1 (א)"),
                                           ("we/ird:*?.jpg", "ird_"), (".jpg", "jpg"), ("...", "photo")])
    def test_photo_ids_are_safe(self, name, stem):
        assert photo_stem(name) == stem
        InputStore("x").path(f"{'0' * 16}/{photo_stem(name)}.jpg")       # a valid input key


class ut_LaunchUploadJob:
    @pytest.fixture
    def db(self, control_db_url):
        db = ControlDB(control_db_url)
        with db.session() as s:
            s.add(Account(id="user_1", email="ann@example.com", created_at=NOW))
        return db

    def _queue(self, db, up: Upl):
        with db.session() as s:
            s.add(Upload(id=up.job_id, account_id="user_1", files=up.files, n_photos=len(up.files),
                         total_bytes=sum(f["size"] for f in up.files), runner="modal_gpu", created_at=NOW,
                         completed_at=NOW))
        repo = JobRepo(db)
        repo.create(up.job_id, runner="modal_gpu", owner_id="user_1", n_inputs=len(up.files))
        repo.transition(up.job_id, "staging")             # what the dispatcher's claim does

    def test_stages_marks_running_and_starts_the_gpu_run(self, db, tmp_path):
        up = Upl(tmp_path).add("a.jpg", jpeg()).add("b.jpg", jpeg(colour=(9, 9, 9))).add("bad.jpg", b"x")
        self._queue(db, up)
        started, used = [], []
        call = launch_upload_job(db, UploadStager(up.store, up.inputs), up.job_id,
                                 start=lambda *a: started.append(a) or "fc-gpu-1",
                                 mark_used=lambda j, k: used.append((j, k)))
        job = JobRepo(db).get(up.job_id)
        assert call == "fc-gpu-1" and job.call_id == "fc-gpu-1"
        assert job.status == "running" and job.n_inputs == 2
        job_id, keys, spec, manifest, pipeline = started[0]
        assert job_id == up.job_id and len(keys) == 2 and spec is None and pipeline == "default"
        assert manifest["originals"][keys[0]] == "a.jpg" and manifest["sizes"][keys[0]] == [2000, 1500]
        assert used == [(up.job_id, keys)]
        events = [e.message for e in JobRepo(db).events(up.job_id)]
        assert any("staged 2 photos (2 new); skipped 1: bad.jpg" in m for m in events)

    def test_a_failure_fails_the_job_with_a_plain_reason(self, db, tmp_path):
        up = Upl(tmp_path).add("fake.jpg", b"not a photo")
        self._queue(db, up)
        with pytest.raises(ValueError):
            launch_upload_job(db, UploadStager(up.store, up.inputs), up.job_id, start=lambda *a: "never")
        job = JobRepo(db).get(up.job_id)
        assert job.status == "failed" and job.failed_step == "stage_upload"
        assert job.error == "preparing the photos failed: none of the uploaded files is a readable photo"

    def test_a_job_not_being_staged_is_left_alone(self, db, tmp_path):
        up = Upl(tmp_path).add("a.jpg", jpeg())
        self._queue(db, up)
        JobRepo(db).fail(up.job_id, "cancelled by owner")
        with pytest.raises(ValueError, match="not waiting to be staged"):
            launch_upload_job(db, UploadStager(up.store, up.inputs), up.job_id, start=lambda *a: "never")
        assert JobRepo(db).get(up.job_id).error == "cancelled by owner"
