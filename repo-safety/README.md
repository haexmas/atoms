# Repository safety

Three rules about what must never end up in a repository or in an agent's
output. They hold in any repository, whatever its workflow.

- Molecule id: `com.github.haexmas.atoms.repo-safety`
- Version: `1.0.0`
- Delivered atoms: three fragments under `atoms.behavior`.

| Fragment | Rule |
| -------- | ---- |
| `no-secrets-in-git` | No key material in git, in any form, anywhere in the history. |
| `no-local-absolute-paths` | Nothing committed assumes one machine's or one OS's layout. |
| `no-concealment-in-agent-output` | An agent never tells a reader to hide something from the operator. |

The fragments came out of [`spaex-constitution`](../spaex-constitution/) with
their text unchanged, so that a repository can take these rules without
taking the spaex project's own governance.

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
      "molecules": ["com.github.haexmas.atoms.repo-safety"]
    }
  ]
}
```

Then run `spaex install`.
