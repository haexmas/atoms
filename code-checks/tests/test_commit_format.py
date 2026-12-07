"""The ``commit-format`` rule: through ``--commit-msg``, ``--commits`` and the hook."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import git, run_check, write_lines
from test_code_checks_install import deliver_check_script, run_install

CONFIG = ".code-checks.json"


def enable(repo: Path) -> None:
    (repo / CONFIG).write_text(json.dumps({"conventional_commits": True}), encoding="utf-8")


def check_message(repo: Path, message: str):
    path = repo / "MESSAGE"
    path.write_text(message, encoding="utf-8")
    return run_check(repo, "--commit-msg", str(path))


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

    result = check_message(repo, "feat: add the importer\n")

    assert result.returncode == 2
    assert CONFIG in result.stderr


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


def test_commits_with_an_unknown_range_is_a_checker_error(repo: Path) -> None:
    result = run_check(repo, "--commits", "no-such-ref..HEAD")

    assert result.returncode == 2
    assert result.stderr.startswith("code-checks:")
