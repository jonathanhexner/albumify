"""spec-120 R4, R11, R12 (W6b): people edits through the public API, with production limits and wording.

Rename, merge and "not a person" change the job's rows at once (``job_people``, ``faces``) and write one ``user_edits``
row in the same transaction; a group marked "not a person" is left out of every read; another user's album or person
is 404; an album still being made answers 409. The world is ``album_world``: album ``a1`` (ann) has

    person_1   no name   faces 1-5 on p00 p10 p20 p20 p21 (face 3 is core, with a crop)
    person_2   "Leo"     faces 6-7 on p22 p23
    person_3   no name   face 8 on p90 (no crop)
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.orm import sessionmaker

from sim_bench.control.db import ControlDB
from sim_bench.control.jobs import EditsWouldBeLost, JobRepo
from sim_bench.control.models import Face, Job, Person, UserEdit
from sim_bench.public_api.album_repo import CHANGED, AlbumNotReady, BadEdit, EditConflict, PublicAlbumRepo
from sim_bench.public_api.limits import SITE_ORIGINS_ENV, load_limits
from sim_bench.public_api.wording import load_wording
from tests.public_api.album_world import ANN, BOB, EMAILS, make_world
from tests.public_api.conftest import public_app, r2_signer

NOW = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)
SITE = "http://localhost:3000"
LIMITS = load_limits()
WORDING = load_wording()


@pytest.fixture
def world(control_db_url):
    return make_world(control_db_url, clock=lambda: NOW)


def people(world, who=ANN, job="a1"):
    return {p.person_id: p for p in world.repo.people(who, job)}


def edits(world, job="a1"):
    with world.db.read_session() as s:
        return [(e.kind, e.payload) for e in s.scalars(select(UserEdit).where(UserEdit.job_id == job)
                                                       .order_by(UserEdit.id))]


def faces_by_cluster(world, job="a1"):
    with world.db.read_session() as s:
        return {f.face_id: f.person_id for f in s.scalars(select(Face).where(Face.job_id == job))}


def set_samples(world, samples):
    with world.db.session() as s:
        for person_id, ids in samples.items():
            s.get(Person, ("a1", person_id)).sample_ids = ids


class ut_Rename:
    def test_a_rename_shows_in_people_and_is_logged(self, world):
        assert world.repo.rename_person(ANN, "a1", "person_1", "  Grandma   Rose ") == "Grandma Rose"
        assert people(world)["person_1"].name == "Grandma Rose"
        assert edits(world) == [("rename", {"person_id": "person_1", "label": "Grandma Rose", "previous": ""})]
        with world.db.read_session() as s:
            assert s.scalars(select(UserEdit.ts)).one().replace(tzinfo=timezone.utc) == NOW

    @pytest.mark.parametrize("name", ["   ", "x" * (LIMITS.max_name + 1), "\u200b", "\u202e", "\u200b\u200d \ufeff",
                                      "\x00\x07", "\u2066\u2069\u00ad"],
                             ids=["spaces", "one_over", "zero_width", "rtl_override", "joiners", "controls",
                                  "isolates"])
    def test_an_empty_or_long_name_is_refused_in_the_files_words(self, world, name):
        """Invisible, control and direction-override characters alone would show a blank or reversed name."""
        with pytest.raises(BadEdit, match=WORDING.people["bad_name"]):
            world.repo.rename_person(ANN, "a1", "person_1", name)
        assert edits(world) == [] and people(world)["person_1"].name is None

    def test_a_name_of_exactly_the_longest_length_is_kept(self, world):
        name = "x" * LIMITS.max_name
        assert world.repo.rename_person(ANN, "a1", "person_1", f"  {name} ") == name
        assert people(world)["person_1"].name == name

    @pytest.mark.parametrize("given,kept", [
        ("Jos\u00e9 \u674e \U0001f642", "Jos\u00e9 \u674e \U0001f642"),
        ("\U0001f468\u200d\U0001f469\u200d\U0001f467 family", "\U0001f468\u200d\U0001f469\u200d\U0001f467 family"),
        ("Ann\u202egro", "Anngro"),                       # the override is dropped, the letters kept
        ("<script>alert(1)</script>", "<script>alert(1)</script>"),   # stored as text; the website escapes it
    ], ids=["unicode", "emoji_sequence", "override_inside", "script"])
    def test_any_visible_name_is_stored_as_written(self, world, given, kept):
        assert world.repo.rename_person(ANN, "a1", "person_1", given) == kept
        assert people(world)["person_1"].name == kept
        assert edits(world)[0][1]["label"] == kept

    def test_the_same_name_again_changes_and_logs_nothing(self, world):
        assert world.repo.rename_person(ANN, "a1", "person_2", " Leo ") == "Leo"
        assert edits(world) == [] and people(world)["person_2"].name == "Leo"


class ut_Merge:
    def test_faces_move_counts_add_up_and_the_others_are_gone(self, world):
        set_samples(world, {"person_1": ["p00"], "person_2": ["p22", "p00"], "person_3": ["p90"]})
        assert world.repo.merge_people(ANN, "a1", "person_1", ["person_3", "person_2"]) == "person_1"
        got = people(world)
        assert list(got) == ["person_1"]
        p = got["person_1"]
        assert (p.face_count, p.image_count, p.small) == (8, 7, False)      # 5 + 2 + 1 faces; p20 counted once
        assert p.name == "Leo"                         # no name of its own: the first named other's
        assert p.crop_key == "faces/3.jpg"             # thumbnail rebuilt from the faces: still the core face
        assert set(faces_by_cluster(world).values()) == {1}
        with world.db.read_session() as s:
            assert s.get(Person, ("a1", "person_1")).sample_ids == ["p00", "p90", "p22"]   # own, then others
            assert s.get(Person, ("a1", "person_2")) is None and s.get(Person, ("a1", "person_3")) is None

    def test_the_merge_is_logged_with_what_each_person_was(self, world):
        world.repo.merge_people(ANN, "a1", "person_2", ["person_3"])
        (kind, payload), = edits(world)
        assert kind == "merge" and payload["into"] == "person_2" and payload["others"] == ["person_3"]
        assert payload["moved_faces"] == {"person_3": [8]}
        assert payload["before"]["person_3"] == {"cluster_id": 3, "face_count": 1, "sample_ids": [], "label": "",
                                                 "position": 2}
        assert payload["before"]["person_2"]["face_count"] == 2
        assert people(world)["person_2"].name == "Leo"          # a named person keeps its own name

    def test_the_log_tells_which_faces_came_from_whom(self, world):
        """A merge of two others can be undone into the right groups (a later undo)."""
        world.repo.merge_people(ANN, "a1", "person_1", ["person_2", "person_3"])
        assert edits(world)[0][1]["moved_faces"] == {"person_2": [6, 7], "person_3": [8]}

    def test_the_face_count_is_counted_from_the_faces(self, world):
        """A stored count that drifted from the faces rows is not carried into the merge."""
        with world.db.session() as s:
            s.get(Person, ("a1", "person_2")).face_count = 40
        world.repo.merge_people(ANN, "a1", "person_1", ["person_2"])
        assert people(world)["person_1"].face_count == 7                  # 5 + 2 faces rows

    def test_too_many_others_is_refused(self, world):
        others = [f"person_{i}" for i in range(10, 11 + LIMITS.max_merge)]
        with pytest.raises(BadEdit, match=WORDING.people["merge_too_many"]):
            world.repo.merge_people(ANN, "a1", "person_1", others)

    def test_a_person_listed_twice_is_merged_once(self, world):
        world.repo.merge_people(ANN, "a1", "person_1", ["person_3", "person_3"])
        assert people(world)["person_1"].face_count == 6
        assert edits(world)[0][1]["others"] == ["person_3"]

    @pytest.mark.parametrize("others,key", [([], "merge_none"), (["person_1"], "merge_self"),
                                            (["person_2", "person_1"], "merge_self")])
    def test_no_others_or_itself_is_refused(self, world, others, key):
        with pytest.raises(BadEdit, match=WORDING.people[key]):
            world.repo.merge_people(ANN, "a1", "person_1", others)
        assert edits(world) == [] and len(people(world)) == 3

    def test_one_unknown_person_changes_nothing(self, world):
        before = faces_by_cluster(world)
        assert world.repo.merge_people(ANN, "a1", "person_1", ["person_2", "person_9"]) is None
        assert faces_by_cluster(world) == before and len(people(world)) == 3 and edits(world) == []

    def test_a_person_without_a_face_group_cannot_receive_faces(self, world):
        with world.db.session() as s:
            s.get(Person, ("a1", "person_1")).cluster_id = None
        with pytest.raises(BadEdit, match=WORDING.people["cannot_merge"]):
            world.repo.merge_people(ANN, "a1", "person_1", ["person_2"])
        assert edits(world) == []


class ut_NotAPerson:
    def test_a_marked_group_is_left_out_of_people(self, world):
        assert world.repo.mark_not_a_person(ANN, "a1", "person_3") == "person_3"
        assert list(people(world)) == ["person_1", "person_2"]
        assert edits(world) == [("not_a_person", {"person_id": "person_3"})]
        with world.db.read_session() as s:
            assert s.get(Person, ("a1", "person_3")).not_a_person is True       # kept, for a later undo
        assert [p.photo_id for p in world.repo.photos(ANN, "a1", "all").photos if p.photo_id == "p90"] == ["p90"]

    def test_a_marked_group_cannot_be_edited_again(self, world):
        world.repo.mark_not_a_person(ANN, "a1", "person_3")
        assert world.repo.mark_not_a_person(ANN, "a1", "person_3") == "person_3"     # again: the same answer
        assert world.repo.rename_person(ANN, "a1", "person_3", "Ghost") is None
        assert world.repo.merge_people(ANN, "a1", "person_1", ["person_3"]) is None
        assert world.repo.merge_people(ANN, "a1", "person_3", ["person_1"]) is None
        assert len(edits(world)) == 1


    def test_every_group_marked_leaves_nobody(self, world):
        for pid in ("person_1", "person_2", "person_3"):
            world.repo.mark_not_a_person(ANN, "a1", pid)
        assert world.repo.people(ANN, "a1") == []
        assert world.repo.mark_not_a_person(ANN, "a1", "person_9") is None           # never was: 404


class ut_Ownership:
    @pytest.mark.parametrize("edit", [
        lambda r, who, job: r.rename_person(who, job, "person_1", "Mallory"),
        lambda r, who, job: r.merge_people(who, job, "person_1", ["person_2"]),
        lambda r, who, job: r.mark_not_a_person(who, job, "person_1")])
    def test_another_users_album_or_person_is_not_found(self, world, edit):
        assert edit(world.repo, BOB, "a1") is None                   # ann's album
        assert edit(world.repo, ANN, "b1") is None                   # bob's album, a person id ann also has
        assert edit(world.repo, ANN, "own") is None                  # the owner's own run: nobody's here
        assert edit(world.repo, ANN, "missing") is None
        assert len(people(world)) == 3 and len(people(world, BOB, "b1")) == 1
        assert edits(world) == [] and edits(world, "b1") == []


class ut_NotReady:
    @pytest.mark.parametrize("edit", [
        lambda r: r.rename_person(ANN, "run1", "person_1", "Ann"),
        lambda r: r.merge_people(ANN, "run1", "person_1", ["person_2"]),
        lambda r: r.mark_not_a_person(ANN, "run1", "person_1")])
    def test_an_album_being_made_answers_409(self, world, edit):
        with pytest.raises(AlbumNotReady):
            edit(world.repo)

    @pytest.mark.parametrize("edit", [
        lambda r: r.rename_person(ANN, "fail1", "person_1", "Ann"),
        lambda r: r.merge_people(ANN, "fail1", "person_1", ["person_2"]),
        lambda r: r.mark_not_a_person(ANN, "fail1", "person_1")])
    def test_an_album_that_failed_after_loading_answers_409(self, world, edit):
        """Its person rows exist (it failed after loading) but the album shows nobody: no edit is made."""
        with world.db.session() as s:
            for i, pid in enumerate(("person_1", "person_2")):
                s.add(Person(job_id="fail1", person_id=pid, cluster_id=i + 1, face_count=1, position=i))
        with pytest.raises(EditConflict, match=WORDING.people["album_failed"]) as e:
            edit(world.repo)
        assert e.value.status == "failed" and edits(world, "fail1") == []


class ut_Conflicts:
    """Two edits of the same people at once (two tabs, two devices). Postgres locks the rows (``FOR UPDATE``), so
    the second waits, then finds its group merged away; SQLite has no row lock, so the second finds the row gone at
    commit. Either way: 409 and nothing half-done."""

    def test_crossed_merges_the_second_is_409(self, world):
        assert world.repo.merge_people(ANN, "a1", "person_2", ["person_3"]) == "person_2"
        before = faces_by_cluster(world)
        with pytest.raises(EditConflict, match=WORDING.people["changed_meanwhile"]) as e:
            world.repo.merge_people(ANN, "a1", "person_3", ["person_2"])
        assert e.value.status == CHANGED
        assert faces_by_cluster(world) == before and len(edits(world)) == 1
        with pytest.raises(EditConflict):
            world.repo.rename_person(ANN, "a1", "person_3", "Ghost")

    def test_a_group_removed_between_read_and_commit_is_409(self, world, control_db_url, monkeypatch):
        """SQLite: the other edit commits after this one read the rows; this one's commit finds them gone."""
        if not control_db_url.startswith("sqlite"):
            pytest.skip("Postgres holds the row lock: the other session would wait for this one")
        real = world.repo._editable

        def then_someone_else_merges(s, *args):
            found = real(s, *args)
            with world.db.session() as other:
                other.delete(other.get(Person, ("a1", "person_1")))
            return found
        monkeypatch.setattr(world.repo, "_editable", then_someone_else_merges)
        before = faces_by_cluster(world)
        with pytest.raises(EditConflict, match=WORDING.people["changed_meanwhile"]):
            world.repo.merge_people(ANN, "a1", "person_1", ["person_2"])
        assert faces_by_cluster(world) == before and edits(world) == []


