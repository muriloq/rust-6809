# Five-area optimization campaign — 2026-12-24

All five remaining areas from the preceding review are implemented. The
combined version uses **3.75% fewer measured full-loop cycles** across 80
paired scenarios, at a cost of **270 additional release bytes in PM3** and
**268 in PM4**. Every scenario improves, with individual reductions ranging
from 1.52% to 6.71%. These changes prioritize speed within the existing RAM
budget; they are not a net executable-size reduction.

## Implemented work

| Area | Change |
|---|---|
| Simulation math | `Flight::pitch()` uses an exact three-bit bounded quotient instead of general division. The native byte routine retains carry when doubling the remainder and handles the route endpoint as pitch seven. |
| HUD updates | Normal PM3/PM4 score updates redraw only the changed numeric suffix. An extra preceding digit is included when needed for byte-aligned clearing. The unchanged label, lap and medals are retained. Ordinary cross-page score copies shrink from 320 bytes to 14–70 bytes. Mismatched cached scores retain a conservative full-strip fallback. |
| Sprite setup | A four-entry batch sends source/position/stride/row-count/overlap data through one native dispatcher. It reuses one native blit packet and preserves draw order, row repetition and overlay behavior. A fifth object flushes another batch. The generic backend remains supported. |
| Dirty regions | An object touching the first cluster now joins that cluster; independent objects join the second. This avoids enlarging the second hull unnecessarily. The native helper checks both groups conservatively and preserves coverage without adding persistent region histories. |
| Font size | Removed the duplicate `-` and packed width into three unused bits of the first row. Records shrink from 70 × 15 to 69 × 14 bytes: **84 fewer font-data bytes**. The glyph kernel discards metadata before shifting. The 128-byte lookup remains. |

Centered text, glyph pixels and spacing, score colors, ship/enemy behavior,
note indices and save-record formats remain functionally equivalent in the
tested inputs. SG24 retains its separate font and full-score HUD path, while
receiving the shared pitch, sprite-batch, copy and region changes.

## Bytes and memory

| Configuration | PM3 before → after | PM4 before → after |
|---|---:|---:|
| Measurement builds | 43757 → 44041 (+284) | 43807 → 44089 (+282) |
| Regular releases | 44565 → 44835 (+270) | 44615 → 44883 (+268) |

The regular releases fit below `$FE00`, with 477 bytes of loaded-image
headroom in PM3 and 429 in PM4. Heap use remains zero. DP and BSS sizes
remain 256 and two bytes. The two pages still keep the same 24 bytes of
rectangle history each.

The batch packet is a bounded 31-byte temporary: a three-byte header and
four seven-byte entries. Static disassembly shows these fixed-local stack
changes in both measurement modes:

| Function | Before | After |
|---|---:|---:|
| Main | 701 bytes | 703 bytes |
| Draw | 81 bytes | 99 bytes |
| HUD | 60 bytes | 62 bytes |

These are individual fixed frames, not a sum or a measurement of the
whole-program dynamic peak. Native tests enforce stack-write bounds of
three bytes for pitch, six for region insertion, eight for rectangle copy,
and 32 for score comparison and batched blits, including return addresses.
The game's private stack/cache guard passes every replay and full regression.

Full-width menu copies now share the word-at-a-time rectangle-copy kernel.
This saves duplicated code, but those occasional full-page copies are slower
than the previous unrolled kernel. All published full-loop measurements
include synchronization and any copies reached by the workload.

The optional generic PM3 measurement build also passes its regression,
but is close to the memory limit: 45303 loaded bytes, nine below the limit.
It is a test artifact, not one of the distributed regular releases.

## Paired performance campaign

Matching builds use release `opt-level=s`, fat LTO, specialized blitters,
triangle music, `blitter-ab`, no opening and omitted panic-location metadata.
XRoar is calibrated with a two-cycle NOP in fixed SAM slow mode.

The principal sweep tests **all 18 route starts**, at lap two, enemy caps
two/five and both PM3/PM4: **72 pairs × 145 updates = 10440 paired updates**.
Only starting wave, lap and cap are initialized through the debugger. Normal
frame-indexed alternating Z/X and held-fire inputs then drive gameplay.
Short routes are allowed to remain below the selected cap; they are reported
rather than excluded.

