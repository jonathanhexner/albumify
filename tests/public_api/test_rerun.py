"""spec-120 R4, R7, R12 (W6b): re-run an album in another style, with production limits (configs/public.yaml) and
production wording (configs/wording/en.yaml).

A re-run is the account's finished album made again from the same originals: a new album whose job has ``rerun_of``,
counted against the month's quota and the spend cap like an upload, refused once the originals are past
``rerun_days`` (7) or gone, and 404 for anyone else. The store is the local folder store standing in for R2 (as in
``test_uploads.py``); staging a re-run is checked with real JPEG bytes.
"""
from __future__ import annotations

import io
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from sim_bench.api.database.models import Base
from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.control.models import Job, RunStep, Upload
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.album_repo import PublicAlbumRepo
from sim_bench.public_api.auth import Claims
from sim_bench.public_api.limits import QuotaExceeded, SpendCapReached, load_limits
from sim_bench.public_api.uploads import FileIn, UploadRefused, UploadService
from sim_bench.public_api.wording import load_wording
from sim_bench.serving.input_store import InputStore
from sim_bench.serving.pipeline_runner import SpecBuilder
from sim_bench.serving.upload_stager import StageInputs, UploadStager
from sim_bench.storage.object_store import LocalObjectStore
from tests.public_api.conftest import public_app

NOW = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)
LIMITS = load_limits()
WORDING = load_wording()
ANN, BOB = ("user_ann", "ann@example.com"), ("user_bob", "bob@example.com")


def jpeg(colour) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (900, 600), colour).save(buf, "JPEG", quality=90)
    return buf.getvalue()


class SigningStore(LocalObjectStore):
    """The local store with fake signed PUT URLs (as in test_uploads.py)."""

    def presigned_put(self, key, size, content_type, expires_s=3600):
        return f"https://r2.test/uploads/{key}"


class World:
    def __init__(self, url, tmp_path, limits=LIMITS):
        self.db = ControlDB(url)
        Base.metadata.create_all(self.db.engine)      # the API tables: one database, as on Neon (spec-117 R2)
        self.accounts = AccountRepo(self.db)
        self.store = SigningStore(tmp_path / "uploads")
        self.tmp = tmp_path
        self.clock = NOW
        self.uploads = UploadService(self.db, self.store, limits, clock=lambda: self.clock)
        self.repo = PublicAlbumRepo(sessionmaker(bind=self.db.engine, expire_on_commit=False), limits=limits,
                                    clock=lambda: self.clock)

    def account(self, who=ANN):
        self.accounts.invite(who[1])
        return self.accounts.record_consent(self.accounts.get_or_create(Claims(*who)).id)

    def album(self, acc, n=3, status="succeeded"):
        """An uploaded album with real photos, finished (``status``)."""
        ticket = self.uploads.create(acc, [FileIn(f"IMG_{i:04d}.jpg", 1) for i in range(n)])
        with self.db.session() as s:              # the browser's PUTs: real JPEGs, sizes as declared
            up = s.get(Upload, ticket.upload_id)
            files = []
            for i, f in enumerate(up.files):
                data = jpeg((40 * i, 100, 200))
                self.store.put(f"{up.id}/{f['key']}", data)
                files.append({**f, "size": len(data)})
            up.files = files
        job_id = self.uploads.complete(acc, ticket.upload_id)
        self.finish(job_id, status)
        return job_id

    def finish(self, job_id, status="succeeded"):
        with self.db.session() as s:
            s.get(Job, job_id).status = status

    def count(self, model):
        with self.db.read_session() as s:
            return s.scalar(select(func.count()).select_from(model))


@pytest.fixture
def world(control_db_url, tmp_path):
    return World(control_db_url, tmp_path)


