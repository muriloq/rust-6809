# Allocator correctness and resource regression gate

This page records the initial eight-seed campaign. The [current v5 expansion](alloc-expanded-v5.md) measures all six vectors and reduces test stack use.

The focused gate exercises fallible collections, real arena exhaustion,
fragmentation/reuse and deterministic programs combining collections, closures,
moves and observable destruction. It targets HDB-DOS on a 64 KiB CoCo 1/2,
NitrOS-9 Level I on CoCo 1/2 and Level II on CoCo 3. ROM applications and Level III
remain outside this qualification. The existing `.dsk`, IDE packaging, loader,
OS-9 supervisor and result protocols are reused.

```sh
python3 tools/test_alloc_stress.py --output build/alloc-check --jobs 4
```

Prerequisites are the pinned toolchain/shared sysroots, existing boot images and
`python3 tools/setup_stack_profiler.py --jobs 4`. The isolated profiler XRoar is
installed inside this repository; normal `~/xroar` is unchanged.

The command runs all hand-written and generated cases at host and MC6809 O0/O2,
with overflow checks explicitly on, independent expected vectors, timeouts,
backend/patch checks, negative controls, then actual resource measurements and
checked-in ceilings. O0 application drivers retain `optnone`; core/alloc,
allocator test support, native adapters and panic adapters use size optimization.
This does not qualify a fully unoptimized upstream library within 64 KiB.
The full `tools/test_no_std.py` gate also includes these cases and resource checks.

## Verified result

The [2026-12-15 record](../tests/results/alloc-stress-2026-12-15.json) passes:
**84 configurations / 504 functional executions**, plus **168 profiled executions**
of the same binaries. All **256 unit tests**, backend and compiler-patch checks
pass. Six target allocator corruptions were rejected at O0/O2; four inflated
resource records were rejected by their respective ceilings.

| Platform | Configurations | Functional / profiled executions | Maximum measured stack | Maximum global heap |
|---|---:|---:|---:|---:|
| HDB-DOS | 28 | 168 / 56 | 1,797 B | 512 B |
| NitrOS-9 I | 28 | 168 / 56 | 1,878 B | 512 B |
| NitrOS-9 II | 28 | 168 / 56 | 1,878 B | 512 B |

The earlier full gate's 774 configurations / 14,724 executions were reaudited
against current linked inputs, not reexecuted. An additional compatibility run
freshly executed the existing String/BTreeMap cases: 12 configurations / 72
vectors, all passing, under `build/alloc-compat`. These supporting reruns are
separate from the new 84-configuration matrix.

## Cases and inputs

[Six shared Rust cases](../tests/alloc_stress.json) have six explicit runtime
input/expected-output vectors each. [Independent Python models](../tools/alloc_stress_models.py)
check the committed literals; host differential agreement is additional evidence.

| ID | Checked behavior |
|---|---|
| `alloc_oom_vec` | Failed growth preserves pointer, capacity, length and every element; retry succeeds and result is consumed |
| `alloc_oom_string` | Failed UTF-8 String growth preserves pointer, capacity and every byte; retry/append succeeds |
| `alloc_oom_deque` | Fail growth of a wrapped deque; both slice addresses/lengths and every logical value remain intact; retry works |
| `alloc_oom_exhaust` | Eight live 64-byte allocations fill the 512-byte arena; ninth returns null; verify every byte, free/reallocate and resume Vec use |
| `alloc_fragmentation` | Fill/free alternating 32-byte blocks; 48-byte allocation fails despite 256 free bytes; free a neighbor and reuse the resulting run; 1,024–2,560 mixed-alignment allocations with live byte/canary checks and permuted frees; full arena is reusable |
| `alloc_churn` | Vec growth, String and wrapped queue construction/mutation/destruction over 256–352 rounds; at least 1,024 actual global allocations and no final leak |

The test allocator routes allocations *inside* the test to the same bounded
`GlobalArena<512,32>` on host and target. Host argument parsing/output uses System
outside that interval. Pointer ownership is recorded so deallocation returns to
the correct allocator. A one-shot failure hook exercises fallible reserve paths;
real physical exhaustion is a separate case. This adapter is test-only,
single-threaded and never used by IRQ/signal callbacks. No concurrent allocator
or unwinding support is claimed.

All hand cases check final reclamation. Fragmentation uses a separate guarded
local `Arena<512,32>` so its pool contributes to **stack**, not global heap peak.
Its alignments cover 1, 2, 4, 8, 16, 32 and 64 bytes. Allocations are valid,
nonoverlapping and freed once; no misaligned references are manufactured.

The first exhaustion test exposed allocation elision in optimized host code.
Volatile pointer stores/reads now retain the live allocation set and failed
allocation probe. Generated IR and assembly are retained for inspection.
Redundant individual source operations may still be optimized away; the claim
is the checked workload, not an instruction-for-instruction translation.
The fragmentation O0 vectors use 600 simulated seconds, preserving the entire
load that exceeded the old 120-second budget. Host wall watchdogs remain bounded.

## Differential grammar 4

