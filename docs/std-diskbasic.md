# Disk BASIC standard library port

This port builds a real `std` sysroot crate for the pinned rustc and LLVM-MC6809.
Applications use an ordinary `fn main()`, the standard prelude, `std::` imports,
and the usual allocation and formatting macros. They do not supply a panic
handler, allocator or assembly entry point. This is a platform fork of selected
upstream standard-library modules with a Disk BASIC platform layer; it is not
an upstream-supported Rust target or a claim that arbitrary Rust software fits
on a CoCo.

## Build

An optional [HDB-DOS/mini-IDE profile](hdbdos.md) runs the same `.dsk` pipeline
through an IDE cartridge. Current-source qualification records 90 host/CoCo
executions on Disk BASIC and 92 on HDB-DOS, all passing, including independent
disk decoding and a rejected missing-output mutant. Reports:
`tests/results/std-storage-decb-2026-12-13.json` and
`tests/results/std-hdbdos-2026-12-13.json`. Physical CoCo 1/2 mini-IDE execution
is still pending; a fresh-nonce image and verification protocol are provided.

Build the existing pinned compiler/runtime first as described in README.md.
Then:

```sh
python3 tools/build_std.py
python3 tools/rustc_std.py tests/std/main_vec.rs --output build/std-hello
# Or an ordinary Cargo binary, without coco-runtime as an application dependency:
python3 tools/cargo_std.py --manifest-path examples/std-hello/Cargo.toml --release --output build/std-cargo
```

For a banked DECB graphics application, `cargo_std.py --console-buffer` reserves
PMODE video/UI memory below `$3800`, selects direct page `$3F` and places code at
`$4000`. The generated BASIC launcher reserves those pages before loading.
Applications must keep their stack separate from video/UI buffers; the working
PMODE 4/40 example is [Tiny Adventure](../ports/tiny-adventure/README.md).

`build_std.py --minimal-panic` creates an optional smaller sysroot whose panic
handler exits with status 101 without formatting the panic or invoking hooks.
The default sysroot retains normal diagnostics and hooks. Tiny Adventure uses
this option with a 4096-byte heap to fit the full CSV parser and graphics UI.

The compiler and native linker are the same ones used by the existing backend.
The default uses 64 KiB RAM mode and the existing Disk BASIC random-file reader
to stage the DECB load body. The isolated `build/std/sysroot` leaves the existing freestanding sysroot and
ROM/OS-9 application interfaces intact. Change `--heap-bytes` when building the
sysroot to configure the reclaiming arena; its bookkeeping consumes additional
RAM. The default is 512 payload bytes plus 64 bytes of metadata. Allocation
failure reports the requested size/alignment and terminates EXEC with status 102.
Allocation and platform services must not be called from interrupts.

Full LTO is enabled by default for application builds because the target has a
small application region. `--no-lto` is available for diagnosis. `--opt 0` and
`--opt 2` explicitly select application optimization independently of panic mode;
all supported programs use `panic=abort`.

At O0 the drivers select the compact debug profile (`-Zmc6809-compact-std`).
The application keeps rustc's O0 MIR settings; its functions, closures and local
generic functions get LLVM `optnone` and `noinline`. Dependencies, including
upstream generic instantiations, use the Oz LLVM pipeline. Ownership comes from
rustc DefIds, not symbol-name matching. LLVM module-level LTO can still specialize
library calls with known arguments. This is an O0 application with compact
libraries, not a claim that the entire standard library is running unoptimized.
A compiler regression checks local functions/generics, upstream generics,
explicit function attributes, and the unchanged ordinary O0/O2 modes.

`--no-compact-std` requests the old application-wide O0 LLVM pipeline for
diagnosis; its larger programs can exceed RAM. The compiler flag defaults off
and has an effect only on MC6809 at `-Copt-level=0`. Cargo dev builds select the
same compact profile. The old automatic `-static-stack` workaround is removed.
The target now resolves static-frame operands in every call-graph component,
including unreachable internal functions retained by O0 LTO. A permanent LLVM
probe requires actual static-stack accesses, so disabling the feature cannot
make that regression pass. The original raw-O0 Rust reproduction also compiles
and executes with verified output and BASIC return.

