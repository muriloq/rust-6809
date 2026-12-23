# Brickstorm baseline profile — 2026-12-23

For the subsequent implementation and comparison, see [OPTIMIZATION-RESULTS.md](OPTIMIZATION-RESULTS.md).

Measured on XRoar, NTSC CoCo 1/2, fixed slow 6809 (~894,886 Hz). The 30 Hz budget is 29,830 cycles. These are full application frames, including keyboard scans, simulation, sound, rendering and busy-wait synchronization.

**Measurement correction:** LLVM merged the previous empty timing hooks into one address. Their phase breakdowns were invalid. The hooks now perform distinct volatile stores; the benchmark asserts five distinct addresses and calibrates the cycle counter against a five-cycle RTS. Earlier phase attributions must not be used. This run supersedes them.

Seven fixtures, ten consecutive frames each. The first two frames are retained as cold transitions; the table reports medians of the remaining eight. Benchmark fixture setup occurs outside the timed frame. Marker calls and telemetry are included. The instrumented benchmark disk is separate from the normal playable disk.

| Fixture | Input/simulation | Audio | Rendering | Sync/loop | Total cycles | Effective updates/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ready | 11,474 | 66 | 6,127 | 27,141 | 44,803 | 19.97 |
| free_flight | 21,028 | 66 | 39,254 | 29,266 | 89,599 | 9.99 |
| brick_contacts | 21,060 | 66 | 39,332 | 29,181 | 89,602 | 9.99 |
| paddle_contacts | 37,546 | 66 | 57,305 | 24,557 | 119,474 | 7.49 |
| three_balls_four_drops_resize | 58,031 | 66 | 178,783 | 17,434 | 253,884 | 3.52 |
| stress_plus_eight_note_mix | 58,031 | 959,524 | 178,783 | 28,671 | 1,224,585 | 0.73 |
| gate_opening | 3,923 | 66 | 106,004 | 24,404 | 134,409 | 6.66 |

Medians of individual phases need not sum to the median of total frame costs.

The two stress fixtures retain three balls and four falling drops for all ten frames, with paddle width growing from 48 to 68 pixels. The eight-note case forces all eight pitches every frame; it is an upper-bound synthetic audio workload, not a claim about typical gameplay. Other cases use ordinary collision-triggered sound. The contact fixtures hit on their first frame; later medians show play after impact.

## Ranked optimization opportunities

1. **Precompute bell PCM and avoid division in the mixer.** One actual collision note costs 266,474–266,638 cycles (~298 ms); all eight notes cost 959,524 cycles (~1.07 s), versus a 12 ms audio budget (~10,739 cycles). In the stress trace, unsigned 16-bit division accounts for 137,406 of 260,154 executed instructions (52.8%). Eight 48-sample waveforms need only 384 bytes; add/mix pre-enveloped samples with a small normalization lookup rather than regenerating the waveform each collision. Instruction shares are not cycle shares.

2. **Redraw only sprites intersecting dirty regions.** Free flight restores only eight background bytes, yet rendering costs ~39,254 cycles. `Page::draw` accounts for 4,748 of 11,752 instructions in the no-sound trace (40.4%), with restore, memset, memcpy and dot-writing overhead in addition. The renderer currently redraws the stationary paddle whenever any object moves. Precomputed byte masks/spans and selective redraw should be measured first. Stress rendering ranges up to 822,340 cycles after warm-up, particularly when damage/score updates trigger extra restoration and HUD work.

3. **Separate gate and message invalidation.** Each gate tick restores 508 bytes and spends ~106,004 cycles rendering. Of those bytes, 484 are the 176×22 message rectangle, cleared because the gate counter changes the phase enum. Update only gate strips while opening; clear labels once when entering/leaving their visual state.

4. **Use compact brick background templates and cached HUD glyphs.** Switching both pages from the initial sparse green layout to a dense white board takes ~6.2 million rendering cycles per cold page. This is fixture/page initialization, not the cost of a single brick impact. Prepare brick scanline bytes per material/damage pattern and copy spans. Cache score/level digits and invalidate only changed HUD fields.

5. **Narrow hot geometry arithmetic.** Free-flight input/simulation costs ~21,029 cycles, rising to ~58,031 with three balls. The free-flight trace includes 776 instructions in `__ashrsi3` and 571 in `__divsi3`. Positions can potentially use unsigned 16-bit Q8 within the bounded playfield, with signed 16-bit velocities, widened only where collision products require it. Verify edge cases before changing representation.

6. **Schedule presentation against the simulation deadline.** Free flight spends ~29,266 cycles in sync/loop after ~60,349 cycles of useful work. The current code waits for a new field and then `present()` waits for another. Use a maintained 60 Hz field count and wait only when ahead of the next 30 Hz deadline. This alone cannot meet 30 Hz: useful work already exceeds the full budget. Preserve safe SAM page-latch timing.

## Validation and limits

RTS calibration and BASIC return passed for every scenario. The instruction traces for free flight and forced eight-note stress each reached a minimum stack pointer of $408F, 500 bytes below the frame-entry stack pointer; this is a sampled high-water measurement, not a global stack bound. The normal disk was also rebuilt and its existing video-memory watchpoint checks rerun. Physical hardware, browser timing, and every possible late-stage contact combination remain unmeasured. No 30 Hz acceptance claim is made.

Raw samples, trace instruction counts and exact disk hash are in [2026-12-23.json](benchmarks/2026-12-23.json). Raw XRoar logs and the separate benchmark disk remain in `build/brickstorm-profile`.

Reproduce from the repository root:

```sh
python3 tools/cargo_coco.py --manifest-path examples/brickstorm/Cargo.toml --target decb --release --all-ram --graphics-double-buffer --features benchmark --output build/brickstorm-profile/target
python3 tools/benchmark_brickstorm.py
```
