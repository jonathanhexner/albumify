"""spec-122 W0 T0.1, T0.2, T0.5 (R3, R4): what the account screen and the first visit need.

    POST   /v1/me/consent   face grouping and the beta terms agreed, both recorded (once, not moved)
    DELETE /v1/me/consent   face grouping withdrawn: uploads, re-signs and completes wait for consent again
    GET    /v1/me           + ``limits``: what an upload is checked against before anything is sent

The two new columns (``accounts.terms_accepted_at``, ``content_reports.contact``) are added to an older database by
``_add_missing_columns``, as on Neon.
"""
from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy import inspect

from sim_bench.control.db import ControlDB
from sim_bench.public_api.accounts import AccountRepo, ConsentRequired
from sim_bench.public_api.limits import load_limits, upload_limits
from tests.public_api.conftest import public_app
from tests.public_api.test_uploads import NOW, World, photos

LIMITS = load_limits()
ANN, BOB = ("user_1", "ann@example.com"), ("user_2", "bob@example.com")


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


@pytest.fixture
def client(world, signer):
    world.accounts = AccountRepo(world.db, clock=lambda: world.clock)      # consent times on the test clock
    return public_app(signer, world.accounts, uploads=world.uploads, limits=LIMITS, clock=lambda: world.clock)


def auth(signer, who=ANN):
    return {"Authorization": f"Bearer {signer.token(*who)}"}


class ut_Consent:
    def test_both_recorded_once(self, world):
        acc = world.account(consent=False)
        assert (acc.face_consent_at, acc.terms_accepted_at) == (None, None)
        first = world.accounts.record_consent(acc.id)
        assert first.face_consent_at is not None and first.terms_accepted_at is not None
        again = world.accounts.record_consent(acc.id)
        naive = lambda a: (a.face_consent_at.replace(tzinfo=None), a.terms_accepted_at.replace(tzinfo=None))  # noqa: E731
        assert naive(again) == naive(first)                          # SQLite gives the time back without its zone

    def test_withdraw_keeps_the_terms_and_stops_uploads_until_agreed_again(self, world):
        acc = world.account()
        out = world.accounts.withdraw_consent(acc.id)
        assert out.face_consent_at is None and out.terms_accepted_at is not None
        with pytest.raises(ConsentRequired):
            world.uploads.create(world.accounts.get(acc.id), photos(1))
        world.accounts.record_consent(acc.id)
        assert world.uploads.create(world.accounts.get(acc.id), photos(1)).n_photos == 1

    def test_face_grouping_without_the_terms_is_not_enough(self, world):
        """An account from before the terms (face consent only) is asked again before its next upload."""
        from sim_bench.control.models import Account
        acc = world.account()
        with world.db.session() as s:
            s.get(Account, acc.id).terms_accepted_at = None
        with pytest.raises(ConsentRequired):
            world.uploads.create(world.accounts.get(acc.id), photos(1))

    def test_withdraw_of_an_unknown_account_is_not_found(self, world):
        with pytest.raises(KeyError):
            world.accounts.withdraw_consent("nobody")


class ut_ConsentRoutes:
    def test_agree_then_withdraw_over_http(self, world, client, signer):
        world.account(consent=False)
        me = client.get("/v1/me", headers=auth(signer)).json()
        assert me["face_consent"] is False and me["terms_accepted_at"] is None
        r = client.post("/v1/me/consent", headers=auth(signer))
        assert r.status_code == 200 and r.json()["face_consent"] is True
        assert r.json()["terms_accepted_at"].startswith(NOW.date().isoformat())
        r = client.delete("/v1/me/consent", headers=auth(signer))
        assert r.status_code == 200 and r.json()["face_consent"] is False and r.json()["face_consent_at"] is None
        assert r.json()["terms_accepted_at"] is not None
        r = client.post("/v1/uploads", json={"files": [{"name": "a.jpg", "size": 1}]}, headers=auth(signer))
        assert r.status_code == 403 and r.json()["code"] == "consent_required"

    def test_sign_in_and_invite_refusals(self, world, client, signer):
        assert client.delete("/v1/me/consent").json()["code"] == "sign_in_again"
        r = client.delete("/v1/me/consent", headers=auth(signer, BOB))          # not invited
        assert r.status_code == 403 and r.json()["code"] == "waiting_list"

    def test_each_account_withdraws_only_its_own(self, world, client, signer):
        world.account()
        world.account(*BOB)
        client.delete("/v1/me/consent", headers=auth(signer, BOB))
        assert client.get("/v1/me", headers=auth(signer)).json()["face_consent"] is True
        assert client.get("/v1/me", headers=auth(signer, BOB)).json()["face_consent"] is False


class ut_LimitsOnMe:
    def test_me_carries_the_upload_limits_from_the_one_config(self, world, client, signer):
        world.account()
        limits = client.get("/v1/me", headers=auth(signer)).json()["limits"]
        assert limits == upload_limits(LIMITS)
        assert limits["max_photos"] == 1000 and limits["max_file_mb"] == 25 and limits["max_total_gb"] == 6
        assert limits["content_types"][".heic"] == "image/heic"

    def test_the_contract_file_says_the_same(self):
        import json
        from scripts.export_web_contract import OUT
        assert json.loads((OUT / "limits.json").read_text(encoding="utf-8")) == upload_limits(LIMITS)


class ut_W0Migration:
    def test_an_older_database_gets_the_terms_and_contact_columns(self, tmp_path):
        path = tmp_path / "old.db"
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE accounts (id VARCHAR(128) PRIMARY KEY, email VARCHAR(320) NOT NULL UNIQUE, "
                    "face_consent_at DATETIME, created_at DATETIME NOT NULL, deleted_at DATETIME)")
        con.execute("INSERT INTO accounts VALUES ('u1', 'a@example.com', '2026-12-01 10:00:00', "
                    "'2026-11-01 10:00:00', NULL)")
        con.execute("CREATE TABLE content_reports (id INTEGER PRIMARY KEY, account_id VARCHAR(128) NOT NULL, "
                    "job_id VARCHAR(64) NOT NULL, photo_id VARCHAR(255) NOT NULL, reason TEXT NOT NULL, "
                    "created_at DATETIME NOT NULL)")
        con.commit()
        con.close()
        db = ControlDB(f"sqlite:///{path.as_posix()}")
        cols = {t: {c["name"] for c in inspect(db.engine).get_columns(t)} for t in ("accounts", "content_reports")}
        assert "terms_accepted_at" in cols["accounts"] and "contact" in cols["content_reports"]
        old = AccountRepo(db).get("u1")
        assert old.face_consent_at is not None and old.terms_accepted_at is None       # asked again, not assumed
