"""Turn a folder of photos into a job's analysis-tier inputs (spec-112 TA4.2).

768 px longest edge, JPEG q85, EXIF kept (capture time / GPS feed scene clustering). One function
for every runner, so a local job and a Modal job of the same folder see byte-identical inputs.

spec-120: ``open_photo`` opens a photo uploaded to R2 from its bytes (HEIC included, via pillow-heif), and
``downsample_image`` (W6a) resizes a photo already open, so one decode gives several sizes (the 768 px input and the
2048 px view copy); a file and its bytes give the same result. ``drop_gps`` removes the location (the GPS block, EXIF
tag 0x8825) and keeps every other tag, Orientation and capture time included, for the copies a user sees; if the
EXIF cannot be rewritten the copy is written without any EXIF (never with the location), its pixels turned upright
when the Orientation can still be read, and a warning is logged.
"""
from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image

from sim_bench.serving.job_store import INPUT_SUFFIXES

logger = logging.getLogger(__name__)

__all__ = ["downsample", "downsample_image", "draft_for", "open_photo", "select_images", "collect_images", "ANALYSIS_EDGE",
           "GPS_IFD", "DETAIL_EDGE", "DETAIL_SUFFIX", "detail_path", "detail_copy_of", "staged_copies"]

ANALYSIS_EDGE = 768
# spec-127 R1: a 1536 px "detail" copy beside each 768 px input, for face close-ups (eyes of faces too small at 768)
DETAIL_EDGE = 1536
DETAIL_SUFFIX = ".detail.jpg"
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


# spec-128 R12: uploaded bytes are opened only by the decoders of the types the site accepts (JPEG, HEIC/HEIF, PNG,
# WebP; the JPEG opener also opens MPO, a phone's JPEG with a second picture inside). Pillow's other decoders (PSD, FITS, TIFF, ...) carry most of
# its security advisories and are never reached by an upload; such a file is "not a readable photo".
PHOTO_FORMATS = ("JPEG", "PNG", "WEBP", "HEIF")


def open_photo(data: bytes) -> Image.Image:
    """A photo's bytes opened lazily (only the header is read until the pixels are needed); HEIC included; only the
    decoders of :data:`PHOTO_FORMATS` are tried."""
    _heif()
    Image.init()                     # every plugin registered once, so the whitelist can name WebP
    return Image.open(io.BytesIO(data), formats=PHOTO_FORMATS)


def downsample_image(img: Image.Image, max_edge: int = ANALYSIS_EDGE, drop_gps: bool = False,
                     full_size: Optional[Tuple[int, int]] = None) -> bytes:
    """:func:`downsample` of a photo already open; call it more than once for several sizes from one decode.
    ``drop_gps`` removes the GPS block (tag 0x8825) only: Orientation, capture time and the rest are kept.
    ``full_size``: the photo's stored size when ``img`` was decoded smaller (:func:`draft_for`); the copy's size is
    worked out from it, so it is the same as from a full decode."""
    exif = img.info.get("exif")
    if drop_gps and exif:
        exif = _without_gps(img)
        if exif is None:        # no EXIF in the copy: turn its pixels instead, so it still shows upright
            before = img.size
            img, exif = _turned(img), b""
            if full_size is not None and img.size != before:
                full_size = (full_size[1], full_size[0])
    return _downsample(img, max_edge, exif=exif, full_size=full_size)


def draft_for(img: Image.Image, max_edge: int) -> Tuple[int, int]:
    """Let a JPEG not yet decoded decode at 1/2, 1/4 or 1/8 of its size (the decoder's DCT scaling) when that is still
    at least the ``max_edge`` copy's size (SIGHTING-172): a 50 MP original then decodes ~4x faster for a 2048 px
    copy. Other formats and photos too small to scale are left as they are. Returns the stored size, for
    :func:`downsample_image`'s ``full_size``. The pixels differ slightly from a full decode, so this is never used
    for the 768 px analysis input (its bytes must stay those of :func:`downsample`, :data:`STAGING_VERSION`)."""
    full = (int(img.size[0]), int(img.size[1]))
    target = _copy_size(full, max_edge)
    if img.format == "JPEG" and target != full:
        img.draft(img.mode, target)
    return full


