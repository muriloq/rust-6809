# Combined-feature regression coverage

The original ten-case `stress` group has **229 committed input vectors per optimization
level**. [The manifest](../tests/cases.json) contains the actual inputs and
expected output literals. [Independent Python integer oracles](../tests/oracles/stress.py)
audit those literals without rewriting them. A case name alone is not a coverage
claim; per-run sources, vectors, compiler commands, assembly, and execution
records are retained.

```sh
python3 tools/smoke.py --group stress
python3 tools/smoke.py --target rom --group stress
python3 tools/smoke.py --target os9 --os9-profile nitros9-l2 --group stress --jobs 16
python3 tests/oracles/stress.py
```

The complete smoke suite, including earlier cases and intentional panics, is:

```sh
python3 tools/smoke.py
```

Both O0 and O2 explicitly use `-C overflow-checks=on`. `--overflow-checks off`
is a separately recorded configuration; optimization level does not choose
these semantics. Defined-result arithmetic uses wrapping operations where
needed. Intentional bounds, division-by-zero, and signed MIN/-1 panic cases remain separate.

| ID and shared source | Vectors | What the vectors actually check |
| --- | ---: | --- |
| [abi_register_pressure](../tests/cases/abi_register_pressure.rs) | 32 | Sixteen volatile source loads, narrowed to six u8, five u16, five u32 values. An opaque native call destroys the original 64-byte seed array. Each saved value is returned under a runtime selector, for two boundary seed pairs. |
| [abi_helper_clobber](../tests/cases/abi_helper_clobber.rs) | 32 | The same live values cross variable u32 multiply/divide/remainder helpers. A native identity call orders the helper operand after destruction of the seed array; the helper result determines which saved value is used. Selectors cover every saved value for both seeds. |
| [abi_large_frame](../tests/cases/abi_large_frame.rs) | 24 | A guarded 208-byte address-taken object, opaque C bridge, and separate Rust reader. Two byte patterns exercise twelve positive/negative accesses. Object postbytes must encode 15/-16 in five bits, 16/127/-17/-128 in eight bits, and 128/-129 in sixteen bits. |
| [abi_stack_balance](../tests/cases/abi_stack_balance.rs) | 3 | 1,024, 3,071, and 2,024 sequential Rust calls. Independent assembly computes every expected return, checks S and U after every call, and restores its own caller frame. |
| [flow_phi_swap](../tests/cases/flow_phi_swap.rs) | 24 | Two loop-carried values swap, then undergo wrapping and rotation updates. Four operand pairs; zero, one, two, three, fifteen, and thirty-one iterations. Both final words are reported. |
| [flow_phi_rotate](../tests/cases/flow_phi_rotate.rs) | 45 | Three values rotate through a loop join and undergo distinct updates. Three operand pairs, five loop counts, and three output-pair selectors verify every final value. |
| [memory_overlap](../tests/cases/memory_overlap.rs) | 39 | `ptr::copy` with lengths 0,1,2,3,7,8,15,16,31,32,127,128,129 in both overlap directions and with identical pointers. Checks all 260 bytes and both guards after an opaque call. |
| [memory_page_crossing](../tests/cases/memory_page_crossing.rs) | 12 | Actual runtime address chooses a valid source span beginning at page offset 240; lengths 17,18,31,32,33,48 cross a 256-byte boundary. The fill pattern distinguishes buffer pages, so losing a pointer carry cannot read an identical preceding page. An independent native check verifies the address/length condition. Checks every source byte, copied/untouched destination byte, and all guards. |
| [memory_static_relocation](../tests/cases/memory_static_relocation.rs) | 4 | Image-initialized mutable-data pointer, interior array pointer, and function pointer. Volatile pointer reads, mutation, indirect callback, and explicit numeric outputs. OS-9 repeats every vector with both code and process data physically relocated. |
| [kernel_crc16](../tests/cases/kernel_crc16.rs) | 14 | Independently implemented CRC-16/CCITT-FALSE, polynomial 0x1021, initial 0xffff XOR runtime seed, no reflection. `123456789` gives 0x29b1; runtime length includes empty/prefix cases, and generated-byte streams extend through 256 bytes. |

The native barriers and probes are in [stress.c](../tests/adapters/stress.c)
and [stress.S](../tests/adapters/stress.S), separately compiled without LTO.
The host uses the same Rust bodies and native barriers; its stack adapter
validates repeated computed returns. The 6809 assembly additionally validates
the physical S and U registers. Correctness does not depend solely on a Rust
caller and callee agreeing on the same ABI bug.

[Coverage checks](../tools/stress_checks.py) inspect optimized IR for sixteen
pre-call volatile loads and retained runtime selection, arithmetic helper calls,
and multiple word PHIs. The large-frame check decodes actual object bytes,
independent of assembly whitespace and register choice. A separate host property regression requires each page-pattern byte to differ from its counterpart 256 bytes later; the previous periodic pattern was deliberately restored in an isolated copy and failed that regression. These focused checks
supplement execution rather than replacing it.

