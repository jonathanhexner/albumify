"""Load one Albumify run as plain photo records (spec-125 R4).

A run comes from the Albumify DB (``pipeline_runs`` + ``pipeline_results``: the local ``~/.sim_bench/sim_bench.db``
or a recorded copy) or from a review folder's ``items.json``. Either way the caller gets a ``RunRecord``: every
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
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse
from urllib.request import url2pathname

logger = logging.getLogger(__name__)

DEFAULT_DB = Path(os.path.expanduser("~/.sim_bench/sim_bench.db"))
NO_SCENE = -1

_RUN_SQL = (
    "select r.id, a.name, res.scene_clusters, res.selected_images, res.image_metrics, res.fc_export_dir "
    "from pipeline_runs r join albums a on a.id = r.album_id join pipeline_results res on res.run_id = r.id "
    "where r.id like ?"
)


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
class RunRecord:
    run_id: str
    album: str
    photos: List[RunPhoto]
    fc_export_dir: Optional[str] = None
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
    def __init__(self, db_path: Path = DEFAULT_DB):
        self.db_path = Path(db_path)

    def load(self, run_prefix: str) -> RunRecord:
        """The run whose id starts with ``run_prefix``; LookupError when none or several match."""
        if not self.db_path.exists():
            raise FileNotFoundError(f"run DB not found: {self.db_path}")
        with sqlite3.connect(self.db_path) as con:
            rows = con.execute(_RUN_SQL, (run_prefix + "%",)).fetchall()
        if len(rows) != 1:
            raise LookupError(f"run {run_prefix!r}: {len(rows)} matching runs with results in {self.db_path}")
        run_id, album, scenes_js, sel_js, metrics_js, fc_dir = rows[0]
        run = _from_results(run_id, album, json.loads(scenes_js or "{}"), json.loads(sel_js or "[]"),
                            json.loads(metrics_js or "{}"), fc_dir)
        logger.info("run %s (%s): %d photos, %d picks from %s", run_id[:8], album, len(run.photos), len(run.picks()),
                    self.db_path)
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
    ap.add_argument("--db", default=str(DEFAULT_DB), help="Albumify DB, local or recorded copy (default: %(default)s)")


def load_run(args: argparse.Namespace) -> RunRecord:
    if args.items:
        return RunSource.from_items(Path(args.items))
    return RunSource(Path(args.db)).load(args.run)


def _from_results(run_id: str, album: str, scenes: Dict[str, List[str]], selected: List[str],
                  metrics: Dict[str, dict], fc_dir: Optional[str]) -> RunRecord:
    picked = set(selected)
    scene_of = {p: int(k) for k, paths in scenes.items() for p in paths}
    ordered = list(scene_of) + sorted(set(metrics) - set(scene_of))
    photos = [_photo_from_metrics(p, scene_of.get(p), p in picked, metrics.get(p, {})) for p in ordered]
    return RunRecord(run_id=run_id, album=album, photos=photos, fc_export_dir=fc_dir)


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
