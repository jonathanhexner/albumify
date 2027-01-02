"""A small world of public albums on the job tables (spec-120 W6a): photos with moments, faces, job_people,
run_steps and the ``albums`` row, in one database as on Neon (spec-117 R2). Shared by ``test_isolation.py`` and
``test_album_reads.py``; not collected itself.

Album ``a1`` (ann) is made so every reason has a photo:

    moment 0   p00 pick that beat p01 p02 p03 (near_dup)          "Best of 4 nearly the same"
    moment 1   p10 the only photo                                  "Only photo of this moment"
    moment 2   p20 > p21 > p22 picks, p23 not_selected            "Best of" / "2nd best of" / "One of the best of"
    no moment  p90 pick; p95 set aside; p99 removed before the album
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional, Sequence, Tuple

from sqlalchemy.orm import sessionmaker

from sim_bench.api.database.models import Album, Base, PipelineRun
from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import STAGE_UPLOAD
from sim_bench.control.models import Face, Job, Person, Photo, RunStep
from sim_bench.public_api.accounts import AccountRepo
from sim_bench.public_api.album_repo import PublicAlbumRepo
from sim_bench.public_api.auth import Claims
from sim_bench.public_api.limits import load_limits

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
ANN, BOB = "user_ann", "user_bob"
EMAILS = {ANN: "ann@example.com", BOB: "bob@example.com"}

PICK, NEAR, NOT_SEL, ASIDE = "pick", "near_dup", "not_selected", "set_aside"

# photo_id, status, scene_id, composite, taken_at, beat (near-dups it beat)
A1_PHOTOS: List[Tuple[str, Optional[str], Optional[int], Optional[float], Optional[str], list]] = [
    ("p00", PICK, 0, 0.95, "2026-08-09T09:12:05", ["p01", "p02", "p03"]),
    ("p01", NEAR, 0, 0.80, "2026-08-09T09:12:06", []),
    ("p02", NEAR, 0, 0.70, "2026-08-09T09:12:07", []),
    ("p03", NEAR, 0, 0.60, "2026-08-09T09:12:08", []),
    ("p10", PICK, 1, 0.60, "2026-08-09T11:00:00", []),
    ("p20", PICK, 2, 0.90, "2026-08-10T10:00:00", []),
    ("p21", PICK, 2, 0.85, "2026-08-10T10:05:00", []),
    ("p22", PICK, 2, 0.75, "2026-08-10T10:10:00", []),
    ("p23", NOT_SEL, 2, 0.50, "2026-08-10T10:15:00", []),
    ("p90", PICK, -1, 0.40, None, []),
    ("p95", ASIDE, None, 0.30, "2026-08-11T08:00:00", []),
    ("p99", None, None, None, "2026-08-11T08:01:00", []),
]

# person_id, cluster_id, label, faces: (face_id, photo_id, is_core, det_score, has_crop)
A1_PEOPLE = [
    ("person_1", 1, "", [(1, "p00", False, 0.99, True), (2, "p10", True, 0.80, True), (3, "p20", True, 0.90, True),
                         (4, "p20", False, 0.70, True), (5, "p21", False, 0.60, True)]),
    ("person_2", 2, "Leo", [(6, "p22", False, 0.95, False), (7, "p23", False, 0.50, True)]),
    ("person_3", 3, "", [(8, "p90", True, 0.90, False)]),
]

A1_STEPS = ["discover_images", "score_iqa", "select_best"]


@dataclass
class World:
    db: ControlDB
    repo: PublicAlbumRepo
    accounts: AccountRepo
    sessions: sessionmaker
    jobs: List[str] = field(default_factory=list)

    @property
    def engine(self):
        return self.db.engine

    def account(self, sub: str) -> str:
        self.accounts.invite(EMAILS[sub])
        self.accounts.get_or_create(Claims(sub, EMAILS[sub]))
        return sub

    def album(self, job_id: str, owner: Optional[str], *, status: str = "succeeded", when: datetime = T0,
              photos: Sequence = (), people: Sequence = (), steps: Sequence[Tuple[str, str]] = (),
              views: bool = True, error: Optional[str] = None, failed_step: Optional[str] = None,
              step_error: Optional[str] = None) -> str:
        with self.sessions() as s:
            s.add(Album(id=f"alb-{job_id}", name=f"Trip {job_id}", source_path=f"upload:{job_id}"))
            s.add(PipelineRun(id=job_id, album_id=f"alb-{job_id}", status="completed"))
            s.commit()
        with self.db.session() as s:
            s.add(Job(id=job_id, status=status, runner="modal_gpu", owner_id=owner, n_inputs=len(photos),
                      created_at=when, error=error, failed_step=failed_step, name=f"Trip {job_id}"))
            s.flush()
            for pid, st, scene, comp, taken, beat in photos:
                s.add(Photo(job_id=job_id, photo_id=pid, input_key=f"0123456789abcdef/{pid}.jpg",
                            display_key=f"display/{pid}.jpg", view_key=f"view/{pid}.jpg" if views else None,
                            taken_at=taken, in_album=st is not None, status=st, scene_id=scene, composite=comp,
                            iqa=comp, ava=comp, beat=list(beat), beaten_by=["p00"] if st == NEAR else [],
                            reason_detail="IQA 0.05 < 0.20" if st is None else "",
                            decisions=[{"step": "score_iqa", "reason": "kept"}]))
            for i, (person_id, cluster, label, faces) in enumerate(people):
                s.add(Person(job_id=job_id, person_id=person_id, cluster_id=cluster, face_count=len(faces),
                             label=label, position=i))
                for face_id, photo_id, core, det, crop in faces:
                    s.add(Face(job_id=job_id, face_id=face_id, photo_id=photo_id, person_id=cluster, bbox=[0, 0, 9, 9],
                               det_score=det, is_core=core, crop_key=f"faces/{face_id}.jpg" if crop else None))
            for pos, (step, st) in enumerate(steps):
                done = st == "completed"
                s.add(RunStep(job_id=job_id, position=pos, step=step, status=st,
                              started_at=when + timedelta(seconds=pos) if st != "pending" else None,
                              ended_at=when + timedelta(seconds=pos + 1) if done else None,
                              duration_ms=1000 if done else None, error=step_error if st == "failed" else None))
        self.jobs.append(job_id)
        return job_id


def big_photos(n_scenes: int = 20, per_scene: int = 3, n_dropped: int = 10):
    """``n_scenes * per_scene`` picks (enough for Best 50) plus some near-duplicates."""
    out = []
    for sc in range(n_scenes):
        for k in range(per_scene):
            out.append((f"s{sc:02d}_{k}", PICK, sc, round(0.99 - 0.01 * (sc * per_scene + k) / 2, 4),
                        f"2026-08-{1 + sc // 5:02d}T{10 + k:02d}:{sc:02d}:00", []))
    for d in range(n_dropped):
        out.append((f"d{d:02d}", NEAR, d % n_scenes, 0.1, None, []))
    return out


def make_world(url: str, clock: Optional[Callable[[], datetime]] = None) -> World:
    """``clock``: the repository's time (``user_edits.ts``, the re-run window); None = the real time."""
    db = ControlDB(url)
    Base.metadata.create_all(db.engine)            # the API tables (albums, pipeline_runs) beside the job tables
    sessions = sessionmaker(bind=db.engine, expire_on_commit=False)
    repo = PublicAlbumRepo(sessions, limits=load_limits(), **({"clock": clock} if clock else {}))
    w = World(db=db, repo=repo, accounts=AccountRepo(db),
              sessions=sessions)
    w.account(ANN)
    w.account(BOB)
    done = [(s, "completed") for s in A1_STEPS]
    w.album("a1", ANN, photos=A1_PHOTOS, people=A1_PEOPLE, steps=done)
    w.album("a2", ANN, when=T0 + timedelta(days=1), photos=big_photos(), steps=done)
    w.album("b1", BOB, photos=A1_PHOTOS[:3], people=A1_PEOPLE[:1], steps=done)
    w.album("own", None, photos=A1_PHOTOS[:2], steps=done)                 # the owner's own run: nobody's here
    w.album("run1", ANN, status="running", when=T0 + timedelta(hours=1),
            steps=[("discover_images", "completed"), ("score_iqa", "completed"), ("cluster_faces", "running"),
                   ("select_best", "pending")])
    w.album("fail1", ANN, status="failed", when=T0 + timedelta(hours=2), error="preparing the photos failed: x",
            failed_step=STAGE_UPLOAD,
            steps=[("discover_images", "failed")])
    w.album("noview", ANN, when=T0 - timedelta(days=1), photos=A1_PHOTOS[:5], views=False, steps=done)
    return w