[The generator](../tools/differential_alloc.py) renders its own bounded AST;
rustc remains the only Rust parser/type checker/borrow checker. Each seed has
24 operations, guarantees the twelve productions before seeded combinations,
and uses 0–3 runtime-selected loop iterations. Eight seeds run in this gate.

The grammar combines `Vec<Token>`, `VecDeque<u16>`, `Option<Token>`, push/pop,
insert/remove, rotations/swaps, `iter_mut` with mutable closure captures,
noninlined calls, replace/take, retain and split/extend. Token destruction is
observable before and after collection destruction. A separate Python list
interpreter tracks values, moves, creation/drop counts and expected outputs.
Fixed-width wrapping arithmetic and valid bounded indices avoid target-layout
assumptions and undefined behavior.

Each seed retains its AST, source, literal inputs/outputs, body hash, compiler
and linker diagnostics, assembly/IR and execution artifacts. Source bodies are
checked to be distinct beyond their seed comments. A value discrepancy triggers
bounded reduction using the existing step reducer; the reduced case must still
reproduce the discrepancy. Compile failures, traps, timeouts and runner errors
stay distinct and are retained, never treated as reducible value mismatches.
These eight seeds are examples, not exhaustive fuzzing or a proof of correctness.

## Resource measurements and ceilings

The same verified binaries contain a small native C wrapper around `rust_entry`.
The existing external assembly markers bracket the call. A separate XRoar
observer samples S at instruction boundaries, including reserved/unwritten
frames. Native Rust arena packets report capacity, live/peak block bytes,
allocation count and failures. Completion and expected output are verified
again in each profiling execution.

Measurements use the first and last literal vectors per executable. They are
bounded peaks for these inputs, not universal worst-case bounds. Code and static
RAM come from linked map sections; OS-9 declared page-rounded footprints are
also published. Arena capacity is already in static RAM: **do not add heap peak
to static RAM again**. Kernel/IRQ/other-process frames are excluded on OS-9;
HDB-DOS observation includes any BASIC IRQ frames during the interval.

[Checked-in ceilings](../tests/alloc_resource_limits.json) distinguish every
case, profile and optimization. Initial headroom is 5% plus 64 bytes for code,
32 bytes for static RAM, 10% plus 32 bytes for stack, and one arena block for
nonzero heap peak, rounded to 16 bytes. Stack ceilings are capped at 1,984 bytes
(2 KiB minus a 64-byte caller reserve); global heap cannot exceed 512 bytes.
The zero global-heap fragmentation case stays at zero. Every excess or missing
case limit fails the gate. Four deliberately inflated resource fields verify
that all four ceiling checks reject excesses.

The initial-policy utility refuses to overwrite an existing limit file.
Investigate regressions before changing ceilings; the normal test command never
regenerates them. New seeds need explicitly reviewed additional limits.

## Profiler regression fixed during qualification

The existing Level II observer excluded all PCs at or above `$e000`, assuming
that whole range belonged to kernel code. These small modules actually execute
there, producing a rejected zero-sample packet (`65535 0 0 0`). This was an
instrumentation failure; functional outputs had already passed.

An explicit code-range filter can now include high user addresses. The new
adapter finds the loaded module, verifies its **entire contents** against the
verified executable and supplies its exact body range, retaining the existing
user-task/MMU filter. The default filter behavior for other profiler clients is
unchanged. A native C unit regression executes the actual observer function:
high code is sampled only with its explicit range; kernel task, wrong MMU bank
and out-of-range code remain excluded. The old observer fails that regression.
A real high-address Level II executable verifies the fix end to end.

After fixing the observer, all resource measurements were repeated with the
rebuilt isolated emulator and its clock, unwritten-frame, RAM and code-filter
calibrations. Earlier failed observations and the original emulator binary are
retained. Functional Rust binaries were unchanged and reaudited rather than
recompiled for this instrumentation correction.

For interruption recovery, `--resume` requires identical inputs and reaudits
all positive records. `--resume --audit-update` permits only observer/checker
changes, reruns checks and measures resources into a fresh directory; changes
to Rust cases, generator/oracles, target compiler or LLVM require a fresh run.
An initial measurement with no ceiling file reports `MEASURED_AWAITING_LIMITS`,
not PASS. Qualify after reviewing the initial policy by resuming the campaign.

The [published JSON](../tests/results/alloc-stress-2026-12-15.json) and
[CSV](../tests/results/alloc-stress-2026-12-15.csv) distinguish functional and
profiled executions, prior-campaign reaudit, negative controls and measured
peaks. Raw artifacts are under `build/alloc-stress-qualified`; its summary names
the current resource directory. Representative assembly:

```text
build/alloc-stress-qualified/hand-hdbdos/decb/alloc_oom_vec/O0/regression.s
build/alloc-stress-qualified/hand-nitros9-l1/os9/alloc_fragmentation/O2/regression.s
build/alloc-stress-qualified/generated-nitros9-l2/seed-00000000/results/nitros9-l2/alloc_generated_00000000/O2/regression.s
```

Physical CoCo 1/2 with mini IDE validation remains pending.
