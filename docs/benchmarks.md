# Calibrated 6809 kernel comparisons

These are correctness workloads with independent Rust and C implementations,
not scores for an official external benchmark suite. All three compilers target
the **original 6809 on the same emulated CoCo 1/2**, with SAM fixed to slow mode.
A separate [Z80 comparison](z80-benchmarks.md) uses the same C kernels; physical-hardware timing remains unverified.
The [DrPitre kr16 Rust port](kr16-rust.md) runs all 12 external workloads on the suite's USIM harness.
The [Rust NitrOS-9 applications](os9-rust-apps.md) run the seven programs from DrPitre’s application suite.

[Chart gallery](../benchmarks/charts/README.md) ·
[Five-page PDF](../benchmarks/charts/2026-12-14/benchmarks.pdf) ·
[O2 execution cycles](../benchmarks/charts/2026-12-14/cycles-o2.svg) ·
[Optimization gains](../benchmarks/charts/2026-12-14/optimization-gains.svg) ·
[ROM size](../benchmarks/charts/2026-12-14/rom-size.svg) ·
[RAM and stack](../benchmarks/charts/2026-12-14/memory-o2.svg)

## Reproduce

Complete the normal toolchain/core setup in the README first. CMOC is optional
for compiling Rust; it is required only for the independent comparison.

```sh
python3 tools/setup_cmoc.py --local-parser-tools --jobs 4
python3 tools/benchmark_host.py --output build/benchmark-host
python3 tools/benchmark.py --repeat 3 --jobs 4 --output build/benchmarks
python3 tools/report_benchmarks.py build/benchmarks
```

The optional parser-tool option extracts pinned Ubuntu x86-64 Flex/Bison packages
locally. With working system Flex/Bison, omit it. LWTOOLS comes from the existing
OS-9 setup. Compiler sources/binaries, firmware and generated ROMs stay in ignored
local directories; the source/archive pins are in `toolchain.lock.json`.
The benchmark and host checker refuse to overwrite evidence. Choose a new
output directory for another run.

Rust, LLVM C, and CMOC each compile five kernels at O0/O2 without LTO: **30
configurations**. All **262 shared literal input vectors** run for every compiler
and optimization before accepting any timings: **1,572 target executions**.
The independent C implementations additionally pass all **524 host executions**
under UBSan. Their sources are in `benchmarks/cases/`; Rust bodies and literals
are in `tests/cases/` and `tests/cases.json`. The host Rust path checks the same
literals at both levels in the normal smoke suite.

Eleven representative runtime workloads per compiler/optimization are timed
three times each: **198 measured executions**. All repetitions must agree on
cycles and peak stack. Completion, vector ID, exact expected output, guards,
S/DP restoration, SAM configuration and every mapped ROM byte are checked.
Each timed vector starts a fresh emulator; untimed correctness vectors execute
the real cartridge CRT again between inputs.

## What is measured

The interval is **function entry through return**. It includes the callee's
prologue/epilogue, branches, memory operations and arithmetic helpers, while
excluding caller argument setup, the call instruction and result transport.
The Rust shared kernel itself exports `kernel_run`; there is no extra Rust
wrapper in the measured interval. Input operands arrive through the existing
mailbox after compilation. There is no LTO across the transport/kernel boundary.

XRoar's `monitor cycles` is a 32-bit master-event counter, not a 6809 CPU counter.
At SAM R=0, each CPU cycle advances it by 16 ticks. The counter wraps modulo
2^32. Mandatory calibration observes **7**, **25**, and **77** CPU cycles for
independent NOP/RTS and counted-loop assembly controls. The clock must remain
unchanged while the debugger is stopped. IRQ and FIRQ remain masked throughout
the traced interval; SAM slow mode is checked before and after it. The emulated
clock is 14,318,180 / 16 = **894,886.25 Hz**. Calibration failure aborts the run.
This is an emulator-derived cycle count, not wall-clock throughput.

Instruction/register traces give the minimum S inside each measured call. A
known assembly control must measure **135 bytes** (return address, saved Y/U and
129-byte local allocation). Kernel stack includes its return address and all
nested calls/helpers. Total stack adds its live caller frames below initial
S=$3D00; it is the peak **during the measured kernel**, not a whole-program
startup peak. The stack reserve ends at $3510 and its guard is checked. Missing
trace data or an exceeded reserve is a failure.

Linked ROM size includes startup, transport, read-only constants and all linked
helpers; 16 KiB cartridge padding is reported separately. The incremental size
subtracts an empty-kernel build with the same compiler/options, so it includes
new helper dependencies and link-layout effects. It is not an isolated function
size. Static RAM excludes the separately reserved stack/mailbox/guards. Rust
and LLVM C reserve 256 bytes of direct-page scratch; CMOC uses its own runtime
storage. Each compiler's normal runtime is part of its footprint.

