# Support and verification

The target order is Disk BASIC, cartridge ROM, then OS-9. Coverage is bounded by
[actual case sources and input vectors](../tests/cases.json), not by a feature
name. [Stress and combination coverage](stress-tests.md) documents the vectors,
independent native probes and known limits. The default is a working **restricted
no_std Rust toolchain**. Optional [Disk BASIC](std-diskbasic.md) and
[OS-9](std-os9.md) std sysroots add selected upstream standard-library modules
and native platform services. This is not unrestricted Rust/std compatibility.

| Capability | Verified coverage or current limit |
| --- | --- |
| Constants, arguments, locals, calls, nested calls | Shared runtime-vector cases, bounded recursion and nested function-pointer calls |
| Carry/borrow, wrapping, signed/unsigned comparisons, casts | Explicit boundaries; overflowing value+flag, checked and saturating u16 add/sub/mul; signed saturating add/sub/mul; signed quotient/remainder sign matrix |
| Branches, long branches, loops, match, short circuit | Both outcomes, zero/one/many iterations, nonlinear swaps/rotations, four-word joins, nested break/continue/early return, comparisons held across a clobber call |
| References, arrays, slices, struct mutation | Shared memory cases; explicit unaligned u16/u32 operations and byte/guard checks |
| Copy overlap and boundaries | Lengths 0,1,2,3,7,8,15,16,31,32,127,128,129; both directions and identical pointers; every byte checked |
| Actual page crossing | Runtime address/length checked independently; page-distinguishing fill, all copied/untouched bytes and guards |
| Native std u64 division by ten | Radix-256 helper using original 6809 MUL; 2,560 digit states and 534 full-width vectors; independent assembly ABI probe and deliberate arithmetic mutation |
| Combined std stress | Seeded runtime-vector workloads combine calls/joins, Rc/RefCell/Vec, both maps, formatting/parsing and exact 257-byte file/seek/rename oracles; see [commands and scope](std-stress-and-ci.md) |
| User-main memory peaks | Calibrated instruction-boundary S observer and Rust arena counters; excludes CRT, OS-9 common kernel page/IRQ frames and C/OS allocation; no whole-machine peak claim |
| ABI pressure and stack | Sixteen live mixed-width values across calls/helpers; decoded positive/negative frame addressing boundaries; 1,024–3,071 calls with independent S/U/return checks; bounded recursive local-array preservation |
| OS-9 inlined aligned frames | [Loaded pointer comparison fix](os9-aligned-frames.md); minimal LLVM regression plus real inlined arena, O0/O2, NitrOS-9 I/II |
| Mixed arguments and aggregate ABI | Ten mixed arguments; independent eight-word-plus-witness assembly probe; byte aggregates 1,2,3,4,5,7,8,9 including nested 4+5, C caller checks every returned byte; arbitrary layouts/variadics are not claimed |
| Wider arithmetic | u32 boundary/shift/division matrices plus existing u64/helper cases; native u128/i128 basic arithmetic, comparisons, shifts/rotations, casts and helper-call chains; all 128 result bits checked |
| Option, Result, generics, traits, drop | Explicit shared lowering cases; no exhaustive Rust language coverage claim |
| Pointer width, native layout, endianness | Separate target expectations; no assumed host/target default struct equivalence |
| Panic | Separate bounds, division-by-zero and signed MIN/-1 cases; Rust handler marker required, plus exit 101 on OS-9 |
| Layout, ABI IR, instruction subset | Compiler-interface checks, retained-operation checks, and actual generated-code execution |
| Integrated kernels | CRC-16, insertion sort, sieve, fixed-point update and bounded bytecode interpreter; all have literal expected vectors |
| Differential generation | Historical 2,048-program integer campaign; current grammar v2 adds references, aggregates, payload enums, cross-crate and indirect calls: 256 ROM programs, with the first 32 replayed on each of DECB and OS-9; 320 program/transport combinations and 3,840 target executions audited on the current compiler |
| Restricted core/alloc | [Shared float-enabled core](unified-core.md) for no_std/std, with explicit f32/f64 parsing/formatting execution and memory matrix; native 128-bit decimal Display; real bounded alloc; unrestricted core/std is not claimed |
| Software binary128 | Native Rust add/sub/mul/div and standalone four-mode/exception API; see [full-bit verification](f128.md); no native floating instructions |
| IRQ/FIRQ and firmware drivers | [Critical sections, simultaneous IRQ/FIRQ, repeated hook lifetimes, BASIC console/keyboard/joystick/DAC, independent CPU/DP/stack/canary checks, OS-9 press/release/SS.Ready and redirected binary input](interrupts-and-drivers.md); mandatory smoke/full CI gate, `.S` glue, no user-space OS-9 interrupt masking |
| Runtime library/hardware | [Bounded wide integers, decimal formatting, reclaimable heap, ROM VSYNC IRQ/text/keyboard/DAC and OS-9 services](runtime-library.md); scope and test limits are explicit |
| Unsupported scope | Unverified integer intrinsics/layouts, unqualified floating operations (including the documented binary128 limits), unwinding, threads and Rust inline assembly; selected std platform services are qualified separately |
| OS-9 scope | Startup, binary file I/O, fork/wait/signal, process storage/MMU preservation and relocation probes; broad OS API compatibility is not claimed |
| True NitrOS-9 Level III | UNSUPPORTED: archived upgrade kit needs a compatible bootable base; the Tandy windowing archive's Level 3 label is not Level III kernel support |