class ut_Rerun:
    def test_a_rerun_is_a_new_album_from_the_same_originals(self, world):
        acc = world.account()
        first = world.album(acc)
        new = world.uploads.rerun(acc, first, "minimal")
        assert new != first and world.uploads.kick.kicks == 2          # the upload's kick, then the re-run's
        with world.db.read_session() as s:
            job, up, orig = s.get(Job, new), s.get(Upload, new), s.get(Upload, first)
            assert (job.status, job.owner_id, job.rerun_of, job.pipeline) == ("queued", acc.id, first, "minimal")
            assert job.run_spec["steps"] == SpecBuilder().spec("minimal").steps
            assert job.source == f"upload:{first}" and job.n_inputs == 3
            assert s.scalar(select(func.count()).select_from(RunStep).where(RunStep.job_id == new)) == len(
                job.run_spec["steps"])
            assert (up.originals_of, up.files, up.n_photos) == (first, orig.files, 3)
            assert up.completed_at is not None
        view = world.repo.album(acc.id, new)
        assert (view.rerun_of, view.style, view.state) == (first, "minimal", "queued")
        assert view.name == world.repo.album(acc.id, first).name          # the same album name
        assert {a.job_id for a in world.repo.list(acc.id)} == {new, first}

    def test_staging_a_rerun_reads_the_first_uploads_originals(self, world):
        acc = world.account()
        first = world.album(acc)
        new = world.uploads.rerun(acc, first, "minimal")
        with world.db.read_session() as s:
            up = s.get(Upload, new)
        views = LocalObjectStore(world.tmp / "jobs")
        res = UploadStager(world.store, InputStore(world.tmp / "inputs"), view_edge=LIMITS.view_edge,
                           views=views).calc(StageInputs(new, up.files, originals_of=up.originals_of))
        assert len(res.keys) == 3 and res.skipped == []
        assert sorted(views.list(f"{new}/view/")) == [f"{new}/view/IMG_{i:04d}.jpg" for i in range(3)]
        assert world.store.list(f"{new}/") == []                         # nothing copied: the originals are shared

    def test_a_rerun_of_a_rerun_uses_the_first_upload(self, world):
        acc = world.account()
        first = world.album(acc)
        second = world.uploads.rerun(acc, first, "minimal")
        world.finish(second)
        third = world.uploads.rerun(acc, second, "default")
        with world.db.read_session() as s:
            assert s.get(Upload, third).originals_of == first and s.get(Job, third).rerun_of == second


