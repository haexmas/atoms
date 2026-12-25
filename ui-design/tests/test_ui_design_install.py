"""``install.py`` of the ui-design molecule, run as spaex runs it.

The Spec Kit CLI is replaced by a recording stand-in on ``PATH``: what is under
test is when the installer calls it and with which arguments, not Spec Kit.
"""

from __future__ import annotations

import json
import os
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


def fake_tool(tmp_path: Path, name: str, exit_code: int = 0, then: str = "") -> Path:
    """Put a stand-in for ``name`` into a bin directory and return that directory.

    It logs its first two arguments, or its arguments up to ``-c`` and those
    after the code that follows it, then runs the shell commands ``then``.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    tool = bin_dir / name
    tool.write_text(
        "#!/bin/sh\n"
        "args=\"\"\n"
        'while [ $# -gt 0 ]; do\n'
        '  if [ "$1" = -c ]; then args="$args -c CODE"; shift 2; continue; fi\n'
        '  args="$args $1"; shift\n'
        "done\n"
        f'echo "{name}$args" >> "{tmp_path}/calls.log"\n'
        f"{then}\n"
        f"exit {exit_code}\n",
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


def register(project: Path, version: str, agents: tuple[str, ...] = ()) -> None:
    (project / ".specify" / "extensions" / ".registry").write_text(
        registry_json(version, agents), encoding="utf-8"
    )


def registry_json(version: str, agents: tuple[str, ...]) -> str:
    entry = {
        "version": version,
        "registered_commands": {agent: ["speckit.design.plan"] for agent in agents},
    }
    return json.dumps({"schema_version": "1.0", "extensions": {"design": entry}})


def install_integrations(project: Path, *keys: str) -> None:
    """Record ``keys`` as installed, with the first active, as Spec Kit does."""
    (project / ".specify" / "integration.json").write_text(
        json.dumps({"installed_integrations": list(keys), "default_integration": keys[0]}),
        encoding="utf-8",
    )
    (project / ".specify" / "init-options.json").write_text(
        json.dumps({"ai": keys[0], "speckit_version": "1.0.11"}), encoding="utf-8"
    )


def registering(project: Path, *agents: str) -> str:
    """Shell commands a stand-in runs to register the extension for ``agents``."""
    registry = project / ".specify" / "extensions" / ".registry"
    return f"printf '%s' '{registry_json(EXTENSION_VERSION, agents)}' > '{registry}'"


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


def test_registers_for_the_installed_integrations_spec_kit_left_out(
    project: Path, tmp_path: Path
) -> None:
    install_integrations(project, "claude", "codex", "gemini")
    register(project, EXTENSION_VERSION, ("claude",))
    bin_dir = fake_tool(tmp_path, "uv", then=registering(project, "claude", "codex", "gemini"))

    result = run_install(project, bin_dir)

    assert result.returncode == 0, result.stderr
    assert calls(tmp_path) == [
        "uv tool run --from specify-cli==1.0.11 python -c CODE codex gemini"
    ]
    assert "codex, gemini" in result.stdout


def test_registers_a_freshly_added_extension_for_the_other_integrations(
    project: Path, tmp_path: Path
) -> None:
    install_integrations(project, "claude", "codex")
    # `extension add` registers for the active claude only, as Spec Kit does.
    then = (
        f'case "$args" in *python*) {registering(project, "claude", "codex")};; '
        f'*) {registering(project, "claude")};; esac'
    )
    bin_dir = fake_tool(tmp_path, "uv", then=then)

    result = run_install(project, bin_dir)

    assert result.returncode == 0, result.stderr
    assert calls(tmp_path) == [
        "uv tool run --from specify-cli==1.0.11 specify "
        f"extension add --dev {EXTENSION_DIR} --force",
        "uv tool run --from specify-cli==1.0.11 python -c CODE codex",
    ]


def test_uses_the_python_specify_runs_with_when_uv_is_missing(
    project: Path, tmp_path: Path
) -> None:
    install_integrations(project, "claude", "codex")
    register(project, EXTENSION_VERSION, ("claude",))
    bin_dir = fake_tool(tmp_path, "python", then=registering(project, "claude", "codex"))
    (bin_dir / "specify").write_text(f"#!{bin_dir / 'python'}\n", encoding="utf-8")
    (bin_dir / "specify").chmod(0o755)

    result = run_install(project, bin_dir)

    assert result.returncode == 0, result.stderr
    assert calls(tmp_path) == ["python -c CODE codex"]


def test_does_nothing_when_every_installed_integration_has_the_extension(
    project: Path, tmp_path: Path
) -> None:
    install_integrations(project, "claude", "codex")
    register(project, EXTENSION_VERSION, ("claude", "codex"))
    bin_dir = fake_tool(tmp_path, "uv")

    result = run_install(project, bin_dir)

    assert result.returncode == 0, result.stderr
    assert calls(tmp_path) == []


def test_reports_an_integration_spec_kit_did_not_register(
    project: Path, tmp_path: Path
) -> None:
    install_integrations(project, "claude", "codex")
    register(project, EXTENSION_VERSION, ("claude",))
    bin_dir = fake_tool(tmp_path, "uv")

    result = run_install(project, bin_dir)

    assert result.returncode == 1
    assert "codex" in result.stderr


def link_to_dev_cache(project: Path, link: str, cached: str) -> Path:
    """Leave a command the way ``extension add --dev`` does: a symlink into its cache."""
    source = project / ".specify" / "extensions" / "design" / ".specify-dev" / cached
    source.parent.mkdir(parents=True)
    source.write_text(f"content of {cached}\n", encoding="utf-8")
    path = project / link
    path.parent.mkdir(parents=True)
    path.symlink_to(os.path.relpath(source, path.parent))
    return path


@pytest.mark.parametrize(
    ("link", "cached"),
    [
        (".claude/skills/speckit-x/SKILL.md", "agent-commands/claude/speckit-x/SKILL.md"),
        (".github/agents/speckit.x.agent.md", "agent-commands/copilot/speckit.x.agent.md"),
        (".tabnine/agent/commands/speckit.x.toml", "agent-commands/tabnine/speckit.x.toml"),
        (".agents/skills/speckit-x/SKILL.md", "extension-skills/speckit-x/SKILL.md"),
    ],
)
def test_replaces_links_to_the_dev_cache_with_regular_files(
    project: Path, link: str, cached: str
) -> None:
    register(project, EXTENSION_VERSION)
    command = link_to_dev_cache(project, link, cached)

    result = run_install(project, None)

    assert result.returncode == 0, result.stderr
    assert not command.is_symlink()
    assert command.read_text(encoding="utf-8") == f"content of {cached}\n"
    assert not (project / ".specify" / "extensions" / "design" / ".specify-dev").exists()


def test_replaces_links_a_fresh_add_creates(project: Path, tmp_path: Path) -> None:
    cached = ".specify/extensions/design/.specify-dev/agent-commands/claude/speckit-x"
    bin_dir = fake_tool(
        tmp_path,
        "uv",
        then=f"PATH=/usr/bin:/bin; mkdir -p {cached} .claude/skills/speckit-x; "
        f"echo x > {cached}/SKILL.md; "
        f"ln -s ../../../{cached}/SKILL.md .claude/skills/speckit-x/SKILL.md",
    )

    result = run_install(project, bin_dir)

    command = project / ".claude" / "skills" / "speckit-x" / "SKILL.md"
    assert result.returncode == 0, result.stderr
    assert not command.is_symlink()
    assert command.read_text(encoding="utf-8") == "x\n"


def test_keeps_the_dev_cache_while_a_command_file_is_not_found(project: Path) -> None:
    register(project, EXTENSION_VERSION)
    command = link_to_dev_cache(
        project, "elsewhere/speckit-x/SKILL.md", "agent-commands/new/speckit-x/SKILL.md"
    )

    result = run_install(project, None)

    assert result.returncode == 0, result.stderr
    assert command.read_text(encoding="utf-8")


def test_leaves_other_symlinks_alone(project: Path) -> None:
    register(project, EXTENSION_VERSION)
    command = link_to_dev_cache(
        project, ".claude/skills/speckit-x/SKILL.md", "agent-commands/claude/speckit-x/SKILL.md"
    )
    own = project / "own.md"
    own.write_text("own\n", encoding="utf-8")
    command.unlink()
    command.symlink_to(own)

    result = run_install(project, None)

    assert result.returncode == 0, result.stderr
    assert command.is_symlink()
    assert own.read_text(encoding="utf-8") == "own\n"
