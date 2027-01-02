"""spec-120 R10: an upload's originals in R2 -> 768 px inputs with EXIF, then the GPU run is started.

Real image bytes made with PIL (JPEG with EXIF date + GPS, PNG, HEIC), the local folder store standing in for R2.
"""
from __future__ import annotations

import io
import re
from datetime import datetime, timezone

import pytest
from PIL import Image

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import NO_READABLE_PHOTO, STAGE_UPLOAD, JobRepo
from sim_bench.control.models import Account, Upload
from sim_bench.serving.input_store import InputStore
from sim_bench.serving.staging import downsample, downsample_image, draft_for, open_photo
from sim_bench.serving.upload_stager import StageInputs, UploadStager, launch_upload_job, photo_stem
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.wording import load_wording
from sim_bench.serving.job_store import INPUTS_PREFIX
from sim_bench.storage.copy_names import CopyNames
from sim_bench.storage.object_store import MAX_QUEUED_UPLOADS, READ_WORKERS, UPLOAD_WORKERS, LocalObjectStore

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
VIEW_EDGE = load_limits().view_edge                       # production config: 2048
WORDING = load_wording()                                  # production words: configs/wording/en.yaml
TAKEN = "2026:07:14 10:31:05"


def jpeg(w=2000, h=1500, colour=(200, 120, 40), exif=True, orientation=None) -> bytes:
    img = Image.new("RGB", (w, h), colour)
    buf = io.BytesIO()
    if exif:
        ex = Image.Exif()
        ex[0x0132] = TAKEN                                   # DateTime
        ex.get_ifd(0x8769)[0x9003] = TAKEN                   # DateTimeOriginal (the capture time cameras write)
        ex.get_ifd(0x8825)[2] = (48.0, 8.0, 30.0)            # GPS latitude
        if orientation:
            ex[274] = orientation
        img.save(buf, "JPEG", quality=90, exif=ex.tobytes())
    else:
        img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def png(w=1200, h=1600) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (10, 200, 90)).save(buf, "PNG")
    return buf.getvalue()


def heic(w=1600, h=1200, exif=None) -> bytes:
    from pillow_heif import from_pillow
    buf = io.BytesIO()
    img = Image.new("RGB", (w, h), (90, 30, 200))
    if exif is not None:
        img.info["exif"] = exif
    from_pillow(img).save(buf, format="HEIF")
    return buf.getvalue()


def camera_exif() -> bytes:
    """Orientation 6, capture time and a GPS block, as a phone writes them."""
    ex = Image.Exif()
    ex[274] = 6
    ex[0x0132] = TAKEN
    ex.get_ifd(0x8769)[0x9003] = TAKEN
    ex.get_ifd(0x8825)[2] = (48.0, 8.0, 30.0)
    return ex.tobytes()


def view_of(res, job_id: str, stem: str) -> str:
    """The store key of photo ``stem``'s view copy: named by ``CopyNames`` (spec-128 R11), never the file name."""
    key = next(k for k in res.keys if k.split("/")[1].rsplit(".", 1)[0] == stem)
    return f"{job_id}/" + CopyNames(job_id, {stem: INPUTS_PREFIX + key}).key("view", stem)


def only_view(views, job_id: str) -> str:
    """The one view copy of a one-photo job; its name holds no file name (spec-128 R11)."""
    (key,) = views.list(f"{job_id}/view/")
    assert re.fullmatch(rf"{job_id}/view/[0-9a-f]{{32}}\.jpg", key), key
    return key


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

    def stage(self, views=None):
        stager = UploadStager(self.store, self.inputs, view_edge=VIEW_EDGE, views=views)
        return stager.calc(StageInputs(self.job_id, self.files))


