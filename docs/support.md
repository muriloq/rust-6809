# Support and verification

The target order is Disk BASIC, cartridge ROM, then OS-9. Coverage is bounded by
[the actual case sources and input vectors](../tests/cases.json), not by the
presence of a feature name. [Combined-feature coverage](stress-tests.md) lists
all ten stress cases, their vectors, and remaining matrices.

| Capability | Verified coverage or current limit |
| --- | --- |
| Constants, arguments, locals, calls, nested calls | Shared runtime-vector cases |
| Carry/borrow, wrapping, signed/unsigned comparisons, casts | Explicit boundary vectors; broader checked/saturating and signed-division matrices remain to add |
| Branches, long branches, loops, match, short circuit | Both outcomes and zero/one/many iterations; nonlinear two/three-value loop joins |
| References, arrays, slices, struct mutation | Shared memory cases |
| Copy overlap and boundaries | Lengths 0,1,2,3,7,8,15,16,31,32,127,128,129; both directions and identical pointers; every byte checked |
| Actual page crossing | Runtime source address/length checked independently; page-distinguishing fill, every source/destination byte, and canaries |
| ABI pressure and stack | Sixteen live mixed-width values across opaque calls/helpers; large frames, decoded positive/negative addressing boundaries; 1,024–3,071 sequential calls with independent S/U/return checks |
| Aggregate return and function pointers | Existing Rust/C aggregate probes plus initialized static data/interior/function pointers; full aggregate-size/argument matrices remain to add |
| Wider arithmetic | Existing u32/u64 cases and live values across variable u32 multiplication/division/remainder helpers; 128-bit arithmetic remains unsupported |
| Option, Result, generics, traits, drop | Explicit shared Rust-lowering cases; no exhaustive language coverage claim |
| Pointer width and native layout | Separate target-specific expectations; no default host/target struct-layout equivalence assumed |
| Panic | Separate bounds-panic case; Rust handler marker required, plus exit 101 on OS-9 |
| Layout, ABI IR, static endianness, instruction subset | Focused compiler-interface checks and actual generated-code execution |
| CRC-16/CCITT-FALSE | Fourteen correctness vectors, including 123456789 -> 0x29b1; whole-test code sizes reported separately from unmeasured CPU cycles |
| Restricted core | Real core with floating parsing/formatting and 128-bit formatting excluded; unrestricted core is not claimed |
| Unsupported scope | Allocation, formatting, floating point, unwinding, interrupts, threads, std, 128-bit arithmetic, Rust inline assembly |
| OS-9 scope | Startup, binary file I/O, fork/wait/signal, process storage/MMU preservation, and relocation probes; broad OS API compatibility is not claimed |
| True NitrOS-9 Level III | UNSUPPORTED: the archived upgrade kit requires a compatible bootable base; the Tandy windowing archive's Level 3 label does not establish Level III kernel support |

## Verified results, 2026-12-12

The available suite has **57 ordinary cases and one separate panic case** at
O0/O2, with `-C overflow-checks=on` explicitly set at both levels. Every target
has 116 case/configuration checks and 706 base vectors. Each OS-9 profile adds
26 executions of unchanged child modules and vectors under relocated code/data
layouts. Level I compares virtual locations; Level II compares physical MMU
mappings while preserving its private 16-bit pointer model.

All 26 pipeline unit tests and focused compiler checks pass. The complete target
runs, followed by the strengthened page-pattern rerun where the earlier source
was stale, verified:

| Target/profile | Passed configurations | Verified target vectors |
| --- | ---: | ---: |
| Disk BASIC, CoCo 1/2 `.dsk` | 116 / 116 | 706 / 706 |
| Cartridge, CoCo 1/2 `.rom` | 116 / 116 | 706 / 706 |
| NitrOS-9 Level I, CoCo 1/2 | 116 / 116 | 732 / 732 |
| NitrOS-9 Level II, CoCo 3 | 116 / 116 | 732 / 732 |
| Tandy OS-9 Level II 02.00.01, CoCo 3 | 116 / 116 | 732 / 732 |
| Tandy OS-9 03.00.02 beta, CoCo 3 (DMK) | 116 / 116 | 732 / 732 |
| Tandy windowing distribution, CoCo 3 (Level II ABI) | 116 / 116 | 732 / 732 |
| Total | 812 / 812 | 5,072 / 5,072 |

These totals include 14 expected Rust panics and 130 additional relocation
executions. A generic CPU trap, native abort, nonzero child exit, absent output,
or emulator termination cannot satisfy an expected Rust panic or normal result.
Host execution is additional evidence, not the sole oracle.

The full suite command is:

```sh
python3 tools/smoke.py
```

The final local evidence is under `build/stress-final`, with the targeted
page-pattern reruns under `build/page-pattern-fix`. The audit only replaces stale
source evidence with an explicitly supplied current-source rerun, lists every
replacement, and rechecks its source hash, vectors, compiler library, flags,
completion/results, and retained-operation coverage. It does not replace a
failure of the same current source with a passing overlay.

```sh
python3 tools/report_results.py --results-dir build/stress-final --overlay build/page-pattern-fix
```

`build/stress-final/verified-summary.json` contains the audited totals and CRC
footprints. Target logs are `build/stress-final-decb-reserved.log`,
`build/stress-final-rom-all.log`, and `build/stress-final-os9.log`. Earlier failed
attempts and artifacts remain under `build/failures`; superseded in-progress
runs are explicitly recorded in `build/superseded-runs.json` and are excluded
from these claims.

The isolated carry mutation in `build/mutation-final` produced WRONG_RESULT for
11/32 pressure vectors at O0 and 13/32 at O2, with normal target completion and
passing host checks. The script then reran the unchanged production compiler:
32/32 vectors pass at each level. Loader resolution and library hashes establish
that the working compiler library was never replaced.

Four deterministic generated programs also pass host O0/O2 and 6809 O0/O2:
48 host and 48 cartridge vector executions in `build/differential-final`.
The bounded reducer preserves the optimization level, input vector, and host/
target discrepancy class. Its reduction logic is unit-tested; no real generated
value discrepancy has yet required reduction.

No CMOC comparison, CPU-cycle benchmark, measured peak-stack result, or true
NitrOS-9 Level III runtime success is claimed. The precise stress limits,
stack-frame sizes, CRC footprint, and next coverage gaps are documented in
[stress-tests.md](stress-tests.md).
