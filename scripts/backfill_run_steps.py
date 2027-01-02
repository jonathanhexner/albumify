"""One-shot (spec-120 R17): copy each older run's recorded steps into ``run_steps``.

Before spec-120 W5 a run's steps were kept in ``jobs.progress["completed_steps"]`` (written as the run went) and
copied into ``pipeline_runs.completed_steps`` at the end. Each job without ``run_steps`` rows gets them from the job
row, else from its run row. Runs with no job (made before spec-116) keep their steps where they are; the app reads
those read-only. Idempotent: a job that has rows is skipped.

    .venv/Scripts/python scripts/backfill_run_steps.py            # dry run: counts only
    .venv/Scripts/python scripts/backfill_run_steps.py --apply    # write

Uses ``DATABASE_URL`` (Neon) when set, as the app does.
"""
from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

logger = logging.getLogger("backfill_run_steps")


@dataclass
class BackfillResult:
    copied: int = 0            # jobs that got rows
    had_rows: int = 0          # jobs that already had rows
    nothing_recorded: int = 0  # jobs with no recorded steps anywhere (never ran, or failed before a step)


def backfill(db, api_session, *, apply: bool) -> BackfillResult:
    from sqlalchemy import select

    from sim_bench.api.database.models import PipelineRun
    from sim_bench.control.models import Job
    from sim_bench.control.run_steps import RunStepRepo

    repo, res = RunStepRepo(db), BackfillResult()
    with db.read_session() as s:
        jobs = [(j.id, (j.progress or {}).get("completed_steps") or []) for j in s.scalars(select(Job))]
    for job_id, recorded in jobs:
        if repo.has_rows(job_id):
            res.had_rows += 1
            continue
        recorded = recorded or _run_steps(api_session, PipelineRun, job_id)
        if not recorded:
            res.nothing_recorded += 1
            continue
        if apply:
            repo.backfill(job_id, recorded)
        res.copied += 1
    return res


def _run_steps(api_session, run_model, job_id: str) -> list:
    """The steps the API's run row recorded (runs from before spec-117 wrote them there only)."""
    run = api_session.get(run_model, job_id)
    return list(run.completed_steps or []) if run is not None else []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write the rows (default: dry run)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    from sim_bench.storage.database import load_env
    load_env()
    from sim_bench.api.database.session import get_session_direct
    from sim_bench.control.db import ControlDB

    session = get_session_direct()
    try:
        res = backfill(ControlDB(), session, apply=a.apply)
    finally:
        session.close()
    logger.info("%s: %d jobs copied, %d already had rows, %d had no recorded steps",
                "applied" if a.apply else "dry run", res.copied, res.had_rows, res.nothing_recorded)
    return 0


if __name__ == "__main__":
    sys.exit(main())
