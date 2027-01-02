"""What the website receives from the public API (spec-120). Grows step by step (W1: the account; W3: uploads;
W6a: albums, photos with signed links, people, developer data, this month's usage; W6b: people edits, re-run;
W6c: deleted albums and accounts; spec-122 W0: upload limits on the account, the beta terms, re-signed upload
links, a trip name at complete, save links, link expiry on people, a contact on reports)."""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Annotated, Any, Dict, List, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from sim_bench.control.models import Account, ContentReport, Job, Person, Photo
from sim_bench.public_api.limits import Limits, load_limits, upload_limits

if TYPE_CHECKING:
    from sim_bench.public_api.album_repo import AlbumView, DeveloperView, PersonView, PhotoView, Progress
    from sim_bench.public_api.upload_links import Resigned
    from sim_bench.public_api.uploads import UploadTicket

__all__ = ["AccountOut", "UsageOut", "UploadLimitsOut", "CompleteIn", "ResignIn", "IndexedFileOut", "ResignedOut",
           "SaveLinkOut", "FileSpec", "UploadIn", "SignedFileOut", "EstimateOut", "UploadTicketOut",
           "UploadCompleteOut", "StepOut", "ProgressOut", "AlbumOut", "PhotoOut", "PhotosOut", "PersonOut",
           "DeveloperPhotoOut", "StepTimingOut", "DeveloperOut", "RenameIn", "MergeIn", "RerunIn", "ReportIn",
           "ReportOut"]


class UsageOut(BaseModel):
    """This calendar month's quota (UTC), counted over completed uploads (R7)."""
    albums_used: int
    albums_limit: int
    photos_used: int
    photos_limit: int
    resets_on: date


class UploadLimitsOut(BaseModel):
    """spec-122 T0.1: what an upload is checked against before anything is sent (``limits.upload_limits``)."""
    max_photos: int
    max_file_mb: float
    max_total_gb: float
    types: List[str]
    content_types: Dict[str, str]             # lower-case extension with the dot -> the content type signed for it
    restore_days: int
    upload_url_minutes: float

    @classmethod
    def of(cls, limits: Limits) -> "UploadLimitsOut":
        return cls(**upload_limits(limits))


class AccountOut(BaseModel):
    id: str
    email: str
    face_consent: bool
    face_consent_at: Optional[datetime] = None
    terms_accepted_at: Optional[datetime] = None   # spec-122 R3: the beta terms, agreed with face grouping
    created_at: datetime
    usage: Optional[UsageOut] = None          # on GET /v1/me
    limits: Optional[UploadLimitsOut] = None  # on GET /v1/me (spec-122 T0.1)
    deleted_at: Optional[datetime] = None     # W6c: the account was deleted; the website offers to restore it
    restore_until: Optional[datetime] = None  # until then (POST /v1/me/restore); after it everything is removed

    @classmethod
    def of(cls, account: Account, usage: Optional[UsageOut] = None, restore_until: Optional[datetime] = None,
           limits: Optional[UploadLimitsOut] = None) -> "AccountOut":
        return cls(id=account.id, email=account.email, face_consent=account.face_consent_at is not None,
                   face_consent_at=account.face_consent_at, terms_accepted_at=account.terms_accepted_at,
                   created_at=account.created_at, usage=usage, limits=limits, deleted_at=account.deleted_at,
                   restore_until=restore_until)


