"""spec-128 R2, R3: odd files that pass the door (right extension and size) meet the stager, which reads what they
really are. Each is staged or skipped with a plain reason; the album fails only when no file is a readable photo.

Stores are the local folder stores (R2 stands in, as in ``test_upload_stager.py``); limits are production's
(``configs/public.yaml``). The pixel budget's stager-level test uses a budget sized to its small photos so the bound
is exercised in milliseconds; the production budget (400 MP) is the same code with a bigger number.
"""
from __future__ import annotations

import io
import threading
import time

import pytest
from PIL import Image

from sim_bench.public_api.limits import load_limits
from sim_bench.serving.pixel_budget import PixelBudget
from sim_bench.serving.upload_stager import NoReadablePhoto, StageInputs, UploadStager
from sim_bench.storage.object_store import LocalObjectStore
from tests.serving.test_upload_stager import TAKEN, Upl, heic, jpeg, png

LIMITS = load_limits()
MAX_PIXELS = int(LIMITS.max_megapixels * 1e6)
BUDGET = int(LIMITS.staging_megapixels * 1e6)


def encoded(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, fmt, **kw)
    return buf.getvalue()


def with_offset(offset: str, taken: str = TAKEN) -> bytes:
    """A JPEG whose capture time carries a time-zone offset (EXIF OffsetTimeOriginal), as newer phones write."""
    ex = Image.Exif()
    ex.get_ifd(0x8769)[0x9003] = taken
    ex.get_ifd(0x8769)[0x9011] = offset
    return encoded(Image.new("RGB", (1600, 1200), (30, 60, 90)), "JPEG", exif=ex.tobytes())


def stager(upl: Upl, views=None) -> UploadStager:
    return UploadStager(upl.store, upl.inputs, view_edge=LIMITS.view_edge, views=views, max_pixels=MAX_PIXELS,
                        budget_pixels=BUDGET)


def stage(upl: Upl, views=None):
    return stager(upl, views).calc(StageInputs(upl.job_id, upl.files))


