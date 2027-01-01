"""spec-125 R4, R7: owner labels and agent flags load and are checked."""
from __future__ import annotations

import json

import pytest

from scripts.picks_review.labels import AgentFlags, PicksReview


def _write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_owner_labels_and_wanted(tmp_path):
    path = _write(tmp_path / "picks_review.json", {"run": "r1", "album": "Trip", "photos": {
        "a.jpg": {"verdict": "keep"}, "b.jpg": {"verdict": "drop", "reasons": ["blurry"]},
        "c.jpg": {"verdict": "miss"}}})
    review = PicksReview.load(path)
    assert review.labels["b.jpg"].reasons == ("blurry",)
    assert review.wanted() == {"a.jpg", "c.jpg"}


def test_agent_flags_need_a_name(tmp_path):
    flags = {"run": "r1", "photos": {"a.jpg": {"verdict": "drop", "reasons": ["eyes closed / not looking"]}}}
    with pytest.raises(ValueError, match="needs an 'agent' name"):
        AgentFlags.load(_write(tmp_path / "agent_flags.json", flags))
    loaded = AgentFlags.load(_write(tmp_path / "agent_flags.json", {**flags, "agent": "claude"}))
    assert loaded.agent == "claude" and loaded.labels["a.jpg"].verdict == "drop"


def test_unknown_reason_is_warned_not_dropped(tmp_path, caplog):
    path = _write(tmp_path / "agent_flags.json", {"agent": "x", "photos": {"a.jpg": {"verdict": "drop",
                                                                                     "reasons": ["too orange"]}}})
    assert AgentFlags.load(path).labels["a.jpg"].reasons == ("too orange",)
    assert "outside the page's list" in caplog.text


def test_photos_must_be_an_object(tmp_path):
    with pytest.raises(ValueError, match="'photos' object"):
        PicksReview.load(_write(tmp_path / "p.json", {"photos": []}))
