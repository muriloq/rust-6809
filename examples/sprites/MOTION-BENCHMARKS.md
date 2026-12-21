# CoCo sprite benchmark with two-axis motion

Each actor travels four native pixels horizontally and vertically in its own
lane. Horizontal speed is one pixel every two frames. Vertical speed is one
pixel per frame. Movement and animation repeat together every 48 frames.
Both scenes use a solid background, opaque frames, and a two-page VSYNC flip.

## Strategy comparison

The 15 strategies ran in both scenes and all three modes, for 90 cases and
4,320 verified frames in the matrix. Demand-driven caching with unrolled word
copies and dirty-strip erasing won all six scene/mode combinations.

| Strategy | Creatures PMODE 3 | Creatures PMODE 4 | Creatures SG24 | Invaders PMODE 3 | Invaders PMODE 4 | Invaders SG24 |
|---|---:|---:|---:|---:|---:|---:|
| Per-pixel reference | 0.36 | 0.67 | 0.20 | 0.43 | 0.79 | 0.24 |
| Eager cache, word copies and dirty strips | 13.45 | 12.47 | 12.09 | 11.11 | 10.02 | 10.32 |
| Demand-driven cache, word copies and dirty strips | 18.62 | 23.16 | 12.36 | 13.65 | 16.03 | 10.52 |

Values are whole-scene FPS. The complete phase breakdowns and raw frame samples
are in `build/sprites-xy-report/` and `build/invaders-xy-report/`.

## Default disks

| Scene | Mode | Whole-scene FPS | Mean draw cycles | Mean erase cycles | Linked bytes | Cache bytes |
|---|---|---:|---:|---:|---:|---:|
| Dragon, spider and wasp | PMODE 3 | 18.63 | 26,251 | 4,014 | 8,943 | 1,728 |
| Dragon, spider and wasp | PMODE 4 | 23.16 | 18,266 | 3,011 | 8,505 | 1,984 |
| Dragon, spider and wasp | SG24 | 12.36 | 47,982 | 8,323 | 10,701 | 1,600 |
| Invaders | PMODE 3 | 13.99 | 30,817 | 5,844 | 8,419 | 1,520 |
| Invaders | PMODE 4 | 16.21 | 22,570 | 4,448 | 8,001 | 1,840 |
| Invaders | SG24 | 10.68 | 49,781 | 11,165 | 10,441 | 1,360 |

Compared with the [horizontal-only run](MEASUREMENTS.md), the original scene
went from 19.01 to 18.63 FPS in PMODE 3. PMODE 4 and SG24 retained 23.16 and
12.36 FPS at the displayed precision. Erasing now handles exposed rows as well
as columns. The renderer restores the difference between the old and new packed
rectangles on the hidden page before copying the new frame.

Both disks reserve 12,288 bytes for the two video pages and 2,048 bytes for cache
scratch space. Both use zero heap. The maximum observed stack usage during a
traced first draw was 523 bytes for the original scene and 795 bytes for Invaders.
Linked bytes exclude the ten-byte DECB file wrapper.

The XRoar tests run at the CoCo slow clock, approximately 0.895 MHz. Whole-scene
FPS covers the time between presentations, including animation, input, cache
updates, erasing, copying and VSYNC. Each case measures a full 48-frame sequence,
checks the motion and pose of each actor against the expected progression, and
compares the entire hidden page byte for byte before presentation. A write
watchpoint guards the visible page. A forced hardware-wait timeout verifies the
retry path and is excluded from FPS. The transparent Invaders disk also passed
a separate 14-frame-per-mode test. Physical hardware was outside the test scope.

## Reproduce

```sh
python3 tools/build_sprites_demo.py --output build/sprites-xy
python3 tools/build_sprites_demo.py --invaders
python3 tools/benchmark_sprite_strategies.py --build build/sprites-xy --output build/sprites-xy-delivery-results --qualify
python3 tools/benchmark_sprite_strategies.py --build build/sprites-invaders --output build/sprites-invaders-delivery-results --qualify
```

Use `--benchmarks` to build the strategy dispatch and `--reference` for the
per-pixel reference disk. Add `--invaders` to either command to choose the five
sprites. For the Invaders matrix, build the Rust-cache comparison separately
with `--invaders --rust-cache` to fit SG24 below BASIC ROM. Each build manifest
lists the strategies it accepts. Use a fresh output directory for each build or
benchmark. The report generator combines raw frame samples across builds.
