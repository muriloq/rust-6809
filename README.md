# rust-coco

Release candidate **0.1.0-alpha.1**. [Instalação e qualificação em português](docs/pt-BR/release.md) · [English installation and release guide](docs/en/release.md).

Original project code is licensed under **MIT OR Apache-2.0**; see [third-party notices](THIRD-PARTY-NOTICES.md). Firmware and OS disks are excluded from distributions.

## Rust on the Motorola 6809

Rust compiler integration using [Mark Murray's LLVM-MC6809](https://github.com/markrvmurray/llvm-mc6809), with shared host/CoCo execution regressions. Rust's frontend and LLVM backend compile the Rust functions; C is used only for runtime transport and independent ABI checks.

The target order is **Disk BASIC → cartridge ROM → OS-9**. The original targets use a 64 KiB CoCo 1/2; later OS-9 profiles use a 512 KiB CoCo 3. Generated programs use the original 6809 instruction set on both. The recorded 2026-12-13 backend campaign verified **1,330 O0/O2 configurations and 31,056 target executions**. The newer [std qualification](docs/std-next-increment.md) covers Disk BASIC, HDB-DOS and OS-9 separately. See [support and verification](docs/support.md) for scope and limitations; building a file alone never counts as a passing execution test.

[Combined std stress and CI](docs/std-stress-and-ci.md) adds native `u64 / 10`
using 6809 `MUL`, seeded collection/file/call workloads, calibrated observation
of S and Rust heap peaks, and all four CoCo 3 OS-9 profiles. The fast local gate
is `python3 tools/ci.py quick --output build/ci-quick`; the complete campaign is
`python3 tools/ci.py full --output build/ci-full --jobs 4`.

For a CoCo 1/2 with 64 KiB, the [compact OS-9 Level 1 suite](docs/os9-l1-compact-tests.md)
provides smaller collection/file workloads and the full f64 boundary corpus
with a freestanding entry adapter. The [bounded profile, memory measurements and
record-sorting utility](docs/os9-l1-profile-and-tools.md) expand this to 28 O0/O2
configurations, including streaming files, `String` and `Rc`.
The [subsequent std f64 reduction](docs/os9-l1-f64-std.md) brings the current
Level 1 matrix to 32 configurations, with an ordinary Rust main/std I/O f64
parser case verified at O0/O2 within 64 KiB.

The [critical-section, IRQ/FIRQ and driver gate](docs/interrupts-and-drivers.md)
adds BASIC-backed console/keyboard/joystick/DAC services and OS-9 kernel device
queries, with external `.S` glue and independent register/stack probes:
`python3 tools/test_interrupts.py --output build/firmware-check`.
This gate is mandatory in CI `smoke`/`full` and includes simultaneous IRQ/FIRQ,
repeated hook lifetimes, audio/joystick interaction, Cargo applications and real
OS-9 keyboard press/release with independent redirected binary input.

## CoCo libraries / Bibliotecas CoCo

The four `no_std` libraries separate platform services, drawing, video ownership
and terminal behavior. `coco-runtime` and the default `coco-console` have no graphics
dependency. Fonts and `embedded-graphics` integration are optional.

[Documentação completa em português](docs/pt-BR/index.md) ·
[Complete English documentation](docs/en/index.md) ·
[Complete Rust programs](docs/en/examples.md) ·
[Migration from the original console](docs/en/migration.md)

[All-RAM HDB-DOS applications](docs/en/all-ram.md) preserve firmware workspace
while running with ROM unmapped. Use `--all-ram` with the Cargo wrapper. The
optional runtime `swap` feature provides whole-buffer checkpoints and a
caller-sized page cache; [disk-backed storage](docs/en/swap.md) documents both.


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
python3 tools/smoke.py --target decb --parallel-machines --jobs 8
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

The default smoke command runs pipeline unit tests, compiler-interface checks, all shared cases at `-O0` and `-O2`, and the separate intentional-panic cases. It runs Disk BASIC `.dsk`, bare-metal cartridge `.rom`, then OS-9 program modules on the selected CoCo 1/2 and CoCo 3 disks. OS-9 execution uses four workers by default across cases and vectors (`--jobs 1` serializes execution; `--jobs 16` suits a larger machine); the earlier targets run cases sequentially unless `--parallel-machines` explicitly enables concurrent cases with private images, logs and debugger ports. By default, each target vector starts a fresh XRoar process and checks completion, vector identity, and output. Disk tests verify return to BASIC with the original stack and direct-page register. Cartridge tests verify stack restoration, a stack guard, and every mapped ROM byte; startup initializes RAM without BASIC calls. `--target decb`, `--target rom`, or `--target os9` selects one target. OS-9 additionally checks the child exit status, restored stack/DP/process base, binary result, and startup completion.

`bringup.py` independently reproduces the first constant-return milestone using an isolated `no_core` probe. It is not counted as core support or as a replacement for the shared suite. Target core is built once per target from pinned upstream sources and shared byte-for-byte between no_std and std, with the size-oriented exact decimal parser and real f32/f64 formatting enabled. See [the executable qualification matrix and memory limits](docs/unified-core.md). Native u128/i128 arithmetic and decimal Display are now included, with a small MC6809 byte-limb formatter. Upstream alloc is built with fallible allocation APIs and a bounded arena. This remains restricted core/alloc support.

Results are under `build/results/PROFILE/CASE/OLEVEL/`, including sources, vectors, host output, compiler diagnostics, LLVM IR, assembly, object files, DECB binaries/disks or cartridge ELF/ROMs, XRoar logs, and result memory. Failures retain registers and nearby stack memory where the debugger remains available. Summary JSON records the actual execution status; an expected panic is retained as `PANIC_OR_TRAP` with a separate `verified` field.

The [combined-feature stress coverage](docs/stress-tests.md) links every new source, states vector coverage and stack limits, and documents the isolated backend mutation experiment and bounded differential generator. O0 and O2 explicitly enable overflow checks by default; `--overflow-checks off` selects a separately recorded configuration.

The current seven-profile manifest contains 1,330 configurations and 31,056 target executions, including thousands of private disk boots. See the support document for audited results. Use `--target`, `--case`, or `--group combinations`/`--group kernels` for focused iterations; the complete evidence audit requires all available profiles.

Tests declare capabilities and explicit expected vectors in `tests/cases.json`. Enabled target capabilities are explicit in `tests/capabilities.json`; missing capabilities produce `UNSUPPORTED`. Pointer-width-dependent expectations are separate. There is no source-to-C translation or custom Rust parser. Separate groups now exercise bounded allocation and real core integer formatting. Runtime-specific hardware/OS service tests have their own adapters; unwinding remains unsupported.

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

## New compiler and application support

See [software binary128](docs/f128.md), [Cargo application builds](docs/applications.md), [bounded runtime/core/alloc additions](docs/runtime-library.md), and the [Z80 benchmark baseline and charts](docs/z80-benchmarks.md). These documents separate executed coverage from unsupported scope. The support document retains the 2026-12-12 baseline separately.

The [CoCo terminal library](docs/console.md) adds ANSI cursor/erase/scroll commands,
manual horizontal panning, editable bitmap fonts, VDG/SG/PMODE renderers and raw
keyboard input for HDB-DOS and OS-9 Level 1/2.

Console I/O, formatting, OS-9 files and scheduler services are documented in
[CoCo platform services](docs/services.md). Build the example in `examples/services`
and run its shared platform regressions with
`python3 tools/test_services.py --output build/services-check --jobs 8`.

The expanded `std`-style services include real alloc collections, configurable
heaps and panic/OOM reports, standard console handles/macros, and Disk BASIC /
OS-9 files and directory iteration. Run
`python3 tools/test_expanded_services.py --output build/expanded-check --jobs 8`.
See [platform services](docs/services.md) for the supported optimization matrix
and current compiler/memory limitations.

### Disk BASIC standard library

A real `std` sysroot now supports ordinary `fn main()` programs on a 64 KiB CoCo,
including collections, allocation, software floating point, buffered I/O,
RS-DOS files, paths, descriptors and panic reporting. Process/environment,
time, synchronization, threads, networking and unwinding remain excluded.

```sh
python3 tools/build_std.py
python3 tools/rustc_std.py tests/std/main_vec.rs --output build/std-hello
python3 tools/test_std.py --output build/std-regression
```

Load the resulting `.dsk` in XRoar and `RUN"TEST"`. See
[the std port](docs/std-diskbasic.md) for Cargo, the RAM-mode staging adapter,
optimization profiles, platform limits and verified execution evidence.

### OS-9 standard-library platform and complete qualification

```sh
python3 tools/build_std.py --platform os9
python3 tools/test_std_os9.py --output build/std-os9-new --profile nitros9-l2 tandy-l2 --opt 0 2 --jobs 4
python3 tools/qualify_std_release.py --output build/qualification-new --jobs 4
```

The [2026-12-14 qualification](docs/std-qualification-2026-12-14.md) audits
352 std host and 352 target executions across Disk BASIC, HDB-DOS and the two
OS-9 Level II profiles, plus ROM regressions and recalibrated kernel benchmarks.
[Updated charts](benchmarks/charts/README.md) include the separately measured
OS-9 decimal parser. Physical hardware validation remains pending.

The [binary stdin regression gate and automatic std API inventory](docs/std-api-and-stdin.md)
cover redirected byte streams, real OS-9 Enter input and compiler-resolved public
API paths. Generate Markdown/CSV/JSON reports with
`python3 tools/std_api_inventory.py --output build/std-api-check --jobs 4` after
building both std sysroots. The standard smoke command runs both gates.

[OS-9 std services and behavioral contracts](docs/os9-std-services.md) cover
CRT arguments, kernel working directories, verified permissions and shared
binary/UTF-8/EOF/allocation-recovery tests. Run
`python3 tools/test_std_contracts.py --output build/std-contracts-check --jobs 4`.
CI also checks the reviewed API baseline and associates audited execution cases
with the inventory without treating declaration counts as full std support.

The no_std/std [shared service layer](docs/shared-services.md) reuses native file descriptors, CRT arguments and OS-9 process services. Run `python3 tools/test_shared_services.py --output build/shared-services-check --jobs 4` to qualify HDB-DOS/DECB and NitrOS-9 I/II, excluding ROM and Level III.

Optional HDB-DOS [software atomics and Arc](docs/atomics-and-arc.md) use the existing IRQ/FIRQ exclusion glue, with a bounded deferred-release queue for interrupt-owned handles. Run `python3 tools/test_atomics.py --output build/atomics-check --jobs 2`. OS-9 supports private-process atomics after exclusive signal-adapter installation; callbacks are explicitly polled. Run `python3 tools/test_os9_atomics.py --output build/os9-atomics-check --jobs 4` for NitrOS-9 I/II qualification.

Current HDB-DOS/NitrOS-9 I/II `no_std` qualification:

```sh
python3 tools/test_no_std.py --output build/no-std-check --jobs 4
```

[Scope, combination cases and core/alloc gaps](docs/no-std-qualification.md). The [bounded core/alloc API gate](docs/no-std-api-execution.md) adds String/BTreeMap/deque/heap, iterators, intrinsics and packed/aligned layout checks: `python3 tools/test_no_std_api.py --output build/no-std-api-check --jobs 4`.

The [expanded allocator, deferred-Arc/interrupt, and std file-edge qualification](docs/next-core-std.md) records the additional combinations, typed API witnesses, XRoar memory measurements, unsupported probes, and the current limits. f64/f128, ROM apps, NitrOS-9 III, and physical CoCo validation are excluded from that increment.

Allocator OOM/reuse, collection differential generation and measured resource ceilings: `python3 tools/test_alloc_stress.py --output build/alloc-check --jobs 4`. See [cases, scope and verified results](docs/alloc-stress.md). The [expanded v5 qualification](docs/alloc-expanded-v5.md) uses 32 seeds, measures all vectors and reduces the largest observed stack peak to 997 bytes.
