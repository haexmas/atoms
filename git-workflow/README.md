# Git workflow

Rules for a repository whose history feeds changelog and version tooling:
typed commit messages, a branch-protected `main`, and no squash merges. A
fourth rule keeps an agent moving when several GitHub accounts are
logged in and the active one lacks the permission, while keeping the task's
authorization unchanged.

- Molecule id: `com.github.haexmas.atoms.git-workflow`
- Version: `1.1.1`
- Delivered atoms: four fragments under `atoms.behavior`.

| Fragment | Rule |
| -------- | ---- |
| `conventional-commit-messages` | Every commit message follows Conventional Commits v1.0.0. |
| `pr-required-for-main` | `main` is branch-protected; a rejected push means open a pull request. The pull-request rule itself lives in `general-coding`. |
| `merge-strategy-no-squash` | A pull request is merged by rebase or merge commit, never squashed. |
| `switch-github-account-on-permission-failure` | For an already-authorized operation, the agent switches to another logged-in GitHub account by itself, preferring a per-command token. |

This is a workflow choice, not a safety rule: a team that squashes its pull
requests does not adopt this molecule. The conventional-commit and
merge-strategy fragments came out of [`spaex-constitution`](../spaex-constitution/)
with their text unchanged. The PR fragment retains the branch-protection rule;
the pull-request requirement itself lives in `general-coding`.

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
      "molecules": ["com.github.haexmas.atoms.git-workflow"]
    }
  ]
}
```

Then run `spaex install`.
