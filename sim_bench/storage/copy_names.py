"""Storage names for an album's picture copies (spec-128 R11, spec-123 F3 / owner choice C5).

A signed photo link carries the object's key, so a copy named after the user's file (``view/IMG_2041 Mum.jpg``) told
whoever holds the link the photo's file name. Copies are now named from the album id and the staged photo's file key
(which holds the photo's content hash), so a link names no file and a name cannot be guessed from a file name:

    names = CopyNames(job_id, files)        # files: photo id -> staged file key (JobStore.input_file_keys)
    names.key(VIEW_DIR, "IMG_2041")         # "view/3f9c...e1.jpg" (32 hex), job-relative like every copy key
    names.found(VIEW_DIR, listed)           # photo id -> key of the copies the store holds: the new name, else the
                                            # older ``<folder>/<photo id>.jpg`` (albums made before the change)

The album id stays the key's folder (``jobs/<album id>/``): a purge deletes one prefix per album, and the id is random
and opens nothing without its owner's sign-in. Face crops are named by number already (``faces/<n>.jpg``). Generic:
imports no domain code.
"""
from __future__ import annotations

import hashlib
from pathlib import PurePosixPath
from typing import Dict, Iterable, Mapping

__all__ = ["CopyNames", "NAME_HEX"]

NAME_HEX = 32                                   # 128 bits of SHA-256


class CopyNames:
    def __init__(self, job_id: str, files: Mapping[str, str]):
        """``files``: photo id -> the staged file key the photo was analysed from (``inputs/<hash>/<id>.jpg``)."""
        self.job_id, self.files = job_id, dict(files)

    def key(self, folder: str, photo_id: str) -> str:
        """The job-relative key of the photo's copy in ``folder``; ``KeyError`` for a photo with no staged file."""
        digest = hashlib.sha256(f"{self.job_id}|{self.files[photo_id]}".encode("utf-8")).hexdigest()
        return f"{folder}/{digest[:NAME_HEX]}.jpg"

    def found(self, folder: str, listed: Iterable[str]) -> Dict[str, str]:
        """Photo id -> job-relative key of its copy in ``folder`` among ``listed`` (the store's keys, with or
        without the ``<job_id>/`` prefix): the new name first, else the older one named by the photo id."""
        prefix = f"{self.job_id}/"
        present = {k[len(prefix):] if k.startswith(prefix) else k for k in listed}
        new = {photo_id: self.key(folder, photo_id) for photo_id in self.files}
        taken = set(new.values())
        # older copies by the photo id in their name (what the loader did before), then the new names over them
        out = {PurePosixPath(k).stem: k for k in present
               if str(PurePosixPath(k).parent) == folder and k not in taken}
        out.update({photo_id: k for photo_id, k in new.items() if k in present})
        return out
