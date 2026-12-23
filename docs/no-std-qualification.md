# Consolidated no_std qualification

The active scope is 64 KiB CoCo 1/2 with HDB-DOS/mini IDE, NitrOS-9 Level I
on CoCo 1/2, and NitrOS-9 Level II on CoCo 3. ROM and Level III are excluded.
XRoar execution is required; successful compilation alone is not a pass.

## One command

After the normal pinned compiler and local firmware setup:

```sh
python3 tools/test_no_std.py --output build/no-std-check --jobs 4
```

Choose a fresh output directory. The default rebuilds the DECB/OS-9 native
support, core and alloc, and refreshes the optional std sysroots to preserve
identical std/no_std core artifacts. Tests exercise no_std executables; this
refresh does not qualify the std service matrix. `--reuse-build` checks current
core input hashes and artifact identity instead of rebuilding.

The gate records each stage's command, diagnostic log, status and elapsed time.
Structural checks decode the large-frame indexed offsets, check live volatile
inputs and indirect calls, confirm actual arena inlining, and require optnone
on compact-LTO O0 combination bodies.
It fails on compile, link, runner or timeout errors, absent cases/optimization
levels, changed source/dependencies, unverified completion or wrong outputs.
`--resume --reuse-build` can reuse successful stages only with identical campaign
inputs; final execution audits still run. Previous failed summaries/logs are
preserved. A changed compiler/source requires a fresh campaign.
`--audit-update`, used with resume, permits only an explicit collector/checker
update: it records old/new hashes, reruns units/backend checks and reaudits all
native results. Changes to LLVM, runtime, case bodies or vectors still require
a fresh campaign. The initial collector correction limits OS-9 relocation
replays to OS-9; HDB-DOS keeps its original, non-relocated vector count.

## Executed scope

| Group | Coverage |
|---|---|
| Host/compiler | Runtime alloc tests, forced software atomics and contended RMW, pipeline units, LLVM patch reconstruction/idempotence, backend regressions, fences and critical-section types |
| Main smoke | All 91 cases from `tests/cases.json`, with unchanged vectors; the base group runs first and the remaining integer/control-flow/kernel/f128 cases complete coverage without repeating it |
| Expected panics | Complete `tests/panic.json`, separate from normal results and initialization panics |
| Aligned frames | Original loaded comparison and real inlined arena regressions at O0/O2 |
| Shared core | Both floating parsers on all active platforms; floating formatting additionally on Level II, with existing literal bit/byte expectations |
| Runtime services | Existing `tests/services.json` and `tests/shared_services.json` cases |
| Atomics/Arc | Existing HDB-DOS and process-private OS-9 suites, initialization panics, independent CPU/signal witnesses and relocation replays |
| Firmware/kernel drivers | HDB-DOS critical sections, BASIC firmware, real VSYNC, external input and combined driver lifecycle; OS-9 kernel devices and binary/keyboard input on I/II |
| New combinations | Aligned frame + Rc/RefCell/Vec + indirect aggregate calls; packed/unaligned access + overlap + canaries; OS-9 deferred signals + Box/Vec/RefCell + aligned stack witness |
| Differential generation | Eight seeds by default, grammar 3, host O0/O2 and target O0/O2, same six runtime vectors and independent integer expectations; every seed runs on all three active profiles |
| Negative controls | Deliberate copied-buffer check corruption on each transport; corrupted HDB-DOS mask restoration; bypassed OS-9 dispatch gate on I/II |
| API inventory | Actual compiler metadata, selected code-generation probes and bounded current execution evidence |

The HDB-DOS driver scope does not claim a newly qualified external CART FIRQ
source. Physical hardware, complete core/alloc APIs/layouts, the full binary128
matrix and the entire std/compiler regression suite are outside this gate.
Panic cases are counted separately from normal results. Floating formatting is
not silently skipped: its platform restriction is explicit above and in the
runner's recorded resource limits.

## Combination and differential sources

`tests/no_std_combinations.json` contains six boundary-focused vectors per
case, including zero, byte carry, all bits set, signed-boundary bit patterns,
alternating bits and zero/one/many iterations. Expected outputs are literal;
host equality is additional evidence. Each case checks its own invariants and
consumes runtime inputs. Allocating cases verify that their bounded arena is
empty after all owners drop. The signal adapter uses real F$Send/F$Icpt on
OS-9 and supplies the same callback events on the host; callbacks execute in
main context after the exclusion section.

