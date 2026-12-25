"""Repeated reviews of one branch: what comes back and what does not."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from conftest import SOURCE
from ledger_cli import SCRIPT, edit, finding, git, head, ok, record, record_raw, run


def titles(bucket: list[dict]) -> list[str]:
    return [item["id"] for item in bucket]


def test_first_review_reports_everything_as_new(repo: Path) -> None:
    out = record(repo, finding())
    assert titles(out["new"]) == ["RV-1"]
    assert out["round"] == 1
    assert out["still_open"] == out["suppressed"] == out["reopened"] == []


def test_second_review_of_unchanged_code_lists_the_finding_as_still_open(repo: Path) -> None:
    record(repo, finding())
    out = record(repo, finding())
    assert out["new"] == []
    assert titles(out["still_open"]) == ["RV-1"]
    assert out["still_open"][0]["title"] == "Total ignores the discount"  # the first wording stays


def test_line_numbers_moving_does_not_make_a_finding_new(repo: Path) -> None:
    record(repo, finding())
    out = record(repo, finding(start_line=40, end_line=40, anchor="total   =  order.price *   order.qty"))
    assert out["new"] == [] and titles(out["still_open"]) == ["RV-1"]


def test_a_rejected_finding_is_suppressed_in_every_later_round(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "reject", "RV-1", "--reason", "discounts are applied by the caller", "--by", "mara")
    for _ in range(2):
        out = record(repo, finding())
        assert out["new"] == out["still_open"] == [] and titles(out["suppressed"]) == ["RV-1"]
    assert out["suppressed"][0]["resolution"]["reason"] == "discounts are applied by the caller"


def test_a_fixed_finding_is_gone_until_the_problem_comes_back(repo: Path) -> None:
    record(repo, finding())
    edit(repo, "pay.py", "def pay(order):\n    charge(order.net)\n")
    assert titles(ok(repo, "reconcile")["needs_review"]) == ["RV-1"]
    assert titles(ok(repo, "prior")["open"]) == ["RV-1"]
    ok(repo, "fix", "RV-1")
    out = record(repo)
    assert out["not_raised_again"] == [] and out["new"] == []
    edit(repo, "pay.py", SOURCE)  # the regression
    out = record(repo, finding())
    assert titles(out["reopened"]) == ["RV-1"] and out["new"] == []


def test_an_open_finding_the_reviewer_did_not_raise_again_is_carried_over(repo: Path) -> None:
    record(repo, finding())
    out = record(repo)
    assert titles(out["not_raised_again"]) == ["RV-1"]


def test_matches_links_a_finding_whose_code_was_edited_to_a_rejected_one(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "reject", "RV-1", "--reason", "by design", "--by", "mara")
    edit(repo, "pay.py", SOURCE.replace("order.qty", "order.quantity"))
    edited = finding(anchor="    total = order.price * order.quantity", matches="RV-1")
    out = record(repo, edited)
    assert titles(out["suppressed"]) == ["RV-1"] and out["new"] == []
    # A finding with another key is another problem, linked or not.
    edit(repo, "pay.py", SOURCE + "    total = order.cost()\n")
    other = finding(anchor="    total = order.cost()", key="total-uses-cost")
    assert titles(record(repo, other)["new"]) == ["RV-2"]
    assert titles(record(repo, finding())["suppressed"]) == ["RV-1"]


def test_the_same_key_follows_its_code_to_a_new_anchor_without_a_link(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "reject", "RV-1", "--reason", "by design", "--by", "mara")
    edit(repo, "pay.py", SOURCE.replace("order.qty", "order.quantity"))
    moved = finding(anchor="    total = order.price * order.quantity", title="Reworded")
    out = record(repo, moved)
    assert titles(out["suppressed"]) == ["RV-1"] and out["new"] == []
    assert ok(repo, "prior")["rejected"][0]["anchor"] == "total = order.price * order.quantity"


def test_findings_below_the_confidence_threshold_are_dropped_and_counted(repo: Path) -> None:
    out = record(repo, finding(confidence=6), finding(key="charge-first", anchor="charge(total)", confidence=8))
    assert out["below_threshold"] == 1 and titles(out["new"]) == ["RV-1"]
    result = record_raw(repo, "[]", "--min-confidence", "3")
    assert result.returncode == 2 and "must be from 7 to 10" in result.stderr


def test_record_rejects_a_branch_move_while_reading_findings(repo: Path, monkeypatch) -> None:
    spec = importlib.util.spec_from_file_location("review_state", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    spec.loader.exec_module(module)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(
        module,
        "_stdin_json",
        lambda: (edit(repo, "pay.py", "def pay(order):\n    charge(order.net)\n") or [finding()]),
    )
    result = module.main(["record", "--scope", "race", "--reviewed", head(repo)])
    assert result == 2
    assert ok(repo, "prior", "--scope", "race")["round"] == 0


def test_the_same_problem_twice_in_one_run_is_one_finding(repo: Path) -> None:
    out = record(repo, finding(), finding())
    assert titles(out["new"]) == ["RV-1"] and out["still_open"] == []


def test_independent_findings_at_the_same_anchor_are_kept(repo: Path) -> None:
    out = record(
        repo,
        finding(),
        finding(key="missing-validation", title="Missing validation", details="Invalid quantities."),
    )
    assert titles(out["new"]) == ["RV-1", "RV-2"]


def test_reopen_takes_a_rejection_back(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "reject", "RV-1", "--reason", "by design", "--by", "mara")
    ok(repo, "reopen", "RV-1")
    assert titles(record(repo, finding())["still_open"]) == ["RV-1"]


def test_reopening_a_fixed_finding_clears_its_resolution_and_thread(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    ok(repo, "fix", "RV-1")
    reopened = record(repo, finding())["reopened"][0]
    assert reopened["resolution"] is None and reopened["thread"] is None


def test_a_rejection_needs_a_reason(repo: Path) -> None:
    record(repo, finding())
    result = run(repo, "reject", "RV-1")
    assert result.returncode != 0 and "--reason" in result.stderr


def test_status_lists_every_finding_with_its_resolution(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "reject", "RV-1", "--reason", "by design", "--by", "mara")
    text = run(repo, "status").stdout
    assert "RV-1" in text and "rejected" in text and "mara: by design" in text


def test_prior_gives_the_next_reviewer_open_fixed_and_rejected(repo: Path) -> None:
    record(repo, finding(), finding(key="charge-first", anchor="charge(total)", title="Charge"))
    ok(repo, "reject", "RV-2", "--reason", "by design", "--by", "mara")
    prior = ok(repo, "prior")
    assert titles(prior["open"]) == ["RV-1"] and titles(prior["rejected"]) == ["RV-2"]
    assert prior["rejected"][0]["anchor"] == "charge(total)"
    assert git(repo, "status", "--porcelain").stdout == ""  # nothing in the working tree


def test_reconcile_leaves_a_rejection_alone_when_its_code_is_gone(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "reject", "RV-1", "--reason", "by design", "--by", "mara")
    edit(repo, "pay.py", None)
    assert ok(repo, "reconcile")["needs_review"] == []
    assert titles(ok(repo, "prior")["rejected"]) == ["RV-1"]
