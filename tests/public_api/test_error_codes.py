"""spec-122 W0 T0.1 (R14): every error answer of the public API carries a machine ``code`` from one closed list.

The website puts each code into its own words (``web/wording/en.json``; ``web/tests/unit/copy.test.ts`` checks every
code of ``web/contract/errors.json`` has them). Here: the list is closed (an unknown code cannot be raised), every
refusal the services can give has a code in it, the two meanings of 403 are told apart, and FastAPI's own answers
(validation 422, an unknown route) carry one too.
"""
from __future__ import annotations

import json

import pytest

from scripts.export_web_contract import OUT
from sim_bench.public_api.errors import BY_STATUS, CODES, Refusal, code_for_status
from sim_bench.public_api.wording import KEYS, load_wording
from tests.public_api.album_world import ANN, EMAILS, make_world
from tests.public_api.conftest import public_app, r2_signer
from tests.public_api.test_uploads import SigningStore


class ut_CodeList:
    def test_an_unknown_code_cannot_be_raised(self):
        with pytest.raises(ValueError, match="unknown error code"):
            Refusal(409, "made_up")

    def test_every_status_default_is_a_code(self):
        assert set(BY_STATUS.values()) <= set(CODES)
        assert code_for_status(502) == "service_down" and code_for_status(418) == "bad_request"

    def test_every_refusal_in_the_wording_file_is_a_code(self):
        """people / rerun / album / report texts are the services' refusals: each has its code."""
        report = {"bad_reason": "bad_reason", "too_many": "too_many_reports"}
        keys = [k for s in ("people", "rerun", "album") for k in KEYS[s] if k != "months"]
        assert [k for k in keys if k not in CODES] == []
        assert all(report[k] in CODES for k in KEYS["report"])
        assert load_wording().album["busy"]                       # the file still has the texts behind them

    def test_every_upload_refusal_code_is_in_the_list(self):
        import ast
        import inspect as pyinspect
        from sim_bench.public_api import upload_links, uploads
        used = set()
        for module in (uploads, upload_links):
            for node in ast.walk(ast.parse(pyinspect.getsource(module))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "UploadRefused":
                    used |= {a.value for a in node.args[2:3] if isinstance(a, ast.Constant)}
        assert len(used) >= 15 and used <= set(CODES)

    def test_the_contract_file_lists_them_all(self):
        assert json.loads((OUT / "errors.json").read_text(encoding="utf-8")) == dict(CODES)


@pytest.fixture
def client(control_db_url, signer, tmp_path):
    from sim_bench.public_api.uploads import UploadService
    world = make_world(control_db_url)
    uploads = UploadService(world.db, SigningStore(tmp_path / "up"))
    c = public_app(signer, world.accounts, albums=world.repo, links=r2_signer(), uploads=uploads)
    c.headers_for = lambda sub=ANN: {"Authorization": f"Bearer {signer.token(sub=sub, email=EMAILS.get(sub))}"}
    return c


class ut_CodesOnAnswers:
    def test_sign_in_waiting_list_and_consent_are_three_codes(self, client, signer):
        assert client.get("/v1/me").json()["code"] == "sign_in_again"
        r = client.get("/v1/me", headers={"Authorization": f"Bearer {signer.token('user_new', 'new@example.com')}"})
        assert (r.status_code, r.json()["code"]) == (403, "waiting_list")
        r = client.post("/v1/uploads", json={"files": [{"name": "a.jpg", "size": 1}]}, headers=client.headers_for())
        assert (r.status_code, r.json()["code"]) == (403, "consent_required")       # ann never agreed here

    def test_reads_not_found_not_ready_and_bad_size(self, client):
        h = client.headers_for()
        assert client.get("/v1/albums/b1", headers=h).json()["code"] == "not_found"
        assert client.get("/v1/albums/run1/photos", headers=h).json()["code"] == "not_ready"
        r = client.get("/v1/albums/a1/photos?best=7", headers=h)
        assert (r.status_code, r.json()["code"]) == (422, "bad_request")

    def test_people_edit_refusals_carry_their_wording_key(self, client):
        h = client.headers_for()
        r = client.post("/v1/albums/a1/people/merge", json={"into": "person_1", "others": []}, headers=h)
        assert (r.status_code, r.json()["code"]) == (422, "merge_none")
        r = client.patch("/v1/albums/a1/people/person_1", json={"name": "   "}, headers=h)
        assert (r.status_code, r.json()["code"]) == (422, "bad_name")

    def test_fastapis_own_answers_carry_a_code(self, client):
        h = client.headers_for()
        r = client.patch("/v1/albums/a1/people/person_1", json={"nmae": "x"}, headers=h)
        assert (r.status_code, r.json()["code"]) == (422, "bad_request") and isinstance(r.json()["detail"], list)
        r = client.get("/v1/no-such-route", headers=h)
        assert (r.status_code, r.json()["code"]) == (404, "not_found")
        r = client.put("/v1/me", headers=h)
        assert (r.status_code, r.json()["code"]) == (405, "bad_request")

    def test_the_detail_keeps_its_shape(self, client):
        """The codes were added beside ``detail``: what the website read before still reads the same."""
        r = client.get("/v1/albums/run1/people", headers=client.headers_for())
        assert set(r.json()) == {"detail", "code"} and r.json()["detail"]["status"] == "running"
