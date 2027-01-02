"""What the public API's album reads answer with (spec-120 R10-R12): the view dataclasses, the read and edit
refusals and the state names. Split from ``album_repo.py`` (spec-120 gate v2); ``album_repo`` re-exports them."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from sim_bench.control.jobs import FAILED, LOADING, QUEUED, RUNNING, STAGING, SUCCEEDED
from sim_bench.control.models import Photo

__all__ = ["AlbumView", "Progress", "StepState", "PhotoView", "PhotosView", "PersonView", "DeveloperView",
           "DeveloperPhoto", "StepTiming", "AlbumNotReady", "BadBestSize", "BadEdit", "EditConflict", "ALL",
           "CHANGED", "STATES", "DONE", "SCORES"]

ALL = "all"
DONE = "done"
CHANGED = "changed"          # EditConflict.status: another edit changed the same people first

# jobs.status -> the state the website shows (every job status has one: tests/public_api/test_album_reads.py)
STATES = {QUEUED: QUEUED, STAGING: STAGING, RUNNING: RUNNING, LOADING: LOADING, SUCCEEDED: DONE, FAILED: FAILED}

# developer scores: (answer name, column), in this order
SCORES = (("composite", Photo.composite), ("iqa", Photo.iqa), ("ava", Photo.ava), ("sharpness", Photo.sharpness),
          ("occlusion", Photo.occlusion), ("tilt", Photo.tilt), ("tilt_confidence", Photo.tilt_confidence))


class AlbumNotReady(Exception):
    """Photos, people or developer data asked for while the album is still being made (-> 409)."""

    def __init__(self, status: str):
        super().__init__(f"the album is still being made ({STATES.get(status, status)})")
        self.status = status


class BadBestSize(ValueError):
    """``best`` is not one of the offered sizes nor ``"all"`` (-> 422)."""


class BadEdit(ValueError):
    """A people edit that cannot be made as asked (-> 422); the message comes from the wording file, ``key`` is its
    key there (section ``people``) and the answer's machine code (spec-122 T0.1)."""

    def __init__(self, message: str, key: str = "bad_name"):
        super().__init__(message)
        self.key = key


class EditConflict(Exception):
    """A people edit the album cannot take now (-> 409): it failed after loading (``status`` ``failed``), or a group
    was merged away by another edit meanwhile (``changed``). The message comes from the wording file."""

    def __init__(self, message: str, status: str):
        super().__init__(message)
        self.status = status


# --- views ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class StepState:
    step: str
    status: str                 # pending | running | completed | failed


@dataclass(frozen=True, slots=True)
class Progress:
    state: str                  # queued | staging | running | loading | done | failed
    steps: List[StepState]      # in run order
    done: int
    total: int
    fraction: float


@dataclass(frozen=True, slots=True)
class AlbumView:
    job_id: str
    name: Optional[str]
    status: str                 # the job's status: queued, staging, running, loading, succeeded, failed
    created_at: datetime
    n_photos: int
    n_picks: int
    error: Optional[str]        # why it failed, in fixed public words (Wording.error); None unless failed
    progress: Optional[Progress] = None      # one album only, not the list
    style: Optional[str] = None              # the pipeline it was made with (``jobs.pipeline``), W6b
    rerun_of: Optional[str] = None           # the album it re-runs (W6b); None = made from its own upload
    rerun_until: Optional[datetime] = None   # a re-run is offered until then (originals' upload + rerun_days);
                                             # None = it cannot be re-run (not finished, too late, no upload)
    rerun_styles: List[str] = field(default_factory=list)   # the styles it can be re-run in (never its own)
    deleted_at: Optional[datetime] = None    # W6c: deleted (listed only with ``deleted=True``); None = not deleted
    restore_until: Optional[datetime] = None  # a deleted album can be restored until then

    @property
    def state(self) -> str:
        return STATES.get(self.status, self.status)


@dataclass(frozen=True, slots=True)
class PhotoView:
    photo_id: str
    rank: Optional[int]         # 1-based position in this answer; None for a photo not picked
    picked: bool
    reason: str
    scene: Optional[int]        # moment number, 0 = the trip's first; None = in no moment
    taken_at: Optional[str]
    display_key: Optional[str]  # job-relative (display/<photo>.jpg); the API signs it
    view_key: Optional[str]     # view/<photo>.jpg; None when the album has no view copies


@dataclass(frozen=True, slots=True)
class PhotosView:
    best: Union[int, str]       # the N asked for, or "all"
    n_photos: int               # every photo of the album
    n_picks: int
    n_scenes: int               # moments in this answer
    n_scenes_total: int         # moments of the album (distinct scene >= 0 over in-album photos)
    short: bool                 # fewer picks than N: every pick is shown
    photos: List[PhotoView] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class PersonView:
    person_id: str
    name: Optional[str]
    face_count: int
    image_count: int            # distinct photos with this person's faces
    small: bool                 # fewer faces than ``small_group_faces``: listed under "Smaller groups"
    crop_key: Optional[str]     # thumbnail: a core face first, then the most confident detection


@dataclass(frozen=True, slots=True)
class DeveloperPhoto:
    photo_id: str
    status: Optional[str]
    in_album: bool
    scene: Optional[int]
    scores: Dict[str, Optional[float]]
    decisions: List[Dict[str, Any]]
    reason_detail: str
    beaten_by: List[str]


@dataclass(frozen=True, slots=True)
class StepTiming:
    position: int
    step: str
    status: str
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    duration_ms: Optional[int]
    error: Optional[str]        # Wording.step_failed for a failed step; the stored error text is never shown


@dataclass(frozen=True, slots=True)
class DeveloperView:
    photos: List[DeveloperPhoto]
    steps: List[StepTiming]
