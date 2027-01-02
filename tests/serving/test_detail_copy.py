"""spec-127 R1: a 1536 px detail copy beside each 768 px input (folder runs, uploads, the L4 upload list).

Real JPEG bytes made with PIL; the local folder store stands in for R2 and the Modal Volume.
"""
from __future__ import annotations

import io

from PIL import Image

from sim_bench.serving.input_store import InputStore
from sim_bench.serving.staging import DETAIL_EDGE, detail_copy_of, detail_path, downsample, staged_copies
from sim_bench.serving.upload_stager import StageInputs, UploadStager
from sim_bench.storage.object_store import LocalObjectStore
from sim_bench.public_api.limits import load_limits


def _jpeg(path, w=4000, h=3000, colour=(120, 80, 40)):
    Image.new("RGB", (w, h), colour).save(path, "JPEG", quality=90)
    return path


class ut_DetailCopy:
    def test_one_decode_gives_the_same_input_and_a_1536_copy(self, tmp_path):
        photo = _jpeg(tmp_path / "a.jpg")
        staged, detail = staged_copies(photo)
        assert staged == downsample(photo)                        # the 768 px input is byte-identical
        with Image.open(io.BytesIO(detail)) as img:
            assert max(img.size) == DETAIL_EDGE

    def test_small_photo_is_never_enlarged(self, tmp_path):
        photo = _jpeg(tmp_path / "s.jpg", 900, 600)
        _, detail = staged_copies(photo, need_input=False)
        with Image.open(io.BytesIO(detail)) as img:
            assert img.size == (900, 600)

    def test_detail_key_path_and_lookup(self, tmp_path):
        store = InputStore(tmp_path)
        key = "0123456789abcdef/IMG_1.jpg"
        assert store.detail_key(key) == "0123456789abcdef/IMG_1.detail.jpg"
        assert store.detail_keys([key]) == []                     # not staged: not listed
        store.put_bytes(store.detail_key(key), b"x")
        assert store.detail_keys([key]) == ["0123456789abcdef/IMG_1.detail.jpg"]
        assert detail_path(store.path(key)) == store.path(store.detail_key(key))
        assert detail_copy_of(store.path(key)) == store.path(store.detail_key(key))
        assert detail_copy_of(tmp_path / "plain.jpg") is None   # a folder photo without one

    def test_folder_stager_writes_both(self, tmp_path):
        from sim_bench.serving.job_files import FolderStager

        class Repo:
            def log(self, job_id, line):
                self.line = line

        class Store:
            def __init__(self, root):
                self.inputs = InputStore(root / "inputs")
                self.manifest = None

            def write_input_manifest(self, job_id, keys, originals, sizes):
                self.manifest = keys

        src = tmp_path / "src"
        src.mkdir()
        _jpeg(src / "a.jpg")
        store = Store(tmp_path)
        FolderStager(store, Repo(), detail=True).stage("j1", src, 0, None)
        [key] = store.manifest
        assert store.inputs.has(key) and store.inputs.has(store.inputs.detail_key(key))

    def test_off_by_default(self, tmp_path):
        from sim_bench.serving.job_files import FolderStager
        from sim_bench.serving.serving_config import load_serving_config

        class Repo:
            def log(self, job_id, line):
                pass

        class Store:
            def __init__(self, root):
                self.inputs = InputStore(root / "inputs")

            def write_input_manifest(self, job_id, keys, originals, sizes):
                self.keys = keys

        assert load_serving_config().detail_copies is False         # production: no detail copies
        src = tmp_path / "src"
        src.mkdir()
        _jpeg(src / "a.jpg")
        store = Store(tmp_path)
        FolderStager(store, Repo()).stage("j1", src, 0, None)
        assert store.inputs.detail_keys(store.keys) == []

    def test_an_input_staged_before_gets_its_detail_copy(self, tmp_path):
        from sim_bench.serving.job_files import FolderStager

        class Repo:
            def log(self, job_id, line):
                self.line = line

        class Store:
            def __init__(self, root):
                self.inputs = InputStore(root / "inputs")

            def write_input_manifest(self, job_id, keys, originals, sizes):
                self.keys = keys

        src = tmp_path / "src"
        src.mkdir()
        photo = _jpeg(src / "a.jpg")
        store = Store(tmp_path)
        key = store.inputs.key_for(photo)
        store.inputs.put_bytes(key, downsample(photo))            # staged by an older version: no detail copy
        repo = Repo()
        FolderStager(store, repo, detail=True).stage("j1", src, 0, None)
        assert store.inputs.has(store.inputs.detail_key(key))
        assert "0 new, 1 already staged" in repo.line             # the input itself was not re-staged

    def test_upload_stager_writes_the_detail_copy(self, tmp_path):
        buf = io.BytesIO()
        Image.new("RGB", (3000, 2000), (10, 200, 30)).save(buf, "JPEG")
        uploads = LocalObjectStore(tmp_path / "uploads")
        uploads.put("up-1/0000.jpg", buf.getvalue())
        inputs = InputStore(tmp_path / "inputs")
        res = UploadStager(uploads, inputs, view_edge=load_limits().view_edge, detail=True).calc(StageInputs(
            "up-1", [{"key": "0000.jpg", "name": "a.jpg", "size": 1, "content_type": "image/jpeg"}]))
        [key] = res.keys
        with Image.open(inputs.path(inputs.detail_key(key))) as img:
            assert img.size == (1536, 1024)
