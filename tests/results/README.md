# Verification records

`2026-12-12.json` records the audited 75-case suite over seven profiles, source/
manifest fingerprints, unit/compiler checks, the bounded generated campaign,
calibrated kernel benchmarks and the isolated fault/reducer control.

Test bodies and literal runtime inputs/expected values are committed in the
adjacent manifests and case directories. Full diagnostics, assembly, binaries,
disks, result packets and failure histories remain in the ignored local evidence
roots listed by the audit. A compact record does not replace those artifacts.

Reproduce and independently audit using the commands in [support](../../docs/support.md),
[stress coverage](../../docs/stress-tests.md) and [benchmarks](../../docs/benchmarks.md).
The explicit native-probe reruns replace stale source/configuration; their prior
status and replacement reasons are included. A passing rerun cannot hide a
failure from the same current source and configuration.
