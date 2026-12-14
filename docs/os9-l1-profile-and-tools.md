# OS-9 Level 1: bounded builds, memory measurement and file utility

This increment targets a CoCo 1/2, original 6809, **64 KiB**. It extends the
[initial compact qualification](os9-l1-compact-tests.md), preserving its full
21-vector f64 corpus and all explicit collection/file expectations.

## Reproduce

The available smoke gate, including host/target executions, audits and negative
controls, is one command (fresh output directory required):

```sh
python3 tools/ci.py smoke --output build/l1-smoke-new --jobs 3
```

To build an ordinary Rust program with the bounded profile:

```sh
python3 tools/build_std.py --platform os9
python3 tools/rustc_std.py examples/os9-record-sort.rs --sysroot build/std-os9/sysroot --memory-profile os9-l1-64k --os9-stack-bytes 1536 --opt 0 --output build/record-sort
```

The executable is `build/record-sort/test.os9`; generated assembly and LLVM IR
are under that same directory, alongside `program.map`, diagnostics and
`build.json`. Copy the executable to an OS-9 disk with the existing OS-9 tools.
Run it from a writable current directory containing `RECORDS.BIN`.

The checked-in [profile](../targets/memory-profiles.json) defaults to a 3,072-byte
stack and disables the native CRT's eager data growth. It rejects a module whose
**page-rounded module plus declared process data exceeds 32,768 bytes**. The
module header, not a source-size estimate, supplies these sizes. It reports both
sizes, rounded subtotal and ceiling in `build.json`; oversize output is retained
for diagnosis and classified as an assembly/link/package failure. The underlying
link and valid module alone do not qualify a test as passing.

This ceiling is a conservative process budget, **not proof of whole-machine
fit**. The OS, shell, supervisor and filesystem need additional physical pages.
Execution and file checks remain mandatory. Without a named profile, the driver
retains its existing 6 KiB stack and 8 KiB eager-growth request. Explicit flags
can override the named profile's stack/request defaults and are recorded.

## Additional execution cases

The manifest now has fourteen IDs, each executed at O0/O2 on host and CoCo:

- The original f64 case and six BTreeMap/HashMap cases with keys 48/75/90.
- `stream_collections_l1_k48/k75/k90`: runtime input selects 129 or 257 bytes.
  Sixteen-byte chunked writes and reads cross positions 127/128 and 255/256.
  Every byte is checked, both in Rust and by disk readback. A `String` filename,
  three `Rc` handles, a `RefCell` and a four-value `Vec` stay live across I/O;
  values and reference counts are checked after the calls and drops.
- `record_sort_l1_empty/ascending/reverse/duplicates`: the standalone
  [record utility](../examples/os9-record-sort.rs) consumes a preseeded disk
  file, parses up to eight three-byte records, performs stable insertion sort,
  and writes `SORTED.BIN`. Each record is a byte key followed by a little-endian
  u16 payload. Duplicate-key payload order must be preserved. Empty input makes
  an empty output; oversized or incomplete input panics. There is no formatting,
  process environment, clock, thread or networking dependency.

Input fixture bytes and complete expected files are explicit in
[os9_l1.json](../tests/std/os9_l1.json). Host and CoCo execute the same Rust source;
entry/console setup remains in adapters. The runner verifies host files as well
as target files, completion, child exit, process base, DP and stack restoration.
The generator has literal unit-test anchors for stream boundaries and duplicate
record ordering. The large original collection/parser tests stay enabled on the
larger profiles.

The collection, stream and utility cases reserve **1,536 bytes of stack**;
the f64 parser retains **3,072**. Their Rust arena remains the ordinary 512 bytes.
The freestanding core parser does not allocate. Its small entry/I/O/panic adapter
is deliberately distinguished from ordinary Rust std support.

## Read-only memory observation

Build the isolated observer and run its controls and representative cases:

```sh
python3 tools/setup_stack_profiler.py
python3 tools/profile_std_memory.py --manifest tests/std/os9_l1.json --profile nitros9-l1 --cases combo_btree_file_l1_k75 combo_hash_file_l1_k75 float_parse64_l1 stream_collections_l1_k75 record_sort_l1_duplicates --output build/l1-memory-new
python3 tools/report_std_memory.py build/l1-memory-new --output build/l1-memory-new-report.json
```

