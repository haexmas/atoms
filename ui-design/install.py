"""Install hook of a molecule that ships a Spec Kit extension in ``extension/``.

spaex runs this from the consumer repository root on every ``spaex install``.
It hands ``extension/`` to the Spec Kit CLI, which copies it to
``.specify/extensions/<id>/``, registers its commands for the project's agents
and enters its hooks. Nothing happens when the registry already lists this
version, so a repeated install leaves the tree untouched.

The file is identical in every molecule that ships an extension: an install
hook has to live inside its molecule, so it cannot be shared. It takes the
extension's id and version from ``extension.yml`` and its name in messages
from the molecule's directory.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

_MOLECULE_DIR = Path(__file__).resolve().parent
_EXTENSION_DIR = _MOLECULE_DIR / "extension"
_MOLECULE = _MOLECULE_DIR.name
_SPECIFY_DIR = Path(".specify")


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


def _installed_version(extension_id: str) -> str | None:
    registry = _load_json(_SPECIFY_DIR / "extensions" / ".registry")
    return registry.get("extensions", {}).get(extension_id, {}).get("version")


def _specify_cli() -> list[str] | None:
    """The project's own Spec Kit version through uv, else ``specify`` on PATH."""
    version = _load_json(_SPECIFY_DIR / "init-options.json").get("speckit_version")
    uv = shutil.which("uv")
    if uv and version:
        return [uv, "tool", "run", "--from", f"specify-cli=={version}", "specify"]
    specify = shutil.which("specify")
    return [specify] if specify else None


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
    if _installed_version(extension_id) == version:
        print(f"{_MOLECULE}: Spec Kit extension '{extension_id}' {version} is installed.")
        return 0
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
    return 0


if __name__ == "__main__":
    raise SystemExit(install())