class ut_RerunRefused:
    def test_quota_counts_reruns(self, world):
        """R7: a re-run is one of the month's 3 albums; the 4th is refused and nothing is made."""
        acc = world.account()
        first = world.album(acc)
        second = world.uploads.rerun(acc, first, "minimal")
        assert world.uploads.quota.used_this_month(acc.id) == (2, 6)
        world.finish(second)
        world.uploads.rerun(acc, second, "default")
        jobs, uploads = world.count(Job), world.count(Upload)
        with pytest.raises(QuotaExceeded):
            world.uploads.rerun(acc, first, "minimal")
        assert (world.count(Job), world.count(Upload)) == (jobs, uploads)

    def test_refused_after_7_days(self, world):
        acc = world.account()
        first = world.album(acc)
        world.clock = NOW + timedelta(days=LIMITS.rerun_days)               # exactly 7 days: still allowed
        world.finish(world.uploads.rerun(acc, first, "minimal"))
        world.clock = NOW + timedelta(days=LIMITS.rerun_days, seconds=1)
        jobs = world.count(Job)
        with pytest.raises(UploadRefused, match=WORDING.rerun["originals_gone"]) as e:
            world.uploads.rerun(acc, first, "minimal")
        assert e.value.status == 410 and world.count(Job) == jobs

    def test_refused_when_the_originals_are_gone(self, world):
        acc = world.account()
        first = world.album(acc)
        world.store.delete_prefix(f"{first}/")
        with pytest.raises(UploadRefused, match=WORDING.rerun["originals_gone"]) as e:
            world.uploads.rerun(acc, first, "minimal")
        assert e.value.status == 410

    def test_refused_when_one_original_is_gone(self, world):
        acc = world.account()
        first = world.album(acc)
        with world.db.read_session() as s:
            key = s.get(Upload, first).files[1]["key"]
        (world.store.root / first / key).unlink()                    # that one file only (R2: a lifecycle sweep)
        with pytest.raises(UploadRefused, match=WORDING.rerun["originals_gone"]) as e:
            world.uploads.rerun(acc, first, "minimal")
        assert e.value.status == 410

    def test_refused_when_the_upload_never_completed(self, world):
        acc = world.account()
        first = world.album(acc)
        with world.db.session() as s:
            s.get(Upload, first).completed_at = None
        with pytest.raises(UploadRefused, match=WORDING.rerun["originals_gone"]):
            world.uploads.rerun(acc, first, "minimal")

    def test_only_another_style(self, world):
        """Owner decision 14: a finished album is re-run in a different style only."""
        acc = world.account()
        first = world.album(acc)                                  # made in "default"
        jobs = world.count(Job)
        with pytest.raises(UploadRefused, match=WORDING.rerun["same_style"]) as e:
            world.uploads.rerun(acc, first, "default")
        assert e.value.status == 422 and world.count(Job) == jobs

    @pytest.mark.parametrize("status", ["queued", "running", "failed"])
    def test_only_a_finished_album(self, world, status):
        acc = world.account()
        job = world.album(acc, status=status)
        with pytest.raises(UploadRefused, match=WORDING.rerun["not_finished"]) as e:
            world.uploads.rerun(acc, job, "minimal")
        assert e.value.status == 409

    @pytest.mark.parametrize("style", ["mediapipe", "nope", ""])
    def test_only_an_offered_style(self, world, style):
        acc = world.account()
        first = world.album(acc)
        with pytest.raises(UploadRefused, match=WORDING.rerun["unknown_style"]) as e:
            world.uploads.rerun(acc, first, style)
        assert e.value.status == 422

    def test_another_users_album_is_not_found(self, world):
        first = world.album(world.account())
        with pytest.raises(KeyError):
            world.uploads.rerun(world.account(BOB), first, "minimal")
        with pytest.raises(KeyError):
            world.uploads.rerun(world.account(), "up-missing", "minimal")

    def test_the_spend_cap_holds(self, control_db_url, tmp_path):
        """R8: a re-run that would take the month past the cap is refused before anything is made."""
        world = World(control_db_url, tmp_path)
        one = world.uploads.estimate(3, 3).dollars
        capped = replace(LIMITS, spend_cap_dollars=round(one * 1.5, 4))     # room for the upload, not a re-run
        world.uploads = UploadService(world.db, world.store, capped, clock=lambda: world.clock)
        acc = world.account()
        first = world.album(acc)
        jobs = world.count(Job)
        with pytest.raises(SpendCapReached):
            world.uploads.rerun(acc, first, "minimal")
        assert world.count(Job) == jobs


class ut_RerunTwice:
    """W6b review (fit M3, hygiene M2): a double click or a retried POST is charged once."""

    @pytest.mark.parametrize("status", ["queued", "staging", "running", "loading"])
    def test_a_repeat_while_on_its_way_returns_the_same_album(self, world, status):
        acc = world.account()
        first = world.album(acc)
        new = world.uploads.rerun(acc, first, "minimal")
        world.finish(new, status)
        counts = (world.count(Job), world.count(Upload), world.uploads.quota.used_this_month(acc.id))
        assert world.uploads.rerun(acc, first, "minimal") == new
        assert (world.count(Job), world.count(Upload), world.uploads.quota.used_this_month(acc.id)) == counts

    def test_after_it_finished_a_new_one_is_made(self, world):
        acc = world.account()
        first = world.album(acc)
        new = world.uploads.rerun(acc, first, "minimal")
        world.finish(new, "failed")
        assert world.uploads.rerun(acc, first, "minimal") not in (new, first)

    def test_a_parallel_rerun_that_took_the_last_slot_is_seen_after_the_insert(self, world, monkeypatch):
        """Two re-runs at once both pass the first quota check; the check made with this one's row counted again
        refuses the one that would pass the limit, and its row is removed."""
        acc = world.account()
        first = world.album(acc)
        world.uploads.rerun(acc, first, "minimal")               # 2 of 3 albums used
        sneak = {"done": False}
        real_add = world.uploads._add_rerun_upload

        def a_parallel_one_lands_meanwhile(account, new_id, up, est, now):
            real_add(account, new_id, up, est, now)
            if not sneak["done"]:
                sneak["done"] = True
                with world.db.session() as s:                     # the other request's completed upload
                    s.add(Upload(id="up-parallel", account_id=account.id, files=[], n_photos=1, total_bytes=1,
                                 runner="modal_gpu", estimated_dollars=0.0, created_at=now, completed_at=now))
        monkeypatch.setattr(world.uploads, "_add_rerun_upload", a_parallel_one_lands_meanwhile)
        second = world.repo.list(acc.id)[0].job_id
        world.finish(second)
        jobs, uploads = world.count(Job), world.count(Upload)
        with pytest.raises(QuotaExceeded):
            world.uploads.rerun(acc, second, "default")
        assert (world.count(Job), world.count(Upload)) == (jobs, uploads + 1)    # only the parallel one stays


