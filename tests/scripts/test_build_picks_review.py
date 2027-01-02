"""spec-125 R5-R7: scripts/build_picks_review.py writes a labelling folder for any run.

Photos are tiny synthetic PIL images made in tmp_path; no real photos, no network.
"""
from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from scripts import build_picks_review
from scripts.build_picks_review import BuildInputs, PicksReviewBuilder
from scripts.picks_review.labels import AgentFlags, Label
from scripts.picks_review.run_source import NO_SCENE, RunFace, RunPerson, RunPhoto, RunRecord

REPO = Path(__file__).resolve().parents[2]


def _photo(folder: Path, key: str, scene, pick=False, score=0.3) -> RunPhoto:
    path = folder / key
    Image.new("RGB", (64, 48), (120, 80, 40)).save(path)
    return RunPhoto(key=key, path=str(path), pick=pick, scene=scene, score=score, why="why " + key)


def _faces(results: Path, n_main=5, n_noise=1) -> str:
    fc = results / "fc"
    (fc / "crops").mkdir(parents=True)
    rows = []
    for i in range(n_main + n_noise):
        crop = f"crops/f{i}.jpg"
        Image.new("RGB", (32, 32), (i * 20, 0, 0)).save(fc / crop)
        rows.append({"cluster_id": 0 if i < n_main else -1, "crop_path": crop, "image_id": f"p{i}.jpg"})
    with open(fc / "faces.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cluster_id", "crop_path", "image_id"])
        w.writeheader()
        w.writerows(rows)
    return "fc"


@pytest.fixture
def trip(tmp_path):
    photos_dir = tmp_path / "photos"
    photos_dir.mkdir()
    photos = [_photo(photos_dir, "b.jpg", 4, pick=True, score=0.7), _photo(photos_dir, "a.jpg", 4),
              _photo(photos_dir, "c.jpg", 1, pick=True)] + \
             [_photo(photos_dir, f"lone{i}.jpg", NO_SCENE) for i in range(3)] + \
             [_photo(photos_dir, "gone.jpg", None)]
    fc = _faces(tmp_path / "results")
    return RunRecord(run_id="run-1234abcd", album="Trip", photos=photos, fc_export_dir=fc), tmp_path


def test_writes_a_review_folder(trip):
    run, tmp = trip
    out = tmp / "reports" / "2027-01-01_trip_picks_review"
    res = PicksReviewBuilder(page_size=2, crops_per_person=3).calc(
        BuildInputs(run=run, out_dir=out, results_root=tmp / "results"))
    data = json.loads((out / "items.json").read_text(encoding="utf-8"))
    # scenes by their first file name, then 'in no scene' pages of 2, then 'removed'
    assert [g["id"] for g in data["groups"]] == ["scene-4", "scene-1", "lone-0", "lone-1", "removed-0"]
    assert [p["key"] for p in data["groups"][0]["photos"]] == ["a.jpg", "b.jpg"]
    assert data["groups"][2]["title"] == "In no scene (1/2), each judged alone"
    assert (data["n_picks"], res.n_groups, res.n_photos, res.n_people) == (2, 5, 7, 2)
    assert [(p["id"], p["size"], len(p["crops"])) for p in data["people"]] == [(0, 5, 3), (-1, 1, 1)]
    for name in ("review.html", "items.js", "agent_review.md"):
        assert (out / name).exists()
    assert (out / "img" / "a.jpg").exists() and max(Image.open(out / "img" / "a.jpg").size) <= 1100
    assert (out / data["people"][0]["crops"][0]["img"]).exists()
    assert "agent" not in data["groups"][0]["photos"][1]


