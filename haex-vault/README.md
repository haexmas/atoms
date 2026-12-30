# haex-vault devShell extras

A molecule contributing the system libraries
[haex-vault](https://github.com/haex-space/haex-vault)'s Tauri v2 app needs to build on
Linux, beyond what the generic
[`com.github.haexmas.atoms.nix-rust`](../nix-rust/) and
[`com.github.haexmas.atoms.nix-nodejs`](../nix-nodejs/) molecules already
provide, plus behavior rules for agents working in haex-vault (v0.10.0 and v0.12.0).

- Atom id: `com.github.haexmas.atoms.haex-vault`
- Version: `0.19.0`
- Delivered atoms: a package fragment under `atoms.nix_packages`,
  `.devshell/packages.nix` under `atoms.devshell_packages` (v0.6.0, see
  "End-to-end test tooling" below) and `.devshell/rust-toolchain.toml`
  under `atoms.rust_toolchain` (v0.8.0, see "Android builds" below; the
  emulator since v0.9.0, see "Android emulator for e2e" below) and
  `constitution.md` under `atoms.behavior` (v0.10.0, see "Agent rule" below) and
  `ui-feedback.md` under `atoms.behavior` (v0.12.0, see "UI feedback rule" below) — no
  `flake.nix` of its own (adopt
  [`com.github.haexmas.atoms.nix-devshell-base`](../nix-devshell-base/)
  for that).

This molecule is deliberately scoped to haex-vault, not a generic "Tauri"
molecule: the package list (`libayatana-appindicator`,
`librsvg`, `alsa-lib`, `xdotool`, `openssl`, plus the usual `curl`/`wget`/
`file`/`pkg-config`) mirrors haex-vault's own
[`.github/workflows/ci.yml`](https://github.com/haex-space/haex-vault/blob/main/.github/workflows/ci.yml)
Linux build-dependency list, not a researched general Tauri baseline. If a
second Tauri app wants the same set, generalize then — not speculatively
now.

`cudatoolkit` (v0.2.0) is the one exception not mirrored from CI: CI has
no GPU, so it never builds haex-vault's `llm-cuda` feature. It's here for the
manual `pnpm tauri:dev:cuda`/`tauri:build:cuda` smoke test on a
CUDA-capable dev machine (Etappe-0 finding #3 — `mistralrs/cuda`'s
`cudarc` build script needs `nvcc` on `PATH`). It's an unfree package
(CUDA EULA) — see
[`com.github.haexmas.atoms.nix-devshell-base`](../nix-devshell-base/)'s
README for why that molecule's `flake.nix` needs `allowUnfree`.

`lld` (v0.3.0) works around a linker-ordering bug that only shows up once
`cudatoolkit` is in play: enabling haex-vault's `llm-cuda` feature (`cudarc`)
reshapes the crate dependency graph enough to change the order Cargo
emits native-library link args in, and GNU `ld.bfd` (order-sensitive,
single-pass symbol resolution) then fails with spurious `undefined
reference` errors against `libgtk-3`/`libcairo`/`libwebkit2gtk` symbols
that resolve fine on a plain (non-CUDA) build. `lld` isn't
order-sensitive the same way and resolves cleanly — see haex-vault's
`src-tauri/build.rs`, which sets `-fuse-ld=lld` (and two more linker
flags, below) only when `CARGO_FEATURE_LLM_CUDA` is set, never
unconditionally: CI (ubuntu-24.04, no GPU) never builds this feature and
uses a different FHS layout, so a blanket `.cargo/config.toml` rustflag
would have broken it. Verified live: `cargo build --features llm-cuda`
fails reproducibly with `ld.bfd`, succeeds with `-fuse-ld=lld`.

`gtk3` (v0.4.0) plus `cairo`, `glib.out`, `gdk-pixbuf`, `dbus.lib`,
`libsoup_3`, `gcc.cc.lib`: haex-vault's Tauri binary directly links a whole
GTK stack (`libgtk-3`, `libcairo`, `libglib-2.0`/`libgobject-2.0`/
`libgio-2.0`, `libgdk_pixbuf-2.0`, `libdbus-1`, `libsoup-3.0`), and none
of it was ever actually resolvable at *runtime* before this — nothing
wired up `LD_LIBRARY_PATH` (see
[`com.github.haexmas.atoms.nix-devshell-base`](../nix-devshell-base/)'s
README), so the app crashed on the first "shared object not found"
whether or not CUDA was involved; nobody had noticed yet because
`cudatoolkit`'s own libraries happened to be earlier in the binary's
needed-library list and masked it. `gcc.cc.lib` is the one CUDA-only
addition here (`libstdc++`/`libgcc_s`, needed transitively by `cudarc`'s
C++ CUDA libraries, not by haex-vault's own Rust code, nor by GTK).

Some of these packages split their shared library into a non-default
output (`dbus`'s default output has no `lib/`; plain `glib` resolves to
its `bin` output, not the one with `libglib-2.0.so`) — that's why the
list uses dotted names (`glib.out`, `dbus.lib`): see
[`com.github.haexmas.atoms.nix-devshell-base`](../nix-devshell-base/)'s
README for how `flake.nix` resolves those.

### `webkitgtk_4_1` was removed again (v0.5.0)

Superseded by v0.15.0 below: WebKit comes from Nix again, with every other library.

It briefly lived here (v0.4.0) alongside the GTK stack above, then got
pulled back out. WebKit's own helper-process binaries
(`WebKitWebProcess`/`WebKitNetworkProcess`, shipped prebuilt inside the
package) hardcode their own nix store path internally — there's no env
var to relocate them (checked: not present in this build), so making
them host-glibc-consistent (needed for the same reason below) means
either a full from-source WebKit rebuild just to relink two `patchelf`
calls, or accepting that they're always Nix-glibc-linked and will ABI-
clash with anything host-provided they end up needing. Neither is worth
it: `sudo pacman -S webkit2gtk-4.1` (or the consumer's own distro
equivalent) instead, and `scripts/with-nix-host-bridge.sh` in haex-vault
puts the host's `/usr/lib/pkgconfig` on `PKG_CONFIG_PATH` so the build
finds it. The rest of the GTK stack (gtk3, cairo, glib, ...) stays
Nix-provided — mixing was already proven fine in the direction
"Nix-provided libraries loaded into a host-glibc-primary process";
WebKit's helper processes specifically are the piece that can't be made
consistent either way without a full rebuild.

The proprietary GPU driver (`libcuda.so.1`) is the other piece that
deliberately still comes from the host (`nvidia-utils` via pacman, or
equivalent) — Nix can't reproducibly bundle a driver matching whatever
kernel module happens to be loaded. Since the binary now always links
the host's WebKit too, `src-tauri/build.rs` points its own ELF
interpreter at the host's dynamic linker (verified newer here, so
backward-compatible with Nix's) and adds `/usr/lib` as an rpath —
*unconditionally* whenever `rustc` itself is Nix-provided (detected via
`RUSTC` starting with `/nix/store/`), not just for `llm-cuda`, since
every build now needs this. Never on CI (ubuntu-24.04 via `apt-get`/
rustup, no Nix involved), where it would break things: wrong FHS
`/lib64` path, and CI's own `libwebkit2gtk-4.1-dev` apt package is
already fully host-native with no clash to begin with.

### End-to-end test tooling (v0.6.0)

Driving the real haex-vault binary from a test needs three tools:

- `xvfb-run` (a plain `nix_packages` name) gives the app a virtual display,
  so a test run never opens a window on the developer's desktop.
- `tauri-driver`, Tauri's WebDriver bridge, is not in nixpkgs.
  `.devshell/packages.nix` builds it from its crates.io release
  (`rustPlatform.buildRustPackage` with `fetchCrate`); a version bump
  changes `version` and both hashes together.
- `WebKitWebDriver`, the driver that speaks WebKit's automation protocol to
  the app. Arch's `webkit2gtk-4.1` does not ship it (Debian's
  `webkit2gtk-driver` does), so it comes from nixpkgs. It is exposed through
  a tiny derivation (`webkit-webdriver`) that links only the binary: adding
  `webkitgtk_4_1` itself would put its `lib/` on `LD_LIBRARY_PATH` and its
  `.pc` files on `PKG_CONFIG_PATH` and displace the host WebKit the app links
  against, the very thing v0.5.0 removed.

**The driver must be the same WebKit version as the host's.** nixpkgs and a
rolling distro drift apart, and a mismatched driver can fail in ways that
look like app bugs. The derivation writes its version to
`share/webkit-webdriver/version` next to `bin/`, so a runner can compare it
with `pkg-config --modversion webkit2gtk-4.1` and stop with a clear message.
Verified 2026-09-21 on CachyOS: host webkit2gtk-4.1 2.52.6 and nixpkgs
`webkitgtk_4_1` 2.52.6 drive a debug build of haex-vault under Xvfb.

### libclang (v0.7.0)

`llvmPackages.libclang.lib`: haex-vault's `haex-crdt` dependency enables rusqlite's
`preupdate_hook` so that writes to `WITHOUT ROWID` tables are observed (the
vault events that keep open views current). That feature builds
`libsqlite3-sys` with `bindgen`, which loads libclang at build time. CI installs
`libclang-dev`; here the package comes from the shell's own nixpkgs, and
[`nix-devshell-base`](../nix-devshell-base/) (v0.8.0+) exports `LIBCLANG_PATH`
for it. Verified 2026-10-01 on CachyOS: `cargo build` of `libsqlite3-sys` with
`preupdate_hook` fails with "Unable to find libclang" without it and succeeds
with it. Needs `nix-devshell-base` 0.8.0 or later in the consumer.

### Android builds (v0.8.0)

haex-vault has to build for Android. `tauri android init` and `tauri android
build` need four things the shell did not have:

- **The Android SDK with its NDK.** `.devshell/packages.nix` composes it from
  nixpkgs' `androidenv`: platforms 36 and 37.0 and build tools 36.0.0 and
  37.0.0 (what the Android project of Tauri 2.12 asks for: `compileSdk = 37`
  for the app, 36 for Tauri's own Android library, Android Gradle plugin 9.3),
  the
  platform tools and NDK 28.2.13676358; no emulator and no system images.
  Adopting this molecule accepts the Android SDK license
  (`androidenv.override { licenseAccepted = true; }`), as `sdkmanager
  --licenses` would. The SDK exists for x86_64 Linux and macOS hosts only;
  elsewhere it is left out.
- **The environment the Tauri CLI and Gradle read.** A setup hook of the
  same file sets `ANDROID_HOME`, `ANDROID_SDK_ROOT`, `NDK_HOME`,
  `ANDROID_NDK_ROOT`, `ANDROID_NDK` and `JAVA_HOME` when the shell starts.
  `NDK_HOME` is the Tauri/Wry convention; `ANDROID_NDK_ROOT` is the standard
  Android and Nixpkgs variable used by native build dependencies;
  `ANDROID_NDK` is what llama.cpp's build script (`llama-cpp-sys-2`) reads,
  which otherwise takes the newest NDK it finds (v0.11.0).
- **A JDK.** `jdk17` in the package fragment (Gradle and the Android Gradle
  plugin need 17).
- **Rust with the Android targets.** `.devshell/rust-toolchain.toml` asks for
  Rust 1.98.1 (the version of nixpkgs' `rustc` before, so desktop builds see
  the same compiler) with `aarch64-linux-android`, `armv7-linux-androideabi`,
  `i686-linux-android` and `x86_64-linux-android`. It needs
  [`nix-devshell-base`](../nix-devshell-base/) 0.9.0 or later, which builds
  the toolchain from that file through rust-overlay and drops the nixpkgs
  Rust packages of [`nix-rust`](../nix-rust/) from the shell. A version bump
  changes `channel` there.

The first start of the shell downloads the SDK, the NDK and the toolchain
(a few GB).

### Android emulator for e2e (v0.9.0)

haex-vault's e2e suite also runs on an Android emulator (`pnpm test:e2e --platform
android`), and its CI starts one: API 35, `google_apis`, x86_64, 4 cores.
The shell now brings the same one, so the Android runs work locally too:

- **`haex-emulator`** creates the AVD `haex-api35` the way the CI's
  emulator action does (once, under `~/.android/avd`) and starts it with
  software rendering; extra arguments go to the emulator (`-no-window`,
  `-wipe-data`, `-no-snapshot-save`). adb sees it as `emulator-5554`, the
  `ANDROID_SERIAL` the runner reads. Its SDK (platform 35, the emulator,
  the system image) is a separate androidenv composition: androidenv takes
  the system images of every platform it composes, and the build SDK has
  36 and 37.0. Only the script sees it; `ANDROID_HOME` stays the build SDK.
- **`chromedriver`** drives the app's web view and has to have its major
  version. The system image ships WebView 124, so this is chromedriver
  124.0.6367.207 from Chrome for Testing (linux64, patched with
  `autoPatchelfHook`). A nixpkgs bump that brings a system image with
  another web view needs a new `version` and `hash`; the runner's preflight
  names the mismatch.
- **`iroh-relay`** (package fragment): the relay the devices of a group
  meet through in an Android run (`iroh-relay --dev`). nixpkgs builds it
  with the server; its version should match `iroh-relay` in haex-vault's
  `src-tauri/Cargo.lock`.

The emulator and chromedriver exist for x86_64 Linux only (KVM, Chrome for
Testing's linux64). The first start of the shell downloads the system
image (about 3.5 GB unpacked).

### `scripts/with-nix-host-bridge.sh` (haex-vault repo, not this molecule)

Superseded by v0.15.0 below: haex-vault no longer has a host bridge.

Beyond `PKG_CONFIG_PATH`, running the actual GUI app needs three more
host bridges Nix's dynamic linker doesn't provide by default: Mesa's
GBM/DRI loader defaults to the NixOS-only `/run/opengl-driver`
convention (`GBM_BACKENDS_PATH`) and so does GLVND's EGL vendor dispatch
(`__EGL_VENDOR_LIBRARY_DIRS`); and Nix's gdk-pixbuf doesn't register
png/jpeg (compiled in, but not listed for module-based format sniffing)
or svg (a separate package, librsvg, whose setup-hook points
`GDK_PIXBUF_MODULE_FILE` at an svg-only cache that shadows gdk-pixbuf's
own) in a way GTK's icon loading can see — the script generates a
combined `gdk-pixbuf-query-loaders` cache for both at devShell-shellHook
time. All Linux-host-specific (Arch/CachyOS-family paths); adjust for
other distros.

### Agent rule: run the tooling inside the devShell (v0.10.0)

`constitution.md` is a behavior fragment that tells agents to run `node`, `pnpm`
and `cargo` through `nix develop --command` (until v0.15.0 `cargo` additionally through
`scripts/with-nix-host-bridge.sh`), to run cargo in worktrees against one shared target (v0.16.0, see
"Agent rule: one shared cargo target" below), to install dependencies for real in a fresh
worktree, and to run Prettier on every Markdown or JSON file a change touches
(`pnpm format:check` covers `specs/` and `docs/` in CI). An agent's shell does not
load the devShell, so a bare `prettier` or `pnpm` fails with `node: not found`; the
packages were never missing. The rule is a `SHOULD` and installs nothing.

### llama.cpp: cmake, the NDK and static CUDA (v0.11.0)

`cmake`: haex-vault's second local inference engine (haex-vault spec 070) is llama.cpp,
built from source by the `llama-cpp-sys-2` crate's build script, which drives
CMake. The engine becomes part of haex-vault's default features, so every build of
the app needs `cmake` on PATH; CI's runners have it, the devShell did not.
Verified 2026-10-31 on CachyOS: with nixpkgs' `cmake` (4.4.4) on PATH inside
the devShell, `cargo build` of `llama-cpp-sys-2` 0.1.160 (CPU, Android NDK and
CUDA) succeeds; without it the build script stops at "is `cmake` not installed?".
The same version exports `ANDROID_NDK` for that build script (see "Android
builds" above), and `CUDA_LIBRARY_PATH` for llama.cpp's CUDA build
(`llm-llamacpp-cuda`, x86_64 Linux only): it links cudart and cuBLAS
statically, so the app needs only the NVIDIA driver at run time, and the build
script looks for the static libraries in `$CUDA_LIBRARY_PATH/lib64`. nixpkgs'
`cudatoolkit` has no `lib64` and keeps static cuBLAS in
`cudaPackages.libcublas.static`, so `.devshell/packages.nix` gathers
`libcudart_static.a`, `libculibos.a`, `libcublas_static.a`,
`libcublasLt_static.a` and `stubs` into one directory. The shell downloads
static cuBLAS (about 1.2 GB) whether or not a CUDA build follows.

## Adopting

Add the molecule to a consumer's `.spaex/manifest.json` and pin the full
commit SHA of this publisher repository:

```json
{
  "source": "https://github.com/haexmas/atoms",
  "revision": "<full-40-char-sha>",
  "molecules": ["com.github.haexmas.atoms.haex-vault"]
}
```

Then run `spaex install`.

### UI feedback rule: no inline status lines (v0.12.0)

`ui-feedback.md` is a behavior fragment with haex-vault's operator decisions on feedback in the
UI: settings apply on selection without a save button or a "Gespeichert." line; no component,
card or dialog shows a success message inside itself after an action, not even as a changed
button label (the visible state is the confirmation, a success toast only when the outcome is
visible nowhere else; a changed icon on a button is fine); and every error of
a load, a save or an action is a toast (`vue-sonner`), never an inline red line. A wrong input
shows directly under its field; an error that ends a flow with actions shows its message as a
toast and keeps only the buttons; standing states that are not the result of the last action
stay inline.
The rules are `MUST`s and install nothing.

### xz: the Tauri CLI's native binding (v0.13.0)

`xz`: `@tauri-apps/cli` 2.12.5 ships a native binding (`cli.linux-x64-gnu.node`)
that links `liblzma.so.5` dynamically; 2.12.4 did not. Nix's dynamic linker does
not consult the host's `ld.so.cache`, so inside the devShell the binding failed to
load and every `pnpm tauri ...` script stopped before building anything with
`Cannot find native binding` / `liblzma.so.5: cannot open shared object file`
(seen 2026-11-20 after Dependabot bumped the CLI; `pnpm tauri:dev:cuda` and
`pnpm tauri:dev` alike). The devShell's `LD_LIBRARY_PATH` is built from the
contributed packages, so adding `xz` is enough; with it `pnpm exec tauri --version`
prints `tauri-cli 2.12.5` again.

### WebKit, GTK and Mesa from Nix, no host bridge (v0.15.0)

Until now haex-vault took WebKitGTK, its GL drivers and through them the host's libc from the
host (v0.5.0), and `scripts/with-nix-host-bridge.sh` put the host's whole pkg-config search path
in front of Nix's. That mixing broke builds whenever the host changed: on 2026-12-08 a host update
installed AWS-LC, `aws-lc-sys` picked it up through the host's search path, and the test binaries
no longer linked. The host's WebKit (2.54.4) also drifted from the nixpkgs `WebKitWebDriver`
(2.54.1), which blocked local e2e runs.

- `webkitgtk_4_1` is in the package fragment again. The app, its WebKit helper processes and
  `WebKitWebDriver` all come from the same nixpkgs, so the driver always matches the web view and
  the separate `webkit-webdriver` derivation is gone. A runner reads the driver's version from
  its store path (`…-webkitgtk-<version>+abi=4.1`).
- The objection of v0.5.0 (helper processes tied to Nix's libc) no longer applies: nothing of the
  host is loaded into those processes any more. A debug build resolves all its libraries from
  Nix with an empty environment.
- `haex-nix-gl` (in `.devshell/packages.nix`) runs one command with Nix's Mesa as its GL stack,
  the way nixGL does it on a host that is not NixOS: the EGL vendor file, the DRI and GBM folders
  and Mesa/GLVND on `LD_LIBRARY_PATH`. Mesa's drivers reach the GPU through the kernel alone.
  Run GUI commands through it, for example `haex-nix-gl pnpm tauri:dev`. It is per command, not
  part of the shell, so host programs started from the shell keep their own GL.
- The NVIDIA CUDA driver is the one library that still comes from the host, because it has to
  match the loaded kernel module. `haex-nix-gl` links only its files (`libcuda`,
  `libnvidia-ptxjitcompiler`, `libnvidia-nvvm`) into a folder under `$XDG_RUNTIME_DIR` and puts
  that folder on the search path, not the host's whole library folder. They need only an old
  libc.

Verified 2026-12-08 on CachyOS (COSMIC, Wayland, Intel UHD 770 and RTX A2000, host glibc 2.44):
`cargo test` links without workarounds, the local e2e scenario `create-and-unlock` passes, `pnpm
tauri:dev` renders on the Intel GPU (`/dev/dri/renderD128` held by the app and
`WebKitWebProcess`), and `cuInit` from a Nix process loads the host's `libcuda` (driver API 13.05).

### Agent rule: one shared cargo target for reviews and tests (v0.16.0)

Two items join `constitution.md`, both `SHOULD`s that install nothing. They answer a disk that
filled up twice on 2026-12-17: a worktree with its own reflinked `src-tauri/target` looks free on
btrfs, but every build in it forks gigabytes (`btrfs filesystem du -s` showed five feature
worktrees at about 58 GB of their own and the primary `debug/incremental` alone at 112 GB).

- Reviews, tests and CI-parity runs build in one target shared by all worktrees, without
  incremental builds, through haex-vault's `pnpm worktrees cargo`. `CARGO_INCREMENTAL=0` is not
  put into `.cargo/config.toml`, because `tauri dev` wants incremental builds.
- The shared target does not deduplicate test binaries: the workspace crate's hash includes its
  path, so each worktree and feature set links its own copy of every integration test.
  `shared/debug/deps` reached 526 GB (up to seven copies of one test, 0.5 to 3.7 GB each) and
  the free space fell from 137 GB to 64 GB in under an hour. `pnpm worktrees cargo` therefore
  also sets `CARGO_PROFILE_DEV_DEBUG=line-tables-only` (backtraces keep their lines), and the rule
  names the safe cleanup while the disk is low.

Needs haex-vault's `scripts/worktrees.ts` (haex-vault PR #1441).

## Links from the app under development (v0.16.1)

`.devshell/packages.nix` puts an `xdg-open` in front of the host's one (Linux only). An app
started from the devShell inherits its `LD_LIBRARY_PATH`; a host browser that inherits it too
loads Nix libraries against the host's libc and exits at once, without any error in the app. The
wrapper drops the variable and hands over to the next `xdg-open` on `PATH`.

### PipeWire for desktop control (v0.17.0)

`pipewire` provides `libpipewire` and its headers. haex-vault needs it to build and to run desktop control
on Wayland (spec 126): the pictures of the screen arrive over PipeWire.

### xkbcommon for desktop control (v0.18.0)

`libxkbcommon` is the other native library the desktop control library links (spec 126): it reads the
keyboard layout. Without it the linker stops at `-lxkbcommon`.

### ast-grep for the shared-rules check (v0.19.0)

`ast-grep` runs haex-vault's `pnpm check:shared-rules`, the check against own copies of rules that
must have one implementation. The behaviour molecule
[`com.github.haexmas.atoms.ast-grep`](../ast-grep/) deliberately installs no binary, so the
package belongs to haex-vault's own shell. CI installs the same version from PyPI.

