# UI design document

For projects with a user interface. It makes one `DESIGN.md` per project the
place where colours, components and their behaviour, layouts and feedback are
decided, and makes every UI feature plan against it. The aim is that a button,
a field or a page layout is built once and reused, instead of being written
again, slightly differently, in every feature.

A project without an interface (a CLI tool, a library) does not adopt this
molecule.

- Molecule id: `com.github.haexmas.atoms.ui-design`
- Version: `0.1.2`
- Delivered atoms: `ui-design.md` under `atoms.behavior`, and an
  `install_hook` that adds the Spec Kit extension `design` from
  [`extension/`](extension/).
- Requires: the [`speckit`](../speckit/) molecule, adopted first.
- Agents: the hook registers the extension for every installed Spec Kit
  integration. Spec Kit itself registers a new extension for the active
  one only.

## What it adds

| Part | What it does |
| ---- | ------------ |
| `/speckit-design-init` | Reads the existing code (tokens, components, layouts, feedback), lists where the same role is solved in more than one way, lets the operator decide, and writes `DESIGN.md` from [the template](extension/templates/design-template.md). Run again, it amends the document. It changes no application code. |
| `/speckit-design-plan` | Mandatory `before_plan` hook. For a feature without user-facing UI it says so and stops. Otherwise it sorts every screen and control of the feature into "reused as it is", "extended" or "new" against `DESIGN.md`, and the plan must carry that list as `## UI Building Blocks`. |
| Behavior fragment | Outside the Spec Kit flow: read `DESIGN.md` before UI work, use and extend its building blocks, add a missing one to the shared components and the document first. |

## What belongs in `DESIGN.md`

The document names tokens, components and layouts with their paths. It repeats
no value: a colour or a length lives in the code and is referred to by its
name, so the document cannot drift from the code.

A project that builds on a shared UI layer with a design document of its own
sets `Extends` to that document and records only what it adds or does
differently. Ten projects on one layer then share one set of rules instead of
ten copies.

`DESIGN.md` is prose and binds only as far as an agent reads it. Its section
"Checks" names the command that verifies the rules mechanically (a lint that
forbids raw `<button>` outside the shared components, a colour-literal check).
Such a check is the project's own, not part of this molecule.

## Do not commit the extension registry

List `.specify/extensions/.registry` in `.gitignore`. The install hook skips an
extension the registry already lists, so with the file committed a fresh checkout
gets no commands, while the `before_plan` hook in `extensions.yml` asks for them.

## Removing

`spaex remove` cannot undo the hook. Run `specify extension remove design` to
take the commands and the `before_plan` hook out again. `DESIGN.md` stays; it
is the project's own file.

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
        "com.github.haexmas.atoms.ui-design"
      ]
    }
  ]
}
```

Then run `spaex install`. The hook uses the Spec Kit version the project was
initialised with (`.specify/init-options.json`) through `uv`, or `specify` from
`PATH`. When Spec Kit is not initialised yet, the hook reports that and the
install continues; run `spaex install` once more afterwards.
