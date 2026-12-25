# Harness governance

Rules for a repository that takes its agent harness from spaex and plans its
features with Spec Kit: how external content gets in, who may change what
agents read, and how the constitution relates to specifications.

- Molecule id: `com.github.haexmas.atoms.harness-governance`
- Version: `1.1.0`
- Delivered atoms: six fragments under `atoms.behavior`.

| Fragment | Rule |
| -------- | ---- |
| `cross-repo-refs-pin-immutable-revisions` | A reference to an external harness repository pins a full commit SHA. |
| `external-sources-opt-in-per-project` | External harness content applies only where the project's own allowlist grants it. |
| `self-modifying-instructions-review-gated` | A change to anything agents read on later runs lands as a proposed diff that a human merges, or an agent at the operator's specific request. |
| `speckit-workflow-adherence` | The project's declared Spec Kit workflow is followed for every primary task. |
| `constitution-supersedes-spec-preferences` | Where a spec conflicts with a principle, the principle wins. |
| `constitution-enforcement-tooling` | `/speckit-analyze` checks against the constitution; future CI checks committed files. |

Since 1.1.0, `self-modifying-instructions-review-gated` lets an agent merge such
a change when the operator asks for the merge of that specific change;
`general-coding` 0.7.0 says the same for pull requests.

The fragments came out of [`spaex-constitution`](../spaex-constitution/) with
their text unchanged. Since 1.0.2 they name the files and commands of the
current spaex (`.spaex/manifest.json`, `spaex migrate decisions`) instead of
those of earlier versions, and `external-sources-opt-in-per-project` points to
`self-modifying-instructions-review-gated` instead of a numbered principle.

Since 1.0.1, `constitution-enforcement-tooling` no longer requires
`/speckit-plan` to check plans against the constitution:
`speckit-workflow-adherence` already says so, and `spaex analyze` reported
the two as duplicates in every consumer.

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
      "molecules": ["com.github.haexmas.atoms.harness-governance"]
    }
  ]
}
```

Then run `spaex install`.
