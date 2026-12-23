# Bounded core/alloc execution qualification

The nine cases in [the shared manifest](../tests/no_std_api_execution.json) execute
real upstream `core`/`alloc` code with runtime inputs on the host and MC6809.
The [record](../tests/results/no-std-api-2026-12-15.json) reports **54 new O0/O2
configurations and 378 verified target executions**, all passing in XRoar:

| Platform | Configurations | Target executions |
|---|---:|---:|
| HDB-DOS, CoCo 1/2, 64 KiB | 18 | 126 |
| NitrOS-9 Level I, CoCo 1/2 | 18 | 126 |
| NitrOS-9 Level II, CoCo 3 | 18 | 126 |

No ROM, Level III or physical-machine qualification is claimed. The compiler,
LLVM and runtime did not need changes for these cases. The existing `.dsk` and
HDB-DOS/OS-9 execution/result pipelines are reused.

## Run it

With the pinned toolchain, shared sysroots and XRoar already built:

```sh
python3 tools/test_no_std_api.py --output build/no-std-api-check --jobs 4
```

This runs units, backend/patch checks, the nine new cases, the three existing
combination cases where applicable, six deliberate carry-flag corruptions and
the typed API inventory. It retains sources, literal vectors, expected/actual
results, compiler logs, `.s`, `.ll`, binaries, maps and execution artifacts.
Overflow checks are explicitly **on** at O0 and O2; intended overflow uses
wrapping operations. Panic policy is abort. Timeouts and the existing distinct
failure statuses remain in force.

The full `tools/test_no_std.py` gate now includes the new cases and mutation
control too. To recheck an already complete new matrix while auditing a previous
full gate against current source/compiler/library/binary fingerprints:

```sh
python3 tools/test_no_std_api.py --output build/no-std-api-final \
  --audit-only --baseline build/no-std-qualified
```

This second form was used to finalize the recorded campaign. It reruns checkers,
metadata inspection and negative controls, but does **not** rerun successful
positive emulator cases. Existing artifacts are reaudited; prior reports are
retained. The previous full campaign's **774 configurations / 14,724 executions**
were reaudited successfully, including its 38 expected Rust panics. Those are
previous executions, separate from the 378 fresh target executions here.

## Cases and oracles

All cases accept `(u16, u16, u16)` and return a logical `u32`. Their 63 literal
input/output vectors are in the manifest; independent Python integer/list
models in [no_std_api_vectors.py](../tools/no_std_api_vectors.py) check those
literals in unit tests. Host agreement is additional evidence. Errors return
case-specific `0xbad4....` values that cannot satisfy the recorded expectations.

| Case | Combined behavior checked |
|---|---|
| `combo_api_string` | Bounded allocation, UTF-8 boundaries, insert/replace/remove/pop, clone/byte round trip; every byte and final arena reclamation |
| `combo_api_btree` | 20 inserts, replacements, split tree with 16 distinct keys, entry/get_mut, eight removals, sorted iteration/all lookups, clear, exactly 20 observable drops and final reclamation |
| `combo_api_deque_heap` | Wrapped deque storage, both slices, make_contiguous/mutation, heap peek_mut and every pop against an independently sorted model; reclamation |
| `combo_api_iterators` | filter/map/fold, enumerate, zip/reverse, next/next_back, Option/Result transformations; zero/one/full runtime lengths |
| `combo_api_intrinsics_bits` | Add/sub/multiply value **and overflow flag**, bit reverse/swap, zero counts and rotations, including zero/all-bits/carry/borrow vectors |
| `combo_api_intrinsics_memory` | Fill/copy, both overlap directions, lengths 0/1/7/8, volatile witness, every word and both canaries |
| `combo_api_enum_niches` | Payload enum pass/return and transitions, NonZeroU16 and nullable-reference niches, aligned live frame |
| `combo_api_uninit_drop` | MaybeUninit initialization/read/drop, ManuallyDrop, aggregate transfer/replace/swap; exact 0/1/3/4 drop observations |
| `combo_api_packed_aggregate` | Packed seven-byte aggregate C↔Rust pass/return, explicit unaligned access, target-specific repr(C) offsets, aligned live frame across C call |

