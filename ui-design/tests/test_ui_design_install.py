"""``install.py`` of the ui-design molecule, run as spaex runs it.

The Spec Kit CLI is replaced by a recording stand-in on ``PATH``: what is under
test is when the installer calls it and with which arguments, not Spec Kit.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

MOLECULE_DIR = Path(__file__).resolve().parent.parent
INSTALL_SCRIPT = MOLECULE_DIR / "install.py"
EXTENSION_DIR = MOLECULE_DIR / "extension"
EXTENSION_VERSION = "0.1.0"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A repository in which Spec Kit 1.0.11 has been initialised."""
    root = tmp_path / "project"
    (root / ".specify" / "extensions").mkdir(parents=True)
    (root / ".specify" / "init-options.json").write_text(
        json.dumps({"speckit_version": "1.0.11"}), encoding="utf-8"
    )
    return root


def fake_tool(tmp_path: Path, name: str, exit_code: int = 0) -> Path:
    """Put a stand-in for ``name`` into a bin directory and return that directory."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    tool = bin_dir / name
    tool.write_text(
        f'#!/bin/sh\necho "{name} $*" >> "{tmp_path}/calls.log"\nexit {exit_code}\n',
        encoding="utf-8",
    )
    tool.chmod(0o755)
    return bin_dir


def calls(tmp_path: Path) -> list[str]:
    log = tmp_path / "calls.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def run_install(cwd: Path, bin_dir: Path | None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(INSTALL_SCRIPT)],
        cwd=cwd,
        env={"PATH": str(bin_dir) if bin_dir else ""},
        capture_output=True,
        text=True,
        check=False,
    )


def register(project: Path, version: str) -> None:
    (project / ".specify" / "extensions" / ".registry").write_text(
        json.dumps({"schema_version": "1.0", "extensions": {"design": {"version": version}}}),
        encoding="utf-8",
    )


def test_extension_version_under_test_matches_the_manifest() -> None:
    manifest = (EXTENSION_DIR / "extension.yml").read_text(encoding="utf-8")

    assert f'version: "{EXTENSION_VERSION}"' in manifest


def test_adds_the_extension_with_the_projects_pinned_cli(project: Path, tmp_path: Path) -> None:
    bin_dir = fake_tool(tmp_path, "uv")

    result = run_install(project, bin_dir)

    assert result.returncode == 0, result.stderr
    assert calls(tmp_path) == [
        "uv tool run --from specify-cli==1.0.11 specify "
        f"extension add --dev {EXTENSION_DIR} --force"
    ]


def test_uses_specify_from_path_when_uv_is_missing(project: Path, tmp_path: Path) -> None:
    bin_dir = fake_tool(tmp_path, "specify")

    result = run_install(project, bin_dir)

    assert result.returncode == 0, result.stderr
    assert calls(tmp_path) == [f"specify extension add --dev {EXTENSION_DIR} --force"]


def test_does_nothing_when_this_version_is_already_installed(
    project: Path, tmp_path: Path
) -> None:
    register(project, EXTENSION_VERSION)
    bin_dir = fake_tool(tmp_path, "uv")

    result = run_install(project, bin_dir)

    assert result.returncode == 0, result.stderr
    assert calls(tmp_path) == []


def test_replaces_an_older_installed_version(project: Path, tmp_path: Path) -> None:
    register(project, "0.0.9")
    bin_dir = fake_tool(tmp_path, "uv")

    result = run_install(project, bin_dir)

    assert result.returncode == 0, result.stderr
    assert len(calls(tmp_path)) == 1


def test_refuses_where_spec_kit_is_not_initialised(tmp_path: Path) -> None:
    bare = tmp_path / "bare"
    bare.mkdir()
    bin_dir = fake_tool(tmp_path, "uv")

    result = run_install(bare, bin_dir)

    assert result.returncode == 1
    assert ".specify" in result.stderr
    assert calls(tmp_path) == []


def test_refuses_without_any_spec_kit_cli(project: Path) -> None:
    result = run_install(project, None)

    assert result.returncode == 1
    assert "specify" in result.stderr


def test_reports_a_failing_cli_as_a_failure(project: Path, tmp_path: Path) -> None:
    bin_dir = fake_tool(tmp_path, "uv", exit_code=3)

    result = run_install(project, bin_dir)

    assert result.returncode == 1