class _SlowStore(LocalObjectStore):
    """The job store, where a PUT takes 30 ms (R2 from far away); counts the PUTs in flight at once."""

    def __init__(self, root):
        import threading
        super().__init__(root)
        self.now = self.max_at_once = 0
        self._lock = threading.Lock()

    def put(self, key, data):
        import time
        with self._lock:
            self.now += 1
            self.max_at_once = max(self.max_at_once, self.now)
        time.sleep(0.03)
        super().put(key, data)
        with self._lock:
            self.now -= 1


class _FailingStore(LocalObjectStore):
    """The job store, where every second PUT fails as an R2 outage would."""

    def __init__(self, root):
        super().__init__(root)
        self.n = 0

    def put(self, key, data):
        self.n += 1
        if self.n % 2 == 0:
            raise ConnectionError("R2 answered 503")
        super().put(key, data)


def _no_gps_kept_rest(img, orientation=6):
    ex = img.getexif()
    assert 0x8825 not in ex and dict(ex.get_ifd(0x8825)) == {}, "the location must be removed"
    assert ex[274] == orientation and ex[0x0132] == TAKEN and ex.get_ifd(0x8769)[0x9003] == TAKEN


class ut_ViewCopies:
    """spec-120 R10 (W6a): a 2048 px copy for the full view, made at staging from the same decode."""

    def test_view_copy_is_2048_px_without_gps(self, tmp_path):
        views = LocalObjectStore(tmp_path / "jobs")
        up = (Upl(tmp_path).add("IMG_4412.jpg", jpeg(4000, 3000, orientation=6)).add("small.jpg", jpeg(800, 600))
              .add("phone.HEIC", heic(3000, 4000, exif=camera_exif())))
        res = up.stage(views=views)
        assert res.n_views == 3 and sorted(views.list("up-1/view/")) == sorted(
            view_of(res, "up-1", s) for s in ("IMG_4412", "phone", "small"))
        with Image.open(io.BytesIO(views.get(view_of(res, "up-1", "IMG_4412")))) as img:
            assert img.format == "JPEG" and img.size == (2048, 1536)       # stored size; Orientation 6 kept
            _no_gps_kept_rest(img)
        with Image.open(io.BytesIO(views.get(view_of(res, "up-1", "small")))) as img:
            assert img.size == (800, 600)                                   # never enlarged
        with Image.open(io.BytesIO(views.get(view_of(res, "up-1", "phone")))) as img:
            assert img.size == (1536, 2048)
            # HEIC: pillow-heif hands the pixels over already turned and reports Orientation 1 (the turn lives in
            # the HEIF container), so the copy is upright with Orientation 1, exactly like its 768 px input
            _no_gps_kept_rest(img, orientation=1)
        with Image.open(up.inputs.path(res.keys[0])) as img:               # the 768 px input keeps its GPS
            assert max(img.size) == 768 and img.getexif().get_ifd(0x8825)[2] == (48.0, 8.0, 30.0)

    def test_the_768_px_input_is_unchanged_by_view_copies(self, tmp_path):
        data = jpeg(4000, 3000, orientation=6)
        (tmp_path / "a.jpg").write_bytes(data)
        res = Upl(tmp_path).add("a.jpg", data).stage(views=LocalObjectStore(tmp_path / "jobs"))
        assert Upl(tmp_path).inputs.path(res.keys[0]).read_bytes() == downsample(tmp_path / "a.jpg")

    def test_a_photo_staged_before_still_gets_its_view_copy(self, tmp_path):
        data = jpeg()
        Upl(tmp_path, "up-1").add("a.jpg", data).stage()
        views = LocalObjectStore(tmp_path / "jobs")
        res = Upl(tmp_path, "up-2").add("a.jpg", data).stage(views=views)
        assert res.n_new == 0 and views.list("up-2/view/") == [view_of(res, "up-2", "a")]      # each job owns its copies

    def test_view_copies_use_the_de_duplicated_photo_id(self, tmp_path):
        views = LocalObjectStore(tmp_path / "jobs")
        up = Upl(tmp_path).add("IMG_0001.jpg", jpeg(colour=(1, 2, 3))).add("IMG_0001.jpg", jpeg(colour=(200, 2, 3)))
        res = up.add("bad.jpg", b"not a photo").stage(views=views)
        assert sorted(views.list("up-1/view/")) == sorted(view_of(res, "up-1", s) for s in ("IMG_0001", "IMG_0001_2"))

    def test_an_uploaded_name_that_looks_de_duplicated_never_collides(self, tmp_path):
        """RULE-4: IMG_0001 three times beside an uploaded IMG_0001_2: four photo ids, four view copies."""
        views = LocalObjectStore(tmp_path / "jobs")
        up = Upl(tmp_path)
        for colour in ((1, 2, 3), (9, 2, 3), (90, 2, 3)):
            up.add("IMG_0001.jpg", jpeg(colour=colour))
        res = up.add("IMG_0001_2.jpg", jpeg(colour=(200, 2, 3))).stage(views=views)
        ids = [k.split("/")[1] for k in res.keys]
        assert ids == ["IMG_0001.jpg", "IMG_0001_2.jpg", "IMG_0001_3.jpg", "IMG_0001_2_2.jpg"]
        assert len(views.list("up-1/view/")) == 4 and res.n_views == 4

    def test_a_skipped_file_does_not_use_up_a_name(self, tmp_path):
        res = (Upl(tmp_path).add("IMG_0001.jpg", b"not a photo").add("IMG_0001.jpg", jpeg())).stage()
        assert [k.split("/")[1] for k in res.keys] == ["IMG_0001.jpg"]

    def test_queued_view_copies_are_capped(self, tmp_path):
        """HYG-2: with R2 slow, at most ``max_queued`` view copies wait (their bytes are held in memory)."""
        views = _SlowStore(tmp_path / "jobs")
        up = Upl(tmp_path)
        for i in range(12):
            up.add(f"p{i}.jpg", jpeg(400, 300, colour=(i * 20, 1, 1)))
        stager = UploadStager(up.store, up.inputs, view_edge=VIEW_EDGE, views=views, max_queued=3)
        res = stager.calc(StageInputs(up.job_id, up.files))
        assert res.n_views == 12 and len(views.list("up-1/view/")) == 12
        assert 1 < views.max_at_once <= 3, views.max_at_once
        assert MAX_QUEUED_UPLOADS == 4 * UPLOAD_WORKERS

    def test_a_damaged_exif_costs_only_the_exif(self, tmp_path, monkeypatch, caplog):
        """RULE-5: GPS cannot be stripped -> the view copy has no EXIF at all (never the location), the photo and
        its 768 px input stay."""
        def broken(self):
            raise SyntaxError("bad EXIF")
        views = LocalObjectStore(tmp_path / "jobs")
        up = Upl(tmp_path).add("a.jpg", jpeg(orientation=6))
        monkeypatch.setattr(Image.Image, "getexif", broken)
        with caplog.at_level("WARNING", logger="sim_bench.serving.staging"):
            res = up.stage(views=views)
        monkeypatch.undo()
        assert len(res.keys) == 1 and res.skipped == [] and res.n_views == 1
        with Image.open(io.BytesIO(views.get(only_view(views, "up-1")))) as img:
            assert "exif" not in img.info
        with Image.open(up.inputs.path(res.keys[0])) as img:
            assert img.getexif().get_ifd(0x8825)[2] == (48.0, 8.0, 30.0)      # the input keeps its EXIF
        assert "copy written without EXIF" in caplog.text

    def test_an_exif_that_reads_but_cannot_be_rewritten_gives_an_upright_copy(self, tmp_path, monkeypatch):
        """RULE2-7: the Orientation still reads, so the copy without EXIF is turned upright (6: 4000x3000 stored ->
        1536x2048 shown)."""
        def broken(self, *a, **k):
            raise ValueError("cannot write this EXIF")
        views = LocalObjectStore(tmp_path / "jobs")
        up = Upl(tmp_path).add("a.jpg", jpeg(4000, 3000, orientation=6))
        monkeypatch.setattr(Image.Exif, "tobytes", broken)
        res = up.stage(views=views)
        monkeypatch.undo()
        assert res.n_views == 1 and res.skipped == []
        with Image.open(io.BytesIO(views.get(only_view(views, "up-1")))) as img:
            assert img.size == (1536, 2048) and "exif" not in img.info

    def test_no_view_store_writes_none(self, tmp_path):
        res = Upl(tmp_path).add("a.jpg", jpeg()).stage()
        assert res.n_views == 0 and not (tmp_path / "jobs").exists()

    def test_a_view_copy_write_error_fails_the_job(self, tmp_path, control_db_url):
        db = ControlDB(control_db_url)
        with db.session() as s:
            s.add(Account(id="user_1", email="ann@example.com", created_at=NOW))
        up = Upl(tmp_path).add("a.jpg", jpeg()).add("b.jpg", jpeg(colour=(9, 9, 9)))
        ut_LaunchUploadJob()._queue(db, up)
        started = []
        stager = UploadStager(up.store, up.inputs, view_edge=VIEW_EDGE, views=_FailingStore(tmp_path / "jobs"))
        with pytest.raises(ConnectionError):
            launch_upload_job(db, stager, up.job_id, start=lambda *a: started.append(a) or "fc-gpu-1")
        job = JobRepo(db).get(up.job_id)
        assert started == [], "the GPU run must not start without every view copy"
        assert job.status == "failed" and job.failed_step == STAGE_UPLOAD
        assert job.error.startswith("preparing the photos failed")          # the stored text: logs and database
        shown = WORDING.error(job.failed_step)                                 # what the website gets (RULE-1)
        assert shown == "We could not prepare your photos. Please try again." and "R2" not in shown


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

    def test_skipped_files_are_logged_as_counts_never_names(self, tmp_path, caplog):
        """TODO G7: photo file names never reach the logs; the count and the reasons do."""
        up = Upl(tmp_path).add("good.jpg", jpeg()).add("holiday_secret.jpg", b"MZ\x90\x00 exe").add(
            "beach_kids.jpg", jpeg()[:200])
        with caplog.at_level("INFO", logger="sim_bench"):
            up.stage()
        assert "holiday_secret" not in caplog.text and "beach_kids" not in caplog.text
        assert "skipped 2 of 3 files" in caplog.text and "not a readable photo" in caplog.text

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


