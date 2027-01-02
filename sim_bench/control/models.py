"""Control-plane DB models (spec-112 A2): jobs + the rows behind each album.

Portable SQLAlchemy types only -- the same models run on a local SQLite file (Phase A) and on
Neon Postgres (Phase B). Every product row is keyed by ``job_id``. This metadata is separate from
``sim_bench.db`` (api/database/models.py, Alembic) and from the per-run ``run_db`` schema; the
three must not be cross-imported.

spec-117 (supersedes spec-112 AC7): the worker writes the job's status, progress and heartbeat and, once the
pipeline is done, the result rows itself (``serving/worker_persister.py``), so a run survives the PC going away.
The worker's credentials live in the Modal secret ``albumify-cloud`` only.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

__all__ = ["ControlBase", "Job", "JobEvent", "Photo", "Face", "Person", "Scene", "UserEdit",
           "Account", "Invite", "ContentReport", "Upload", "RunStep", "ShareLink"]


class ControlBase(DeclarativeBase):
    pass


class Job(ControlBase):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    runner: Mapped[str] = mapped_column(String(16), nullable=False)
    pipeline: Mapped[str] = mapped_column(String(32), nullable=False, default="default")
    source: Mapped[Optional[str]] = mapped_column(Text)          # where the inputs came from
    n_inputs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[Optional[str]] = mapped_column(Text)
    failed_step: Mapped[Optional[str]] = mapped_column(String(64))
    theme: Mapped[Optional[dict]] = mapped_column(JSON)          # album_theme (spec-108)
    tag: Mapped[Optional[str]] = mapped_column(String(64))       # e.g. regression:slovakia (spec-114)
    worker: Mapped[Optional[str]] = mapped_column(String(128))   # host:pid:start of the process running it
    album_created_at: Mapped[Optional[str]] = mapped_column(String(40))
    # spec-117: live state, written by the worker (DbProgressWriter); the app reads only this row
    progress: Mapped[Optional[dict]] = mapped_column(JSON)       # stage, current step, fraction, n of N, steps done
    heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    call_id: Mapped[Optional[str]] = mapped_column(String(128))  # Modal function call id of a detached L4 run
    gpu: Mapped[Optional[str]] = mapped_column(String(32))       # the GPU the run got (L4, A10G)
    # spec-120 R4: the public account that owns the job; NULL = the owner's own runs (Streamlit app, regression)
    owner_id: Mapped[Optional[str]] = mapped_column(String(128), index=True)
    # spec-120 R16: the run spec (steps + step configs) fixed when the run is created; the worker runs exactly this
    run_spec: Mapped[Optional[dict]] = mapped_column(JSON)
    # spec-120 R12: the public album this job re-runs (same originals, another style); NULL = not a re-run
    rerun_of: Mapped[Optional[str]] = mapped_column(String(64))
    # spec-120 R13: when the account deleted this public album; every public read skips it, it can be restored for
    # restore_days (30), then the daily sweep purges it; NULL = not deleted
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # spec-120 T6.7a: the album's name as the user gave it at upload (owner decision 25: optional); NULL = named by
    # its photos' dates when read (``public_api/names.py``). A re-run copies the name of the album it re-runs.
    name: Mapped[Optional[str]] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class JobEvent(ControlBase):
    __tablename__ = "job_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)    # status | info | error
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")

    __table_args__ = (Index("ix_job_events_job", "job_id", "id"),)


class Photo(ControlBase):
    """One staged input photo. ``in_album`` False = removed before the album saw it (SIGHTING-128);
    its ``decisions`` still say why."""

    __tablename__ = "photos"

    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    photo_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    input_key: Mapped[Optional[str]] = mapped_column(String(512))     # e.g. input/a.jpg
    display_key: Mapped[Optional[str]] = mapped_column(String(512))   # e.g. display/a.jpg (every photo, spec-120)
    # spec-120 R10: the 2048 px copy for the full view, made at staging (public uploads only); None = no view copy
    view_key: Mapped[Optional[str]] = mapped_column(String(512))      # e.g. view/a.jpg
    taken_at: Mapped[Optional[str]] = mapped_column(String(40))       # ISO 8601, EXIF local time
    lat: Mapped[Optional[float]] = mapped_column(Float)
    lon: Mapped[Optional[float]] = mapped_column(Float)
    in_album: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[Optional[str]] = mapped_column(String(16))         # pick | near_dup | ... | None
    reason_detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    beaten_by: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    beat: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    promotable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pick_order: Mapped[Optional[int]] = mapped_column(Integer)
    scene_id: Mapped[Optional[int]] = mapped_column(Integer)          # album (canonical) scene id
    scene_label: Mapped[Optional[int]] = mapped_column(Integer)       # raw clusterer label
    caption: Mapped[str] = mapped_column(Text, nullable=False, default="")
    composite: Mapped[Optional[float]] = mapped_column(Float)
    iqa: Mapped[Optional[float]] = mapped_column(Float)
    ava: Mapped[Optional[float]] = mapped_column(Float)
    sharpness: Mapped[Optional[float]] = mapped_column(Float)
    occlusion: Mapped[Optional[float]] = mapped_column(Float)
    tilt: Mapped[Optional[float]] = mapped_column(Float)
    tilt_confidence: Mapped[Optional[float]] = mapped_column(Float)
    decisions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    __table_args__ = (Index("ix_photos_job_status", "job_id", "status"),)


class Face(ControlBase):
    __tablename__ = "faces"

    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    face_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    photo_id: Mapped[str] = mapped_column(String(255), nullable=False)
    person_id: Mapped[Optional[int]] = mapped_column(Integer)
    bbox: Mapped[list] = mapped_column(JSON, nullable=False)          # [x1, y1, x2, y2] px
    det_score: Mapped[Optional[float]] = mapped_column(Float)
    blur_score: Mapped[Optional[float]] = mapped_column(Float)
    pose: Mapped[Optional[list]] = mapped_column(JSON)                # [yaw, pitch, roll]
    is_core: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rejection_reason: Mapped[Optional[str]] = mapped_column(String(64))
    crop_key: Mapped[Optional[str]] = mapped_column(String(512))      # e.g. faces/12.jpg

    __table_args__ = (Index("ix_faces_job_photo", "job_id", "photo_id"),
                      Index("ix_faces_job_person", "job_id", "person_id"))


class Person(ControlBase):
    __tablename__ = "job_people"   # spec-117 R2: the API owns ``people``; both live in one database

    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    person_id: Mapped[str] = mapped_column(String(64), primary_key=True)   # album id, person_<n>
    cluster_id: Mapped[Optional[int]] = mapped_column(Integer)
    face_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sample_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    label: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # album order
    # spec-120 R12: the user marked this group "not a person"; public reads leave it out. NULL (rows from before the
    # column, added by ``_add_missing_columns``) = False
    not_a_person: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True, default=False)


class Scene(ControlBase):
    __tablename__ = "scenes"

    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    scene_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    n_photos: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_picks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    start_at: Mapped[Optional[str]] = mapped_column(String(40))
    end_at: Mapped[Optional[str]] = mapped_column(String(40))


class UserEdit(ControlBase):
    """An owner's change on top of the curation. Applied in order when the album is built (promote, demote,
    rename: ``album_builder``). spec-120 R12: a public user's people edits (rename, merge, not_a_person) change the
    job's rows at once and are logged here in the same transaction, for the record and a later undo."""

    __tablename__ = "user_edits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)    # promote | demote | rename | merge | not_a_person
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    __table_args__ = (Index("ix_user_edits_job", "job_id", "id"),)


