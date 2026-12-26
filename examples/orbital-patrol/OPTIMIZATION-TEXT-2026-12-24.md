# Batched text setup — 2026-12-24

PM3/PM4 text painting now passes one nine-byte packet per string into
`orbital_text`. The native routine measures centered strings, looks up each
glyph with the MC6809's byte multiply, and reuses one six-byte glyph packet.
The existing `orbital_glyph` row renderer is unchanged.

This removes the Rust per-character loop, repeated packet construction and
the Rust iterator used to measure centered labels. Centered strings still
require a measurement pass followed by a drawing pass; no glyph cache,
temporary string array or heap allocation is added.

The glyph records now have an explicit C layout, with width before the
fourteen row-mask bytes. Their logical widths, row masks, fallback mapping,
one-pixel spacing, four-pixel blank advance, centering and clipping behavior
are unchanged. Font records and the lookup table retain the same total size.

## Linked bytes and stack

| Configuration | PM3 before → after | PM4 before → after |
|---|---:|---:|
| Matched measurement builds | 43917 → 43757 (**160 fewer**) | 43965 → 43807 (**158 fewer**) |
| Regular release, opening and panic metadata retained | 44737 → 44565 (**172 fewer**) | 44785 → 44615 (**170 fewer**) |

The Rust paint wrapper's fixed local stack allocation falls from 30 to
18 bytes in both modes. The native string routine, including its nested
glyph call and return addresses, passes a **22-byte stack-bound check**.
Those facts do not establish a lower peak for the complete nested call
chain. The main function's fixed 701-byte allocation and DP/BSS sizes remain
unchanged; private stack/cache guards pass throughout gameplay. There is
no additional static scratch RAM or heap use.

SG24 uses its existing separate font path. A fresh SG24 square build has
the same 41199-byte game payload and a byte-identical executable.

## Correctness

`tools/test_orbital_text.py` extracts the actual font table from the preceding
build and uses its widths/masks as an independent packed-pixel oracle.
The new C-layout tables are checked against the normalized original data.

The disk-loaded native routine passes **5,856 cases** covering all 256 input
byte values, four colors and alignments, centered strings, blanks, empty
strings, mixed case, punctuation, unsupported-character fallback, long
strings, right-edge clipping and deterministic random inputs. Checks also
cover untouched pixels/gaps, source preservation, packet metadata,
X/Y/U/S/DP, interrupt masks and the native stack bound.

All 17 existing host Rust tests pass. Measured PM3/PM4 builds pass their
complete gameplay regressions, including HUD/initials rendering and saving.

## Matched full-game cycles

Both versions use release `opt-level=s`, fat LTO, specialized sprite blitters,
triangle music, `blitter-ab` hooks, no opening and omitted panic-location
metadata. The baseline already includes the glyph, decimal, dirty-region
and save-loader changes. Only `lettering.rs` and `lettering.S` change in
the game source between each pair.

The calibrated SAM slow-speed replay starts in Wave 11 through a real
refill transition, holds fire and alternates Z/X every 18 updates. It runs
until the first terminal screen or 580 updates, allowing refill and the
following wave.

| Mode | Enemy cap | Paired updates | Fewer render cycles | Fewer full-loop cycles |
|---|---:|---:|---:|---:|
| PM3 | 2 | 476 | 0.521% | 0.149% |
| PM3 | 5 | 580 | 0.365% | 0.071% |
| PM4 | 2 | 476 | 0.522% | 0.150% |
| PM4 | 5 | 580 | 0.366% | 0.106% |

All **2,112 paired framebuffers and normalized marker snapshots match**,
or 4,224 measured updates across both versions. Visible-page watchpoints
and stack/cache guards pass. Simulation/audio cycles are identical in
every pair. Synchronization/copy mean cycles rise by 0.89–1.19% because
faster drawing changes the wait for the next field; full-loop timing
includes that wait.

The primary gain is linked bytes. These workloads redraw text only on
selected HUD/state changes, so their average full-game speed improvement
is small. The measurements cover one input policy and Waves 11–12, not
all routes, later laps or exhaustive gameplay.

## Release qualification

Both exact regular release disks pass `RUN "ORBIT"` through opening,
gameplay, initials, score save, returned menu, a new game, quit/reopen and
redundant-record recovery. PM4 additionally passes warm reset. PM3 passes
the write-protected-disk fallback, including starting a new game afterward.
Upper game RAM remains byte-identical across the score overlay and
prefix-only restore. Normal save/return remains about 15 seconds of native
XRoar emulated time.

Updated disks are `build/orbit-release-text-20261224/orbitp3.dsk` and
`orbitp4.dsk`, launched with `RUN "ORBIT"`. Earlier release directories
remain intact. `release.json` records disk/payload hashes and save timing.

## Evidence and reproduction

`build/orbital-text-20261224/` preserves before/after measurement builds,
the original `lettering.rs`/`lettering.S`, the extracted original font table,
`text-kernel-pmode3/summary.json`, `replay-final/summary.json`,
`memory-check.json` and gameplay reports. The PM3 after-build was promoted
from the initially tested `batch-pmode3` artifact without recompiling it.

```sh
python3 tools/build_orbital_patrol.py --mode pmode3 --output build/new-text-pm3
python3 tools/build_orbital_patrol.py --mode pmode4 --output build/new-text-pm4
python3 tools/test_orbital_text.py --reference build/orbital-text-20261224/before-pmode3 --build build/new-text-pm3 --output build/new-text-kernel
python3 tools/benchmark_orbital_glyph.py --build-root build/orbital-text-20261224 --output build/new-text-replay --frames 580
python3 tools/test_orbital_patrol.py --build build/new-text-pm3 --opening --output build/new-text-save
```