Source locations use stable relative prefixes (`app/`, `rust/core/`,
`rust/alloc/`, `coco/std/`) instead of embedding checkout/build-directory names
in RAM. Panic reporting retains filenames, lines and columns. A real-compiler
regression verifies identical nested-source locations across checkout paths of
different lengths. Sysroot fingerprints include the rustc driver shared library
as well as the launcher, LLVM and source bytes. Programs exceeding the unchanged
physical memory budget still fail to link.

## Platform behavior

| API family | Implementation |
|---|---|
| Prelude, fixed-width operations, iterators, references, errors, Unicode | Pinned upstream `core` |
| Vec, String, Box, Rc/Weak, Cow, collections, allocator interfaces | Pinned upstream `alloc`, bounded reclaiming allocator |
| HashMap/HashSet | Actual upstream std wrappers and vendored hashbrown; compact platform-specific FNV-1a default |
| OsStr/OsString, CString/CStr, Path/PathBuf | Upstream modules with byte-oriented Disk BASIC paths |
| Read/Write/Seek/BufRead, Cursor, buffers, adapters | Real upstream core/alloc I/O traits and algorithms |
| stdin/stdout/stderr, print/println/eprint/eprintln/dbg | Firmware keyboard/display, stderr shares the screen |
| File/OpenOptions, owned/borrowed descriptors, metadata, read/write, directory enumeration | Native RS-DOS sectors/FAT; descriptor and file-description layer |
| Panic hooks, panic_any, normal main/Result termination | Single-process hooks, caller location/payload reporting, abort/return to BASIC |
| f32/f64 arithmetic, parsing/formatting, mathematical methods | Software arithmetic, upstream algorithms and pinned pure Rust libm; application size restrictions apply |
| Backtrace | Explicit Unsupported status; no stack walker or runtime symbol resolver |

The hash algorithm is not SipHash. No entropy source exists: per-instance keys
are predictable and do not provide HashDoS resistance. DefaultHasher results
are platform-specific, as permitted by its portable API.

`std::process` contains only entry termination and exit/abort; no spawning or
process environment. There is no `std::env`, `time`, `sync`, `thread` or `net`.
Anonymous OS pipes report `io::ErrorKind::Unsupported`; pipe endpoint types
are uninhabited on RS-DOS, so no fake successful endpoint is produced.
Arc, mutexes, atomics requiring unavailable hardware, condition variables,
unwinding/catch_unwind and thread-local services are outside this port's scope.
Experimental f16/f128 reliability cfgs are disabled: this does not remove the
separately tested binary128 arithmetic runtime, but avoids advertising operations
the backend cannot implement.

## Filesystem rules

RS-DOS is flat, with 8.3 case-insensitive names and drives 0 through 3. Files
accept `NAME.EXT`, `/NAME.EXT`, `NAME.EXT:0`, or `0:/NAME.EXT`. Unqualified
paths use drive 0; no process working directory is maintained. `path::absolute`
resolves bare drive roots and rejects drive-relative working-directory requests
with Unsupported, rather than returning a relative path as a success. Canonical paths
use the `0:/NAME.EXT` form. Root enumeration is native RS-DOS, not a synthesized
hierarchical filesystem.

OpenOptions supports read/write/update/append/create/create_new/truncate.
Seeking, reads/writes spanning sectors/granules, truncation, zero-filled growth,
and sparse gaps are implemented. `try_clone` shares the file cursor; separate
opens have independent cursors and shared file contents. Flush/sync commits
metadata; native RS-DOS has no separate data cache to flush. Errors retain native
errno and map to portable ErrorKind. The bounded tables allow three distinct
open files and six file descriptors in addition to stdin/stdout/stderr.

Subdirectories, symbolic/hard links, persistent permissions and timestamps have
no RS-DOS representation. These operations report errors; recursive root
creation succeeds because the root already exists. A Permissions value can
record readonly in memory; attempts to persist readonly return Unsupported; clearing readonly validates the file and succeeds because RS-DOS files are already writable. File times
are omitted with the requested Time exclusion. Creating or deleting the volume
root is forbidden. Rename/copy cannot cross devices implicitly; copying a file
over itself is rejected before truncation. There is no crash-atomicity promise
for FAT/directory updates on real floppy hardware.

## Memory and execution

The default std profile retains the original DECB executable format and CRT,
EBDT `.dsk` packaging, Disk BASIC file reader and EXEC. A demonstrated blocker
required a small RAM-mode adapter: even isolated decimal float routines exceed
the application region below BASIC ROM, and writes to ROM-mapped addresses are
not usable as a loader for upper RAM (checked with an executed hardware probe).

