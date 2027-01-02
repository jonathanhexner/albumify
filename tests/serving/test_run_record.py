"""spec-120 R16 (SIGHTING-160): every run is created whole, in one place, and an uploaded album reads back.

The contract test runs the real ``UploadService.complete`` -> real ``JobCurator`` + ``WorkerPersister`` (the
pipeline itself faked) -> real ``PublicAlbumRepo``, job tables and API tables in one database as on Neon.
Before this, the worker skipped the run rows of an upload without a word and the album read back empty.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from PIL import Image
from sqlalchemy.orm import sessionmaker

from sim_bench.api.database.models import Album, Base, PipelineRun
from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import FAILED, RUNNING, STAGING, SUCCEEDED, JobRepo
from sim_bench.control.models import Job, RunStep
from sim_bench.control.run_steps import COMPLETED, PENDING, RunStepRepo
from sim_bench.pipeline.run_spec import RunSpec
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.album_repo import ALL, PublicAlbumRepo
from sim_bench.public_api.auth import Claims
from sim_bench.public_api.names import dates_name
from sim_bench.public_api.uploads import FileIn, UploadService
from sim_bench.public_api.wording import load_wording
from sim_bench.serving.curate_job import CurateJobInputs, JobCurator
from sim_bench.serving.job_store import JobStore
from sim_bench.serving.pipeline_runner import SpecBuilder
from sim_bench.serving.run_output import RunOutput
from sim_bench.serving.run_record import RunInputs, RunRecords
from sim_bench.serving.staging import downsample
from sim_bench.serving.worker_persister import WorkerPersister
from sim_bench.storage.object_store import LocalObjectStore

from tests.control.fakes import NAMES, fake_pipeline
from tests.serving.test_run_output import RESULT, finished_context

STEPS = ["discover_images", "select_best"]
NOW = datetime(2026, 11, 29, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def one_db(control_db_url):
    db = ControlDB(control_db_url)
    Base.metadata.create_all(db.engine)                 # API tables beside the job tables (spec-117 R2)
    return db, sessionmaker(bind=db.engine, expire_on_commit=False)


def spec():
    return RunSpec.build(STEPS, {})


class ut_RunRecords:
    def test_an_upload_run_is_created_whole(self, one_db):
        db, sessions = one_db
        with sessions() as s:
            RunRecords(db).create(RunInputs(run_id="up-1", runner="modal_gpu", spec=spec(), album_name="Upload, 29 Nov 2026",
                                            album_source="upload:up-1", owner_id="user_1", n_inputs=50,
                                            source="upload:up-1"), s)
        job = JobRepo(db).get("up-1")
        assert (job.status, job.owner_id, job.n_inputs) == ("queued", "user_1", 50)
        assert job.run_spec["steps"] == STEPS                              # fixed now; the worker runs this
        assert [(r.step, r.status) for r in RunStepRepo(db).rows("up-1")] == [(n, PENDING) for n in STEPS]
        with sessions() as s:
            run = s.get(PipelineRun, "up-1")
            album = s.get(Album, run.album_id)
            assert (run.status, run.steps, album.name, album.source_path) == \
                ("pending", STEPS, "Upload, 29 Nov 2026", "upload:up-1")

    def test_the_owners_run_uses_its_own_job_checks_and_its_album(self, one_db):
        db, sessions = one_db
        with sessions() as s:
            s.add(Album(id="alb", name="Trip", source_path="D:/Trip"))
            s.commit()
            made = []
            RunRecords(db).create(
                RunInputs(run_id="r1", runner="local", spec=spec(), album_id="alb"), s,
                create_job=lambda: made.append(JobRepo(db).create("r1", runner="local")))
        assert made and JobRepo(db).get("r1").owner_id is None
        with sessions() as s:
            assert s.get(PipelineRun, "r1").album_id == "alb" and s.query(Album).count() == 1

    def test_a_failure_leaves_nothing_behind(self, one_db):
        db, sessions = one_db

        class Broken:
            def add(self, row):
                pass

            def commit(self):
                raise RuntimeError("neon unreachable")

            def rollback(self):
                pass

        with pytest.raises(RuntimeError, match="neon unreachable"):
            RunRecords(db).create(RunInputs(run_id="up-2", runner="modal_gpu", spec=spec(), owner_id="u"), Broken())
        assert JobRepo(db).get("up-2") is None
        with db.read_session() as s:
            assert s.query(RunStep).count() == 0

    def test_a_job_check_that_refuses_creates_nothing(self, one_db):
        db, sessions = one_db

        def refuse():
            raise ValueError("over the spend cap")

        with sessions() as s, pytest.raises(ValueError, match="spend cap"):
            RunRecords(db).create(RunInputs(run_id="r2", runner="modal_gpu", spec=spec(), album_id="alb"), s,
                                  create_job=refuse)
        with sessions() as s:
            assert s.get(PipelineRun, "r2") is None

    def test_public_jobs_are_not_the_owners(self, one_db):
        db, sessions = one_db
        with sessions() as s:
            RunRecords(db).create(RunInputs(run_id="up-3", runner="modal_gpu", spec=spec(), owner_id="u"), s)
        JobRepo(db).create("mine", runner="local")
        repo = JobRepo(db)
        assert repo.public_ids() == {"up-3"}
        assert set(repo.runners(owners_only=True)) == {"mine"}


class _Uploads:
    """Real upload -> real worker save -> real public read, the GPU pipeline faked."""

    def __init__(self, db, sessions, tmp_path):
        from tests.public_api.test_uploads import SigningStore

        self.db, self.sessions = db, sessions
        accounts = AccountRepo(db)
        accounts.invite("ann@example.com")
        self.account = accounts.record_consent(accounts.get_or_create(Claims("user_1", "ann@example.com")).id)
        self.originals = SigningStore(tmp_path / "uploads")
        self.service = UploadService(db, self.originals, clock=lambda: NOW, pipeline_spec=spec)
        self.store = JobStore(tmp_path / "worker", objects=LocalObjectStore(tmp_path / "r2"))
        self.src = tmp_path / "photos"
        self.src.mkdir()
        for n in NAMES:
            Image.new("RGB", (1536, 1024), "gray").save(self.src / n)

    def upload(self, name=None) -> str:
        ticket = self.service.create(self.account, [FileIn(n, (self.src / n).stat().st_size) for n in NAMES],
                                     name=name)
        for key, *_ in self.originals.signed:
            name = NAMES[int(key.split("/")[1][:4])]
            self.originals.put(key, (self.src / name).read_bytes())
        return self.service.complete(self.account, ticket.upload_id)

    def stage(self, job_id):
        """What ``stage_upload`` does: 768 px inputs + manifest (original names), then running."""
        keys, originals, sizes = [], {}, {}
        for n in NAMES:
            key = self.store.inputs.key_for(self.src / n)
            self.store.inputs.put_bytes(key, downsample(self.src / n))
            keys.append(key)
            originals[key], sizes[key] = n, [1536, 1024]
        self.store.write_input_manifest(job_id, keys, originals, sizes)
        repo = JobRepo(self.db)
        repo.transition(job_id, STAGING)
        repo.transition(job_id, RUNNING)

    def gpu_run(self, job_id):
        images = self.store.input_images(job_id)

        def output_for(context, result):
            return RunOutput.from_context(finished_context(str(images[0]), str(images[1])), RESULT)

        curator = JobCurator(self.store, spec_builder=SpecBuilder(), runner=fake_pipeline, output_builder=output_for,
                             db=self.db, persister=WorkerPersister(self.db, self.store, api_sessions=self.sessions))
        return curator.calc(CurateJobInputs(job_id=job_id, runner="modal_gpu",
                                            run_spec=JobRepo(self.db).get(job_id).run_spec))


def made_on(uploads, job_id) -> str:
    """An album with no trip name and no dated photo is named by the day its job was made, e.g. "29 Nov 2026"."""
    d = JobRepo(uploads.db).get(job_id).created_at
    return f"{d.day} {d.strftime('%b')} {d.year}"


@pytest.fixture
def uploads(one_db, tmp_path):
    db, sessions = one_db
    return _Uploads(db, sessions, tmp_path)


class ut_UploadedAlbumReadsBack:
    def test_an_uploaded_album_reads_back_through_the_public_api(self, uploads):
        job_id = uploads.upload()
        uploads.stage(job_id)
        assert uploads.gpu_run(job_id).ok
        assert JobRepo(uploads.db).get(job_id).status == SUCCEEDED
        repo = PublicAlbumRepo(uploads.sessions)
        album = repo.album(uploads.account.id, job_id)
        # W6a: reads come from the job's own tables (what the worker loaded from album.json + the bundle)
        photos = repo.photos(uploads.account.id, job_id, ALL).photos
        days = sorted(p.taken_at for p in photos if p.taken_at)
        assert days and album.n_picks == 2                                # no trip name: named by the photos' dates
        assert album.name == dates_name(days[0], days[-1], NOW, load_wording().months)
        assert {f"{p.photo_id}.jpg" for p in photos} == set(NAMES)        # every photo the user uploaded
        assert all(p.display_key == f"display/{p.photo_id}.jpg" for p in photos)    # each with its display copy
        people = repo.people(uploads.account.id, job_id)
        assert [p.person_id for p in people] == ["person_3", "person_5"] and all(p.crop_key for p in people)
        assert [r.status for r in RunStepRepo(uploads.db).rows(job_id)] == [COMPLETED] * len(STEPS)

    def test_a_public_albums_name_reads_back_from_creation(self, uploads):
        """T6.7a (was HYG-8): the name is on ``jobs``; it reads back as soon as the upload completes, while the album
        is still queued: the trip name given, else the upload's day until photos with dates are loaded."""
        named = uploads.upload(name="  Lake   Bled ")
        unnamed = uploads.upload()
        repo = PublicAlbumRepo(uploads.sessions)
        assert repo.album(uploads.account.id, named).name == "Lake Bled"
        assert repo.album(uploads.account.id, unnamed).name == made_on(uploads, unnamed)
        assert sorted(a.name for a in repo.list(uploads.account.id)) == sorted([made_on(uploads, unnamed),
                                                                                "Lake Bled"])

    def test_nobody_else_sees_it_and_the_owner_app_does_not_list_it(self, uploads):
        job_id = uploads.upload()
        uploads.stage(job_id)
        uploads.gpu_run(job_id)
        assert PublicAlbumRepo(uploads.sessions).album("user_2", job_id) is None
        assert job_id in JobRepo(uploads.db).public_ids()

    def test_a_public_job_without_its_run_record_fails_loudly(self, uploads):
        """The SIGHTING-160 shape: a job with an owner but no run rows. The worker must not call it succeeded."""
        job_id = uploads.upload()
        with uploads.sessions() as s:
            s.delete(s.get(PipelineRun, job_id))
            s.commit()
        uploads.stage(job_id)
        res = uploads.gpu_run(job_id)
        job = JobRepo(uploads.db).get(job_id)
        assert not res.ok and job.status == FAILED
        assert "no run record" in job.error
