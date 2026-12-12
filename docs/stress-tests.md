# Combined-feature regression coverage

The ten-case `stress` group has **229 committed input vectors per optimization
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
needed. The existing intentional bounds-panic case remains separate.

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
cases have no recursion, and the remaining call chains fit the configured
reserve. These numbers describe static frame allocations, not measured peak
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
python3 tools/differential.py
python3 tools/differential.py --seed 0x6809 --output build/another-run --target os9 --os9-profile nitros9-l2
python3 tools/differential.py --minimize build/failed-run/seed-00006809 --budget 24
```

The default seeds are 1, 0x6809, 0x12345678, and 0xffffffff. Each produces twelve
structured operations, at most seven loop iterations, an eight-element array,
branches, calls, mutable locals, and six explicit runtime input vectors. Integer
arithmetic is fixed-width and wrapping, shift counts are 1..15, and every array
index is masked to 0..7. There are no pointers, allocation, native-layout
assumptions, or intentionally undefined operations.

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
tests; the passing generated programs have provided no real discrepancy to
minimize. A discrepancy alone does not identify which compiler or oracle is
wrong. This is a small in-repository generator, not Rustlantis or RustSmith.

## Remaining coverage and performance work

The ten tests are an initial combination-stress increment. They do not claim
coverage of every aggregate size, mixed argument matrix, recursion, unaligned
access, long-branch combination, or arithmetic boundary listed in the broader
stress proposal. Further independent kernels, signed exceptional-division
panics, and checked/saturating arithmetic matrices remain to add.

CRC is currently a correctness workload. No CMOC performance comparison,
CPU-cycle measurement, or measured peak-stack claim is made. XRoar's GDB
`monitor cycles` reports master event ticks, so that value cannot be presented
as 6809 instruction cycles without additional accounting. The CRC algorithm
was written independently; no unlicensed C benchmark implementation was copied.

Cartridge CRC footprint from the verified link maps (compiler/settings above):

| Configuration | Linked code + read-only data, including helpers/startup/adapter | Initialized + zeroed data | Direct-page reserve | Padded ROM |
| --- | ---: | ---: | ---: | ---: |
| O0, overflow checks on | 5,560 bytes | 0 bytes | 256 bytes | 16,384 bytes |
| O2, overflow checks on | 1,210 bytes | 0 bytes | 256 bytes | 16,384 bytes |

The linked-section RAM figures exclude the separately reserved stack, result
block, and guards. These are whole-test footprints, not isolated CRC function
sizes. `tools/report_results.py` exports them with unmeasured cycle/peak-stack
fields left null.