`TEST.BAS` issues `PCLEAR 1` and `CLEAR 200,&H23EF`, LOADMs a small copy gate at
$2500 and opens the application body as a native random-access file. FIELD/GET
provides 256-byte records; the gate briefly selects RAM, copies the validated
record, and restores ROM before returning to BASIC. File descriptors are closed
before the ordinary CRT starts. The compiler's original `test.bin` is retained;
only its validated load body is staged, with a bounded final zero-padded record.
Run the product with `RUN"TEST"`; each launch reloads the initialized data.

The direct page is $2700, code starts at $2800, and code/data/BSS must end before
$FE00. This provides about 53.5 KiB for code/data/heap, including the software
floating-point blob. I/O, SAM registers and vectors remain outside the image.
The standard stack grows below the BASIC EXEC frame; tests guard $1800 and the
application boundary and verify exact CRT stack/direct-page restoration.

The entry trampoline masks IRQ/FIRQ and selects all-RAM mode before the
original CRT initializes BSS. ROM calls use gates, code, errno and a shared
256-byte bounce buffer below $8000. A linker assertion checks this placement.
The firmware parameter-block pointer is cached from ROM before switching.
Both normal return and panic/OOM/exit pass through one trampoline that restores
ROM mapping and the original interrupt mask before resuming BASIC. Standard
services and allocation cannot be used from interrupts. No 6309 instructions,
external FPU, ROM banking hardware, new assembler or new executable format is
required. Basic f32/f64 helpers include the existing LLVM runtime's MC6839
software floating-point ROM; selected methods use pure Rust libm.

A smaller ROM-mapped profile remains available:

```sh
python3 tools/build_std.py --no-banked --output build/std-mapped
python3 tools/rustc_std.py tests/std/main_vec.rs --sysroot build/std-mapped/sysroot --output build/std-mapped-hello
```

That profile keeps ROM mapped, uses DP=$2700/code=$2800 and approximately 22 KiB
of application RAM. Its original $3F00/$4000 layout is available through
`--layout standard`. Drivers reject mixing a banked sysroot with a ROM-mapped
layout. The old freestanding ROM, DECB and OS-9 pipelines are otherwise retained.

Code for all of std is not loaded at once: unused sections are removed. Generic
instantiations and combinations of services can still exceed 64 KiB. Such a
program must fail to link, rather than overwrite I/O or weaken its operations.
A successful rlib build alone does not prove application runtime correctness.

## Regression execution

```sh
python3 tools/test_std.py --output build/std-regression
```

Use a fresh output directory. Tests build ordinary main functions separately;
operands arrive through stdin at execution time. Host and target sources are
shared where the assertions are portable. Root, case sensitivity, unsupported flat-volume operations, backtrace status,
and deterministic host OOM injection are isolated in the shared adapter. The
manifest declares each ID, capabilities, input and expected exit/output.
Unoptimized coverage can be requested with `--opt 0`; every requested case
still runs and memory-budget failures remain failures in its report. The harness waits
for the actual CRT entry before installing the BASIC completion watchpoint,
checks completion plus exit status plus display output, checks that the staged upper-RAM bytes match the generated image, and preserves source,
inputs, compiler diagnostics, assembly/IR, maps, disk bytes and emulator logs.
Absent output or an emulator stop is never a pass.

The equality-test macro compares both borrowed operands exactly once without
linking Debug for every compared type into the small application. It preserves
the assertions and explicit expected values. The new descriptor implementation
also has host tests against the actual C source with UBSan and a sector-level
independent disk-image oracle.

See current test result JSON under the selected build output for the distinction
between compiled, linked, executed and verified. Known failures stay visible;
this document does not assert that all listed interfaces are execution-verified.

The non-atomic upstream core fallback normally discards OS error adapters.
Only this isolated Disk BASIC core replaces it with a serialized immutable
adapter pointer, so `ErrorKind`, raw OS errors and their formatting work.
It does not add atomics or synchronization services. The source overlay and
all copied/generated files, libraries and compiler binaries are fingerprinted
in the sysroot build manifest; upstream Rust/libm licenses are retained.

A permanent negative control links a private console implementation that claims
successful writes while displaying nothing. Completion and zero exit status
must still be rejected as WRONG_RESULT. Its source, object, logs and observed
rejection are retained alongside each passing execution run.

Audit a finished run and compare its frozen source with the current checkout:

