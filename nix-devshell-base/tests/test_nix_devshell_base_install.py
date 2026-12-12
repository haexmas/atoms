"""The nix-devshell-base installer keeps the delivered ``.envrc.local`` out of Git."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

INSTALL_SCRIPT = Path(__file__).resolve().parent.parent / "install.py"


def run_install(repo: Path) -> None:
    # Without nix on PATH the hook warns and exits 1; the .gitignore line is written either way.
    subprocess.run(
        [sys.executable, str(INSTALL_SCRIPT)],
        cwd=repo,
        env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull},
        capture_output=True,
        text=True,
        check=False,
    )


def init_git(repo: Path) -> None:
    subprocess.run(
        ["git", "init", "-q"],
        cwd=repo,
        env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull},
        check=True,
    )


def test_gitignore_is_created_with_the_local_envrc(tmp_path: Path) -> None:
    run_install(tmp_path)

    assert (tmp_path / ".gitignore").read_text(encoding="utf-8") == ".envrc.local\n"


@pytest.mark.parametrize("existing", ["target/\n.env", "target/\n.env\n"])
def test_existing_rules_are_kept_and_the_line_is_appended(tmp_path: Path, existing: str) -> None:
    (tmp_path / ".gitignore").write_text(existing, encoding="utf-8")

    run_install(tmp_path)

    assert (tmp_path / ".gitignore").read_text(encoding="utf-8") == (
        "target/\n.env\n.envrc.local\n"
    )


@pytest.mark.parametrize("line", [".envrc.local", "/.envrc.local", ".envrc.*", "*.local"])
def test_an_equivalent_rule_is_left_alone(tmp_path: Path, line: str) -> None:
    (tmp_path / ".gitignore").write_text(f"target/\n{line}\n", encoding="utf-8")

    run_install(tmp_path)
    run_install(tmp_path)

    assert (tmp_path / ".gitignore").read_text(encoding="utf-8") == f"target/\n{line}\n"


def test_a_later_negation_does_not_leave_the_local_envrc_unignored(tmp_path: Path) -> None:
    init_git(tmp_path)
    (tmp_path / ".gitignore").write_text("*.local\n!.envrc.local\n", encoding="utf-8")

    run_install(tmp_path)

    assert (tmp_path / ".gitignore").read_text(encoding="utf-8") == (
        "*.local\n!.envrc.local\n.envrc.local\n"
    )


def test_leading_whitespace_does_not_count_as_an_ignore_rule(tmp_path: Path) -> None:
    init_git(tmp_path)
    (tmp_path / ".gitignore").write_text(" .envrc.local\n", encoding="utf-8")

    run_install(tmp_path)

    assert (tmp_path / ".gitignore").read_text(encoding="utf-8") == (
        " .envrc.local\n.envrc.local\n"
    )