class ut_NoReloadOverEdits:
    """W6b review (fit M1): re-loading a job rewrites its people and faces rows, so a public job its user edited
    is never re-queued in place; the log says why."""

    def test_an_edited_public_job_is_not_requeued(self, world, caplog):
        world.repo.rename_person(ANN, "a1", "person_1", "Rose")
        with pytest.raises(EditsWouldBeLost):
            JobRepo(world.db).create("a1", runner="modal_gpu")
        assert "a1 not re-queued in place" in caplog.text
        with world.db.read_session() as s:
            assert s.get(Job, "a1").status == "succeeded"
        assert people(world)["person_1"].name == "Rose"

    def test_without_edits_or_for_the_owner_it_still_is(self, world):
        assert JobRepo(world.db).create("b1", runner="modal_gpu").status == "queued"
        assert JobRepo(world.db).create("own", runner="modal_gpu").status == "queued"


def failing_sessions(world, at):
    """Real sessions whose ``flush`` of the user_edits row (``at="flush"``) or whose commit (``"commit"``, after the
    rows are flushed) raises."""
    real = sessionmaker(bind=world.engine, expire_on_commit=False)

    def make():
        s = real()
        if at == "flush":
            flush = s.flush

            def broken_flush(*a, **k):
                if any(isinstance(o, UserEdit) for o in s.new):
                    raise RuntimeError("the user_edits row did not flush")
                return flush(*a, **k)
            s.flush = broken_flush
        else:
            def broken_commit():
                s.flush()
                raise RuntimeError("the commit failed")
            s.commit = broken_commit
        return s
    return make