```sh
python3 tools/report_std.py build/std-regression --output build/std-report.json
```

The audit checks the complete declared case set, source/adapter hashes, packaged
executables, screen evidence, frozen libraries and the missing-output control.
A pass is specific to the tested programs and configuration.

## Static-stack fix (2026-12-13)

The old failure occurred when optimized libraries contributed internal functions
with `nonreentrant` attributes that survived O0 code generation but were not
reachable from the call graph's external entry. Their frame indices became
`TI_STATIC_STACK` operands; the allocator visited only reachable SCCs and never
resolved them. A temporary super-root now visits all SCCs in linear time without
changing the original call edges or external-call/reentrancy assumptions. Its
temporary reference counts are released before leaving the traversal.

The compiler test `static-stack-unreachable.ll` reproduces the original failure
and requires the static alias in generated assembly. Both O0/O2 assemble; the
original raw-O0 Rust reproducer now executes correctly. All 45 shared std cases
pass again at O0/O2 with the Rust and Cargo workaround removed. Cargo dev tree
stress also executes successfully. See
[the execution report](../tests/results/std-static-stack-2026-12-13.json).

## Smaller parser and correctness stress (2026-12-13)

The isolated core selects the upstream `parse_long_mantissa` fallback for all
finite decimal conversions. Syntax, signs, NaN/infinity handling and final bit
assembly remain upstream code. The same fallback already resolves inputs that
the fast Eisel-Lemire path cannot round unambiguously. This avoids the 10,416-byte
power cache and its fast-path code. It trades conversion speed for memory;
no cycle-speedup claim is made. The original source checkout is not edited.

| Same `float_parse64` program | Before | Smaller parser | Free application bytes |
|---|---:|---:|---:|
| O0 | 54,645 | 38,165 | 16,875 |
| O2 | 53,269 | 36,789 | 18,251 |

Both save **16,480 bytes** within the unchanged 55,040-byte region. The footprint
audit compares original source hashes, runtime inputs and expected outcomes;
it records both shared-adapter hashes because the adapter gained a heap-platform
query for the new stress tests.

The suite now contains 45 shared programs, all passing on host and CoCo at O0
and O2 (90 executions on each platform). Added cases cover f32/f64 zero, signed
zero, normal/subnormal boundaries, overflow/underflow, exact midpoint ties,
long mantissas, invalid syntax and special values; allocator exhaustion,
fragmentation and reclamation; live Vec/String/BTreeMap/Rc across repeated file
I/O; and real disk exhaustion with offsets beyond 64 KiB, every-byte readback,
a sentinel file and space reclaimed by truncation.

Allocator stress calls `System/GlobalAlloc` directly with opaque barriers:
ordinary global allocations may be eliminated or assumed infallible, making
allocation-count assumptions invalid. The initial invalid test and its failure
are retained in `build/std-stress-focus`; its expectations were preserved in
the direct-allocator regression. C filesystem tests use the real implementation
with UBSan and injected data/FAT/directory transfer faults, checking partial I/O,
cursors, canaries and errors. There is no RS-DOS crash-atomicity promise.

The differential corpus uses four saved seeds and 24 decimal strings per width
per seed: 192 literal/expected-bit pairs, executed on host and CoCo at O0/O2.
An independent Python integer/rational oracle implements nearest-even rounding
without using a host float as its primary answer. Oracle tests include a binary32
case that a binary64-then-binary32 conversion double-rounds incorrectly. All 115
Python unit tests pass. The missing-output negative control remains enabled.

Results:

- [Full execution audit](../tests/results/std-parser-stress-2026-12-13.json)
- [Parser footprint audit](../tests/results/std-small-parser-2026-12-13.json)
- [Seeded differential executions](../tests/results/std-parse-differential-2026-12-13.json)

```sh
python3 tools/build_std.py
python3 tools/test_std.py --output build/std-regression
python3 tools/differential_float_parse.py --output build/std-decimal-differential
python3 -m unittest discover -s tests/unit -q
```

## Earlier compact debug qualification (2026-12-13)

All 40 shared programs pass on the host and CoCo at both O0 and O2: 80 verified
executions on each platform. This includes the original eleven oversized O0
programs, whose source bytes, adapter bytes, input, expected output, expected
exit and capability requirements are compared against the retained failures.
All forty O0 main functions are audited for LLVM `optnone`/`noinline`, and their
commands retain `-Copt-level=0`. The console-suppression negative control is
rejected despite verified completion and zero exit status. The 105 Python unit
tests and backend structural/code-generation checks pass. A Cargo dev build of
the original tree-collection case also executes with verified output and BASIC
return.