class _TimedStore(LocalObjectStore):
    """The R2 ``uploads/`` store where a GET takes longer for earlier files (a later one finishes first); counts the
    GETs in flight at once."""

    def __init__(self, root, delays):
        import threading
        super().__init__(root)
        self.delays, self.now, self.max_at_once = delays, 0, 0
        self._lock = threading.Lock()

    def get(self, key):
        import time
        with self._lock:
            self.now += 1
            self.max_at_once = max(self.max_at_once, self.now)
        time.sleep(self.delays.get(key.rsplit("/", 1)[1], 0))
        try:
            return super().get(key)
        finally:
            with self._lock:
                self.now -= 1


def textured_jpeg(w, h, orientation=6) -> bytes:
    """A photo-like JPEG (a gradient with noise, not one colour) with capture time, GPS and Orientation."""
    from PIL import ImageFilter
    texture = Image.effect_noise((w, h), 40).filter(ImageFilter.GaussianBlur(2))      # detail, not pure noise
    base = Image.merge("RGB", [Image.linear_gradient("L").resize((w, h)), texture,
                               Image.radial_gradient("L").resize((w, h))])
    ex = Image.Exif()
    ex[274] = orientation
    ex[0x0132] = TAKEN
    ex.get_ifd(0x8769)[0x9003] = TAKEN
    ex.get_ifd(0x8825)[2] = (48.0, 8.0, 30.0)
    buf = io.BytesIO()
    base.save(buf, "JPEG", quality=90, exif=ex.tobytes())
    return buf.getvalue()


