"""Helpers shared by the ledger tests: run the script, build findings."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve().parent.parent / ".review-state" / "review_state.py"

GIT_ENV = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
}


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, check=True)


def run(cwd: Path, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        env=GIT_ENV,
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )


def finding(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "file": "pay.py",
        "anchor": "    total = order.price * order.qty",
        "title": "Total ignores the discount",
        "details": "An order with a discount is charged the full price.",
        "tag": "bug",
        "severity": 2,
        "confidence": 9,
        "start_line": 2,
        "end_line": 2,
    }
    return base | overrides


def record(cwd: Path, *findings: dict[str, Any], **flags: str) -> dict[str, Any]:
    args = [item for key, value in flags.items() for item in (f"--{key.replace('_', '-')}", value)]
    result = run(cwd, "record", *args, stdin=json.dumps(list(findings)))
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def ok(cwd: Path, *args: str) -> Any:
    result = run(cwd, *args)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)
