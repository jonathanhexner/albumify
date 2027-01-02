"""spec-128 R11 (spec-123 F3): copies are stored under names that hold no file name, and older copies still load."""
from __future__ import annotations

import re

from sim_bench.storage.copy_names import NAME_HEX, CopyNames

FILES = {"IMG_2041 Mum": "inputs/0123456789abcdef/IMG_2041 Mum.jpg", "p2": "inputs/fedcba9876543210/p2.jpg"}


class ut_CopyNames:
    def test_a_name_holds_no_file_name_and_is_fixed_by_album_and_content(self):
        names = CopyNames("job-a", FILES)
        key = names.key("view", "IMG_2041 Mum")
        assert re.fullmatch(rf"view/[0-9a-f]{{{NAME_HEX}}}\.jpg", key)
        assert "IMG" not in key and "Mum" not in key
        assert key == CopyNames("job-a", FILES).key("view", "IMG_2041 Mum")              # same every time
        assert key != CopyNames("job-b", FILES).key("view", "IMG_2041 Mum")              # another album
        other = {**FILES, "IMG_2041 Mum": "inputs/1111111111111111/IMG_2041 Mum.jpg"}
        assert key != CopyNames("job-a", other).key("view", "IMG_2041 Mum")               # another photo
        assert names.key("display", "p2").startswith("display/")

    def test_found_prefers_the_new_name_and_still_reads_older_ones(self):
        names = CopyNames("job-a", FILES)
        listed = [f"job-a/{names.key('view', 'IMG_2041 Mum')}", "job-a/view/p2.jpg",
                  "job-a/view/IMG_2041 Mum.jpg"]                     # an older copy of the first, left over
        found = names.found("view", listed)
        assert found["IMG_2041 Mum"] == names.key("view", "IMG_2041 Mum")
        assert found["p2"] == "view/p2.jpg"                          # an album made before the change

    def test_found_ignores_other_folders_and_takes_job_relative_keys(self):
        names = CopyNames("job-a", FILES)
        assert names.found("view", ["display/p2.jpg", "faces/3.jpg"]) == {}
        assert names.found("display", [names.key("display", "p2")]) == {"p2": names.key("display", "p2")}
