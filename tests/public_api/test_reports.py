"""spec-120 R15 (W7 T7.2): a user reports a photo of one of their albums -> one ``content_reports`` row. Production
limits (configs/public.yaml: max_report 1000, reports_per_day 20) and wording (configs/wording/en.yaml ``report``).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from sim_bench.control.models import Account, ContentReport, Job
from sim_bench.public_api.accounts import AccountDeleted
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.reports import BAD_REASON, TOO_MANY, ReportRefused, ReportService
from sim_bench.public_api.wording import load_wording
from tests.public_api.album_world import ANN, BOB, EMAILS, make_world
from tests.public_api.conftest import public_app

LIMITS, WORDING = load_limits(), load_wording()
NOW = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)


class World:
    def __init__(self, url):
        self.w = make_world(url)
        self.db = self.w.db
        self.clock = NOW
        self.reports = ReportService(self.db, LIMITS, WORDING, clock=lambda: self.clock)

    def account(self, sub=ANN) -> Account:
        return self.w.accounts.get(sub)

    def count(self) -> int:
        with self.db.read_session() as s:
            return s.scalar(select(func.count()).select_from(ContentReport))


@pytest.fixture
def world(control_db_url):
    return World(control_db_url)


class ut_Report:
    def test_a_report_on_your_own_photo_is_kept(self, world):
        row = world.reports.report(world.account(), "a1", "p00", "  This photo shows  my ID card ")
        assert row is not None and row.id is not None
        with world.db.read_session() as s:
            kept = s.get(ContentReport, row.id)
            assert (kept.account_id, kept.job_id, kept.photo_id, kept.reason) == (
                ANN, "a1", "p00", "This photo shows my ID card")

    @pytest.mark.parametrize("job,photo", [("b1", "p00"), ("a1", "nope"), ("own", "p00"), ("missing", "p00")])
    def test_not_your_photo_is_not_found(self, world, job, photo):
        """Bob's album, a photo not in the album, the owner's own runs, an unknown album: all None (404)."""
        assert world.reports.report(world.account(), job, photo, "bad") is None
        assert world.count() == 0

    def test_a_deleted_album_cannot_be_reported(self, world):
        with world.db.session() as s:
            s.get(Job, "a1").deleted_at = NOW
        assert world.reports.report(world.account(), "a1", "p00", "bad") is None

    @pytest.mark.parametrize("reason", ["", "   ", "​", "x" * (LIMITS.max_report + 1)])
    def test_no_reason_or_too_long_is_refused(self, world, reason):
        with pytest.raises(ReportRefused) as e:
            world.reports.report(world.account(), "a1", "p00", reason)
        assert (e.value.key, e.value.status, str(e.value)) == (BAD_REASON, 422, WORDING.report[BAD_REASON])
        assert world.count() == 0

    def test_the_longest_reason_is_kept(self, world):
        assert world.reports.report(world.account(), "a1", "p00", "x" * LIMITS.max_report) is not None

    def test_at_most_20_a_day(self, world):
        for i in range(LIMITS.reports_per_day):
            world.reports.report(world.account(), "a1", "p00", f"reason {i}")
        with pytest.raises(ReportRefused) as e:
            world.reports.report(world.account(), "a1", "p10", "one more")
        assert (e.value.key, e.value.status) == (TOO_MANY, 429)
        assert world.reports.report(world.account(BOB), "b1", "p00", "bob's own") is not None    # per account
        world.clock = NOW + timedelta(days=1, seconds=1)
        assert world.reports.report(world.account(), "a1", "p10", "next day") is not None

    def test_a_deleted_account_reports_nothing(self, world):
        with world.db.session() as s:
            s.get(Account, ANN).deleted_at = NOW
        with pytest.raises(AccountDeleted):
            world.reports.report(world.account(), "a1", "p00", "bad")


class ut_ReportRoute:
    @pytest.fixture
    def client(self, world, signer):
        return public_app(signer, world.w.accounts, albums=world.w.repo, limits=LIMITS, reports=world.reports)

    @staticmethod
    def auth(signer, sub=ANN):
        return {"Authorization": f"Bearer {signer.token(sub=sub, email=EMAILS[sub])}"}

    def test_report_over_http(self, client, signer, world):
        r = client.post("/v1/reports", json={"job_id": "a1", "photo_id": "p00", "reason": "my ID card"},
                        headers=self.auth(signer))
        assert r.status_code == 201 and set(r.json()) == {"id", "created_at"}
        r = client.post("/v1/reports", json={"job_id": "a1", "photo_id": "p00", "reason": "x"},
                        headers=self.auth(signer, BOB))
        assert r.status_code == 404
        r = client.post("/v1/reports", json={"job_id": "a1", "photo_id": "p00", "reason": " "},
                        headers=self.auth(signer))
        assert r.status_code == 422 and r.json()["detail"] == {"message": WORDING.report[BAD_REASON],
                                                               "status": BAD_REASON}
        assert world.count() == 1

    @pytest.mark.parametrize("body", [{"job_id": "a1", "photo_id": "p00"},
                                      {"job_id": "a1", "photo_id": "p00", "reason": "x", "extra": 1},
                                      {"job_id": "x" * 65, "photo_id": "p00", "reason": "x"},
                                      {"job_id": "a1", "photo_id": "p00", "reason": "x" * (4 * LIMITS.max_report + 1)}])
    def test_a_bad_body_is_refused_before_any_query(self, client, signer, world, body):
        assert client.post("/v1/reports", json=body, headers=self.auth(signer)).status_code == 422
        assert world.count() == 0


class ut_ReportContact:
    """spec-122 T0.5 (R8): an optional contact, so the owner can answer the reporter; cleaned, bounded, never logged."""

    def test_the_contact_is_kept_cleaned(self, world, caplog):
        with caplog.at_level("DEBUG"):
            row = world.reports.report(world.account(), "a1", "p00", "my ID card", contact="  ann@example.com ")
        with world.db.read_session() as s:
            assert s.get(ContentReport, row.id).contact == "ann@example.com"
        assert "ann@example.com" not in caplog.text

    @pytest.mark.parametrize("contact", [None, "", "   "])
    def test_no_contact_is_none(self, world, contact):
        row = world.reports.report(world.account(), "a1", "p00", "bad", contact=contact)
        with world.db.read_session() as s:
            assert s.get(ContentReport, row.id).contact is None

    def test_over_http_with_a_contact_and_one_too_long(self, signer, world):
        client = public_app(signer, world.w.accounts, albums=world.w.repo, limits=LIMITS, reports=world.reports)
        h = {"Authorization": f"Bearer {signer.token(sub=ANN, email=EMAILS[ANN])}"}
        body = {"job_id": "a1", "photo_id": "p00", "reason": "x", "contact": "+44 20 7946 0000"}
        assert client.post("/v1/reports", json=body, headers=h).status_code == 201
        r = client.post("/v1/reports", json={**body, "contact": "x" * 321}, headers=h)
        assert (r.status_code, r.json()["code"]) == (422, "bad_request") and world.count() == 1