The normal `~/xroar/bin/xroar` is untouched. The private observer reads S at each
instruction boundary and filters by the loaded program's code interval. Kernel,
other-process and IRQ frames are outside this stack measurement. Native wrappers
collect the existing arena counters before/after ordinary `main`; they leave the
Rust test body unchanged. These are **instrumented binaries**, with extra wrapper,
counter and marker code/data. Their footprints and physical free-page margins
must not be attributed to an uninstrumented binary.

The pinned NitrOS-9 Level 1 kernel's `D.FMBM` pointer pair at `$20/$22` identifies
the physical allocation bitmap `$0200..$0220`. Each zero bit is a free 256-byte
page. The observer samples it at every kernel instruction and the interval's
endpoints, retaining transient minima; application code does not update this
kernel bitmap. This includes other system allocations occurring during `main`.
It excludes boot, CRT startup and post-main cleanup. It is not a peak-RAM claim
for the entire machine lifetime. Rust arena figures exclude C/OS allocations.

Mandatory controls verify 7/25/77-cycle instruction sequences, a reserved but
unwritten 135-byte frame, exclusion of that frame by the code filter, and a
transient eight-page bitmap allocation followed by complete release. The RAM
observer preserves the 77-cycle result. No guest code is injected or patched.
The debugger's L1 continue timeout is 30 seconds, matching the existing L1
watchdog; the heavy corpus retains its separately declared simulated-time limit.

## Verified execution gate

The [expanded execution report](../tests/results/os9-l1-expanded-2026-12-14.json)
checks **28 host + 28 CoCo executions** and rejects the missing-output mutant.
The [complete smoke](../tests/results/os9-l1-expanded-smoke-2026-12-14.json) passes
all fourteen stages: **177 Python unit tests, 16 arena tests**, backend checks,
Level 1 executions/audit, the native f64 sign-helper mutation, Disk BASIC and
HDB-DOS, plus all four CoCo 3 OS-9 profiles and their audits/negative controls.
The maximum uninstrumented Level 1 rounded module-plus-data subtotal in this
matrix is **30,464 bytes**. This is distinct from actual physical RAM usage.

## Audited measurements

[JSON](../tests/results/os9-l1-memory-2026-12-14.json) and
[CSV](../tests/results/os9-l1-memory-2026-12-14.csv) retain the ten verified
measurements, controls, artifact/source hashes and scope.

| Program, key 75 where applicable | Main stack O0 / O2 | Peak Rust heap | Minimum system free RAM O0 / O2 |
| --- | ---: | ---: | ---: |
| BTreeMap / file | 445 / 217 B | 64 B | 1,024 / 9,472 B |
| HashMap / Vec / file | 624 / 326 B | 96 B | 1,792 / 7,424 B |
| f64 core parser | 2,386 / 1,989 B | 0 B | 2,304 / 8,192 B |
| Streaming / String / Rc | 404 / 145 B | 64 B | 7,936 / 13,312 B |
| Record sort, duplicates | 253 / 122 B | 48 B | 10,752 / 14,080 B |

All measured programs finish with zero live Rust arena blocks and no allocation
failures. These measurements cover the listed vectors, not arbitrary programs
or a proof of maximum stack consumption over every input. The 1 KiB free margin
in the tightest measured O0 case still merits care before adding services.

The initial experiment reserved 2,560 bytes for collections; the instrumented
BTreeMap O0 reached zero free pages despite completing correctly. Reducing the
unused stack reservation recovered four pages. The initial f64 debugger timeout
was 10 seconds and failed to collect a measurement; repeating with the existing
L1 30-second limit completed. Failed experiments remain under `build/` and do
not contribute passing results.

A separate ordinary-std version of the compact f64 body was compiled at O0:
29,583-byte module + 3,796-byte declared data, rounded to **33,536 bytes**.
The new budget correctly rejects it. It was not executed or qualified; the
passing Level 1 f64 result remains the real core parser with its freestanding
adapter. The subsequent [std-entry reduction](os9-l1-f64-std.md) resolves this specific
blocker: the ordinary std parser now executes at O0/O2 within 64 KiB. The
numbers above describe this earlier increment.

Physical CoCo 1/2 + mini IDE validation remains pending. None of these emulator
results establishes hardware compatibility or complete Rust std support.