| Route-sweep group | Paired updates | Fewer simulation/audio cycles | Fewer render cycles | Fewer full-loop cycles |
|---|---:|---:|---:|---:|
| PM3, cap two | 2610 | 3.113% | 4.339% | 3.180% |
| PM3, cap five | 2610 | 3.181% | 5.248% | 3.802% |
| PM4, cap two | 2610 | 3.107% | 4.502% | 3.328% |
| PM4, cap five | 2610 | 3.181% | 5.313% | 3.697% |
| **Whole route sweep** | **10440** | **3.146%** | **4.875%** | **3.510%** |

Four established long replays start in Wave 11 at lap one, allow refill and
the following wave, and run for 580 updates or until a terminal screen:
2112 paired updates with **2.68–4.25% fewer full-loop cycles**.

Four further held-left, cap-five tests start on Waves 11/18 at lap 200,
exercising medal counters and longer rosters. They reach terminal screens
after 250–412 updates: 1307 paired updates, including **654 fully saturated
cap-five updates**, with **3.59–6.57% fewer full-loop cycles**.

Across all 80 pairs, **13859 presented framebuffers and normalized 50-byte
telemetry markers match**, or 27718 measured updates across both versions.
Visible-page write watchpoints and stack/cache guards pass. Aggregate cycle
reductions, computed from summed cycle counts rather than averaging case
percentages, are:

- Simulation/audio: **3.105%**.
- Rendering: **5.155%**.
- Full loop, including synchronization/copy: **3.746%**.

Synchronization/copy mean cost rises 0.86% across all workloads; faster work
can become extra VSYNC waiting. No case regresses in total cycles. The sweep
samples 145 updates from each route; it does not establish an exhaustive
playthrough of every wave, lap, input sequence or video mode.

## Verification

- **20 Rust tests** pass, including exact bounded-pitch equivalence for
  lengths 1–255, score carries/saturation and independent pixel-bitset dirty
  coverage/overlap properties over 13000 region insertions.
- The actual native pitch routine passes **32895** progress/length cases.
- Final PM3 native checks pass **1680 rectangle copies, 266 score-change
  cases, 1664 region insertions and 160 sprite batches**, using destination,
  source, register and stack guards and independent pixel/coverage oracles.
- **5856 text cases** pass against the previous build's font, including the
  compact-record migration, all byte codes, colors, alignments and clipping.
- SG24 square passes native copy/region/batch oracles and full gameplay,
  including tall sprites, saving and score recovery. The generic PM3 backend
  passes its full gameplay/save regression.
- Both exact regular disks pass `RUN "ORBIT"` through the opening, gameplay,
  initials, saved-score return, a new game, quit/reopen and damaged-record
  recovery. PM4 includes warm reset. PM3 also passes protected-media fallback.

The earlier prefix-only save loader is preserved. Normal save/return is
about 15 seconds of native XRoar emulated time. The protected-media path
returns with the score retained in RAM.

## Artifacts and reproduction

New regular disks are `build/orbit-release-all-20261224/orbitp3.dsk` and
`orbitp4.dsk`, launched with `RUN "ORBIT"`. Prior releases remain intact.
`release.json` records disk and gameplay hashes, byte sizes and save timing.

`build/orbital-all-20261224/` preserves original and intermediate source,
before/after builds, individual route reports, `long-standard/`,
`late-stress/`, `native-final/`, `memory-check.json`, `cases.csv` and
`combined-summary.json`. It records source/disk hashes and every timed frame.
Early failed build/harness artifacts are separate from the selected builds.

```sh
python3 tools/build_orbital_patrol.py --mode pmode3 --output build/all-new-pm3
python3 tools/build_orbital_patrol.py --mode pmode4 --output build/all-new-pm4
python3 tools/benchmark_orbital_campaign.py --build-root build/orbital-all-20261224 --output build/all-routes-new --laps 2 --frames 145
python3 tools/test_orbital_kernels.py --build build/all-new-pm3 --output build/all-native-new
python3 tools/test_orbital_text.py --reference build/orbital-all-20261224/before-pmode3 --build build/all-new-pm3 --output build/all-font-new
python3 tools/test_orbital_patrol.py --build build/all-new-pm3 --opening --output build/all-save-new
```