## Backend campaign, 2026-12-13

The current-source audit passes **1,330 configurations and 31,056 target
executions** at O0/O2, with overflow checks enabled at both levels. These include
70 verified expected Rust panics and 130 unchanged-module relocation replays.
All 75 pipeline unit tests, five runtime-library host tests, and focused backend
checks pass. Patch generation reproduces the built Rust/LLVM sources exactly
from pinned inputs and is idempotent; this was checked in an isolated directory.

| Target/profile | Configurations | Verified vectors |
| --- | ---: | ---: |
| Disk BASIC, CoCo 1/2 | 190 | 4,418 |
| Cartridge ROM, CoCo 1/2 | 190 | 4,418 |
| NitrOS-9 Level I, CoCo 1/2 | 190 | 4,444 |
| NitrOS-9 Level II, CoCo 3 | 190 | 4,444 |
| Tandy Level II, CoCo 3 | 190 | 4,444 |
| Tandy beta, CoCo 3 | 190 | 4,444 |
| Tandy windowing, CoCo 3 (Level II ABI) | 190 | 4,444 |

Additional checks pass separately: 12,800 full-bit binary128 target calls;
6,420,480 portable host comparisons, 1,605,120 GCC comparisons and 2,560 native
Rust comparisons; 256 distinct generated bodies over 320 program/transport
combinations (3,840 target executions); six Cargo body checks and six actual
packaged-product entry checks; and the dedicated hardware/OS-service cases.
Deliberate binary128 result corruption, IRQ scratch-restore corruption and
allocator deallocation omission are detected. All 128 contended debugger
startup executions pass with the port-reservation lease.

The five-kernel benchmark refresh passes 1,572 correctness and 198 calibrated
timed executions across Rust/LLVM C/CMOC. The independent Z80 C baseline passes
786 correctness and 99 timed executions; [charts and limitations](z80-benchmarks.md)
preserve the different CPUs, compilers and clock scenarios.

```sh
python3 tools/smoke.py --parallel-machines --jobs 8
```

