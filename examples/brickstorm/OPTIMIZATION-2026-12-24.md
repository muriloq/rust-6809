# Brickstorm: measured candidate optimizations, 2026-12-24

The four candidates from the XRoar/Ghidra report were implemented and measured individually. Original release artifacts and pre-existing source changes were preserved. Full timings, source snapshots, rejected trials, traces, listings, and reproduction commands are in [the optimization report](../../build/brickstorm-optimization/REPORT.md).

| Full-application workload | Baseline median cycles | Optimized median cycles | Reduction |
| --- | ---: | ---: | ---: |
| Free flight | 44,865 | 44,800.5 | 0.14% |
| Brick contacts, post-contact frames | 74,653.5 | 59,783 | 19.92% |
| Paddle contacts, post-contact frames | 74,658.5 | 44,780.5 | 40.02% |
| Three balls, drops and resizing | 350,960 | 246,463.5 | 29.77% |
| Forced newest-note stress | 358,516 | 253,884 | 29.18% |

These are eight steady samples from ten retained frames per fixture, using a fixed-slow MC6809 on an NTSC 64 KiB CoCo 1/2. Instrumentation, input, rendering, sound, synchronization and page swapping are included. Contact sounds occur in the retained cold frames; the steady summaries describe subsequent evolution. Both baseline and final stress fixtures lose their fourth drop on frame 10, and the qualification remains explicit in raw JSON.

The matched instrumented executable shrank **45,080 → 44,781 bytes**. The ordinary packaged gameplay binary shrank **44,874 → 44,547 bytes**, saving **327 bytes**. There is no new framebuffer, sprite cache or heap allocation. The per-ball hit set uses 21 rather than 168 local bytes; measured stack depths are recorded separately as sampled lower bounds.

- **Simulation:** narrow bounded interpolation/speed/impulse arithmetic, update cached motion plans in place, and pack per-frame brick-hit flags. Baseline and optimized engines match 32,768 complete public-state snapshots across 64 seeded scenarios.
- **Paddle:** preserve the common straight-line pose and share compact endcap tokens across expansion widths and alignments. Native acceptance checks 445 complete poses, including clipping, against the scalar renderer. The target path asserts the live game's width/grid contract; arbitrary host asset poses retain their scalar fallback.
- **Renderer:** use object-mask lookup, merge exact rectangular dirty unions, and avoid unnecessary label rasterization. Both moved objects and stationary repaint dependencies invalidate labels. Two regression tests cover these cases, alongside the existing alternating-page/full-redraw checks.
- **Audio:** a game-local scoped native guard saves/restores PIA controls, DAC latch, DDR and interrupt masks while retaining the `Hardware` borrow. The isolated step saved 249 linked bytes and reduced forced-note audio time from 12,424 to 11,137 cycles. Waveforms and playback-loop timing are unchanged.
- **Synchronization:** an atomic field-counter snapshot saves 28 bytes. Field deadlines and safe page swapping remain unchanged; faster polling does not remove the intentional field wait.

The first compact-paddle trial regressed the common pose and was rejected. A second trial exceeded application RAM. Their measurements/link diagnostics remain in the report; the accepted version preserves the common fast path and fits RAM.

**Sustained 30 Hz gameplay is still not achieved.** Free flight remains near 20 updates/s because active work exceeds two NTSC fields; crowded scenes remain slower. The two-field ready cadence is approximately 29.96 Hz, so it also slightly exceeds a strict 30 Hz cycle budget.

Final validation covers 54 host tests and a doctest, host trajectory comparison, native collision/sprite checks, all seven application fixtures, exact audio PIA/latch/DDR restoration, both display-page guards, the serve phrase, BASIC restoration, and keyboard/right-joystick tests in offline Edge. Physical hardware and an exhaustive late-game performance bound remain unverified.

Optimized deliverables: [disk](../../build/brickstorm-optimization/final/release/brstorm.dsk) and [offline browser package](../../build/brickstorm-optimization/final/release/browser/index.html). The original `build/brickstorm/brstorm.dsk` remains unchanged. Run `python3 tools/build_brickstorm.py --output build/brickstorm-optimized` to build a new package from these sources.
