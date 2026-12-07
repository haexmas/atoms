"""Installer tests for a linked worktree on a topic branch (FR-013)."""

from __future__ import annotations

from pathlib import Path

import install as installer  # noqa: E402
import pytest

from .test_install import _git, _make_tracked_repo, _prepend_path, _put_graphify_stub


@pytest.fixture(autouse=True)
def _yes_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(installer, "_prompt", lambda *_a, **_k: True)


def test_installs_from_linked_worktree_on_topic_branch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _make_tracked_repo(tmp_path)
    worktree = repo / ".worktrees" / "topic"
    _git(repo, "worktree", "add", "-q", str(worktree), "-b", "chore/topic")
    bin_dir = tmp_path / "bin"
    _put_graphify_stub(bin_dir)
    _prepend_path(monkeypatch, bin_dir)
    monkeypatch.chdir(worktree)

    assert installer.install() == 0

    assert (repo / ".git" / "hooks" / "post-commit").is_file()
    assert "graphify-out/" in (worktree / ".gitignore").read_text().splitlines()
    assert not (repo / ".gitignore").exists()
