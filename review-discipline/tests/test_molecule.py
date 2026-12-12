"""The molecule's own files agree: manifest, fragments, delivered script and eval suite."""

from __future__ import annotations

import json
import re
from pathlib import Path

MOLECULE = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((MOLECULE / "manifest.json").read_text(encoding="utf-8"))


def test_every_listed_fragment_exists_and_names_itself_by_its_file() -> None:
    fragments = MANIFEST["atoms"]["behavior"]
    assert fragments and len(set(fragments)) == len(fragments)
    for name in fragments:
        path = MOLECULE / name
        match = re.match(r"---\nid: (\S+)\n", path.read_text(encoding="utf-8"))
        assert match and match.group(1) == path.stem, name


def test_every_fragment_file_is_listed() -> None:
    listed = {MOLECULE / name for name in MANIFEST["atoms"]["behavior"]}
    assert set((MOLECULE / "fragments").glob("*.md")) == listed


def test_the_delivered_script_exists() -> None:
    for name in MANIFEST["atoms"]["review_state"]:
        assert (MOLECULE / name).is_file()


def test_every_command_the_fragments_name_is_one_the_script_has() -> None:
    script = (MOLECULE / ".review-state" / "review_state.py").read_text(encoding="utf-8")
    text = " ".join(path.read_text(encoding="utf-8") for path in (MOLECULE / "fragments").glob("*.md"))
    for command in set(re.findall(r"`(reconcile|prior|record|link|threads|reject|fix|reopen|forget|status)\b", text)):
        assert f'"{command}"' in script, command


def test_the_eval_suite_is_well_formed() -> None:
    suite = json.loads((MOLECULE / "evals" / "review-discipline.evals.json").read_text(encoding="utf-8"))
    ids = [case["id"] for case in suite["evals"]]
    assert ids == sorted(set(ids))
    for case in suite["evals"]:
        assert case["prompt"].strip() and case["expected_output"].strip()
        assert case["expectations"] and all(e.strip() for e in case["expectations"])


def test_the_delivered_script_stays_within_a_consumers_line_length() -> None:
    script = MOLECULE / ".review-state" / "review_state.py"
    too_long = [n for n, line in enumerate(script.read_text(encoding="utf-8").splitlines(), 1) if len(line) > 100]
    assert not too_long, too_long


def test_the_delivered_script_is_left_alone_by_formatters() -> None:
    script = MOLECULE / ".review-state" / "review_state.py"
    assert "\n# fmt: off\n" in script.read_text(encoding="utf-8")
