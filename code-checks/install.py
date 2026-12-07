"""Install hook of the code-checks molecule: writes the pre-commit and commit-msg hooks.

spaex runs this from the consumer repository root on every ``spaex install``.
It writes ``pre-commit`` and ``commit-msg`` into Git's effective hooks
directory, which all worktrees of a clone share. Re-running refreshes the hooks
this installer wrote earlier; a hook from another tool is never replaced.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_PREAMBLE = """root=$(git rev-parse --show-toplevel) || exit 0
script="$root/.code-checks/check.py"
# A branch from before the molecule was adopted has no script: nothing to check.
[ -f "$script" ] || exit 0
if ! command -v python3 >/dev/null 2>&1; then
  echo "code-checks: python3 is not on PATH, checks skipped." >&2
  exit 0
fi
"""
_HOOKS = {
    "pre-commit": 'exec python3 "$script" --hook\n',
    # A branch whose script predates the agent-attribution rule has no --commit-msg.
    "commit-msg": "grep -q -- '--commit-msg' \"$script\" || exit 0\n"
    'exec python3 "$script" --commit-msg "$1"\n',
}


def _signature(name: str) -> str:
    return f"# code-checks {name} hook, written by the code-checks molecule."


def _hook_text(name: str) -> str:
    return f"#!/bin/sh\n{_signature(name)}\n{_PREAMBLE}{_HOOKS[name]}"


def _worktree_roots() -> list[Path]:
    result = subprocess.run(
        ["git", "worktree", "list", "--porcelain", "-z"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    roots = [
        Path(field.removeprefix(b"worktree ").decode()).resolve()
        for field in result.stdout.split(b"\0")
        if field.startswith(b"worktree ")
    ]
    # Git keeps listing a worktree whose directory was deleted until it is pruned.
    return [root for root in roots if root.is_dir()]


def _hooks_dir(root: Path) -> Path | None:
    result = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    path = result.stdout.strip()
    if result.returncode != 0 or not path:
        return None
    resolved = Path(path)
    return (resolved if resolved.is_absolute() else root / resolved).resolve()


def install() -> int:
    roots = _worktree_roots()
    if not roots:
        print("code-checks: not inside a git working tree.", file=sys.stderr)
        return 1
    hooks_dirs = {_hooks_dir(root) for root in roots}
    if None in hooks_dirs:
        print("code-checks: could not resolve a worktree's hooks directory.", file=sys.stderr)
        return 1
    for hooks_dir in sorted(hooks_dirs):
        assert hooks_dir is not None
        for name in _HOOKS:
            hook = hooks_dir / name
            if hook.is_symlink() or (
                hook.exists()
                and _signature(name) not in hook.read_text(encoding="utf-8", errors="replace")
            ):
                flag = "--hook" if name == "pre-commit" else '--commit-msg "$1"'
                print(
                    f"code-checks: '{hook}' already exists from another tool. Leave it and "
                    f"call `python3 .code-checks/check.py {flag}` from it instead.",
                    file=sys.stderr,
                )
                return 1
    for hooks_dir in sorted(hooks_dirs):
        assert hooks_dir is not None
        hooks_dir.mkdir(parents=True, exist_ok=True)
        for name in _HOOKS:
            hook = hooks_dir / name
            hook.write_text(_hook_text(name), encoding="utf-8")
            hook.chmod(hook.stat().st_mode | 0o111)
        print(f"code-checks: installed pre-commit and commit-msg hooks in {hooks_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(install())
