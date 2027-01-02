"""Normalize a PipelineContext into the `Album` contract (spec-106 P0).

The heart is `classify()` — a PURE function that derives each photo's status (pick / near-dup /
not-selected / set-aside) from state the pipeline already produces (selected_images, scene_clusters,
set_aside, scores, near_dup_of). The user's point: that information already exists; this surfaces it formally.
`normalize()` is the thin translator that pulls the plain data off the context and assembles the Album.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple

from sim_bench.pipeline.clustering_labels import is_noise
from sim_bench.album.schema import (
    Album, Counts, Dropped, Person, Pick, ScoreBreakdown,
    PICK, NEAR_DUP, NOT_SELECTED, SET_ASIDE,
)

__all__ = ["classify", "normalize", "canonical_scene_ids", "chrono_key"]


def classify(
    all_ids: set,
    selected: List[str],
    labels: Dict[str, int],
    set_aside: Dict[str, dict],
    scores: Dict[str, float],
    near_dup_of: Optional[Mapping[str, str]] = None,
    moment_twin_of: Optional[Mapping[str, str]] = None,
) -> Dict[str, Tuple[str, str, List[str]]]:
    """Per-photo status derivation. Pure — plain data in, {id: (status, detail, beaten_by)} out.

    Priority: selected → pick; else triaged → set_aside; else a near-duplicate of one pick → near_dup;
    else a survivor that wasn't picked → not_selected.

    spec-118 R14 / SIGHTING-162: ``near_dup`` comes only from ``near_dup_of`` (photo → the one pick it
    duplicates, written by select_best's similarity + time check); ``beaten_by`` is that one pick. Sharing a
    scene with a pick is no longer enough. No map (``None``, e.g. a context from before spec-118) means no
    near-duplicates: every unpicked survivor is ``not_selected``. The winner must be a pick of the same scene;
    anything else is ignored (defensive: the map and the labels come from the same run).

    spec-127 R7: ``moment_twin_of`` (a pick select_best removed -> the pick kept for that moment, similar AND close
    in time, in any scene or in none) also makes a ``near_dup``, beaten by that kept pick.
    """
    selected_set = set(selected)
    near_dup_of = near_dup_of or {}
    moment_twin_of = moment_twin_of or {}
    out: Dict[str, Tuple[str, str, List[str]]] = {}
    for sid in all_ids:
        if sid in selected_set:
            out[sid] = (PICK, "", [])
        elif sid in set_aside:
            out[sid] = (SET_ASIDE, set_aside[sid].get("reason", "set aside in triage"), [])
        elif moment_twin_of.get(sid) in selected_set:
            out[sid] = (NEAR_DUP, "a stronger shot of this moment was kept", [moment_twin_of[sid]])
        elif _is_near_dup(sid, near_dup_of.get(sid), selected_set, labels):
            out[sid] = (NEAR_DUP, "a stronger shot of this moment was kept", [near_dup_of[sid]])
        else:
            out[sid] = (NOT_SELECTED, "not among the top picks", [])
    return out


def _is_near_dup(sid: str, winner: Optional[str], selected: set, labels: Dict[str, int]) -> bool:
    if winner is None or winner not in selected:
        return False
    cid = labels.get(sid)
    # SIGHTING-146: noise (-1) is "in no scene", so it has no moment a pick could share
    return cid is not None and not is_noise(cid) and labels.get(winner) == cid


def _canonical_scene_ids(labels: Dict[str, int], chrono) -> Dict[str, int]:
    """Renumber scene clusters 0..n-1 by their earliest photo; noise (-1) is left alone.

    HDBSCAN's cluster *ids* depend on the row order it is handed, and the embedding dict the
    pipeline gives it is not order-stable (SIGHTING-126): the same photos can come back as cluster 0
    in one run and cluster 1 in the next, with the partition itself unchanged. The album therefore
    does its own numbering, which is what makes album.json reproducible (spec-110 AC4) and also
    makes scene 0 the first scene of the trip rather than an arbitrary one.
    """
    real = sorted({c for c in labels.values() if c >= 0})
    earliest = {c: min((sid for sid, cc in labels.items() if cc == c), key=chrono) for c in real}
    remap = {c: i for i, c in enumerate(sorted(real, key=lambda c: chrono(earliest[c])))}
    return {sid: remap.get(c, c) for sid, c in labels.items()}


def chrono_key(taken_at: Dict[str, Optional[str]]):
    """Album reading-order key over ISO capture times: timed photos first, by time, then by id.

    Same ordering as :func:`_chrono_sorter`, for callers holding plain ISO strings (spec-112: the
    control plane rebuilds the album from DB rows and must order it exactly as the worker did).
    """
    def key(sid: str):
        ts = taken_at.get(sid)
        return (0, ts, sid) if ts else (1, "", sid)

    return key


canonical_scene_ids = _canonical_scene_ids   # public name; the control plane reuses the numbering


def _chrono_sorter(context, stem):
    """Sort key for a photo id: EXIF capture time when available, else the id (filename stem).

    Both orderings are stable across runs -- that is the point. Ids sort chronologically for
    camera-named files (``20260822_181233``), so a trip with no EXIF time still reads in order.
    """
    times = {stem(p): getattr(m, "timestamp", None)
             for p, m in (getattr(context, "geo_metadata", {}) or {}).items()}

    def key(sid: str):
        ts = times.get(sid)
        return (0, ts.isoformat(), sid) if ts is not None else (1, "", sid)

    return key


def _stemmer(context):
    """Photo path -> id: the stem of the input photo (a straightened copy is named by its original)."""
    sf = getattr(context, "straightened_from", {}) or {}

    def stem(p: str) -> str:
        return Path(sf.get(p, p)).stem

    return stem


def _by_stem(context, name: str, stem) -> Dict:
    return {stem(p): v for p, v in (getattr(context, name, {}) or {}).items()}


# (short name, context field) of the per-photo facts the album shows
_FACTS = (("scores", "composite_scores"), ("iqa", "iqa_scores"), ("ava", "ava_scores"),
          ("occ", "occlusion_scores"), ("tilt", "tilt_angles"), ("captions", "image_captions"))


def _winners(context, name: str, stem) -> Dict[str, str]:
    """A photo -> winning pick map of the context (``near_dup_of``, ``moment_twin_of``), by photo id."""
    return {stem(p): stem(w) for p, w in _by_stem(context, name, lambda p: p).items()}


def _list(context, name: str) -> list:
    return getattr(context, name, []) or []


def _set_aside(context) -> Dict[str, dict]:
    """Photo id -> its triage entry (``image``, ``reason``)."""
    return {Path(e["image"]).stem: e for e in _list(context, "set_aside")}


def _pick_rows(selected: List[str], status: Dict, facts: Dict[str, Dict], chrono) -> List[Pick]:
    """The picks in chronological order (the album's reading order, Pick.order), each with the photos it beat."""
    picks = []
    for i, sid in enumerate(sorted(dict.fromkeys(selected), key=chrono)):
        near = sorted((d for d, (st, _, beaten) in status.items() if st == NEAR_DUP and beaten == [sid]),
                      key=chrono)
        picks.append(Pick(
            id=sid, order=i, scene_cluster=facts["labels"].get(sid, -1),
            score=ScoreBreakdown(composite=facts["scores"].get(sid), sharpness=facts["iqa"].get(sid),
                                 aesthetic=facts["ava"].get(sid), occlusion=facts["occ"].get(sid),
                                 tilt=facts["tilt"].get(sid)),
            beat=near, caption=facts["captions"].get(sid, ""),
        ))
    return picks


def _people(context) -> List[Person]:
    people_clusters = getattr(context, "people_clusters", {}) or {}
    return [Person(id=f"person_{pid}", face_count=len(members) if hasattr(members, "__len__") else 0)
            for pid, members in sorted(people_clusters.items(), key=lambda kv: str(kv[0]))]


def normalize(context, job_id: str, created_at: str) -> Album:
    """Assemble the Album from a finished PipelineContext. Thin translator over `classify()`."""
    stem = _stemmer(context)
    facts = {short: _by_stem(context, name, stem) for short, name in _FACTS}
    scores = facts["scores"]
    labels = {k: int(c) for k, c in _by_stem(context, "scene_cluster_labels", stem).items()}
    selected = [stem(p) for p in _list(context, "selected_images")]
    set_aside = _set_aside(context)

    # Canonical ordering + scene numbering: the pipeline's own orders are not stable across runs
    # (SIGHTING-126), and album.json has to be (spec-110 AC4).
    chrono = _chrono_sorter(context, stem)
    labels = _canonical_scene_ids(labels, chrono)

    near_dup_of, twin_of = _winners(context, "near_dup_of", stem), _winners(context, "moment_twin_of", stem)

    all_ids = set(scores) | set(labels) | set(set_aside) | set(selected)
    status = classify(all_ids, selected, labels, set_aside, scores, near_dup_of, moment_twin_of=twin_of)
    picks = _pick_rows(selected, status, {**facts, "labels": labels}, chrono)
    dropped = [Dropped(id=sid, reason=st, reason_detail=detail, beaten_by=beaten)
               for sid, (st, detail, beaten) in sorted(status.items())
               if st != PICK]
    people = _people(context)
    counts = Counts(uploaded=len(all_ids), kept=len(picks), people=len(people),
                    scenes=len({c for c in labels.values() if c >= 0}), set_aside=len(set_aside))
    return Album(job_id=job_id, created_at=created_at, counts=counts, picks=picks,
                 dropped=dropped, people=people, theme=getattr(context, "album_theme", {}) or {})
