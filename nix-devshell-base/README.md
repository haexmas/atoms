# Nix devShell skeleton

Delivers a reproducible `nix develop`/`direnv` devShell to the consumer
repo root: `flake.nix` and `.envrc`.

- Atom id: `com.github.haexmas.atoms.nix-devshell-base`
- Version: `0.11.1`
- Delivered atoms: `flake.nix`, `.envrc` under `atoms.dev_environment` —
  an *exclusive* generic atom category (spaex Spec 027): materialized
  verbatim at the consumer repo root, owned by this one molecule, and
  removed again by `spaex remove`.
- `install_hook` (warn-only): adds `.envrc.local` to `.gitignore` if it is
  not ignored yet, then checks `nix` is on `PATH` after install and
  prints an actionable hint if not. Never installs Nix itself — that
  needs interactive root access spaex should not attempt unattended.

**Does not deliver `.gitignore`.** An exclusive atom is rewritten
verbatim on *every* `spaex install`, not just the first — for `flake.nix`
that is correct (this molecule is its sole, authoritative source), but a
`.gitignore` typically already carries a consumer's own project-specific
rules (build output, env files, editor/OS cruft, ...) that this molecule
has no way to know about. Shipping `.gitignore` here would silently
overwrite those rules on every install, repeatedly, even after an
operator manually restores them. (Caught live adopting this molecule
into `haex-vault`, whose existing `.gitignore` — including its `.env` and
`.claude/` credential-safety rules — was clobbered down to one line on
first install; v0.1.0 shipped this bug.) Add `.direnv/` to your own
`.gitignore` once, by hand, instead.
The one exception is the untracked `.envrc.local` the delivered `.envrc`
sources: the `install_hook` checks Git's effective ignore rules and appends
`.envrc.local` to `.gitignore` if the file is not already ignored, without
touching any other line, so a token kept in that file cannot be staged by
`git add .`.

## How it composes with other molecules

`flake.nix` ships no packages of its own. It reads
`.spaex/generated/nix-packages.json` — the file spaex regenerates from
every currently-adopted molecule's `atoms.nix_packages` fragment (the
*composable* generic atom category) — and passes the resulting package
list to `pkgs.mkShell`. Adopt this molecule alongside whichever package
molecules a repo needs (e.g. [`com.github.haexmas.atoms.nix-rust`](../nix-rust/),
[`com.github.haexmas.atoms.nix-nodejs`](../nix-nodejs/)): each contributes
its own package names, and this molecule's `flake.nix` never needs to
change when contributors are added or removed.

The read is guarded (`builtins.pathExists`): no adopted molecule
declaring `nix_packages` is a valid "no extra packages" state, not an
error, since this molecule's own lifecycle is independent of any
particular package contributor's. The shell skips generated packages that
nixpkgs marks unavailable for the current host. With nix-direnv, the
`.envrc` watches the generated list and optional `.devshell/` inputs so
changes invalidate the cached environment.

Since 0.11.0 the `.envrc` ends with `source_env_if_exists .envrc.local`,
so a developer keeps machine-local direnv settings in an untracked
`.envrc.local` instead of editing the delivered `.envrc`, which the next
`spaex install` overwrites. Consumers should list `.envrc.local` in their
`.gitignore`.

### Dotted package names (v0.5.0+)

A `nix_packages` entry is normally a plain top-level attribute name
(`"gtk3"` → `pkgs.gtk3`). It can also be a dotted path (`"gcc.cc.lib"`,
`"dbus.lib"`), resolved via `lib.getAttrFromPath` instead of `pkgs.${name}`.
This exists because some nixpkgs packages split their shared library out
of the *default* output: plain `glib` resolves to its `bin` output (not
the one with `libglib-2.0.so`), and `dbus`'s default output has no
`lib/` at all — the library is in `dbus.lib`. There's no flat top-level
alias for `libstdc++`/`libgcc_s` either; it's `gcc.cc.lib`. A consumer
needing one of these writes `"glib.out"`/`"dbus.lib"`/`"gcc.cc.lib"` in
its own `nix_packages` fragment instead of the plain name.

### Runtime library resolution (v0.5.0+)