class FileSpec(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    size: int = Field(ge=0)                                   # bytes, as the browser's File.size reports it
    content_type: Optional[str] = Field(default=None, max_length=100)


class UploadIn(BaseModel):
    files: List[FileSpec]
    # T6.7a: the trip name (optional; empty = named by the photos' dates); cleaned and checked by UploadService
    name: Optional[str] = Field(default=None, max_length=4 * load_limits().max_album_name)


class SignedFileOut(BaseModel):
    name: str
    url: str
    content_type: str          # send exactly this Content-Type header with the PUT, or R2 refuses it


class EstimateOut(BaseModel):
    runner: str
    upload_minutes: float
    processing_minutes: float


class UploadTicketOut(BaseModel):
    upload_id: str
    n_photos: int
    total_bytes: int
    estimate: EstimateOut
    expires_at: datetime
    files: List[SignedFileOut]

    @classmethod
    def of(cls, t: "UploadTicket") -> "UploadTicketOut":
        e = t.estimate
        return cls(upload_id=t.upload_id, n_photos=t.n_photos, total_bytes=t.total_bytes,
                   estimate=EstimateOut(runner=e.runner, upload_minutes=e.upload_minutes,
                                        processing_minutes=e.processing_minutes),
                   expires_at=t.expires_at,
                   files=[SignedFileOut(name=f.name, url=f.url, content_type=f.content_type) for f in t.files])


class UploadCompleteOut(BaseModel):
    job_id: str
    status: str


class CompleteIn(BaseModel):
    """spec-122 T0.2: the body of ``POST /v1/uploads/{id}/complete`` is optional; a name given replaces the one given
    at create ("" = named by the photos' dates)."""
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = Field(default=None, max_length=4 * load_limits().max_album_name)


class ResignIn(BaseModel):
    """spec-122 T0.2: the files still to send, by their index in the upload."""
    model_config = ConfigDict(extra="forbid")
    missing: List[int] = Field(min_length=1, max_length=load_limits().max_photos)


class IndexedFileOut(SignedFileOut):
    index: int


class ResignedOut(BaseModel):
    expires_at: datetime
    files: List[IndexedFileOut]

    @classmethod
    def of(cls, r: "Resigned") -> "ResignedOut":
        return cls(expires_at=r.expires_at, files=[IndexedFileOut(index=f.index, name=f.name, url=f.url,
                                                                  content_type=f.content_type) for f in r.files])


class SaveLinkOut(BaseModel):
    """spec-122 T0.3 (R8): a short-lived link that downloads the photo's high-quality copy (no location) as a file."""
    url: str
    filename: str
    expires_at: datetime


# --- W6a: albums ------------------------------------------------------------------------------------------------

class StepOut(BaseModel):
    step: str
    status: str                               # pending | running | completed | failed


class ProgressOut(BaseModel):
    state: str                                # queued | staging | running | loading | done | failed
    steps: List[StepOut]                      # in run order
    done: int
    total: int
    fraction: float

    @classmethod
    def of(cls, p: "Progress") -> "ProgressOut":
        return cls(state=p.state, steps=[StepOut(step=s.step, status=s.status) for s in p.steps], done=p.done,
                   total=p.total, fraction=p.fraction)


class AlbumOut(BaseModel):
    job_id: str
    name: Optional[str] = None
    status: str                               # the job's status
    state: str                                # what the website shows: queued ... done | failed
    created_at: datetime
    n_photos: int
    n_picks: int
    error: Optional[str] = None               # why it failed, in fixed public words
    progress: Optional[ProgressOut] = None    # GET /v1/albums/{id} only
    style: Optional[str] = None               # the style (pipeline) it was made with
    rerun_of: Optional[str] = None            # the album this one re-runs; null = made from its own upload
    rerun_until: Optional[datetime] = None    # a re-run is offered until then; null = it cannot be re-run
    rerun_styles: List[str] = []              # the styles it can be re-run in (never its own); [] = none
    # a re-run costs one of the month's albums and n_photos of its photos (GET /v1/me usage shows what is left)
    deleted_at: Optional[datetime] = None     # W6c: only in GET /v1/albums?deleted=true
    restore_until: Optional[datetime] = None  # a deleted album can be restored until then

    @classmethod
    def of(cls, a: "AlbumView") -> "AlbumOut":
        return cls(job_id=a.job_id, name=a.name, status=a.status, state=a.state, created_at=a.created_at,
                   n_photos=a.n_photos, n_picks=a.n_picks, error=a.error,
                   progress=ProgressOut.of(a.progress) if a.progress else None, style=a.style,
                   rerun_of=a.rerun_of, rerun_until=a.rerun_until, rerun_styles=list(a.rerun_styles),
                   deleted_at=a.deleted_at, restore_until=a.restore_until)


class PhotoOut(BaseModel):
    photo_id: str
    rank: Optional[int] = None                # 1-based position in this answer; null for a photo not picked
    picked: bool
    reason: str
    scene: Optional[int] = None               # moment number, 0 = the trip's first (the website shows scene + 1)
    taken_at: Optional[str] = None
    display_url: Optional[str] = None         # signed, expires at links_expire_at
    view_url: Optional[str] = None            # 2048 px copy; null when the album has no view copies

    @classmethod
    def of(cls, p: "PhotoView", display_url: Optional[str], view_url: Optional[str]) -> "PhotoOut":
        return cls(photo_id=p.photo_id, rank=p.rank, picked=p.picked, reason=p.reason, scene=p.scene,
                   taken_at=p.taken_at, display_url=display_url, view_url=view_url)


class PhotosOut(BaseModel):
    best: Union[int, str]                     # 5, 10, 20, 30, 50 or "all"
    n_photos: int
    n_picks: int
    n_scenes: int                             # moments in this answer
    n_scenes_total: int                       # moments of the album
    short: bool                               # fewer picks than best: every pick is shown
    links_expire_at: datetime
    photos: List[PhotoOut]


class PersonOut(BaseModel):
    person_id: str
    name: Optional[str] = None
    face_count: int
    image_count: int
    small: bool                               # listed under "Smaller groups"
    crop_url: Optional[str] = None            # signed face-crop thumbnail
    links_expire_at: Optional[datetime] = None   # spec-122 T0.3: when crop_url expires (always set by the route)

    @classmethod
    def of(cls, p: "PersonView", crop_url: Optional[str], links_expire_at: Optional[datetime] = None) -> "PersonOut":
        return cls(person_id=p.person_id, name=p.name, face_count=p.face_count, image_count=p.image_count,
                   small=p.small, crop_url=crop_url, links_expire_at=links_expire_at)


class DeveloperPhotoOut(BaseModel):
    photo_id: str
    status: Optional[str] = None
    in_album: bool
    scene: Optional[int] = None
    scores: Dict[str, Optional[float]]
    decisions: List[Dict[str, Any]]
    reason_detail: str
    beaten_by: List[str]


class StepTimingOut(BaseModel):
    position: int
    step: str
    status: str
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    error: Optional[str] = None               # errors.step_failed (configs/wording) for a failed step; never the stored text


class DeveloperOut(BaseModel):
    photos: List[DeveloperPhotoOut]
    steps: List[StepTimingOut]

    @classmethod
    def of(cls, d: "DeveloperView") -> "DeveloperOut":
        return cls(photos=[DeveloperPhotoOut(photo_id=p.photo_id, status=p.status, in_album=p.in_album,
                                             scene=p.scene, scores=p.scores, decisions=p.decisions,
                                             reason_detail=p.reason_detail, beaten_by=p.beaten_by)
                           for p in d.photos],
                   steps=[StepTimingOut(position=t.position, step=t.step, status=t.status, started_at=t.started_at,
                                        ended_at=t.ended_at, duration_ms=t.duration_ms, error=t.error)
                          for t in d.steps])


# --- W6b: people edits and re-run (R12) -------------------------------------------------------------------------
# Bounds come from configs/public.yaml (Limits) and from the columns the values are stored in, never from literals.
# They stop an oversized body before any query; the repository then checks the cleaned values in the file's words.

_LIMITS = load_limits()
PERSON_ID = Person.person_id.type.length            # job_people.person_id
STYLE = Job.pipeline.type.length                    # jobs.pipeline
RAW_NAME = 4 * _LIMITS.max_name                     # before spaces are tidied and invisible characters removed


class RenameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")       # a misspelled field is a 422, never ignored
    name: str = Field(max_length=RAW_NAME)                    # cleaned and checked by PublicAlbumRepo.rename_person


class MergeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")       # a misspelled field is a 422, never ignored
    into: str = Field(min_length=1, max_length=PERSON_ID)     # the person who stays (job_people.person_id)
    others: List[Annotated[str, StringConstraints(max_length=PERSON_ID)]] = Field(
        max_length=_LIMITS.max_merge)                          # the people merged into it, then removed


class ReportIn(BaseModel):
    """W7 (R15): a report about one photo of one of the account's albums."""
    model_config = ConfigDict(extra="forbid")
    job_id: str = Field(min_length=1, max_length=Job.id.type.length)
    photo_id: str = Field(min_length=1, max_length=Photo.photo_id.type.length)
    reason: str = Field(max_length=4 * _LIMITS.max_report)   # cleaned and checked by ReportService
    # spec-122 T0.5: where the reporter may be answered (optional); the column holds 320
    contact: Optional[str] = Field(default=None, max_length=ContentReport.contact.type.length)


class ReportOut(BaseModel):
    id: int
    created_at: datetime


class RerunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")       # a misspelled field is a 422, never ignored
    style: str = Field(min_length=1, max_length=STYLE)        # one of Limits.rerun_styles (jobs.pipeline)
