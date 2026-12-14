# Combined std stress, native division and memory observation

The backend remains the pinned Rust frontend plus Mark Murray's LLVM-MC6809.
This increment extends the selected CoCo std platform; it does not make arbitrary
Rust crates fit a CoCo or provide upstream std services excluded by the platform.

## Native unsigned division by ten

`runtime/udivdi10.S` dispatches `__udivdi3` to a radix-256 divisor-ten path.
Other divisors use the unchanged pinned SDK implementation under a renamed
symbol. Signed division and remainder retain their original implementations.
The fast path executes three original 6809 `MUL` instructions per input byte.
It uses no 6309 instructions, global scratch, tables or floating-point hardware.

For each byte, `n = 256*r + byte`, where `0 <= r < 10`. The estimate
`min(255, floor(n*205/2048))` is exact or one too large: its excess over `n/10`
is `n/10240 < 1/4`. One correction produces the quotient digit and remainder.
All 2,560 possible steps are exhaustively checked against Python's integer
`divmod`; 534 full-width vectors cover bit boundaries, deterministic random
values and other divisors. Rust host and CoCo tests compare every quotient bit
with explicit literals. Operands flow from runtime stdin into the test loops.

The helper's ABI is the pinned compiler-rt ABI: X points at eight result bytes;
the big-endian numerator occupies `2..9,S`, denominator `10..17,S` at entry.
The fast helper preserves X/Y/U/DP and restores S. It copies the numerator before
writing results. An independent assembly caller checks saved registers, S, DP
and output canaries. The regression and auditors require the fast helper in the
link map, so a correct result from the old SDK helper cannot qualify the change.

`tools/build_div10.py` derives `libcoco_builtins.a` in the std build directory,
without editing the SDK archive. Its unique library name prevents the Clang
driver's SDK search path from silently selecting the original helper.

```sh
python3 tools/build_std.py --platform decb
python3 tools/build_std.py --platform os9
python3 tools/test_std.py --cases arith_u64_div10 --output build/div10-decb
python3 tools/test_std_os9.py --cases arith_u64_div10 --output build/div10-os9
python3 tools/mutate_div10.py --output build/div10-mutation
```

The last command flips a quotient bit in a **private** helper/archive/sysroot.
It passes only when the unchanged explicit oracle detects the fault after
verified OS-9 completion, with host PASS and target assertion exit 101.

## Combined and differential workloads

Four permanent seeds (1, 6809, 49344 and 65535) combine 16-bit wrapping arithmetic,
rotations, indirect calls and joins with `Rc<RefCell<Vec<_>>>`, `BTreeMap`,
`HashMap`, format/parse, file writes, seeks at 127/128/129, reads and rename.
Each file is 257 bytes. Python defines the expected contents independently;
Rust checks every byte and the runner reopens the disk image to check it again.
The file's first 24 bytes preserve all twelve final u16 values in explicit
little-endian order. No hash iteration order, native layout or pointer width is
part of the oracle. The 512-byte Rust heap remains unchanged.

```sh
# O0/O2, three runtime keys per seed, DECB/HDB-DOS and all four CoCo 3 OS-9 disks.
python3 tools/differential_std.py --output build/std-differential --jobs 4
# A new deterministic seed, with a bounded operation count.
python3 tools/differential_std.py --seed 12345 --steps 48 --output build/std-seed-12345
# Only after a repeatable semantic discrepancy: retain and reduce failing prefixes.
python3 tools/reduce_std_differential.py build/std-differential --output build/std-reduced
```

The generator saves seeds, operations, inputs, explicit expected files, source,
compiler/sysroot fingerprints, assembly, diagnostics and execution artifacts.
The reducer preserves the original evidence and generates fresh Python oracles
for each candidate. It ignores runner errors/timeouts and requires host PASS
plus the original semantic failure class. It makes no global minimality or
automatic fault attribution claim.

O0 uses the existing compact-debug policy: application functions retain
`optnone` and dependencies use Oz. O2 is optimized normally. The new workload
uses a small I/O error message to avoid pulling Debug formatting machinery into
its constrained module; its numerical and byte-for-byte assertions are identical
on host and target.

## Actual S and Rust heap peaks

```sh
python3 tools/setup_stack_profiler.py
python3 tools/profile_std_memory.py --output build/std-memory
python3 tools/report_std_memory.py build/std-memory --output build/std-memory-report.json
```

The isolated `.tools/xroar-stack/bin/xroar` observes S before each instruction;
the normal `~/xroar/bin/xroar` is untouched. The generated patch is retained at
`patches/xroar-stack-profiler.patch`. It changes no guest registers, RAM or cycle
counts. The patch modifies XRoar 1.13.1 (Ciaran Anscomb and contributors),
under GPL-3.0-or-later; its license is retained in
[`licenses/xroar-GPL-3.0.txt`](../licenses/xroar-GPL-3.0.txt).
Controls require independently known instruction times of 7, 25 and
77 cycles and a 135-byte stack frame, including reserved but unwritten bytes.
This avoids treating stack canaries as exact peak measurements.

The interval includes ordinary main's call/return and its native callees;
startup, result collection and the profiling wrapper's own frame are outside it.
OS-9 observations require the process's user MMU task and data-bank identity.
The common kernel page (`$e000..$ffff`), kernel execution and IRQ frames there
are excluded. These are **observed user-main peaks**, not whole-machine stack
requirements. Every measured program must still satisfy its original output,
exit, completion, stack/DP restoration and file oracles.

