"""Fixtures: a real git repository with a linked worktree, and the ledger script as a subprocess."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from ledger_cli import GIT_ENV, git

SOURCE = "def pay(order):\n    total = order.price * order.qty\n    charge(total)\n    return total\n"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A primary checkout on branch ``main`` with one source file."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "pay.py").write_text(SOURCE, encoding="utf-8")
    git(root, "add", "pay.py")
    git(root, "commit", "-q", "-m", "init")
    return root


@pytest.fixture
def worktree(repo: Path, tmp_path: Path) -> Path:
    path = tmp_path / "wt"
    subprocess.run(
        ["git", "worktree", "add", "-q", str(path), "-b", "topic"], cwd=repo, env=GIT_ENV, check=True
    )
    return path
