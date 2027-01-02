"""Names users give, cleaned one way, and an album's name when the user gave none (spec-120 T6.7a, owner decision 25:
the trip name at upload is optional; empty = the album is named by its dates).

    clean_text(text)        spaces tidied; control and direction-override characters removed (they would show a
                            name blank or reversed); "" if nothing visible is left
    dates_name(first, last, fallback, months)
                            "12-19 Jul 2026", "28 Jul - 3 Aug 2026", "28 Dec 2026 - 3 Jan 2027", "12 Jul 2026":
                            from the first and last capture dates of the album's photos; ``fallback`` (the
                            upload's day) when no photo has a readable date (still queued, or no EXIF)
    download_name(photo_id, key)
                            the file name "Save photo" downloads as (spec-122 R8): the photo's id in plain ASCII
                            (anything else "_"), the copy's extension; "photo.jpg" when nothing is left

The month names come from the wording file (``album.months``), never from the machine's locale.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from pathlib import PurePosixPath
from typing import Optional, Sequence

__all__ = ["clean_text", "dates_name", "download_name", "BIDI_CONTROLS", "INVISIBLE"]

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
DOWNLOAD_STEM = 100                  # characters of a download's name before its extension

# characters a name may not keep: they turn the text's direction (a name shown reversed); controls (Cc) go too
BIDI_CONTROLS = frozenset("؜‎‏‪‫‬‭‮⁦⁧⁨⁩")
# a name of only these Unicode categories shows blank (zero-width spaces and joiners are Cf); they may stay in a
# name with visible letters (an emoji sequence uses the zero-width joiner)
INVISIBLE = frozenset({"Cc", "Cf", "Zs", "Zl", "Zp"})


def clean_text(text: str) -> str:
    """``text`` with spaces tidied and control and direction-override characters removed; "" when what is left
    shows nothing (only spaces, zero-width or format characters)."""
    text = "".join(ch for ch in " ".join(text.split())
                   if ch not in BIDI_CONTROLS and unicodedata.category(ch) != "Cc")
    text = " ".join(text.split())
    return text if any(unicodedata.category(ch) not in INVISIBLE for ch in text) else ""


def download_name(photo_id: str, key: str) -> str:
    """"IMG_0412.jpg" for photo ``IMG_0412`` whose copy is ``view/IMG_0412.jpg``: safe inside a quoted
    ``Content-Disposition`` filename on every browser (no quotes, no path, no non-ASCII)."""
    stem = _UNSAFE.sub("_", photo_id).strip("._")[:DOWNLOAD_STEM] or "photo"
    ext = _UNSAFE.sub("", PurePosixPath(key).suffix.lower()) or ".jpg"
    return f"{stem}{ext}"


def _day(taken_at: Optional[str]) -> Optional[date]:
    """The date of an ISO 8601 capture time (``2026-07-12T10:00:00``, EXIF local time); None if unreadable."""
    try:
        return date.fromisoformat((taken_at or "")[:10])
    except ValueError:
        return None


def dates_name(first: Optional[str], last: Optional[str], fallback: datetime, months: Sequence[str]) -> str:
    """The album's name from its first and last capture times (ISO strings); ``fallback``'s day when neither reads.
    ``months``: 12 short month names, January first."""
    a, b = _day(first), _day(last)
    a, b = a or b, b or a
    if a is None:
        a = b = fallback.date()
    if b < a:
        a, b = b, a

    def full(d: date) -> str:
        return f"{d.day} {months[d.month - 1]} {d.year}"

    if a == b:
        return full(a)
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day}-{b.day} {months[b.month - 1]} {b.year}"
    if a.year == b.year:
        return f"{a.day} {months[a.month - 1]} - {full(b)}"
    return f"{full(a)} - {full(b)}"
