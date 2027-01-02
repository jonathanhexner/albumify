"""spec-120 T7.4: ``scripts/secret_scan.py`` finds an env file's secret values in the tree and in this branch's
history, and never prints a value. A throwaway git repo in a temp folder; fake values only."""
from __future__ import annotations

import subprocess

import pytest

from scripts.secret_scan import main, secrets_of

FAKE = "sk_test_FAKEvalue1234567890"


def _git(repo, *args):
    subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args], cwd=repo, check=True,
                   capture_output=True)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    (r / "a.txt").write_text("nothing here\n", encoding="utf-8")
    _git(r, "add", "a.txt")
    _git(r, "commit", "-q", "-m", "base")
    env = tmp_path / "x.env"
    env.write_text(f"# comment\nCLERK_SECRET_KEY={FAKE}\nR2_BUCKET=albumify\nSHORT_TOKEN=abc\n"
                   f"DATABASE_URL='postgresql://u:pw123456789@host/db'\n", encoding="utf-8")
    return r, env


class ut_SecretScan:
    def test_only_secret_looking_long_values_are_searched(self, repo):
        _, env = repo
        assert set(secrets_of(env)) == {"CLERK_SECRET_KEY", "DATABASE_URL"}

    def test_a_clean_repo_passes(self, repo, capsys):
        r, env = repo
        assert main(["--env", str(env), "--repo", str(r), "--since", "main"]) == 0
        assert "PASS: 0 hits" in capsys.readouterr().out

    def test_a_value_in_the_tree_or_in_history_fails_and_is_never_printed(self, repo, capsys):
        r, env = repo
        _git(r, "checkout", "-q", "-b", "work")
        (r / "b.txt").write_text(f"key = {FAKE}\n", encoding="utf-8")
        _git(r, "add", "b.txt")
        _git(r, "commit", "-q", "-m", "oops")
        (r / "b.txt").write_text("removed\n", encoding="utf-8")       # gone from the tree, still in history
        _git(r, "commit", "-q", "-am", "fix")
        assert main(["--env", str(env), "--repo", str(r), "--since", "main"]) == 1
        out = capsys.readouterr().out
        assert "FOUND CLERK_SECRET_KEY" in out and FAKE not in out and "pw123456789" not in out
        assert main(["--env", str(env), "--repo", str(r)]) == 0          # the tree alone is clean now
