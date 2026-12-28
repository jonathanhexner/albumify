"""The one place a run is created (spec-120 R16), for every entry point: the owner's Run button and a public upload.

    RunRecords.create(RunInputs, api_session, create_job=None) -> run id

        1. the ``jobs`` row          ``create_job()`` when the caller has its own checks (the owner's path:
                                      ``JobService.create``, which holds the spend cap); else ``JobRepo.create``
        2. on the job                 the fixed run spec (``jobs.run_spec``), ``jobs.rerun_of`` for a public re-run,
                                      ``jobs.name`` (a public album's name, T6.7a),
                                      and one ``run_steps`` row per planned step, ``pending``; one transaction
        3. the album and the run      an ``albums`` row (new, or the owner's existing one) and the ``pipeline_runs``
                                      row with the same id; the worker writes the album's rows behind it

If 2 or 3 fails, the job is deleted again (its step rows go with it): a run is created whole or not at all. The job
tables and the API tables are one database on Neon (spec-117 R2) but two files on a PC without ``DATABASE_URL``,
so this is undo-on-failure, not one transaction.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

from sqlalchemy.orm import Session

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import JobRepo
from sim_bench.control.models import Job
from sim_bench.control.run_steps import RunStepRepo
from sim_bench.pipeline.run_spec import RunSpec

logger = logging.getLogger(__name__)

__all__ = ["RunInputs", "RunRecords"]


@dataclass(frozen=True)
class RunInputs:
    run_id: str
    runner: str
    spec: RunSpec                                  # steps + step configs, fixed now; the worker runs exactly this
    pipeline: str = "default"                      # the job's pipeline name (``default``, ``minimal``)
    album_id: Optional[str] = None                 # the owner's existing album; None = a new one
    album_name: Optional[str] = None               # a new album's name
    album_source: Optional[str] = None             # a new album's source (``upload:<id>``)
    owner_id: Optional[str] = None                 # the public account; None = the owner's own run
    n_inputs: int = 0
    source: Optional[str] = None                   # the job's source
    shown_step_configs: Dict[str, dict] = field(default_factory=dict)   # ``pipeline_runs.step_configs`` (overrides)
    rerun_of: Optional[str] = None                 # a public re-run (spec-120 R12): the album it re-runs
    name: Optional[str] = None                     # a public album's name (``jobs.name``, T6.7a); None = by dates


class RunRecords:
    def __init__(self, db: ControlDB):
        self.db = db
        self._jobs = JobRepo(db)
        self._steps = RunStepRepo(db)

    def create(self, inputs: RunInputs, api_session: Session, *,
               create_job: Optional[Callable[[], object]] = None) -> str:
        """Create the run whole; returns its id. ``api_session`` is the caller's session on the API tables (it is
        committed here). Raises what the job's own checks raise, before anything is left behind."""
        from sim_bench.api.database.models import Album, PipelineRun

        run_id = inputs.run_id
        if create_job is not None:
            create_job()
        else:
            self._jobs.create(run_id, runner=inputs.runner, pipeline=inputs.pipeline, source=inputs.source,
                              owner_id=inputs.owner_id, n_inputs=inputs.n_inputs)
        try:
            with self.db.session() as s:
                job = s.get(Job, run_id)
                job.run_spec = inputs.spec.to_dict()
                job.rerun_of = inputs.rerun_of
                job.name = inputs.name
                self._steps.plan(run_id, inputs.spec.steps, session=s)
            album_id = inputs.album_id
            if album_id is None:
                album_id = str(uuid.uuid4())
                api_session.add(Album(id=album_id, name=inputs.album_name or "Album",
                                      source_path=inputs.album_source or "", image_count=inputs.n_inputs))
            api_session.add(PipelineRun(id=run_id, album_id=album_id, pipeline_name=f"{inputs.pipeline}_pipeline",
                                        steps=list(inputs.spec.steps),
                                        step_configs=inputs.shown_step_configs or {},
                                        fail_fast=inputs.spec.fail_fast, status="pending"))
            api_session.commit()
        except Exception:
            api_session.rollback()
            self._undo(run_id)
            raise
        logger.info("run %s created: %d planned steps, owner %s", run_id, len(inputs.spec.steps),
                    "public" if inputs.owner_id else "the owner")
        return run_id

    def _undo(self, run_id: str) -> None:
        try:
            with self.db.session() as s:
                job = s.get(Job, run_id)
                if job is not None:
                    s.delete(job)
        except Exception as e:
            logger.error("run %s: half-made job not removed: %s", run_id, type(e).__name__)
