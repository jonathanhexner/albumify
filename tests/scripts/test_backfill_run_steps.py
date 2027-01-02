"""spec-120 R17: older runs' recorded steps are copied into ``run_steps`` once (scripts/backfill_run_steps.py)."""
from __future__ import annotations

from sqlalchemy.orm import sessionmaker

from scripts import backfill_run_steps

from sim_bench.api.database.models import Album, Base, PipelineRun
from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.control.run_steps import RunStepRepo

STEP = {"step": "discover_images", "duration_ms": 5, "status": "completed", "error": None}


def test_each_older_job_gets_its_steps_once(control_db_url):
    db = ControlDB(control_db_url)
    Base.metadata.create_all(db.engine)
    session = sessionmaker(bind=db.engine)()
    repo = JobRepo(db)
    repo.create("from_job_row", runner="local")
    repo.set_progress("from_job_row", {"stage": "done", "completed_steps": [STEP]}, heartbeat=False)
    repo.create("from_run_row", runner="modal_gpu")
    session.add(Album(id="alb", name="Trip", source_path="D:/Trip"))
    session.add(PipelineRun(id="from_run_row", album_id="alb", completed_steps=[STEP, {**STEP, "step": "select_best"}]))
    session.commit()
    repo.create("never_ran", runner="local")
    repo.create("new_style", runner="local")
    RunStepRepo(db).plan("new_style", ["discover_images"])

    dry = backfill_run_steps.backfill(db, session, apply=False)
    assert (dry.copied, dry.had_rows, dry.nothing_recorded) == (2, 1, 1)
    assert not RunStepRepo(db).has_rows("from_job_row")                 # a dry run writes nothing

    res = backfill_run_steps.backfill(db, session, apply=True)
    assert res.copied == 2
    assert RunStepRepo(db).done("from_job_row") == [STEP]
    assert [d["step"] for d in RunStepRepo(db).done("from_run_row")] == ["discover_images", "select_best"]
    again = backfill_run_steps.backfill(db, session, apply=True)
    assert (again.copied, again.had_rows) == (0, 3)
    session.close()
