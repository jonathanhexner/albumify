"""The words a user sees about their album, read from ``configs/wording/<language>.yaml`` (never written in code).

    Wording        one language's texts, checked when loaded; turns a photo's facts into its one reason
    load_wording   reads and checks a wording file: every key present, none unknown, ``{n}`` usable

A wording file has seven sections. ``picked`` and ``left_out`` give each photo its one reason, from the photo's own
facts (how many near-duplicates it beat, its place in its moment, its status); ``errors`` tell a failed album in
fixed words, because the stored error text can hold storage URLs and machine paths; ``people`` and ``rerun`` say
why a people edit or a re-run was refused (W6b); ``album`` why a delete or restore was (W6c), ``report`` why a report was (W7). Which fact picks
which text is decided here; the texts themselves live only in the file, so a new language is a new file with the
same keys.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from string import Formatter
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import yaml

from sim_bench.album.schema import NEAR_DUP, NOT_SELECTED, SET_ASIDE
from sim_bench.control.jobs import NO_READABLE_PHOTO, STAGE_UPLOAD

logger = logging.getLogger(__name__)

__all__ = ["Wording", "load_wording", "languages", "WORDING_DIR", "DEFAULT_LANGUAGE", "KEYS", "N", "NUMBERED"]

WORDING_DIR = Path(__file__).resolve().parents[2] / "configs" / "wording"
DEFAULT_LANGUAGE = "en"
N = "n"                     # the number in picked.near_dup: the pick plus the near-duplicates it beat

# every key a wording file must have, by section
KEYS: Mapping[str, Sequence[str]] = MappingProxyType({
    "picked": ("near_dup", "only", "first", "second", "other"),
    "left_out": ("near_dup", "not_selected", "set_aside", "before_choosing", "other"),
    "errors": ("upload", "no_photo", "other", "step_failed"),
    # W6b: people edits refused (422; album_failed and changed_meanwhile 409)
    "people": ("bad_name", "merge_none", "merge_self", "merge_too_many", "cannot_merge", "album_failed",
               "changed_meanwhile"),
    "rerun": ("not_finished", "originals_gone", "unknown_style", "same_style"),   # W6b: a re-run refused
    # W6c: a delete or restore refused; T6.7a: an album name refused, and the months of a name by dates
    "album": ("busy", "too_late", "account_deleted", "bad_name", "months"),
    "report": ("bad_reason", "too_many"),                  # W7: a report about a photo refused
})

# the one text that takes a number ({n}); every other text is shown exactly as written, so it may not use { }
NUMBERED = ("picked", "near_dup")

# facts -> keys (None = removed before the album was chosen, SIGHTING-128)
_LEFT_OUT_KEY = {NEAR_DUP: "near_dup", NOT_SELECTED: "not_selected", SET_ASIDE: "set_aside", None: "before_choosing"}
_ERROR_KEY = {STAGE_UPLOAD: "upload", NO_READABLE_PHOTO: "no_photo"}
_PLACE_KEY = {1: "first", 2: "second"}


@dataclass(frozen=True, slots=True)
class Wording:
    """One language's texts, by section and key (see ``KEYS``); build with :func:`load_wording`."""
    language: str
    picked: Mapping[str, str]
    left_out: Mapping[str, str]
    errors: Mapping[str, str]
    people: Mapping[str, str]       # why a people edit is refused (W6b)
    rerun: Mapping[str, str]        # why a re-run is refused (W6b)
    album: Mapping[str, str]        # why a delete or restore is refused (W6c)
    report: Mapping[str, str]       # why a report is refused (W7)

    def pick(self, n_beaten: int, moment_size: int, place_in_moment: int) -> str:
        """Why a pick is in: it beat ``n_beaten`` near-duplicates; its moment has ``moment_size`` in-album photos (0 =
        in no moment); it is the ``place_in_moment``-th pick of its moment in rank order (1-based)."""
        if n_beaten > 0:
            return self.picked["near_dup"].format(**{N: n_beaten + 1})
        if moment_size <= 1:
            return self.picked["only"]
        return self.picked[_PLACE_KEY.get(place_in_moment, "other")]

    def left(self, status: Optional[str]) -> str:
        """Why a photo is not in the picks: one fixed text per status."""
        return self.left_out[_LEFT_OUT_KEY.get(status, "other")]

    def error(self, failed_step: Optional[str]) -> str:
        """A failed album's reason in fixed words, from its ``jobs.failed_step`` code alone."""
        return self.errors[_ERROR_KEY.get(failed_step or "", "other")]

    @property
    def months(self) -> Tuple[str, ...]:
        """The 12 short month names an album named by its dates uses (``album.months``), January first."""
        return tuple(self.album["months"].split())

    @property
    def step_failed(self) -> str:
        """A failed step on the developer page (its stored error text is never shown)."""
        return self.errors["step_failed"]

    def fixed_reasons(self) -> Sequence[str]:
        """Every photo reason that has no number in it, for tests and the website's copy."""
        return [*(v for k, v in self.picked.items() if k != "near_dup"), *self.left_out.values()]