Heap counters report actual occupied blocks in the Rust global arena: capacity,
live bytes, peak bytes, allocation successes and failures. They include transient
reallocation peaks; counts saturate at usize::MAX. Reset preserves live
allocations. They exclude C/OS allocation and file buffers. Arena access retains
the existing single-threaded/no-allocating-ISR contract.

`resource_witness` keeps four 257-byte arrays live across recursive calls and
checks each byte after returning. It also keeps a 17-byte Vec and a u32 Box live
through an opaque assembly call. The observer must see at least 1,028 bytes of
local arrays and exactly 48 arena bytes, two allocations and zero final live
bytes. Host unit tests additionally cover rounding, failed allocation, reset
with live memory, reclamation and reallocation's transient peak.

## OS-9 coverage and CI

The complete std campaign selects `nitros9-l2`, `tandy-l2`, `tandy-l2-beta` and
`tandy-windowing` on a 512 KiB CoCo 3, always with the original 6809 CPU. Each
program still has a bounded logical address space. Beta media retain their DMK
encoding and windowing uses its own startup file. CoCo 1/2 Level 1 is tested
separately; results must not be inferred from the CoCo 3 campaign. True NitrOS-9
Level 3 remains unsupported without a compatible bootable distribution.

```sh
python3 tools/ci.py quick --output build/ci-quick
python3 tools/ci.py smoke --output build/ci-smoke --jobs 4
python3 tools/ci.py full --output build/ci-full --jobs 4
# Reopen and audit preserved outputs after an auditor-only correction.
python3 tools/ci.py audit --campaign build/ci-full --output build/ci-audit
```

The GitHub workflow runs host checks on pushes and pull requests. Weekly/manual
full execution requires a provisioned Linux runner labelled `rust-6809`, the
protected `coco-regression` environment, the pinned toolchains, XRoar sources
and local licensed boot media/firmware. It never executes fork pull requests on
that runner. Actions use immutable commit pins and read-only repository access.
Uploaded artifacts include sources, assembly, diagnostics and result metadata;
ROM and disk images are excluded. Workflow installation and a successful local
run do not establish that GitHub has executed it or that a runner is registered.

The full replay exposed a host-side transport bottleneck: one `recv(1)` per GDB
wire byte caused heavy GIL contention between concurrent Python workers. The
client now receives chunks and retains partial/coalesced packets. Checksums,
escaping, run-length decoding, startup synchronization and all guest oracles
remain enforced. Fragmentation, coalescing, bad-checksum recovery and mid-packet
disconnect have focused regressions. In an eight-client barrier control, reading
the same 16,128 ROM bytes took about 21.3 seconds per client before buffering and
0.29 seconds afterwards. This improves host test throughput; it is unrelated to
6809 instruction speed or the separately measured parser improvement.

## Verified results, 2026-12-14

The [audited increment report](../tests/results/std-stress-2026-12-14.json)
records 164 Python tests, 16 host runtime tests, 592 host/CoCo std executions
(102 DECB, 106 HDB-DOS, 384 across four CoCo 3 OS-9 profiles), 144 additional
host/CoCo differential executions and 24 audited user-main memory measurements.
The full ROM replay verified 190 O0/O2 configurations and 4,418 vectors. All 30
Rust/LLVM C/CMOC kernel configurations passed 1,572 correctness checks and 198
calibrated timing runs. All 66 distinct kernel cycle counts matched the previous
record; Rust O0 ROM sizes include diagnostic paths and vary with output paths.

| Profile | Optimization | Previous conversion seconds | Native-div10 seconds | Observed ratio |
| --- | --- | ---: | ---: | ---: |
| nitros9-l2 | O0 | 377 | 165 | 2.28x |
| nitros9-l2 | O2 | 376 | 165 | 2.28x |
| tandy-l2 | O0 | 375 | 164 | 2.29x |
| tandy-l2 | O2 | 374 | 164 | 2.28x |

Each total sums the same 21 explicit IEEE conversion vectors; three repetitions
agreed per configuration. These are OS-9 guest-clock seconds with one-second
per-interval resolution, not calibrated CPU cycles or host wall time.

The largest observed user-main stack peak was 2,516 bytes; the largest Rust
arena peak was 304 of its 512 bytes. The file/collection combination used
755–1,547 stack bytes and 288–304 arena bytes, depending on profile/optimization.
See the [complete memory CSV](../tests/results/std-memory-2026-12-14.csv) for
all measurements and the exclusions above. A deliberately corrupted native
quotient caused the expected target assertion while the host still passed.

On CoCo 1/2 Level 1, four small-program configurations passed. Four larger
configurations failed F$Fork with E$MemFul ($cf); these are retained memory
limits, not passing executions. Full std qualification is limited to the four
CoCo 3 profiles. True NitrOS-9 Level 3, physical hardware and remote GitHub
execution remain unverified/unsupported as described above.

The subsequent [compact Level 1 suite](os9-l1-compact-tests.md) now runs reduced
collection/file combinations and all original f64 vectors within 64 KiB.
Its fourteen O0/O2 executions pass; the original large cases above are retained.

The complete local CI campaign and the final artifact audit passed. Earlier
bring-up failures and the superseded slow transport campaign remain in `build/`;
no expected numerical result, file byte or machine memory limit was relaxed.
Updated [benchmark charts](../benchmarks/charts/2026-12-14-stress/cycles-o2.svg)
and [parser chart](../benchmarks/charts/2026-12-14-stress/parser-os9.svg) are
exported separately from the raw retained execution evidence.
