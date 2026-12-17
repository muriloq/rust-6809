# Reduced test frames, complete vectors and collection grammar 5

The [qualified record](../tests/results/alloc-expanded-v5-2026-12-15.json) passes
**228 configurations / 1,368 functional executions**, and **1,368 profiled
executions** covering every explicit vector on HDB-DOS and NitrOS-9 I/II.
All 265 unit tests, backend/patch checks, six OOM corruption controls and four
resource-ceiling excess controls passed their expectations.

```sh
python3 tools/test_alloc_stress.py --output build/alloc-v5-check --jobs 4
```

Defaults are 32 seeds of grammar 5, O0/O2, overflow checks on and all six vectors.
The full no_std gate uses `--alloc-seed-count 32` independently of its integer
corpus seed count. Existing build/boot-image/profiler prerequisites remain as
[documented for the allocator gate](alloc-stress.md).

## Measured stack reduction

| Profile | Previous fragmentation O0 peak | New peak over all six inputs | Reduction |
|---|---:|---:|---:|
| HDB-DOS | 1,797 B | 997 B | 800 B |
| NitrOS-9 I | 1,878 B | 989 B | 889 B |
| NitrOS-9 II | 1,878 B | 989 B | 889 B |

Previous peaks used the first/last inputs. The [comparison record](../tests/results/alloc-frame-comparison-2026-12-15.json)
compares those identical inputs explicitly and also records the new six-input
maximum. The maxima across the entire new corpus are 997/989/989 bytes for the
three profiles; global arena maximum remains 512 bytes in real exhaustion.

The large frame was test overhead: O0 materialized an arena initializer temporary
and kept both test phases' scratch storage in one frame. The arena and canaries
still live on stack at the same capacity. A const initializer removes the O0
copy; separate `holes` and `rounds` functions bound temporary lifetimes. In
Level I O0, the main fixed reservation falls from 1,792 to 656 bytes; the phases
reserve 206 and 239 bytes, and the allocator's fixed reservation is 22 bytes.
These prologue reservations exclude register saves, alignment and callees;
instruction-observed call-chain peaks are the primary measurement.

Optimized builds use the original compact constructor and inline the phase
helpers. The initializer values, allocation counts, patterns, canaries, input
vectors and checks are unchanged. No temporary is moved to a global buffer or
heap to disguise stack use. O0 drivers remain `optnone`; O2 stack also drops
16 bytes in the fragmentation case.

There are real footprint tradeoffs. HDB-DOS O0 code plus read-only data grows
268 bytes while stack drops 800 bytes. Level I/II O0 code plus read-only data
drops 509 bytes while stack drops 889 bytes. Level I/II O2 code grows 131 bytes
while stack drops 16 bytes; it stays within its prior code allowance. The
comparison's component sum is not the OS reserved footprint: the configured
2 KiB process stack reservation has not been reduced.

## Every vector is measured

The profiler selects the complete explicit vector list, with exact input and
expected-output matching. A focused unit rejects a first/last-only report even
when those two executions pass. Every measured run must complete with the
expected result, intact runner guards and zero final global heap use. Workers
run independent emulator processes in parallel. Raw packets, stack registers,
module/MMU filters and per-vector outcomes remain available.

`code_bytes` now includes separate `.rodata` output sections as well as `.text`.
Previously the OS-9 metric omitted `.rodata`; HDB-DOS already folded it into
`.text`. Both fields are separately published in the [CSV](../tests/results/alloc-expanded-v5-2026-12-15.csv).
The [v5 policy](../tests/alloc_resource_limits_v5.json) migrates an existing
code ceiling by adding exactly its previously uncounted baseline `.rodata`;
it does not regenerate headroom from a larger new measurement. Existing static
RAM/heap ceilings do not grow, and fragmentation stack ceilings are tightened.
Policy unit tests reject any excess after that exact metric conversion.

One intermediate HDB-DOS O2 build exceeded the old code ceiling. Allowing phase
inlining at O2 and retaining its compact constructor solved it; the ceiling was
not increased. O0 and O2 choose equivalent initializer values through the normal
debug-assertions configuration; overflow checks are explicitly enabled in both.

## Grammar 5 and fixed expectations

The new corpus has 32 distinct programs with 24 operations each and fourteen
guaranteed productions. In addition to the existing collection/move/closure/drop
operations, it holds an anchor allocation across temporary allocations and
injects fallible growth failures after mutating live vector elements. It checks
pointer/capacity/length, every preserved element and unchanged drop count after
the failure. Anchors survive the rounds and participate in the logical result.
The independent list model includes mutations and failure counts.

[Grammar 4 reference vectors and body hashes](../tests/alloc_grammar4_reference.json)
preserve the previous eight-program corpus byte-for-byte. [Grammar 5 frozen
AST hashes and literal vectors](../tests/alloc_grammar5_vectors.json) preserve
all 32 initial programs' semantics across renderer refactoring. Host O0/O2 and
all three targets check those independent expectations.

Seed 29 initially exceeded writable HDB-DOS RAM at O0: five retain sites created
five specialized closures. The renderer now calls one noninlined retain helper
with explicit mask/round arguments. It keeps all operations, vectors, seeds,
mutations and drop checks. The same seed passes O0/O2. Its original linker
failure and assembly remain under `build/alloc-expand-v5`; it is permanently
included in the 32-seed reference corpus.

The [retained-path audit](../tests/results/alloc-v5-paths-2026-12-15.json) verifies
growth calls in both optimized temporary/fault helpers across 96 configurations
and checks observed failure counts against the AST and runtime loop count in
all 1,152 generated-program profiling executions. This checks that intended
allocation/failure work survived optimization.

## Evidence and reuse

The full expanded matrix ran under `build/alloc-expand-v5-qualified`. After its
measurements identified the O2 code regression, only fragmentation source
changed. `tools/qualify_alloc_overlay.py` permits exactly that source change,
rebuilds/reexecutes its six configurations and 36 vectors, then profiles all 36
again. Every other case is reaudited against current source, literal vectors,
compiler/sysroot/native dependency fingerprints, raw outcome and binary hash.
Cached resource packets must match their binaries, full vector lists and raw
per-vector files. Original artifacts are never rewritten.

The final composite is `build/alloc-expanded-final`: 222 retained and six
rebuilt configurations. The ordinary command above performs a fresh complete
run. The earlier full smoke's 774 configurations / 14,724 executions were
reaudited, not reexecuted. These counts are distinguished in the report.

This is bounded emulator evidence. It does not establish universal worst-case
stack use, concurrent allocation, hardware behavior or unrestricted core/std
compatibility. Physical execution and further f64/f128 work are deferred from
the next increments; see [software priorities](next-core-std.md).