The packed ABI case uses a separately compiled
[C caller](../tests/adapters/api_wire_probe.c) on 6809. It verifies every returned
field and `_Static_assert`s C size/offsets. Host builds use a Rust adapter to the
same shared function; independent C ABI validation is a **target** claim.
Native `repr(C)` layout is checked separately for x86-64 and MC6809. Pointer
addresses are compared only inside each executable, never between architectures.
No references to packed/misaligned fields are manufactured.

## Additional `Vec` mutation coverage (2026-12-16)

[`alloc_api_vec_mutation_matrix`](../tests/no_std_api/vec_mutation_matrix.rs)
adds six fixed runtime vectors for `Vec<u8>`: exact reservation and pushes,
`retain_mut`, `dedup_by_key`, `split_off`, `append` and `swap_remove`. The test
checks the final sequence through a rolling `u32` result and verifies that the
bounded allocator is empty after dropping the vectors. The identical Rust body
runs on host and target. Explicit expected outputs come from the independent
Python model; host comparison is secondary.

All six target configurations passed in XRoar: HDB-DOS, NitrOS-9 Level I and
Level II, each at O0 and O2 (36 target vector executions), with 36 matching host
comparisons. The result record is
[`core-alloc-api-expansion-2026-12-16.json`](../tests/results/core-alloc-api-expansion-2026-12-16.json).
IR checks require each operation and the runtime mutation branches to remain;
O0 assembly checks require emitted calls to the mutation routines.

## Compact `BTreeSet` algebra (2026-12-16)

Three separate cases cover `union`/`intersection`, `difference`, and
`symmetric_difference`, alongside insertion and iteration. Each inserts twelve
distinct input-derived keys into both sets; the pinned `alloc` B-tree node holds
eleven keys, so each test reaches a leaf split. Six vectors include overlapping,
disjoint and duplicate-key patterns. Keeping the three algebra operations in
separate executables controls O0 code size.

All three cases passed on HDB-DOS and NitrOS-9 Levels I/II at O0/O2: 108 target
executions plus 108 host comparisons. The main union/intersection case uses a
608-byte arena; its HDB-DOS O0 map ends at `$7FF0`, 16 bytes below the `$8000`
BSS limit. The separate difference and symmetric-difference maps end at `$7F40`
and `$7930`. The records are
[`btreeset-algebra-2026-12-16.json`](../tests/results/btreeset-algebra-2026-12-16.json)
and [`no-std-api-btreeset-expanded-2026-12-16.json`](../tests/results/no-std-api-btreeset-expanded-2026-12-16.json).

The earlier broad case exceeded the Disk BASIC window. The compact tests do not
cover `range`, `retain`, `split_off`/`append`, or pop operations. Existing
`BTreeMap` cases remain in the suite. Physical CoCo testing is unavailable.

## Complete current API campaign

The current campaign passed 176 new O0/O2 configurations and 1,542 verified
target executions, plus 22 supporting collection/layout/atomic combination
configurations. It passed all 270 unit tests, backend patch/backend checks, the
API mutation control and the fresh `core`/`alloc` inventory. The machine-readable
summary and retained emulator artifacts are under
[`build/no-std-api-btreeset-finalplus-2026-12-16`](../../build/no-std-api-btreeset-finalplus-2026-12-16);
the reproducible full command is:

```sh
python3 tools/test_no_std_api.py --output build/no-std-api-check --jobs 4
```

Generated IR checks require runtime operands to reach the noninlined test body.
At O2 they also require the relevant bit intrinsics, memory movement, volatile
loads/stores, aligned frames and aggregate/helper calls to remain. At compact
O0 the mutation driver must retain `optnone`. These checks supplement execution;
they are not exact assembly snapshots.

