"""Where the ledger lives, what it refuses, and that it never touches the working tree."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import pytest
from ledger_cli import finding, git, ok, record, record_raw, run


def test_the_ledger_is_shared_by_all_worktrees_and_stays_out_of_the_working_tree(
    repo: Path, worktree: Path
) -> None:
    record(worktree, finding())
    assert git(repo, "status", "--porcelain").stdout == ""
    assert git(worktree, "status", "--porcelain").stdout == ""
    # The primary checkout reads the ledger of the branch `topic` through --scope.
    assert [e["id"] for e in ok(repo, "prior", "--scope", "topic")["open"]] == ["RV-1"]


def test_each_branch_has_its_own_ledger(repo: Path, worktree: Path) -> None:
    record(worktree, finding())
    assert record(repo, finding())["new"][0]["id"] == "RV-1"  # main starts empty
    assert ok(worktree, "prior")["round"] == 1


def test_concurrent_mutations_do_not_lose_ledger_updates(repo: Path) -> None:
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: record(repo, finding()), range(8)))
    ledger = ok(repo, "prior")
    assert ledger["round"] == 8
    assert ledger["open"][0]["seen"] == 8


def test_branch_names_that_differ_only_in_punctuation_do_not_share_a_ledger(repo: Path) -> None:
    record(repo, finding(), scope="feat/x")
    assert ok(repo, "prior", "--scope", "feat_x")["open"] == []


def test_a_detached_head_needs_an_explicit_scope(repo: Path) -> None:
    git(repo, "checkout", "-q", "--detach")
    assert "--scope" in run(repo, "prior").stderr
    assert ok(repo, "prior", "--scope", "pr-42")["round"] == 0


def test_forget_deletes_the_ledger_even_when_it_is_corrupt(repo: Path) -> None:
    record(repo, finding())
    ledger = next((repo / ".git" / "review-state").glob("*.json"))
    ledger.write_text("{not json", encoding="utf-8")
    assert run(repo, "prior").returncode == 2
    ok(repo, "forget")
    assert not ledger.exists() and ok(repo, "prior")["round"] == 0


def test_a_corrupt_ledger_is_an_error_not_a_fresh_start(repo: Path) -> None:
    record(repo, finding())
    ledger = next((repo / ".git" / "review-state").glob("*.json"))
    data = json.loads(ledger.read_text(encoding="utf-8"))
    data["version"] = "two"
    ledger.write_text(json.dumps(data), encoding="utf-8")
    result = run(repo, "reconcile")
    assert result.returncode == 2 and "not a valid ledger" in result.stderr


@pytest.mark.parametrize(
    "override",
    [
        {"file": "../outside.py"},
        {"file": "/etc/passwd"},
        {"anchor": "   \n  "},
        {"anchor": "\n".join(f"line {n}" for n in range(30))},
        {"severity": 9},
        {"severity": True},
        {"confidence": 11},
        {"confidence": "high"},
        {"tag": "style"},
        {"tag": []},
        {"start_line": 0},
        {"start_line": 5, "end_line": 2},
        {"end_line": True},
        {"title": ""},
        {"key": ""},
        {"key": 7},
    ],
)
def test_malformed_findings_are_refused_and_change_nothing(repo: Path, override: dict) -> None:
    result = record_raw(repo, json.dumps([finding(**override)]))
    assert result.returncode == 2 and result.stderr.startswith("review-state:")
    assert ok(repo, "prior")["round"] == 0


def test_findings_cannot_anchor_to_untracked_files(repo: Path) -> None:
    (repo / "scratch.py").write_text("value = 1\n", encoding="utf-8")
    result = record_raw(
        repo, json.dumps([finding(file="scratch.py", anchor="value = 1")]), "--allow-dirty"
    )
    assert result.returncode == 2 and "anchors must refer to a tracked file" in result.stderr
    assert ok(repo, "prior")["round"] == 0


def test_stdin_that_is_not_a_json_array_is_refused(repo: Path) -> None:
    assert record_raw(repo, "{}").returncode == 2
    assert record_raw(repo, "nope").returncode == 2


def test_an_unknown_matches_id_is_refused_instead_of_creating_a_duplicate(repo: Path) -> None:
    result = record_raw(repo, json.dumps([finding(matches="RV-9")]))
    assert result.returncode == 2 and "RV-9" in result.stderr


def test_a_symlink_out_of_the_repository_is_not_read(repo: Path, tmp_path: Path) -> None:
    (tmp_path / "secret.txt").write_text("total = order.price * order.qty\n", encoding="utf-8")
    (repo / "link.py").symlink_to(tmp_path / "secret.txt")
    result = record_raw(repo, json.dumps([finding(file="link.py")]), "--allow-dirty")
    assert result.returncode == 2 and "leaves the repository" in result.stderr
