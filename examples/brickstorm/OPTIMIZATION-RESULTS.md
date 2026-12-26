For the latest measured candidate-by-candidate work, see [2026-12-24 optimization results](OPTIMIZATION-2026-12-24.md). The comparison below is the earlier historical run.

# Brickstorm optimization comparison

The baseline is the calibrated seven-fixture run in `2026-12-23.json`. The optimized build adds rainbow bonus bricks and optimizations 1–5, plus the gate/brick-template improvements described in the original report. Both runs use NTSC CoCo 1/2, fixed slow 6809 (~894,886 Hz), ten frames per fixture, with the first two page-transition frames retained separately and excluded from steady medians. Each run calibrates against a five-cycle RTS and asserts distinct profiler markers.

| Workload | Before cycles/frame | After cycles/frame | Fewer cycles | Before updates/s | After updates/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| ready | 44,803 | 29,824 | 33.4% | 19.97 | 30.01 |
| free_flight | 89,599 | 59,774 | 33.3% | 9.99 | 14.97 |
| brick_contacts | 89,602 | 59,754 | 33.3% | 9.99 | 14.98 |
| paddle_contacts | 119,474 | 104,512 | 12.5% | 7.49 | 8.56 |
| three_balls_four_drops_resize | 253,884 | 224,026 | 11.8% | 3.52 | 3.99 |
| stress_plus_newest_note | 1,224,585 | 238,958 | 80.5% | 0.73 | 3.74 |
| gate_opening | 134,409 | 44,802 | 66.7% | 6.66 | 19.97 |

**Audio policy changed at the user’s request:** the old sound-stress fixture mixed eight notes every frame; the new fixture plays only the newest note. Thus this row includes an intentional workload reduction, not just a faster implementation of the same mixer. Three balls, four drops and resizing remain active throughout all ten stress frames in both runs. Rainbow rendering is included in the optimized result.

## Implemented

1. **Audio:** 384 bytes of compile-time triangle-based bell samples. The newest resolved impact wins, even if lower pitched; no mixer, queue, division or runtime synthesis remains. A bounded 48-sample assembly DAC loop preserves the mux/PIA state through the existing scoped audio guard. Complete forced-note audio costs 12,864 cycles (~14.4 ms), versus 959,524 for the old eight-note mixer. The separately measured DAC playback interval is 10,563–10,638 cycles (at most 11.89 ms), passing the 12 ms playback assertion in every measured sound frame.

2. **Dirty sprites:** sparse scenes redraw only changed sprites and shared-byte overlap dependencies. A compact bitmask tracks dependencies. Crowded scenes and moving paddles use a cheaper all-sprite repaint path after restoring dirty backgrounds; this avoids a measured regression from expensive pairwise tests. Both paths retain two independent page histories and use no third framebuffer. Free-flight rendering falls from 39,254 to 23,709 median cycles.

3. **Gate invalidation:** message clearing is separate from gate-strip changes. Gate restoration falls from 508 to 24 bytes; rendering falls from 106,004 to 31,682 cycles.

4. **Brick/HUD and arithmetic:** compile-time material/damage scanline byte templates, modulo lookup tables, direct brick-slot restoration and partial HUD updates replace repeated per-byte work. HUD fields update only when changed; digit formatting avoids repeated division. Cell-index calculations use narrow integer coordinates and shifts; the renderer extracts the Q8 integer byte directly. Ball state and collision products retain 32-bit precision.

5. **Deadline presentation:** a game-local 60 Hz IRQ counter drives two-field deadlines. When work overruns, the game waits only for the next safe field edge rather than always adding two new field waits. The RAM IRQ trampoline at $010C and PIA controls are restored before returning to BASIC. Initialization/restart now reset the static game in place to avoid large temporary stack frames.

Bonus contents are predetermined by a separate deterministic per-level stream. Every live bonus brick has eight differently colored scanlines. The stored pickup is released only when the brick is destroyed; a full four-drop pool still discards the pickup. Layout generation does not depend on the loot stream or impact order.

## Validation and remaining limits

All 26 host tests pass: all individual bell waveforms match the reference exactly; last-impact ordering, bonus contents, eight rainbow colors, independent brick-byte decoding, overlapping sprites, alternating pages, physics, rules and generation are covered. The playable disk boots and returns to BASIC in XRoar. Simulation writes neither framebuffer, rendering leaves the displayed page untouched, bottom-four-line bytes remain stable in both pages, and the IRQ trampoline and PIA controls are restored.

Instrumented binary size: 38,905 → 41,901 bytes. Samples and traced stack minima are in the JSON reports; these are sampled stack observations, not a global bound. Native assembly is limited to the game-local field counter and bounded DAC output. Shared runtime APIs were not changed.

**Sustained 30 Hz gameplay is still not achieved.** Ready screens approach the nominal cadence, free flight runs around 15 updates/s, and crowded rendering remains expensive. Physical CoCo hardware and browser acceptance are unverified. The comparison includes the requested visual and audio behavior changes; it is not a pixel-identical workload comparison.

Files: [baseline](benchmarks/2026-12-23.json), [optimized raw samples](benchmarks/2026-12-23-optimized.json), normal disk `build/brickstorm/brstorm.dsk`, instrumented benchmark disk and traces `build/brickstorm-profile`. The original [benchmark methodology](BENCHMARK.md) includes build/run commands.
