# CoCo std qualification, 2026-12-14

The selected std platform now has complete O0/O2 execution campaigns on Disk
BASIC, HDB-DOS/IDE, NitrOS-9 Level II and Tandy OS-9 Level II. This is the CoCo
platform fork with documented exclusions, not unrestricted upstream std support.
Physical CoCo testing was excluded from this increment and remains `NOT_RUN`.

| Campaign | Cases | Host executions | Verified target executions |
|---|---:|---:|---:|
| Disk BASIC, 64 KiB CoCo 1/2 | 45 | 90 | 90 |
| HDB-DOS/IDE, 64 KiB CoCo 1/2 | 47 | 94 | 94 |
| NitrOS-9 Level II, CoCo 3 | 42 | 84 | 84 |
| Tandy OS-9 Level II, CoCo 3 | 42 | 84 | 84 |
| Total std configurations | | 352 | 352 |

Reports: [Disk BASIC](../tests/results/std-decb-2026-12-14.json),
[HDB-DOS](../tests/results/std-hdbdos-2026-12-14.json),
[OS-9](../tests/results/std-os9-2026-12-14.json).
Every accepted result requires completion, the declared exit status and output.
Expected panic/OOM cases also require their specified diagnostics. File vectors
require the actual bytes; OS-9 additionally checks U/DP/S and CoCo 3 MMU mappings.
All four missing-console-output controls complete normally and are rejected.

The HDB-DOS campaign adds independent logical-volume checks and a deliberate
one-second debugger-attach delay. A private BASIC handshake holds startup until
the debugger is ready; generated Rust code and pristine package disks are not
rewritten by that handshake. The ROM-restoration oracle uses the configured
firmware bytes rather than whichever RAM bank happened to be mapped on attach.

## Fixes and negative controls

The OS-9 implementation includes native files, directories and console paths,
selected upstream collections/core/alloc/std modules, Cargo entry points and
software math. It uses an isolated correction to the pinned data/BSS alignment
script. The LLVM change folds a spilled left pointer comparison with its swapped
predicate; constrained index registers are allocated before the other registers.
Permanent structural and runtime regressions cover these cases.

Tandy's `SS.FD` setter returns success without changing the directory attribute.
The platform uses `SS.Attr` ($1c), including the kernel's root/nonempty/ownership
checks, before deleting an empty directory. `DirectoryNotEmpty` now retains its
Rust error classification. The shared `os9_remove_dir` regression tests empty
removal, refusal to remove a nonempty directory, preservation of its data, and
successful cleanup. The native C bridge also has UBSan tests for failure paths.

An isolated executable deliberately linked back to the old SDK routine is
rejected with a verified Rust panic, while the original source passes with the
correct routine. See the [mutation evidence](../tests/results/std-os9-rmdir-mutation-2026-12-14.json).
No production source or compiler binary is changed by this mutation.

Three slow cases have explicit simulated-time budgets: 1,200 seconds for f64
boundary parsing and 600 seconds for directory/file-operation integration. Other
CoCo 3 cases keep 240 seconds. The independent host watchdog stays at 60 seconds.
The [identical-binary controls](../tests/results/std-os9-execution-budgets-2026-12-14.json)
retain the full disk recipe: the old deadline expires and the declared deadline
passes, with unchanged expected outputs and file bytes.

Earlier failed attempts remain under `build/std-release-2026-12-14` and
`build/std-release-final-2026-12-14/std-os9`. The successful complete OS-9 campaign
is `build/std-os9-final-budget-2026-12-14`. The budget-only rerun keeps exactly the
same compiler/runtime and frozen library bytes. Its publication gate checks that
all sources, inputs and logical expected results are unchanged; it cannot replace
a semantic failure. Disk BASIC and HDB-DOS use the final campaigns below the
`build/std-release-final-2026-12-14` root.

All 148 Python unit tests and the focused backend suite pass. The
[patch reconstruction check](../tests/results/std-backend-patch-2026-12-14.json)
reproduces all ten local LLVM source files from the generator and is idempotent.

## Performance

