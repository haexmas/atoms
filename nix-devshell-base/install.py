"""Installer for the nix-devshell-base molecule.

Keeps the delivered `.envrc`'s untracked `.envrc.local` out of version
control: it is where a developer puts a token, and a delivered `.envrc` is
no place to ship the `.gitignore` line (an exclusive atom would overwrite the
consumer's own rules on every install), so the line is appended here, once.

Then checks that `nix` is on PATH after `flake.nix`/`.envrc` are delivered, so
an operator adopting this molecule sees an actionable hint immediately
rather than discovering `nix develop`/`direnv allow` silently does
nothing. Never installs Nix itself — that needs interactive root access
spaex should not attempt unattended.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

_IGNORED_LINE = ".envrc.local"
# Lines of a `.gitignore` that already keep `.envrc.local` out of the index.
_EQUIVALENT_LINES = {".envrc.local", "/.envrc.local", ".envrc.*", "/.envrc.*", "*.local"}


def _ensure_gitignore_line(repo_root: Path) -> None:
    """Append ``.envrc.local`` to ``.gitignore`` unless an equivalent line exists."""
    gitignore = repo_root / ".gitignore"
    text = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
    if _EQUIVALENT_LINES & {line.strip() for line in text.splitlines()}:
        return
    separator = "" if not text or text.endswith("\n") else "\n"
    gitignore.write_text(f"{text}{separator}{_IGNORED_LINE}\n", encoding="utf-8")


def install() -> int:
    _ensure_gitignore_line(Path.cwd())
    if shutil.which("nix") is not None:
        return 0
    print(
        "nix-devshell-base: 'nix' is not on PATH. flake.nix and .envrc were "
        "delivered, but the devShell needs Nix with flakes enabled to do "
        "anything. Install it (e.g. https://install.determinate.systems/nix, "
        "or the official installer at https://nixos.org/download), then run "
        "'direnv allow' if you use direnv.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(install())
