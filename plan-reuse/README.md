# Reuse before planning

Makes every Spec Kit plan name the existing code a feature reuses, extends or
adds, before the plan is written. Agents tend to write new code where
something close already exists; asked one function at a time during
implementation, the question "is there one already?" is asked dozens of times
and mostly answered with something new. Here it is asked once per feature,
before any code exists, and the operator sees the answer.

- Molecule id: `com.github.haexmas.atoms.plan-reuse`
- Version: `0.3.0`
- Delivered atoms: none. An `install_hook` adds the Spec Kit extension `reuse`
  from [`extension/`](extension/).
- Requires: the [`speckit`](../speckit/) molecule, adopted first.
- Agents: the hook registers the extension for every installed Spec Kit
  integration. Spec Kit itself registers a new extension for the active
  one only.

## What it adds

`/speckit-reuse-plan` runs as a mandatory `before_plan` hook:

1. It lists the named pieces of code the feature needs.
2. It looks for each in the existing code: in the project's code graph where
   there is one, by text search otherwise.
3. It sorts each into **reused as it is**, **extended** (what the existing
   artifact gains and which callers that touches) or **new** (which
   candidates were looked at and why none can be extended, and the file it
   will live in).
4. It stops for the operator when a candidate is neither clearly the same
   thing nor clearly something else.

The plan must carry the result as `## Reuse`, and its tasks must make every
"extended" change before the code that depends on it.

A second mandatory hook, `after_tasks`, runs `/speckit-reuse-tasks`: it checks
that `plan.md` carries `## Reuse` and that `tasks.md` extends what the section
says, callers included, before the code that depends on it. When it has to stop, it marks
`tasks.md` as blocked until the check passes. The same command runs as a mandatory
`before_implement` and `before_taskstoissues` hook, so a list whose session ended before
the check is checked before anyone implements or exports it. A feature planned without
`## Reuse` stops there: run `/speckit-reuse-plan` and add its result to `plan.md`, or tell
the agent to waive the check for that feature, which it records in `plan.md`. For a partly
implemented feature the waiver is usually the better choice.

## Relation to other molecules

- [`graphify-first-authoring`](../graphify-first-authoring/) asks the same
  question while code is being written and supplies the graph this command
  uses when it is there. The two work together; neither needs the other.
- [`ui-design`](../ui-design/) does the same for user-interface building
  blocks against `DESIGN.md`. With both adopted, this command leaves those to
  it.

`install.py` is the same file as `ui-design/install.py`: an install hook has
to live inside its molecule, so it exists once per molecule, and a test keeps
the copies identical.

## Do not commit the extension registry

List `.specify/extensions/.registry` in `.gitignore`. The install hook skips an
extension the registry already lists, so with the file committed a fresh checkout
gets no commands, while the `before_plan` hook in `extensions.yml` asks for them.

## Removing

`spaex remove` cannot undo the hook. Run `specify extension remove reuse` to
take both commands and all four hooks out again.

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
      "molecules": [
        "com.github.haexmas.atoms.speckit",
        "com.github.haexmas.atoms.plan-reuse"
      ]
    }
  ]
}
```

Then run `spaex install`. When Spec Kit is not initialised yet, the hook
reports that and the install continues; run `spaex install` once more
afterwards.
