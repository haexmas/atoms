"""``install.py`` and the pre-commit hook it writes, exercised through real commits."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from conftest import CHECK_SCRIPT, GIT_ENV, INSTALL_SCRIPT, git, write_lines


def run_install(cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(INSTALL_SCRIPT)],
        cwd=cwd,
        env=GIT_ENV,
        capture_output=True,
        text=True,
        check=False,
    )


def deliver_check_script(checkout: Path) -> None:
    """Stand in for spaex materializing the molecule's exclusive atoms."""
    shutil.copytree(
        CHECK_SCRIPT.parent,
        checkout / ".code-checks",
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def test_install_writes_an_executable_pre_commit_hook(repo: Path) -> None:
    result = run_install(repo)

    hook = repo / ".git" / "hooks" / "pre-commit"
    assert result.returncode == 0, result.stderr
    assert os.access(hook, os.X_OK)


def test_install_writes_hooks_for_relative_hooks_path_in_each_worktree(
    repo: Path, worktree: Path
) -> None:
    git(repo, "config", "core.hooksPath", ".githooks")

    result = run_install(repo)

    assert result.returncode == 0, result.stderr
    assert (repo / ".githooks" / "pre-commit").exists()
    assert (worktree / ".githooks" / "pre-commit").exists()


def test_install_skips_a_worktree_whose_directory_was_deleted(
    repo: Path, worktree: Path
) -> None:
    shutil.rmtree(worktree)

    result = run_install(repo)

    assert result.returncode == 0, result.stderr
    assert os.access(repo / ".git" / "hooks" / "pre-commit", os.X_OK)


def test_install_twice_refreshes_its_own_hook(repo: Path) -> None:
    run_install(repo)
    hook = repo / ".git" / "hooks" / "pre-commit"
    first = hook.read_text(encoding="utf-8")

    result = run_install(repo)

    assert result.returncode == 0, result.stderr
    assert hook.read_text(encoding="utf-8") == first


def test_install_refuses_to_replace_another_tools_hook(repo: Path) -> None:
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho theirs\n", encoding="utf-8")

    result = run_install(repo)

    assert result.returncode == 1
    assert "pre-commit" in result.stderr
    assert hook.read_text(encoding="utf-8") == "#!/bin/sh\necho theirs\n"


def test_commit_in_the_primary_checkout_is_rejected(repo: Path) -> None:
    run_install(repo)
    deliver_check_script(repo)
    git(repo, "add", ".")

    commit = git(repo, "commit", "-m", "adopt", check=False)

    assert commit.returncode != 0
    assert "worktree" in commit.stdout + commit.stderr


def test_commit_of_an_oversized_file_in_a_worktree_is_rejected(
    repo: Path, worktree: Path
) -> None:
    run_install(repo)
    deliver_check_script(worktree)
    write_lines(worktree / "big.py", 501)
    git(worktree, "add", ".")

    commit = git(worktree, "commit", "-m", "too big", check=False)

    assert commit.returncode != 0
    assert "big.py: max-lines" in commit.stdout + commit.stderr


def test_clean_commit_in_a_worktree_is_accepted(repo: Path, worktree: Path) -> None:
    run_install(repo)
    deliver_check_script(worktree)
    write_lines(worktree / "small.py", 10)
    git(worktree, "add", ".")

    commit = git(worktree, "commit", "-m", "fine", check=False)

    assert commit.returncode == 0, commit.stdout + commit.stderr


def test_commit_on_a_branch_without_the_check_script_is_accepted(
    repo: Path, worktree: Path
) -> None:
    run_install(repo)
    write_lines(worktree / "big.py", 501)
    git(worktree, "add", ".")

    commit = git(worktree, "commit", "-m", "predates adoption", check=False)

    assert commit.returncode == 0, commit.stdout + commit.stderr
