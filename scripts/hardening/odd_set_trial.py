"""spec-128 R4: a crafted odd set through the live upload path from a probe account.

    python -m scripts.hardening.odd_set_trial --real D:/Google_Germany --n-real 20 --out D:/pytest-tmp/odd_set

1. Builds ``--out``: ``--n-real`` real photos (JPEG and HEIC from ``--real``) plus files that pass the door but are
   odd inside (random bytes, a truncated JPEG, a PDF / an HTML page / an MP4 named as photos, CMYK, 16-bit, RGBA,
   a GIF named .png, no EXIF date, two time zones, the same photo twice, three 169 MP images under the 25 MB limit
   and one 185 MP image: the staging container's memory, spec-106 AC5).
2. Door check against the live database: each file the door must refuse (empty, over 25 MB, video, PDF) is offered
   alone to ``UploadService.create``; each must be refused with its code, nothing stored.
3. Uploads the set (``scripts/public_upload_trial.upload``) and follows the job to its end: the album must succeed,
   and the job log must name every skipped file with a reason; prints the staging time.

Needs DATABASE_URL + R2_* (``$ALBUMIFY_ENV_FILE``) and the deployed Modal apps. Costs a small GPU run (~$0.05).
"""
from __future__ import annotations

import argparse
import io
import logging
import shutil
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image

logger = logging.getLogger("odd_set_trial")

PROBE = ("probe_128_odd", "probe-128-odd@albumify.invalid")
GIANT_SIDE, OVER_SIDE = 13_000, 13_600            # 169 MP (staged), 185 MP (skipped: over 180 MP)


def _enc(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, fmt, **kw)
    return buf.getvalue()


def _dated(taken: str, offset: str = "") -> bytes:
    ex = Image.Exif()
    ex.get_ifd(0x8769)[0x9003] = taken
    if offset:
        ex.get_ifd(0x8769)[0x9011] = offset
    return _enc(Image.new("RGB", (1600, 1200), (40, 90, 140)), "JPEG", exif=ex.tobytes(), quality=90)


