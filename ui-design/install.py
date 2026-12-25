"""Install hook of a molecule that ships a Spec Kit extension in ``extension/``.

spaex runs this from the consumer repository root on every ``spaex install``.
It hands ``extension/`` to the Spec Kit CLI, which copies it to
``.specify/extensions/<id>/``, registers its commands for the active
integration and enters its hooks. It is not added again when the registry
already lists this version, so a repeated install leaves it untouched.

Spec Kit registers a new extension for the active integration only (the
``ai`` in ``init-options.json``); the other installed integrations get it
when ``specify integration use`` selects them. An agent of such an
integration still runs the extension's hooks and finds no command. So the
hook then registers the enabled extensions for every installed integration
the registry does not list this extension for, through the same Spec Kit
call ``integration use`` makes, without changing the active integration.

Spec Kit adds a local extension in dev mode only (``--dev``), which writes the
active integration's commands as symlinks into a cache. Committed, such a link
is a one-line text file wherever Git creates no symlinks, so the hook puts the
commands in their place. It does so on every run, which also repairs a
repository an earlier version of this hook left with links.

The file is identical in every molecule that ships an extension: an install
hook has to live inside its molecule, so it cannot be shared. It takes the
extension's id and version from ``extension.yml`` and its name in messages
from the molecule's directory.
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

_MOLECULE_DIR = Path(__file__).resolve().parent
_EXTENSION_DIR = _MOLECULE_DIR / "extension"
_MOLECULE = _MOLECULE_DIR.name
_SPECIFY_DIR = Path(".specify")

# Run in Spec Kit's own Python with the integration keys as arguments.
_REGISTER_FOR_INTEGRATIONS = """\
import sys
from pathlib import Path
from specify_cli.extensions import ExtensionManager
manager = ExtensionManager(Path.cwd())
for key in sys.argv[1:]:
    manager.register_enabled_extensions_for_agent(key)
"""


def _load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _extension_field(name: str) -> str:
    manifest = (_EXTENSION_DIR / "extension.yml").read_text(encoding="utf-8")
    # The indented one: ``schema_version`` sits at column 0.
    return re.search(rf'^\s+{name}:\s*"?([^"\s]+)"?', manifest, re.MULTILINE).group(1)


def _registry_entry(extension_id: str) -> dict:
    registry = _load_json(_SPECIFY_DIR / "extensions" / ".registry")
    entry = registry.get("extensions", {}).get(extension_id, {})
    return entry if isinstance(entry, dict) else {}


def _unregistered_integrations(extension_id: str) -> list[str]:
    """Installed integrations, the active one aside, without this extension's commands."""
    installed = _load_json(_SPECIFY_DIR / "integration.json").get("installed_integrations")
    if not isinstance(installed, list):
        return []
    active = _load_json(_SPECIFY_DIR / "init-options.json").get("ai")
    registered = _registry_entry(extension_id).get("registered_commands")
    if not isinstance(registered, dict):
        registered = {}
    return [
        key
        for key in installed
        if isinstance(key, str) and key != active and key not in registered
    ]


def _specify_tool(command: str) -> list[str] | None:
    """``command`` from the project's own Spec Kit version through uv, else None."""
    version = _load_json(_SPECIFY_DIR / "init-options.json").get("speckit_version")
    uv = shutil.which("uv")
    if uv and version:
        return [uv, "tool", "run", "--from", f"specify-cli=={version}", command]
    return None


def _specify_cli() -> list[str] | None:
    """The project's own Spec Kit version through uv, else ``specify`` on PATH."""
    specify = shutil.which("specify")
    return _specify_tool("specify") or ([specify] if specify else None)


def _specify_python() -> list[str] | None:
    """A Python that imports Spec Kit: through uv, else the one ``specify`` on PATH names."""
    tool = _specify_tool("python")
    if tool:
        return tool
    specify = shutil.which("specify")
    if specify is None:
        return None
    try:
        with Path(specify).resolve().open("rb") as script:
            first_line = script.readline().decode("utf-8", errors="replace").strip()
    except OSError:
        return None
    return shlex.split(first_line[2:]) if first_line.startswith("#!") else None


def _register_for_other_integrations(extension_id: str) -> int:
    missing = _unregistered_integrations(extension_id)
    if not missing:
        return 0
    python = _specify_python()
    if python is None:
        print(
            f"{_MOLECULE}: no Python with Spec Kit found, so extension '{extension_id}' "
            f"was not registered for {', '.join(missing)}.",
            file=sys.stderr,
        )
        return 1
    subprocess.run([*python, "-c", _REGISTER_FOR_INTEGRATIONS, *missing], check=False)
    still_missing = _unregistered_integrations(extension_id)
    if still_missing:
        print(
            f"{_MOLECULE}: Spec Kit did not register extension '{extension_id}' "
            f"for {', '.join(still_missing)}.",
            file=sys.stderr,
        )
        return 1
    print(f"{_MOLECULE}: registered extension '{extension_id}' for {', '.join(missing)}.")
    return 0


def _replace_dev_links(extension_id: str) -> None:
    """Turn the command symlinks of a dev-mode add into regular files and drop their cache."""
    cache = _SPECIFY_DIR / "extensions" / extension_id / ".specify-dev"
    all_found = True
    for root in (*cache.glob("agent-commands/*"), cache / "extension-skills"):
        for source in [path for path in root.rglob("*") if path.is_file()]:
            name = source.relative_to(root)
            # Where Spec Kit's integrations keep commands: `.claude/skills`,
            # `.tabnine/agent/commands`, and for Hermes alone the home directory.
            commands = [
                path
                for path in (
                    *Path().glob(f".*/*/{name.as_posix()}"),
                    *Path().glob(f".*/*/*/{name.as_posix()}"),
                    Path.home() / ".hermes" / "skills" / name,
                )
                if path.exists()
            ]
            for command in commands:
                if command.is_symlink() and command.resolve() == source.resolve():
                    command.unlink()
                    shutil.copyfile(source, command)
            all_found = all_found and bool(commands)
    # A command that was not found may still be a link into the cache.
    if all_found:
        shutil.rmtree(cache, ignore_errors=True)


def install() -> int:
    if not _SPECIFY_DIR.is_dir():
        print(
            f"{_MOLECULE}: no .specify directory here. Adopt the speckit molecule, "
            "then run `spaex install` again.",
            file=sys.stderr,
        )
        return 1
    extension_id = _extension_field("id")
    version = _extension_field("version")
    if _registry_entry(extension_id).get("version") == version:
        print(f"{_MOLECULE}: Spec Kit extension '{extension_id}' {version} is installed.")
        _replace_dev_links(extension_id)
        return _register_for_other_integrations(extension_id)
    cli = _specify_cli()
    if cli is None:
        print(
            f"{_MOLECULE}: neither `uv` nor `specify` is on PATH, so the Spec Kit "
            "extension could not be added.",
            file=sys.stderr,
        )
        return 1
    added = subprocess.run(
        [*cli, "extension", "add", "--dev", str(_EXTENSION_DIR), "--force"], check=False
    )
    if added.returncode != 0:
        print(
            f"{_MOLECULE}: `specify extension add` failed (exit {added.returncode}).",
            file=sys.stderr,
        )
        return 1
    _replace_dev_links(extension_id)
    return _register_for_other_integrations(extension_id)


if __name__ == "__main__":
    raise SystemExit(install())
