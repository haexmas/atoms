"""Install hook of the ui-design molecule: adds its Spec Kit extension.

spaex runs this from the consumer repository root on every ``spaex install``.
It hands ``extension/`` to the Spec Kit CLI, which copies it to
``.specify/extensions/design/``, registers its commands for the project's
agents and enters its ``before_plan`` hook. Nothing happens when the registry
already lists this version, so a repeated install leaves the tree untouched.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

_EXTENSION_DIR = Path(__file__).resolve().parent / "extension"
_EXTENSION_ID = "design"
_SPECIFY_DIR = Path(".specify")


def _load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _extension_version() -> str:
    manifest = (_EXTENSION_DIR / "extension.yml").read_text(encoding="utf-8")
    # The indented one: ``schema_version`` sits at column 0.
    return re.search(r'^\s+version:\s*"([^"]+)"', manifest, re.MULTILINE).group(1)


def _installed_version() -> str | None:
    registry = _load_json(_SPECIFY_DIR / "extensions" / ".registry")
    return registry.get("extensions", {}).get(_EXTENSION_ID, {}).get("version")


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
            "ui-design: no .specify directory here. Adopt the speckit molecule, "
            "then run `spaex install` again.",
            file=sys.stderr,
        )
        return 1
    version = _extension_version()
    if _installed_version() == version:
        print(f"ui-design: Spec Kit extension '{_EXTENSION_ID}' {version} is installed.")
        return 0
    cli = _specify_cli()
    if cli is None:
        print(
            "ui-design: neither `uv` nor `specify` is on PATH, so the Spec Kit "
            "extension could not be added.",
            file=sys.stderr,
        )
        return 1
    added = subprocess.run(
        [*cli, "extension", "add", "--dev", str(_EXTENSION_DIR), "--force"], check=False
    )
    if added.returncode != 0:
        print(
            f"ui-design: `specify extension add` failed (exit {added.returncode}).",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(install())
