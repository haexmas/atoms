"""The ``commit-format`` rule: through ``--commit-msg``, ``--commits`` and the hook."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import git, run_check, write_lines
from test_code_checks_install import deliver_check_script, run_install

CONFIG = ".code-checks.json"


def configure(repo: Path, enabled: bool) -> None:
    (repo / CONFIG).write_text(
        json.dumps({"conventional_commits": enabled}), encoding="utf-8"
    )
    git(repo, "add", CONFIG)


def enable(repo: Path) -> None:
    configure(repo, True)


def check_message(repo: Path, message: str):
    path = repo / "MESSAGE"
    path.write_text(message, encoding="utf-8")
    return run_check(repo, "--commit-msg", str(path))


def set_git_config(repo: Path, key: str, value: str) -> None:
    git(repo, "config", key, value)


def commit(repo: Path, message: str) -> None:
    git(repo, "commit", "-q", "--allow-empty", "-m", message)


@pytest.mark.parametrize(
    "message",
    [
        "feat: add the importer\n",
        "fix(sync): keep the cursor\n\nA body.\n",
        "refactor(files/open-with)!: drop the fallback\n\nBREAKING CHANGE: no fallback.\n",
        "chore(deps): bump serde to 1.0.200\n",
        "# a template comment\n\ndocs: explain the baseline\n",
        "fixup! feat: add the importer\n",
        "squash! feat: add the importer\n",
    ],
)
def test_conventional_header_passes(repo: Path, message: str) -> None:
    enable(repo)

    result = check_message(repo, message)

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    "message",
    [
        "Add the importer\n",
        "feature: add the importer\n",
        "Feat: add the importer\n",
        "feat:add the importer\n",
        "feat(): add the importer\n",
        "feat: \n",
        "break: remove the importer\n",
        "Merge pull request #12 from someone/topic\n",
        "Merge branch 'main' into topic\n",
        'Revert "feat: add the importer"\n',
        "\n\n",
    ],
)
def test_other_header_fails(repo: Path, message: str) -> None:
    enable(repo)

    result = check_message(repo, message)

    assert result.returncode == 1
    assert "commit-format" in result.stdout


def test_header_is_not_checked_without_the_setting(repo: Path) -> None:
    result = check_message(repo, "Add the importer\n")

    assert result.returncode == 0, result.stdout


def test_setting_that_is_no_boolean_is_a_checker_error(repo: Path) -> None:
    (repo / CONFIG).write_text(json.dumps({"conventional_commits": "yes"}), encoding="utf-8")
    git(repo, "add", CONFIG)

    result = check_message(repo, "feat: add the importer\n")

    assert result.returncode == 2
    assert CONFIG in result.stderr


def test_commit_msg_uses_the_staged_configuration(repo: Path) -> None:
    configure(repo, False)
    (repo / CONFIG).write_text(json.dumps({"conventional_commits": True}), encoding="utf-8")

    unstaged_enabled = check_message(repo, "not conventional\n")

    assert unstaged_enabled.returncode == 0, unstaged_enabled.stdout

    configure(repo, True)
    (repo / CONFIG).write_text(json.dumps({"conventional_commits": False}), encoding="utf-8")

    staged_enabled = check_message(repo, "not conventional\n")

    assert staged_enabled.returncode == 1
    assert "commit-format" in staged_enabled.stdout


def test_commit_with_another_header_is_rejected_by_the_hook(repo: Path, worktree: Path) -> None:
    run_install(repo)
    deliver_check_script(worktree)
    enable(worktree)
    write_lines(worktree / "small.py", 10)
    git(worktree, "add", ".")

    rejected = git(worktree, "commit", "-m", "small file", check=False)
    accepted = git(worktree, "commit", "-m", "feat: add a small file", check=False)

    assert rejected.returncode != 0
    assert "commit-format" in rejected.stdout + rejected.stderr
    assert accepted.returncode == 0, accepted.stdout + accepted.stderr


def test_commits_reports_each_commit_of_the_range(repo: Path) -> None:
    enable(repo)
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    commit(repo, "feat: first")
    commit(repo, "second without a type")
    bad = git(repo, "rev-parse", "HEAD").stdout.strip()
    commit(repo, "fix: third\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
    attributed = git(repo, "rev-parse", "HEAD").stdout.strip()

    result = run_check(repo, "--commits", f"{base}..HEAD")

    assert result.returncode == 1
    assert all(
        line.startswith((bad[:9], attributed[:9])) for line in result.stdout.splitlines()
    )
    assert f"{bad[:9]}: commit-format: 'second without a type'" in result.stdout
    assert f"{attributed[:9]}: agent-attribution" in result.stdout


def test_commits_before_the_range_are_not_checked(repo: Path) -> None:
    enable(repo)  # the fixture's first commit is plainly called "init"
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    commit(repo, "feat: first")

    result = run_check(repo, "--commits", f"{base}..HEAD")

    assert result.returncode == 0, result.stdout


def test_commits_checks_merge_commits(repo: Path) -> None:
    enable(repo)
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    git(repo, "checkout", "-q", "-b", "topic")
    commit(repo, "feat: on the topic branch")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "topic", "-m", "Merge branch 'topic'")

    result = run_check(repo, "--commits", f"{base}..HEAD")

    assert result.returncode == 1
    assert "commit-format: 'Merge branch 'topic''" in result.stdout


def test_commits_rejects_a_fixup_that_was_not_folded_in(repo: Path) -> None:
    enable(repo)
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    commit(repo, "fixup! feat: first")

    result = run_check(repo, "--commits", f"{base}..HEAD")

    assert result.returncode == 1
    assert "commit-format" in result.stdout


def test_commits_checks_the_stored_first_line_even_a_comment_line(repo: Path) -> None:
    enable(repo)
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    # `git commit -m` keeps a `#` line, so it is the header that lands.
    git(repo, "commit", "-q", "--allow-empty", "-m", "# release notes", "-m", "fix: the parser")

    result = run_check(repo, "--commits", f"{base}..HEAD")

    assert result.returncode == 1, result.stdout
    assert "commit-format: '# release notes'" in result.stdout


def test_commits_checks_a_trailer_below_a_stored_scissors_line(repo: Path) -> None:
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    git(
        repo,
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "fix: a thing",
        "-m",
        "# ------------------------ >8 ------------------------",
        "-m",
        "Co-Authored-By: Claude <noreply@anthropic.com>",
    )
    assert "Co-Authored-By" in git(repo, "log", "-1", "--format=%B").stdout

    result = run_check(repo, "--commits", f"{base}..HEAD")

    assert result.returncode == 1, result.stdout
    assert "agent-attribution" in result.stdout


def test_commit_msg_skips_comment_lines_of_the_configured_comment_char(repo: Path) -> None:
    enable(repo)
    set_git_config(repo, "core.commentChar", ";")

    result = check_message(repo, "; editor comment\n\nfeat: x\n")

    assert result.returncode == 0, result.stdout


def test_commit_msg_keeps_a_hash_line_when_the_comment_char_is_another(repo: Path) -> None:
    enable(repo)
    set_git_config(repo, "core.commentChar", ";")

    result = check_message(repo, "# release notes\n\nfeat: x\n")

    assert result.returncode == 1, result.stdout
    assert "commit-format: '# release notes'" in result.stdout


@pytest.mark.parametrize("cleanup", ["strip", "whitespace", "verbatim"])
def test_commit_msg_skips_verbose_diff_for_all_cleanup_modes(
    repo: Path, cleanup: str
) -> None:
    set_git_config(repo, "commit.cleanup", cleanup)
    message = (
        "fix: a thing\n# ------------------------ >8 ------------------------\n"
        "diff --git a/file b/file\n"
        "Co-Authored-By: Claude <noreply@anthropic.com>\n"
    )

    result = check_message(repo, message)

    assert result.returncode == 0, result.stdout


def test_commit_msg_cuts_below_the_scissors_line_with_scissors_cleanup(repo: Path) -> None:
    set_git_config(repo, "commit.cleanup", "scissors")
    message = (
        "fix: a thing\n# ------------------------ >8 ------------------------\n"
        "Co-Authored-By: Claude <noreply@anthropic.com>\n"
    )

    result = check_message(repo, message)

    assert result.returncode == 0, result.stdout


def test_commit_msg_recognizes_a_multi_character_comment_string(repo: Path) -> None:
    set_git_config(repo, "core.commentString", "//")
    set_git_config(repo, "commit.cleanup", "scissors")
    message = (
        "fix: a thing\n// ------------------------ >8 ------------------------\n"
        "Co-Authored-By: Claude <noreply@anthropic.com>\n"
    )

    result = check_message(repo, message)

    assert result.returncode == 0, result.stdout


def test_commit_msg_keeps_attribution_below_a_nonmatching_scissors_prefix(repo: Path) -> None:
    set_git_config(repo, "core.commentChar", ";")
    set_git_config(repo, "commit.cleanup", "scissors")
    message = (
        "fix: a thing\n# ------------------------ >8 ------------------------\n"
        "Co-Authored-By: Claude <noreply@anthropic.com>\n"
    )

    result = check_message(repo, message)

    assert result.returncode == 1, result.stdout
    assert "agent-attribution" in result.stdout


def test_commits_with_an_unknown_range_is_a_checker_error(repo: Path) -> None:
    result = run_check(repo, "--commits", "no-such-ref..HEAD")

    assert result.returncode == 2
    assert result.stderr.startswith("code-checks:")
