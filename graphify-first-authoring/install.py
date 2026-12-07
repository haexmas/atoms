"""Installer for the graphify-first-authoring molecule.

Contract: see specs/atoms/graphify-first-authoring/contracts/install.cli.md.

Refuses cleanly (no partial changes) if any precondition fails. Re-running is
idempotent: hooks this installer wrote earlier are refreshed in place, and only a
hook that came from another tool is refused. On success:
- writes Git's effective hooks directory's ``post-commit``, ``post-merge`` and
  ``post-checkout`` files with a shebang resolved to a Python 3 interpreter
  outside any virtual environment;
- copies the sibling helper modules into Git's effective hooks directory so the entrypoints'
  imports resolve regardless of where the atom lives on disk;
- appends ``graphify-out/`` to ``.gitignore`` if not already present;
- prompts before running ``graphify install`` when the local registration marker
  is absent, and records successful registration in local git config.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path, PureWindowsPath

_ATOM_DIR = Path(__file__).resolve().parent
_HOOKS_SRC = _ATOM_DIR / "hooks"

if str(_HOOKS_SRC) not in sys.path:
    sys.path.insert(0, str(_HOOKS_SRC))

import _tracked_branches  # noqa: E402

_HOOK_NAMES = ("post-commit", "post-merge", "post-checkout")
_HELPER_MODULES = ("_tracked_branches.py", "_refresh.py", "_snapshot.py")
_GITIGNORE_LINE = "graphify-out/"
# Root-level spellings that already ignore the graph directory.
_GITIGNORE_EQUIVALENTS = frozenset(
    {"graphify-out", "graphify-out/", "/graphify-out", "/graphify-out/"}
)
_REGISTRATION_CONFIG_KEY = "graphify-first-authoring.registration"
_REGISTRATION_CONFIG_VALUE = "installed"
_INTERPRETER_CHECK_TIMEOUT_SECONDS = 5
# Tail of the entrypoint docstring's opening line. ``_write_hook`` prepends only a
# shebang, so this line is the second line of every hook this installer wrote.
_MANAGED_HOOK_SIGNATURE = "hook entrypoint (shebang written by install.py at install time)."


class InstallError(Exception):
    """Precondition failure. Message is printed to stderr; exit code non-zero."""


def _is_virtualenv_dir(directory: Path) -> bool:
    """Return whether ``directory`` is the ``bin``/``Scripts`` dir of a venv."""
    return (directory.parent / "pyvenv.cfg").is_file()


def _is_python3(interpreter: str) -> bool:
    """Return whether ``interpreter`` runs Python 3, without invoking a shell."""
    try:
        result = subprocess.run(
            [interpreter, "-c", "import sys; print(sys.version_info[0])"],
            capture_output=True,
            text=True,
            timeout=_INTERPRETER_CHECK_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and result.stdout.strip() == "3"


def _resolve_interpreter() -> str:
    """Return an absolute path to a working Python interpreter, or raise.

    Per research.md D1 / FR-015: ``python3`` first (modern Linux, macOS,
    WSL2), then ``python`` (native Windows). No polyglot shell wrapper.

    Directories of virtual environments are skipped, and each candidate is
    verified to run Python 3. The installer is usually
    launched from a tool's own venv (for example a ``uv tool`` environment or a
    development checkout's ``.venv``), and a shebang pinned to such an
    interpreter breaks every hook as soon as that environment is rebuilt or
    removed. The hooks only need the standard library.
    """
    search_path = os.pathsep.join(
        entry
        for entry in os.environ.get("PATH", os.defpath).split(os.pathsep)
        if entry and not _is_virtualenv_dir(Path(entry))
    )
    for candidate in ("python3", "python"):
        path = shutil.which(candidate, path=search_path)
        if path and _is_python3(path):
            return path
    raise InstallError(
        "No Python 3 interpreter outside a virtual environment on PATH — "
        "install a system Python 3 interpreter and re-run the installer."
    )


def _repo_root() -> Path:
    """Return the current Git worktree root or refuse outside a repository."""
    root = _tracked_branches._repo_root(Path.cwd())
    if root is None:
        raise InstallError("Not inside a git working tree — run this from a clone.")
    return root


def _is_linked_worktree(repo_root: Path) -> bool:
    """Return whether ``repo_root`` is a linked worktree rather than the main checkout."""
    result = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--absolute-git-dir", "--git-common-dir"],
        capture_output=True,
        text=True,
        check=False,
    )
    lines = result.stdout.splitlines()
    if result.returncode != 0 or len(lines) != 2:
        return False
    common_dir = Path(lines[1])
    if not common_dir.is_absolute():
        common_dir = repo_root / common_dir
    return Path(lines[0]).resolve() != common_dir.resolve()


def _check_current_branch_tracked(repo_root: Path) -> None:
    """Refuse installation in the main checkout outside a tracked branch.

    A linked worktree is exempt: general-coding puts every change there, on a
    topic branch, and the hooks land in the hooks directory all worktrees of
    the clone share.
    """
    if _is_linked_worktree(repo_root):
        return
    branch = _tracked_branches.current_branch(repo_root)
    tracked = _tracked_branches.tracked_branches(repo_root)
    if branch is None:
        raise InstallError(
            "HEAD is detached — check out a tracked branch before installing."
        )
    if branch not in tracked:
        expected = ", ".join(sorted(tracked)) if tracked else "<none detected>"
        raise InstallError(
            f"Current branch '{branch}' is not tracked (expected one of: {expected}). "
            "Check out a tracked branch or extend .spaex/manifest.json's tracked_branches[]."
        )


def _prompt(question: str, default_yes: bool = True) -> bool:
    """Yes/no prompt. ``default_yes=True`` accepts empty input as yes."""
    suffix = "[Y/n]" if default_yes else "[y/N]"
    try:
        answer = input(f"{question} {suffix} ").strip().lower()
    except EOFError:
        return default_yes
    if not answer:
        return default_yes
    return answer.startswith("y")


def _ensure_graphify_on_path() -> None:
    """FR-011: if ``graphify`` is absent, offer to ``uv tool install graphifyy``."""
    if shutil.which("graphify"):
        return
    uv = shutil.which("uv")
    if uv is None:
        raise InstallError(
            "graphify CLI is required and 'uv' is not on PATH to install it — "
            "install 'uv' (or 'graphifyy' manually) and re-run."
        )
    proceed = _prompt(
        "graphify CLI not found. Install now via 'uv tool install graphifyy'?",
        default_yes=True,
    )
    if not proceed:
        raise InstallError(
            "graphify CLI is required — install it with 'uv tool install graphifyy' "
            "and re-run."
        )
    try:
        subprocess.run([uv, "tool", "install", "graphifyy"], check=True)
    except subprocess.CalledProcessError as exc:
        raise InstallError(
            f"'uv tool install graphifyy' failed (exit {exc.returncode}) — install "
            "the graphify CLI manually and re-run."
        ) from exc
    if not shutil.which("graphify"):
        raise InstallError(
            "'uv tool install graphifyy' completed but 'graphify' is still not on "
            "PATH — check your PATH and re-run."
        )


def _is_managed_hook(path: Path, name: str) -> bool:
    """Return whether ``path`` is a hook an earlier run of this installer wrote.

    The signature line survives atom upgrades and interpreter changes, so a
    re-run recognizes its own hooks instead of mistaking them for another
    tool's. A symlink is never ours: writing through it would modify whatever
    it points at.
    """
    if path.is_symlink() or not path.is_file():
        return False
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    return len(lines) > 1 and lines[1].strip() == f'"""{name} {_MANAGED_HOOK_SIGNATURE}'


