"""spec-125 R4: a run loads from the Albumify DB or a review folder's items.json (synthetic DB, no photos)."""
from __future__ import annotations

import json
import sqlite3

import pytest

from scripts.picks_review.run_source import NO_SCENE, RunFace, RunPerson, RunSource


def _make_db(path, scenes, selected, metrics, run_id="abc12345-run", album="Trip", people=None):
    con = sqlite3.connect(path)
    con.executescript("""
        create table albums (id text, name text);
        create table pipeline_runs (id text, album_id text);
        create table pipeline_results (run_id text, scene_clusters text, selected_images text, image_metrics text,
                                       fc_export_dir text);""")
    con.execute("insert into albums values ('alb', ?)", (album,))
    con.execute("insert into pipeline_runs values (?, 'alb')", (run_id,))
    con.execute("insert into pipeline_results values (?, ?, ?, ?, 'results/Trip/fc')",
                (run_id, json.dumps(scenes), json.dumps(selected), json.dumps(metrics)))
    if people is not None:
        con.execute("create table people (run_id text, person_index integer, face_instances text)")
        for index, faces in people.items():
            con.execute("insert into people values (?, ?, ?)", (run_id, index, json.dumps(faces)))
    con.commit()
    con.close()


def test_load_from_db_sorts_scene_lone_and_removed(tmp_path):
    db = tmp_path / "sim_bench.db"
    metrics = {"D:/Trip/a.jpg": {"composite_score": 0.61234, "sharpness": 0.4, "face_count": 2,
                                 "filter_reason": "Best in cluster"},
               "D:/Trip/gone.jpg": {"composite_score": 0.1, "filter_reason": "Sharpness 0.1 < 0.2"}}
    _make_db(db, {"3": ["D:/Trip/a.jpg", "D:/Trip/b.jpg"], "-1": ["D:/Trip/c.jpg"]}, ["D:/Trip/a.jpg"], metrics)
    run = RunSource(db).load("abc1")
    assert (run.run_id, run.album, run.fc_export_dir) == ("abc12345-run", "Trip", "results/Trip/fc")
    by = run.by_key
    assert (by["a.jpg"].scene, by["a.jpg"].pick, by["a.jpg"].score, by["a.jpg"].faces) == (3, True, 0.612, 2)
    assert by["c.jpg"].scene == NO_SCENE and by["gone.jpg"].scene is None
    assert by["b.jpg"].score == 0.0                          # in a scene, no metrics row
    assert [p.key for p in run.picks()] == ["a.jpg"]


def test_unknown_run_and_missing_db_are_named(tmp_path):
    db = tmp_path / "sim_bench.db"
    _make_db(db, {}, [], {})
    with pytest.raises(LookupError, match="'zzz': 0 matching runs"):
        RunSource(db).load("zzz")
    with pytest.raises(FileNotFoundError, match="nope.db"):
        RunSource(tmp_path / "nope.db").load("abc")


def test_same_file_name_twice_keeps_the_first(tmp_path, caplog):
    db = tmp_path / "sim_bench.db"
    _make_db(db, {"0": ["D:/Trip/day1/x.jpg", "D:/Trip/day2/x.jpg"]}, ["D:/Trip/day1/x.jpg"], {})
    run = RunSource(db).load("abc")
    assert run.by_key["x.jpg"].path == "D:/Trip/day1/x.jpg" and len(run.photos) == 2
    assert "two photos named x.jpg" in caplog.text


def test_from_items_reads_group_kinds(tmp_path):
    items = {"run": "r1", "album": "Trip", "groups": [
        {"id": "scene-7", "kind": "scene", "photos": [{"key": "a.jpg", "pick": True, "score": 0.5}]},
        {"id": "lone-0", "kind": "lone", "photos": [{"key": "b.jpg", "pick": False}]},
        {"id": "removed-0", "kind": "removed", "photos": [{"key": "c.jpg", "pick": False}]}]}
    path = tmp_path / "items.json"
    path.write_text(json.dumps(items), encoding="utf-8")
    run = RunSource.from_items(path)
    assert [(p.key, p.scene) for p in run.photos] == [("a.jpg", 7), ("b.jpg", NO_SCENE), ("c.jpg", None)]
    items["groups"][0]["kind"] = "mystery"
    path.write_text(json.dumps(items), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown kind 'mystery'"):
        RunSource.from_items(path)


def test_from_items_turns_the_original_link_back_into_a_path(tmp_path):
    photo = tmp_path / "my trip" / "a.jpg"
    items = {"run": "r1", "album": "Trip", "groups": [
        {"id": "scene-0", "kind": "scene", "photos": [{"key": "a.jpg", "pick": True, "full": photo.as_uri()}]}]}
    path = tmp_path / "items.json"
    path.write_text(json.dumps(items), encoding="utf-8")
    assert RunSource.from_items(path).photos[0].path == str(photo)


def test_a_sqlalchemy_url_reads_the_same_run_and_its_people(tmp_path):
    """--db takes a URL too (Neon in real use); a SQLite URL keeps the test offline."""
    db = tmp_path / "cloud.db"
    faces = [{"image_path": r"D:\Trip\a.jpg", "face_index": 0, "bbox": [0.1, 0.2, 0.3, 0.4]},
             {"image_path": r"D:\Trip\b.jpg", "bbox": None}]
    _make_db(db, {"0": ["D:/Trip/a.jpg"]}, ["D:/Trip/a.jpg"], {}, people={2: faces})
    run = RunSource(f"sqlite:///{db.as_posix()}").load("abc")
    assert [p.key for p in run.picks()] == ["a.jpg"]
    assert run.people == (RunPerson(2, (RunFace(r"D:\Trip\a.jpg", (0.1, 0.2, 0.3, 0.4)),)),)
    assert RunSource(db).load("abc").people == run.people        # the file path reads the same rows


def test_neon_without_a_database_url_is_named(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("ALBUMIFY_ENV_FILE", str(tmp_path / "missing.env"))
    with pytest.raises(LookupError, match="DATABASE_URL not set"):
        RunSource("neon").load("abc")
