"""The molecule's manifest and fragments agree, and the labels follow review-discipline's severities."""

from __future__ import annotations

import json
import re
from pathlib import Path

MOLECULE = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((MOLECULE / "manifest.json").read_text(encoding="utf-8"))


def test_every_fragment_exists_names_itself_by_its_file_and_is_listed() -> None:
    listed = {MOLECULE / name for name in MANIFEST["atoms"]["behavior"]}
    assert listed and set((MOLECULE / "fragments").glob("*.md")) == listed
    for path in listed:
        match = re.match(r"---\nid: (\S+)\n", path.read_text(encoding="utf-8"))
        assert match and match.group(1) == path.stem, path


def test_the_severity_mapping_matches_the_readme_table() -> None:
    fragment = (MOLECULE / "fragments" / "review-comment-label.md").read_text(encoding="utf-8")
    readme = (MOLECULE / "README.md").read_text(encoding="utf-8")
    for severity, label in (
        ("severity 1 or 2", "`issue (blocking)`"),
        ("severity 3", "`issue (non-blocking)`"),
        ("severity 4", "`nitpick (non-blocking)`"),
        ("severity 5", "`suggestion (non-blocking)`"),
    ):
        assert f"{severity} is {label}" in fragment
        assert label in readme
    exception = "unless the reviewer explains why it is non-blocking"
    assert exception in fragment
    assert exception in readme


def test_the_labels_are_not_in_conflict_with_review_disciplines_severities() -> None:
    review = MOLECULE.parent / "review-discipline" / "fragments" / "review-confidence-and-severity.md"
    text = review.read_text(encoding="utf-8")
    assert "severity from 1 to 5" in text  # the scale the mapping above is written for


def test_the_eval_suite_is_well_formed() -> None:
    suite = json.loads((MOLECULE / "evals" / "review-comment-labels.evals.json").read_text(encoding="utf-8"))
    ids = [case["id"] for case in suite["evals"]]
    assert ids == sorted(set(ids))
    for case in suite["evals"]:
        assert case["prompt"].strip() and case["expected_output"].strip()
        assert case["expectations"] and all(e.strip() for e in case["expectations"])
