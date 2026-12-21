# Opaque sprite strategy benchmarks

This is the horizontal-only baseline from commit `38f1b09`.
See [MOTION-BENCHMARKS.md](MOTION-BENCHMARKS.md) for the two-axis retest.

All 15 strategies were executed in **PMODE 3, PMODE 4 and SG24**: 45 cases,
48 measured frames each, including every pose and one complete combined
animation/movement cycle. The same packed source art, separated lanes, row
repetition, positions, input polling and VSYNC presentation are used throughout.
The normal build is opaque. Transparency requires `--transparent` or an explicit
color-key/mask frame constructor.

Timing is XRoar emulated CPU cycles at fixed SAM slow clock (~0.895 MHz).
Every presented framebuffer byte is independently checked. Benchmarks watch for
writes to the displayed bank and force a real hardware-wait timeout in every
case. Full-frame FPS measures present-to-present CPU time, including cache
maintenance, bookkeeping, input, animation, movement and waiting for VSYNC.
The intentionally timed-out interval is excluded. Cold preparation is reported
separately; the first frame has no preceding presentation interval.

## Whole-scene FPS

| Strategy | PMODE 3 | PMODE 4 | SG24 |
|---|---:|---:|---:|
| opaque-pixels | 0.36 | 0.67 | 0.20 |
| runtime-shift | 7.03 | 8.64 | 4.79 |
| cache-generic | 6.81 | 6.86 | 5.20 |
| cache-unrolled | 8.67 | 7.68 | 8.25 |
| cache-stack | 8.23 | 7.68 | 7.97 |
| dirty-rect-unrolled | 11.16 | 11.83 | 8.04 |
| dirty-rect-stack-clear | 10.21 | 10.36 | 7.14 |
| dirty-strips-unrolled | 13.45 | 12.47 | 12.09 |
| dirty-strips-stack-clear | 13.06 | 12.36 | 11.11 |
| dirty-strips-stack | 12.64 | 12.47 | 12.09 |
| dirty-skip-stack | 12.70 | 12.47 | 12.09 |
| lazy-strips-unrolled | 18.62 | 23.16 | 12.36 |
| lazy-strips-stack | 16.12 | 21.04 | 12.25 |
| lazy-strips-skip-stack | 16.12 | 19.55 | 12.25 |
| dirty-strips-rust-cache | 2.65 | 2.08 | 3.52 |

`runtime-shift` prepares only the current alignment every frame. `cache-*`
eagerly prepares every alignment whenever that sprite changes pose. `lazy-*`
prepares a pose/alignment only when it is needed. Cache generation is native
assembly except for the explicitly named Rust-cache comparison.

`unrolled` uses generated fixed-width word loads/stores and fixed offsets for
the 1x/2x/4x repeated rows. Only the outer source-row loop remains. `stack` uses
PSHU for sprite copies; `stack-clear` uses it for erasing. Dirty rectangles track
each sprite separately on each video page; dirty strips erase old bytes outside
the current byte rectangle. Skip variants compare the previous state on that
specific page, not the last visible frame.

## Separate phase timings

All entries below are CPU cycles, rounded to integers. Cache mean includes
cold preparation and subsequent pose/alignment changes. `cache_hit_mean` and
`cache_refresh_mean` are also retained in the JSON. Phase markers remain in the
measurement (a no-op cache phase costs about 32 cycles). `draw` includes the
three phases and their small intervening bookkeeping costs.

### PMODE3

