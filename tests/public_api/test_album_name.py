"""spec-120 T6.7a (owner decision 25, 2026-12-28): the trip name at upload is optional; without one the album is named
by its photos' dates ("12-19 Jul 2026"). The name lives on ``jobs`` (no public read touches the API tables), and a
re-run copies the name of the album it re-runs. Production limits and wording.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
import yaml
from sqlalchemy.orm import sessionmaker

from sim_bench.api.database.models import Base
from sim_bench.control.db import ControlDB
from sim_bench.control.models import Job, Photo, Upload
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.album_repo import PublicAlbumRepo
from sim_bench.public_api.auth import Claims
from sim_bench.public_api.limits import load_limits
from sim_bench.public_api.names import clean_text, dates_name
from sim_bench.public_api.uploads import FileIn, UploadRefused, UploadService
from sim_bench.public_api.wording import WORDING_DIR, load_wording
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.album_world import ANN, make_world
from tests.public_api.conftest import public_app

LIMITS, WORDING = load_limits(), load_wording()
MONTHS = WORDING.months
UPLOADED = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


class ut_DatesName:
    @pytest.mark.parametrize("first,last,name", [
        ("2026-07-12T10:00:00", "2026-07-12T18:00:00", "12 Jul 2026"),
        ("2026-07-12T10:00:00", "2026-07-19T08:00:00", "12-19 Jul 2026"),
        ("2026-07-28T10:00:00", "2026-08-03T08:00:00", "28 Jul - 3 Aug 2026"),
        ("2026-12-28T10:00:00", "2027-01-03T08:00:00", "28 Dec 2026 - 3 Jan 2027"),
        ("2026-07-19T10:00:00", "2026-07-12T08:00:00", "12-19 Jul 2026"),          # given the wrong way round
        ("2026-07-12T10:00:00", None, "12 Jul 2026"),                              # one date only
        (None, None, "28 Dec 2026"),                                               # no dated photo: upload day
        ("2026:07:12 10:00:00", "garbage", "28 Dec 2026"),                         # unreadable: upload day
    ])
    def test_named_by_its_dates(self, first, last, name):
        assert dates_name(first, last, UPLOADED, MONTHS) == name

    def test_the_months_come_from_the_wording_file(self):
        assert MONTHS == ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        assert dates_name("2026-07-12", "2026-07-19", UPLOADED, [f"M{i}" for i in range(1, 13)]) == "12-19 M7 2026"

    @pytest.mark.parametrize("months", ["Jan Feb", "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec Extra"])
    def test_a_wording_file_without_12_months_stops_the_load(self, tmp_path, months):
        raw = yaml.safe_load((WORDING_DIR / "en.yaml").read_text(encoding="utf-8"))
        raw["album"]["months"] = months
        path = tmp_path / "xx.yaml"
        path.write_text(yaml.safe_dump(raw), encoding="utf-8")
        with pytest.raises(ValueError, match="album.months"):
            load_wording(path=path)


class SigningStore(LocalObjectStore):
    def presigned_put(self, key, size, content_type, expires_s=3600):
        return f"https://r2.test/uploads/{key}"


class World:
    def __init__(self, url, tmp_path):
        self.db = ControlDB(url)
        Base.metadata.create_all(self.db.engine)
        self.accounts = AccountRepo(self.db)
        self.store = SigningStore(tmp_path / "uploads")
        self.uploads = UploadService(self.db, self.store, LIMITS, clock=lambda: UPLOADED)
        self.repo = PublicAlbumRepo(sessionmaker(bind=self.db.engine, expire_on_commit=False), limits=LIMITS,
                                    clock=lambda: UPLOADED)
        self.accounts.invite(ANN_EMAIL)
        self.account = self.accounts.record_consent(self.accounts.get_or_create(Claims(ANN, ANN_EMAIL)).id)

    def album(self, name=None, dates=()):
        """An uploaded album (trip name ``name``), finished with photos taken at ``dates``."""
        ticket = self.uploads.create(self.account, [FileIn(f"IMG_{i}.jpg", 1) for i in range(2)], name=name)
        with self.db.session() as s:
            for f in s.get(Upload, ticket.upload_id).files:
                self.store.put(f"{ticket.upload_id}/{f['key']}", b"x")
        job_id = self.uploads.complete(self.account, ticket.upload_id)
        with self.db.session() as s:
            s.get(Job, job_id).status = "succeeded"
            for i, taken in enumerate(dates):
                s.add(Photo(job_id=job_id, photo_id=f"IMG_{i}", taken_at=taken, in_album=True, status="pick"))
        return job_id

    def stored(self, job_id):
        with self.db.read_session() as s:
            return s.get(Upload, job_id).name, s.get(Job, job_id).name


ANN_EMAIL = "ann@example.com"


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


class ut_TripName:
    def test_a_given_name_is_kept_cleaned(self, world):
        job = world.album(name="  Lake ‮Bled\u0007  2026 ")
        assert world.stored(job) == ("Lake Bled 2026", "Lake Bled 2026")
        assert world.repo.album(ANN, job).name == "Lake Bled 2026"

    @pytest.mark.parametrize("name", [None, "", "   ", "​‍", "‮"])
    def test_no_name_means_named_by_its_dates(self, world, name):
        job = world.album(name=name, dates=["2026-07-12T10:00:00", "2026-07-19T08:00:00", None])
        assert world.stored(job) == (None, None)
        assert world.repo.album(ANN, job).name == "12-19 Jul 2026"
        assert [a.name for a in world.repo.list(ANN)] == ["12-19 Jul 2026"]

    def test_a_queued_album_without_dates_is_named_by_its_upload_day(self, world):
        job = world.album()
        with world.db.session() as s:
            created = s.get(Job, job).created_at
        assert world.repo.album(ANN, job).name == dates_name(None, None, created, MONTHS)

    def test_any_script_and_emoji_stay_as_written(self, world):
        for name in ("טיול לבלד", "Rome \U0001f468‍\U0001f469‍\U0001f467"):
            assert world.repo.album(ANN, world.album(name=name)).name == name

    def test_the_longest_name_and_one_over(self, world):
        assert world.stored(world.album(name="x" * LIMITS.max_album_name))[1] == "x" * LIMITS.max_album_name
        with pytest.raises(UploadRefused) as e:
            world.uploads.create(world.account, [FileIn("a.jpg", 1)], name="x" * (LIMITS.max_album_name + 1))
        assert (str(e.value), e.value.status) == (WORDING.album["bad_name"], 422)
        with world.db.read_session() as s:
            assert s.query(Upload).count() == 1                    # the refused one stored nothing

    def test_the_limit_fits_the_column(self):
        assert LIMITS.max_album_name <= Job.name.type.length
        with pytest.raises(ValueError, match="max_album_name"):
            type(LIMITS)(max_album_name=Job.name.type.length + 1)

    def test_a_rerun_keeps_the_name(self, world):
        named = world.album(name="Lake Bled")
        rerun = world.uploads.rerun(world.account, named, "minimal")
        assert world.stored(rerun)[1] == "Lake Bled" and world.repo.album(ANN, rerun).name == "Lake Bled"

    def test_a_rerun_of_an_unnamed_album_is_named_by_the_same_dates(self, world):
        unnamed = world.album(dates=["2026-07-12T10:00:00"])
        rerun = world.uploads.rerun(world.account, unnamed, "minimal")
        assert world.stored(rerun)[1] is None                       # no name copied: the same photos, the same dates


class ut_Routes:
    def test_upload_with_and_without_a_name(self, world, signer):
        client = public_app(signer, world.accounts, uploads=world.uploads, albums=world.repo, limits=LIMITS)
        h = {"Authorization": f"Bearer {signer.token(sub=ANN, email=ANN_EMAIL)}"}
        files = [{"name": "a.jpg", "size": 1}]
        r = client.post("/v1/uploads", json={"files": files, "name": " Bled "}, headers=h)
        assert r.status_code == 201
        with world.db.read_session() as s:
            assert s.get(Upload, r.json()["upload_id"]).name == "Bled"
        assert client.post("/v1/uploads", json={"files": files}, headers=h).status_code == 201
        r = client.post("/v1/uploads", json={"files": files, "name": "x" * (LIMITS.max_album_name + 1)}, headers=h)
        assert r.status_code == 422 and r.json()["detail"] == WORDING.album["bad_name"]
        r = client.post("/v1/uploads", json={"files": files, "name": "x" * (4 * LIMITS.max_album_name + 1)},
                        headers=h)
        assert r.status_code == 422                                  # refused by size before any query


class ut_ReadsFromTheJob:
    def test_the_world_names_come_from_jobs_and_unnamed_by_dates(self, control_db_url):
        world = make_world(control_db_url)
        assert world.repo.album(ANN, "a1").name == "Trip a1"
        with world.db.session() as s:
            s.get(Job, "a1").name = None
        assert world.repo.album(ANN, "a1").name == "9-11 Aug 2026"      # A1_PHOTOS run 9 to 11 Aug 2026

    def test_an_older_database_gets_the_name_columns(self, tmp_path):
        import sqlite3

        from sqlalchemy import inspect

        path = tmp_path / "old.db"
        ControlDB(f"sqlite:///{path.as_posix()}").engine.dispose()
        con = sqlite3.connect(path)
        for table in ("jobs", "uploads"):
            con.execute(f"ALTER TABLE {table} DROP COLUMN name")
        con.commit()
        con.close()
        db = ControlDB(f"sqlite:///{path.as_posix()}")
        for table in ("jobs", "uploads"):
            assert "name" in {c["name"] for c in inspect(db.engine).get_columns(table)}


class ut_CleanText:
    def test_one_cleaning_rule_for_person_and_album_names(self):
        assert clean_text("  a ‮ b\u0007 ") == "a b"
        assert clean_text("​") == ""
