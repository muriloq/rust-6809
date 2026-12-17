# `no_std`, `core`/`alloc`, and `std` qualification increment

This increment implements the first five accepted priorities for HDB-DOS / Disk
BASIC and NitrOS-9 Levels I and II. It excludes ROM applications, NitrOS-9 III,
physical-CoCo validation, and all f64/f128 implementation or qualification.
XRoar results are emulator evidence only.

## Implemented and verified

| Priority | Work | Evidence and limits |
|---|---|---|
| 1. `std` allocator stress | Added `alloc_collections_stress`, an ordinary `fn main()` using the production `System` allocator and nested `Vec<String>`. It forces bounded allocation failures, checks that values survive failed reservations, then checks complete reclamation. | PASS on DECB, HDB-DOS and NitrOS-9 I/II at O0/O2. The 512-byte arena measured a 176-byte peak, 67 allocations, 24 expected allocation failures, and 0 live bytes at completion. |
| 2. IRQ/FIRQ/signals plus collections/Arc | Added `combo_arc_collection_events`: a live `Vec` and `Arc` cross HDB VSync IRQ/FIRQ callbacks or OS-9 signal delivery. Arc destruction is deferred to user context; callbacks perform no allocation, and heap metrics are unchanged by dispatch. HDB checks stack and DP before/after; existing assembly probes cover register preservation. | PASS on HDB-DOS and NitrOS-9 I/II at O0/O2. It checks two delivered events, unchanged interrupt masks, weak-reference lifecycle, deferred drop count, collection contents, and final heap reclamation. |
| 3. `core`/`alloc` qualification | Added runtime coverage for boxed slices, `Box<dyn Trait>`, `Rc`/`Weak`, `Pin`, `Future::poll`, `Waker`, and `Context`; added code-generation probes for DST/weak ownership and task/waker APIs. | The refreshed gate recorded 486 new target executions. Typed inventory binds 312 reachable call sites across 128 API identities. These are bounded witnesses, not a completeness percentage. Native `AtomicU8/U16` is additionally qualified for DECB only. |
| 4. `std` I/O edges | Added `stress_file_edges`: write/flush, seek, append, cloned descriptor cursor behavior, truncated `read_exact`/`UnexpectedEof`, EOF, repeated open/read/close, exact persisted bytes, and heap reclamation. Expanded `behavior_partial` to force short `Write` counts, verify `write_all` retries, and verify zero progress returns `WriteZero` after a partial prefix. | File edges pass on DECB, HDB-DOS and NitrOS-9 I/II at O0/O2; short-write behavior passes on all four profiles at O0/O2. Real disk-full, partial-file verification and post-truncate space reuse pass on DECB/HDB-DOS O0/O2. Expected `EDGE.BIN` bytes: `4bb455aa1020`. |
| 5. API inventory, `asm!`, atomics | Regenerated compiler-resolved declaration, codegen-probe, typed-call and execution evidence for both target triples after the LLVM backend rebuild. Added the initial Rust `asm!` subset and DECB core atomics. | PASS: 25,777 exported paths inspected per target; 293 bounded execution witnesses, 25,484 unqualified in that recorded gate. The `asm!` witness runs on host/DECB/OS-9; `AtomicU8/U16` runs on host/DECB only. Counts are audit scope, not support percentages. |

## Initial Rust inline assembly support

The pinned rustc now recognizes `mc6809` as an inline-assembly architecture when
the crate enables `asm_experimental_arch`. Operand-free templates and the
generic `reg` constraint for `i8`/`i16` are accepted. LLVM receives a condition
code clobber; its default memory clobber applies to `asm!`. Named physical
register operands are rejected with a diagnostic. An `inout(reg)` `tfr` is
executed with six vectors at O0/O2 on HDB-DOS and NitrOS-9 I/II; the host uses
an equivalent register-preserving `xchg`. Operand-free `nop` and generic
register `tfr` are also compiled and reassembled at O0/O2. This is an initial
subset, not complete Rust inline-assembly support. Handlers and peripheral
drivers continue to use external `.S` files.

