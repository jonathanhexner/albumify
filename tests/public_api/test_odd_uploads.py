"""spec-128 R1: odd files are refused at the door, over HTTP, before anything is stored, each with its machine code.

Production limits (configs/public.yaml): 1,000 photos, 25 MB a photo, 6 GB an upload, JPEG/HEIC/PNG/WebP. The
website drops such files first with a reason (``web/lib/uploader.ts::checkFiles``); this is the service's own check,
which holds for a caller that skips the website.
"""
from __future__ import annotations

import pytest

from tests.public_api.conftest import public_app
from tests.public_api.test_uploads import MB, World

GB = 1024 ** 3


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


def _files(*specs):
    return [{"name": n, "size": s, **({"content_type": c} if c else {})} for n, s, c in specs]


ONE_OK = ("ok.jpg", MB, "image/jpeg")

ODD = {
    "zero_byte": ([ONE_OK, ("empty.jpg", 0, "image/jpeg")], 400, "empty_file"),
    "over_25_mb": ([ONE_OK, ("huge.jpg", 25 * MB + 1, "image/jpeg")], 413, "file_too_large"),
    "video_mov": ([ONE_OK, ("IMG_0001.MOV", 3 * MB, "video/quicktime")], 415, "bad_type"),
    "video_mp4": ([ONE_OK, ("clip.mp4", 3 * MB, "video/mp4")], 415, "bad_type"),
    "live_photo_pair_video_half": ([("IMG_0002.HEIC", 2 * MB, "image/heic"), ("IMG_0002.MOV", 2 * MB, None)],
                                   415, "bad_type"),
    "pdf": ([("scan.pdf", MB, "application/pdf")], 415, "bad_type"),
    "no_extension": ([("photo", MB, None)], 415, "bad_type"),
    "jpg_declared_as_video": ([("trick.jpg", MB, "video/mp4")], 415, "bad_type"),
    "svg_as_image": ([("logo.svg", 1000, "image/svg+xml")], 415, "bad_type"),
    "over_1000_files": ([("p%04d.jpg" % i, MB, None) for i in range(1001)], 400, "too_many_photos"),
    "over_6_gb": ([("p%04d.jpg" % i, 25 * MB, None) for i in range(246)], 413, "too_large"),
    "no_files": ([], 400, "no_photos"),
}


class ut_RefusedAtCreate:
    @pytest.fixture
    def client(self, world, signer):
        return public_app(signer, world.accounts, uploads=world.uploads)

    @pytest.mark.parametrize("case", sorted(ODD))
    def test_refused_with_its_code_and_nothing_stored(self, world, client, signer, case):
        specs, status, code = ODD[case]
        world.account()
        auth = {"Authorization": f"Bearer {signer.token('user_1', 'ann@example.com')}"}
        r = client.post("/v1/uploads", json={"files": _files(*specs)}, headers=auth)
        assert (r.status_code, r.json()["code"]) == (status, code), r.text
        assert world.n_uploads() == 0 and world.store.signed == []

    def test_upper_case_and_heif_extensions_are_photos(self, world, client, signer):
        world.account()
        auth = {"Authorization": f"Bearer {signer.token('user_1', 'ann@example.com')}"}
        body = {"files": _files(("A.JPG", MB, None), ("B.JPEG", MB, None), ("C.HEIC", MB, None),
                                ("D.heif", MB, None), ("E.PNG", MB, None), ("F.webp", MB, None),
                                ("G.jpg", MB, "application/octet-stream"))}
        r = client.post("/v1/uploads", json=body, headers=auth)
        assert r.status_code == 201, r.text
        assert [f["content_type"] for f in r.json()["files"]] == [
            "image/jpeg", "image/jpeg", "image/heic", "image/heif", "image/png", "image/webp", "image/jpeg"]

    def test_the_same_file_name_twice_is_two_files_never_one_key(self, world, client, signer):
        world.account()
        auth = {"Authorization": f"Bearer {signer.token('user_1', 'ann@example.com')}"}
        body = {"files": _files(("IMG_0001.jpg", MB, None), ("IMG_0001.jpg", MB, None))}
        r = client.post("/v1/uploads", json=body, headers=auth)
        assert r.status_code == 201
        keys = [k for k, *_ in world.store.signed]
        assert len(set(keys)) == 2 and not any("IMG_0001" in k for k in keys)
