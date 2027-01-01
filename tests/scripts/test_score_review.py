"""spec-125 R1-R4, R8: scripts/score_review.py scores a run against the owner's labels.

Slovakia numbers come from the committed review folder (JSON only: no photos, no network).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import score_review
from scripts.picks_review.labels import AgentFlags, Label, PicksReview
from scripts.picks_review.run_source import RunPhoto, RunRecord, RunSource
from scripts.score_review import ReviewScorer, ScoreInputs

SLOVAKIA = Path(__file__).resolve().parents[2] / "reports" / "2026-11-13_slovakia26_picks_review"


def _run(photos, run_id="run-new"):
    return RunRecord(run_id=run_id, album="Trip", photos=photos)


def _pick(key, score, scene=0, pick=True):
    return RunPhoto(key=key, path=f"D:/Trip/{key}", pick=pick, scene=scene, score=score)


def _review(labels, run_id="run-old"):
    return PicksReview(run_id=run_id, album="Trip", labels={k: Label(*v) for k, v in labels.items()})


def _tier(score, name):
    return next(t for t in score.tiers if t.name == name)


@pytest.mark.parametrize("ranking", ["tiers", "score"])
def test_reproduces_slovakia(ranking):
    run = RunSource.from_items(SLOVAKIA / "items.json")
    review = PicksReview.load(SLOVAKIA / "picks_review.json")
    score = ReviewScorer().calc(ScoreInputs(run=run, review=review, ranking=ranking))
    b10, b30, everything = (_tier(score, n) for n in ("Best 10", "Best 30", "All picks"))
    assert (b10.kept, b10.judged) == (10, 10)
    assert (b30.kept, b30.judged) == (28, 30)
    assert (everything.kept, everything.judged) == (219, 299)
    assert len(score.unjudged_picks) == 3                 # 3 picks in a scene the owner did not finish
    assert len(score.missed) == 29                        # the 29 "should pick" photos
    assert score.gate == "pass"


def test_tiers_ranking_caps_a_scene():
    # three top scores share scene 0: the app's cut takes at most 2 per scene while scene 1 still has a pick
    run = _run([_pick("a.jpg", 0.9), _pick("b.jpg", 0.8), _pick("c.jpg", 0.7), _pick("d.jpg", 0.1, scene=1)])
    review = _review({k: ("keep",) for k in ("a.jpg", "b.jpg", "c.jpg", "d.jpg")})
    tiers = ReviewScorer().calc(ScoreInputs(run=run, review=review, tops=(3,), ranking="tiers"))
    plain = ReviewScorer().calc(ScoreInputs(run=run, review=review, tops=(3,), ranking="score"))
    assert _tier(tiers, "Best 3").keys == ["a.jpg", "b.jpg", "d.jpg"]
    assert _tier(plain, "Best 3").keys == ["a.jpg", "b.jpg", "c.jpg"]
    assert plain.gate == "n/a"                            # no Best 10 / Best 30 asked for


def test_unknown_ranking_is_refused():
    run, review = _run([_pick("a.jpg", 0.5)]), _review({})
    with pytest.raises(ValueError, match="ranking must be one of"):
        ReviewScorer().calc(ScoreInputs(run=run, review=review, ranking="random"))


def _ranked_run(n, drops=(), unlabelled=()):
    photos = [_pick(f"p{i:02d}.jpg", 1 - i / 100, scene=i) for i in range(n)]
    labels = {p.key: ("drop",) if i in drops else ("keep",) for i, p in enumerate(photos) if i not in unlabelled}
    return _run(photos), _review(labels)


@pytest.mark.parametrize("drops, unlabelled, gate", [
    ((), (), "pass"),
    ((12, 20, 29), (), "pass"),                           # 27/30 = 90% is enough
    ((12, 20, 25, 29), (), "fail"),                       # 26/30
    ((3,), (), "fail"),                                   # a Best 10 drop
    ((), (15,), "incomplete"),                            # an unlabelled Best 30 photo
    ((1,), (15,), "fail"),                                # already failed, whatever the label says
])
def test_gate_verdicts(drops, unlabelled, gate):
    run, review = _ranked_run(40, drops, unlabelled)
    assert ReviewScorer().calc(ScoreInputs(run=run, review=review)).gate == gate


def test_missed_and_should_pick_photos():
    # the owner marked x.jpg "should pick" on the old run; the new run picks it (kept) and skips y.jpg (missed)
    run = _run([_pick("x.jpg", 0.9), _pick("y.jpg", 0.2, pick=False), _pick("new.jpg", 0.5)])
    review = _review({"x.jpg": ("miss",), "y.jpg": ("keep",), "z.jpg": ("drop", ("blurry",))})
    score = ReviewScorer().calc(ScoreInputs(run=run, review=review, tops=()))
    everything = _tier(score, "All picks")
    assert (everything.kept, everything.dropped, everything.unjudged) == (1, 0, ["new.jpg"])
    assert score.missed == ["y.jpg"]
    assert (score.wanted, score.wanted_picked) == (2, 1)
    assert score.unjudged_picks == ["new.jpg"]


def test_agent_disagreements():
    run = _run([_pick("a.jpg", 0.9), _pick("b.jpg", 0.8), _pick("c.jpg", 0.7), _pick("s.jpg", 0.1, pick=False)])
    review = _review({"a.jpg": ("keep",), "b.jpg": ("drop", ("near-duplicate of another pick",)),
                      "c.jpg": ("drop", ("dull / no value",)), "s.jpg": ("miss",)})
    agent = AgentFlags(run_id="run-old", agent="test-agent",
                       labels={"a.jpg": Label("drop", ("blurry",)), "b.jpg": Label("drop"), "c.jpg": Label("keep"),
                               "only-agent.jpg": Label("drop")})
    a = ReviewScorer().calc(ScoreInputs(run=run, review=review, agent=agent, tops=())).agent
    assert (a.compared, a.agreed) == (3, 1)
    assert (a.agent_drops_confirmed, a.agent_drops) == (1, 2)
    assert (a.owner_drops_caught, a.owner_drops) == (1, 2)
    assert [(d.key, d.owner.verdict, d.agent.verdict) for d in a.disagreements] == [
        ("a.jpg", "keep", "drop"), ("c.jpg", "drop", "keep")]


def test_bad_label_file_is_named(tmp_path):
    bad = tmp_path / "picks_review.json"
    bad.write_text(json.dumps({"photos": {"a.jpg": {"verdict": "maybe"}}}), encoding="utf-8")
    with pytest.raises(ValueError, match=r"picks_review\.json.*'a\.jpg'.*'maybe'"):
        PicksReview.load(bad)
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        PicksReview.load(bad)


def test_cli_writes_score_files(tmp_path, capsys):
    score = score_review.main(["--items", str(SLOVAKIA / "items.json"), "--review",
                               str(SLOVAKIA / "picks_review.json"), "--out", str(tmp_path)])
    saved = json.loads((tmp_path / "score.json").read_text(encoding="utf-8"))
    assert saved["gate"] == score.gate == "pass"
    assert saved["tiers"][1]["keep_rate"] == pytest.approx(28 / 30)
    md = (tmp_path / "score.md").read_text(encoding="utf-8")
    assert "| Best 30 | 30 | 28/30 |" in md
    assert md.isascii() and "28/30" in capsys.readouterr().out