## DECB core atomics

Run the structural lowering checks and host/DECB O0/O2 executions together:

```sh
XROAR="$PWD/.tools/xroar-input/bin/xroar" \
  python3 tools/test_core_atomics.py --output build/core-atomic-check --execute
```

This expects the pinned target sysroot and local XRoar setup to be built.

`AtomicU8`, `AtomicU16` and 16-bit pointer atomics are enabled only for DECB.
The 6809 has no atomic instructions. LLVM lowers the API to software helpers
that save CC, mask IRQ/FIRQ through `runtime/critical.S`, perform the operation,
and restore the prior mask state. The case covers load/store/swap, CAS success
and failure, fetch add/sub/and/or/xor/nand, 16-bit pointer operations, and
system/single-thread fences. It passes six vectors on the host and HDB-DOS at
both O0 and O2 (12 target executions). Its generated
assembly, linker maps and `.dsk` images are under `build/atomics-core/`.
OS-9 keeps `max-atomic-width = 0` because its signal exclusion provider needs
explicit process setup; a compile-fail probe confirms `AtomicU16` is absent.
This is not SMP or process-shared synchronization, and physical hardware has
not been tested. The source fingerprints and per-vector results are recorded in
[`tests/results/core-atomics-decb-2026-12-16.json`](../tests/results/core-atomics-decb-2026-12-16.json).

The refreshed API gate passed 72 new O0/O2 configurations and 486 new target
executions, plus 22 supporting combination configurations. It ran the 266 Python
unit tests, backend and patch checks, a deliberate API mutation check, and the
inventory audit. Results and raw evidence are in
`build/no-std-api-inline-asm-final3/` (LLVM SHA-256
`1d5ad992675ac9f2c8ee1f0ea391079ae4b397296343421f653bd38ff6a56d35`). The
execution gate contains no f64/f128 workloads, per the current scope; previous
floating-point qualification records are unchanged.

## Measured memory for the `std` stress cases

The XRoar stack/arena profiler measured the ordinary `main` call and return.
The OS-9 figures exclude kernel and interrupt frames; the arena figure covers
Rust global-allocator block bytes and excludes OS/file buffers.

| Profile | Test | O0 stack peak | O2 stack peak | Arena peak |
|---|---|---:|---:|---:|
| DECB | `alloc_collections_stress` | 549 B | 245 B | 176 B |
| DECB | `stress_file_edges` | 1,385 B | 663 B | 96 B |
| NitrOS-9 I | `alloc_collections_stress` | 593 B | 233 B | 176 B |
| NitrOS-9 I | `stress_file_edges` | 1,186 B | 412 B | 96 B |
| NitrOS-9 II | `alloc_collections_stress` | 593 B | 233 B | 176 B |
| NitrOS-9 II | `stress_file_edges` | 1,186 B | 371 B | 96 B |

Every measured run returned with zero live arena bytes. The largest measured
stack peak is 1,385 bytes, below the configured 1,536-byte test stack budget.
These measurements do not include kernel, IRQ/FIRQ, or filesystem buffer use.

## Reproduction

Run the expanded no_std/core/alloc API, combination, mutation, and inventory
gate:

```sh
python3 tools/test_no_std_api.py --output build/no-std-api-check --jobs 4
```

Measure the two ordinary-std workloads on DECB and NitrOS-9 I/II:

```sh
python3 tools/profile_std_memory.py \
  --cases alloc_collections_stress stress_file_edges \
  --profile decb nitros9-l1 nitros9-l2 --opt 0 2 \
  --output build/std-stress-resource
```

Run the explicit short-write contract and the broader std regression suite,
including the retained disk-full case:

