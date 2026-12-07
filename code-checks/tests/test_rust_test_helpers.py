"""``inline-tests`` for Rust items that exist only in test builds."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import git, run_check


@pytest.mark.parametrize(
    "item",
    [
        "fn helper() {}",
        "pub(crate) fn helper() {}",
        "pub async fn helper() {}",
        "pub(super) const fn helper() -> u8 { 1 }",
        'unsafe extern "C" fn helper() {}',
        "impl Thing {\n    fn for_tests() -> Self { Thing }\n}",
        "unsafe impl Send for Thing {}",
        "const LIMIT: usize = 3;",
        "pub(crate) static CALLS: AtomicUsize = AtomicUsize::new(0);",
        "struct Fake;",
        "pub enum Outcome { Done }",
        "type Sink = Vec<String>;",
        "trait Probe {}",
        "#[allow(dead_code)]\n// only the tests build one\nfn helper() {}",
    ],
)
def test_rust_test_only_item_in_production_file_fails(repo: Path, item: str) -> None:
    (repo / "lib.rs").write_text(f"pub struct Thing;\n\n#[cfg(test)]\n{item}\n", encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "lib.rs:3: inline-tests" in result.stdout


def test_rust_test_only_method_inside_an_impl_fails(repo: Path) -> None:
    (repo / "lib.rs").write_text(
        "pub struct Thing;\n\nimpl Thing {\n    #[cfg(test)]\n"
        "    pub(crate) fn for_tests() -> Self {\n        Thing\n    }\n}\n",
        encoding="utf-8",
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 1
    assert "lib.rs:4: inline-tests" in result.stdout


@pytest.mark.parametrize(
    "source",
    [
        # The intended forms: a declaration, and an import for it.
        "#[cfg(test)]\nmod tests;\n",
        '#[cfg(test)]\n#[path = "thing_test_support.rs"]\npub(crate) mod test_support;\n',
        "#[cfg(test)]\npub(crate) use test_support::fake;\n",
        # Production code that is merely left out of, or switched in, test builds.
        "#[cfg(not(test))]\nfn real_clock() {}\n",
        "pub struct Thing {\n    #[cfg(test)]\n    constant_seed: u64,\n}\n",
        "fn run() {\n    #[cfg(test)]\n    let implicit = 1;\n}\n",
    ],
)
def test_rust_production_file_without_test_only_items_passes(repo: Path, source: str) -> None:
    (repo / "lib.rs").write_text(source, encoding="utf-8")
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout


def test_rust_test_only_item_in_a_test_file_passes(repo: Path) -> None:
    (repo / "thing_test_support.rs").write_text(
        "#[cfg(test)]\npub(crate) fn fake() {}\n", encoding="utf-8"
    )
    git(repo, "add", ".")

    result = run_check(repo)

    assert result.returncode == 0, result.stdout