class ut_OneTransaction:
    @pytest.mark.parametrize("at", ["flush", "commit"])
    def test_the_log_row_failing_at_flush_or_commit_changes_nothing(self, world, monkeypatch, at):
        monkeypatch.setattr(world.repo, "_sessions", failing_sessions(world, at))
        with pytest.raises(RuntimeError):
            world.repo.rename_person(ANN, "a1", "person_1", "Rose")
        with pytest.raises(RuntimeError):
            world.repo.merge_people(ANN, "a1", "person_1", ["person_2"])
        with pytest.raises(RuntimeError):
            world.repo.mark_not_a_person(ANN, "a1", "person_3")
        got = people(world)
        assert len(got) == 3 and got["person_1"].name is None and got["person_1"].face_count == 5
        assert set(faces_by_cluster(world).values()) == {1, 2, 3} and edits(world) == []

    def test_no_log_no_change(self, world, monkeypatch):
        """The change and its user_edits row are committed together or not at all."""
        def broken(*a, **k):
            raise RuntimeError("the log write failed")
        monkeypatch.setattr(world.repo, "_log", broken)
        with pytest.raises(RuntimeError):
            world.repo.rename_person(ANN, "a1", "person_1", "Rose")
        with pytest.raises(RuntimeError):
            world.repo.merge_people(ANN, "a1", "person_1", ["person_2"])
        with pytest.raises(RuntimeError):
            world.repo.mark_not_a_person(ANN, "a1", "person_3")
        got = people(world)
        assert len(got) == 3 and got["person_1"].name is None and got["person_1"].face_count == 5
        assert set(faces_by_cluster(world).values()) == {1, 2, 3}

    def test_every_edit_is_logged_in_order(self, world):
        world.repo.rename_person(ANN, "a1", "person_1", "Rose")
        world.repo.merge_people(ANN, "a1", "person_1", ["person_2"])
        world.repo.mark_not_a_person(ANN, "a1", "person_3")
        assert [k for k, _ in edits(world)] == ["rename", "merge", "not_a_person"]


