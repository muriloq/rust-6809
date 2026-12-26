# Decimal formatting and ORBIT packaging — 2026-12-24

PMODE 3 builds now produce **`orbitp3.dsk`** and PMODE 4 builds produce
**`orbitp4.dsk`**. Start either with **`RUN "ORBIT"`**. `ORBIT.BAS` contains
the full loader, including the existing opening; `TITLE.BAS` remains the
direct menu shortcut. Manifests record `disk_filename` and `entry_point`.
The tooling reads those fields and can still locate archived disks with
their original filenames and BASIC programs.

## Decimal optimization

The formatter previously calculated 32-bit quotient/remainder for each
digit. The new native `orbital_decimal` kernel subtracts six 24-bit decimal
places and emits the requested trailing digits with leading zeroes.
All game values fit 0–999999; supported field widths are 0–6. The private
Rust wrapper checks that contract in debug builds and constructs a six-byte
packet. Only the local packet's number is consumed by the kernel.

The first pure Rust subtraction candidate passed exhaustive host checks
but increased the linked game by 78 bytes. It was not selected. The native
version reduces the linked measurement build by **198 bytes in PM3** and
**200 bytes in PM4**, relative to the already optimized glyph version.
It adds no static scratch RAM. Its verified stack bound is **11 bytes
including the return address**, plus the caller's packet and normal Rust
frame; no claim of an unchanged whole-call stack peak is made. The existing
game stack/cache guards pass throughout the replay and regression tests.

## Matched full-game measurements

The before/after builds use the same packaging and configuration: release
`opt-level=s`, fat LTO, specialized blitter, triangle music, `blitter-ab`, no
opening and omitted panic-location metadata. The baseline already contains
the glyph optimization. Decimal source, its module wiring and native kernel
are the only game changes between each pair.

The same calibrated MC6809/SAM slow-speed workload starts in Wave 11,
holds fire and alternates Z/X by update number. It permits refill and the
following wave, stopping at the first terminal screen or 580 updates.

| Mode | Cap | Compared updates | Fewer render cycles | Fewer full-loop cycles | Linked game bytes before → after |
|---|---:|---:|---:|---:|---:|
| PM3 | 2 | 476 | 2.402% | 1.267% | 44145 → 43947 |
| PM3 | 5 | 580 | 2.511% | 1.434% | 44145 → 43947 |
| PM4 | 2 | 476 | 2.411% | 1.221% | 44195 → 43995 |
| PM4 | 5 | 580 | 2.522% | 1.439% | 44195 → 43995 |

All **2,112 paired framebuffers and normalized marker snapshots match**,
covering 4,224 measured updates across the two versions. All visible-page
watchpoints and stack/cache guards pass. Simulation/audio cycle means rise
by only 0.0021–0.0024% after code relocation; synchronization wait increases
by 0.54–0.88%. Full-loop timing includes both effects and still improves.

These are measurements of the full workload, not predictions based on
instruction shares. They retain the earlier campaign's coverage limits:
one input policy, Waves 11–12, and only 34–35 cap-five saturated updates
per mode. Dirty-region size and text setup/copy reduction remain open.

## Correctness and release qualification

- All **17 Rust host tests** pass. The decimal test exhaustively compares
  every value 0–999999 with the former quotient/remainder semantics at
  field widths 0, 2, 3, 5 and 6: five million guarded comparisons.
- The actual disk-loaded native kernel passes **2,821 MC6809 cases**:
  403 decimal-boundary/random values at all seven widths 0–6. This checks
  output guards, packet remainder, X/Y/U/S/DP, interrupt masks and the
  11-byte native stack bound. Sampled kernel costs range from 542 to
  3752 cycles; these exclude packet construction and the call instruction.
- Both measured builds pass the existing complete gameplay regressions,
  including effects, recharge, VSYNC retry, initials, disk write-back,
  reload and invalid-record fallback; PM4 includes warm reset.
- The exact final release builds also pass those regressions. Their
  `RUN "ORBIT"` opening paths pass Space handoff in PM3 and right-joystick
  fire plus warm reset in PM4.

The distributed releases retain the opening and panic-location metadata;
their game payloads are **44767 bytes (PM3)** and **44815 bytes (PM4)**.
Performance percentages above refer to the matched measurement builds.

## Artifacts and reproduction

Release files:

- `build/orbit-release-20261224/orbitp3.dsk`
- `build/orbit-release-20261224/orbitp4.dsk`
- Build details under `build/orbit-release-20261224/pmode3/` and `pmode4/`.
- Release tests under `verify-pmode3/`, `verify-pmode4/`,
  `opening-pmode3/`, `opening-pmode4/` in that same release directory.

Optimization evidence is preserved under `build/orbital-decimal-20261224/`:
before/after builds, original `coco.rs`/`lib.rs`/`lettering.S`, the unselected
Rust candidate, `kernel-pmode3/summary.json`, measured-build regression
reports and `replay-final/summary.json`. The replay report contains every
timed update, disk/source hashes, paired screen/state hashes and separate
wave/refill/audio-active/saturated groups.

```sh
python3 tools/build_orbital_patrol.py --mode pmode3 --output build/new-pm3
python3 tools/build_orbital_patrol.py --mode pmode4 --output build/new-pm4
python3 tools/test_orbital_decimal.py --build build/new-pm3 --output build/new-decimal-check
python3 tools/benchmark_orbital_glyph.py --build-root build/orbital-decimal-20261224 --output build/new-decimal-replay --frames 580
```

The replay runner retains its historical filename but supports both glyph
and decimal changes. Historical before/after glyph measurements remain in
the separate glyph report and original artifact directory.