class ut_RerunCrashSafety:
    """W6b review (rules RULE-1, fit L3, hygiene M3/M4): the re-run's upload row is counted from its insert, and a
    failure while the run is made removes it again (and any job row left behind)."""

    def test_a_failure_making_the_run_leaves_nothing(self, world, monkeypatch):
        acc = world.account()
        first = world.album(acc)
        jobs, uploads = world.count(Job), world.count(Upload)

        def half_made(inputs, session):                       # the job row exists, then the run fails
            JobRepo(world.db).create(inputs.run_id, runner=inputs.runner, owner_id=inputs.owner_id)
            raise RuntimeError("the API tables are down")
        monkeypatch.setattr(world.uploads.runs, "create", half_made)
        with pytest.raises(RuntimeError):
            world.uploads.rerun(acc, first, "minimal")
        assert (world.count(Job), world.count(Upload)) == (jobs, uploads)
        assert world.uploads.quota.used_this_month(acc.id) == (1, 3)

    def test_a_step_plan_failure_leaves_nothing(self, world, monkeypatch):
        acc = world.account()
        first = world.album(acc)
        jobs, uploads = world.count(Job), world.count(Upload)

        def broken(*a, **k):
            raise RuntimeError("run_steps write failed")
        monkeypatch.setattr(world.uploads.runs._steps, "plan", broken)
        with pytest.raises(RuntimeError):
            world.uploads.rerun(acc, first, "minimal")
        assert (world.count(Job), world.count(Upload)) == (jobs, uploads)

    def test_a_crash_after_the_insert_counts_rather_than_runs_free(self, world, monkeypatch):
        """A process killed between the upload row and the run (no ``except`` runs): the row is already
        completed, so quota and spend count it; a queued job can never exist uncounted."""
        acc = world.account()
        first = world.album(acc)

        class Killed(BaseException):
            pass

        def killed(inputs, session):
            JobRepo(world.db).create(inputs.run_id, runner=inputs.runner, owner_id=inputs.owner_id)
            raise Killed()
        monkeypatch.setattr(world.uploads.runs, "create", killed)
        with pytest.raises(Killed):
            world.uploads.rerun(acc, first, "minimal")
        assert world.uploads.quota.used_this_month(acc.id) == (2, 6)
        assert world.uploads.spend.spent_this_month() == pytest.approx(2 * world.uploads.estimate(3, 1).dollars,
                                                                       abs=0.02)


class ut_RerunQuotaEdge:
    def test_photos_exactly_at_the_limit_are_allowed_one_more_is_not(self, control_db_url, tmp_path):
        world = World(control_db_url, tmp_path, replace(LIMITS, photos_per_month=6))
        acc = world.account()
        first = world.album(acc)                                   # 3 photos
        second = world.uploads.rerun(acc, first, "minimal")         # 6 of 6: exactly at the limit
        assert world.uploads.quota.used_this_month(acc.id) == (2, 6)
        world.finish(second)
        with pytest.raises(QuotaExceeded, match="photos"):
            world.uploads.rerun(acc, second, "default")