```sh
python3 tools/test_std.py --manifest tests/std/behavior.json --cases behavior_partial --output build/std-partial-write-decb --storage decb --opt 0 2 --jobs 4
python3 tools/test_std.py --manifest tests/std/behavior.json --cases behavior_partial --output build/std-partial-write --storage hdbdos --opt 0 2 --jobs 4
python3 tools/test_std_os9.py --manifest tests/std/behavior.json --cases behavior_partial \
  --output build/std-partial-write-os9 --profile nitros9-l1 nitros9-l2 --opt 0 2 --jobs 4
python3 tools/test_std.py --output build/std-regression --storage hdbdos --opt 0 2 --jobs 4
python3 tools/test_std_os9.py --output build/std-os9-regression \
  --profile nitros9-l1 nitros9-l2 --opt 0 2 --jobs 4
```

## Remaining work

- Highest priority: broaden `core`/`alloc` runtime witnesses by concrete type,
  layout and behavior, then add bounded differential generation and combined
  kernels. Most exported paths remain `NOT_QUALIFIED`; the inventory counts do
  not establish API completeness. Keep each newly claimed feature tied to
  execution evidence.
- Add a native storage fault injector for interrupted/partial sector writes,
  then verify file contents and recovery after those failures. Current disk-full
  and short-write cases do not simulate a sector write interrupted mid-update.
- Expand the initial `asm!` subset: register classes, named-register rules,
  operand modifiers and clobber validation. Keep interrupt handlers and drivers
  in external `.S` until those constraints are fully tested.
- If native `core` atomics are needed on OS-9, add an OS-9-specific kernel and
  signal exclusion contract. They are currently disabled in target `core`;
  the separately initialized `coco-runtime` provider remains available.
- Verify on CoCo hardware when available. No physical-machine result is
  claimed; XRoar is the current execution oracle.
- Leave process environment, time, SMP/process-shared synchronization, threads, networking, unwinding, ROM apps,
  NitrOS-9 III, f64, and f128 outside this increment.

## Follow-up increment: switch legalization and typed witnesses

The HDB-DOS O2 `Result` switch ICE is now reduced to a permanent LLVM IR
regression: GlobalISel legalizes `lshr i4` switch-table bit tests by widening
the four-bit amount to a byte. The combined IRQ/Arc case now uses ordinary
`match` expressions for the affected `Result`s so O0/O2 target execution will
exercise the original lowering path. The i4 IR probe passes llc GlobalISel
with machine verification at O0/O2, and the combined HDB-DOS case passes in
XRoar at O2.

Added a separate small `BTreeMap::retain` execution with eight runtime-derived
key/value pairs. Keeping it separate preserves the existing O0 stress case's
CoCo RAM budget. Its host and HDB-DOS runs pass at O0/O2; it checks every
retained/rejected lookup, ordered digest, length and full heap release against
six fixed vectors. Compiler-resolved typed-call analysis bound seven direct
calls, including `BTreeMap::retain`, `get`, `size_of` and `align_of`, for both
DECB and OS-9 target triples. The test checks only local layout invariants;
host and target structure sizes are not compared.

Rust `asm!` accepts the documented initial subset. Native
`core::sync::atomic` is enabled for DECB `AtomicU8`, `AtomicU16`, and 16-bit
pointers, backed by IRQ/FIRQ-masked compiler builtins. A new XRoar test invokes
those Rust atomics from a VSYNC callback while foreground code updates the same
`AtomicU16`; all three vectors pass at O0/O2 with the mask state restored.
OS-9 native atomics remain unsupported; its separately initialized optional
provider is documented in `atomics-and-arc.md`. The existing tested interrupt
paths remain external `.S` hooks, HDB-DOS IRQ/FIRQ and OS-9 process-private
signal exclusion. The refreshed XRoar gate passes for HDB-DOS and
NitrOS-9 Levels I/II, including the combined collection/interrupt cases. XRoar
regressions also pass for Disk BASIC critical
sections, BASIC console/input services, VSync IRQ, and IRQ-driver interleave at
O0/O2; the Arc/collection event case also passes on HDB-DOS and NitrOS-9 I/II
at O0/O2. This exercises the existing external `.S` boundary. The API
inventory command now passes against the rebuilt LLVM and current compiler
metadata. Physical CoCo validation remains unavailable.