The [compact verification record](../tests/results/2026-12-13.json) preserves
counts, source fingerprints, known limitations and evidence paths. Full local
artifacts remain under `build/verified-smoke`, with explicit library/source
refreshes in `build/library-final` and `build/reclaim-final`. Original BSS
WRONG_RESULTs, the inlined OS-9 register-allocation diagnostic, 51 wall-timeout
vectors and two proven debugger bind failures remain intact. The audit lists
all 41 source refresh/retry selections; current semantic failures cannot be
hidden by an unchanged-source passing rerun. Timeout/bind retries use identical
binaries and unchanged limits.

```sh
python3 tools/report_results.py --results-dir build/verified-smoke --overlay build/library-overlays --overlay build/reclaim-final --runner-retry build/runner-retries-final
```

## Historical verification, 2026-12-12

The suite has **72 ordinary cases and three separate panic cases** at O0/O2,
with overflow checks explicitly enabled at both levels. Each target has 150
configurations and 2,032 base vector executions. Each OS-9 profile adds 26
unchanged-module relocation replays, for 2,058 executions. Level I compares
virtual locations; Level II compares physical MMU mappings while retaining
16-bit process pointers. All **36 pipeline unit tests** and focused compiler
checks pass.

The complete available suite passed the source audit at that revision. Later compiler/library changes require fresh evidence, recorded separately in the new runtime documents.

| Target/profile | Passed configurations | Verified target vectors |
| --- | ---: | ---: |
| Disk BASIC, CoCo 1/2 `.dsk` | 150 / 150 | 2032 / 2032 |
| Cartridge, CoCo 1/2 `.rom` | 150 / 150 | 2032 / 2032 |
| NitrOS-9 Level I, CoCo 1/2 | 150 / 150 | 2058 / 2058 |
| NitrOS-9 Level II, CoCo 3 | 150 / 150 | 2058 / 2058 |
| Tandy OS-9 Level II 02.00.01, CoCo 3 | 150 / 150 | 2058 / 2058 |
| Tandy OS-9 03.00.02 beta, CoCo 3 (DMK) | 150 / 150 | 2058 / 2058 |
| Tandy windowing distribution, CoCo 3 (Level II ABI) | 150 / 150 | 2058 / 2058 |
| Total | 1050 / 1,050 | 14,354 / 14,354 |

A complete run includes **42 expected Rust panics** and **130 extra relocation
executions**. Native abort, unrelated nonzero exit, missing output or emulator
termination cannot satisfy a Rust panic or a normal result. Host execution is
additional evidence, not the primary expected-output oracle.

```sh
python3 tools/smoke.py
```

A compact [verification record](../tests/results/2026-12-12.json) preserves audited counts and source fingerprints. Full diagnostics and executable artifacts stay local.

Current local evidence is under `build/steps14-final`, with corrected native
probe reruns in `build/patched-native-abi`. The bundled Clang's embedded backend
miscompiled a live by-value struct pointer in the new mixed-argument C callee.
The corrected path uses Clang IR and the same patched LLVM backend as Rust;
inputs and expected results are unchanged. The initial failures remain intact.
The audit only replaces stale source, runtime dependency or case configuration with an explicitly
supplied rerun, lists every replacement, and checks the current source/vector
hashes, compiler library, flags, completion, outputs and retained operations.
It refuses to replace a failure for the same current source and configuration.

```sh
python3 tools/report_results.py --results-dir build/steps14-final --overlay build/patched-native-abi
```

`verified-summary.json` contains audited totals and all selected evidence paths.
Full logs are `build/steps14-full-decb.log`, `build/steps14-full-rom.log`,
`build/steps14-full-os9.log` and `build/patched-native-abi.log`.

## Differential and oracle checks

The seeds 0..2047 campaign passed **24,576 host and 24,576 cartridge executions**.
All 2,048 optimized programs retain calls, indexed memory and 8–18 word PHIs.
Artifacts are in `build/differential-2048`; `tools/report_differential.py` audits
source reconstruction, distinct source bodies, literal/results, compiler/ROM
hashes, stack return, result guards and optimized-operation coverage.

