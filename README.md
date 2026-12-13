# Rust on the Motorola 6809

Rust compiler integration using [Mark Murray's LLVM-MC6809](https://github.com/markrvmurray/llvm-mc6809), with shared host/CoCo execution regressions. Rust's frontend and LLVM backend compile the Rust functions; C is used only for runtime transport and independent ABI checks.

The target order is **Disk BASIC → cartridge ROM → OS-9**. The original targets use a 64 KiB CoCo 1/2; later OS-9 profiles use a 512 KiB CoCo 3. Generated programs use the original 6809 instruction set on both. See [support and verification](docs/support.md) for current limitations; building a file alone never counts as a passing execution test.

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
python3 tools/smoke.py --group stress
python3 tools/differential.py --seed-count 2048 --jobs 8 --reuse-rom --minimize-on-failure
python3 tools/setup_cmoc.py --local-parser-tools
python3 tools/benchmark_host.py
python3 tools/benchmark.py --jobs 4 --repeat 3
python3 tools/report_benchmarks.py build/benchmarks
python3 tools/bringup.py
```

The default smoke command runs pipeline unit tests, compiler-interface checks, all shared cases at `-O0` and `-O2`, and the separate intentional-panic cases. It runs Disk BASIC `.dsk`, bare-metal cartridge `.rom`, then OS-9 program modules on the selected CoCo 1/2 and CoCo 3 disks. OS-9 execution uses four workers by default across cases and vectors (`--jobs 1` serializes execution; `--jobs 16` suits a larger machine); the earlier targets retain sequential debugger startup. By default, each target vector starts a fresh XRoar process and checks completion, vector identity, and output. Disk tests verify return to BASIC with the original stack and direct-page register. Cartridge tests verify stack restoration, a stack guard, and every mapped ROM byte; startup initializes RAM without BASIC calls. `--target decb`, `--target rom`, or `--target os9` selects one target. OS-9 additionally checks the child exit status, restored stack/DP/process base, binary result, and startup completion.

`bringup.py` independently reproduces the first constant-return milestone using an isolated `no_core` probe. It is not counted as core support or as a replacement for the shared suite. Target core is built from the pinned upstream sources using their `no_fp_fmt_parse` configuration; floating-point parsing/formatting is excluded. A local `no_i128_fmt` restriction also excludes 128-bit numeric formatting; its formatting trait implementations explicitly panic as unsupported. This is restricted core support.

Results are under `build/results/PROFILE/CASE/OLEVEL/`, including sources, vectors, host output, compiler diagnostics, LLVM IR, assembly, object files, DECB binaries/disks or cartridge ELF/ROMs, XRoar logs, and result memory. Failures retain registers and nearby stack memory where the debugger remains available. Summary JSON records the actual execution status; an expected panic is retained as `PANIC_OR_TRAP` with a separate `verified` field.

The [combined-feature stress coverage](docs/stress-tests.md) links every new source, states vector coverage and stack limits, and documents the isolated backend mutation experiment and bounded differential generator. O0 and O2 explicitly enable overflow checks by default; `--overflow-checks off` selects a separately recorded configuration.

The full seven-profile suite has 1,050 configurations and 14,354 target executions, including thousands of private disk boots. Use `--target`, `--case`, or `--group combinations`/`--group kernels` for focused iterations; the complete evidence audit requires all available profiles.

Tests declare capabilities and explicit expected vectors in `tests/cases.json`. Enabled target capabilities are explicit in `tests/capabilities.json`; missing capabilities produce `UNSUPPORTED`. Pointer-width-dependent expectations are separate. No source parsing, source-to-C translation, allocation, formatting, OS service, or unwinding is used by the shared test bodies.

The [6809 benchmark report](docs/benchmarks.md) explains calibrated cycle measurements, linked code/helper sizes, static RAM, and measured stack limits.

See [ABI/runtime](docs/abi-runtime.md) and [source provenance](docs/provenance.md).

## OS-9 profiles

`setup_os9.py` builds minimal pinned NitrOS-9 Level 1/2 floppy images and prepares the archived Tandy CoCo 3 distributions. It downloads the pinned CoCo 3 firmware and archived disks into ignored local directories; no firmware or OS binaries are committed. `COCO3_ROM` overrides the complete 32 KiB firmware image. Source URLs, archive members, and hashes are in `toolchain.lock.json`.

```sh
python3 tools/smoke.py --target os9                    # existing Level 1 profile
python3 tools/smoke.py --target os9 --os9-profile nitros9-l2
python3 tools/smoke.py --target os9 --os9-profile tandy-l2
python3 tools/smoke.py --target os9 --os9-profile tandy-l2-beta
python3 tools/smoke.py --target os9 --os9-profile tandy-windowing
```

Repeat `--os9-profile` to select several profiles. The default `--target all` includes Disk BASIC, cartridge ROM, and every available OS-9 profile in that order. `setup_os9.py --profile NAME` prepares just one profile. The Tandy beta needs a recorded CC3Go configuration change from `/H0/Cmds` to `/DD/Cmds` for floppy use; its CRC is regenerated. Its archive contains a DMK image despite a `.dsk` filename, so the runner preserves that format and mounts each private copy with a `.dmk` extension.

Each vector boots a fresh disk. A native supervisor forks the Rust program and collects its exit status. Binary files transport six input bytes and four result bytes. The shell then runs a separate completion command, avoiding a dependency on legacy `echo` implementations. Independent assembly snapshots check U, DP, S, and the code entry before/after the Rust call.

Level 1 relocation checks move virtual code/data addresses. Level 2 gives processes private address maps, often with U and DP equal to zero. Its snapshots also record the eight GIME user-task MMU banks. Selected cases rerun the exact same child module and vectors while a sleeping padding process occupies another data block. Both physical code and physical data mappings must move; the padding process is terminated and reaped afterward. Rust pointer width remains 16 bits.

On CoCo 3, the native completion program closes the completion file and reads the adapter strobe at `$FF7E`; XRoar then exits gracefully and saves the disk. The configured RS-DOS-only machines leave this read-only location unassigned. Every child-exit/result/completion/MMU check remains required. `OS9_COMPLETION_TRAP=0` disables this acceleration for diagnostic comparisons. Level 1 retains its echo completion path.

The emulator has a simulated-time/wall-time limit of 120/30 seconds for Level 1 and 240/60 seconds for CoCo 3, allowing legacy floppy operations to finish. Correct output alone never passes. Failure disks, logs, status packets, partial outputs, and snapshots remain in each case directory. `OS9_BOOT_DSK` and `OS9_TOOL` override the clean boot template and disk utility; the tested profiles use the pinned images. `OS9_DEBUG_HOLD` is an optional native adapter compile flag for debugger investigation.

True NitrOS-9 Level III remains explicitly unavailable: the pinned sources have no supported boot recipe, and the archived distribution is an upgrade kit requiring a compatible v1.22 base. `--os9-profile nitros9-l3` reports `UNSUPPORTED` and never counts as a runtime pass. The separately archived Tandy “Level 3” windowing distribution uses the Level II process ABI; it is not evidence of NitrOS-9 Level III support.

`tools/os9_probe.py` preserves the earlier isolated no_core structural probes. They report execution as `UNSUPPORTED` and exit 2; use the shared smoke commands above for core-backed execution.

See [implementation notes](docs/implementation.md), [ABI/runtime](docs/abi-runtime.md), and [support matrix](docs/support.md).