def _one_decode(data: bytes, edge: int, drop_gps: bool = False) -> bytes:
    """The staged copy as the path before SIGHTING-172 made it: one full decode, then the resize."""
    with open_photo(data) as img:
        return downsample_image(img, edge, drop_gps=drop_gps)


class ut_FasterStaging:
    """SIGHTING-172: originals read in parallel, a photo staged before decoded smaller for its view copy; the staged
    output is what one full decode per photo gave (size, orientation, capture time; the 768 px input byte for byte)."""

    @pytest.mark.parametrize("make", [lambda: textured_jpeg(5000, 3750), lambda: heic(3000, 4000,
                                                                                       exif=camera_exif())])
    def test_a_new_photo_gets_the_same_bytes_as_one_full_decode(self, tmp_path, make):
        data = make()
        views = LocalObjectStore(tmp_path / "jobs")
        res = Upl(tmp_path).add("a.jpg", data).stage(views=views)
        assert up_input(tmp_path, res).read_bytes() == _one_decode(data, 768)
        assert views.get(only_view(views, "up-1")) == _one_decode(data, VIEW_EDGE, drop_gps=True)

    def test_a_big_jpeg_staged_before_gets_the_same_view_copy_from_a_smaller_decode(self, tmp_path):
        data = textured_jpeg(5000, 3750)
        Upl(tmp_path, "up-1").add("a.jpg", data).stage()
        views = LocalObjectStore(tmp_path / "jobs")
        res = Upl(tmp_path, "up-2").add("a.jpg", data).stage(views=views)
        assert res.n_new == 0 and res.sizes == {res.keys[0]: [5000, 3750]}
        old = Image.open(io.BytesIO(_one_decode(data, VIEW_EDGE, drop_gps=True)))
        with Image.open(io.BytesIO(views.get(only_view(views, "up-2")))) as new:
            assert new.size == old.size == (2048, 1536)
            _no_gps_kept_rest(new)                              # Orientation 6, capture time kept, no location
            assert dict(new.getexif()) == dict(old.getexif())
            diff = [abs(a - b) for a, b in zip(new.convert("L").getdata(), old.convert("L").getdata())]
        assert sum(diff) / len(diff) < 2.0, "the smaller decode changes pixels only slightly"

    def test_the_smaller_decode_is_used_only_for_jpegs_it_can_shrink(self, tmp_path):
        with open_photo(textured_jpeg(5000, 3750)) as img:
            assert draft_for(img, VIEW_EDGE) == (5000, 3750)
            img.load()
            assert img.size == (2500, 1875)                     # decoded at 1/2: still >= 2048 x 1536
        with open_photo(textured_jpeg(4000, 3000)) as img:     # 1/2 would be 2000 < 2048: full decode
            draft_for(img, VIEW_EDGE)
            img.load()
            assert img.size == (4000, 3000)
        with open_photo(png(3000, 4000)) as img:
            draft_for(img, VIEW_EDGE)
            img.load()
            assert img.size == (3000, 4000)

    def test_a_heic_staged_before_gets_the_same_view_copy(self, tmp_path):
        data = heic(3000, 4000, exif=camera_exif())
        Upl(tmp_path, "up-1").add("a.heic", data).stage()
        views = LocalObjectStore(tmp_path / "jobs")
        Upl(tmp_path, "up-2").add("a.heic", data).stage(views=views)
        assert views.get(only_view(views, "up-2")) == _one_decode(data, VIEW_EDGE, drop_gps=True)

    def test_a_smaller_decode_without_exif_is_still_turned_upright(self, tmp_path, monkeypatch):
        """RULE2-7 on the reduced decode: the turn swaps the copy's size as well."""
        def broken(self, *a, **k):
            raise ValueError("cannot write this EXIF")
        data = textured_jpeg(5000, 3750)
        Upl(tmp_path, "up-1").add("a.jpg", data).stage()
        views = LocalObjectStore(tmp_path / "jobs")
        monkeypatch.setattr(Image.Exif, "tobytes", broken)
        Upl(tmp_path, "up-2").add("a.jpg", data).stage(views=views)
        monkeypatch.undo()
        with Image.open(io.BytesIO(views.get(only_view(views, "up-2")))) as img:
            assert img.size == (1536, 2048) and "exif" not in img.info

    def test_reads_run_in_parallel_and_results_keep_the_upload_order(self, tmp_path):
        up = Upl(tmp_path)
        for i in range(10):
            up.add(f"p{i}.jpg", jpeg(400, 300, colour=(i * 20, 1, 1)))
        up.store = _TimedStore(tmp_path / "uploads", {f["key"]: 0.05 * (10 - i) for i, f in enumerate(up.files)})
        stager = UploadStager(up.store, up.inputs, view_edge=VIEW_EDGE, views=LocalObjectStore(tmp_path / "jobs"),
                              read_workers=3)
        res = stager.calc(StageInputs(up.job_id, up.files))
        assert [k.split("/")[1] for k in res.keys] == [f"p{i}.jpg" for i in range(10)]
        assert list(res.originals.values()) == [f"p{i}.jpg" for i in range(10)]
        assert 1 < up.store.max_at_once <= 3, up.store.max_at_once
        assert READ_WORKERS >= 2

    def test_a_renamed_photo_whose_first_name_was_staged_still_gets_its_input(self, tmp_path):
        """A read worker checks the input store under the file's own name; a second IMG_0001 becomes IMG_0001_2,
        and its 768 px input is made even though IMG_0001 of the same bytes was staged before."""
        a, b = jpeg(colour=(1, 2, 3)), jpeg(colour=(200, 2, 3))
        Upl(tmp_path, "up-1").add("IMG_0001.jpg", b).stage()
        res = Upl(tmp_path, "up-2").add("IMG_0001.jpg", a).add("IMG_0001.jpg", b).stage()
        assert [k.split("/")[1] for k in res.keys] == ["IMG_0001.jpg", "IMG_0001_2.jpg"] and res.n_new == 2
        assert InputStore(tmp_path / "inputs").path(res.keys[1]).read_bytes() == _one_decode(b, 768)

    def test_a_missing_original_among_parallel_reads_is_skipped(self, tmp_path):
        up = Upl(tmp_path).add("a.jpg", jpeg()).add("b.jpg", jpeg(colour=(9, 9, 9)))
        up.files.insert(1, {"name": "gone.jpg", "key": "9999.jpg", "size": 1, "content_type": "image/jpeg"})
        res = up.stage()
        assert len(res.keys) == 2 and res.skipped == [("gone.jpg", "not in the upload")]


def up_input(tmp_path, res):
    return InputStore(tmp_path / "inputs").path(res.keys[0])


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
        call = launch_upload_job(db, UploadStager(up.store, up.inputs, view_edge=VIEW_EDGE), up.job_id,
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
            launch_upload_job(db, UploadStager(up.store, up.inputs, view_edge=VIEW_EDGE), up.job_id,
                              start=lambda *a: "never")
        job = JobRepo(db).get(up.job_id)
        assert job.status == "failed" and job.failed_step == NO_READABLE_PHOTO
        assert job.error == "preparing the photos failed: none of the uploaded files is a readable photo"
        assert WORDING.error(job.failed_step) == "None of the uploaded files is a photo we can read."

    def test_a_job_not_being_staged_is_left_alone(self, db, tmp_path):
        up = Upl(tmp_path).add("a.jpg", jpeg())
        self._queue(db, up)
        JobRepo(db).fail(up.job_id, "cancelled by owner")
        with pytest.raises(ValueError, match="not waiting to be staged"):
            launch_upload_job(db, UploadStager(up.store, up.inputs, view_edge=VIEW_EDGE), up.job_id,
                              start=lambda *a: "never")
        assert JobRepo(db).get(up.job_id).error == "cancelled by owner"
