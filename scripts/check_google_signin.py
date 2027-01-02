"""Check that "Continue with Google" on the real Clerk app shows the account picker and uses Albumify's own
Google client (spec-124). Needs no secret.

    .venv/Scripts/python -m scripts.check_google_signin
    .venv/Scripts/python -m scripts.check_google_signin --issuer https://<name>.clerk.accounts.dev --client-id <id>

Prints PASS / FAIL per check (ASCII) and exits 1 on any failure.
"""
from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import replace
from pathlib import Path
from typing import List, Optional

from sim_bench.public_api.signin_probe import CONFIG_PATH, GoogleSignInProbe, ProbeResult, SignInConfig


def report(result: ProbeResult) -> List[str]:
    lines = [f"PASS {p}" for p in result.passed] + [f"FAIL {p}" for p in result.problems]
    lines.append("OK: Google sign-in is set up" if result.ok else f"NOT OK: {len(result.problems)} problem(s)")
    return [line.encode("ascii", "replace").decode("ascii") for line in lines]


def main(argv: Optional[List[str]] = None, probe: Optional[GoogleSignInProbe] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", type=Path, default=CONFIG_PATH)
    ap.add_argument("--issuer", help="Clerk issuer (overrides the config file)")
    ap.add_argument("--client-id", help="Albumify's Google client id (overrides the config file)")
    ap.add_argument("--return-url", help="where Clerk returns after Google (default: the Account Portal)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")

    if probe is None:
        config = SignInConfig.load(args.config)
        config = replace(config, clerk_issuer=(args.issuer or config.clerk_issuer).rstrip("/"),
                         google_client_id=args.client_id or config.google_client_id)
        probe = GoogleSignInProbe(config, return_url=args.return_url)
    print(f"Clerk: {probe.config.clerk_issuer or '(none)'}")
    result = probe.calc()
    for line in report(result):
        print(line)
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
