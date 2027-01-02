"""ut_WebContract: the website's copy of the album service's contract (web/contract/, spec-122 T1.3) matches the
service. A route, schema or upload limit changed without re-running ``python -m scripts.export_web_contract`` fails
here, and the web contract test (web/tests/unit/contract.test.ts) then checks the client against the new copy."""
from __future__ import annotations

from scripts.export_web_contract import OUT, render, stale, upload_limits
from sim_bench.public_api.limits import Limits


class ut_WebContract:
    def test_the_generated_files_are_up_to_date(self):
        assert stale(OUT) == [], "run: python -m scripts.export_web_contract"

    def test_the_openapi_copy_lists_the_upload_and_delete_routes(self):
        text = render()["openapi.json"]
        for route in ('"/v1/uploads"', '"/v1/uploads/{upload_id}/complete"', '"/v1/albums/{job_id}/restore"'):
            assert route in text

    def test_limits_carry_one_content_type_per_accepted_extension(self):
        out = upload_limits(Limits(types=("jpeg", "png")))
        assert out["content_types"] == {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
        assert out["max_photos"] == 1000 and out["restore_days"] == 30