## Fit within BASIC's memory map

Initial O0 String/BTreeMap modules failed OS-9 Level I with `E$MemFul`; the early
HDB-DOS BTreeMap and deque builds exceeded writable RAM below `$8000`. These
failures are retained under `build/no-std-api-first`, `build/no-std-api-memory`,
`build/no-std-api-btree-*` and `build/no-std-api-qualified`.

The final cases use the existing size-optimized panic adapter and runtime
library, with smaller bounded arenas: String 512 bytes, BTreeMap and deque/heap
256 bytes each. BTreeMap's checker and two-byte drop-counted value type live in
[api_verifier.rs](../tests/adapters/api_verifier.rs), compiled separately at Oz;
the O0 driver still inserts, modifies and removes at O0. The checker preserves
all original iteration, lookup, drop and output assertions. Its private drop
counter is used only by sequential test calls; no signal/interrupt handler
accesses it. It is test support, not a public concurrent runtime facility.

The final HDB-DOS BTreeMap O0 map ends its BSS at `$7fa2`, below `$8000`. No loader,
result-block address, executable format or BASIC memory convention was changed.
This is compact O0 application testing, **not** an assertion that all upstream
core/alloc dependencies fit with optimization disabled.

## API evidence and remaining scope

[The explicit claim catalog](../tests/no_std_api_coverage.json) binds each API
claim to a case assertion witness. The pinned rustc metadata driver now records
typed HIR calls, their receiver/type arguments, source owner/line and stable
`DefPathHash`. Only reachable explicit calls from the Rust entry (or the named,
independent native probe) can bind. A dead helper's calls cannot qualify an API.
Two existing cases add Vec/Rc/RefCell and packed-memory witnesses.

Each target records **111 distinct typed call-target identities**; the export
inventory receives bounded bindings for **263 visible paths** out of 25,777.
Some additional public primitive methods are retained only in typed-call records
because the declaration traversal does not enumerate them. Aliases explain the larger path
count; these are not correctness percentages. Generic methods are qualified
only for the recorded concrete types and vectors. Specializations such as
`NonZeroU16` do not qualify `NonZeroU32`. Const size/alignment observations are
checked by the cases but excluded from runtime-call counts.

The six positive compile-only probes still generate objects on both targets.
Their bundles never grant execution status to a whole API family. Native
`core::sync::atomic::AtomicU8/U16` is enabled and execution-tested on DECB;
OS-9 retains a checked unsupported diagnostic for `AtomicU16`.
This recorded gate covers the original Rust `asm!` subset: generic
`inout(reg)` `tfr` executes with six vectors per O0/O2 profile and operand-free
`nop` is compile/assemble checked. Named physical registers and the subsequent
[expanded register/clobber contract](inline-assembly.md) have a separate gate. The optional portable-atomic/Arc provider has separate
qualification.

Implicit trait/drop calls, primitive methods absent from the export traversal,
unlisted closure callees, other layout/niche/ABI combinations, OOM/exceptional
paths, SIMD and variadics remain explicitly unqualified. `NOT_QUALIFIED` means
no binding in this inventory; it does not establish that an API is broken.

The negative control suppresses the target addition-overflow flag for
`65535 + 1`. All three transports reject it at O0 and O2 with `WRONG_RESULT`,
actual `0xbad45001`, while the host still passes. These six rejected executions
are separate from the 378 successful target executions.

The exact current raw inventory and mutation paths are in
`build/no-std-api-final/summary.json`. Representative generated assembly:

```text
build/no-std-api-final/hdbdos/decb/combo_api_string/O0/regression.s
build/no-std-api-final/nitros9-l1/os9/combo_api_btree/O2/regression.s
build/no-std-api-final/nitros9-l2/nitros9-l2/combo_api_packed_aggregate/O2/regression.s
```

## DECB core atomics follow-up

