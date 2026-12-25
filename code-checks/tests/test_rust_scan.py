"""Where the Rust scan of the ``inline-tests`` rule starts and stops ignoring text.

Comments and literals are blanked before ``#[cfg(test)]`` is looked for; these
cases pin the edges of that masking.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest
from conftest import CHECK_SCRIPT, git, run_check

sys.path.insert(0, str(CHECK_SCRIPT.parent))
from rust_scan import rust_inline_tests  # noqa: E402

_TEST_MODULE = "#[cfg(test)]\nmod tests {\n}\n"


@pytest.mark.parametrize(
    "source",
    [
        "/* Example: #[cfg(test)] mod tests { } */\nfn production() {}\n",
        "/* outer /* inner */ #[cfg(test)] mod tests { } */\nfn production() {}\n",
        "// #[cfg(test)] mod tests {\nfn production() {}\n",
        "/// #[cfg(test)] mod tests { }\nfn production() {}\n",
        'let s = "#[cfg(test)] mod tests {";\n',
        'let s = "a \\" #[cfg(test)] mod tests {";\n',
        'let s = r#"#[cfg(test)] mod tests { "quoted" "#;\n',
        'let s = br##"#[cfg(test)] mod tests {"##;\n',
        "let c = '\"'; // #[cfg(test)] mod tests {\n",
    ],
)
def test_marker_in_a_comment_or_literal_is_ignored(source: str) -> None:
    assert rust_inline_tests(source.encode()) is None


@pytest.mark.parametrize(
    "source",
    [
        # A comment opener inside a literal must not hide the code after it.
        f'let s = "/*";\n{_TEST_MODULE}',
        f'let s = "//";\n{_TEST_MODULE}',
        f'let s = r#"/* "#;\n{_TEST_MODULE}',
        f"let c = '/'; let d = '*';\n{_TEST_MODULE}",
        # A lifetime is not a character literal.
        f"fn first<'a>(x: &'a str) -> &'a str {{ x }}\n{_TEST_MODULE}",
        f"let c = 'é';\n{_TEST_MODULE}",
        f"let c = '\\u{{1F600}}';\n{_TEST_MODULE}",
        f"/* done */\n{_TEST_MODULE}",
        "#[cfg(test)]\n#[allow(dead_code)]\n// only the tests build one\nfn helper() {}\n",
    ],
)
def test_marker_in_code_is_found(source: str) -> None:
    assert rust_inline_tests(source.encode()) is not None


def test_match_position_is_the_one_in_the_original_source() -> None:
    source = b'let s = "x";\n/* c */\n#[cfg(test)]\nmod tests {}\n'

    match = rust_inline_tests(source)

    assert match is not None
    assert source[match.start() : match.start() + 12] == b"#[cfg(test)]"


@pytest.mark.parametrize("unit", [b"/*", b"'", b'"', b"r#\"", b"#[cfg(any(test, ", b"#[cfg(all(a(b(", b"fn a<'a>(x: &'a str) { let s = \"x\"; } // c\n"])
def test_scan_time_stays_linear_on_hostile_input(unit: bytes) -> None:
    start = time.perf_counter()
    rust_inline_tests(unit * 100_000)

    assert time.perf_counter() - start < 2.0


def test_block_comment_example_in_a_production_file_passes(repo: Path) -> None:
    (repo / "lib.rs").write_text(
        "/* Example: #[cfg(test)] mod tests { } */\npub fn production() {}\n", encoding="utf-8"
    )
    git(repo, "add", ".")

    assert run_check(repo).returncode == 0


def test_test_module_after_a_literal_with_a_comment_opener_fails(repo: Path) -> None:
    (repo / "lib.rs").write_text(f'pub const OPEN: &str = "/*";\n\n{_TEST_MODULE}', encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "lib.rs:3: inline-tests" in result.stdout


@pytest.mark.parametrize("end", [b"", b")]", b"))]"])
def test_scan_time_stays_linear_in_the_arguments_of_a_cfg(end: bytes) -> None:
    start = time.perf_counter()
    rust_inline_tests(b"#[cfg(all(" + b"test," * 100_000 + end)
    assert time.perf_counter() - start < 5


def test_a_test_cfg_after_another_cfg_on_the_same_item_is_found() -> None:
    match = rust_inline_tests(b"#[cfg(unix)]\n#[cfg(test)]\nfn helper() {}\n")
    assert match is not None and match.start() == 13
