"""``inline-tests`` for Rust items that exist only in test builds."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from conftest import git, run_check

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".code-checks"))
import rust_scan  # noqa: E402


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


@pytest.mark.parametrize(
    "cfg",
    [
        'any(test, feature = "e2e")',
        'any(feature = "e2e", test)',
        "all(test, unix)",
        'all(unix, test, not(feature = "slow"))',
        'any(\n    test,\n    feature = "e2e",\n)',
        'any(feature = "e2e", test, feature = "eval")',
        "all(any(unix, windows), test)",
        'any(test, feature = "test-support")',
        'any(test, feature = "__internal_testing", feature = "everyday-eval")',
    ],
)
@pytest.mark.parametrize(
    "item",
    [
        "mod script {\n    pub fn run() {}\n}",
        "pub(crate) fn helper() {}",
        "impl Thing {\n    fn for_tests() -> Self { Thing }\n}",
        "const LIMIT: usize = 3;",
        "static CALLS: u8 = 0;",
        "struct Fake;",
        "enum Outcome { Done }",
        "union Bits { a: u8 }",
        "type Sink = Vec<String>;",
        "trait Probe {}",
    ],
)
def test_rust_item_gated_on_test_among_other_cfgs_fails(repo: Path, cfg: str, item: str) -> None:
    (repo / "lib.rs").write_text(f"pub struct Thing;\n\n#[cfg({cfg})]\n{item}\n", encoding="utf-8")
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
        # `test` among other predicates: declared, negated, nested or not `test` at all.
        '#[cfg(any(test, feature = "e2e"))]\nmod script;\n',
        '#[cfg(all(test, unix))]\npub(crate) mod script;\n',
        '#[cfg(any(test, feature = "e2e"))]\npub use script::Script;\n',
        '#[cfg(any(not(test), feature = "e2e"))]\nfn real_clock() {}\n',
        '#[cfg(all(not(test), unix))]\nfn real_clock() {}\n',
        '#[cfg(any(feature = "test", unix))]\nfn helper() {}\n',
        "#[cfg(any(test_utils, unix))]\nfn helper() {}\n",
        "#[cfg(all(unix, testing))]\nfn helper() {}\n",
        '#[cfg(feature = "test")]\nfn helper() {}\n',
        "#[cfg(any(unix, all(test, windows)))]\nfn helper() {}\n",
        # Production code for a platform that tests build everywhere.
        '#[cfg(any(target_os = "linux", target_os = "android", test))]\nfn parse() {}\n',
        "#[cfg(any(windows, test))]\nfn split() {}\n",
        '#[cfg(any(test, feature = "e2e", unix))]\nfn helper() {}\n',
        # A feature that ships, also next to one for tests; `latest` only contains `test`.
        '#[cfg(any(feature = "std", test))]\nimpl Error for Thing {}\n',
        '#[cfg(any(test, feature = "embed-migrations"))]\npub static MIGRATOR: u8 = 0;\n',
        '#[cfg(any(test, feature = "e2e", feature = "alloc"))]\nfn helper() {}\n',
        '#[cfg(any(test, feature = "latest"))]\nfn helper() {}\n',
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


@pytest.mark.parametrize(
    "feature",
    ['/* "e2e" */ "std"', '"std" /* not "test" */', '"std" // "mock"\n'],
)
def test_a_comment_in_cfg_names_no_test_feature(feature):
    source = f"#[cfg(any(test, feature = {feature}))]\nfn helper() {{}}\n"
    assert rust_scan.rust_inline_tests(source.encode()) is None