class ut_RerunWindow:
    """W6b review (fit M4): the album read tells the website until when, and in which styles, it can be re-run."""

    def test_a_finished_album_shows_its_window_and_the_other_styles(self, world):
        acc = world.account()
        first = world.album(acc)
        view = world.repo.album(acc.id, first)
        assert view.rerun_until == NOW + timedelta(days=LIMITS.rerun_days)
        assert view.rerun_styles == [s for s in LIMITS.rerun_styles if s != "default"]

    def test_a_rerun_counts_from_the_first_upload(self, world):
        acc = world.account()
        first = world.album(acc)
        world.clock = NOW + timedelta(days=2)
        second = world.uploads.rerun(acc, first, "minimal")
        world.finish(second)
        view = world.repo.album(acc.id, second)
        assert view.rerun_until == NOW + timedelta(days=LIMITS.rerun_days)
        assert view.rerun_styles == ["default"]

    @pytest.mark.parametrize("status", ["queued", "running", "failed"])
    def test_not_finished_has_none(self, world, status):
        acc = world.account()
        job = world.album(acc, status=status)
        view = world.repo.album(acc.id, job)
        assert (view.rerun_until, view.rerun_styles) == (None, [])

    def test_past_the_window_has_none(self, world):
        acc = world.account()
        first = world.album(acc)
        world.clock = NOW + timedelta(days=LIMITS.rerun_days, seconds=1)
        view = world.repo.album(acc.id, first)
        assert (view.rerun_until, view.rerun_styles) == (None, [])


class ut_RerunStyles:
    @pytest.mark.parametrize("style", LIMITS.rerun_styles)
    def test_every_offered_style_is_a_pipeline(self, style):
        assert SpecBuilder().spec(style).steps

    def test_a_rerun_needs_the_originals_kept(self):
        with pytest.raises(ValueError, match="rerun_days"):
            replace(LIMITS, rerun_days=LIMITS.retention_days + 1)


class ut_RerunRoute:
    @pytest.fixture
    def client(self, world, signer):
        return public_app(signer, world.accounts, uploads=world.uploads, albums=world.repo, limits=LIMITS,
                          clock=lambda: NOW)

    @staticmethod
    def auth(signer, who=ANN):
        return {"Authorization": f"Bearer {signer.token(sub=who[0], email=who[1])}"}

    def test_rerun_over_http(self, world, client, signer):
        first = world.album(world.account())
        r = client.post(f"/v1/albums/{first}/rerun", json={"style": "minimal"}, headers=self.auth(signer))
        assert r.status_code == 201, r.text
        new = r.json()
        assert new["status"] == "queued" and new["job_id"] != first
        album = client.get(f"/v1/albums/{new['job_id']}", headers=self.auth(signer)).json()
        assert (album["rerun_of"], album["style"]) == (first, "minimal")
        assert (album["rerun_until"], album["rerun_styles"]) == (None, [])        # queued: not re-runnable yet
        album = client.get(f"/v1/albums/{first}", headers=self.auth(signer)).json()
        assert album["rerun_styles"] == ["minimal"]
        assert datetime.fromisoformat(album["rerun_until"].replace("Z", "+00:00")).replace(
            tzinfo=timezone.utc) == NOW + timedelta(days=LIMITS.rerun_days)

    def test_a_double_post_makes_one_album(self, world, client, signer):
        first = world.album(world.account())
        a = client.post(f"/v1/albums/{first}/rerun", json={"style": "minimal"}, headers=self.auth(signer))
        b = client.post(f"/v1/albums/{first}/rerun", json={"style": "minimal"}, headers=self.auth(signer))
        assert a.status_code == b.status_code == 201 and a.json() == b.json()
        assert world.uploads.quota.used_this_month(ANN[0]) == (2, 6)

    def test_refusals_over_http(self, world, client, signer):
        first = world.album(world.account())
        world.account(BOB)
        post = lambda job, style="minimal", who=ANN: client.post(f"/v1/albums/{job}/rerun", json={"style": style},
                                                                 headers=self.auth(signer, who))
        assert post(first, who=BOB).status_code == 404
        r = post(first, "mediapipe")
        assert r.status_code == 422 and r.json()["detail"] == WORDING.rerun["unknown_style"]
        world.clock = NOW + timedelta(days=LIMITS.rerun_days + 1)
        r = post(first)
        assert r.status_code == 410 and r.json()["detail"] == WORDING.rerun["originals_gone"]
        world.clock = NOW
        r = post(first, "default")
        assert r.status_code == 422 and r.json()["detail"] == WORDING.rerun["same_style"]
        world.finish(post(first).json()["job_id"])
        world.finish(post(first).json()["job_id"])
        assert post(first).status_code == 429                     # 1 upload + 2 re-runs: the month's 3 albums
