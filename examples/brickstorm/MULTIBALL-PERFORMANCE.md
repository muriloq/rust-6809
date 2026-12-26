# Brickstorm multiball performance, 2026-12-24

XRoar compared **1,200 complete frames across ten scenarios** against a fresh build of the starting workspace. All presented framebuffers matched byte for byte. Ball and drop counts, collision notes, paddle width and return to BASIC also matched. Timing includes input, simulation, audio, rendering and presentation at fixed slow MC6809 speed. Each run contains 120 consecutive updates. The results below omit the first two updates, and the multiball rows include only updates with three live balls.

| Workload | Timed updates | Fewer total cycles | Worst frame before → after |
|---|---:|---:|---:|
| Three balls, four starting drops and paddle resize | 19 | 30.50% | 268,814 → 194,160 |
| Same fixture with forced collision audio | 19 | 28.30% | 268,836 → 194,193 |
| Three-ball contacts | 79 | 11.04% | 179,246 → 104,587 |
| Late dense brick contacts | 14 | 8.70% | 209,162 → 134,440 |
| Three-ball open flight | 118 | <0.01% | 59,750 → 59,756 |
| Single-ball free-flight replay | 118 | 11.94% | 164,257 → 89,558 |
| Brick contact replay | 118 | 11.50% | 179,279 → 104,499 |
| Paddle contact replay | 118 | 15.78% | 194,114 → 134,350 |
| Gate and level transition | 118 | 15.50% | 3,180,992 → 2,030,983 |
| Stationary ready | 118 | <0.01% | 29,948 → 29,943 |

Across the measured three-ball updates, total cycles fell **13.99%**. Open flight used 6.42% fewer simulation cycles and 6.78% fewer render cycles, but still presented at about 20 updates per second. The remaining wait fills the same video field interval. The normal first-serve replay presents near 30 updates per second, with a worst sampled frame of 29,954 cycles. The strict 30 Hz budget is 29,830 cycles at the tested NTSC clock.

## Changes

- **Rendering.** Native 6809 routines draw packed two-pair glyph rows and the rounded 4×10 SG24 ball. Word stores clear the ball's old footprint. Aligned balls replace complete pairs, and dense play can omit the new preclear for balls wholly inside the blank lower playfield. The paddle reuses its compact edge and center tables and skips a stationary repaint when the dirty regions leave it intact. Plain HUD background rows use the existing span kernel.
- **Brick restoration.** A native scan compares the page's cached brick codes against the current board and identifies changed entries. Rust still applies the existing sprite-overlap rules before repainting the affected bricks. The scan keeps the independent history of each display page.
- **Simulation.** Paddle intersection calculations divide only when a ball enters the paddle band. The second ball-pair pass is skipped when the first pass rejects every pair before any state changes. Level and drop generation reduce base-256 digits to obtain the same remainders with 16-bit arithmetic.

The variable-height ball clear slowed free flight and was discarded. A separate assembly implementation of open-band physics regressed the contact replay and was also discarded. Both candidates' timings are retained under `build/brickstorm-deep`.

## Ghidra and memory

Ghidra 12.2 imported the exact MC6809 images at `$4D00`, using linker maps and separate XRoar instruction replays. All traced instructions within the loaded images matched the imported bytes. The seven standard sampled traces fell from 88,644 to 72,591 executed instructions. The three dedicated multiball traces fell from 51,756 to 38,045. These are instruction counts measured on selected frames. The table above uses full frame cycles.

In the multiball trace, the brick-code scan fell from 5,040 instructions in the old helper to 2,431 across the native scan and its Rust wrapper. `Page::restore` fell from 8,993 to 4,228, and pair handling from 1,062 to 531. The largest remaining sampled instruction costs are drawing the scene, simulation and background restoration around dirty objects.

The two matched benchmark binaries each shrink by **184 bytes**. The playable DECB file is 44,660 bytes including its 10-byte container overhead. The two 6,144-byte framebuffers and 3 bytes of linked BSS retain their sizes. Heap use is zero. The sampled multiball stack depth below the update marker fell from at most 304 to 297 bytes in the dedicated traces. This is a sampled stack observation.

## Validation and artifacts

The 62 host tests, doctest and differential replay of 32,768 observable game states passed. The playable XRoar replay passed both page guards, the sprite oracle, keyboard and joystick input, the first serve and BASIC restoration. The selected native physics build passed collision and clipped sprite checks, including 445 paddle poses. A rerun with a longer debugger timeout completed the same test disk.

- Playable disk at `build/brickstorm-deep/final-release/release/brstorm.dsk`. Load it with `RUN "BRSTORM"`.
- Offline browser package at `build/brickstorm-deep/final-release/release/browser/`.
- Matched timing records at `build/brickstorm-deep/comparison.json`. `baseline/` and `control-multi/` hold the starting builds. `final-release/regular/` and `final-release/multiball/` hold raw timing, traces, Ghidra listings and stack samples.
- Rebuild the playable package with `python3 tools/build_brickstorm.py --output <fresh-output>`. The two fixture builds use `benchmark` and `benchmark-multiball` respectively. Use `tools/benchmark_brickstorm.py --frames 120 --pixels` and pass `--multiball` for the latter. Use separate `--trace` runs for Ghidra.