def crafted() -> Dict[str, Tuple[bytes, str]]:
    """name -> (bytes, what must happen: 'staged' or the skip reason's start)."""
    good = _dated("2026:08:01 10:00:00")
    gradient = Image.linear_gradient("L").resize((GIANT_SIDE, GIANT_SIDE))
    giant = _enc(gradient, "PNG")
    del gradient
    over = _enc(Image.new("1", (OVER_SIDE, OVER_SIDE), 0), "PNG")
    odd = {
        "odd_random.jpg": (bytes(range(256)) * 64, "not a readable photo"),
        "odd_truncated.jpg": (good[: len(good) // 3], "not a readable photo"),
        "odd_document.jpg": (b"%PDF-1.4\n" + b"0" * 5000, "not a readable photo"),
        "odd_page.jpg": (b"<html><script>alert(1)</script></html>" * 50, "not a readable photo"),
        "odd_movie.heic": (b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 9000,
                           "not a readable photo"),
        "odd_cmyk.jpg": (_enc(Image.new("CMYK", (1400, 1000), (0, 80, 160, 20)), "JPEG"), "staged"),
        "odd_16bit.png": (_enc(Image.new("I;16", (1000, 800), 30000), "PNG"), "staged"),
        "odd_rgba.png": (_enc(Image.new("RGBA", (1000, 1000), (0, 255, 0, 90)), "PNG"), "staged"),
        "odd_gif_named.png": (_enc(Image.new("P", (800, 600), 3), "GIF"), "not a readable photo"),
        "odd_tiff_named.jpg": (_enc(Image.new("RGB", (800, 600), 3), "TIFF"), "not a readable photo"),
        "odd_no_exif.jpg": (_enc(Image.new("RGB", (1500, 1000), (200, 200, 20)), "JPEG"), "staged"),
        "odd_zone_plus2.jpg": (_dated("2026:08:01 12:00:00", "+02:00"), "staged"),
        "odd_zone_minus5.jpg": (_dated("2026:08:01 05:00:00", "-05:00"), "staged"),
        "odd_dup_a.jpg": (good, "staged"),
        "odd_dup_b.jpg": (good, "the same photo is in the upload twice"),
        "odd_over_180mp.png": (over, "too many pixels"),
    }
    for i in range(3):                                   # three giants: at most two decode at once (400 MP)
        odd[f"odd_giant_{i}.png"] = (giant if i == 0 else _enc(Image.open(io.BytesIO(giant)).rotate(90 * i),
                                                                "PNG"), "staged")
    return odd


DOOR = {                                                 # file -> the code the door answers, offered alone
    "door_empty.jpg": (0, "empty_file"),
    "door_huge.jpg": (26 * 1024 * 1024, "file_too_large"),
    "door_video.mov": (3 * 1024 * 1024, "bad_type"),
    "door_live_photo.MOV": (2 * 1024 * 1024, "bad_type"),
    "door_scan.pdf": (1024 * 1024, "bad_type"),
}


def build_set(real: Path, n_real: int, out: Path) -> Dict[str, str]:
    """Write the set into ``out`` (emptied first); name -> what must happen."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    expect: Dict[str, str] = {}
    from sim_bench.serving.staging import select_images
    for p in select_images(real, 0, n_real):
        shutil.copyfile(p, out / p.name)
        expect[p.name] = "staged"
    for name, (data, what) in crafted().items():
        (out / name).write_bytes(data)
        expect[name] = what
    return expect


def door_check(db) -> List[str]:
    """Each door file offered alone to the live service; the problems (empty = all refused right)."""
    from sim_bench.public_api.accounts import AccountRepo
    from sim_bench.public_api.auth import Claims
    from sim_bench.public_api.uploads import FileIn, UploadRefused, UploadService
    from sim_bench.storage.object_store import R2ObjectStore

    accounts = AccountRepo(db)
    accounts.invite(PROBE[1])
    account = accounts.record_consent(accounts.get_or_create(Claims(*PROBE)).id)
    service = UploadService(db, R2ObjectStore.from_env().under("uploads/"))
    problems = []
    for name, (size, code) in DOOR.items():
        try:
            service.create(account, [FileIn(name, size)])
            problems.append(f"{name}: accepted (a stray upload row, never completed: costs nothing)")
        except UploadRefused as e:
            logger.info("door: %-22s refused %s (%s)", name, e.code, e)
            if e.code != code:
                problems.append(f"{name}: refused {e.code}, expected {code}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--real", type=Path, required=True)
    ap.add_argument("--n-real", type=int, default=20)
    ap.add_argument("--out", type=Path, default=Path("D:/pytest-tmp/odd_set"))
    ap.add_argument("--timeout-min", type=float, default=40)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from sim_bench.storage.database import load_env
    load_env()
    from sim_bench.control.db import ControlDB
    from scripts.public_upload_trial import upload, wait

    db = ControlDB()
    if db.is_sqlite:
        logger.error("DATABASE_URL is not Neon")
        return 2
    expect = build_set(a.real, a.n_real, a.out)
    logger.info("odd set: %d files in %s (%d must stage)", len(expect), a.out,
                sum(v == "staged" for v in expect.values()))
    problems = door_check(db)
    t0 = time.time()
    account_id, job_id = upload(db, a.out, len(expect), PROBE)
    code = wait(db, account_id, job_id, a.timeout_min)
    logger.info("odd set job %s: exit %d after %.1f min", job_id, code, (time.time() - t0) / 60)
    problems += _check_log(db, job_id, expect)
    for p in problems:
        logger.error("PROBLEM %s", p)
    return 1 if problems or code else 0


def _check_log(db, job_id: str, expect: Dict[str, str]) -> List[str]:
    """The job log's staging line: the staged count and the skipped count must match ``expect``."""
    from sim_bench.control.jobs import JobRepo

    lines = [e.message for e in JobRepo(db).events(job_id) if e.message.startswith("staged ")]
    if not lines:
        return ["no staging line in the job log"]
    n_staged = sum(v == "staged" for v in expect.values())
    n_skipped = len(expect) - n_staged
    want = f"staged {n_staged} photos"
    logger.info("job log: %s", lines[-1])
    problems = [] if lines[-1].startswith(want) else [f"job log says {lines[-1]!r}, expected {want!r}"]
    if f"skipped {n_skipped}:" not in lines[-1]:
        problems.append(f"job log does not say 'skipped {n_skipped}'")
    return problems


if __name__ == "__main__":
    sys.exit(main())
