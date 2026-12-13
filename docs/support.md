# Support and verification

The target order is Disk BASIC, cartridge ROM, then OS-9. Coverage is bounded by
[actual case sources and input vectors](../tests/cases.json), not by a feature
name. [Stress and combination coverage](stress-tests.md) documents the vectors,
independent native probes and known limits. This is a working **restricted
no_std Rust toolchain**, not a complete Rust platform or a std implementation.

| Capability | Verified coverage or current limit |
| --- | --- |
| Constants, arguments, locals, calls, nested calls | Shared runtime-vector cases, bounded recursion and nested function-pointer calls |
| Carry/borrow, wrapping, signed/unsigned comparisons, casts | Explicit boundaries; overflowing value+flag, checked and saturating u16 add/sub/mul; signed saturating add/sub/mul; signed quotient/remainder sign matrix |
| Branches, long branches, loops, match, short circuit | Both outcomes, zero/one/many iterations, nonlinear swaps/rotations, four-word joins, nested break/continue/early return, comparisons held across a clobber call |
| References, arrays, slices, struct mutation | Shared memory cases; explicit unaligned u16/u32 operations and byte/guard checks |
| Copy overlap and boundaries | Lengths 0,1,2,3,7,8,15,16,31,32,127,128,129; both directions and identical pointers; every byte checked |
| Actual page crossing | Runtime address/length checked independently; page-distinguishing fill, all copied/untouched bytes and guards |
| ABI pressure and stack | Sixteen live mixed-width values across calls/helpers; decoded positive/negative frame addressing boundaries; 1,024–3,071 calls with independent S/U/return checks; bounded recursive local-array preservation |
| Mixed arguments and aggregate ABI | Ten mixed arguments; independent eight-word-plus-witness assembly probe; byte aggregates 1,2,3,4,5,7,8,9 including nested 4+5, C caller checks every returned byte; arbitrary layouts/variadics are not claimed |
| Wider arithmetic | u32 boundary/shift/division matrices plus existing u64/helper cases; 128-bit arithmetic unsupported |
| Option, Result, generics, traits, drop | Explicit shared lowering cases; no exhaustive Rust language coverage claim |
| Pointer width, native layout, endianness | Separate target expectations; no assumed host/target default struct equivalence |
| Panic | Separate bounds, division-by-zero and signed MIN/-1 cases; Rust handler marker required, plus exit 101 on OS-9 |
| Layout, ABI IR, instruction subset | Compiler-interface checks, retained-operation checks, and actual generated-code execution |
| Integrated kernels | CRC-16, insertion sort, sieve, fixed-point update and bounded bytecode interpreter; all have literal expected vectors |
| Differential generation | 2,048 distinct bounded programs through host O0/O2 and cartridge O0/O2; independent integer oracle; real mutant discrepancy automatically reduced and replayed with the working backend |
| Restricted core | Real core with floating parsing/formatting and 128-bit formatting excluded; unrestricted core is not claimed |
| Unsupported scope | Allocation, formatting, floating point, unwinding, interrupts, threads, std, 128-bit arithmetic, Rust inline assembly |
| OS-9 scope | Startup, binary file I/O, fork/wait/signal, process storage/MMU preservation and relocation probes; broad OS API compatibility is not claimed |
| True NitrOS-9 Level III | UNSUPPORTED: archived upgrade kit needs a compatible bootable base; the Tandy windowing archive's Level 3 label is not Level III kernel support |

## Verification, 2026-12-12

The suite has **72 ordinary cases and three separate panic cases** at O0/O2,
with overflow checks explicitly enabled at both levels. Each target has 150
configurations and 2,032 base vector executions. Each OS-9 profile adds 26
unchanged-module relocation replays, for 2,058 executions. Level I compares
virtual locations; Level II compares physical MMU mappings while retaining
16-bit process pointers. All **36 pipeline unit tests** and focused compiler
checks pass.

The complete available suite passes the current-source audit.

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
The audit only replaces stale source or case configuration with an explicitly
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
The production LLVM library remains unchanged:
`59333cd414f5c0d6e80a66be109a2bbc3e573f3b63175e6da23f35a5414011c6`.

These are bounded tests, not a proof that every supported Rust program is
correct. Broader layouts, additional generator grammars/seeds, combined long
branches and a larger core subset remain useful next work.

## Benchmarks and limits

[The benchmark report](benchmarks.md) compares the five kernels with independent
LLVM C and CMOC 0.1.102 implementations on the same emulated 6809. It documents
calibration, actual operands/results, O0/O2, code/helpers/static RAM and traced
peak stack during kernel execution. There is **no Z80 benchmark**, physical CoCo
hardware validation or true NitrOS-9 Level III runtime success claim.