The isolated XOR-encoding mutant produced WRONG_RESULT at O0/O2 with normal
completion. Automatic reduction took seed 0x6809 from twelve operations to zero,
retaining a failing base expression with the same inputs/optimization. The exact
minimized source was executed with the mutant and then passes with the original
backend. Every attempt remains in `build/reducer-proof`. The earlier isolated
carry mutant still demonstrates pressure-vector failures at both levels.
The historical campaign used this LLVM library (before binary128 lowering):
`59333cd414f5c0d6e80a66be109a2bbc3e573f3b63175e6da23f35a5414011c6`.

These are bounded tests, not a proof that every supported Rust program is
correct. Broader layouts, additional generator grammars/seeds, combined long
branches and a larger core subset remain useful next work.

## Benchmarks and limits

[The benchmark report](benchmarks.md) compares the five kernels with independent
LLVM C and CMOC 0.1.102 implementations on the same emulated 6809. It documents
calibration, actual operands/results, O0/O2, code/helpers/static RAM and traced
peak stack during kernel execution. A [Z80 SDCC baseline](z80-benchmarks.md) now covers the same C kernels. Physical CoCo
hardware validation and true NitrOS-9 Level III runtime success remain unverified.

## Explicit infrastructure retries

Concurrent profile campaigns have separate compiler-check directories. XRoar
startup now holds a cross-process lease from port reservation through debugger
acknowledgement and selects listener ports outside the usual client ephemeral
range. This fixes the two captured bind collisions from the first parallel disk
run. The permanent contention regression executes dynamic-input code 128 times
at O0/O2 with eight workers; every result, return and guard is checked.

Host load can still exhaust the existing emulator wall timeout. Original failures
remain in their evidence directories. These explicit commands replay only failed
vectors, preserving binaries, inputs, flags, simulated budgets and wall limits:

```sh
python3 tools/retry_os9_execution.py build/results/os9/CASE/O2 --output build/retries --jobs 2
python3 tools/retry_decb_bind.py build/results/decb/CASE/O2 --output build/retries
python3 tools/report_results.py --results-dir build/results --runner-retry build/retries
python3 tools/test_parallel_startup.py --source-results build/results --output build/startup-check --jobs 8
```

OS-9 retries accept recorded TIMEOUTs. DECB retries require original XRoar logs
proving a debugger bind failure; generic RUNNER_ERRORs cannot be replaced. The
audit fingerprints every original failure, module/disk and retry vector file.
Already verified vectors stay unchanged; paired relocation cases rerun both
layouts. All normal completion, output and ABI checks still apply. WRONG_RESULT,
unexpected PANIC_OR_TRAP, changed flags/compiler/binaries, and failed retries
cannot pass through this mechanism.

`--overlay` handles changed source, runtime dependencies or case configuration,
and explicit refreshes of previous PASS records. A refreshed failure stays a
failure. Every replacement is listed, and current dependencies are fingerprinted.

Platform services are available through `coco_runtime::{io,fs,time}`; see
[services.md](services.md) for the per-platform matrix, limitations, and execution
command. This is a restricted `std`-style API for `no_std` programs, not an
upstream Rust `std` implementation. Disk BASIC sequential files, whole-file
helpers and flat directory iteration are now available; see the documented
64 KiB machine/16 KiB application-region limits and supported optimization matrix.

## Disk BASIC std platform

The isolated [std sysroot](std-diskbasic.md) adds ordinary Rust entry points,
real upstream core/alloc/collections/path/ffi/I/O modules, scalar software math,
reclaiming allocation, native RS-DOS files/descriptors and abort diagnostics.
The selected exclusions are environment/process management, time,
synchronization (including Arc), threads, networking and unwinding. Flat-volume
operations that RS-DOS cannot represent return explicit errors; backtraces
report Unsupported. This is a constrained platform port, not upstream Rust
support or a guarantee that arbitrary Rust software fits in CoCo memory.

