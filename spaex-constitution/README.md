# `spaex-constitution`

The part of spaex's constitution that governs the spaex project itself: how
the constitution is amended and versioned, how spaex identifies a project, and
in which order its features are built. Only the spaex repository and this
publisher repository have a reason to adopt it.

- Molecule id: `com.github.haexmas.atoms.spaex-constitution`
- Version: `4.0.0`
- Delivered atoms: five fragments under `atoms.behavior`.

| Fragment | Rule |
| -------- | ---- |
| `amendment-procedure-requires-single-commit` | An amendment updates the text and its version in one commit. |
| `amendment-mirrors-fragment-in-same-commit` | An amended principle and its fragment change together. |
| `version-bump-rules-follow-semver` | An amendment's version bump follows semantic versioning. |
| `device-independent-project-identity` | A project is identified by its remote URL or an id file, never by a path. |
| `phasing-discipline` | A feature is not built before its phase's prerequisites are in daily use. |

## What moved out in 4.0.0

Until 3.0.0 this molecule also carried twelve rules that are not about the
spaex project, so every repository that wanted "no secrets in git" also got
spaex's amendment procedure. They now live in three molecules, with their
text unchanged:

| Molecule | For | Fragments |
| -------- | --- | --------- |
| [`repo-safety`](../repo-safety/) | any repository | `no-secrets-in-git`, `no-local-absolute-paths`, `no-concealment-in-agent-output` |
| [`git-workflow`](../git-workflow/) | a repository with typed commits and unsquashed pull requests | `conventional-commit-messages`, `pr-required-for-main`, `merge-strategy-no-squash` |
| [`harness-governance`](../harness-governance/) | a repository that uses spaex and Spec Kit | `cross-repo-refs-pin-immutable-revisions`, `external-sources-opt-in-per-project`, `self-modifying-instructions-review-gated`, `speckit-workflow-adherence`, `constitution-supersedes-spec-preferences`, `constitution-enforcement-tooling` |

**Migrating a consumer.** A repository that pinned 3.0.0 keeps all seventeen
rules until it moves its pin. When it does, it adopts the molecules above
that fit it and, unless it is the spaex repository, drops this one. A
repository that only moves the pin silently loses twelve rules.

In the composed constitution a moved rule changes its source label, for
example from `…spaex-constitution/no-secrets-in-git` to
`…repo-safety/no-secrets-in-git`.

## Amending

A rule in any of the four molecules is amended in its fragment file, together
with the molecule's version, in one commit. See ADR 0014, 0015 and 0016 in the
spaex repository for how the fragments came to live here.
