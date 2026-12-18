"""spec-118 W1 (R1 R2 R6): picks ranked by score across scenes, Best N spread over scenes."""
from __future__ import annotations

from sim_bench.album.tiers import AlbumTiers, TierInputs, TierPick


def _pick(pid: str, score, scene: int, taken_at=None) -> TierPick:
    return TierPick(photo_id=pid, score=score, scene=scene, taken_at=taken_at)


class ut_AlbumTiers:
    def test_ranks_by_score_across_scenes(self):
        picks = [_pick("a", 0.5, 0), _pick("b", 0.9, 1), _pick("c", 0.7, 0), _pick("d", None, 2),
                 _pick("e", 0.7, 3, "2026-08-20T09:00:00"), _pick("f", 0.7, 4, "2026-08-19T09:00:00")]
        ranked = [p.photo_id for p in AlbumTiers().rank(picks)]
        # ties go to the earlier photo: f (Aug 19) before e (Aug 20) before c (no date); no score is last
        assert ranked == ["b", "f", "e", "c", "a", "d"]

    def test_best_n_spreads_over_scenes(self):
        # scene 0 holds the four best photos; with a cap of 2, two other scenes get in before its 3rd and 4th
        picks = [_pick("s0a", 0.99, 0), _pick("s0b", 0.98, 0), _pick("s0c", 0.97, 0), _pick("s0d", 0.96, 0),
                 _pick("s1a", 0.50, 1), _pick("s2a", 0.40, 2)]
        res = AlbumTiers().calc(TierInputs(picks=picks, top=4))
        assert [p.photo_id for p in res.best] == ["s0a", "s0b", "s1a", "s2a"]
        assert res.n_scenes == 3 and not res.short

    def test_best_n_fills_by_score_when_scenes_run_out(self):
        # only one other scene: N is still reached by taking scene 0's 3rd photo next, in rank order
        picks = [_pick("s0a", 0.99, 0), _pick("s0b", 0.98, 0), _pick("s0c", 0.97, 0), _pick("s1a", 0.5, 1)]
        res = AlbumTiers().calc(TierInputs(picks=picks, top=4))
        assert [p.photo_id for p in res.best] == ["s0a", "s0b", "s0c", "s1a"]

    def test_photos_in_no_scene_each_count_as_their_own_scene(self):
        picks = [_pick("n1", 0.9, -1), _pick("n2", 0.8, -1), _pick("n3", 0.7, -1), _pick("s0", 0.1, 0)]
        res = AlbumTiers().calc(TierInputs(picks=picks, top=3))
        assert [p.photo_id for p in res.best] == ["n1", "n2", "n3"]
        assert res.n_scenes == 3

    def test_fewer_picks_than_n(self):
        picks = [_pick(f"p{i}", 0.1 * i, i) for i in range(7)]
        res = AlbumTiers().calc(TierInputs(picks=picks, top=30))
        assert len(res.best) == 7 and res.short
        assert [p.photo_id for p in res.best] == [f"p{i}" for i in range(6, -1, -1)]

    def test_no_top_returns_the_whole_ranking(self):
        picks = [_pick("a", 0.2, 0), _pick("b", 0.3, 0), _pick("c", 0.1, 0)]
        res = AlbumTiers().calc(TierInputs(picks=picks))
        assert [p.photo_id for p in res.best] == ["b", "a", "c"] == [p.photo_id for p in res.ranked]
        assert not res.short
