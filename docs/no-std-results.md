# Current no_std qualification results

Executed in XRoar with the current patched LLVM; no physical hardware claim.

Latest: [expanded allocator v5](alloc-expanded-v5.md), **228 configurations / 1,368 functional and 1,368 profiled executions**, all vectors measured. Maximum observed stack is **997 bytes**. Earlier campaign counts below are historical and are not additive to overlapping case versions.

[Next software priorities for no_std/core/std](next-core-std.md) defer physical execution and f64/f128 work.

The [allocator/resource increment](alloc-stress.md) adds **84 configurations / 504 fresh functional executions**, plus **168 profiled reruns**. All 256 units and six deliberate OOM corruptions pass their expectations; four resource-limit excess controls are detected. The current bounded matrix totals **912 configurations / 15,606 functional target executions** across the recorded campaigns, with earlier executions reaudited rather than repeated. [JSON/CSV record](../tests/results/alloc-stress-2026-12-15.json).

The [new core/alloc increment](no-std-api-execution.md) adds **54 O0/O2 configurations / 378 fresh verified target executions**, with nine collection/intrinsic/layout cases and six detected carry-flag corruptions. Its **246 unit tests**, backend and patch checks pass. The earlier full campaign below was reaudited against current linked inputs; its emulator runs were not repeated. Combined records cover **828 configurations / 15,102 target executions**.

[New qualification record](../tests/results/no-std-api-2026-12-15.json).

The targeted core API follow-up adds **6 O0/O2 configurations / 36 verified
target executions** for `Vec` allocation/release combined with sorted-slice
searches, `Iterator::try_fold`, and both enum/`Result` transpose directions.
It binds 14 concrete typed API identities and 54 corresponding export/re-export paths per target against the
prior inventory snapshot; the main inventory report has not been regenerated
as one combined report. See the [follow-up evidence](../tests/results/core-api-slice-transpose-2026-12-16.json).

| Profile | O0/O2 configurations | Verified target executions |
|---|---:|---:|
| hdbdos | 258 | 4868 |
| nitros9-l1 | 256 | 4890 |
| nitros9-l2 | 260 | 4966 |

Total: **774 configurations / 14724 target executions**, including **38 expected Rust panics (initialization, arithmetic and bounds checks)**. All passed their declared expectations.

Also passed: 232 pipeline unit tests, 16 host runtime tests, forced-fallback atomics with 80,000 contended increments, backend/verifier checks and reproducible/idempotent LLVM patch reconstruction.

All **91 main smoke cases** and all **four expected-panic cases** ran at O0/O2 on each active profile.

Eight distinct grammar-3 programs ran on all three profiles, host and target O0/O2: **288 target differential executions**. Three new manual combination cases check six literal boundary vectors each. Eighteen deliberately corrupted target runs were rejected by their oracles; they are separate from the successful-execution total. Both backend bugs found during expansion fail with the preserved old LLVM and have permanent regressions.

[Commands and scope](no-std-qualification.md), [qualification record](../tests/results/no-std-2026-12-15.json), [API record](../tests/results/core-alloc-inventory-2026-12-15.json).

## core/alloc qualification gaps

Visible export paths include aliases, associated items and unstable APIs; these counts are not completeness percentages. Metadata traversal does not completely enumerate implicit trait impls, primitive inherent methods or macro expansions.

| Target | Declared export paths | Paths with explicit bounded execution mapping | Not yet qualified by this inventory |
|---|---:|---:|---:|
| decb | 25777 | 263 | 25514 |
| os9 | 25777 | 263 | 25514 |

The new mapping records 111 typed API identities per target, associated with exact export identities and concrete call arguments. Reexports explain the 263 paths. Specializations are bounded to their tested types. The mapping covers selected current cases. An unqualified path may already work or have other historical tests; absence of mapping is not proof of a compiler defect. All six positive code-generation probes passed on both targets; object generation alone does not establish linking/execution.

| Next work | Current evidence / limit |
|---|---|
| Broaden core/alloc API execution probes | String, BTreeMap, VecDeque, BinaryHeap, iterators and selected Vec/Rc/RefCell APIs now have dedicated typed runtime bindings; selected Vec/String/VecDeque OOM preservation/recovery now pass the separate allocator gate; other methods/types and untested failure paths need qualification |
| Qualify more intrinsics | Full exported intrinsic candidate lists remain in per-target entries/summary; compilation and runtime are unverified unless explicitly recorded |
| Extend layout/ABI combinations | Selected payload enums, Option niches, MaybeUninit/ManuallyDrop and packed C/aligned-frame combinations pass; unlisted combinations, variadics and SIMD remain outside qualification |
| Rust inline assembly | Checked unsupported diagnostic; external .S remains the supported adapter |
| Native core atomics | Checked unavailable AtomicU16; optional portable-atomic/Arc is qualified separately for its documented platform/provider scope |
| Physical CoCo 1/2 plus mini IDE | Still pending; emulator results do not replace it |

Raw current API entries/report: the `inventory` path in `build/no-std-api-final/summary.json`. Previous inventory: `build/no-std-qualified/api-inventory`. Each execution folder retains generated `.s`/`.ll`, case source, vectors, expected/actual output, disk/IDE images, map and execution diagnostics.
