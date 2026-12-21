# Horizontal-only sprite delivery

These measurements cover commit `38f1b09`. The later two-axis tests are in
[MOTION-BENCHMARKS.md](MOTION-BENCHMARKS.md).

The normal build is opaque. Transparency requires `--transparent` or the explicit
color-key/AND-mask constructors. Both video pages clear before graphics starts;
the three sprites remain separated and use square physical pixels.

The selected renderer uses native demand-driven alignment caching, generated
fixed-width word copies with row repetition unrolled, and per-page dirty strips.
The 15-strategy, three-mode comparison is in [BENCHMARKS.md](BENCHMARKS.md).

| Mode | Final whole-scene FPS | Draw cycles mean | Linked payload bytes | Cache layout bytes |
|---|---:|---:|---:|---:|
| pmode3 | 19.01 | 25,440 | 8,181 | 1,728 |
| pmode4 | 23.16 | 17,556 | 7,717 | 1,984 |
| sg24 | 12.36 | 46,997 | 9,947 | 1,600 |

All figures come from XRoar at the normal CoCo SAM slow clock (~0.895 MHz),
O2 and fat LTO. FPS includes input, animation/movement, cache updates, erasing,
copying and VSYNC. The table uses a full 48-frame combined state cycle and
excludes the deliberately timed-out presentation interval. Cold cache costs and
individual cache/clear/blit/full-frame samples are retained in the full report.

Memory: 12,288 bytes of video pages, a 2,048-byte scratch reservation at
$4400–$4BFF, zero heap. The cache uses 1,728 / 1,984 / 1,600 bytes in PMODE 3 /
PMODE 4 / SG24; repeat rows are not stored. Writable `.data` + `.bss` + reserved
DP remain 3 + 2 + 256 = 261 bytes. Code and frame data also occupy CoCo RAM
and are included in linked payload. Experimental dispatch compiles out of the
normal delivery.

Cold-draw instruction traces reached S=$4141, an observed drawing stack
peak of 492 bytes including the caller return address. This is a measured
sample, not a proof of all possible paths. Native direct tests verify balanced
S and preservation of Y/U/DP. FS edge to first SAM write was pmode3=136 cycles, pmode4=136 cycles, sg24=128 cycles.

Validation passed: 45 strategy/mode cases x 48 frames, independent whole-page
pixel oracle, displayed-bank write guards, and an actual wait timeout/retry in
every case. Separate qualification covers all generated word/PSHU copies, both
erasers, every cache alignment, and 80 public opaque/transparent native packets.
All host tests/doctests and converter tests pass. Physical CoCo was not tested.

The ordinary disk matches a fresh rebuild byte for byte. Its build information
and verification paths are in `build/sprites-demo/manifest.json`. The full raw
benchmark matrix is `build/sprites-strategy-final-report/report.json`.

The existing empty-LUT DECB load-origin normalization is retained. Every
measured binary fits below BASIC ROM at $8000. The larger pixel baseline is
built separately from the all-strategy disk to stay within that boundary.
