"""Findings posted as review threads: the link, the author resolving a thread, and the pinned commit."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import SOURCE
from ledger_cli import edit, finding, git, head, ok, record, record_raw, run


def threads(cwd: Path, *states: dict) -> dict:
    result = run(cwd, "threads", stdin=json.dumps(list(states)))
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_a_thread_is_linked_to_its_finding_and_shows_up_in_later_rounds(repo: Path) -> None:
    record(repo, finding())
    assert ok(repo, "link", "RV-1", "--thread", "disc-7")["thread"] == "disc-7"
    out = record(repo, finding())
    assert out["still_open"][0]["thread"] == "disc-7"  # already posted: the reviewer does not post it again


def test_a_thread_belongs_to_one_finding(repo: Path) -> None:
    record(repo, finding(), finding(key="charge-first", anchor="charge(total)", title="Charge"))
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    result = run(repo, "link", "RV-2", "--thread", "disc-7")
    assert result.returncode == 2 and "RV-1" in result.stderr


def test_a_thread_the_author_resolved_with_the_code_unchanged_is_dismissed(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    out = threads(repo, {"thread": "disc-7", "resolved": True, "resolved_by": "mara"})
    assert [e["id"] for e in out["rejected"]] == ["RV-1"] and out["fixed"] == []
    assert out["rejected"][0]["resolution"]["by"] == "mara"
    assert record(repo, finding())["suppressed"][0]["id"] == "RV-1"  # and it stays gone


def test_a_thread_resolved_after_the_code_changed_counts_as_fixed(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    edit(repo, "pay.py", "def pay(order):\n    charge(order.net)\n")
    out = threads(repo, {"thread": "disc-7", "resolved": True})
    assert [e["id"] for e in out["fixed"]] == ["RV-1"]
    assert out["fixed"][0]["resolution"]["by"] == "the author"


def test_a_reopened_finding_does_not_reuse_its_old_resolved_thread(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    edit(repo, "pay.py", "def pay(order):\n    charge(order.net)\n")
    ok(repo, "fix", "RV-1")
    edit(repo, "pay.py", SOURCE)
    reopened = record(repo, finding())["reopened"][0]
    assert reopened["thread"] is None and reopened["resolution"] is None
    out = threads(repo, {"thread": "disc-7", "resolved": True})
    assert out == {"fixed": [], "rejected": [], "unknown": ["disc-7"]}
    assert [entry["id"] for entry in ok(repo, "prior")["open"]] == ["RV-1"]


def test_an_unresolved_or_unknown_thread_changes_nothing(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    out = threads(repo, {"thread": "disc-7", "resolved": False}, {"thread": "disc-99", "resolved": True})
    assert out == {"fixed": [], "rejected": [], "unknown": ["disc-99"]}
    assert [e["id"] for e in ok(repo, "prior")["open"]] == ["RV-1"]


def test_a_resolved_thread_does_not_overwrite_a_decision_already_taken(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    ok(repo, "reject", "RV-1", "--reason", "by design", "--by", "mara")
    assert threads(repo, {"thread": "disc-7", "resolved": True, "resolved_by": "lee"})["rejected"] == []
    assert ok(repo, "prior")["rejected"][0]["resolution"]["by"] == "mara"


def test_malformed_thread_states_are_refused(repo: Path) -> None:
    for stdin in ('{"thread": "x"}', '[{"thread": "x"}]', '[{"resolved": true}]', "nope"):
        assert run(repo, "threads", stdin=stdin).returncode == 2


def test_a_review_of_a_commit_that_is_no_longer_head_is_refused(repo: Path) -> None:
    reviewed = head(repo)
    edit(repo, "pay.py", SOURCE + "\n# later\n")
    result = run(repo, "record", "--reviewed", reviewed, stdin=json.dumps([finding()]))
    assert result.returncode == 2 and "the branch moved" in result.stderr
    assert ok(repo, "prior")["round"] == 0
    assert run(repo, "record", "--reviewed", "nonsense", stdin="[]").returncode == 2


def test_each_round_remembers_the_commit_it_reviewed(repo: Path) -> None:
    assert ok(repo, "prior")["head"] is None
    first = head(repo)
    assert record(repo, finding())["head"] == first
    edit(repo, "pay.py", SOURCE + "\n# later\n")
    record(repo)
    assert ok(repo, "prior")["head"] == head(repo) != first


def test_a_dirty_working_tree_is_refused_by_the_commands_that_read_files(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    (repo / "pay.py").write_text("def pay(order):\n    charge(order.net)\n", encoding="utf-8")
    for args, stdin in (
        (("reconcile",), ""),
        (("record", "--reviewed", head(repo)), "[]"),
        (("threads",), '[{"thread": "disc-7", "resolved": true}]'),
    ):
        result = run(repo, *args, stdin=stdin)
        assert result.returncode == 2 and "uncommitted changes" in result.stderr, args
    assert ok(repo, "prior")["round"] == 1  # nothing was written
    assert [e["id"] for e in ok(repo, "reconcile", "--allow-dirty")["needs_review"]] == ["RV-1"]


def test_untracked_files_count_as_a_dirty_tree_but_ignored_ones_do_not(repo: Path) -> None:
    (repo / ".gitignore").write_text("*.log\n", encoding="utf-8")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-q", "-m", "ignore logs")
    (repo / "build.log").write_text("noise\n", encoding="utf-8")
    assert record(repo)["round"] == 1
    (repo / "notes.txt").write_text("scratch\n", encoding="utf-8")
    result = record_raw(repo, "[]")
    assert result.returncode == 2 and "uncommitted changes" in result.stderr
    assert record_raw(repo, "[]", "--allow-dirty").returncode == 0


DOUBLED = SOURCE + "\n\ndef other(order):\n    total = order.price * order.qty\n    return total\n"


def test_an_anchor_found_in_several_places_is_refused_until_it_has_more_context(repo: Path) -> None:
    edit(repo, "pay.py", DOUBLED)
    result = record_raw(repo, json.dumps([finding()]))
    assert result.returncode == 2 and "multiple locations" in result.stderr
    more = finding(anchor="    total = order.price * order.qty\n    charge(total)")
    assert record(repo, more)["new"][0]["id"] == "RV-1"


def test_reconcile_lists_an_open_finding_whose_anchor_became_ambiguous(repo: Path) -> None:
    record(repo, finding())
    edit(repo, "pay.py", DOUBLED)
    assert [e["id"] for e in ok(repo, "reconcile")["needs_review"]] == ["RV-1"]


def test_a_resolved_thread_does_not_settle_a_finding_whose_anchor_is_ambiguous(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    edit(repo, "pay.py", DOUBLED)
    out = threads(repo, {"thread": "disc-7", "resolved": True})
    assert [e["id"] for e in out["ambiguous"]] == ["RV-1"]
    assert out["fixed"] == out["rejected"] == []
    assert [e["id"] for e in ok(repo, "prior")["open"]] == ["RV-1"]


def test_resolving_a_thread_on_deleted_code_leaves_it_open_until_a_person_decides(repo: Path) -> None:
    removed = finding(anchor="audit(order)", removed_code=True)
    record(repo, removed)
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    out = threads(repo, {"thread": "disc-7", "resolved": True})
    assert [e["id"] for e in out["ambiguous"]] == ["RV-1"] and out["rejected"] == []
    assert record(repo, removed)["still_open"][0]["thread"] == "disc-7"  # not posted again
    edit(repo, "pay.py", SOURCE + "audit(order)\n")
    assert [e["id"] for e in threads(repo, {"thread": "disc-7", "resolved": True})["fixed"]] == ["RV-1"]


def test_a_removed_file_does_not_prove_a_fix(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    edit(repo, "pay.py", None)
    out = threads(repo, {"thread": "disc-7", "resolved": True})
    assert [e["id"] for e in out["ambiguous"]] == ["RV-1"] and out["fixed"] == []


def test_a_finding_keeps_its_thread(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    ok(repo, "link", "RV-1", "--thread", "disc-7")
    result = run(repo, "link", "RV-1", "--thread", "disc-8")
    assert result.returncode == 2 and "disc-7" in result.stderr


def test_forget_does_not_hand_out_an_old_id_again(repo: Path) -> None:
    record(repo, finding())
    ok(repo, "forget")
    assert record(repo, finding(key="other"))["new"][0]["id"] == "RV-2"


def test_an_anchor_that_is_not_in_the_file_is_refused_unless_the_code_was_removed(repo: Path) -> None:
    result = record_raw(repo, json.dumps([finding(anchor="charge(totl)")]))
    assert result.returncode == 2 and "anchor not found" in result.stderr
    result = record_raw(repo, json.dumps([finding(removed_code=True)]))
    assert result.returncode == 2 and "still in the file" in result.stderr
    assert "old lines around" in result.stderr


def test_removed_code_that_still_stands_elsewhere_is_located_by_the_old_lines_around_it(repo: Path) -> None:
    edit(repo, "pay.py", DOUBLED)
    result = record_raw(repo, json.dumps([finding(removed_code=True)]))
    assert result.returncode == 2 and "old lines around" in result.stderr
    around = finding(anchor="    return total\n    total = order.price * order.qty", removed_code=True)
    assert record(repo, around)["new"][0]["id"] == "RV-1"


def test_forget_keeps_counting_even_when_the_ledger_is_corrupt(repo: Path) -> None:
    record(repo, finding())
    ledger = next((repo / ".git" / "review-state").glob("*.json"))
    data = json.loads(ledger.read_text(encoding="utf-8"))
    data["version"] = 99
    ledger.write_text(json.dumps(data), encoding="utf-8")
    ok(repo, "forget")
    assert record(repo, finding())["new"][0]["id"] == "RV-2"


def test_removed_code_inside_identical_long_blocks_takes_a_longer_anchor(repo: Path) -> None:
    block = "".join(f"step({i})\n" for i in range(41))
    edit(repo, "pay.py", block + block.replace("step(20)\n", ""))
    # The old lines from the end of the first block into the one that lost a line.
    old = "\n".join([*block.splitlines()[-1:], *block.splitlines()[:21]])
    assert record(repo, finding(anchor=old, removed_code=True))["new"][0]["id"] == "RV-1"
