# Dirty-region follow-up — 2026-12-24

The renderer now keeps the first enemy/effect rectangle separate from the
rectangle enclosing the remaining objects. It no longer clears the empty
space between those two groups. Overlap detection checks both groups before
choosing an opaque or transparent blit, so a gap between groups also avoids
some unnecessary overlay work.

The two player-shot clear rectangles are merged to free the extra history
slot. Both bolts share a firing cycle, and the merged rectangle covers both
old bolts. It may clear a few extra bytes between them, offset by reducing
object clearing and eliminating a separate projectile clear call.

On a screen transition, the existing full-screen clear already erases all
old objects. The renderer now skips the redundant old-history clears rather
than resetting histories and passing empty rectangles through the clear
wrapper. New histories are recorded while drawing the new screen.

## Bytes and memory

Both PM3 and PM4 measurement builds are **30 linked bytes smaller** than the
decimal-optimized baseline. PM3 shrinks from 43947 to 43917 loaded bytes;
PM4 shrinks from 43995 to 43965.

Each page still stores **six four-byte rectangle histories**: ship, merged
player shots, enemy shot, shield and two object groups. Their allocation is
unchanged at 24 bytes per page, or 48 bytes across both pages. No new heap,
static scratch RAM or framebuffer allocation is introduced. DP and BSS
sizes remain unchanged. Disassembly verifies the same **701-byte fixed main
stack frame** in both modes; this is not a measurement of the peak across
all nested calls. Existing stack/cache guards pass throughout all replays
and gameplay regressions.

The initial two-group candidate added 18 linked bytes. Inlining the bounds
union reduced that cost to six bytes. Skipping redundant transition clears
produced the selected net reduction of 30 bytes. The early candidate and
its 145-update PM3 probes are archived separately from the final results.

## Matched full-game measurements

Before and after use release `opt-level=s`, fat LTO, specialized blitters,
triangle music, `blitter-ab` hooks, no opening and omitted panic-location
metadata. The baseline already contains the rectangle kernel, glyph and
decimal improvements. Only `src/coco.rs` changes between builds.

The standard workload starts in Wave 11 through the real refill transition,
holds fire and alternates Z/X every 18 updates. It follows the game through
refill and the next wave, stopping at the first terminal screen or 580
updates. CPU cycles are measured in fixed SAM slow mode with a calibrated
two-cycle NOP.

| Mode | Cap | Paired updates | Fewer render cycles | Fewer full-loop cycles |
|---|---:|---:|---:|---:|
| PM3 | 2 | 476 | 7.560% | 4.372% |
| PM3 | 5 | 580 | 6.594% | 4.229% |
| PM4 | 2 | 476 | 7.362% | 4.611% |
| PM4 | 5 | 580 | 6.503% | 4.107% |

Additional cap-five runs hold left continuously, using the same binaries
and otherwise unchanged start conditions. These exercise a different
trajectory, with PM3 reaching cap five on 154 updates rather than 35 in
the standard replay.

| Mode | Paired updates | Updates at cap five | Fewer render cycles | Fewer full-loop cycles |
|---|---:|---:|---:|---:|
| PM3, held left | 447 | 154 | 1.888% | 1.298% |
| PM4, held left | 429 | 23 | 5.724% | 3.598% |

All **2,988 paired framebuffers and normalized marker snapshots match**:
5,976 measured updates across the two versions. Visible-page write
watchpoints and stack/cache guards pass throughout. Simulation/audio means
change by less than 0.003%; full-loop measurements include simulation,
audio, rendering, page copying and synchronization waits.

The lower held-left gain demonstrates workload dependence. These results
do not establish performance for every route, lap, input sequence or video
mode. SG24 square received a functional regression test, not a paired speed
campaign. Text setup and copy reduction remain optimization candidates.

## Qualification and releases

- All 17 existing Rust host tests pass.
- Measured PM3/PM4 builds pass complete gameplay regressions, including
  movement, shots, shield/effects, refill, VSYNC timeout/retry, initials,
  disk write-back, reload and invalid-record fallback. PM4 includes warm reset.
- SG24 square passes the same complete gameplay regression, covering the
  shared region logic with tall/clipped sprite geometry.
- Exact new PM3/PM4 release builds pass their full gameplay regressions.
- Their `RUN "ORBIT"` paths pass opening/title handoff with Space in PM3,
  and right-joystick fire plus warm reset in PM4.

Releases retain the opening and panic metadata. Their game payloads are
44737 bytes (PM3) and 44785 bytes (PM4), also 30 fewer bytes than the
previous releases. The distribution names and command remain:

```text
orbitp3.dsk
orbitp4.dsk
RUN "ORBIT"
```

The new release directory is `build/orbit-release-dirty-20261224/`.
The prior `build/orbit-release-20261224/` is preserved. Both previous
distribution disks contained empty score records at packaging time.

## Evidence and reproduction

`build/orbital-dirty-20261224/` preserves before/after builds, original and
intermediate `coco.rs` snapshots, `replay-final/summary.json`,
`stress-left/summary.json`, the exact `stress_left.py` input adapter,
`memory-check.json` and measured-build gameplay reports. Source/disk hashes,
per-update cycle samples and paired framebuffer/state hashes are recorded.

The release directory contains PM3/PM4 build details, `verify-pmode3/`,
`verify-pmode4/`, `opening-pmode3/`, `opening-pmode4/`, the two final disks
and `release.json` with their SHA256 values.

```sh
python3 tools/build_orbital_patrol.py --mode pmode3 --output build/new-dirty-pm3
python3 tools/build_orbital_patrol.py --mode pmode4 --output build/new-dirty-pm4
python3 tools/benchmark_orbital_glyph.py --build-root build/orbital-dirty-20261224 --output build/new-dirty-replay --frames 580
```