## Follow-up: combined API, ABI, and kernel stress (2026-12-16)

The LLVM library was copied to `build/llvm-frozen/lib/libLLVM.so.24.0git` and
passed explicitly to the compiler and execution audits. This avoids accepting
results if a concurrent LLVM rebuild changes the library during an XRoar run.
The final API evidence is in
`build/no-std-api-final-frozen4-2026-12-16/` (SHA-256
`db4174c30b03228c3246f2cb2bb2e1225f68cdb07f071f0f13ea18d7ac9ac940`). It
passed 180 O0/O2 configurations and 1,558 target executions, plus 22
supporting combination configurations and 270 unit/backend, mutation, and
inventory checks. The two-map `BTreeMap::append` stress builds maps of 64
runtime-derived entries, checks all 128 key/value pairs and source emptiness,
and passes on NitrOS-9 I/II at O0/O2.

The OS-9 atomics/signal campaign passed 36 configurations and 120 verified
target executions across NitrOS-9 I/II, including expected panic probes and a
deliberate bad-restoration mutation. The allocation campaign used grammar 5
with 32 deterministic seeds on HDB-DOS and NitrOS-9 I/II. It passed 228
configurations, 1,368 functional executions, and 1,368 per-vector resource
measurements; OOM mutation tests also passed. Details are retained under
`build/os9-atomic-step1-frozen-final/` and
`build/alloc-stress-pinned-final/`.

The ABI and integrated kernel matrix passed at O0/O2 on HDB-DOS and NitrOS-9
I/II: `abi_helper_clobber`, `abi_aggregate_matrix`, `abi_recursion`,
`abi_indirect_nested`, `kernel_crc16`, `kernel_insertion_sort` (128 vectors),
and `kernel_sieve`. Each profile reported 14 configurations and 468 verified
vectors. Raw `.dsk` images, assembly, vector results and logs are under
`build/abi-kernels-hdbdos-pinned/` and
`build/abi-kernels-nitros9-l1-l2-pinned/`.

These remain emulator results. No physical CoCo validation or Z80 performance
comparison was performed in this increment. Generated `seed*` directories
contain per-seed source, executables, disk images and logs; deleting those
build outputs preserves the aggregate summaries but removes the detailed
per-seed evidence needed for later audits.

The next stress batch reuses the named regression cases in `tests/cases.json`:
ABI pressure/many-argument/large-frame/stack-balance, parallel-value and
multi-branch control-flow joins, nested break/continue and compare-use-across-
call, plus overlapping copy, page crossing, static relocation and unaligned
access. All cases passed at O0/O2 with the pinned LLVM library. Each target
profile had 28 configurations: 526 verified HDB-DOS vectors and 534 vectors
per NitrOS-9 level (the relocation case has additional OS-9 placement runs),
for 1,594 verified target executions total. Results and `.dsk` artifacts are
under `build/stress-{abi,flow,memory}-*-pinned/`. The seed-only temporary
directories were removed after the allocation campaign; the allocation
summaries remain, while its per-seed source and disk evidence was intentionally
discarded.

The remaining integrated kernels also pass with the same frozen LLVM library:
`kernel_fixed_point` (72 vectors) and `kernel_bytecode` (36 vectors), each at
O0/O2 on HDB-DOS and NitrOS-9 I/II. This adds 12 configurations and 648
verified target-vector executions. Their assembly, disk images, and logs are
under `build/kernel-{fixed-point,bytecode}-{hdbdos,nitros9-l1,nitros9-l2}-pinned/`.