After rebuilding the pinned DECB sysroot, run the compiler lowering checks and
the shared host/HDB-DOS case at O0/O2 with one command:

```sh
XROAR="$PWD/.tools/xroar-input/bin/xroar" \
  python3 tools/test_core_atomics.py --output build/core-atomic-check --execute
```

The execution option requires the configured XRoar binary and local debugger
transport. It checks the `.dsk` runs as well as the backend IR lowering. It
also installs a Rust `core::sync::atomic` callback as the DECB VSYNC handler
while the main loop updates the same `AtomicU16`. The callback and foreground
loop both call compiler builtins helpers. The case checks that three VSYNC
ticks arrive, the combined update count is exact, runtime work matches its
local calculation, and the original interrupt mask state is restored. This
tests IRQ interleaving in XRoar on a single CPU.

The DECB target enables `AtomicU8`, `AtomicU16`, and 16-bit pointer atomics.
The 6809 has no atomic opcodes: LLVM lowers operations to software helpers in
`runtime/core_atomics_decb.c`. Each helper saves the current condition code,
masks IRQ and FIRQ through `runtime/critical.S`, performs the operation, then
restores the saved mask state. This is a single-CPU interrupt-exclusion
contract; it does not provide SMP or process-shared synchronization.

`combo_api_core_atomics` runs the same six runtime vectors on host and
HDB-DOS/DECB at O0/O2. It exercises 8-bit and 16-bit loads, stores, exchange,
compare-exchange success and failure, fetch add/sub/and/or/xor/nand, 16-bit
pointer operations, and system/single-thread fences. Pointer values are
compared without comparing host and target addresses. `core_atomic_irq_interleave`
adds three input vectors at O0/O2 for the live VSYNC contention path. The
independent model and emitted assembly checks are in
`tools/no_std_api_vectors.py` and `tools/no_std_api_checks.py`. XRoar verified
all 12 operation-matrix runs and all six IRQ-interleaving runs. The latter's
assembly, disk images, maps and logs are retained under
`build/core-atomic-irq-stress-network/` and
`build/core-atomic-irq-stress-network-O2/`.

## Core slice and enum-result follow-up

`core_api_slice_transpose` adds six fixed vectors for a sorted runtime-built
`Vec<u16>`, `partition_point`, present/absent binary searches, `Iterator::try_fold`
success and early-stop paths, and both `Option<Result<..>>::transpose` and
`Result<Option<..>>::transpose`. The independent Python oracle and explicit
vectors are in `tools/no_std_api_vectors.py` and
`tests/no_std_api_execution.json`. HDB-DOS and NitrOS-9 I/II passed all six
vectors at O0/O2: 36 verified target executions. Its bounded 96-byte arena
reclaims all allocated bytes. The typed-call audit binds 14 API identities per
target, including `Vec` reservation/push/drop and core slice/iterator/enum
methods. Matching them against the prior export inventory adds 54 public or
re-export paths per target. This is a targeted increment, not a completeness
percentage, and the main inventory report has not been regenerated as one
combined report. The case makes no host/target layout comparison. XRoar evidence is in
[`core-api-slice-transpose-2026-12-16.json`](../tests/results/core-api-slice-transpose-2026-12-16.json).

## BTreeSet boundary and mutation cases

Six cases now exercise `BTreeSet::range`, `retain`, `split_off`, `append`,
`remove`, `pop_first`, and `pop_last`. Each uses 12 runtime vectors, checks
membership, lengths or returned extrema, and verifies that dropping the set
returns the bounded arena to empty. The vectors include empty, singleton and
multi-entry sets, runtime-present and absent removal keys, duplicate append
keys, and pivots at the ends of the set's key range. The API inventory records
typed calls from the shared helper crate as well as the caller. Structural
checks confirm the operation remains in LLVM IR and generated 6809 assembly.

