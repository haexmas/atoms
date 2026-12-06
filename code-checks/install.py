"""Install hook of the code-checks molecule: writes the pre-commit hook.

spaex runs this from the consumer repository root on every ``spaex install``.
It writes ``pre-commit`` into Git's effective hooks directory, which all
worktrees of a clone share. Re-running refreshes the hook this installer wrote
earlier; a ``pre-commit`` from another tool is never replaced.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_SIGNATURE = "# code-checks pre-commit hook, written by the code-checks molecule."
_HOOK = f"""#!/bin/sh
{_SIGNATURE}
root=$(git rev-parse --show-toplevel) || exit 0
script="$root/.code-checks/check.py"
# A branch from before the molecule was adopted has no script: nothing to check.
[ -f "$script" ] || exit 0
if ! command -v python3 >/dev/null 2>&1; then
  echo "code-checks: python3 is not on PATH, checks skipped." >&2
  exit 0
fi
exec python3 "$script" --hook
"""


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
        hook = hooks_dir / "pre-commit"
        if hook.is_symlink() or (
            hook.exists() and _SIGNATURE not in hook.read_text(encoding="utf-8", errors="replace")
        ):
            print(
                f"code-checks: '{hook}' already exists from another tool. Leave it and "
                "call `python3 .code-checks/check.py --hook` from it instead.",
                file=sys.stderr,
            )
            return 1
    for hooks_dir in sorted(hooks_dirs):
        assert hooks_dir is not None
        hooks_dir.mkdir(parents=True, exist_ok=True)
        hook = hooks_dir / "pre-commit"
        hook.write_text(_HOOK, encoding="utf-8")
        hook.chmod(hook.stat().st_mode | 0o111)
        print(f"code-checks: installed pre-commit hook in {hooks_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(install())
