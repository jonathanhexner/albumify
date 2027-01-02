"""Owner labels (``picks_review.json``) and agent flags (``agent_flags.json``) for one run (spec-125 R4, R7).

Both files carry ``photos: {file name: {verdict, reasons}}``:

    verdict  keep   a pick that belongs in the album
             drop   a pick that does not (reasons say why)
             miss   a skipped photo that should have been picked

The reason list is the one on the review page (``REASONS``); the agent uses the same words so the two can be compared.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Set, Tuple

logger = logging.getLogger(__name__)

VERDICTS = ("keep", "drop", "miss")
REASONS = ("blurry", "eyes closed / not looking", "stranger in frame", "bad framing / cut off",
           "near-duplicate of another pick", "dull / no value", "bad exposure", "other")


@dataclass(frozen=True)
class Label:
    verdict: str
    reasons: Tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class PicksReview:
    run_id: str
    album: str
    labels: Dict[str, Label]
    source: str = ""

    @classmethod
    def load(cls, path: Path) -> "PicksReview":
        data = _read(path)
        review = cls(run_id=data.get("run", ""), album=data.get("album", ""),
                     labels=_parse_labels(data, path), source=str(path))
        logger.info("owner labels %s: %d photos (run %s)", path, len(review.labels), review.run_id[:8])
        return review

    def wanted(self) -> Set[str]:
        """Photos the owner wants in the album: kept picks and skipped photos marked 'should pick'."""
        return {k for k, lab in self.labels.items() if lab.verdict in ("keep", "miss")}


@dataclass(frozen=True)
class AgentFlags:
    run_id: str
    agent: str
    labels: Dict[str, Label]
    source: str = ""

    @classmethod
    def load(cls, path: Path) -> "AgentFlags":
        data = _read(path)
        if not data.get("agent"):
            raise ValueError(f"{path}: agent_flags.json needs an 'agent' name")
        flags = cls(run_id=data.get("run", ""), agent=data["agent"], labels=_parse_labels(data, path),
                    source=str(path))
        logger.info("agent flags %s (%s): %d photos", path, flags.agent, len(flags.labels))
        return flags


def _read(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{path}: not valid JSON ({e})") from e
    if not isinstance(data, dict) or not isinstance(data.get("photos"), dict):
        raise ValueError(f"{path}: expected an object with a 'photos' object")
    return data


def _parse_labels(data: dict, path: Path) -> Dict[str, Label]:
    labels: Dict[str, Label] = {}
    for key, entry in data["photos"].items():
        verdict = entry.get("verdict") if isinstance(entry, dict) else None
        if verdict not in VERDICTS:
            raise ValueError(f"{path}: photo {key!r} has verdict {verdict!r}; expected one of {VERDICTS}")
        reasons = tuple(entry.get("reasons") or ())
        unknown = [r for r in reasons if r not in REASONS]
        if unknown:
            logger.warning("%s: photo %s has reasons outside the page's list: %s", path, key, unknown)
        labels[key] = Label(verdict=verdict, reasons=reasons, note=str(entry.get("note") or ""))
    return labels