Five kernels have independent Rust, LLVM C and CMOC implementations. The audited
O0/O2 campaign checks all 1,572 target correctness vectors before accepting 198
timed executions (66 workload/configuration rows, three repetitions). Host C
implementations pass 524 checks under UBSan. Calibrated CPU timing includes the
function prologue/epilogue and helpers; code size includes linked dependencies.
The assembly controls measure 7/25/77 cycles and a 135-byte stack control.

[Kernel measurements](../benchmarks/results/2026-12-14.csv),
[compiler fingerprints and calibration](../benchmarks/results/2026-12-14.json),
[O2 cycle charts](../benchmarks/charts/2026-12-14/cycles-o2.svg),
[RAM/stack charts](../benchmarks/charts/2026-12-14/memory-o2.svg).
See [the benchmark methodology](benchmarks.md) for inlining, overflow checks,
ROM-path effects and other comparison limits. These are emulated CoCo 1/2
measurements, not physical timings or a universal compiler ranking.

The f64 profile instruments a diagnostic copy of the unchanged 21-vector corpus.
All IEEE assertions still execute with runtime-supplied input. Three repetitions
at each optimization/profile produce 12 verified executions and 252 conversion
intervals. Timing uses OS-9's guest clock, with approximately one-second
quantization per interval; it is not calibrated CPU cycles.

| Profile | O0 summed conversion seconds | O2 summed conversion seconds |
|---|---:|---:|
| NitrOS-9 Level II | 377 | 376 |
| Tandy OS-9 Level II | 375 | 374 |

All three repetitions agree at this resolution. Seven extreme-exponent vectors
consume about 97% of the measured time; the largest individual conversion takes
56–57 guest seconds. The 803-character near-one input takes only a few seconds:
input length alone does not explain the expensive normalization cases.

[Parser measurements and raw-evidence fingerprints](../benchmarks/results/parser-os9-2026-12-14.json),
[every vector as CSV](../benchmarks/results/parser-os9-2026-12-14.csv),
[parser chart](../benchmarks/charts/2026-12-14/parser-os9.svg).

The emitted decimal-shift code calls software 64-bit division for division by
ten. A specialized constant-divisor helper using native 6809 `MUL` is a candidate
for future measurement and proof; this profile does not attribute individual
instruction cycles to it. Restoring the cached conversion path trades back the
16,480-byte saving that made the large debug programs fit. No arithmetic shortcut
or changed rounding expectation is used in this increment.

## Reproduce

After the pinned toolchain, OS images, HDB-DOS and optional CMOC setup:

```sh
python3 tools/verify_backend_patch.py
python3 tools/qualify_std_release.py --output build/qualification-fresh --jobs 4
```

The complete command retains per-stage logs, compilation diagnostics, assembly,
module/disk/ROM artifacts, runtime inputs and output bytes. `--std-only` runs just
the std campaigns. The separate exporters reopen and audit evidence before
writing reports and charts. For an individual budget control:

```sh
python3 tools/verify_os9_budget.py --case-run build/qualification-fresh/std-os9/tandy-l2/os9_file_ops/O2 --output build/file-budget-control-fresh --low 240 --high 600
```

Environment/process management, std time, synchronization, threads, networking
and unwinding remain excluded. RS-DOS retains flat files; unsupported operations
report errors. OS pipes, links and backtraces remain unsupported. True NitrOS-9
Level III still lacks a supported boot recipe. Other OS-9 boot profiles' older
backend results do not qualify their std services in this campaign.

## Additional ROM regression

The complete freestanding cartridge suite passes 190 O0/O2 configurations
and 4418 runtime vectors, including the declared panic cases. A separate
panic replay also passes 8 configurations and 16 vectors; it is recorded
separately and is not added to the main corpus count.
[ROM audit](../tests/results/rom-std-increment-2026-12-14.json),
[extra panic replay](../tests/results/rom-panic-replay-2026-12-14.json),
[combined release report](../tests/results/std-release-2026-12-14.json).

Generated Rust assembly remains next to each package, for example
`build/std-os9-final-budget-2026-12-14/tandy-l2/os9_dirs/O2/package/test.s`
and `build/std-release-final-2026-12-14/std-decb/float_parse_boundaries64/O0/package/test.s`.
Kernel assembly is under `build/bench-final-2026-12-14/rust/<case>/O0` or `O2`.