# --- spec-120: public accounts ------------------------------------------------------------------------------

class Account(ControlBase):
    """A signed-in user of the public site. ``id`` is the sign-in provider's user id (the token's ``sub``)."""

    __tablename__ = "accounts"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)   # lower-case
    face_consent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # spec-122 R3: the beta terms agreed, recorded with face-grouping consent (kept if face grouping is withdrawn)
    terms_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # spec-120 R13: the user deleted the account; every album is hidden with it, signing in within restore_days
    # offers to restore it, then the daily sweep removes the account and everything in it; NULL = active
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class Invite(ControlBase):
    """An email allowed to create an account while signup is invite-only (spec-120 R2)."""

    __tablename__ = "invites"

    email: Mapped[str] = mapped_column(String(320), primary_key=True)              # lower-case
    invited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ContentReport(ControlBase):
    """A user's report about a photo in an album (spec-120 R15)."""

    __tablename__ = "content_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[str] = mapped_column(String(64), nullable=False)
    photo_id: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # spec-122 T0.5: where the reporter may be answered (optional, an email or a phone number); purged with the report
    contact: Mapped[Optional[str]] = mapped_column(String(320))


class Upload(ControlBase):
    """One upload from the public site (spec-120 R5-R8): created with its files' names, sizes and types, the
    browser PUTs each file to R2 ``uploads/<id>/<key>``, then ``complete`` checks them and queues job ``id``.
    Quota and spend are counted over completed uploads."""

    __tablename__ = "uploads"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)                 # = the job id once complete
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    files: Mapped[list] = mapped_column(JSON, nullable=False)       # [{name, key, size, content_type}]
    n_photos: Mapped[int] = mapped_column(Integer, nullable=False)
    total_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)          # up to 6 GB: past 32 bits
    runner: Mapped[str] = mapped_column(String(16), nullable=False)
    estimated_dollars: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # spec-120 R12: a re-run's upload row (counted in quota and spend like any upload) uses the originals of this
    # earlier upload, ``uploads/<originals_of>/``; NULL = its own originals
    originals_of: Mapped[Optional[str]] = mapped_column(String(64))
    # spec-120 T6.7a: the trip name given with the upload (optional, cleaned); copied to ``jobs.name`` at complete
    name: Mapped[Optional[str]] = mapped_column(String(128))
    # spec-120 R14: when the retention sweep deleted the originals (R2 ``uploads/<id>/``, 7 days after upload);
    # NULL = still kept. A re-run of an album whose originals are gone is refused (410)
    originals_deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_uploads_account_completed", "account_id", "completed_at"),
                      Index("ix_uploads_completed", "completed_at"))