def _check_hook_collisions(hooks_dir: Path) -> None:
    """Refuse to overwrite either Git hook managed by another tool.

    Hooks this installer wrote earlier are refreshed in place, not refused, so
    re-running the installer stays idempotent (FR-014).
    """
    for name in _HOOK_NAMES:
        target = hooks_dir / name
        if target.exists() and not _is_managed_hook(target, name):
            raise InstallError(
                f"Hook '{target}' already exists from another tool. Integrate "
                "manually rather than overwriting."
            )


def _check_hooks_directory(hooks_dir: Path) -> None:
    """Refuse before provisioning when Git's hooks path cannot be used."""
    if hooks_dir.exists():
        if not hooks_dir.is_dir():
            raise InstallError(
                f"Git's effective hooks path '{hooks_dir}' is not a directory."
            )
        if not os.access(hooks_dir, os.W_OK | os.X_OK):
            raise InstallError(
                f"Git's effective hooks directory '{hooks_dir}' is not writable."
            )
        return

    parent = hooks_dir.parent
    while not parent.exists() and parent != parent.parent:
        parent = parent.parent
    if not parent.is_dir() or not os.access(parent, os.W_OK | os.X_OK):
        raise InstallError(
            f"Git's effective hooks directory '{hooks_dir}' cannot be created."
        )


def _resolve_hooks_directory(repo_root: Path, raw_path: str) -> Path:
    """Resolve Git's effective hooks path without accepting foreign path syntax."""
    if os.name != "nt" and PureWindowsPath(raw_path).drive:
        raise InstallError(
            "Git returned a Windows-format hooks path on a POSIX runtime; "
            "configure core.hooksPath with a POSIX path before installing."
        )

    hooks_dir = Path(raw_path)
    if not hooks_dir.is_absolute():
        hooks_dir = repo_root / hooks_dir
    try:
        return hooks_dir.resolve()
    except OSError as exc:
        raise InstallError(
            f"Could not resolve Git's effective hooks directory '{raw_path}': {exc}"
        ) from exc


