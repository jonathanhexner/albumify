"""Public-site limits (spec-120 R5-R8), all checked before anything is stored or computed.

    Limits       values from ``configs/public.yaml``: one upload's size, the monthly quota, the spend cap
    QuotaGuard   per account per calendar month (UTC): albums and photos, over it -> ``QuotaExceeded`` (429)
    SpendGuard   all public accounts per calendar month: estimated dollars of completed uploads against the cap;
                 an upload that would pass it -> ``SpendCapReached``; a warning is logged when 80 % is passed

Quota and spend count **completed** uploads (``uploads.completed_at`` this month): an upload that was started and
never finished costs nothing. The quota leaves out an upload whose album failed (spec-122 T0.4: any failure after
the upload counts as ours); a deleted album still counts, and so does one deleted for good this month (its
``uploads`` row stays, without file names, until the month is over). Spend counts every completed upload: it is
what the runs cost. ``create`` checks with the new upload added, ``complete`` checks again, so the
answer at the start is the answer at the end unless something else finished in between.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, fields
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import yaml
from sqlalchemy import func, or_, select

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import FAILED
from sim_bench.control.models import Job, Person, Upload

logger = logging.getLogger(__name__)

__all__ = ["Limits", "load_limits", "QuotaGuard", "SpendGuard", "QuotaExceeded", "SpendCapReached",
           "CONTENT_TYPES", "month_start", "next_month", "SITE_ORIGINS_ENV", "upload_limits"]

SITE_ORIGINS_ENV = "ALBUMIFY_SITE_ORIGINS"
NAME_COLUMN = Person.label.type.length      # the widest name the database holds
ALBUM_NAME_COLUMN = Job.name.type.length    # the widest album name it holds
_DEFAULT_PATH = Path(__file__).resolve().parents[2] / "configs" / "public.yaml"

# accepted types: file extension -> the one content type the signed URL is made for
CONTENT_TYPES = {
    "jpeg": {".jpg": "image/jpeg", ".jpeg": "image/jpeg"},
    "heic": {".heic": "image/heic", ".heif": "image/heif"},
    "png": {".png": "image/png"},
    "webp": {".webp": "image/webp"},
}


@dataclass(frozen=True, slots=True)
class Limits:
    max_photos: int = 1000
    max_file_mb: float = 25
    max_total_gb: float = 6
    types: Tuple[str, ...] = ("jpeg", "heic", "png", "webp")
    albums_per_month: int = 3
    photos_per_month: int = 3000
    spend_cap_dollars: float = 50.0
    alert_fraction: float = 0.8
    gpu_min_photos: int = 0
    cpu_fixed_seconds: float = 120.0
    cpu_seconds_per_photo: float = 16.8
    cpu_dollars_per_hour: float = 0.20
    assumed_upload_mbps: float = 20.0
    upload_url_minutes: float = 180
    retention_days: int = 7
    max_running: int = 2
    # W6a (R10, R11): album reads, view copies, photo links, browser access
    view_edge: int = 2048                    # longest edge of the full-view copy made at staging
    link_minutes: int = 60                   # signed photo links expire after this long
    small_group_faces: int = 3               # a person with fewer faces is listed under "Smaller groups"
    best_sizes: Tuple[int, ...] = (5, 10, 20, 30, 50)    # the Best N the website offers (owner 2026-12-19)
    best_default: int = 30                   # the Best N when the website asks for none; one of best_sizes
    max_per_moment: int = 2                  # Best N takes at most this many photos of one moment (spec-118)
    site_origins: Tuple[str, ...] = ()       # browser origins allowed to call the API (CORS); env SITE_ORIGINS_ENV
    site_origin_regex: str = ""              # and any origin matching this (e.g. preview deploys); "" = none
    cors_max_age_s: int = 3600               # browsers may reuse a CORS answer this long (API and R2 bucket)
    # W6b (R12): re-run an album in another style
    rerun_days: int = 7                      # a re-run is allowed this many days after the upload; <= retention_days
    rerun_styles: Tuple[str, ...] = ("default", "minimal")   # pipelines of configs/pipeline.yaml a re-run may use
    # W6b (R12): people edits
    max_name: int = 80                       # a person's name, after cleaning; <= the job_people.label column
    max_merge: int = 100                     # groups merged into one in a single request
    # W6c (R13): a deleted album or account can be restored this many days, then the daily sweep purges it
    restore_days: int = 30
    # T6.7a: an album's (trip) name given at upload, after cleaning; <= the jobs.name column
    max_album_name: int = 80
    # W7 (R15): a report about a photo: its reason at most this long; at most this many per account in 24 h
    max_report: int = 1000
    reports_per_day: int = 20
    # spec-123: share links. Photo links a viewer gets last this long; the expiry choices (days) a link may have;
    # per share_window_s, at most share_reads_per_window opens of one link and share_misses_per_window unknown links
    # asked for by one caller (429 after)
    share_link_minutes: int = 30
    share_expiry_days: Tuple[int, ...] = (7, 30, 90)
    share_window_s: float = 60
    share_reads_per_window: int = 120
    share_misses_per_window: int = 20
    # spec-128 R3: a photo over max_megapixels is skipped at staging ("too many pixels"); the read workers decode at
    # most staging_megapixels at once (a 4 GB container, spec-106 AC5). R8: requests one signed-in account may make
    # a minute (429 after), in memory per API container
    max_megapixels: float = 180
    staging_megapixels: float = 400
    account_requests_per_minute: int = 300

    def __post_init__(self):
        object.__setattr__(self, "types", tuple(self.types))
        object.__setattr__(self, "best_sizes", tuple(int(n) for n in self.best_sizes))
        object.__setattr__(self, "site_origins", tuple(self.site_origins))
        object.__setattr__(self, "rerun_styles", tuple(self.rerun_styles))
        object.__setattr__(self, "share_expiry_days", tuple(int(d) for d in self.share_expiry_days))
        for broken, message in _CHECKS:          # in this order: the first broken rule is the error
            if broken(self):
                raise ValueError(message(self))

    @property
    def max_file_bytes(self) -> int:
        return int(self.max_file_mb * 1024 * 1024)

    @property
    def max_total_bytes(self) -> int:
        return int(self.max_total_gb * 1024 ** 3)

    def content_type(self, filename: str) -> Optional[str]:
        """The content type an accepted file is uploaded as, from its extension; None = not accepted."""
        ext = Path(filename).suffix.lower()
        for t in self.types:
            if ext in CONTENT_TYPES[t]:
                return CONTENT_TYPES[t][ext]
        return None


# (broken?, message): the rules a Limits must keep, checked in order by __post_init__
_CHECKS = (
    (lambda lim: lim.rerun_days > lim.retention_days,
     lambda lim: f"rerun_days {lim.rerun_days} is past retention_days {lim.retention_days}: "
                 "a re-run needs the originals"),
    (lambda lim: not lim.rerun_styles, lambda lim: "rerun_styles is empty"),
    (lambda lim: not 1 <= lim.max_name <= NAME_COLUMN,
     lambda lim: f"max_name {lim.max_name} must be 1..{NAME_COLUMN} (the job_people.label column)"),
    (lambda lim: not 1 <= lim.max_album_name <= ALBUM_NAME_COLUMN,
     lambda lim: f"max_album_name {lim.max_album_name} must be 1..{ALBUM_NAME_COLUMN} (the jobs.name column)"),
    (lambda lim: lim.max_report < 1 or lim.reports_per_day < 1,
     lambda lim: "max_report and reports_per_day must be >= 1"),
    (lambda lim: min(lim.share_link_minutes, lim.share_reads_per_window, lim.share_misses_per_window) < 1
     or lim.share_window_s <= 0 or any(d < 1 for d in lim.share_expiry_days),
     lambda lim: "share_link_minutes, share_reads_per_window, share_misses_per_window, share_window_s and every "
                 "share_expiry_days must be positive"),
    (lambda lim: min(lim.max_megapixels, lim.staging_megapixels, lim.account_requests_per_minute) <= 0,
     lambda lim: "max_megapixels, staging_megapixels and account_requests_per_minute must be positive"),
    (lambda lim: lim.restore_days < 1, lambda lim: f"restore_days must be >= 1, got {lim.restore_days}"),
    (lambda lim: lim.max_merge < 1, lambda lim: f"max_merge must be >= 1, got {lim.max_merge}"),
    (lambda lim: lim.best_default not in lim.best_sizes,
     lambda lim: f"best_default {lim.best_default} is not one of best_sizes {list(lim.best_sizes)}"),
    (lambda lim: lim.max_per_moment < 1, lambda lim: f"max_per_moment must be >= 1, got {lim.max_per_moment}"),
    (lambda lim: bool(set(lim.types) - set(CONTENT_TYPES)),
     lambda lim: f"types: unknown {sorted(set(lim.types) - set(CONTENT_TYPES))}; known {sorted(CONTENT_TYPES)}"),
)


def upload_limits(limits: Limits) -> Dict[str, Any]:
    """What the upload screen checks before anything is sent (``GET /v1/me`` ``limits``, spec-122 T0.1, and
    ``web/contract/limits.json``): per-upload bounds, the accepted types and the content type of each extension."""
    content_types: Dict[str, str] = {}
    for kind in limits.types:
        content_types.update(CONTENT_TYPES[kind])
    return {"max_photos": limits.max_photos, "max_file_mb": limits.max_file_mb, "max_total_gb": limits.max_total_gb,
            "types": list(limits.types), "content_types": content_types, "restore_days": limits.restore_days,
            "upload_url_minutes": limits.upload_url_minutes}


def load_limits(path: Optional[Path] = None) -> Limits:
    """``configs/public.yaml``; ``$ALBUMIFY_SITE_ORIGINS`` (comma separated) replaces ``site_origins``, so a developer's
    ``http://localhost:3000`` never sits in the production file."""
    path = Path(path) if path else _DEFAULT_PATH
    raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.is_file() else {}
    unknown = set(raw) - {f.name for f in fields(Limits)}
    if unknown:
        raise ValueError(f"unknown keys in {path}: {sorted(unknown)}")
    origins = os.environ.get(SITE_ORIGINS_ENV, "").strip()
    if origins:
        raw["site_origins"] = [o.strip() for o in origins.split(",") if o.strip()]
    return Limits(**raw)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def month_start(now: datetime) -> datetime:
    now = now.astimezone(timezone.utc)
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc)


