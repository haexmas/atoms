# Review comment labels

How a posted review comment reads: a label and a weight in front, the whole
point in the first line, evidence below it only when there is some. An optional
companion of [`review-discipline`](../review-discipline/), which decides *what*
a review reports; this molecule decides how each finding is worded when it is
posted. Adopt it alone or with `review-discipline`.

- Molecule id: `com.github.haexmas.atoms.review-comment-labels`
- Version: `0.1.5`
- Delivered atoms: two fragments under `atoms.behavior`.

| Fragment | Rule |
| -------- | ---- |
| `review-comment-label` | A comment opens with a Conventional Comments label and a `(blocking)` / `(non-blocking)` decoration, then one line with the whole point; blocking is advice, not a gate. |
| `review-comment-answer-first` | The conclusion comes first; evidence goes into at most one collapsible, and only when a finding has real evidence. |

## With review-discipline

`review-discipline` gives every finding a severity from 1 to 5. This molecule
maps it to the posted label:

| Severity | Label and decoration |
| -------- | -------------------- |
| 1, 2 | `issue (blocking)`, unless the reviewer explains why it is non-blocking |
| 3 | `issue (non-blocking)` |
| 4 | `nitpick (non-blocking)` |
| 5 | `suggestion (non-blocking)` |

A finding worded as a lead (confidence 7 or 8) may be a `question`. "Blocking"
stays what `review-discipline` says it is: the reviewer's advice, never a gate.
`review-discipline` reports problems only, so the list has no `praise` label and
`note` and `thought` are not a way to say something nice.

Example of a posted finding with evidence:

````markdown
**issue (blocking):** `acquireLock` is not atomic, so two processes can both take the lock; create the file with `O_CREAT | O_EXCL`.

<details>
<summary>Repro and fix</summary>

- 200 parallel `acquireLock` calls in a loop take the lock twice about 3% of the time.
- `O_CREAT | O_EXCL` makes the check and the create one operation.

</details>
````

## Adopting

Add the molecule to a consumer's `.spaex/manifest.json` and pin the full
commit SHA of this publisher repository:

```json
{
  "spaex_version": "4",
  "identity": "com.example.my-project",
  "compounds": [
    {
      "source": "https://github.com/haexmas/atoms",
      "revision": "<full-40-char-sha>",
      "molecules": ["com.github.haexmas.atoms.review-comment-labels"]
    }
  ]
}
```

Then run `spaex install`.

## Evals

[`evals/review-comment-labels.evals.json`](evals/review-comment-labels.evals.json)
holds seven questions with expected behavior, in the `skill-creator` suite
format (`prompt`, `expected_output`, `expectations`, `weight`). They cover the
label and decoration for each severity, a lead, a finding with evidence, three
findings at once and a request for praise. They are meant to run with both
molecules adopted, since the severity mapping belongs to `review-discipline`.
Any harness that reads the format can run them; the tests only check that the
file is well formed. The answers of a small model vary from run to run, so read
a single score as a signal and not as a gate.

## Provenance

The labels and decorations are those of the
[Conventional Comments](https://conventionalcomments.org) convention. The
answer-first shape is the "bottom line up front" idea; the rest is written for
this publisher.
