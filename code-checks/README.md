# Code checks

Four rules from [`general-coding`](../general-coding/) as a check that fails,
instead of prose an agent has to remember. A failing check reaches the agent
inside its own loop, at the commit it is about to make.

- Molecule id: `com.github.haexmas.atoms.code-checks`
- Version: `0.3.1`
- Delivered atoms: `.code-checks/check.py` (exclusive atom, standard-library
  Python 3) and an `install_hook` that writes Git's `pre-commit` and
  `commit-msg` hooks.

## Rules

| Rule           | Fails when                                                                                      |
| -------------- | ----------------------------------------------------------------------------------------------- |
| `max-lines`    | a tracked, hand-maintained source file has more than 500 lines                                  |
| `inline-tests` | a production file contains test code (see the table below)                                      |
| `worktree`     | a commit is made in the primary checkout instead of a linked worktree (`pre-commit` only)       |
| `agent-attribution` | a commit message names an agent as co-author or says an agent generated it (`commit-msg` only) |

`max-lines` looks at code files by extension (`.rs`, `.py`, `.go`, `.ts`,
`.vue`, `.css`, `.html`, …; see `SOURCE_SUFFIXES` in the script), test files
included. Markdown, JSON, YAML and lock files are not source.
Spec Kit's files under `.specify/` are skipped without configuration: `specify`
writes them and rewrites them on every upgrade.

`inline-tests` looks for the marker each language's test tooling uses, in
every file that is not a test file:

| Language              | Marker in a production file                                                      |
| --------------------- | -------------------------------------------------------------------------------- |
| Rust                  | `#[cfg(test)] mod x { … }` with a body; the declaration `mod x;` is the intended form |
| Python                | a module-level `def test_…`, a `TestCase` subclass, or a `Test…` class with `test_…` methods |
| C, C++                | `TEST`, `TEST_F`, `TEST_P`, `TEST_CASE`, `SCENARIO`, `BOOST_AUTO_TEST_CASE`, …   |
| JavaScript, TypeScript | a test definition (`describe`/`it`/`test('…')`, `Deno.test(…)`) in a module that also exports something; `import.meta.vitest`. Markers inside strings, regex literals and comments do not count |
| Go                    | `func TestX(t *testing.T)` outside `_test.go`                                    |
| C#                    | `[Test]`, `[TestMethod]`, `[TestCase]`, `[Fact]`, `[Theory]`                     |
| Java, Kotlin          | `@Test`, `@ParameterizedTest`                                                    |
| Swift, PHP, Ruby      | a subclass of `XCTestCase` / `TestCase` / `Minitest::Test`, Swift's `@Test`      |

A test file is one inside a `test`, `tests`, `__tests__`, `spec` or `e2e`
directory, or with `test`, `tests` or `spec` as a part of its name
(`test_x.py`, `x.test.ts`, `x_tests.rs`, `XTest.java`). A repository with its
own convention declares it under `test_files`.

JavaScript has no file naming every runner shares: `scripts/check-x.ts` run by
`node --test` is a test file. So the rule does not go by the framework (Jest,
Mocha, Vitest, `node:test`, `bun:test`, Deno and Playwright all define tests
with the same calls) but by what the module is: one that defines tests and
exports nothing is a test file, whatever its name; one that defines tests and
also exports something is production code with tests in it.

`agent-attribution` enforces `general-coding`'s rule that agents leave no
reference to themselves. It reads the commit message above the `git commit -v`
scissors line and rejects a `Co-authored-by` trailer that names an agent
(Claude, Copilot, Codex, Gemini, Cursor, Devin, Aider, …) and a "generated
with/by" line that names one. A human co-author passes. Pull request
descriptions and messages written on GitHub's web interface never reach a
local hook.

## Running it

```text
python3 .code-checks/check.py              # every tracked file; use this in CI
python3 .code-checks/check.py --hook       # staged files plus `worktree`; what pre-commit runs
python3 .code-checks/check.py --baseline   # accept today's violations (see below)
python3 .code-checks/check.py --commit-msg FILE   # the message; what commit-msg runs
```

Exit code 0 is clean, 1 means findings, 2 means the check itself could not run
(no git repository, unreadable `.code-checks.json`).

The installer writes the hook to each existing worktree's effective hooks
directory. Run `spaex install` again after creating another worktree. The hook
does nothing on a branch that does not have `.code-checks/check.py` yet, and it
skips with a warning when `python3` is not on `PATH`. `git commit --no-verify`
bypasses it once, for example for the adoption commit itself. Add the full run to CI:
the hook is local and can be bypassed, CI cannot.

## Adopting in a repository that already has violations

`.code-checks.json` at the repository root belongs to the repository, not to
this molecule; spaex never writes it.

```json
{
  "exclude": ["src-tauri/gen/*", "*.d.ts"],
  "test_files": ["scripts/check-*.py"],
  "baseline": {
    "max-lines": { "src/legacy.rs": 812 },
    "inline-tests": ["src/lib.rs"]
  }
}
```

1. List generated and vendored files under `exclude`, and test files the
   built-in convention misses under `test_files`. Patterns are shell-style and
   matched against the repo-relative path; `*` also crosses `/`.
2. Run `python3 .code-checks/check.py --baseline` once. It records every
   remaining violation and keeps the rest of the file.
3. Commit `.code-checks.json`.

From then on a new file must obey the rules, a baselined file may shrink but
not grow, and an entry that is no longer needed (the file was split, moved or
deleted) is itself a finding of the full run. The baseline therefore only
shrinks. `--baseline` is the operator's command: an agent that runs it to make
a finding disappear has not fixed anything, and the change shows up in the
diff of `.code-checks.json`.

## Removing

`spaex remove` deletes `.code-checks/check.py`. It cannot undo the hook: delete
`pre-commit` from the directory `git rev-parse --git-path hooks` prints.
`.code-checks.json` stays, because it is the repository's own file.

## Adopting

Add the molecule to a consumer's `.spaex/manifest.json` and pin the full
commit SHA of this publisher repository:

```json
{
  "spaex_version": "4",
  "compounds": [
    {
      "source": "https://github.com/haexmas/atoms",
      "revision": "<full-40-char-sha>",
      "molecules": ["com.github.haexmas.atoms.code-checks"]
    }
  ]
}
```

Then run `spaex install`.
