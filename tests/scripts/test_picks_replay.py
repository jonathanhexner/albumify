"""spec-127 R9: the offline replay runs the real BestPicker on a stored run and scores each variant."""
from __future__ import annotations

import json
import pickle

from scripts.picks_replay import PicksReplay, ReplayData, ReplayInputs, Variant
from scripts.picks_review.labels import PicksReview


def _metrics(q, pp=0.0, faces=0):
    return {"quality_score": q, "composite_score": q + pp, "person_penalty": pp, "iqa_score": 0.6, "ava_score": 0.5,
            "face_count": faces, "face_eyes_scores": [], "face_smile_scores": []}


def _data(tmp_path):
    """A burst a1/a2 split over two face groups (both picked by the stored run), b alone, s removed as blurry."""
    m = {"D:/t/a1.jpg": _metrics(0.60), "D:/t/a2.jpg": _metrics(0.70), "D:/t/b.jpg": _metrics(0.50),
         "D:/t/s.jpg": {"quality_score": None, "person_penalty": None, "composite_score": None, "iqa_score": 0.5,
                        "ava_score": 0.6, "face_count": 0}}
    results = {"image_metrics": m, "scene_clusters": {"0": ["D:/t/a1.jpg", "D:/t/a2.jpg"], "1": ["D:/t/b.jpg"]},
               "face_subclusters": {"0": {"0": {"images": ["D:/t/a1.jpg"]}, "1": {"images": ["D:/t/a2.jpg"]}},
                                    "1": {"0": {"images": ["D:/t/b.jpg"]}}}}
    photos = [{"photo_id": s, "taken_at": f"2026-08-22T16:13:0{i}"} for i, s in enumerate(["a1", "a2", "b", "s"])]
    emb = {"x/a1.jpg": [1, 0, 0], "x/a2.jpg": [0.99, 0.05, 0], "x/b.jpg": [0, 1, 0], "x/s.jpg": [0, 0, 1]}
    pickle.dump({"run_id": "r1", "results": results, "photos": photos, "emb": emb}, open(tmp_path / "run.pkl", "wb"))
    (tmp_path / "eyes.json").write_text("[]")
    sharp = {"a1": {"max": 0.5}, "a2": {"max": 0.5}, "b": {"max": 0.5}, "s": {"max": 0.4}}
    (tmp_path / "sharp.json").write_text(json.dumps(sharp))
    labels = {"a1.jpg": {"verdict": "drop"}, "a2.jpg": {"verdict": "keep"}, "b.jpg": {"verdict": "keep"},
              "s.jpg": {"verdict": "miss"}}
    (tmp_path / "picks_review.json").write_text(json.dumps({"run": "r1", "photos": labels}))
    return ReplayData.load(tmp_path), PicksReview.load(tmp_path / "picks_review.json")


class ut_PicksReplay:
    def test_variants_change_what_they_should(self, tmp_path):
        data, review = _data(tmp_path)
        base, dedup, sharp = PicksReplay(data).calc(ReplayInputs(review=review, variants=(
            Variant("base"), Variant("C", dedup=True), Variant("B", sharp=True))))
        assert (base.picks, base.cuts["All picks"], base.missed) == (3, "2/3", 1)   # the stored run
        assert (dedup.picks, dedup.cuts["All picks"]) == (2, "2/2")                 # a1 goes, a2 (better) stays
        assert (sharp.picks, sharp.missed) == (4, 0)                                # s back, judged alone