`tools/differential.py --grammar 3` preserves grammars 1/2 and adds aligned-frame
loaded-pointer joins and mixed-width aggregate returns to their existing
references, payload enums, cross-crate calls and indirect calls. Every production
appears before seed-dependent combinations. Pointer comparisons use valid array
elements; integer arithmetic wraps explicitly, loops and indices are bounded.
A separate Python evaluator defines results. Each seed retains program.json,
Rust source, inputs/expected values, compiler fingerprints, IR, assembly and
execution artifacts. `--minimize-on-failure` reproduces and reduces value
mismatches; other failures remain distinct and are not mislabeled as semantic
mismatches. The CLI now supports `--storage hdbdos`, including reduction replays.

## Bugs found by the expanded tests

1. **O0 pointer comparison in a realigned OS-9 frame.** A loaded pointer can
   remain a register operand, requiring two INDEX16 registers when only X is
   available. The single-index pass now copies both comparison operands into
   ACC16, in addition to the earlier memory-operand correction. The defined
   `os9-aligned-register-compare.ll` and generated runtime programs retain this
   failure permanently.
2. **O2 same-destination branch relaxation.** Fused comparison lowering can leave
   a conditional and unconditional branch to the same distant block. Generic
   relaxation redirects their shared CFG edge more than once, corrupting the
   graph and sometimes crashing the compiler. The existing final branch-fold
   pass now removes the redundant conditional before relaxation. The minimal
   `os9-same-destination-branches.mir` checks a destination beyond the short
   branch range with the machine verifier; the signal/collection case checks
   execution. No kernel, loader or executable-format change is needed.

Both failures were reproduced using a preserved pre-fix LLVM shared library.
Original failing sources/diagnostics and reduction attempts remain under
`build/no-std-differential-first`, `build/no-std-combinations-first`,
`build/no-std-combinations-second` and `build/no-std-aligned-mix-bug`.

## core/alloc inventory and remaining gaps

`tools/core_alloc_inventory.py` reuses the existing rustc metadata driver; it
uses the pinned Rust frontend, not a source parser implemented for this port.
It inventories actual visible export paths, associated items and intrinsic
candidates for DECB/OS-9. Selected positive probes must generate object code;
negative probes must produce their documented unsupported diagnostic.

The report distinguishes:

- `DECLARED`: visible through compiler metadata.
- `COMPILED`: a selected probe produced object/IR; linking/execution not implied.
- `BOUNDED_CASES_EXECUTED`: an explicitly mapped API has current, audited runtime
  cases. This does not qualify every input, type or method in its module.
- `NOT_QUALIFIED`: no such execution mapping; does not imply unsupported.
- `UNSUPPORTED`: a selected compiler probe is rejected with the checked diagnostic.

Native `core::sync::atomic::AtomicU8/U16` is enabled for DECB only and has a
bounded execution case. The OS-9 compile probe confirms that native
`AtomicU16` remains unavailable there. The original Rust `asm!` qualification
covered operand-free templates and generic `reg` operands for `i8`/`i16`.
The subsequent [expanded register/clobber contract](inline-assembly.md) has its
own validation gate; it does not change the inventory counts in this report.
Optional portable-atomic/Arc has its own qualified provider. Intrinsics without
mapped execution, unlisted repr(Rust) niches/layouts, packed/aligned aggregate
ABIs, variadics and SIMD need further qualification. Export-path counts are not
API completeness or correctness percentages: reexports create aliases, and
implicit trait implementations, primitive inherent methods and macro expansions
are not completely enumerated. The inventory is not an exhaustive upstream diff.

For a standalone declaration/codegen inventory without execution claims:

```sh
python3 tools/core_alloc_inventory.py --output build/core-alloc-inventory
```

The consolidated gate adds `--evidence` pointing to its freshly audited records.
Its generated report is `api-inventory/report.md`; per-target `entries.json`
retains the paths still requiring qualification.

The [current verified results and API gap matrix](no-std-results.md) record the
completed campaign, counts and evidence.

## Collection, intrinsic and layout expansion

The [bounded API execution increment](no-std-api-execution.md) adds nine shared cases, typed per-call evidence, exact drop/layout checks, native packed C ABI validation and a deliberate carry-flag corruption test. Run `python3 tools/test_no_std_api.py --output build/no-std-api-check --jobs 4` for this focused gate plus the existing combination cases. The full gate above includes it.

## Allocator failures, differential collections and resources

The [allocator/resource gate](alloc-stress.md) adds real/injected OOM, fragmentation, thousands of reclamation operations, eight collection/closure/drop programs per profile and instruction-observed stack/heap measurements with checked-in ceilings. Run `python3 tools/test_alloc_stress.py --output build/alloc-check --jobs 4`. The full gate also runs these workloads, deliberate OOM corruption and resource ceilings.
