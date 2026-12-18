[Português](../pt-BR/release.md) · [English](../en/release.md)

# rust-coco 0.1.0-alpha.1

This alpha targets Linux x86-64, including WSL2. It includes the four CoCo
libraries and a patched Rust/LLVM compiler. Standard Rust installations do not
provide the MC6809 target. APIs may change during the alpha series.

## Install the compiler SDK

Extract `rust-coco-0.1.0-alpha.1-linux-x86_64.tar.gz` into a writable directory.
Run these commands there; no system installation or root access is required:

```sh
./rust-coco --version
./rust-coco install-runtime --jobs 4
./rust-coco doctor
./rust-coco build --manifest-path examples/runtime-io/Cargo.toml --target decb --release --output build/hello
```

The external MC6809 runtime is fetched from the locked upstream release with
SHA-256 verification. Native helpers are then built locally; LLVM/rustc are
already built. `--archive /path/to/mc6809.tar.xz` accepts the same verified
archive offline. The SDK contains pure Rust core/alloc, sources, licenses and
checksums, but no native runtime ROM images, OS disks or emulator. Review
[third-party notices](../../THIRD-PARTY-NOTICES.md).

For the bounded std port:

```sh
./rust-coco prepare-std --platform decb
./rust-coco std --manifest-path examples/std-hello/Cargo.toml --release --output build/std-hello
```

Use `RUN "TEST"` with the generated Disk BASIC disk. See [getting started](getting-started.md)
for OS-9 copying, firmware/emulator prerequisites and video memory reservations.
The source archive instead uses the full [source bootstrap](../../README.md#reproduce).

## Supported scope

| Area | Alpha contract |
|---|---|
| Primary targets | Disk BASIC/HDB-DOS on 64 KiB CoCo 1/2; NitrOS-9 L1/L2 |
| Additional compiler profiles | ROM and Tandy profiles as recorded by the qualification matrix |
| Rust | core/alloc and partial bounded std; panic abort |
| Graphics | Physical mode layouts; OS-9 presentation depends on driver and machine |
| Console | Practical ANSI subset; bitmap pt-BR and styles; native VDG limitations |
| All-RAM | Firmware workspace retained; IRQ/FIRQ masked; explicit swap/cache |
| Hardware | Emulator-qualified; physical execution pending |

Release builds (`--release`) are the documented application profile. This is
not complete upstream std, VT100/xterm emulation or uniform OS-9 video support.
Level 1 excludes BASIC09 `hypot`, `gamma` and `ln_gamma`.

## Maintainer qualification

Commit all changes before running the release gate. The gate records one clean
commit and rejects source changes before export. It runs the existing full
compiler/std campaign plus the library, all-RAM and viewer checks, creates the
archives, then installs a fresh extracted SDK and rebuilds/executes its examples.

```sh
python3 tools/qualify_release.py --output build/release-alpha --jobs 4
```

Only a final `PASS` and `artifacts/release-ready.json` qualify the candidate.
`package_release.py` alone produces an unpromoted candidate, even after CI.
Archives include checksums and a file manifest; final SDK testing is recorded
beside them. Publishing and remote pushes are separate actions. Preserve failed runs. The complete gate can take several hours. To resume an
interrupted run, repeat the command with `--resume`. The commit, source and
toolchain inputs must match; completed checkpoints are reused only after their
logs and output bytes are verified. OS-9 matrices also audit individual completed
executions. Partial reports never qualify a release; changed inputs require a
fresh output directory.

For a metadata-only correction after completed compiler/std tests, `--campaign
build/previous-candidate/ci` reaudits the retained executions against current
sources, compiler and artifact bytes. Any stale evidence fails the gate. The new
candidate still runs every integration gate, including API, input, firmware,
all-RAM, libraries and the extracted SDK. The reports record the evidence origin.

The extracted-SDK gate requires `bubblewrap` (`bwrap`). Compilation runs with the original repository hidden and networking disabled; the verified native-runtime archive is supplied explicitly. Emulator execution uses the maintainer runner outside that namespace.

Cargo debug builds keep application O0/debug information, use an optimized
`libm` dependency and disable incremental code generation to avoid unsupported
wide-integer helper lowering. See [application builds](../applications.md).