def languages() -> List[str]:
    """Every language that has a wording file in ``configs/wording/``, sorted."""
    return sorted(p.stem for p in WORDING_DIR.glob("*.yaml"))


def load_wording(language: str = DEFAULT_LANGUAGE, path: Optional[Path] = None) -> Wording:
    """``configs/wording/<language>.yaml`` (or ``path``), checked; ``ValueError`` naming the file and the key for a
    missing, unknown, repeated or empty key, a text that is not text, ``{n}`` used anywhere but ``picked.near_dup``,
    or a ``picked.near_dup`` that does not use a plain ``{n}`` (no format, no other field)."""
    path = _wording_path(language, path)
    raw = _read_sections(path)
    sections: Dict[str, Mapping[str, str]] = {section: _section(path, section, keys, raw.get(section) or {})
                                              for section, keys in KEYS.items()}
    if len(sections["album"]["months"].split()) != 12:
        raise ValueError(f"{path}: album.months must be 12 month names separated by spaces")
    logger.info("wording %r from %s", language, path)
    return Wording(language=language, **sections)


def _wording_path(language: str, path: Optional[Path]) -> Path:
    if path is None:
        path = WORDING_DIR / f"{language}.yaml"
        if not path.is_file():
            raise ValueError(f"no wording file for language {language!r}: {path}")
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"no wording file: {path}")
    return path


def _read_sections(path: Path) -> Dict[str, Any]:
    """The file's sections; ``ValueError`` for a file that is not sections, or an unknown section."""
    raw = yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: expected sections {sorted(KEYS)}, got {type(raw).__name__}")
    unknown = set(raw) - set(KEYS)
    if unknown:
        raise ValueError(f"{path}: unknown sections {sorted(unknown)}; known {sorted(KEYS)}")
    return raw


def _section(path: Path, section: str, keys: Sequence[str], texts: Any) -> Mapping[str, str]:
    """One section's texts, checked: every key present, not empty, no unknown key, braces only where allowed."""
    if not isinstance(texts, dict):
        raise ValueError(f"{path}: {section} must be key: text pairs")
    missing = [k for k in keys if not isinstance(texts.get(k), str) or not texts[k].strip()]
    extra = sorted(set(texts) - set(keys))
    if missing or extra:
        raise ValueError(f"{path}: {section} missing or empty {missing}, unknown {extra}")
    for key in keys:
        _check_fields(path, section, key, texts[key])
    return MappingProxyType({k: texts[k] for k in keys})


def _fields(path: Path, where: str, text: str) -> List[Tuple[str, str, Optional[str]]]:
    """(name, format, conversion) of every ``{...}`` in ``text``; ``ValueError`` if the braces do not parse."""
    try:
        return [(name, spec or "", conv) for _, name, spec, conv in Formatter().parse(text) if name is not None]
    except ValueError as e:
        raise ValueError(f"{path}: {where} {text!r}: {e}") from None


def _check_fields(path: Path, section: str, key: str, text: str) -> None:
    """Only ``picked.near_dup`` takes a number, as a plain ``{n}``; every other text has no ``{...}`` at all, so
    nothing a user sees can show a stray brace or a wrongly formatted number. ``{{`` / ``}}`` print one brace."""
    where = f"{section}.{key}"
    fields = _fields(path, where, text)
    if (section, key) != NUMBERED:
        if fields:
            raise ValueError(f"{path}: {where} {text!r} may not use {{...}}: it is shown exactly as written")
        return
    if not fields or any(f != (N, "", None) for f in fields):
        raise ValueError(f"{path}: {where} {text!r} must use a plain {{{N}}} and nothing else, "
                         f"got {[f[0] for f in fields]}")


class _UniqueKeyLoader(yaml.SafeLoader):
    """``yaml.SafeLoader`` that refuses a key written twice in one section (PyYAML would keep the last silently)."""

    def construct_mapping(self, node: Any, deep: bool = False) -> Dict[Any, Any]:
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise ValueError(f"key {key!r} written twice (line {key_node.start_mark.line + 1})")
            seen.add(key)
        return super().construct_mapping(node, deep=deep)
