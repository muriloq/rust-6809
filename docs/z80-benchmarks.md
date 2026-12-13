# Z80 comparison

The five existing freestanding C kernels now have an independent Z80 baseline.
SDCC 4.0.0 #11528 compiles the original Z80 instruction set; Z80Ex 1.1.21 executes
the linked code in flat 64 KiB memory with interrupts and wait states absent.
All packages and hashes are pinned in `toolchain.lock.json`, downloaded and
extracted locally without root installation.

```sh
python3 tools/setup_z80.py
python3 tools/benchmark_z80.py --output build/z80-new-run
MPLCONFIGDIR=/tmp/rust6809-matplotlib .tools/venv/bin/python tools/plot_z80_comparison.py
```

All 15 configurations (five kernels × default/speed/size) passed **786 literal
correctness vectors and 99 timed executions**, with three identical repetitions
per selected input. SDCC options are named exactly: `--opt-code-speed`,
`--opt-code-size`, or neither. They are not described as Rust O0/O2 equivalents.

The runner supplies runtime operands on the SDCC 4.0 stack ABI and consumes the
full DEHL 32-bit return. It requires a return to the sentinel, restored SP,
untouched guard memory, and no writes outside RAM or port I/O. Every image record
is checksum/length/address checked. A 100-million-T-state bound and wall timeout
reject hangs. Calibration requires NOP+RET=14 and CALL+RET+RET=37, and indexed-store+RET=43 T-states.
Intervals include the final RET and nested helpers; caller argument setup and
CALL are excluded, matching the existing 6809 kernel interval.

[Raw Z80 CSV](../benchmarks/results/2026-12-13-z80.csv) and
[results/provenance](../benchmarks/results/2026-12-13-z80.json) preserve the actual
T-states, linked code bytes (including helpers/constants), initialized RAM and
observed kernel stack. Full images, assembler listings, map files, compiler
commands and per-vector output remain in `build/z80-final`. The CPU starts
with zeroed RAM and loads the linked image; these kernels have no mutable global
initializers requiring a CRT. This is not a generic Z80 application loader.

![Timing scenarios](../benchmarks/charts/z80-comparison/timing-scenarios.png)

The chart uses the audited **2026-12-13** 6809 Rust/LLVM C/CMOC measurements at
O2, and Z80 SDCC speed measurements, with identical logical inputs and expected
outputs. The stated clock scenarios are 6809 E clock 0.894886 MHz and Z80 clock
3.25 MHz. Raw E-cycles and T-states remain separate in their CSVs; milliseconds
are derived using those explicit clocks. Both campaigns preserve compiler hashes and source provenance.

This is a comparison of particular compiler/workload/clock combinations.
It is not a Rust-on-Z80 benchmark, a whole ZX81 benchmark, or a controlled
architectural ranking. Z80 video contention, wait states, peripherals and OS
costs are absent. The chart exporter accepts `--z80-hz` for another stated clock
scenario and emits PNG/SVG/PDF plus source hashes.
