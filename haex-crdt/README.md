# haex-crdt build and test tooling for the Nix devShell

A `nix_packages`-only molecule for the
[`haex-crdt`](https://github.com/haexmas/haex-crdt) crate's devShell.

- Atom id: `com.github.haexmas.atoms.haex-crdt`
- Version: `0.1.0`
- Delivered atoms: a package fragment under `atoms.nix_packages`. It has no
  `flake.nix` of its own: adopt
  [`com.github.haexmas.atoms.nix-devshell-base`](../nix-devshell-base/)
  **0.8.0 or later** for that, and
  [`com.github.haexmas.atoms.nix-rust`](../nix-rust/) for the toolchain.

## Packages

### libclang

`llvmPackages.libclang.lib`: haex-crdt enables rusqlite's `preupdate_hook`,
which builds `libsqlite3-sys` with `bindgen`, and bindgen loads libclang at
build time. Without this package `clang-sys` finds the host's
`/usr/lib/libclang.so` first, which cannot resolve its own `libLLVM` from
inside the shell, so every fresh build of `libsqlite3-sys` (a new
`target/` directory, a worktree, a coverage run) fails with "Unable to find
libclang". `nix-devshell-base` (0.8.0+) sees the package by name and exports
`LIBCLANG_PATH` for it. haex-vault's molecule carries the same package for
the same reason.

### cargo-tarpaulin

`cargo-tarpaulin` measures the crate's line coverage with the ptrace engine,
which needs no `llvm-tools` component in the toolchain:

```text
cargo tarpaulin --features raw-connection --engine ptrace --out Html
```

## Adopting

Add the molecule to the consumer's `.spaex/manifest.json`, pinned to the full
commit SHA of this publisher repository like the other `nix-*` molecules, then
run `spaex install`.