Rust explicitly enables overflow checks at O0/O2. Shared algorithms use wrapping
arithmetic or bounded signed intermediates as appropriate. C kernels use fixed
widths, explicit wrapping casts and valid array indices, and receive host UBSan
checks. Rust retains bounds/panic support where the optimizer cannot prove an
index safe; C has no corresponding automatic checks. These are equivalent
logical workloads with different language/runtime costs, not identical IR.
The shared Rust CRC also retains its regression's `inline(never)` update helper;
the C helper may inline at O2. These figures compare the published source
implementations, including those choices; they do not isolate backend quality
under an identical inlining policy.
Rust panic locations also retain build paths, so changing the checkout/output
directory can change cold-data size. The reported footprints are the actual
linked images for the recorded paths, not path-normalized estimates.

## Recorded results

The committed CSV lists every workload at O0/O2, its exact runtime operands and
expected value, cycle count, linked/helper footprint, static RAM and measured
kernel/total stack. JSON, compiler commands/diagnostics, IR, assembly, link maps,
ROMs, calibration, traces and raw result memory remain in the local evidence
folder. Provenance records compiler versions and hashes, the LLVM library hash,
toolchain pins, emulator/firmware hashes and pre-build source snapshots.

Rust revision: `8f1368f4836a330b160b483dbf2ee8dcc82e7786`.
LLVM-MC6809 revision: `ed76bb5197afa4eb5a3a2c0a6693f83cdb2900d1`.
Both Rust and LLVM C use the local patched LLVM backend, library SHA-256
`ee50a245c666df5d1f3694ceeef1c538eb41a47ba37f6d59637dbe15f6430204`.
The locally built Clang includes the same backend patches and now emits target objects directly. IR and assembly remain available for inspection. The earlier release-Clang/backend failures are retained in historical evidence.
CMOC is **0.1.102**, source archive SHA-256
`557ad7eb467110969f6de1c2b609271f9f9be133eac1d5f20229a920919630a9`.
XRoar is **1.13.1**. Exact commands and binary hashes are retained per run.

<!-- RESULTS -->

[All measured inputs, expected outputs and O0/O2 metrics](../benchmarks/results/2026-12-14.csv),
[fingerprints and calibration](../benchmarks/results/2026-12-14.json).

Full evidence: `build/bench-final-2026-12-14`; host C: `build/std-release-2026-12-14/benchmark-host`.
The final benchmark audit verifies 30/30 configurations, 1,572 correctness
executions and 198 timed executions (66 workload/configuration rows × 3).

CPU cycles for representative workloads (lower is faster):

| Workload | Rust O0 | Rust O2 | LLVM C O0 | LLVM C O2 | CMOC O0 | CMOC O2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CRC, 256 generated bytes | 2,003,264 | 120,624 | 314,850 | 167,468 | 255,329 | 223,336 |
| Sort, 16 reverse words | 112,361 | 19,176 | 92,518 | 15,263 | 29,941 | 25,480 |
| Sieve, limit 256 | 157,214 | 52,384 | 57,964 | 49,262 | 68,014 | 56,020 |
| Fixed point, dataset A | 1,273,888 | 191,267 | 583,171 | 190,721 | 1,354,750 | 1,352,836 |
| Bytecode, dataset A | 244,154 | 45,706 | 113,073 | 44,268 | 124,429 | 119,235 |

O2 linked ROM: whole / incremental including helper dependencies, bytes.

| Kernel | Rust | LLVM C | CMOC |
| --- | ---: | ---: | ---: |
| crc16 | 1,031 / 634 | 1,365 / 968 | 910 / 247 |
| insertion_sort | 1,016 / 619 | 999 / 602 | 1,223 / 560 |
| sieve | 3,839 / 3,442 | 969 / 572 | 994 / 331 |
| fixed_point | 906 / 509 | 841 / 444 | 1,701 / 1,038 |
| bytecode | 3,700 / 3,303 | 998 / 601 | 1,180 / 517 |

O2 maximum observed stack across the measured inputs: kernel / total during kernel, bytes including return addresses.

| Kernel | Rust | LLVM C | CMOC |
| --- | ---: | ---: | ---: |
| crc16 | 20 / 40 | 18 / 38 | 22 / 56 |
| insertion_sort | 58 / 78 | 58 / 78 | 69 / 103 |
| sieve | 280 / 300 | 272 / 292 | 294 / 328 |
| fixed_point | 104 / 124 | 100 / 120 | 167 / 201 |
| bytecode | 26 / 46 | 23 / 43 | 41 / 75 |

These observations apply to the recorded sources and operands. The CSV includes every measured input and static RAM figure; no universal compiler ranking or formal correctness proof follows from them. The previous [2026-12-12 measurements](../benchmarks/results/2026-12-12.json) remain available as historical evidence.

The [2026-12-14 parser profile](std-qualification-2026-12-14.md#performance)
is separate: OS-9 guest-clock seconds, not the calibrated CPU cycles above.
The [2026-12-13 measurements](../benchmarks/results/2026-12-13.json) remain
available as historical evidence.