def next_month(now: datetime) -> date:
    """The day the monthly quota and spend start again."""
    now = now.astimezone(timezone.utc)
    return date(now.year + 1, 1, 1) if now.month == 12 else date(now.year, now.month + 1, 1)


class QuotaExceeded(Exception):
    """Over the account's monthly albums or photos (-> 429 with ``resets_on``)."""

    def __init__(self, message: str, resets_on: date):
        super().__init__(message)
        self.resets_on = resets_on


class SpendCapReached(Exception):
    """This upload would take the month's public GPU/CPU spend past the cap (-> 503 with ``resets_on``)."""

    def __init__(self, message: str, resets_on: date):
        super().__init__(message)
        self.resets_on = resets_on


class QuotaGuard:
    def __init__(self, db: ControlDB, limits: Limits, *, clock: Callable[[], datetime] = _now):
        self.db, self.limits, self._clock = db, limits, clock

    def used_this_month(self, account_id: str, *, exclude: Optional[str] = None) -> Tuple[int, int]:
        """(albums, photos) the account completed this calendar month, albums that failed left out (an upload row
        with no job is counted: one being made, or deleted for good); ``exclude`` = an upload id left out."""
        q = (select(func.count(Upload.id), func.coalesce(func.sum(Upload.n_photos), 0))
             .outerjoin(Job, Job.id == Upload.id)
             .where(Upload.account_id == account_id, Upload.completed_at >= month_start(self._clock()),
                    or_(Job.status.is_(None), Job.status != FAILED)))
        if exclude is not None:
            q = q.where(Upload.id != exclude)
        with self.db.read_session() as s:
            albums, photos = s.execute(q).one()
        return int(albums), int(photos)

    def check(self, account_id: str, n_photos: int, *, exclude: Optional[str] = None) -> None:
        """Raise ``QuotaExceeded`` if one more album of ``n_photos`` passes this month's quota."""
        albums, photos = self.used_this_month(account_id, exclude=exclude)
        resets = next_month(self._clock())
        if albums + 1 > self.limits.albums_per_month:
            raise QuotaExceeded(f"you have made {albums} albums this month, the limit is "
                                f"{self.limits.albums_per_month}; it resets on {resets.isoformat()}", resets)
        if photos + n_photos > self.limits.photos_per_month:
            left = max(0, self.limits.photos_per_month - photos)
            raise QuotaExceeded(f"{n_photos} photos is more than the {left} left this month "
                                f"(limit {self.limits.photos_per_month}); it resets on {resets.isoformat()}", resets)


