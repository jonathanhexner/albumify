"""Write a picks review folder for one Albumify run, for the owner to label (spec-125 R5-R7).

    .venv/Scripts/python -m scripts.build_picks_review --run <id prefix> --trip germany [--db recorded.db]
        [--photo-root D:/Google_Germany] [--results-root D:/sim-bench] [--agent-flags agent_flags.json] [--out DIR]

Default folder: ``reports/<today>_<trip>_picks_review/``. It gets ``review.html`` (the shared template),
``items.json`` / ``items.js`` (what the page shows), ``agent_review.md`` (how an agent pre-flags) and downscaled
copies of every photo (``img/``) and face crop samples (``crops/``). Images are git-ignored (public repo): they stay
on this disk. Generalised from ``reports/2026-11-13_slovakia26_picks_review/build_review.py``.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import shutil
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from PIL import Image, ImageOps

from scripts.picks_review.labels import AgentFlags
from scripts.picks_review.run_source import NO_SCENE, RunPhoto, RunRecord, add_run_arguments, load_run

logger = logging.getLogger(__name__)

TEMPLATES = Path(__file__).resolve().parent / "picks_review"
REPORTS = Path(__file__).resolve().parents[1] / "reports"


@dataclass(frozen=True)
class BuildInputs:
    run: RunRecord
    out_dir: Path
    results_root: Path                      # the run's fc_export_dir is relative to this
    agent: Optional[AgentFlags] = None
    photo_root: Optional[Path] = None       # find photos here by file name (run recorded on another machine)


@dataclass(frozen=True)
class BuildResult:
    out_dir: Path
    n_groups: int
    n_photos: int
    n_picks: int
    n_people: int
    n_agent_flags: int


class PicksReviewBuilder:
    def __init__(self, photo_edge: int = 1100, crop_edge: int = 160, page_size: int = 20, crops_per_person: int = 30):
        self.photo_edge = photo_edge
        self.crop_edge = crop_edge
        self.page_size = page_size
        self.crops_per_person = crops_per_person

    def calc(self, inputs: BuildInputs) -> BuildResult:
        run, out = inputs.run, Path(inputs.out_dir)
        sources = {p.key: _source(p, inputs.photo_root) for p in run.by_key.values()}
        missing = [str(s) for s in sources.values() if not s.exists()]
        if missing:
            raise FileNotFoundError(f"{len(missing)} of {len(sources)} photos not found, e.g. {missing[0]}; "
                                    "pass --photo-root to find them by file name")
        (out / "img").mkdir(parents=True, exist_ok=True)
        (out / "crops").mkdir(exist_ok=True)
        groups = self.groups(run, out / "img", sources, inputs.agent)
        fc_dir = inputs.results_root / run.fc_export_dir if run.fc_export_dir else None
        people = self.people(fc_dir, out / "crops")
        data = {"run": run.run_id, "album": run.album, "n_picks": len(run.picks()), "groups": groups,
                "people": people}
        (out / "items.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        (out / "items.js").write_text("window.REVIEW=" + json.dumps(data) + ";", encoding="utf-8")
        for name in ("review.html", "agent_review.md"):
            shutil.copyfile(TEMPLATES / name, out / name)
        flagged = sum("agent" in p for g in groups for p in g["photos"])
        logger.info("run %s: %d groups, %d picks, %d people, %d agent flags -> %s", run.run_id[:8], len(groups),
                    data["n_picks"], len(people), flagged, out)
        return BuildResult(out_dir=out, n_groups=len(groups), n_photos=len(sources), n_picks=data["n_picks"],
                           n_people=len(people), n_agent_flags=flagged)

    def groups(self, run: RunRecord, img_dir: Path, sources: Dict[str, Path],
               agent: Optional[AgentFlags] = None) -> List[dict]:
        """Scenes (ordered by their first file name), then 'in no scene' pages, then 'removed before scenes' pages."""
        by_scene: Dict[Optional[int], List[RunPhoto]] = {}
        for p in sorted(run.by_key.values(), key=lambda p: p.key):
            by_scene.setdefault(p.scene, []).append(p)

        def entries(photos: Sequence[RunPhoto]) -> List[dict]:
            return [self._photo_entry(p, sources[p.key], img_dir, agent) for p in photos]

        named = sorted((k for k in by_scene if k is not None and k != NO_SCENE), key=lambda k: by_scene[k][0].key)
        groups = [{"id": f"scene-{k}", "title": f"Scene {k}", "kind": "scene", "photos": entries(by_scene[k])}
                  for k in named]
        groups += self._pages("lone", "In no scene ({i}/{n}), each judged alone", by_scene.get(NO_SCENE, []), entries)
        groups += self._pages("removed", "Removed before scenes ({i}/{n})", by_scene.get(None, []), entries)
        return groups

    def people(self, fc_dir: Optional[Path], crop_dir: Path) -> List[dict]:
        """One entry per face cluster, biggest first, noise last, with up to ``crops_per_person`` sampled crops."""
        faces_csv = fc_dir / "faces.csv" if fc_dir else None
        if faces_csv is None or not faces_csv.exists():
            logger.warning("no faces.csv for this run (%s): the People tab will be empty", faces_csv)
            return []
        with open(faces_csv, newline="", encoding="utf-8") as f:
            faces = list(csv.DictReader(f))
        by_cluster: Dict[int, List[dict]] = {}
        for face in faces:
            by_cluster.setdefault(int(face["cluster_id"]), []).append(face)
        people = []
        for cid in sorted(by_cluster, key=lambda c: (c < 0, -len(by_cluster[c]))):
            members = by_cluster[cid]
            step = max(1, len(members) // self.crops_per_person)
            crops = []
            for face in members[::step][: self.crops_per_person]:
                dst = crop_dir / Path(face["crop_path"]).name
                _thumb(fc_dir / face["crop_path"], dst, self.crop_edge)
                crops.append({"img": f"crops/{dst.name}", "photo": face["image_id"]})
            people.append({"id": cid, "size": len(members), "crops": crops})
        return people

    def _pages(self, kind: str, title: str, photos: List[RunPhoto], entries) -> List[dict]:
        pages = [photos[i:i + self.page_size] for i in range(0, len(photos), self.page_size)]
        return [{"id": f"{kind}-{i}", "title": title.format(i=i + 1, n=len(pages)), "kind": kind,
                 "photos": entries(chunk)} for i, chunk in enumerate(pages)]

    def _photo_entry(self, p: RunPhoto, src: Path, img_dir: Path, agent: Optional[AgentFlags]) -> dict:
        dst = img_dir / f"{Path(p.key).stem}.jpg"
        _thumb(src, dst, self.photo_edge)
        entry = {"key": p.key, "img": f"img/{dst.name}", "full": src.resolve().as_uri(), "pick": p.pick,
                 "why": p.why, "score": p.score, "sharp": p.sharp, "faces": p.faces}
        flag = agent.labels.get(p.key) if agent else None
        if flag:
            entry["agent"] = {"verdict": flag.verdict, "reasons": list(flag.reasons), "note": flag.note}
        return entry


def _source(p: RunPhoto, photo_root: Optional[Path]) -> Path:
    return Path(photo_root) / p.key if photo_root else Path(p.path)


def _thumb(src: Path, dst: Path, edge: int) -> None:
    if dst.exists():
        return
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((edge, edge))
        im.save(dst, "JPEG", quality=82)


def main(argv: Optional[Sequence[str]] = None) -> BuildResult:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_run_arguments(ap)
    ap.add_argument("--trip", help="short trip name for the default folder (default: the album name)")
    ap.add_argument("--out", help="review folder (default: reports/<today>_<trip>_picks_review)")
    ap.add_argument("--results-root", default=".", help="folder the run's fc_export_dir is relative to")
    ap.add_argument("--photo-root", help="find photos here by file name instead of the run's paths")
    ap.add_argument("--agent-flags", help="agent_flags.json to show on the cards")
    args = ap.parse_args(argv)

    run = load_run(args)
    trip = (args.trip or run.album).lower().replace(" ", "_")
    out = Path(args.out) if args.out else REPORTS / f"{date.today().isoformat()}_{trip}_picks_review"
    agent = AgentFlags.load(Path(args.agent_flags)) if args.agent_flags else None
    return PicksReviewBuilder().calc(BuildInputs(run=run, out_dir=out, results_root=Path(args.results_root),
                                                 agent=agent, photo_root=Path(args.photo_root) if args.photo_root
                                                 else None))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
