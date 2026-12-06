"""Shared fixtures: a real git repository with a linked worktree per test."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

MOLECULE_DIR = Path(__file__).resolve().parent.parent
CHECK_SCRIPT = MOLECULE_DIR / ".code-checks" / "check.py"
INSTALL_SCRIPT = MOLECULE_DIR / "install.py"

# Keep the operator's own git configuration (hooks path, signing, identity)
# out of the test repositories.
GIT_ENV = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
}


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, check=check
    )


def run_check(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECK_SCRIPT), *args],
        cwd=cwd,
        env=GIT_ENV,
        capture_output=True,
        text=True,
        check=False,
        timeout=20,  # a check that hangs must fail the test, not stall the suite
    )


def write_lines(path: Path, count: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"line {n}\n" for n in range(count)), encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A primary checkout with one commit."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "README.md").write_text("fixture\n", encoding="utf-8")
    git(root, "add", "README.md")
    git(root, "commit", "-q", "-m", "init")
    return root


@pytest.fixture
def worktree(repo: Path, tmp_path: Path) -> Path:
    """A linked worktree of ``repo`` on its own branch."""
    path = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", str(path), "-b", "topic")
    return path