The complete core/alloc gate now passes with these and the BTreeMap cases: 176
configurations, 1,542 target executions, and 22 supporting combination
configurations.
HDB-DOS, NitrOS-9 Levels I/II and host results matched the explicit vectors at
O0/O2. For Disk BASIC, the `range` implementation is in the O0 test crate; the
larger tree operations are called through shared helpers compiled at `-Oz`,
while their test wrappers and input/result transport remain O0. This keeps the
`.dsk` images inside the writable RAM window ending at `$8000`; the five helper
case maps end between `$6D40` and `$7CD0`. Thus the HDB-DOS O0 configuration
tests O0 call/transport code and size-optimized collection operations; it does
not claim that those large generic operation bodies were emitted at O0.

The complete gate, maps, generated assembly, disk images and emulator logs are
under `build/no-std-api-btreeset-finalplus-2026-12-16/` and summarized in
[`btreeset-operations-2026-12-16.json`](../tests/results/btreeset-operations-2026-12-16.json).

OS-9 deliberately retains `max-atomic-width = 0`: its native `core` exports no
`AtomicU16`, as checked by a compile-fail probe. The separately initialized
OS-9 portable-atomic provider has a different contract and remains available
through `coco-runtime` when explicitly configured. Physical CoCo validation
is still pending. The machine-readable record is
[`core-atomics-decb-2026-12-16.json`](../tests/results/core-atomics-decb-2026-12-16.json);
the DECB/OS-9 compile-probe matrix is in `build/core-atomics-inventory/`.

## BTreeMap boundaries and mutations

Six separate executables add runtime-vector coverage for `BTreeMap::range`,
`retain`, `split_off`, `append`, `remove_entry`, `pop_first` and `pop_last`.
They check returned key/value pairs, surviving ordered contents or
boundary-selected values, map lengths, and empty source maps after `append`.
Twelve vectors per operation include end-of-keyspace ranges, pivots outside
and inside populated keys, removal hits/misses, and overlapping and disjoint
append inputs. Shared Rust bodies run on host and target; an independent Python
model supplies expected outputs.

All six cases passed on HDB-DOS, NitrOS-9 Level I and Level II at O0/O2:
36 target configurations and 432 verified target vector executions, plus 144
host vector comparisons. The typed-call inventory found 15 reachable callsites
and nine operation identities per target, binding 18 public export paths per
target to these assertions. This is a focused BTreeMap inventory; it does not
qualify the whole `core` or `alloc` export set.

Disk BASIC O0 uses the shared size-optimized API adapter. The `append` case is
bounded to four entries per source map so it fits the writable RAM window while
covering duplicate and disjoint key behavior; its O0 BSS ends at `$7EB0`. The
largest HDB-DOS O0 image also remains below `$8000`. Per-vector results, maps
and assembly are under [`build/btreemap-api-work`](../../build/btreemap-api-work);
the machine-readable summary is
[`btreemap-api-expansion-2026-12-16.json`](../tests/results/btreemap-api-expansion-2026-12-16.json).

Re-run the target matrix with:

```sh
python3 tools/smoke.py --manifest tests/no_std_api_btreemap_execution.json \
  --target decb --storage hdbdos --overflow-checks on --results-dir build/btreemap-api-work/hdbdos-final
python3 tools/smoke.py --manifest tests/no_std_api_btreemap_execution.json \
  --target os9 --os9-profile nitros9-l1 --overflow-checks on --results-dir build/btreemap-api-work/nitros9-l1
python3 tools/smoke.py --manifest tests/no_std_api_btreemap_execution.json \
  --target os9 --os9-profile nitros9-l2 --overflow-checks on --results-dir build/btreemap-api-work/nitros9-l2
```

Recreate the focused declaration/call inventory from retained execution
evidence with:

```sh
python3 tools/core_alloc_inventory.py \
  --evidence build/btreemap-api-work/btreemap-execution-evidence.json \
  --coverage tests/no_std_api_btreemap_coverage.json \
  --output build/btreemap-api-work/inventory
```
