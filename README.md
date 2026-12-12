# Rust on the Motorola 6809

Rust compiler integration using [Mark Murray's LLVM-MC6809](https://github.com/markrvmurray/llvm-mc6809), with shared host/CoCo execution regressions. Rust's frontend and LLVM backend compile the Rust functions; C is used only for runtime transport and independent ABI checks.

The target order is **Disk BASIC → cartridge ROM → OS-9**. All three adapters use an original 6809 CoCo 1/2 with 64 KiB RAM. See [support and verification](docs/support.md) for current limitations; building a file alone never counts as a passing execution test.

## Reproduce

The current bootstrap supports Linux x86-64, including WSL2. It needs Python 3.10+, `venv`, a C/C++ compiler, GNU make, tar, and the system dependencies for XRoar (SDL2 development headers enable its graphical UI). CMake, Ninja, Rust bootstrap tools, and compiler sources are installed locally. Downloads require network access.

```sh
python3 tools/setup.py
python3 tools/setup_os9.py
python3 tools/build.py --jobs 4
python3 tools/smoke.py
```

`setup.py` installs XRoar 1.13.1 at `~/xroar/bin/xroar`, with sources at `~/xroar/src`. It does not use Snap rustup or install system packages. Source revisions and archive hashes are in [toolchain.lock.json](toolchain.lock.json).

Provide your existing CoCo ROM directory through `COCO_ROMS`. The local default is `/home/muriloq/ebdt/web-emulators/coco`; the required files are `bas13.rom`, `extbas11.rom`, and `disk11.rom`. ROMs are not distributed by this repository. `XROAR` overrides the emulator executable.

The LLVM build is substantial. It uses Release mode with `-O1` for host compiler build speed and memory use; this does not restrict optimization levels of generated 6809 programs. Start with four build jobs on a machine with 16 GiB RAM. Interrupted builds can be resumed.

## Tests and artifacts

```sh
python3 tools/smoke.py --host-only
python3 tools/smoke.py --target decb --case int_carry --opt 0
python3 tools/smoke.py --target rom --case memory_static
python3 tools/build.py --core-only --target rom
python3 tools/smoke.py --panic
python3 tools/test_backend.py
python3 tools/bringup.py
```

The default smoke command runs pipeline unit tests, compiler-interface checks, all shared cases at `-O0` and `-O2`, and the separate intentional-panic cases. It runs Disk BASIC `.dsk`, bare-metal cartridge `.rom`, then NitrOS-9 program modules on `.dsk`. OS-9 case jobs use four workers by default (`--jobs 1` serializes them); the earlier targets retain sequential debugger startup. Each target vector starts a fresh XRoar process and checks completion, vector identity, and output. Disk tests verify return to BASIC with the original stack and direct-page register. Cartridge tests verify stack restoration, a stack guard, and every mapped ROM byte; startup initializes RAM without BASIC calls. `--target decb`, `--target rom`, or `--target os9` selects one target. OS-9 additionally checks the child exit status, restored stack/DP/process base, binary result, and startup completion.

`bringup.py` independently reproduces the first constant-return milestone using an isolated `no_core` probe. It is not counted as core support or as a replacement for the shared suite. Target core is built from the pinned upstream sources using their `no_fp_fmt_parse` configuration; floating-point parsing/formatting is excluded. A local `no_i128_fmt` restriction also excludes 128-bit numeric formatting; its formatting trait implementations explicitly panic as unsupported. This is restricted core support.

Results are under `build/results/{decb,rom,os9}/CASE/OLEVEL/`, including sources, vectors, host output, compiler diagnostics, LLVM IR, assembly, object files, DECB binaries/disks or cartridge ELF/ROMs, XRoar logs, and result memory. Failures retain registers and nearby stack memory where the debugger remains available. Summary JSON records the actual execution status; an expected panic is retained as `PANIC_OR_TRAP` with a separate `verified` field.

Tests declare capabilities and explicit expected vectors in `tests/cases.json`. Enabled target capabilities are explicit in `tests/capabilities.json`; missing capabilities produce `UNSUPPORTED`. Pointer-width-dependent expectations are separate. No source parsing, source-to-C translation, allocation, formatting, OS service, or unwinding is used by the shared test bodies.

See [ABI/runtime](docs/abi-runtime.md) and [source provenance](docs/provenance.md).

## OS-9

`setup_os9.py` builds a minimal CoCo 1/2 Level 1 floppy from pinned NitrOS-9, ToolShed, and LWTOOLS sources. It writes `build/os9/boot.dsk`; it does not install system packages. Source pins and archive hashes are in `toolchain.lock.json`. The LLVM register-allocation blocker exposed by compiling core has been fixed, with minimal LLVM IR and a shared aligned-pointer execution regression.

```sh
python3 tools/smoke.py --target os9
python3 tools/smoke.py --target os9 --case abi_aligned_pointer
python3 tools/smoke.py --target os9 --panic
```

Each vector boots a fresh copy of the disk. A native supervisor forks the Rust program and collects its kernel exit status. Binary files transport six input bytes and four result bytes; a separate completion file proves startup finished. Independent assembly snapshots verify U, DP, S, and the code entry before/after the Rust call. Selected cases run the same module again with a resident padding module and a larger parent data allocation, requiring both child code and data to move.

The emulator has a 120-second simulated-time limit and 30-second wall limit per vector. The larger simulated budget allows floppy seeks and final file writes to complete; an output file alone never passes. Failure disks, logs, partial outputs, status packets, and location snapshots remain in the case directory. `OS9_BOOT_DSK` and `OS9_TOOL` override the boot image and disk utility; the tested configuration is the pinned Level 1 image. `OS9_DEBUG_HOLD` is an optional native adapter compile flag for debugger investigation, disabled in the regression suite.

`tools/os9_probe.py` preserves the earlier isolated no_core structural probes. They deliberately report execution as `UNSUPPORTED` and exit 2; use the shared smoke command above for core-backed execution tests.

See [implementation and verification notes](docs/implementation.md) for the integration choice, fixed backend bugs, and remaining limits.