class RunStep(ControlBase):
    """One planned step of a run (spec-120 R17): written as ``pending`` when the run is created, then by the worker
    when the step starts and ends. The one per-step record; ``jobs.progress`` keeps only the live in-step state.
    ``checkpoint_key`` is where the run's state after this step is stored (R2), for resuming a crashed run from its
    last completed step; empty until checkpoints are written (spec-121)."""

    __tablename__ = "run_steps"

    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)            # 0-based order of execution
    step: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")  # pending|running|completed|failed
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer)
    error: Mapped[Optional[str]] = mapped_column(Text)
    peak_rss_mb: Mapped[Optional[int]] = mapped_column(Integer)    # SIGHTING-168: the step's peak process RSS
    checkpoint_key: Mapped[Optional[str]] = mapped_column(String(512))   # where the state after this step is saved (spec-121)


class ShareLink(ControlBase):
    """An album's one share link (spec-123 R1): anyone with ``token`` sees the album's Best ``best`` picks minus
    ``hidden``, without an account. Turning the link off deletes the row (a new link gets a new token); deleting the
    album or the account deletes it too, and a purge removes it with the job (``ON DELETE CASCADE``)."""

    __tablename__ = "share_links"

    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    token: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)   # 192 random bits, URL-safe
    best: Mapped[int] = mapped_column(Integer, nullable=False)                   # one of Limits.best_sizes
    hidden: Mapped[list] = mapped_column(JSON, nullable=False, default=list)     # photo ids the owner left out
    people: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)  # named people shown (off)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))  # NULL = until turned off
