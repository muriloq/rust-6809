# Benchmark charts

These charts visualize the fingerprint-verified [2026-12-14 measurement CSV](../results/2026-12-14.csv).
They compare Rust, LLVM C and CMOC on the same emulated 6809. The renderer reads the audited measurements;
it does not invoke compilers or emulators.

[Download all five pages as PDF](2026-12-14/benchmarks.pdf).
Each figure is also available as a PNG and an editable, scalable SVG.

## Execution cycles

All eleven timed runtime inputs are shown, with exact cycle counts. Each panel
has its own zero-based scale. Function-entry-to-return timing includes helpers;
caller setup and result transport are outside the measured interval. Each bar
represents three repetitions with identical counts, not a statistical average.

### O2

[SVG](2026-12-14/cycles-o2.svg) · [PNG](2026-12-14/cycles-o2.png)

![O2 execution cycles for every measured input](2026-12-14/cycles-o2.png)

### O0

[SVG](2026-12-14/cycles-o0.svg) · [PNG](2026-12-14/cycles-o0.png)

![O0 execution cycles for every measured input](2026-12-14/cycles-o0.png)

## Optimization gains

Cells show **O0 cycles / O2 cycles** for the same compiler and runtime input.
Higher values mean a larger improvement at O2. Colors use a logarithmic scale;
the numeric ratios are printed in every cell. No workloads are averaged together.
Dataset A/B inputs are printed on the cycle charts above.

[SVG](2026-12-14/optimization-gains.svg) · [PNG](2026-12-14/optimization-gains.png)

![Cycle-count improvement from O0 to O2](2026-12-14/optimization-gains.png)

## ROM size

Whole linked ROM and incremental ROM over an empty-kernel build are shown at
both optimization levels. Sizes include the respective linked helpers and
constants; the 16 KiB cartridge padding is excluded. Incremental size includes
new helper dependencies and link-layout effects, and is not an isolated function
size. ROM size is invariant across runtime inputs for each compiled image.

[SVG](2026-12-14/rom-size.svg) · [PNG](2026-12-14/rom-size.png)

![Whole and incremental linked ROM sizes](2026-12-14/rom-size.png)

## Stack and static RAM

Stack bars show the highest observed total among the timed inputs for each
kernel/compiler at O2. Colored segments are the kernel stack, including nested
helpers and return addresses; hatched segments are the active caller frames.
This is the peak during the kernel, not a whole-program startup peak. The
separate static-RAM panel includes the reserved direct page; it does not measure
how many reserved bytes were touched. Stack, mailbox and guards are excluded
from that static-RAM panel.

[SVG](2026-12-14/memory-o2.svg) · [PNG](2026-12-14/memory-o2.png)

![Measured O2 stack and linked static RAM reserves](2026-12-14/memory-o2.png)

## Regenerate

After the repository setup has created `.tools/venv`:

```sh
.tools/venv/bin/python -m pip install -r benchmarks/requirements-charts.txt
MPLCONFIGDIR=build/matplotlib-cache .tools/venv/bin/python tools/plot_benchmarks.py
```

The script verifies the CSV fingerprint and complete workload/configuration
matrix before drawing. `--input` selects a CSV with matching sibling JSON;
`--output` selects the export directory. The current renderer expects these
eleven documented workloads and rejects a changed matrix for explicit review.
Existing chart exports in the selected directory are regenerated.

`manifest.json` records input and generator fingerprints, Matplotlib/NumPy
versions, and the SHA-256 of every exported artifact. The original measurements
and expected outputs are unchanged. [Full methodology and source limitations](../../docs/benchmarks.md)
include Rust bounds/panic support, CRC inlining-policy differences, build-path
effects on cold data, and the absence of physical-hardware measurements. A separate [Z80 scenario chart](../../docs/z80-benchmarks.md) preserves the different compilers, clocks and CPU timing units.

## OS-9 decimal parser

[SVG](2026-12-14/parser-os9.svg) · [PNG](2026-12-14/parser-os9.png) · [PDF](2026-12-14/parser-os9.pdf)

The parser figure uses the [separate audited guest-clock samples](../results/parser-os9-2026-12-14.json),
with one-second resolution, three repetitions and all 21 explicit IEEE vectors.
It measures elapsed OS-9 clock seconds, including interrupts and scheduling,
and is not a CPU-cycle comparison. `parser-manifest.json` records its generator
and artifact fingerprints.