`devShells.default` sets `LD_LIBRARY_PATH` to
`lib.makeLibraryPath packages` via a `shellHook` — every resolved
package's `lib/` directory, generically, driven entirely by whatever
`nix_packages` molecules contribute (no per-package or per-consumer
special-casing, apart from the CUDA toolkit root described below). This exists because Nix's own dynamic linker does
**not** consult the host's `/etc/ld.so.cache`: a package landing in
`packages` makes it resolvable at *build* time (via `pkg-config`/`-L`
flags) but not necessarily at *runtime*, and RPATH isn't a reliable
alternative here either — at least for
[`com.github.haexmas.atoms.haex-vault`](../haex-vault/)'s Tauri binary, Tauri's own
build process overwrites whatever RPATH the Nix cc-wrapper would have
auto-added with its own bundle-relative convention. Without this, a
GUI binary linking something like `webkitgtk_4_1` compiles fine and then
fails at first run with "shared object not found" — caught live: this
molecule's `flake.nix` had shipped since v0.3.0 without ever actually
being used to run a GUI app through it.

### CUDA toolkit root (v0.6.0+)

When an adopted molecule contributes `cudatoolkit` (e.g.
[`com.github.haexmas.atoms.haex-vault`](../haex-vault/)), the `shellHook` also
exports `CUDA_ROOT` pointing at it. `LD_LIBRARY_PATH` alone is not enough
here: it is consulted by the dynamic *loader* at run time, while crates
like `cudarc` (pulled in by `mistralrs/cuda`) look for
`CUDA_HOME`/`CUDA_PATH`/`CUDA_ROOT`/`CUDA_TOOLKIT_ROOT_DIR` at *build*
time to hand the *linker* `-lcudart`/`-lnvrtc`/`-lcurand`/`-lcublas`/
`-lcublasLt`. Without one of them `cudarc` falls back to host paths such
as `/usr/local/cuda`, which do not exist in a Nix-provided toolchain, and
the link step fails.

The shell only resolves `cudatoolkit` on Linux when the generated package
list requests it. It exports `CUDA_ROOT` only when the toolkit is included
in the shell.

### libclang for bindgen (v0.8.0+)

When an adopted molecule contributes `llvmPackages.libclang.lib` (e.g.
[`com.github.haexmas.atoms.haex-vault`](../haex-vault/)), the `shellHook` also exports
`LIBCLANG_PATH` pointing at its `lib/`. Crates that generate bindings at compile
time (`bindgen` through `clang-sys`; for example `libsqlite3-sys` once rusqlite's
`preupdate_hook` is enabled) load libclang while *building*. Without the variable
`clang-sys` finds the host's `/usr/lib/libclang.so` first, which cannot resolve its
own `libLLVM` through this shell's dynamic linker, and the build stops with
"Unable to find libclang". `LD_LIBRARY_PATH` (set for every contributed package)
is not consulted before that host search, so the variable is needed.

The libclang must come from the same nixpkgs as the rest of the shell. One from
another nixpkgs pulls in another glibc, and the build script then fails with
`undefined symbol ... GLIBC_PRIVATE`. The export is gated on the contributed
package *name*, like `CUDA_ROOT`, so a consumer that does not contribute it never
evaluates libclang.

### Packages nixpkgs does not provide (v0.7.0+)

A name in `nix_packages` can only be something nixpkgs already has. For a
tool it lacks, or one that must not enter the shell as a whole package,
`flake.nix` reads one more optional file, `.devshell/packages.nix`: a
function from `pkgs` to a list of derivations, appended to the packages
above (so its `lib/` directories join `LD_LIBRARY_PATH` like any other).
The read is guarded like the generated list, so a repo whose molecules do
not deliver the file is unaffected.

A molecule delivers it as an exclusive atom under any category key of its
own choosing (spaex only accepts a repo-root file or a path under a
dot-directory, which is why the file lives in `.devshell/`). Two
consequences: only one adopted molecule can own that path, so this is an
extension point for a single contributor and not a composable category,
and the file has to be tracked by git, because a flake only sees tracked
files. [`com.github.haexmas.atoms.haex-vault`](../haex-vault/) is the first user
(`tauri-driver` and the WebKit driver for end-to-end tests).

### Rust toolchain with cross targets (v0.9.0+)