def _copy_size(size: Tuple[int, int], max_edge: int) -> Tuple[int, int]:
    """The size of a photo's ``max_edge`` copy: longest edge ``max_edge``, never enlarged."""
    w, h = size
    scale = max_edge / max(w, h)
    return (round(w * scale), round(h * scale)) if scale < 1 else (w, h)


def _without_gps(img: Image.Image) -> Optional[bytes]:
    """The photo's EXIF without the GPS block; None if it cannot be rewritten (the copy then gets no EXIF at all:
    never the location; its capture time is lost with it, the 768 px input keeps its own)."""
    try:
        tags = img.getexif()
        if GPS_IFD in tags:
            del tags[GPS_IFD]
        return tags.tobytes()
    except Exception as e:      # a damaged EXIF must not cost the photo, nor leak its location
        logger.warning("EXIF of %s not rewritten (%s: %s): copy written without EXIF",
                       getattr(img, "filename", "") or "a photo", type(e).__name__, e)
        return None


ORIENTATION = 0x0112
# EXIF Orientation -> the turn that makes the pixels upright (as ImageOps.exif_transpose, which also rewrites EXIF)
_TURN = {2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM,
         5: Image.Transpose.TRANSPOSE, 6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
         8: Image.Transpose.ROTATE_90}


def _turned(img: Image.Image) -> Image.Image:
    """``img`` turned as its Orientation says, if that can still be read; as stored otherwise. The EXIF is only
    read here, never rewritten (rewriting is what failed)."""
    try:
        turn = _TURN.get(img.getexif().get(ORIENTATION))
        return img.transpose(turn) if turn is not None else img
    except Exception as e:
        logger.warning("Orientation of %s unreadable (%s): copy left as stored",
                       getattr(img, "filename", "") or "a photo", type(e).__name__)
        return img


def detail_path(image_path: Path | str) -> Path:
    """Where the detail copy of a staged input lives: ``<sha16>/<stem>.detail.jpg`` beside ``<sha16>/<stem>.jpg``."""
    p = Path(image_path)
    return p.with_name(p.stem + DETAIL_SUFFIX)


def detail_copy_of(image_path: Path | str) -> Optional[Path]:
    """The detail copy of an analysed image if one was staged (None: an older input or a plain folder photo)."""
    p = detail_path(image_path)
    return p if Path(image_path).name != p.name and p.is_file() else None


def staged_copies(path: Path, need_input: bool = True, need_detail: bool = True
                  ) -> Tuple[Optional[bytes], Optional[bytes]]:
    """(768 px input, 1536 px detail copy) of a photo file from one decode; a copy not needed is None. The input is
    byte-identical to :func:`downsample`."""
    _heif()
    with Image.open(path) as img:
        staged = _downsample(img, ANALYSIS_EDGE) if need_input else None
        detail = _downsample(img, DETAIL_EDGE) if need_detail else None
    return staged, detail


def downsample(path: Path, max_edge: int = ANALYSIS_EDGE) -> bytes:
    _heif()          # a folder run's HEIC files: without this they were read only if another module registered it
    return _downsample(Image.open(path), max_edge)


def _downsample(img: Image.Image, max_edge: int, *, exif: Optional[bytes] = None,
                full_size: Optional[Tuple[int, int]] = None) -> bytes:
    """``exif``: None = the photo's own; ``b""`` = none. ``full_size``: see :func:`downsample_image`."""
    exif = img.info.get("exif") if exif is None else exif
    img = img.convert("RGB")
    target = _copy_size(full_size or img.size, max_edge)
    if target != img.size:
        img = img.resize(target, Image.LANCZOS)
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