| Strategy | Cold cache | Cache mean | Clear mean | Blit mean | Draw mean | Full frame mean |
|---|---:|---:|---:|---:|---:|---:|
| opaque-pixels | 32 | 32 | 40,466 | 2,406,558 | 2,447,148 | 2,464,109 |
| runtime-shift | 13,891 | 25,780 | 40,699 | 36,458 | 103,029 | 127,263 |
| cache-generic | 101,098 | 32,756 | 40,679 | 36,414 | 109,941 | 131,485 |
| cache-unrolled | 101,098 | 32,759 | 40,699 | 9,505 | 83,055 | 103,240 |
| cache-stack | 101,098 | 32,758 | 40,716 | 13,022 | 86,589 | 108,760 |
| dirty-rect-unrolled | 101,098 | 32,763 | 15,321 | 9,525 | 57,701 | 80,189 |
| dirty-rect-stack-clear | 101,098 | 32,762 | 24,160 | 9,510 | 66,524 | 87,656 |
| dirty-strips-unrolled | 101,098 | 32,767 | 2,575 | 9,531 | 44,964 | 66,555 |
| dirty-strips-stack-clear | 101,098 | 32,766 | 4,034 | 9,528 | 46,421 | 68,502 |
| dirty-strips-stack | 101,098 | 32,766 | 2,593 | 13,034 | 48,484 | 70,775 |
| dirty-skip-stack | 101,098 | 32,650 | 2,598 | 12,910 | 48,263 | 70,451 |
| lazy-strips-unrolled | 14,101 | 14,340 | 2,669 | 9,508 | 26,611 | 48,049 |
| lazy-strips-stack | 14,101 | 14,338 | 2,689 | 13,037 | 30,156 | 55,515 |
| lazy-strips-skip-stack | 14,101 | 14,248 | 2,669 | 12,923 | 29,940 | 55,514 |
| dirty-strips-rust-cache | 1,011,949 | 316,553 | 2,685 | 9,515 | 328,845 | 337,963 |

### PMODE4

| Strategy | Cold cache | Cache mean | Clear mean | Blit mean | Draw mean | Full frame mean |
|---|---:|---:|---:|---:|---:|---:|
| opaque-pixels | 32 | 32 | 40,467 | 1,263,718 | 1,304,308 | 1,329,126 |
| runtime-shift | 18,484 | 18,029 | 40,595 | 20,970 | 79,687 | 103,565 |
| cache-generic | 133,462 | 44,053 | 40,649 | 20,968 | 105,765 | 130,510 |
| cache-unrolled | 133,584 | 44,056 | 40,669 | 7,153 | 91,972 | 116,550 |
| cache-stack | 133,584 | 44,059 | 40,687 | 9,361 | 94,198 | 116,551 |
| dirty-rect-unrolled | 133,584 | 44,067 | 6,701 | 7,067 | 57,929 | 75,644 |
| dirty-rect-stack-clear | 133,584 | 44,061 | 11,891 | 7,152 | 63,201 | 86,358 |
| dirty-strips-unrolled | 133,584 | 44,068 | 1,722 | 7,040 | 52,927 | 71,749 |
| dirty-strips-stack-clear | 133,584 | 44,065 | 1,864 | 7,045 | 53,070 | 72,398 |
| dirty-strips-stack | 133,584 | 44,070 | 1,740 | 9,248 | 55,151 | 71,748 |
| dirty-skip-stack | 133,584 | 43,989 | 1,713 | 9,147 | 54,941 | 71,747 |
| lazy-strips-unrolled | 18,694 | 9,777 | 1,750 | 7,061 | 18,687 | 38,634 |
| lazy-strips-stack | 18,694 | 9,782 | 1,768 | 9,299 | 20,946 | 42,530 |
| lazy-strips-skip-stack | 18,694 | 9,680 | 1,760 | 9,226 | 20,758 | 45,776 |
| dirty-strips-rust-cache | 1,306,092 | 414,246 | 1,802 | 7,080 | 423,225 | 430,488 |

### SG24

| Strategy | Cold cache | Cache mean | Clear mean | Blit mean | Draw mean | Full frame mean |
|---|---:|---:|---:|---:|---:|---:|
| opaque-pixels | 32 | 32 | 40,468 | 4,441,525 | 4,482,117 | 4,505,198 |
| runtime-shift | 22,373 | 40,429 | 40,697 | 83,212 | 164,430 | 186,674 |
| cache-generic | 80,721 | 25,721 | 40,630 | 83,242 | 149,686 | 172,065 |
| cache-unrolled | 80,721 | 25,724 | 40,651 | 17,717 | 84,185 | 108,434 |
| cache-stack | 80,721 | 25,724 | 40,669 | 21,874 | 88,358 | 112,330 |
| dirty-rect-unrolled | 80,843 | 25,727 | 44,321 | 17,660 | 87,799 | 111,356 |
| dirty-rect-stack-clear | 80,843 | 25,726 | 55,162 | 17,710 | 98,689 | 125,318 |
| dirty-strips-unrolled | 80,843 | 25,732 | 6,720 | 17,683 | 50,228 | 74,021 |
| dirty-strips-stack-clear | 80,843 | 25,731 | 14,636 | 17,661 | 58,120 | 80,515 |
| dirty-strips-stack | 80,843 | 25,732 | 6,738 | 21,811 | 54,374 | 74,019 |
| dirty-skip-stack | 80,843 | 25,643 | 6,751 | 21,612 | 54,104 | 74,021 |
| lazy-strips-unrolled | 22,533 | 23,651 | 6,818 | 17,681 | 48,242 | 72,396 |
| lazy-strips-stack | 22,533 | 23,650 | 6,836 | 21,816 | 52,395 | 73,047 |
| lazy-strips-skip-stack | 22,533 | 23,558 | 6,846 | 21,619 | 52,138 | 73,047 |
| dirty-strips-rust-cache | 692,284 | 214,529 | 6,834 | 17,674 | 239,129 | 254,526 |

