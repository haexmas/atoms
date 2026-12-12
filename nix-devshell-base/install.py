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
import subprocess
import sys
from pathlib import Path

_IGNORED_LINE = ".envrc.local"
# Lines of a `.gitignore` that already keep `.envrc.local` out of the index.
_EQUIVALENT_LINES = {".envrc.local", "/.envrc.local", ".envrc.*", "/.envrc.*", "*.local"}


def _ensure_gitignore_line(repo_root: Path) -> None:
    """Keep ``.envrc.local`` out of Git without rewriting existing ignore rules."""
    gitignore = repo_root / ".gitignore"
    text = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
    has_equivalent_rule = bool(_EQUIVALENT_LINES & {line.rstrip() for line in text.splitlines()})
    git_dir = repo_root / ".git"
    if has_equivalent_rule:
        if not (git_dir.is_dir() or git_dir.is_file()):
            return
        try:
            ignored = subprocess.run(
                ["git", "check-ignore", "--quiet", "--no-index", "--", _IGNORED_LINE],
                cwd=repo_root,
                check=False,
                capture_output=True,
            )
        except OSError:
            ignored = None
        if ignored is not None and ignored.returncode == 0:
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
