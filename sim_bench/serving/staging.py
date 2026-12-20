"""Turn a folder of photos into a job's analysis-tier inputs (spec-112 TA4.2).

768 px longest edge, JPEG q85, EXIF kept (capture time / GPS feed scene clustering). One function
for every runner, so a local job and a Modal job of the same folder see byte-identical inputs.

spec-120: ``downsample_bytes`` does the same for a photo uploaded to R2 (HEIC included, via pillow-heif), and
``pixel_size`` reads its stored width and height; a file and its bytes give the same result. ``downsample_image``
(W6a) resizes a photo already open, so one decode gives several sizes (the 768 px input and the 2048 px view copy);
``drop_gps`` removes the location (the GPS block, EXIF tag 0x8825) and keeps every other tag, Orientation and capture
time included, for the copies a user sees.
"""
from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image

from sim_bench.serving.job_store import INPUT_SUFFIXES

logger = logging.getLogger(__name__)

__all__ = ["downsample", "downsample_bytes", "downsample_image", "open_photo", "pixel_size", "select_images",
           "collect_images", "ANALYSIS_EDGE", "GPS_IFD"]

ANALYSIS_EDGE = 768
GPS_IFD = 0x8825          # EXIF pointer to the GPS block: the only tag a user-facing copy drops


def _heif() -> None:
    """Let PIL open HEIC/HEIF (phones' default format), once, if pillow-heif is installed."""
    global _HEIF
    if _HEIF is None:
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener()
            _HEIF = True
        except ImportError:
            _HEIF = False


_HEIF = None


def downsample_bytes(data: bytes, max_edge: int = ANALYSIS_EDGE) -> bytes:
    """:func:`downsample` of a photo's bytes (an upload); raises if they are not an image PIL can read."""
    _heif()
    return _downsample(Image.open(io.BytesIO(data)), max_edge)


def open_photo(data: bytes) -> Image.Image:
    """A photo's bytes opened lazily (only the header is read until the pixels are needed); HEIC included."""
    _heif()
    return Image.open(io.BytesIO(data))


def downsample_image(img: Image.Image, max_edge: int = ANALYSIS_EDGE, drop_gps: bool = False) -> bytes:
    """:func:`downsample` of a photo already open; call it more than once for several sizes from one decode.
    ``drop_gps`` removes the GPS block (tag 0x8825) only: Orientation, capture time and the rest are kept."""
    exif = img.info.get("exif")
    if drop_gps and exif:
        tags = img.getexif()
        if GPS_IFD in tags:
            del tags[GPS_IFD]
            exif = tags.tobytes()
    return _downsample(img, max_edge, exif=exif)


def pixel_size(data: bytes) -> list:
    """[width, height] of the original as stored (no EXIF turn), from its header."""
    _heif()
    with Image.open(io.BytesIO(data)) as img:
        return [int(img.size[0]), int(img.size[1])]


def downsample(path: Path, max_edge: int = ANALYSIS_EDGE) -> bytes:
    return _downsample(Image.open(path), max_edge)


def _downsample(img: Image.Image, max_edge: int, *, exif: Optional[bytes] = None) -> bytes:
    exif = img.info.get("exif") if exif is None else exif
    img = img.convert("RGB")
    w, h = img.size
    scale = max_edge / max(w, h)
    if scale < 1:
        img = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    kwargs = {"format": "JPEG", "quality": 85}
    if exif:
        kwargs["exif"] = exif
    img.save(buf, **kwargs)
    return buf.getvalue()


def select_images(src: Path, start: int = 0, n: Optional[int] = None) -> List[Path]:
    """Sorted images of ``src`` (non-recursive), sliced ``[start:start+n]``."""
    files = sorted(p for p in Path(src).iterdir()
                   if p.is_file() and p.suffix.lower() in INPUT_SUFFIXES)
    return files[start:start + n] if n is not None else files[start:]


def collect_images(src: Path, start: int = 0, n: Optional[int] = None) -> List[Tuple[str, bytes]]:
    """:func:`select_images`, downsampled into memory.

    Output names keep the stem and become ``.jpg`` (the bytes are JPEG whatever the source was).
    """
    out = []
    for p in select_images(src, start, n):
        try:
            out.append((f"{p.stem}.jpg", downsample(p)))
        except Exception as e:   # one unreadable file must not sink the job; it is logged
            logger.warning("skipping unreadable image %s: %s", p, e)
    logger.info("collected %d images from %s (%.1f MB)", len(out), src,
                sum(len(b) for _, b in out) / 1e6)
    return out