The table measures the application region from $2700 through the end of BSS,
including code/data, direct page and the configured heap. Stack space is reserved
separately below the program. The region limit stays **55,040 bytes**.

| Original case | Before, bytes | Compact O0, bytes |
|---|---:|---:|
| `collections_tree` | 81,345 | 30,757 |
| `path_ffi` | 70,937 | 42,917 |
| `fs_paths` | 74,101 | 38,913 |
| `float_math` | 104,169 | 18,683 |
| `float_text` | 75,705 | 54,549 |
| `fs_copy` | 72,821 | 35,121 |
| `float_format` | 71,657 | 50,965 |
| `float_parse64` | 75,897 | 54,645 |
| `float_trig` | 68,393 | 49,791 |
| `float_powi` | 72,889 | 48,439 |
| `float_power` | 57,465 | 38,011 |

The two added runtime-math programs retain dynamic inputs for single- and
double-precision routines. They use separate executables: the original combined
probe exceeded RAM at both O0 and O2. Its failed run is retained under
`build/std-O0-compact-regression`; every original assertion is retained across
the two smaller programs. The original 38 test sources and vectors are unchanged.
Arbitrary combinations can still exceed memory, particularly with decimal float
parsing/formatting; the largest passing cases leave only a few hundred bytes in
the application region.

Audited results and the original eleven size comparisons:
[`tests/results/std-diskbasic-compact-O0-2026-12-13.json`](../tests/results/std-diskbasic-compact-O0-2026-12-13.json).
The earlier O0 failures below are historical and remain available for comparison.

```sh
python3 tools/test_std.py --output build/std-regression
python3 tools/report_std.py build/std-regression --output build/std-report.json
# When the original failing evidence is available, also audit unchanged regressions:
python3 tools/report_std.py build/std-regression --size-baseline build/std-final-O0-complete --output build/std-size-report.json
```

## Initial qualification (2026-12-13, before the compact debug profile)

The optimized execution suite contains 38 independent ordinary Rust programs.
All 38 pass on both the host and a 64 KiB CoCo running Disk BASIC in XRoar;
the missing-console-output negative control is rejected even though it completes
with exit status zero. The retained audit is
[`tests/results/std-diskbasic-2026-12-13.json`](../tests/results/std-diskbasic-2026-12-13.json).
Both release and debug Cargo example products also executed and returned to BASIC
with verified output. The Python implementation checks pass all 104 tests; the
pinned freestanding runtime passes its 15 Rust unit tests and the backend
instruction/ABI checks pass.

That original O0 qualification recorded 27 verified passes and
11 `ASSEMBLE_OR_LINK_FAIL` results caused by the application RAM/DECB length
limits. Their diagnostics remain in the report; all 38 host executions pass.
The final two target executions resumed their already-compiled binaries after
the batch process ended, rerunning the original host oracle; that provenance is
recorded in their result files.

The existing freestanding Disk BASIC and cartridge ROM suites each pass all
190 configurations and 4,418 explicit vectors with the updated compiler.
Their audited current-source results are retained in
[`tests/results/std-baseline-2026-12-13.json`](../tests/results/std-baseline-2026-12-13.json).
Additional OS-9 sweeps were stopped outside this Disk BASIC increment's scope;
their partial outcomes, original timeouts and identical-binary retries are
retained separately in that report. A complete OS-9 regression pass is not claimed.

These results establish the listed input vectors, not arbitrary combinations of
standard-library APIs. In particular, unoptimized programs that exceed the RAM
budget remain recorded link failures. The smoke command requests both O0 and O2; requesting either configuration
never silently omits oversized programs. The machine
has no disk-backed virtual memory and the port does not treat missing services
as successful no-ops.

## Current follow-up qualification, 2026-12-14

All 45 portable cases pass at application O0 and O2: 90 host and 90 CoCo
executions. The optional HDB-DOS/IDE profile adds multi-volume and delayed-attach
checks for 94 configurations. See the [complete qualification](std-qualification-2026-12-14.md)
for current reports, software-math performance and the separate OS-9 platform.
The older oversized-program outcomes above are historical; current compact-debug
qualification retains the original memory limit and verifies actual execution.
