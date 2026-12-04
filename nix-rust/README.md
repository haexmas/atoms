# Rust Nix devShell packages

A `nix_packages`-only molecule contributing the standard Rust toolchain
(`rustc`, `cargo`, `clippy`, `rustfmt`) and the `lld` linker to a consumer's
composed Nix devShell.

- Atom id: `com.github.haexmas.atoms.nix-rust`
- Version: `0.2.0`
- Delivered atoms: a package fragment under `atoms.nix_packages` — no
  `flake.nix` of its own (adopt
  [`com.github.haexmas.atoms.nix-devshell-base`](../nix-devshell-base/)
  for that).

## WebAssembly (`wasm32`)

`lld` is here so that `cargo build --target wasm32-unknown-unknown` links:
nixpkgs' `rustc` ships the standard library of `wasm32-unknown-unknown` (and
`wasm32v1-none`) but not the `rust-lld` binary, so without `lld` the build
compiles every crate and then fails with ``linker `lld` not found``. Measured
with nixpkgs' `rustc` 1.98.1.

A WebAssembly component does not need `wasm32-wasip2`: build the module for
`wasm32-unknown-unknown`, which this covers, and turn it into a component
(`wasm-tools component new`). A `wasip2` build imports `wasi:` interfaces from
the standard library's runtime support, which a host that offers only its own
interface refuses.

What this does not cover, on purpose:

- **`wasm32-wasip2`**: its standard library is not in nixpkgs' `rustc`. A
  consumer that needs it delivers
  `.devshell/rust-toolchain.toml` with the target, as
  [`haex-vault`](../haex-vault/) does for Android (see
  [`nix-devshell-base`](../nix-devshell-base/)).
- **`wasm64-unknown-unknown`**: a Tier 3 target (nightly Rust, `-Zbuild-std`,
  the memory64 proposal), so no stable toolchain offers it.
- **`wasm-bindgen`**: the CLI must match the version a crate pins, so it is the
  consumer's to install, not a fixed package here.

Deliberately separate from
[`com.github.haexmas.atoms.coding-guideline-rust`](../coding-guideline-rust/) (behavior/coding-guidance
only): adopting Rust coding guidance and adopting a Rust Nix devShell are
independent decisions, and bundling them would force every adopter of one
to also take the other. A project needing a specific toolchain version
beyond what nixpkgs currently pins should add its own override rather
than expect this fragment to track it.

## Adopting

Add the molecule to a consumer's `.spaex/manifest.json` and pin the full
commit SHA of this publisher repository:

```json
{
  "source": "https://github.com/haexmas/atoms",
  "revision": "<full-40-char-sha>",
  "molecules": ["com.github.haexmas.atoms.nix-rust"]
}
```

Then run `spaex install`.
