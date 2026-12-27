"""The plan-reuse molecule: its Spec Kit extension and the installer that adds it.

The installer is the same file as ui-design's, where its behaviour is tested.
A molecule's install hook must live inside the molecule, so the file exists
twice; the first test keeps the two copies from drifting apart.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

MOLECULE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = MOLECULE_DIR.parent
INSTALL_SCRIPT = MOLECULE_DIR / "install.py"
EXTENSION_DIR = MOLECULE_DIR / "extension"


def test_installer_is_identical_to_the_one_ui_design_tests() -> None:
    assert INSTALL_SCRIPT.read_bytes() == (REPO_ROOT / "ui-design" / "install.py").read_bytes()


def test_extension_declares_a_mandatory_before_plan_hook() -> None:
    manifest = (EXTENSION_DIR / "extension.yml").read_text(encoding="utf-8")

    assert "  id: reuse\n" in manifest
    assert "    - name: speckit.reuse.plan\n" in manifest
    assert "  before_plan:\n    command: speckit.reuse.plan\n    optional: false\n" in manifest
    assert (EXTENSION_DIR / "commands" / "speckit.reuse.plan.md").is_file()


@pytest.mark.parametrize("event", ["after_tasks", "before_implement", "before_taskstoissues"])
def test_extension_checks_the_tasks_once_generated_and_before_each_use(event: str) -> None:
    manifest = (EXTENSION_DIR / "extension.yml").read_text(encoding="utf-8")

    assert f"  {event}:\n    command: speckit.reuse.tasks\n    optional: false\n" in manifest
    assert (EXTENSION_DIR / "commands" / "speckit.reuse.tasks.md").is_file()


def test_installer_adds_this_molecules_extension(tmp_path: Path) -> None:
    project = tmp_path / "project"
    (project / ".specify").mkdir(parents=True)
    (project / ".specify" / "init-options.json").write_text(
        json.dumps({"speckit_version": "1.0.11"}), encoding="utf-8"
    )
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uv").write_text(
        f'#!/bin/sh\necho "uv $*" >> "{tmp_path}/calls.log"\n', encoding="utf-8"
    )
    (bin_dir / "uv").chmod(0o755)

    result = subprocess.run(
        [sys.executable, str(INSTALL_SCRIPT)],
        cwd=project,
        env={"PATH": str(bin_dir)},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines() == [
        "uv tool run --from specify-cli==1.0.11 specify "
        f"extension add --dev {EXTENSION_DIR} --force"
    ]


def test_installer_skips_when_this_extension_version_is_registered(tmp_path: Path) -> None:
    project = tmp_path / "project"
    (project / ".specify" / "extensions").mkdir(parents=True)
    (project / ".specify" / "extensions" / ".registry").write_text(
        json.dumps({"extensions": {"reuse": {"version": "0.3.1"}, "design": {"version": "9"}}}),
        encoding="utf-8",
    )

    result = subprocess.run(
        [sys.executable, str(INSTALL_SCRIPT)],
        cwd=project,
        env={"PATH": ""},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "plan-reuse" in result.stdout
