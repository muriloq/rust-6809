# Recorded 6809 kernel measurements

`2026-12-12.csv` contains all 66 timed workload/configuration combinations at
O0/O2. Each row represents three fresh-emulator executions with identical
cycles and stack peak, after the full correctness corpus passed. The JSON
records calibration, actual compiler/emulator/firmware fingerprints, source
snapshot hashes, source pins, commands, CSV hash and the audit summary.

The measurement ran on base commit `bdffc43` with this increment's uncommitted
sources; the pre-build source snapshots/hashes identify that state independently
of HEAD. Full evidence remains locally under `build/bench-final-audited`,
including all 1,572 correctness and 198 timed execution records. Source snapshots
include the measurement tools as they ran; the audit fingerprints identify the
later validators applied to their retained traces.

See [methodology, tables and limitations](../../docs/benchmarks.md). No firmware,
compiler binaries, third-party benchmark sources or generated programs are
committed here. These are same-6809 comparisons, not Z80 or physical-hardware
measurements.

[Visual chart gallery](../charts/README.md) · [PDF](../charts/2026-12-12/benchmarks.pdf)
