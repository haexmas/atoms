"""The ledger file: validation on load, migration of older ledgers and the scope lock."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from conftest import SOURCE  # noqa: F401  (the repo fixture builds on it)
from ledger_cli import GIT_ENV, SCRIPT, finding, git, head, ok, record, record_raw, run

sys.path.insert(0, str(SCRIPT.parent))
_spec = importlib.util.spec_from_file_location("ledger_store", SCRIPT.parent / "ledger_store.py")
assert _spec and _spec.loader
ledger_store = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ledger_store)

EMPTY = {"version": 1, "scope": "pr-1", "round": 0, "findings": []}


@pytest.mark.parametrize("findings", [{}, [{}], [{"id": "RV-1"}], "nope"])
def test_a_findings_container_or_entry_of_the_wrong_shape_is_refused(
    tmp_path: Path, findings: object
) -> None:
    path = tmp_path / "ledger.json"
    path.write_text(json.dumps(EMPTY | {"findings": findings}), encoding="utf-8")
    with pytest.raises(ledger_store.LedgerError, match="not a valid ledger"):
        ledger_store.load(path, "pr-1")


def test_a_ledger_of_another_scope_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "ledger.json"
    path.write_text(json.dumps(EMPTY | {"scope": "pr-2"}), encoding="utf-8")
    with pytest.raises(ledger_store.LedgerError, match="not a valid ledger"):
        ledger_store.load(path, "pr-1")


def test_an_empty_ledger_loads(tmp_path: Path) -> None:
    path = tmp_path / "ledger.json"
    path.write_text(json.dumps(EMPTY), encoding="utf-8")
    assert ledger_store.load(path, "pr-1")["findings"] == []


def _ledger_file(repo: Path) -> Path:
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    (path,) = (Path(common) / "review-state").glob("*.json")
    return path


def test_a_ledger_written_before_keys_existed_keeps_its_rejections(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "reject", "RV-1", "--reason", "by design", "--by", "mara")
    path = _ledger_file(repo)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["version"] = 1  # as an older script wrote it
    for entry in data["findings"]:
        del entry["problem_key"]
    path.write_text(json.dumps(data), encoding="utf-8")

    prior = ok(repo, "prior")["rejected"][0]
    assert prior["id"] == "RV-1" and prior["key"].startswith("legacy-")
    # The reviewer links its finding to the old entry; the rejection holds.
    out = record(repo, finding(matches="RV-1"))
    assert [e["id"] for e in out["suppressed"]] == ["RV-1"] and out["new"] == []
    assert ok(repo, "prior")["rejected"][0]["key"] == "total-ignores-discount"


def test_a_finding_without_a_key_is_refused(repo: Path) -> None:
    raw = finding()
    del raw["key"]
    result = run(repo, "record", "--reviewed", head(repo), stdin=json.dumps([raw]))
    assert result.returncode == 2 and "`key`" in result.stderr


def test_the_lock_of_a_scope_blocks_a_second_writer(tmp_path: Path) -> None:
    path = tmp_path / "ledger.json"
    attempting, entered = threading.Event(), threading.Event()

    def writer() -> None:
        attempting.set()
        with ledger_store.locked(path):
            entered.set()

    with ledger_store.locked(path):
        thread = threading.Thread(target=writer)
        thread.start()
        assert attempting.wait(timeout=1)
        assert not entered.wait(timeout=0.3)
    thread.join(timeout=2)
    assert entered.is_set()


@pytest.mark.parametrize("version", [1, 2])
def test_an_older_ledger_is_kept_and_written_in_the_current_version(repo: Path, version: int) -> None:
    record(repo, finding())
    path = _ledger_file(repo)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["version"] = version
    path.write_text(json.dumps(data), encoding="utf-8")

    ok(repo, "reject", "RV-1", "--reason", "by design", "--by", "mara")

    # Not 2: scripts that know only version 2 read neither `anchored` nor `offset`.
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 3
    assert [e["id"] for e in ok(repo, "prior")["rejected"]] == ["RV-1"]


def test_a_ledger_of_a_newer_version_is_refused_without_advice_to_drop_it(repo: Path) -> None:
    record(repo, finding())
    path = _ledger_file(repo)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["version"] = 4
    path.write_text(json.dumps(data), encoding="utf-8")

    result = run(repo, "prior")
    assert result.returncode == 2 and "newer review-discipline" in result.stderr


def test_the_lock_file_keeps_the_name_older_scripts_used(tmp_path: Path) -> None:
    # Scripts of different versions in different worktrees must exclude each other.
    path = tmp_path / "pr-1.json"
    with ledger_store.locked(path):
        assert (tmp_path / "pr-1.lock").exists()


def test_two_findings_with_one_key_but_different_problems_are_refused(repo: Path) -> None:
    other = finding(anchor="charge(total)", title="Charge before validation")
    result = record_raw(repo, json.dumps([finding(), other]))
    assert result.returncode == 2 and "finding key" in result.stderr and "used for multiple problems" in result.stderr
    assert ok(repo, "prior")["round"] == 0


def test_running_the_script_leaves_no_bytecode_cache_behind(repo: Path, tmp_path: Path) -> None:
    copy = tmp_path / "delivered"
    shutil.copytree(SCRIPT.parent, copy, ignore=shutil.ignore_patterns("__pycache__"))
    result = subprocess.run(
        [sys.executable, str(copy / "review_state.py"), "prior"],
        cwd=repo,
        env=GIT_ENV,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert not list(copy.rglob("__pycache__"))
