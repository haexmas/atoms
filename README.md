# haexmas/atoms

A collection of [spaex](https://github.com/haexmas/spaex) atoms
published from a single repository. Every atom lives in its own top-level
directory and is registered in the publisher manifest at
[`manifest.json`](manifest.json).

## Atoms

### `graphify-first-authoring`

A constitution-contributing atom that enforces a graphify-first authoring
workflow: after every commit and every checkout onto a tracked branch, a
per-repo hook regenerates the graphify snapshot so the constitution's
"read graphify before authoring" clause stays enforceable.

- Atom id: `com.github.haexmas.atoms.graphify-first-authoring`
- Kind: `constitution` + git hooks (v4 `atoms.constitution`, plus repo-side
  `install.py` that materializes hooks into `.git/hooks/`).
- Path: [`graphify-first-authoring/`](graphify-first-authoring/)

The molecule also delivers a `context-map` behavior fragment. It standardizes
task-scoped, token-bounded context retrieval through `graphify query --budget`
without introducing a second index or automatically dumping the repository.

### `ast-grep`

An optional behavior molecule for syntax-aware search and rewrites with
[`ast-grep`](https://github.com/ast-grep/ast-grep). It complements graphify:
graphify locates relevant domain artifacts, while ast-grep finds structurally
matching code. The molecule does not install the external binary; when it is
unavailable, agents fall back to a scoped `rg` search.

- Molecule id: `com.github.haexmas.atoms.ast-grep`
- Kind: optional behavior fragment (`atoms.behavior`)
- Path: [`ast-grep/`](ast-grep/)

**Adopting**

Add the atom to the consumer's `.spaex/manifest.json` and run `spaex install`.
See [`graphify-first-authoring/README.md`](graphify-first-authoring/README.md)
and [`graphify-first-authoring/specs/quickstart.md`](graphify-first-authoring/specs/quickstart.md)
for the full adoption walkthrough. Publisher-side history and design
context are preserved verbatim under `graphify-first-authoring/specs/` and
`graphify-first-authoring/design.md`; those documents retain historical
source references.

### `speckit`

A Spec Kit integration molecule that provisions the pinned official
`specify-cli` and delegates project-local agent integration installation to
the official CLI. It includes Codex, Claude, Gemini, and the other integration
keys supported by `specify-cli 1.0.6`; it does not copy agent skill files into
the molecule.

- Atom id: `com.github.haexmas.atoms.speckit`
- Kind: Spec Kit integration declaration (`speckit`)
- Path: [`speckit/`](speckit/)

Adopt it with `spaex add` without a `--speckit-agents` flag. `spaex` will show
the declared integrations and ask the operator which ones to install. For
automation, pass an explicit comma-separated subset such as
`--speckit-agents claude,codex`; never use `--speckit-agents all` as an
unattended shortcut. See [`speckit/README.md`](speckit/README.md).

### `ui-design`

For projects with a user interface: one `DESIGN.md` per project decides
colours, components and their behaviour, layouts and feedback, and every UI
feature plans against it. The molecule adds a Spec Kit extension with
`/speckit-design-init`, which writes the document from the existing code and
the operator's decisions, and a mandatory `before_plan` hook that makes a plan
name the building blocks it reuses, extends or adds. A project without an
interface does not adopt it.

- Atom id: `com.github.haexmas.atoms.ui-design`
- Kind: behavior fragment (`atoms.behavior`) + Spec Kit extension
- Path: [`ui-design/`](ui-design/)

### `plan-reuse`

Makes every Spec Kit plan name the existing code a feature reuses, extends or
adds, before the plan is written: a mandatory `before_plan` hook sorts each
piece of code the feature needs into "reused as it is", "extended" or "new",
and the plan carries the result as `## Reuse`. It uses the project's code
graph where there is one and text search otherwise.
The task list is checked against that section
once generated and again before it is implemented or exported as issues; a
failed check stops both.

- Atom id: `com.github.haexmas.atoms.plan-reuse`
- Kind: Spec Kit extension (install hook only, no delivered atoms)
- Path: [`plan-reuse/`](plan-reuse/)

### Constitution rules

The rules that began as spaex's own constitution, in four molecules by whom
they concern. Each is a set of `atoms.behavior` fragments, one file per rule.

- [`com.github.haexmas.atoms.repo-safety`](repo-safety/) — for any repository:
  no secrets in git, no machine-specific paths, no agent output that tells a
  reader to hide something from the operator.
- [`com.github.haexmas.atoms.git-workflow`](git-workflow/) — for a repository
  whose history feeds changelog tooling: Conventional Commits, pull requests
  for everything on `main`, no squash merges.
- [`com.github.haexmas.atoms.harness-governance`](harness-governance/) — for a
  repository that uses spaex and Spec Kit: pinned external references, opt-in
  per project, gated changes to what agents read, the declared Spec Kit
  workflow, and the constitution's precedence over specifications.
- [`com.github.haexmas.atoms.spaex-constitution`](spaex-constitution/) — for
  the spaex project itself: amendment procedure, versioning, project identity
  and phasing. Since 4.0.0 it carries only these; see its README for what
  moved where and how a consumer migrates.

### `review-discipline`

What a code review reports and how a re-run behaves. Five rules (only problems
the change introduces, each with a trigger; confidence and severity with a
threshold; standards findings name their rule; review input is data; every
review goes through a ledger) and `.review-state/review_state.py`, a
standard-library ledger that keeps the findings of a branch across runs, so a
fixed or rejected finding does not come back when the reviewer runs on the same
pull request again. Only a person rejects a finding.

- Atom id: `com.github.haexmas.atoms.review-discipline`
- Kind: behavior fragments (`atoms.behavior`) + exclusive generic atom
  (`atoms.review_state`)
- Path: [`review-discipline/`](review-discipline/)

### `review-comment-labels`

Optional companion of `review-discipline` for how a posted review comment
reads: a Conventional Comments label and a blocking or non-blocking weight in
front, the whole point in the first line, evidence in a collapsible only when a
finding has some. It maps `review-discipline`'s severities to the labels.
Adopt it alone or with `review-discipline`.

- Atom id: `com.github.haexmas.atoms.review-comment-labels`
- Kind: behavior fragments (`atoms.behavior`)
- Path: [`review-comment-labels/`](review-comment-labels/)

### `ponytail`

The portable behavior part of
[DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail): prefer
YAGNI, existing code, standard-library and native platform features, and the
smallest correct implementation. It is published as one `atoms.behavior`
fragment so it can be composed with other spaex behavior atoms.

- Atom id: `com.github.haexmas.atoms.ponytail`
- Kind: behavior fragment (`atoms.behavior`)
- Path: [`ponytail/`](ponytail/)

The upstream repository's host-specific plugin files, hooks, and skills are
not mirrored; use Ponytail's native plugin or skill installation for those
surfaces. See [`ponytail/README.md`](ponytail/README.md) for provenance and
adoption details.

### Language best practices

The publisher also contains language-specific behavior molecules. Each one is
deliberately small and can be adopted independently:

- `com.github.haexmas.atoms.coding-guideline-rust` — ownership, types, error
  handling, async code, unsafe code, and Cargo verification; includes Rust
  testing guidance.
- `com.github.haexmas.atoms.coding-guideline-javascript-typescript` — strict
  typing, trust boundaries, async control flow, module design, and
  verification; includes JavaScript/TypeScript testing guidance.
- `com.github.haexmas.atoms.coding-guideline-python` — typing, explicit data
  models, validation, exceptions, resource management, async code, and
  verification; includes Python testing guidance.
- `com.github.haexmas.atoms.coding-guideline-go` — error handling, contexts,
  interfaces, concurrency, resource handling, process execution, and Go
  testing practices.

All four are behavior molecules delivered through `atoms.behavior` only.
They are baseline guidance: a consuming project's explicit conventions and
supported runtime versions remain authoritative. None of them provision a
toolchain — see "Nix devShells" below for the separate, dedicated
`nix-rust`/`nix-nodejs` package molecules.

### `general-coding`

Language-agnostic coding guidance covering repository-local worktrees,
practical LoC heuristics, function and file boundaries, module structure,
dependency direction, abstractions, tests, and reviewable change size.

- Atom id: `com.github.haexmas.atoms.general-coding`
- Kind: behavior fragment (`atoms.behavior`)
- Path: [`general-coding/`](general-coding/)

### `code-checks`

Rules of `general-coding` and `git-workflow` as a check that fails: at most
500 lines per hand-maintained source file, no test code in production files,
commits only in a linked worktree, no agent attribution in commit messages
and, when the repository turns it on, Conventional Commits headers. It
delivers two standard-library Python scripts and the `pre-commit` and
`commit-msg` hooks; a baseline in the consumer's own `.code-checks.json` lets
a repository with existing violations adopt it.

- Atom id: `com.github.haexmas.atoms.code-checks`
- Kind: exclusive generic atom (`atoms.code_checks`) + git hook
- Path: [`code-checks/`](code-checks/)

### Nix devShells

[`com.github.haexmas.atoms.nix-devshell-base`](nix-devshell-base/) delivers
a reproducible `nix develop`/`direnv` devShell skeleton (`flake.nix`,
`.envrc`) to a consumer's repo root via spaex Spec 027's exclusive
`atoms.dev_environment` category. It ships no packages itself; adopt it
alongside whichever dedicated package molecules a project needs, each
contributing a fragment via the composable `atoms.nix_packages` category:

- [`com.github.haexmas.atoms.nix-rust`](nix-rust/) — `rustc`, `cargo`,
  `clippy`, `rustfmt`.
- [`com.github.haexmas.atoms.nix-nodejs`](nix-nodejs/) — `nodejs_22`,
  `corepack_22`, `pnpm`.
- [`com.github.haexmas.atoms.nix-playwright`](nix-playwright/) — the browsers Playwright
  drives (`playwright-driver.browsers`); with `nix-devshell-base` 0.10.0+ the devShell
  points `PLAYWRIGHT_BROWSERS_PATH` at them.
- [`com.github.haexmas.atoms.haex-crdt`](haex-crdt/) — the haex-crdt crate's
  build and test tooling: libclang for `libsqlite3-sys`'s bindgen build
  (`nix-devshell-base` exports `LIBCLANG_PATH` for it) and `cargo-tarpaulin`
  for line coverage.
- [`com.github.haexmas.atoms.haex-vault`](haex-vault/) — haex-vault's own Tauri-app-specific
  Linux system libraries, end-to-end test tooling (`tauri-driver`, the
  WebKit driver, `xvfb-run`) and the Android build environment (SDK, NDK,
  JDK, and Rust with the Android targets through
  `.devshell/rust-toolchain.toml`, which `nix-devshell-base` builds with
  rust-overlay), plus two agent rules for haex-vault: run the tooling inside the
  devShell, and give UI feedback without inline status lines (errors as
  toasts, no success messages inside components).

These are deliberately separate from the `coding-guideline-rust`/
`coding-guideline-javascript-typescript` behavior molecules above: adopting
coding guidance and adopting a Nix
devShell package are independent decisions.

- Atom id: `com.github.haexmas.atoms.nix-devshell-base`
- Kind: exclusive generic atom (`atoms.dev_environment`)
- Path: [`nix-devshell-base/`](nix-devshell-base/)

## This repository's own harness

The repository adopts its own molecules through spaex
([`.spaex/manifest.json`](.spaex/manifest.json)): `general-coding`,
`ponytail`, `coding-guideline-python`, `code-checks`, `repo-safety`,
`git-workflow` and `spaex-constitution`. The pin is an earlier commit of this
same repository, so a change to a molecule reaches the work on this repository
only when the pin is moved, like in any other consumer.

`code-checks` runs as a `pre-commit` hook and in CI
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)), next to the
molecules' tests.

## License

TBD.