The cartridge stack reserve is $3510..$3D00 (2,032 bytes), with a separate
16-byte guard below it. The largest Rust frame allocation currently emitted by
these cases is the page-crossing case at O0: 1,369 bytes for cartridge and
1,372 for OS-9. Native adapters and helper frames also consume stack; these
original cases have no recursion, and the remaining call chains fit the configured
reserve. The new bounded recursion case is described below. These numbers describe static frame allocations, not measured peak
stack use. The cartridge runner checks the stack guard and restored S/DP.
Disk/ROM result transport also checks guard bytes immediately before and after
the result block. OS-9 requires an exact-length result file, supervisor exit
packet, completion file, and unchanged process/stack/MMU snapshots.

## Deliberate backend fault

```sh
python3 tools/mutation_test.py
```

This builds a separate LLVM shared library whose byte add-with-carry maps use
plain adds. It does not modify the working backend, libraries, or core sysroot.
A private rustc wrapper loads that library; loader resolution, the source diff,
commands, library hashes, generated assembly, and all output packets are saved
under `build/mutation-carry`.

Acceptance requires **WRONG_RESULT at both O0/O2**, with host results passing,
normal target completion, and no trap/runner failure substituted for a value
mismatch. The unchanged working compiler then reruns all pressure vectors.
The observed experiment caught 11/32 wrong vectors at O0 and 13/32 at O2;
the working compiler passes 32/32 at each level. Original LLVM SHA-256 remains
`59333cd414f5c0d6e80a66be109a2bbc3e573f3b63175e6da23f35a5414011c6`.

## Bounded differential generation

```sh
python3 tools/differential.py --seed-count 2048 --jobs 8 --reuse-rom --minimize-on-failure --output build/differential-2048
python3 tools/report_differential.py build/differential-2048
python3 tools/differential.py --seed 0x6809 --output build/another-run --target os9 --os9-profile nitros9-l2
python3 tools/differential.py --minimize build/failed-run/seed-00006809 --budget 24
```

The default seeds are 1, 0x6809, 0x12345678, and 0xffffffff. Each produces twelve
structured operations, at most seven loop iterations, an eight-element array,
branches, calls, mutable locals, and six explicit runtime input vectors. Integer
arithmetic is fixed-width and wrapping, shift counts are 1..15, and every array
index is masked to 0..7. There are no pointers, allocation, native-layout
assumptions, or intentionally undefined operations.

The verified campaign covers seeds 0 through 2047: **2,048 distinct source bodies**,
24,576 host and 24,576 cartridge vector executions at O0/O2. An audit of all
2,048 optimized IR files confirms retained calls, indexed memory, and 8–18
word PHIs. This is bounded coverage of one generator grammar, not arbitrary Rust.

`--jobs` bounds concurrent seeds. `--reuse-rom` restarts the real cartridge CRT
for every vector, resetting stack, DP, BSS, initialized data, scratch, and guards;
no code is injected. Normal smoke runs still use fresh emulators for every
vector. BSS, static pointers, and recursion were checked separately with reuse.

A small integer interpreter produces explicit expected literals. Each generated
Rust source then goes through host O0, host O2, 6809 O0, and 6809 O2, with the
normal result checks. Seeds, structured programs, source, literals, actual
outputs, compiler revisions/hashes/commands, and assembly remain in the run
folder. Existing evidence is never overwritten.

The reducer first reproduces an observed value discrepancy, then greedily
removes structured operations within its attempt budget. It preserves the
optimization level, the same runtime input vector, and whether the discrepancy was in the host or target path. `--rustc` and `--llvm-library` select and record an alternate target compiler for reproduction.
Compile failures, traps, and runner errors are retained but cannot satisfy its
value-discrepancy predicate. Every attempt is kept. The reducer has focused unit
tests. Its automatic failure path was also exercised against an isolated LLVM
encoder mutant that emits OR for EOR. Seed 0x6809 produced WRONG_RESULT at
both levels and reduced from twelve operations to zero, retaining a failing
base expression. That minimized source passes O0/O2 with the unchanged working
backend. All mutation, reduction attempts, and controls remain in
`build/reducer-proof`. The passing production campaign required no reduction.

```sh
python3 tools/mutation_test.py --kind xor-encoding --check-reducer --output build/reducer-proof
``` A discrepancy alone does not identify which compiler or oracle is
wrong. This is a small in-repository generator, not Rustlantis or RustSmith.

## Additional combinations and arithmetic matrices

The `combinations` group adds eleven cases; the `kernels` group contains CRC
and four new integrated workloads. Sources and all explicit input/expected
literals are committed. [Independent oracles](../tests/oracles/combinations.py)
audit 659 added literals without changing them.

```sh
python3 tools/smoke.py --group combinations
python3 tools/smoke.py --group kernels
python3 tests/oracles/combinations.py
```