class ut_Routes:
    @pytest.fixture
    def client(self, world, signer):
        return public_app(signer, world.accounts, albums=world.repo, links=r2_signer(), limits=LIMITS,
                          clock=lambda: NOW)

    @staticmethod
    def auth(signer, who=ANN):
        return {"Authorization": f"Bearer {signer.token(sub=who, email=EMAILS[who])}"}

    def test_rename_answers_with_the_people(self, client, signer):
        r = client.patch("/v1/albums/a1/people/person_1", json={"name": "Rose"}, headers=self.auth(signer))
        assert r.status_code == 200, r.text
        body = {p["person_id"]: p for p in r.json()}
        assert body["person_1"]["name"] == "Rose" and body["person_1"]["crop_url"].startswith("https://")

    def test_merge_and_not_a_person_answer_with_the_people(self, client, signer):
        r = client.post("/v1/albums/a1/people/merge", json={"into": "person_1", "others": ["person_2"]},
                        headers=self.auth(signer))
        assert r.status_code == 200, r.text
        assert [(p["person_id"], p["face_count"]) for p in r.json()] == [("person_1", 7), ("person_3", 1)]
        r = client.post("/v1/albums/a1/people/person_3/not-a-person", headers=self.auth(signer))
        assert r.status_code == 200 and [p["person_id"] for p in r.json()] == ["person_1"]
        r = client.get("/v1/albums/a1/people", headers=self.auth(signer))
        assert [p["person_id"] for p in r.json()] == ["person_1"]

    def test_refusals_are_422_in_the_files_words(self, client, signer):
        r = client.post("/v1/albums/a1/people/merge", json={"into": "person_1", "others": ["person_1"]},
                        headers=self.auth(signer))
        assert r.status_code == 422 and r.json()["detail"] == WORDING.people["merge_self"]
        r = client.patch("/v1/albums/a1/people/person_1", json={"name": " "}, headers=self.auth(signer))
        assert r.status_code == 422 and r.json()["detail"] == WORDING.people["bad_name"]

    @pytest.mark.parametrize("method,path,body", [
        ("patch", "/v1/albums/a1/people/person_1", {"name": "Mallory"}),
        ("post", "/v1/albums/a1/people/merge", {"into": "person_1", "others": ["person_2"]}),
        ("post", "/v1/albums/a1/people/person_1/not-a-person", None)])
    def test_another_user_gets_404_and_a_running_album_409(self, client, signer, method, path, body):
        kwargs = {"json": body} if body is not None else {}
        assert getattr(client, method)(path, headers=self.auth(signer, BOB), **kwargs).status_code == 404
        r = getattr(client, method)(path.replace("/a1/", "/run1/"), headers=self.auth(signer), **kwargs)
        assert r.status_code == 409 and r.json()["detail"]["status"] == "running"

    def test_an_unknown_field_is_refused(self, client, signer):
        r = client.post("/v1/albums/a1/people/merge", json={"into": "person_1", "other": ["person_2"]},
                        headers=self.auth(signer))
        assert r.status_code == 422 and len(people_of(client, signer)) == 3

    def test_patch_is_allowed_from_the_website(self, world, signer, monkeypatch):
        """A real browser preflight for the rename route, from the website's address."""
        monkeypatch.setenv(SITE_ORIGINS_ENV, SITE)
        c = public_app(signer, world.accounts, albums=world.repo, links=r2_signer(), limits=load_limits())
        r = c.options("/v1/albums/a1/people/person_1", headers={
            "Origin": SITE, "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type"})
        assert r.status_code == 200 and r.headers["access-control-allow-origin"] == SITE
        assert "PATCH" in r.headers["access-control-allow-methods"]

    def test_marking_twice_answers_200_with_the_people(self, client, signer):
        for _ in range(2):
            r = client.post("/v1/albums/a1/people/person_3/not-a-person", headers=self.auth(signer))
            assert r.status_code == 200 and [p["person_id"] for p in r.json()] == ["person_1", "person_2"]

    def test_every_group_marked_answers_an_empty_list(self, client, signer):
        for pid in ("person_1", "person_2", "person_3"):
            r = client.post(f"/v1/albums/a1/people/{pid}/not-a-person", headers=self.auth(signer))
        assert r.status_code == 200 and r.json() == []

    def test_a_merge_with_a_hidden_group_is_404(self, client, signer):
        client.post("/v1/albums/a1/people/person_3/not-a-person", headers=self.auth(signer))
        r = client.post("/v1/albums/a1/people/merge", json={"into": "person_1", "others": ["person_3"]},
                        headers=self.auth(signer))
        assert r.status_code == 404 and len(people_of(client, signer)) == 2

    def test_a_crossed_merge_and_a_failed_album_are_409(self, world, client, signer):
        client.post("/v1/albums/a1/people/merge", json={"into": "person_1", "others": ["person_2"]},
                    headers=self.auth(signer))
        r = client.post("/v1/albums/a1/people/merge", json={"into": "person_2", "others": ["person_1"]},
                        headers=self.auth(signer))
        assert r.status_code == 409 and r.json()["detail"] == {"message": WORDING.people["changed_meanwhile"],
                                                               "status": CHANGED}
        with world.db.session() as s:
            s.add(Person(job_id="fail1", person_id="person_1", cluster_id=1, face_count=1))
        r = client.patch("/v1/albums/fail1/people/person_1", json={"name": "Ann"}, headers=self.auth(signer))
        assert r.status_code == 409 and r.json()["detail"]["message"] == WORDING.people["album_failed"]

    def test_oversized_bodies_are_refused_before_any_query(self, client, signer):
        r = client.patch("/v1/albums/a1/people/person_1", json={"name": "x" * (4 * LIMITS.max_name + 1)},
                         headers=self.auth(signer))
        assert r.status_code == 422
        many = [f"person_{i}" for i in range(LIMITS.max_merge + 1)]
        r = client.post("/v1/albums/a1/people/merge", json={"into": "person_1", "others": many},
                        headers=self.auth(signer))
        assert r.status_code == 422
        r = client.post("/v1/albums/a1/people/merge", json={"into": "person_1", "others": ["p" * 65]},
                        headers=self.auth(signer))
        assert r.status_code == 422 and len(people_of(client, signer)) == 3

    def test_a_script_in_a_name_comes_back_as_text(self, client, signer):
        name = "<img src=x onerror=alert(1)>"
        r = client.patch("/v1/albums/a1/people/person_1", json={"name": name}, headers=self.auth(signer))
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")
        assert {p["person_id"]: p["name"] for p in r.json()}["person_1"] == name