class SpendGuard:
    def __init__(self, db: ControlDB, limits: Limits, *, clock: Callable[[], datetime] = _now):
        self.db, self.limits, self._clock = db, limits, clock

    def spent_this_month(self, *, exclude: Optional[str] = None) -> float:
        """Estimated dollars of every upload completed this calendar month, all accounts."""
        q = select(func.coalesce(func.sum(Upload.estimated_dollars), 0.0)).where(
            Upload.completed_at >= month_start(self._clock()))
        if exclude is not None:
            q = q.where(Upload.id != exclude)
        with self.db.read_session() as s:
            return float(s.scalar(q))

    def allows(self, dollars: float, *, exclude: Optional[str] = None, alert: bool = True) -> bool:
        """True if ``dollars`` more stays within the cap. Logs the 80 % alert when this passes it (``alert``
        False for a look ahead, e.g. when an upload is only being created)."""
        cap = self.limits.spend_cap_dollars
        spent = self.spent_this_month(exclude=exclude)
        after = spent + dollars
        if after > cap:
            logger.warning("spend cap: $%.2f spent this month, $%.2f more would pass the $%.2f cap",
                           spent, dollars, cap)
            return False
        if alert and spent < self.limits.alert_fraction * cap <= after:
            logger.warning("spend alert: this month's public spend reaches $%.2f of the $%.2f cap (%.0f %%)",
                           after, cap, 100 * after / cap)
        return True

    def check(self, dollars: float, *, exclude: Optional[str] = None, alert: bool = True) -> None:
        if not self.allows(dollars, exclude=exclude, alert=alert):
            resets = next_month(self._clock())
            raise SpendCapReached("Albumify has reached its processing limit for this month; "
                                  f"try again on {resets.isoformat()}", resets)
