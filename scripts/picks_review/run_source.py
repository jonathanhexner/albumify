"""Load one Albumify run as plain photo records (spec-125 R4).

A run comes from the Albumify DB (``pipeline_runs`` + ``pipeline_results``: the local ``~/.sim_bench/sim_bench.db``,
a recorded copy, any SQLAlchemy URL, or ``neon`` = the cloud worker's Postgres, ``DATABASE_URL`` from
``$ALBUMIFY_ENV_FILE`` or ``D:/sim-bench/.env``) or from a review folder's ``items.json``. Either way the caller gets a ``RunRecord``: every
photo the run saw, keyed by file name, with its pick flag, scene, score and the app's reason.

    scene  int >= 0   in that scene
           -1         in no scene (judged alone)
           None       removed before scenes (quality filter)
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse
from urllib.request import url2pathname

from sqlalchemy import inspect, text

from sim_bench.storage.database import ENV_FILE_ENV, ENV_VAR, DatabaseConfig, load_env

logger = logging.getLogger(__name__)

DEFAULT_DB = Path(os.path.expanduser("~/.sim_bench/sim_bench.db"))
NO_SCENE = -1
NEON = "neon"                                   # --db keyword: DATABASE_URL from the .env below
NEON_ENV_FILE = Path("D:/sim-bench/.env")

# One query text for SQLite and Postgres: named params, ids cast to text for LIKE.
_RUN_SQL = text(
    "select r.id, a.name, res.scene_clusters, res.selected_images, res.image_metrics, res.fc_export_dir "
    "from pipeline_runs r join albums a on a.id = r.album_id join pipeline_results res on res.run_id = r.id "
    "where cast(r.id as varchar) like :prefix"
)
_PEOPLE_SQL = text("select person_index, face_instances from people where run_id = :run_id")


@dataclass(frozen=True)
class RunPhoto:
    key: str                       # file name: the match key against labels
    path: str                      # original path as the run saw it
    pick: bool
    scene: Optional[int]           # see module doc
    score: float = 0.0             # composite score
    sharp: float = 0.0
    faces: int = 0
    why: str = ""                  # the app's reason (filter / rank)


@dataclass(frozen=True)
class RunFace:
    path: str                      # photo as the run saw it
    bbox: Tuple[float, float, float, float]   # x, y, w, h as fractions of the upright photo


@dataclass(frozen=True)
class RunPerson:
    id: int                        # cluster index
    faces: Tuple[RunFace, ...]


@dataclass(frozen=True)
class RunRecord:
    run_id: str
    album: str
    photos: List[RunPhoto]
    fc_export_dir: Optional[str] = None
    people: Tuple["RunPerson", ...] = ()        # the DB's people rows: the People tab when faces.csv is not here
    by_key: Dict[str, RunPhoto] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        index: Dict[str, RunPhoto] = {}
        for p in self.photos:
            if p.key in index:
                logger.warning("run %s: two photos named %s; scoring keeps the first (%s)", self.run_id[:8], p.key,
                               index[p.key].path)
                continue
            index[p.key] = p
        object.__setattr__(self, "by_key", index)

    def picks(self) -> List[RunPhoto]:
        return [p for p in self.by_key.values() if p.pick]


class RunSource:
    def __init__(self, db: Any = DEFAULT_DB):
        """``db``: a SQLite file path, a SQLAlchemy URL, or ``neon``."""
        self.db = str(db)

    def config(self) -> DatabaseConfig:
        if self.db == NEON:
            load_env(Path(os.environ.get(ENV_FILE_ENV) or NEON_ENV_FILE))
            url = os.environ.get(ENV_VAR)
            if not url:
                raise LookupError(f"--db neon: {ENV_VAR} not set and not in {os.environ.get(ENV_FILE_ENV) or NEON_ENV_FILE}")
            return DatabaseConfig(url)
        if "://" in self.db:
            return DatabaseConfig(self.db)
        if not Path(self.db).exists():
            raise FileNotFoundError(f"run DB not found: {self.db}")
        return DatabaseConfig(f"sqlite:///{Path(self.db).as_posix()}")

    def load(self, run_prefix: str) -> RunRecord:
        """The run whose id starts with ``run_prefix``; LookupError when none or several match."""
        cfg = self.config()
        engine = cfg.make_engine()
        try:
            with engine.connect() as con:
                rows = con.execute(_RUN_SQL, {"prefix": run_prefix + "%"}).fetchall()
                if len(rows) != 1:
                    raise LookupError(f"run {run_prefix!r}: {len(rows)} matching runs with results in {cfg.redacted()}")
                people = con.execute(_PEOPLE_SQL, {"run_id": rows[0][0]}).fetchall()                     if inspect(con).has_table("people") else []
        finally:
            engine.dispose()
        run = _from_results(rows[0], tuple(_person(i, _json(f, [])) for i, f in people))
        logger.info("run %s (%s): %d photos, %d picks, %d people from %s", run.run_id[:8], run.album,
                    len(run.photos), len(run.picks()), len(run.people), cfg.redacted())
        return run

    @staticmethod
    def from_items(path: Path) -> RunRecord:
        """A run as written by the review-page builder (``items.json``)."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        photos = [_photo_from_item(p, _group_scene(g)) for g in data["groups"] for p in g["photos"]]
        run = RunRecord(run_id=data["run"], album=data["album"], photos=photos)
        logger.info("run %s (%s): %d photos, %d picks from %s", run.run_id[:8], run.album, len(photos),
                    len(run.picks()), path)
        return run


