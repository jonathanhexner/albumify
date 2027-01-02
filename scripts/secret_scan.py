"""Look for the real secret values of an env file in the repository (spec-120 T7.4; spec-117 T8.4 did it by hand).

    python scripts/secret_scan.py --env D:/sim-bench/.env [--since main] [--repo .]

Every value of the env file whose key looks secret (KEY, SECRET, TOKEN, PASSWORD, DATABASE_URL, ...) and is at least
12 characters long is searched for in: every tracked file of the working tree, and every patch of the commits
``<since>..HEAD`` (what this branch adds to history). Prints only key names and hit counts, never a value or a
matching line (the spec-117 scan once echoed a key into a log). Exit 1 if anything is found. ASCII output.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

SECRET_KEY = re.compile(r"KEY|SECRET|TOKEN|PASSWORD|PASSWD|DATABASE_URL|_URL$|CREDENTIAL", re.IGNORECASE)
MIN_LEN = 12


def secrets_of(env_file: Path) -> Dict[str, str]:
    """KEY -> value for the env file's secret-looking entries (quotes stripped, comments and blanks skipped)."""
    out = {}
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip().removeprefix("export ").strip(), value.strip().strip("'\"")
        if SECRET_KEY.search(key) and len(value) >= MIN_LEN:
            out[key] = value
    return out


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True).stdout


def _found_in(path: Path, needles: Dict[str, bytes]) -> List[str]:
    """The keys whose value is in the file (none for a path that is not a file, e.g. a deleted one)."""
    if not path.is_file():
        return []
    data = path.read_bytes()
    return [key for key, needle in needles.items() if needle in data]


def scan(repo: Path, secrets: Dict[str, str], since: Optional[str]) -> Dict[str, int]:
    """KEY -> number of places its value was found (files of the tree, plus patches since ``since``)."""
    hits = {k: 0 for k in secrets}
    needles = {k: v.encode("utf-8") for k, v in secrets.items()}
    files: List[str] = [f for f in _git(repo, "ls-files", "-z").decode("utf-8").split("\0") if f]
    for name in files:
        for key in _found_in(repo / name, needles):
            hits[key] += 1
    if since:
        history = _git(repo, "log", "-p", "--no-color", f"{since}..HEAD")
        for key, needle in needles.items():
            hits[key] += history.count(needle)
    return hits


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--env", type=Path, required=True, help="the env file holding the real values")
    ap.add_argument("--repo", type=Path, default=Path("."))
    ap.add_argument("--since", default=None, help="also scan the patches of <since>..HEAD (e.g. main)")
    args = ap.parse_args(argv)
    secrets = secrets_of(args.env)
    hits = scan(args.repo.resolve(), secrets, args.since)
    found = {k: n for k, n in hits.items() if n}
    print(f"secret scan: {len(secrets)} secret values, "
          f"{'tree + ' + args.since + '..HEAD' if args.since else 'tree'}")
    for key in sorted(found):
        print(f"  FOUND {key}: {found[key]} places")
    print("PASS: 0 hits" if not found else f"FAIL: {sum(found.values())} hits")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
