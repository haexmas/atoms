# Git workflow

Three rules for a repository whose history feeds changelog and version
tooling: typed commit messages, pull requests for everything on `main`, and
no squash merges.

- Molecule id: `com.github.haexmas.atoms.git-workflow`
- Version: `1.0.0`
- Delivered atoms: three fragments under `atoms.behavior`.

| Fragment | Rule |
| -------- | ---- |
| `conventional-commit-messages` | Every commit message follows Conventional Commits v1.0.0. |
| `pr-required-for-main` | All work lands on `main` through a pull request. |
| `merge-strategy-no-squash` | A pull request is merged by rebase or merge commit, never squashed. |

This is a workflow choice, not a safety rule: a team that squashes its pull
requests does not adopt this molecule. The fragments came out of
[`spaex-constitution`](../spaex-constitution/) with their text unchanged.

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