## Selected default delivery

The winner in all modes is **lazy cache + generated word copies + dirty strips**.
The regular build compiles out the experimental dispatch and unused variants.

| Mode | Cold cache | Cache mean | Clear mean | Blit mean | Full scene FPS | Linked payload | Cache layout |
|---|---:|---:|---:|---:|---:|---:|---:|
| pmode3 | 13,435 | 13,752 | 2,303 | 9,293 | 19.01 | 8,181 | 1,728 |
| pmode4 | 18,032 | 9,210 | 1,395 | 6,858 | 23.16 | 7,717 | 1,984 |
| sg24 | 21,828 | 23,016 | 6,388 | 17,499 | 12.36 | 9,947 | 1,600 |

### Findings and limits

- Fixed-width word stores beat PSHU copies for these small rows. Register setup,
  saving source pointers and positioning U cost more than the pushes save.
- PSHU rectangle erasing also loses, especially for one-byte dirty strips. The
  existing six-byte burst-fill remains useful for the initial full-page clear.
- Dirty strips substantially reduce clearing; a single rectangle enclosing all
  three distant sprites would waste most of that benefit.
- Eager alignment caching can lose to recomputing the alignment actually needed.
  The measured winner uses demand-driven, pose-tagged alignment slots.
- Unchanged-page skipping rarely helps this motion/animation schedule; its
  bookkeeping can exceed its savings. The raw skipped-draw counts are in JSON.
- Cache preparation in Rust dominates its comparison case. The native generator
  is therefore part of the selected path.
- These routines exploit opaque, fully visible, non-overlapping lanes and a
  solid background. The general library path retains clipping and explicitly
  requested transparency; do not apply this demo cache to overlapping layers
  without adding the required redraw/compositing rules.

The cache occupies the previously reserved $4400–$4BFF area (2 KiB capacity);
rows are not vertically expanded. Used cache bytes are 1,728 / 1,984 / 1,600.
The 12,288 framebuffer bytes and zero-heap behavior are retained. `.data`,
.bss`, reserved DP, exact binary hashes and payload bytes are recorded in JSON.
Code and read-only art are also loaded into CoCo RAM. Experimental all-variant
disks are larger than the selected delivery. All measured binaries fit below $8000.

The pixel baseline is a separate matched O2/fat-LTO build because combining it
with all experiments exceeded SG24 writable RAM. Source and measurements are
preserved; no result is inferred from a microbenchmark. Native instructions use
S as the real interrupt stack, preserving Y/U/DP. Qualification logs include
register/guard tests, instruction-traced stack minima and observed FS-to-SAM
latency for the selected build. Physical CoCo hardware has not been tested.

## Reproduce

```sh
python3 tools/build_sprites_demo.py --benchmarks --output build/new-matrix
python3 tools/benchmark_sprite_strategies.py --build build/new-matrix --output build/new-results
python3 tools/build_sprites_demo.py --reference --output build/new-pixels
python3 tools/benchmark_sprite_strategies.py --build build/new-pixels --output build/new-pixel-results --strategies 12
python3 tools/build_sprites_demo.py --output build/new-delivery
python3 tools/benchmark_sprite_strategies.py --build build/new-delivery --output build/new-delivery-results --strategies 8
```

The assembly generator emits auditable source into each build OUT_DIR. The
aggregate JSON retains every frame, cache miss and skipped draw, plus the exact
input build paths and binary hashes.
