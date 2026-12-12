"""JavaScript and TypeScript markers of the ``inline-tests`` rule.

Strings, regex literals and comments are masked before markers are matched;
these cases pin where that masking starts and stops.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from conftest import git, run_check


@pytest.mark.parametrize(
    "content",
    [
        'export const guide = "import.meta.vitest";\n',
        "// import.meta.vitest\nexport const guide = 'help';\n",
        "/* import.meta.vitest */\nexport const guide = 'help';\n",
        "/*\ntest('an example', () => {})\n*/\nexport const guide = 'help';\n",
        "export const guide = `\ntest('an example', () => {})\n`\n",
    ],
)
def test_javascript_marker_in_string_or_comment_is_ignored(repo: Path, content: str) -> None:
    (repo / "guide.ts").write_text(content, encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    "content",
    [
        # Quotes inside a regex literal must not open a string that hides the test below.
        "export const quoted = (t: string) => [...t.matchAll(/\"([^\"]+)\"/g)]\n\n"
        "test('quoted', () => {})\n",
        "export const tick = (t: string) => /'/.test(t) && /[/'`]/.test(t)\n\n"
        "test('tick', () => {})\n",
        # A regex can start a control-statement body after its closing parenthesis.
        'export const check = (value: string) => {\n  if (value) /"([^"]+)"/.test(value)\n}\n\n'
        "test('after if', () => {})\n",
        'export const check = (value: string) => {\n  if (value.trim()) /"([^"]+)"/.test(value)\n}\n\n'
        "test('after nested if', () => {})\n",
        # A division is not a regex literal.
        "export const half = (a: number, b: number) => a / b / 2\n\ntest('half', () => {})\n",
    ],
)
def test_javascript_test_after_a_regex_literal_is_found(repo: Path, content: str) -> None:
    (repo / "quoted.ts").write_text(content, encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1, result.stdout
    assert "quoted.ts:" in result.stdout


def test_javascript_test_script_with_its_own_naming_passes(repo: Path) -> None:
    """A file that defines tests and exports nothing is a test file, whatever it
    is called."""
    (repo / "scripts").mkdir()
    (repo / "scripts" / "check-domains.ts").write_text(
        "import { test } from 'node:test'\n\ntest('every action has a domain', () => {})\n",
        encoding="utf-8",
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("operator", ["++", "--"])
def test_division_after_a_postfix_operator_does_not_expose_a_comment(
    repo: Path, operator: str
) -> None:
    # The slash after `i++` divides; read as a regex it would end at the `//` of the comment.
    (repo / "ratio.ts").write_text(
        f"export const ratio = (i: number) => i{operator} / 2; // import.meta.vitest is no test\n",
        encoding="utf-8",
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_for_await_allows_unbounded_whitespace_before_its_keyword(repo: Path) -> None:
    whitespace = " " * 40
    (repo / "async-loop.ts").write_text(
        "export async function check(values: AsyncIterable<string>) {\n"
        f"  for{whitespace}await (const value of values) /import.meta.vitest/.test(value)\n"
        "}\n",
        encoding="utf-8",
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_many_divisions_after_calls_are_masked_in_linear_time(repo: Path) -> None:
    (repo / "divide.ts").write_text("f(x) / y;\n" * 20_000, encoding="utf-8")
    git(repo, "add", ".")

    started = time.monotonic()
    result = run_check(repo)

    assert result.returncode in (0, 1), result.stdout
    # Searching the whole preceding file for every slash took minutes here.
    assert time.monotonic() - started < 30