| ID and source | Vectors per level | Coverage |
| --- | ---: | --- |
| [abi_many_arguments](../tests/cases/abi_many_arguments.rs) | 12 | Ten mixed byte/word/dword/pointer/3-byte-aggregate arguments. Separate assembly receives eight words plus a witness pointer, checks derived argument relationships individually, and reports placement failures independently of the folded return. |
| [abi_aggregate_matrix](../tests/cases/abi_aggregate_matrix.rs) | 16 | C calls Rust with aggregates of 1,2,3,4,5,7,8,9 bytes, including nested 4+5 fields. Every returned byte is checked for two runtime seeds. |
| [abi_recursion](../tests/cases/abi_recursion.rs) | 16 | Depths 0..7, 17-byte address-taken local array checked across recursion using opaque native barriers; non-tail result and two seed pairs. |
| [abi_indirect_nested](../tests/cases/abi_indirect_nested.rs) | 16 | Volatile function-pointer selection in loops; nested indirect calls and unrelated live values; zero/one/many iterations. |
| [flow_multi_join](../tests/cases/flow_multi_join.rs) | 24 | Four evolving words through four branch arms, rotations/swaps and common loop joins. |
| [flow_nested_break_continue](../tests/cases/flow_nested_break_continue.rs) | 24 | Nested bounded loops, both continue levels, break, and data-dependent early return. |
| [flow_call_between_compare_use](../tests/cases/flow_call_between_compare_use.rs) | 11 | Six signed/unsigned/equality flags captured through volatile memory, opaque clobber call, then packed into observed output. |
| [memory_unaligned](../tests/cases/memory_unaligned.rs) | 6 | Explicit unaligned u16/u32 reads/writes at odd offsets, all buffer bytes and guards checked; no misaligned references manufactured. Target integer alignment is one byte; host runs also exercise stricter native alignment. |
| [arith_checked_matrix](../tests/cases/arith_checked_matrix.rs) | 144 | Twelve boundary operand pairs × twelve selectors: unsigned overflowing value+flag, checked and saturating add/sub/mul, signed saturating add/sub/mul. |
| [arith_signed_division](../tests/cases/arith_signed_division.rs) | 12 | Both quotient and remainder, all sign combinations and nonzero remainders. Defined guards for zero and MIN/-1 are separate from intentional panic tests. |
| [arith_wide_matrix](../tests/cases/arith_wide_matrix.rs) | 130 | u32 wrapping add/sub/mul, unsigned/signed shifts at 0,1,7,8,15,16,31, and division/remainder with nonzero divisor. |
| [kernel_insertion_sort](../tests/cases/kernel_insertion_sort.rs) | 128 | Up to sixteen words; random, sorted, reverse and duplicate modes; empty/one/full lengths; selectors report every element, including untouched sentinels. |
| [kernel_sieve](../tests/cases/kernel_sieve.rs) | 12 | Exclusive limit 32..256; count and sum of primes. Below 256: 54 primes, sum 6081, independently checked by trial division. |
| [kernel_fixed_point](../tests/cases/kernel_fixed_point.rs) | 72 | Sixteen positions and signed Q8.8 velocities, 0..7 updates, dt 0..31; i32 multiplication/division toward zero, wrapping final u16 positions; selectors inspect all positions. |
| [kernel_bytecode](../tests/cases/kernel_bytecode.rs) | 36 | Five instructions, bounded 0..63 dispatches, three mutable word registers, data-dependent branch/IP, explicit output. |

Native sources are [combinations.c](../tests/adapters/combinations.c) and
[combinations.S](../tests/adapters/combinations.S). These are compiled separately
without LTO. The two `combinations_runtime` cases declare
`native_codegen: patched-llvm`: Clang emits IR and the same local patched LLVM
backend used by rustc compiles it, retaining both IR and assembly. The bundled
Clang's embedded backend miscompiled a live by-value struct pointer in the mixed
argument callee. The original failure is retained; the corrected path passes
without changing inputs or expected values. This is a regression for native
probe integration as well as Rust argument lowering.

Separate [division-by-zero](../tests/panic/panic_div_zero.rs) and
[signed MIN/-1](../tests/panic/panic_div_overflow.rs) cases each have one normal
and one expected-panic vector, at both optimization levels. A native trap does
not count as a Rust panic.

## Performance and remaining limits

[Calibrated benchmark results and reproduction](benchmarks.md) compare the five
kernels with independently written LLVM C and CMOC versions on the same 6809.
They include linked helper footprints, static RAM and trace-measured peak stack.
No third-party benchmark source was copied; these are independent workloads,
not official scores for an external benchmark suite. There is no Z80 comparison.

This remains a bounded suite. Further work includes broader aggregate layouts,
more generator grammars and seeds, combined long-branch matrices, and workloads
using a larger subset of core. Allocation, std, floating point and unwinding
remain outside the supported scope. Emulator verification is not physical CoCo
hardware verification.
