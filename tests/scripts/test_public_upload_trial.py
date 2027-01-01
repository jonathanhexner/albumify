"""scripts/public_upload_trial.py: the probe account it uploads as (no cloud touched here)."""
from __future__ import annotations

from scripts.public_upload_trial import PROBE_EMAIL, PROBE_SUB, _probe


class ut_Probe:
    def test_the_default_probe_keeps_its_account(self):
        assert _probe(PROBE_SUB) == (PROBE_SUB, PROBE_EMAIL)

    def test_another_probe_gets_an_undeliverable_address(self):
        """A second probe once the first has used its month's albums (spec-120 proof run, 2027-01-01)."""
        assert _probe("probe_closeout") == ("probe_closeout", "probe-closeout@albumify.invalid")