def _write_hook(hooks_dir: Path, name: str, interpreter: str) -> None:
    """Write one executable entrypoint with the selected interpreter shebang."""
    source = _HOOKS_SRC / name
    body = source.read_text(encoding="utf-8")
    target = hooks_dir / name
    target.write_text(f"#!{interpreter}\n{body}", encoding="utf-8")
    target.chmod(target.stat().st_mode | 0o111)


def _copy_helpers(hooks_dir: Path) -> None:
    """Copy helper modules next to the installed hook entrypoints."""
    for name in _HELPER_MODULES:
        shutil.copy2(_HOOKS_SRC / name, hooks_dir / name)


def _ensure_gitignore_line(repo_root: Path) -> None:
    """FR-017: add ``graphify-out/`` to ``.gitignore`` unless an equivalent line exists."""
    gitignore = repo_root / ".gitignore"
    if gitignore.exists():
        lines = gitignore.read_text(encoding="utf-8").splitlines()
        if _GITIGNORE_EQUIVALENTS & {line.strip() for line in lines}:
            return
        with gitignore.open("a", encoding="utf-8") as fh:
            if lines and lines[-1] != "":
                fh.write("\n")
            fh.write(f"{_GITIGNORE_LINE}\n")
    else:
        gitignore.write_text(f"{_GITIGNORE_LINE}\n", encoding="utf-8")


def _maybe_run_graphify_install(repo_root: Path) -> None:
    """FR-012: run ``graphify install`` when local registration is unmarked.

    ``graphify install`` registers graphify with the operator's agent harness.
    A successful run records an explicit, unversioned marker in this clone's
    local git config. The graph cache itself is not a registration signal:
    bootstrap, refresh, and worktree snapshots can all create it independently.
    """
    try:
        registration = subprocess.run(
            [
                "git",
                "-C",
                str(repo_root),
                "config",
                "--local",
                "--get",
                _REGISTRATION_CONFIG_KEY,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        registration = None

    if (
        registration is not None
        and registration.returncode == 0
        and registration.stdout.strip() == _REGISTRATION_CONFIG_VALUE
    ):
        print(
            "graphify harness registration marker is present — skipping "
            "'graphify install'."
        )
        return
    proceed = _prompt(
        "graphify-first-authoring needs graphify registered for your agent "
        "harness. Run `graphify install` now?",
        default_yes=True,
    )
    if not proceed:
        print(
            "Skipped 'graphify install'. Run it manually with "
            "'graphify install [--platform P]' when you are ready."
        )
        return
    print("Running graphify install (idempotent)…")
    try:
        subprocess.run(["graphify", "install"], check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(
            f"Warning: 'graphify install' did not complete cleanly ({exc}). "
            "Re-run it manually if your harness is not registered.",
            file=sys.stderr,
        )
        return

    try:
        subprocess.run(
            [
                "git",
                "-C",
                str(repo_root),
                "config",
                "--local",
                _REGISTRATION_CONFIG_KEY,
                _REGISTRATION_CONFIG_VALUE,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, OSError) as exc:
        print(
            f"Warning: could not record the graphify registration marker ({exc}). "
            "The installer will ask again on the next run.",
            file=sys.stderr,
        )


def install() -> int:
    """Validate prerequisites, install the hooks, and return a CLI exit code."""
    try:
        interpreter = _resolve_interpreter()
        repo_root = _repo_root()
        _check_current_branch_tracked(repo_root)
        hooks_result = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--git-path", "hooks"],
            capture_output=True,
            text=True,
            check=False,
        )
        if hooks_result.returncode != 0 or not hooks_result.stdout.strip():
            detail = hooks_result.stderr.strip() or "no path returned"
            raise InstallError(
                f"Could not resolve Git's effective hooks directory: {detail}"
            )
        hooks_dir = _resolve_hooks_directory(repo_root, hooks_result.stdout.strip())
        _check_hooks_directory(hooks_dir)
        _check_hook_collisions(hooks_dir)
        _ensure_graphify_on_path()
    except InstallError as exc:
        print(f"graphify-first-authoring: {exc}", file=sys.stderr)
        return 1

    try:
        hooks_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(
            f"graphify-first-authoring: could not create hooks directory "
            f"'{hooks_dir}': {exc}",
            file=sys.stderr,
        )
        return 1

    for name in _HOOK_NAMES:
        _write_hook(hooks_dir, name, interpreter)
    _copy_helpers(hooks_dir)
    _ensure_gitignore_line(repo_root)
    _maybe_run_graphify_install(repo_root)

    print(
        "graphify-first-authoring: installed post-commit, post-merge and "
        f"post-checkout hooks in {hooks_dir} (interpreter: {interpreter})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(install())