def test_agent_flags_reach_the_page(trip):
    run, tmp = trip
    agent = AgentFlags(run_id=run.run_id, agent="claude", labels={"b.jpg": Label("drop", ("other",), "face hidden by a filter")})
    res = PicksReviewBuilder().calc(BuildInputs(run=run, out_dir=tmp / "out", results_root=tmp / "results",
                                                agent=agent))
    photos = {p["key"]: p for g in json.loads((tmp / "out" / "items.json").read_text())["groups"] for p in g["photos"]}
    assert photos["b.jpg"]["agent"] == {"verdict": "drop", "reasons": ["other"], "note": "face hidden by a filter"}
    assert res.n_agent_flags == 1
    page = (tmp / "out" / "review.html").read_text(encoding="utf-8")
    assert "agentLine(p)" in page and "p.agent.note" in page      # the note shows on the card, escaped


def test_missing_photos_stop_the_build_and_photo_root_finds_them(trip, tmp_path):
    run, tmp = trip
    moved = tmp / "elsewhere"
    (tmp / "photos").rename(moved)
    inputs = BuildInputs(run=run, out_dir=tmp / "out", results_root=tmp / "results")
    with pytest.raises(FileNotFoundError, match="7 of 7 photos not found.*--photo-root"):
        PicksReviewBuilder().calc(inputs)
    assert not (tmp / "out").exists()                       # nothing half-written
    res = PicksReviewBuilder().calc(BuildInputs(run=run, out_dir=tmp / "out", results_root=tmp / "results",
                                                photo_root=moved))
    assert res.n_photos == 7


def test_no_faces_gives_an_empty_people_tab(trip, caplog):
    run, tmp = trip
    res = PicksReviewBuilder().calc(BuildInputs(run=run, out_dir=tmp / "out", results_root=tmp / "nowhere"))
    assert res.n_people == 0 and "People tab will be empty" in caplog.text


def test_people_rows_give_crops_cut_from_the_photos(trip):
    """A cloud run has no faces.csv here: the DB's people rows (photo + face box) become the People tab."""
    run, tmp = trip
    faces = (RunFace("E:/cloud/b.jpg", (0.25, 0.25, 0.5, 0.5)), RunFace("E:/cloud/a.jpg", (0.0, 0.0, 0.5, 0.5)))
    people = (RunPerson(-1, faces[:1]), RunPerson(3, faces), RunPerson(5, (RunFace("E:/cloud/absent.jpg", (0, 0, 1, 1)),)))
    cloud = RunRecord(run_id=run.run_id, album=run.album, photos=run.photos, people=people)
    res = PicksReviewBuilder().calc(BuildInputs(run=cloud, out_dir=tmp / "out", results_root=tmp / "nowhere",
                                                photo_root=tmp / "photos"))
    data = json.loads((tmp / "out" / "items.json").read_text(encoding="utf-8"))
    # biggest first, noise last; the face whose photo is not here is left out, the person kept
    assert [(p["id"], p["size"], len(p["crops"])) for p in data["people"]] == [(3, 2, 2), (5, 1, 0), (-1, 1, 1)]
    assert data["people"][0]["crops"][0]["photo"] == "b.jpg" and res.n_people == 3
    crop = Image.open(tmp / "out" / data["people"][0]["crops"][0]["img"])
    assert crop.size == (48, 36)                             # 0.5 of 64x48 plus a quarter margin each side


def test_cli_rebuilds_from_items_json(trip):
    run, tmp = trip
    PicksReviewBuilder().calc(BuildInputs(run=run, out_dir=tmp / "first", results_root=tmp / "results"))
    res = build_picks_review.main(["--items", str(tmp / "first" / "items.json"), "--out", str(tmp / "second")])
    assert res.n_picks == 2 and (tmp / "second" / "img" / "gone.jpg").exists()


@pytest.mark.parametrize("name", ["img/20260818_083208.jpg", "crops/face_0001.jpg", "img/x.png", "img/x.webp"])
def test_images_are_git_ignored(name):
    path = f"reports/2027-01-01_germany_picks_review/{name}"
    done = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO)
    assert done.returncode == 0, f"{path} is not git-ignored: photos must never be committed"