GOOD = jpeg()
ODD_CONTENT = {
    # name: (bytes, staged?, reason the skip gives)
    "random_bytes.jpg": (bytes(range(256)) * 40, False, "not a readable photo"),
    "truncated.jpg": (GOOD[: len(GOOD) // 3], False, "not a readable photo"),
    "document.jpg": (b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n" * 50, False, "not a readable photo"),
    "movie.heic": (b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 4000, False,
                   "not a readable photo"),
    "page.jpg": (b"<html><script>alert(1)</script></html>" * 20, False, "not a readable photo"),
    "real.heic": (heic(), True, None),
    "plain.png": (png(), True, None),
    "photo.webp": (encoded(Image.new("RGB", (1400, 1000), (200, 10, 10)), "WEBP"), True, None),
    "print_cmyk.jpg": (encoded(Image.new("CMYK", (1200, 900), (0, 80, 160, 20)), "JPEG"), True, None),
    "transparent.png": (encoded(Image.new("RGBA", (900, 900), (0, 255, 0, 90)), "PNG"), True, None),
    "deep_16bit.png": (encoded(Image.new("I;16", (800, 600), 30000), "PNG"), True, None),
    "actually_gif.png": (encoded(Image.new("P", (640, 480), 3), "GIF"), False, "not a readable photo"),
    "actually_tiff.jpg": (encoded(Image.new("RGB", (640, 480), 3), "TIFF"), False, "not a readable photo"),
    "actually_psd.png": (b"8BPS\x00\x01" + b"\x00" * 2000, False, "not a readable photo"),
    "png_named.jpg": (png(900, 700), True, None),
    "no_exif.jpg": (jpeg(exif=False), True, None),
    "zone_plus2.jpg": (with_offset("+02:00"), True, None),
    "zone_minus5.jpg": (with_offset("-05:00", "2026:07:14 03:31:05"), True, None),
}


class ut_OddContent:
    @pytest.mark.parametrize("name", sorted(ODD_CONTENT))
    def test_each_odd_file_is_staged_or_skipped_with_a_reason(self, tmp_path, name):
        data, staged, why = ODD_CONTENT[name]
        res = stage(Upl(tmp_path).add("anchor.jpg", jpeg(colour=(1, 2, 3))).add(name, data))
        names = set(res.originals.values())
        assert "anchor.jpg" in names                          # one odd file never sinks the rest
        if staged:
            assert name in names and not res.skipped, res.skipped
        else:
            assert name not in names
            assert [(n, w.split(" (")[0]) for n, w in res.skipped] == [(name, why)]

    def test_the_whole_odd_set_at_once_stages_every_readable_one(self, tmp_path):
        upl = Upl(tmp_path)
        for name, (data, _, _) in sorted(ODD_CONTENT.items()):
            upl.add(name, data)
        upl.add("again.jpg", ODD_CONTENT["no_exif.jpg"][0])      # the same photo under another name
        views = LocalObjectStore(tmp_path / "jobs")
        res = stage(upl, views=views)
        expect = {n for n, (_, ok, _) in ODD_CONTENT.items() if ok}
        assert set(res.originals.values()) == expect
        skipped = dict(res.skipped)
        assert skipped["again.jpg"] == "the same photo is in the upload twice"
        assert len(skipped) == len(ODD_CONTENT) - len(expect) + 1
        assert res.n_views == len(expect)                         # a view copy for every staged photo

    def test_time_zones_and_missing_dates_keep_what_the_camera_wrote(self, tmp_path):
        upl = Upl(tmp_path).add("zone_plus2.jpg", ODD_CONTENT["zone_plus2.jpg"][0]) \
            .add("no_exif.jpg", ODD_CONTENT["no_exif.jpg"][0])
        res = stage(upl)
        by_name = {v: k for k, v in res.originals.items()}
        with Image.open(upl.inputs.path(by_name["zone_plus2.jpg"])) as im:
            assert im.getexif().get_ifd(0x8769).get(0x9003) == TAKEN
        with Image.open(upl.inputs.path(by_name["no_exif.jpg"])) as im:
            assert im.getexif().get_ifd(0x8769).get(0x9003) is None

    def test_only_unreadable_files_fail_the_album_with_its_reason(self, tmp_path):
        upl = Upl(tmp_path).add("a.jpg", ODD_CONTENT["document.jpg"][0]).add("b.jpg", b"\xff\xd8\xff" + b"0" * 99)
        with pytest.raises(NoReadablePhoto):
            stage(upl)


class ut_PixelBudget:
    def test_a_photo_over_the_limit_is_skipped_as_too_many_pixels_before_its_decode(self, tmp_path):
        side = int((MAX_PIXELS + 2_000_000) ** 0.5)               # just past production's 180 MP
        giant = encoded(Image.new("1", (side, side), 0), "PNG")   # a few hundred kB: it passes the 25 MB door
        assert len(giant) < LIMITS.max_file_mb * 1024 * 1024
        res = stage(Upl(tmp_path).add("ok.jpg", jpeg()).add("giant.png", giant))
        assert [n for n, _ in res.skipped] == ["giant.png"]
        assert res.skipped[0][1].startswith("too many pixels (")

    def test_pil_bomb_refusal_reads_as_too_many_pixels(self, tmp_path, monkeypatch):
        monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100_000)    # PIL refuses > 200,000 px at open
        up = Upl(tmp_path).add("ok.jpg", jpeg(300, 200)).add("big.png", png(600, 400))
        res = UploadStager(up.store, up.inputs, view_edge=LIMITS.view_edge).calc(StageInputs(up.job_id, up.files))
        assert [n for n, _ in res.skipped] == ["big.png"] and res.skipped[0][1].startswith("too many pixels")

    def test_read_workers_never_hold_more_than_the_budget(self, tmp_path):
        upl = Upl(tmp_path)
        for i in range(12):
            upl.add(f"p{i}.jpg", jpeg(1000, 1000, colour=(20 * i, 255 - 20 * i, 90)))
        s = UploadStager(upl.store, upl.inputs, view_edge=LIMITS.view_edge, read_workers=4,
                         budget_pixels=2_500_000)                  # room for 2 of these 1 MP photos, not 3
        res = s.calc(StageInputs(upl.job_id, upl.files))
        assert len(res.keys) == 12
        assert 1_000_000 <= s.budget.peak <= 2_500_000

    def test_the_budget_bounds_concurrent_holders_and_lets_a_giant_run_alone(self):
        budget, seen, lock = PixelBudget(10), [], threading.Lock()

        def work(pixels):
            with budget.hold(pixels):
                with lock:
                    seen.append(budget.held)
                time.sleep(0.02)

        threads = [threading.Thread(target=work, args=(p,)) for p in (4, 4, 4, 4, 25, 4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)
        assert len(seen) == 6 and budget.held == 0
        assert all(h <= 10 or h == 25 for h in seen)              # the giant (25 > 10) ran with nothing else
        assert budget.peak in (8, 25)