def add_run_arguments(ap: argparse.ArgumentParser) -> None:
    """``--run`` (DB) or ``--items`` (review folder), plus ``--db``: shared by the score and build CLIs."""
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--run", help="run id prefix in the DB")
    src.add_argument("--items", help="a review folder's items.json instead of the DB")
    ap.add_argument("--db", default=str(DEFAULT_DB),
                    help="Albumify DB: SQLite file, SQLAlchemy URL, or 'neon' (DATABASE_URL from $ALBUMIFY_ENV_FILE "
                         "or D:/sim-bench/.env) (default: %(default)s)")


def load_run(args: argparse.Namespace) -> RunRecord:
    if args.items:
        return RunSource.from_items(Path(args.items))
    return RunSource(args.db).load(args.run)


def _from_results(row: Sequence[Any], people: Tuple[RunPerson, ...] = ()) -> RunRecord:
    """One ``_RUN_SQL`` row: id, album name, scenes, selected, metrics (JSON), fc_export_dir."""
    run_id, album, scenes_js, selected_js, metrics_js, fc_dir = row
    scenes: Dict[str, List[str]] = _json(scenes_js, {})
    metrics: Dict[str, dict] = _json(metrics_js, {})
    picked = set(_json(selected_js, []))
    scene_of = {p: int(k) for k, paths in scenes.items() for p in paths}
    ordered = list(scene_of) + sorted(set(metrics) - set(scene_of))
    photos = [_photo_from_metrics(p, scene_of.get(p), p in picked, metrics.get(p, {})) for p in ordered]
    return RunRecord(run_id=run_id, album=album, photos=photos, fc_export_dir=fc_dir, people=people)


def _json(value: Any, default: Any) -> Any:
    """SQLite hands JSON columns back as text, Postgres as parsed values."""
    if value is None:
        return default
    return json.loads(value) if isinstance(value, str) else value


def _person(index: int, instances: List[dict]) -> RunPerson:
    faces = tuple(RunFace(path=f["image_path"], bbox=tuple(f["bbox"])) for f in instances
                  if f.get("image_path") and f.get("bbox"))
    return RunPerson(id=int(index), faces=faces)


def _photo_from_metrics(path: str, scene: Optional[int], pick: bool, m: dict) -> RunPhoto:
    return RunPhoto(key=Path(path).name, path=path, pick=pick, scene=scene,
                    score=round(m.get("composite_score") or 0, 3), sharp=round(m.get("sharpness") or 0, 3),
                    faces=m.get("face_count") or 0, why=m.get("filter_reason") or "")


def _group_scene(group: dict) -> Optional[int]:
    kind = group["kind"]
    if kind == "scene":
        return int(group["id"].split("-", 1)[1])
    if kind == "lone":
        return NO_SCENE
    if kind == "removed":
        return None
    raise ValueError(f"items.json group {group['id']!r}: unknown kind {kind!r}")


def _photo_from_item(p: dict, scene: Optional[int]) -> RunPhoto:
    return RunPhoto(key=p["key"], path=_uri_to_path(p.get("full", "")), pick=bool(p["pick"]), scene=scene, score=p.get("score", 0.0),
                    sharp=p.get("sharp", 0.0), faces=p.get("faces", 0), why=p.get("why", ""))


def _uri_to_path(uri: str) -> str:
    """``file:///D:/Trip/a.jpg`` (as the page links the original) -> a local path; a plain path passes."""
    parsed = urlparse(uri)
    return url2pathname(parsed.path) if parsed.scheme == "file" else uri
