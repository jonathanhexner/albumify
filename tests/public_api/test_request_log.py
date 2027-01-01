"""spec-120 gate v2 telemetry: one boundary log helper (start, end with duration, error, an id; no secrets), and every
public API request logged through it by one middleware."""
from __future__ import annotations

import logging

import pytest

from sim_bench.api.database.models import Base
from sim_bench.control.db import ControlDB
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.utils.boundary_log import BOUNDARY_LOGGER, log_boundary
from tests.public_api.conftest import public_app


def _lines(caplog) -> list:
    return [(r.levelname, r.getMessage()) for r in caplog.records if r.name == BOUNDARY_LOGGER]


class ut_LogBoundary:
    def test_start_and_end_with_duration_and_notes(self, caplog):
        caplog.set_level(logging.INFO, logger=BOUNDARY_LOGGER)
        with log_boundary("job", "job_42") as notes:
            notes["status"] = "done"
        (l1, start), (l2, end) = _lines(caplog)
        assert (l1, start) == ("INFO", "job job_42 start")
        assert l2 == "INFO" and end.startswith("job job_42 end ") and end.endswith(" ms status=done")

    def test_an_error_is_logged_by_type_only_and_raised_unchanged(self, caplog):
        caplog.set_level(logging.INFO, logger=BOUNDARY_LOGGER)
        with pytest.raises(ValueError, match="secret-token IMG_0001.jpg"):
            with log_boundary("modal run_job", "j1"):
                raise ValueError("secret-token IMG_0001.jpg")
        lines = _lines(caplog)
        assert lines[0] == ("INFO", "modal run_job j1 start")
        assert lines[1][0] == "ERROR" and lines[1][1].startswith("modal run_job j1 error ValueError after ")
        assert len(lines) == 2 and not any("secret" in m or "IMG_0001" in m for _, m in lines)


class ut_RequestLog:
    @pytest.fixture
    def client(self, signer, control_db_url):
        accounts = AccountRepo(ControlDB(control_db_url))
        Base.metadata.create_all(accounts.db.engine)
        accounts.invite("ann@example.com")
        return public_app(signer, accounts)

    def test_every_request_logs_start_and_end_with_route_status_and_id(self, client, signer, caplog):
        caplog.set_level(logging.INFO, logger=BOUNDARY_LOGGER)
        token = signer.token()
        assert client.get("/v1/albums/some-album", headers={"Authorization": f"Bearer {token}"}).status_code == 404
        (_, start), (_, end) = _lines(caplog)
        request_id = start.split()[2]
        assert start == f"request GET {request_id} start" and len(request_id) == 12
        assert end.startswith(f"request GET {request_id} end ")
        assert end.endswith(" ms route=/v1/albums/{job_id} status=404")          # the template, not the URL
        assert token not in start + end and "some-album" not in start + end

    def test_a_refused_sign_in_is_logged_with_its_status(self, client, caplog):
        caplog.set_level(logging.INFO, logger=BOUNDARY_LOGGER)
        assert client.get("/v1/me").status_code == 401
        assert _lines(caplog)[-1][1].endswith(" ms route=/v1/me status=401")

    def test_each_request_gets_its_own_id(self, client, caplog):
        caplog.set_level(logging.INFO, logger=BOUNDARY_LOGGER)
        client.get("/health")
        client.get("/health")
        ids = {m.split()[2] for _, m in _lines(caplog)}
        assert len(ids) == 2
