"""Behavior of ``.code-checks/check.py`` against real git repositories."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from conftest import git, run_check, write_lines

CONFIG = ".code-checks.json"
INLINE_TESTS = "pub fn add() {}\n\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn adds() {}\n}\n"


def write_config(repo: Path, config: dict) -> None:
    (repo / CONFIG).write_text(json.dumps(config), encoding="utf-8")


# --- max-lines -------------------------------------------------------------


def test_source_file_over_500_lines_fails(repo: Path) -> None:
    write_lines(repo / "src" / "big.py", 501)
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "src/big.py: max-lines: 501 lines" in result.stdout


def test_source_file_with_500_lines_passes(repo: Path) -> None:
    write_lines(repo / "src" / "ok.py", 500)
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_long_file_that_is_not_source_passes(repo: Path) -> None:
    write_lines(repo / "docs" / "notes.md", 2000)
    write_lines(repo / "pnpm-lock.yaml", 2000)
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_untracked_file_is_ignored(repo: Path) -> None:
    write_lines(repo / "scratch.py", 900)

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_excluded_path_passes(repo: Path) -> None:
    write_lines(repo / "gen" / "schema.ts", 900)
    write_config(repo, {"exclude": ["gen/*"]})
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_spec_kit_files_pass_without_config(repo: Path) -> None:
    write_lines(repo / ".specify" / "scripts" / "bash" / "common.sh", 900)
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_baselined_file_at_recorded_size_passes(repo: Path) -> None:
    write_lines(repo / "legacy.rs", 800)
    write_config(repo, {"baseline": {"max-lines": {"legacy.rs": 800}}})
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_baselined_file_that_grew_fails(repo: Path) -> None:
    write_lines(repo / "legacy.rs", 801)
    write_config(repo, {"baseline": {"max-lines": {"legacy.rs": 800}}})
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "legacy.rs: max-lines: 801 lines, baseline allows 800" in result.stdout


def test_baselined_reduction_must_be_recorded_before_it_can_grow(repo: Path) -> None:
    write_lines(repo / "legacy.rs", 650)
    write_config(repo, {"baseline": {"max-lines": {"legacy.rs": 800}}})
    git(repo, "add", ".")

    reduced = run_check(repo)

    assert reduced.returncode == 1
    assert "Lower the baseline entry to 650" in reduced.stdout

    write_config(repo, {"baseline": {"max-lines": {"legacy.rs": 650}}})
    git(repo, "add", CONFIG)
    write_lines(repo / "legacy.rs", 700)
    git(repo, "add", "legacy.rs")

    grown = run_check(repo)

    assert grown.returncode == 1
    assert "legacy.rs: max-lines: 700 lines, baseline allows 650" in grown.stdout


def test_baseline_entry_that_is_no_longer_needed_fails(repo: Path) -> None:
    write_lines(repo / "legacy.rs", 300)
    write_config(repo, {"baseline": {"max-lines": {"legacy.rs": 800, "gone.rs": 900}}})
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "'legacy.rs'" in result.stdout
    assert "'gone.rs'" in result.stdout


# --- inline-tests ----------------------------------------------------------


def test_rust_test_module_with_body_in_production_file_fails(repo: Path) -> None:
    (repo / "lib.rs").write_text(INLINE_TESTS, encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "lib.rs:3: inline-tests" in result.stdout


def test_rust_test_module_declaration_passes(repo: Path) -> None:
    (repo / "lib.rs").write_text(
        "pub fn add() {}\n\n#[cfg(test)]\nmod tests;\n", encoding="utf-8"
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_rust_test_module_with_intervening_comments_fails(repo: Path) -> None:
    (repo / "lib.rs").write_text(
        "#[cfg(test)]\n// Tests are kept inline.\n/* helper tests */\nmod tests {\n}\n",
        encoding="utf-8",
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "lib.rs:1: inline-tests" in result.stdout


def test_baselined_inline_tests_pass(repo: Path) -> None:
    (repo / "lib.rs").write_text(INLINE_TESTS, encoding="utf-8")
    write_config(repo, {"baseline": {"inline-tests": ["lib.rs"]}})
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


# --- --baseline ------------------------------------------------------------


def test_baseline_flag_records_current_violations_and_keeps_excludes(repo: Path) -> None:
    write_lines(repo / "legacy.py", 700)
    (repo / "lib.rs").write_text(INLINE_TESTS, encoding="utf-8")
    write_lines(repo / "gen" / "schema.ts", 900)
    write_config(repo, {"exclude": ["gen/*"]})
    git(repo, "add", ".")

    written = run_check(repo, "--baseline")
    config = json.loads((repo / CONFIG).read_text(encoding="utf-8"))

    assert written.returncode == 0, written.stdout + written.stderr
    assert config == {
        "exclude": ["gen/*"],
        "baseline": {"max-lines": {"legacy.py": 700}, "inline-tests": ["lib.rs"]},
    }
    assert run_check(repo).returncode == 0


# --- --hook ----------------------------------------------------------------


def test_hook_refuses_a_commit_in_the_primary_checkout(repo: Path) -> None:
    (repo / "small.py").write_text("x = 1\n", encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo, "--hook")

    assert result.returncode == 1
    assert "worktree" in result.stdout
    assert "git worktree add" in result.stdout


def test_hook_allows_a_clean_commit_in_a_linked_worktree(worktree: Path) -> None:
    (worktree / "small.py").write_text("x = 1\n", encoding="utf-8")
    git(worktree, "add", ".")

    result = run_check(worktree, "--hook")

    assert result.returncode == 0, result.stdout


def test_hook_reports_only_staged_files(worktree: Path) -> None:
    write_lines(worktree / "old.py", 900)
    git(worktree, "add", ".")
    git(worktree, "commit", "-q", "-m", "old violation")
    write_lines(worktree / "new.py", 600)
    git(worktree, "add", "new.py")

    result = run_check(worktree, "--hook")

    assert result.returncode == 1
    assert "new.py: max-lines" in result.stdout
    assert "old.py" not in result.stdout


def test_rust_attributes_and_comments_before_another_item_are_scanned_in_linear_time(
    repo: Path,
) -> None:
    """Comment lines between a test attribute and an item that is no test code
    once made the pattern try every way of grouping them."""
    (repo / "lib.rs").write_text(
        "#[cfg(test)]\n#[allow(unused_imports)]\n"
        + "    // see https://example.invalid/why // and more\n" * 40
        + "    /* one */ /* two */\n" * 10
        + "    pub(crate) use crate::support::helper;\n",
        encoding="utf-8",
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_rust_test_module_after_attributes_and_mixed_comments_fails(repo: Path) -> None:
    (repo / "lib.rs").write_text(
        "#[cfg(test)]\n// see https://example.invalid // more\n#[allow(unused)]\n"
        "/* one */ /* two */\nmod tests {\n}\n",
        encoding="utf-8",
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "lib.rs:1: inline-tests" in result.stdout


def test_hook_scans_staged_blob_not_working_tree(repo: Path, worktree: Path) -> None:
    write_lines(worktree / "big.py", 501)
    git(worktree, "add", "big.py")
    write_lines(worktree / "big.py", 500)

    result = run_check(worktree, "--hook")

    assert result.returncode == 1
    assert "big.py: max-lines: 501 lines" in result.stdout


def test_hook_scans_staged_blob_when_working_copy_is_missing(
    repo: Path, worktree: Path
) -> None:
    write_lines(worktree / "big.py", 501)
    git(worktree, "add", "big.py")
    (worktree / "big.py").unlink()

    result = run_check(worktree, "--hook")

    assert result.returncode == 1
    assert "big.py: max-lines: 501 lines" in result.stdout


def test_hook_uses_staged_config_not_unstaged_edits(repo: Path, worktree: Path) -> None:
    write_lines(worktree / "big.py", 501)
    write_config(worktree, {"exclude": []})
    git(worktree, "add", ".")
    write_config(worktree, {"exclude": ["big.py"]})

    result = run_check(worktree, "--hook")

    assert result.returncode == 1
    assert "big.py: max-lines: 501 lines" in result.stdout


def test_hook_ignores_untracked_config(repo: Path, worktree: Path) -> None:
    write_lines(worktree / "big.py", 501)
    write_config(worktree, {"exclude": ["big.py"]})
    git(worktree, "add", "big.py")

    result = run_check(worktree, "--hook")

    assert result.returncode == 1
    assert "big.py: max-lines: 501 lines" in result.stdout


# --- configuration errors --------------------------------------------------


def test_unreadable_config_is_an_error_not_a_pass(repo: Path) -> None:
    (repo / CONFIG).write_text("{not json", encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 2
    assert CONFIG in result.stderr


@pytest.mark.parametrize(
    "baseline",
    [
        {"max-lines": {"legacy.py": "800"}},
        {"max-lines": {"legacy.py": True}},
        {"inline-tests": [1]},
    ],
)
def test_invalid_baseline_elements_are_checker_errors(repo: Path, baseline: dict) -> None:
    write_config(repo, {"baseline": baseline})
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 2
    assert CONFIG in result.stderr


# --- inline-tests in every language ----------------------------------------

INLINE_TEST_SAMPLES = {
    "python-function": ("src/billing.py", "def total():\n    return 1\n\ndef test_total():\n    assert total() == 1\n"),
    "python-testcase": ("src/billing.py", "import unittest\n\nclass BillingCase(unittest.TestCase):\n    pass\n"),
    "python-pytest-class": (
        "src/billing.py",
        "class TestTotal:\n    \"\"\"Totals.\"\"\"\n\n    def test_is_one(self):\n        assert 1 == 1\n",
    ),
    "vitest-in-source": ("src/billing.ts", "export const total = 1\nif (import.meta.vitest) {\n}\n"),
    "vitest-with-multiline-export": (
        "src/billing.ts",
        "test('total', () => {})\n\nexport\n{ total };\n",
    ),
    "node-test": ("src/billing.ts", "import { test } from 'node:test'\n\nexport const total = 1\n\ntest('is one', () => {})\n"),
    "jest-globals": ("src/billing.tsx", "export function total() { return 1 }\n\ndescribe('total', () => {\n  it('is one', () => {})\n})\n"),
    "deno": ("src/billing.mjs", "export const total = 1\n\nDeno.test(function isOne() {})\n"),
    "commonjs-guarded": ("src/billing.js", "module.exports = { total: 1 }\n\nif (process.env.NODE_ENV === 'test') {\n  describe('total', () => {})\n}\n"),
    "go": ("billing.go", "package billing\n\nfunc TestTotal(t *testing.T) {\n}\n"),
    "c-doctest": ("src/billing.c", "int total(void) { return 1; }\n\nTEST_CASE(\"total\") {\n}\n"),
    "cpp-gtest": ("src/billing.cpp", "int total() { return 1; }\n\nTEST(Billing, Total) {\n}\n"),
    "csharp": ("src/Billing.cs", "class Billing {\n    [Fact]\n    public void Total() {}\n}\n"),
    "java": ("src/Billing.java", "class Billing {\n    @Test\n    void total() {}\n}\n"),
    "kotlin": ("src/Billing.kt", "class Billing {\n    @Test\n    fun total() {}\n}\n"),
    "swift": ("Sources/Billing.swift", "struct Billing {}\n\nfinal class BillingCase: XCTestCase {\n}\n"),
    "php": ("src/Billing.php", "<?php\nclass BillingCase extends TestCase {\n}\n"),
    "ruby": ("lib/billing.rb", "class Billing\nend\n\nclass BillingCase < Minitest::Test\nend\n"),
}
TEST_FILE_PATHS = {
    "python-function": "tests/test_billing.py",
    "python-testcase": "src/billing_test.py",
    "python-pytest-class": "tests/test_billing.py",
    "vitest-in-source": "src/__tests__/billing.ts",
    "vitest-with-multiline-export": "src/__tests__/billing.ts",
    "node-test": "src/billing.test.ts",
    "jest-globals": "src/__tests__/billing.tsx",
    "deno": "src/billing_test.mjs",
    "commonjs-guarded": "test/billing.js",
    "go": "billing_test.go",
    "c-doctest": "test/billing.c",
    "cpp-gtest": "src/billing_tests.cpp",
    "csharp": "src/BillingTests.cs",
    "java": "src/BillingTest.java",
    "kotlin": "src/BillingSpec.kt",
    "swift": "Tests/Billing.swift",
    "php": "tests/Billing.php",
    "ruby": "spec/billing_spec.rb",
}


@pytest.mark.parametrize("language", sorted(INLINE_TEST_SAMPLES))
def test_test_code_in_a_production_file_fails(repo: Path, language: str) -> None:
    path, content = INLINE_TEST_SAMPLES[language]
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(content, encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1, result.stdout
    assert f"{path}:" in result.stdout
    assert "inline-tests" in result.stdout


@pytest.mark.parametrize("language", sorted(INLINE_TEST_SAMPLES))
def test_the_same_code_in_a_test_file_passes(repo: Path, language: str) -> None:
    path = TEST_FILE_PATHS[language]
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(INLINE_TEST_SAMPLES[language][1], encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_production_code_that_only_looks_like_a_test_passes(repo: Path) -> None:
    (repo / "client.py").write_text(
        "class Client:\n    def test_connection(self):\n        return True\n", encoding="utf-8"
    )
    (repo / "runs.py").write_text(
        "class TestRun:\n    name: str\n\n    def run(self):\n        return self.name\n\n\n"
        "class TestMode(Enum):\n    QUICK = 1\n",
        encoding="utf-8",
    )
    (repo / "validate.ts").write_text(
        "export const ok = (v: string) => /^a/.test(v)\nconst latest = it.next()\n",
        encoding="utf-8",
    )
    (repo / "fixtures.ts").write_text(
        "import { test as base } from '@playwright/test'\n\nexport const test = base.extend({})\n",
        encoding="utf-8",
    )
    (repo / "dsl.rb").write_text("describe 'the dsl' do\nend\n", encoding="utf-8")
    (repo / "latest.go").write_text(
        "package x\n\nfunc TestMode() bool { return false }\n", encoding="utf-8"
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_file_matching_a_declared_test_file_pattern_passes(repo: Path) -> None:
    (repo / "checks").mkdir()
    (repo / "checks" / "billing.py").write_text(
        "def test_total():\n    assert True\n", encoding="utf-8"
    )
    git(repo, "add", ".")
    undeclared = run_check(repo)
    write_config(repo, {"test_files": ["checks/*"]})

    declared = run_check(repo)

    assert undeclared.returncode == 1
    assert declared.returncode == 0, declared.stdout


def test_a_file_turned_into_a_submodule_does_not_break_the_hook(worktree: Path) -> None:
    (worktree / "module.py").write_text("x = 1\n", encoding="utf-8")
    git(worktree, "add", "module.py")
    git(worktree, "commit", "--no-verify", "-qm", "feat: add module")
    git(worktree, "update-index", "--cacheinfo", f"160000,{'1' * 40},module.py")

    result = run_check(worktree, "--hook")

    assert result.returncode == 0, result.stdout + result.stderr


def test_a_crlf_test_class_with_a_comment_is_reported(worktree: Path) -> None:
    (worktree / "app.py").write_bytes(b"class TestA:  # c\r\n    def test_x(self): pass\r\n")
    git(worktree, "add", "app.py")

    result = run_check(worktree, "--hook")

    assert result.returncode == 1 and "app.py" in result.stdout, result.stdout + result.stderr


def test_a_file_name_that_is_not_utf8_does_not_break_the_hook(worktree: Path) -> None:
    Path(os.fsdecode(os.fsencode(worktree) + b"/caf\xe9.txt")).write_text("x", encoding="utf-8")
    git(worktree, "add", "-A")
    git(worktree, "commit", "--no-verify", "-qm", "feat: add fixture")

    result = run_check(worktree, "--hook")

    assert result.returncode == 0, result.stdout + result.stderr