class ut_Migration:
    def test_an_older_database_gets_the_w6b_columns(self, tmp_path):
        """``_add_missing_columns`` adds ``job_people.not_a_person``, ``jobs.rerun_of``, ``uploads.originals_of``;
        an older person (NULL) is shown."""
        path = tmp_path / "old.db"
        ControlDB(f"sqlite:///{path.as_posix()}").engine.dispose()
        con = sqlite3.connect(path)
        for table, col in (("job_people", "not_a_person"), ("jobs", "rerun_of"), ("uploads", "originals_of")):
            con.execute(f"ALTER TABLE {table} DROP COLUMN {col}")
        con.execute("INSERT INTO jobs (id, status, runner, pipeline, n_inputs, owner_id, created_at) "
                    "VALUES ('j', 'succeeded', 'modal_gpu', 'default', 1, 'user_ann', '2026-12-01 10:00:00')")
        con.execute("INSERT INTO job_people (job_id, person_id, cluster_id, face_count, sample_ids, label, position) "
                    "VALUES ('j', 'person_1', 1, 3, '[]', '', 0)")
        con.commit()
        con.close()
        db = ControlDB(f"sqlite:///{path.as_posix()}")
        insp = inspect(db.engine)
        assert "not_a_person" in {c["name"] for c in insp.get_columns("job_people")}
        assert "rerun_of" in {c["name"] for c in insp.get_columns("jobs")}
        assert "originals_of" in {c["name"] for c in insp.get_columns("uploads")}
        repo = PublicAlbumRepo(sessionmaker(bind=db.engine, expire_on_commit=False), limits=LIMITS)
        assert [p.person_id for p in repo.people("user_ann", "j")] == ["person_1"]


def people_of(client, signer, who=ANN):
    return client.get("/v1/albums/a1/people", headers=ut_Routes.auth(signer, who)).json()
