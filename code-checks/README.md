# Code checks

Four rules from [`general-coding`](../general-coding/) and one from
[`git-workflow`](../git-workflow/) as a check that fails, instead of prose an
agent has to remember. A failing check reaches the agent
inside its own loop, at the commit it is about to make.

- Molecule id: `com.github.haexmas.atoms.code-checks`
- Version: `0.4.10`
- Delivered atoms: `.code-checks/check.py`, `.code-checks/commit_msg.py`, `.code-checks/python_scan.py` and `.code-checks/rust_scan.py`
  (exclusive atoms, standard-library Python 3) and an `install_hook` that writes Git's `pre-commit` and
  `commit-msg` hooks.

## Rules

| Rule           | Fails when                                                                                      |
| -------------- | ----------------------------------------------------------------------------------------------- |
| `max-lines`    | a tracked, hand-maintained source file has more than 500 lines                                  |
| `inline-tests` | a production file contains test code (see the table below)                                      |
| `worktree`     | a commit is made in the primary checkout instead of a linked worktree (`pre-commit` only)       |
| `agent-attribution` | a commit message names an agent as co-author or says an agent generated it (`commit-msg` and `--commits`) |
| `commit-format` | the header of a commit message is not a Conventional Commits header (`commit-msg` and `--commits`; off unless the repository turns it on) |

`max-lines` looks at code files by extension (`.rs`, `.py`, `.go`, `.ts`,
`.vue`, `.css`, `.html`, …; see `SOURCE_SUFFIXES` in the script), test files
included. Markdown, JSON, YAML and lock files are not source.
Spec Kit's files under `.specify/` are skipped without configuration: `specify`
writes them and rewrites them on every upgrade.

`inline-tests` looks for the marker each language's test tooling uses, in
every file that is not a test file:

| Language              | Marker in a production file                                                      |
| --------------------- | -------------------------------------------------------------------------------- |
| Rust                  | `#[cfg(test)] mod x { … }` with a body, or a `#[cfg(test)]` function, `impl`, constant, static or type; `#[cfg(all(test, …))]` with `test` as one of its own arguments and `#[cfg(any(test, feature = "…"))]` of `test` and features named for tests only (`test`, `e2e`, `eval`, `mock`, `fixture`, `fuzz` or `bench` as a word of the name) count the same, while `#[cfg(any(target_os = "linux", test))]` and `#[cfg(any(feature = "std", test))]` (production code tests also build), `not(test)` and a `test` nested deeper do not; the declaration `mod x;` is the intended form, and a `#[cfg(test)] use` passes; comments (nested block comments too) and string, raw-string and character literals are ignored |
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

In Python files the rule reads the code with the tokenizer of the `python3` that runs
the check, so comments and string literals never count. Where that tokenizer cannot
read on, the rest of the file stays visible. A `python3` older than 3.12 does not know
the f-string syntax of 3.12 and may misread a project that uses it.

`agent-attribution` enforces `general-coding`'s rule that agents leave no
reference to themselves. It reads everything Git may keep of the commit message: text below a scissors
line is left out only when it is the diff of an edited `git commit -v` or an edited
message is cleaned with `commit.cleanup=scissors`, and comment lines only with
`commit.cleanup=strip`. Where the hook cannot tell whether Git drops a line, it reports
it: notes left below the scissors line of a `git commit -v` after deleting the diff,
and `git commit --edit` with `GIT_EDITOR=:`. For
the same reason `commit-format` reports a leading comment line with `git commit --cleanup=strip -m`
(the hook does not see the option) and with `core.commentChar=auto` once the editor has removed Git's
template. It rejects a `Co-authored-by` trailer that names an agent
(Claude, Copilot, Codex, Gemini, Cursor, Devin, Aider, …) and a "generated
with/by" line that names one. A human co-author passes. Pull request
descriptions and messages written on GitHub's web interface never reach a
local hook.

`commit-format` enforces `git-workflow`'s Conventional Commits rule and is
off until `.code-checks.json` says `"conventional_commits": true`, because a
repository can adopt this molecule without `git-workflow`. The header is the
first line Git keeps: `<type>(<scope>)!: <description>`, scope and `!`
optional, with one of the types `feat`, `fix`, `chore`, `docs`, `refactor`,
`test`, `perf`, `build`, `ci`, `style`, `revert`. A merge commit is checked
like any other, so Git's and GitHub's generated `Merge …` subjects fail, and
so does Git's `Revert "…"`. The hook lets `fixup!`, `squash!` and `amend!`
commits through, since `git rebase --autosquash` folds them away; `--commits`
does not, because one that reaches a pull request was not folded.

## Running it

```text
python3 .code-checks/check.py              # every tracked file; use this in CI
python3 .code-checks/check.py --hook       # staged files plus `worktree`; what pre-commit runs
python3 .code-checks/check.py --baseline   # accept today's violations (see below)
python3 .code-checks/check.py --commit-msg FILE   # the message; what commit-msg runs
python3 .code-checks/check.py --commits RANGE     # the messages of a range; use this in CI
```

`--commits` takes what `git rev-list` takes and checks every commit in it,
merge commits included. In a pull request, give it the commits the pull
request adds, and fetch the history they need. On GitHub Actions:

```yaml
- uses: actions/checkout@v5
  with:
    fetch-depth: 0
- run: >-
    python3 .code-checks/check.py --commits
    "${{ github.event.pull_request.base.sha }}..${{ github.event.pull_request.head.sha }}"
```

Do not use `HEAD` there: the checkout of a pull request is a merge commit
GitHub made for the run, with a subject no rule allows. Commits older than
the range are never read, so history from before the rule needs no exception.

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
  "conventional_commits": true,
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
deleted) is itself a finding of the full run. An unedited baseline therefore
only shrinks. The check reads `.code-checks.json` from the same checkout as the
files, so a change that raises an entry passes it, in CI too: review has to
refuse such a diff. `--baseline` is the operator's command: an agent that runs it to make
a finding disappear has not fixed anything, and the change shows up in the
diff of `.code-checks.json`.

## Removing

`spaex remove` deletes the files under `.code-checks/`. It cannot undo the
hooks: delete `pre-commit` and `commit-msg` from the directory
`git rev-parse --git-path hooks` prints.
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