nixpkgs' `rustc` carries the standard library of its host only, so a
consumer that cross-compiles (Android, for one) cannot add a target to it.
`flake.nix` therefore takes [rust-overlay](https://github.com/oxalica/rust-overlay)
as a flake input and reads one more optional file,
`.devshell/rust-toolchain.toml`, in the format of rustup's
`rust-toolchain.toml` (channel, profile, components, targets). When the
file exists, `pkgs.rust-bin.fromRustupToolchainFile` builds that toolchain
and it replaces the nixpkgs Rust packages (`rustc`, `cargo`, `clippy`,
`rustfmt`, as [`nix-rust`](../nix-rust/) contributes them): two `rustc` on
`PATH` would leave it to the order which one builds. Without the file
nothing changes; the overlay is applied, but nothing in the shell uses it.

The file lives under `.devshell/` and not at the repo root on purpose:
rustup reads a root `rust-toolchain.toml`, so a consumer whose CI installs
Rust with rustup would suddenly build with this toolchain and download its
targets there too. Like `.devshell/packages.nix` it is an exclusive atom of
one molecule (spaex Spec 027) and must be tracked by git.
[`com.github.haexmas.atoms.haex-vault`](../haex-vault/) is the first user (the
Android targets).

Adopting v0.9.0 adds the `rust-overlay` input: run `nix flake lock` once
after `spaex install` and commit the updated `flake.lock`.

### Unfree packages

`flake.nix`'s `import nixpkgs { ... }` sets `config.allowUnfree = true`
(v0.4.0+). Some package-contributor molecules need a package nixpkgs
marks unfree — e.g.
[`com.github.haexmas.atoms.haex-vault`](../haex-vault/)'s `cudatoolkit`, gated
behind the CUDA EULA. Without this, `pkgs.${name}` throws `Refusing to
evaluate package ... because it has an unfree license` at flake
evaluation time, before `nix develop`/`direnv` even gets to build
anything.

This is a blanket allow, not a per-package predicate
(`config.allowUnfreePredicate`): `cudatoolkit` alone is a meta-package
bundling several separately unfree-licensed sub-derivations
(`cuda_nvcc`, `cuda_cuobjdump`, ...), and that set of names is not
stable across nixpkgs revisions — a predicate listing them would break
silently on a `nixpkgs` bump. Since this molecule's `flake.nix` is the
sole place any consumer's `import nixpkgs` happens, this is also the
only place such an allowance can live; a package-contributor molecule
has no flake of its own to set it in.

## Adopting

Add the molecule to a consumer's `.spaex/manifest.json` and pin the full
commit SHA of this publisher repository:

```json
{
  "source": "https://github.com/haexmas/atoms",
  "revision": "<full-40-char-sha>",
  "molecules": ["com.github.haexmas.atoms.nix-devshell-base"]
}
```

Then run `spaex install`. Requires [Nix](https://nixos.org/download) with
flakes enabled, and [direnv](https://direnv.net/) for automatic shell
activation (`direnv allow` once after cloning).

## First-time consumer setup

Three preconditions are easy to miss on a fresh machine; the
`install_hook` only checks the first one.

1. **Flakes must be enabled.** A default Nix install has `nix-command`
   and `flakes` behind the `experimental-features` flag — without it,
   `nix develop`/`direnv`'s `use flake` fail with `experimental Nix
   feature 'nix-command' is disabled`. Enable it per-user, no root
   needed:

   ```bash
   mkdir -p ~/.config/nix
   echo "experimental-features = nix-command flakes" >> ~/.config/nix/nix.conf
   ```

2. **direnv itself must be installed.** Nix does not bring it in; install
   it via your distro/package manager (e.g. `sudo pacman -S direnv`,
   `sudo apt install direnv`, `brew install direnv`, or
   `nix profile install nixpkgs#direnv`).

3. **direnv must be hooked into your shell.** Add the hook line for your
   shell to its startup file, then open a new shell:

   ```bash
   # bash (~/.bashrc) / zsh (~/.zshrc)
   eval "$(direnv hook bash)"   # or: zsh

   # fish (~/.config/fish/config.fish)
   direnv hook fish | source
   ```

With all three in place, `cd` into the consumer repo and run
`direnv allow` once; direnv builds the devShell (first run can take a
while) and loads `nix`-provisioned tools (`node`, `pnpm`, `cargo`, ...)
into `PATH` automatically on every subsequent `cd`. Without direnv,
`nix develop` (with flakes enabled per step 1) drops into an equivalent
shell manually.

### Playwright browsers (v0.10.0+)

When a package molecule contributes `playwright-driver.browsers` (see
[`com.github.haexmas.atoms.nix-playwright`](../nix-playwright/)), the devShell exports
`PLAYWRIGHT_BROWSERS_PATH` (the browsers of the pinned nixpkgs) and
`PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS=true`, gated on the contributed name like
`CUDA_ROOT` and `LIBCLANG_PATH`. Without that package nothing changes.

For WebGL it also exports `PLAYWRIGHT_GL_LIBRARY_PATH`, `PLAYWRIGHT_GL_EGL_VENDOR` and
`PLAYWRIGHT_GL_DRIVERS`: the paths of Mesa's software renderer (llvmpipe) from the same
nixpkgs. They are inert variables, deliberately **not** added to `LD_LIBRARY_PATH` (a
second libEGL/libGL in front of the host's would affect every program started in the shell);
a tool that launches the browser passes them to that one process (see the `nix-playwright`
README).