O0/O2 executions, explicit input/oracle data and capability requirements are
recorded by `tests/std/cases.json` and `tools/test_std.py`. The O0 application
uses the compact debug profile: local functions retain O0 MIR and LLVM optnone,
while dependencies and upstream generic instantiations use Oz. Ordinary O0
without that policy remains available through `--no-compact-std`. Static-stack
allocation remains enabled, including the regression for unreachable O0 functions.
All builds retain the same
memory limits; no link or runner failure counts as execution success.

## OS-9 std and reproducible qualification

The [OS-9 std platform](std-os9.md) shares the Rust core/alloc/collections and
software math sources, with native paths, directories and kernel file handles.
The dedicated manifest has 42 cases, including directory-removal compatibility
with Tandy Level II. Its declared qualification matrix is O0/O2 on NitrOS-9
Level II and Tandy OS-9 Level II. Other boot profiles' backend results do not
establish std-platform qualification for those profiles.

The full scripted command is:

```sh
python3 tools/qualify_std_release.py --output build/qualification-new --jobs 4
```

It runs unit/backend checks, rebuilds both std sysroots, executes and audits the
three std storage/platform campaigns, checks host C kernels with UBSan, measures
Rust/LLVM C/CMOC kernels, checks normal/panic ROM regressions, and profiles decimal
parsing. `--std-only` limits the command to the std campaigns. Every campaign
uses a fresh output directory; failures and blocked dependent stages remain
visible in `summary.json`. No physical hardware is accessed.

## Bounded Level 1 workloads

The [64 KiB profile and file utility](os9-l1-profile-and-tools.md) cover explicit
O0/O2 executions on CoCo 1/2 NitrOS-9 Level 1: core f64 parsing, split map/file
combinations, streamed 129/257-byte files with String/Rc/RefCell/Vec, and bounded
stable binary-record sorting. Per-process size limits and instruction-boundary
stack/physical-page measurements are distinct checks. These tests do not imply
that arbitrary std applications fit 64 KiB or that the full std API is supported.

The [ordinary std f64 entry](os9-l1-f64-std.md) now executes the complete
21-vector/15-special-input parser corpus on Level 1 at O0/O2, with std console
I/O and default panic reporting. Its numerical O0 body remains optnone; the
test adapter is a separate Oz Rust crate. The generated module plus declared
data fits the explicit budget, and measured main stack fits its reservation.

## Automatic API inventory and binary input

[Binary stdin and the API inventory](std-api-and-stdin.md) document byte-exact
OS-9 redirected reads, real-terminal CR handling and the shared host/CoCo
regressions. `tools/std_api_inventory.py` inspects actual target rustc metadata
and pinned upstream declarations, retaining unsupported and unresolved APIs
explicitly. API presence is separate from execution correctness; the report
includes namespaces, reviewed semantic restrictions and compile-probe evidence.

The [OS-9 std services and behavioral contracts](os9-std-services.md) add actual
CRT arguments, data-directory changes and verified file-attribute changes, with
an older-kernel fallback and explicit Level I budgets. The API inventory now
includes fields/ADT alias members, target cfg evaluation, typed probes and a CI
baseline of metadata signatures/generic bounds; audited bounded execution is
reported separately from API presence.

## Consolidated no_std gate

[One command and exact scope](no-std-qualification.md) cover HDB-DOS and
NitrOS-9 I/II, including combination tests, bounded differential generation,
software atomics/Arc and a compiler-resolved core/alloc qualification inventory.
See its campaign record for the current compiler execution totals.

The [allocator/resource qualification](alloc-stress.md) verifies selected fallible Vec/String/VecDeque operations, real exhaustion, fragmentation/reuse and generated collection/closure/drop combinations. Its stack/heap measurements have per-profile O0/O2 regression ceilings. This remains bounded no_std evidence; concurrent allocation, unwinding and physical mini IDE validation are not claimed.
