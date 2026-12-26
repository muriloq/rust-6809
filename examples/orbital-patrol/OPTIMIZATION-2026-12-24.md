# Glyph alignment follow-up — 2026-12-24

`orbital_glyph` now selects its shift entry once per seven-row glyph. X holds
the selected entry in a fall-through shift ladder; each row jumps through X
and shares the same transparent OR draw code. Each phase occupies four bytes.
The repeated ink and row counter live on the stack.

The routine shrank from **77 to 69 linked bytes**. Both PM3 and PM4 game images
are **8 bytes smaller**. Static RAM use is unchanged. The verified maximum
stack use is still eight bytes including the return address; the optimized
routine uses six bytes internally, matching the earlier worst case.

This is a new follow-up to the closed 13-case campaign. Its baseline is the
working tree captured before this glyph change, including existing changes
to other rendering code. The only game source changed between the paired
builds is `src/lettering.S`.

## Kernel verification

`tools/test_orbital_glyph.py` calls the actual disk-loaded MC6809 routine in
XRoar and checks its result against packed-pixel semantics. Both versions
passed **1,536 cases each**: four phases, four inks, all 32 legal five-pixel
row masks appearing in every row, and three destination backgrounds.
Checks cover the whole 256-byte destination window, including gaps and
neighbours, preserved Y/U/S/DP, and the eight-byte stack bound.

Cycle means below use the same synthetic inputs in both versions. They are
kernel measurements, not full-game savings. Ink and background do not affect
these means. Timing excludes caller argument construction and the call itself.

| Phase | Before cycles | After cycles | Fewer cycles |
|---|---:|---:|---:|
| 0 | 476.8125 | 455.7500 | 4.42% |
| 1 | 707.3750 | 531.0000 | 24.93% |
| 2 | 919.1250 | 588.7500 | 35.95% |
| 3 | 958.9375 | 629.8750 | 34.31% |

## Matched full-game replays

Both builds use release `opt-level=s`, fat LTO, the specialized sprite blitter,
triangle menu music, `blitter-ab` measurement hooks, no Wobblemode opening,
and omitted panic-location metadata. XRoar runs MC6809 at fixed SAM slow
speed; a single-step NOP verifies two CPU cycles before each run.

The workload starts in Wave 11 through the real refill transition, with the
same frame-indexed held Space and alternating Z/X inputs. Only the initial
wave and selected enemy cap are set through the debugger. The campaign
allows refill, subsequent waves and death; it does not replenish energy or
change gameplay logic. Each run stops at 580 updates or the first terminal
screen. Cap-two runs naturally reached initials entry after 476 updates.
All runs covered Waves 11 and 12 (zero-based marker values 10 and 11).

| Mode | Cap | Compared updates | Updates at cap | Audio-active updates | Fewer render cycles | Fewer full-loop cycles |
|---|---:|---:|---:|---:|---:|---:|
| PM3 | 2 | 476 | 250 | 158 | 0.685% | 0.281% |
| PM3 | 5 | 580 | 35 | 185 | 0.493% | 0.266% |
| PM4 | 2 | 476 | 249 | 158 | 0.687% | 0.328% |
| PM4 | 5 | 580 | 34 | 185 | 0.495% | 0.333% |

The four pairs compare **2,112 presented framebuffers and normalized marker
snapshots**, or 4,224 measured updates across both versions. Every framebuffer
byte and normalized marker matches its partner. Address fields and the
drawing/presented hook byte are normalized, as in the existing blitter
benchmark. A visible-page write watchpoint during drawing and the private
stack/cache guard passed throughout.

Simulation/audio cycles are identical before and after in every pair.
Synchronization/copy time can rise or fall because faster drawing changes
the wait for the next field; total-loop timing includes that wait. Thus the
glyph's larger kernel savings produce a small full-game reduction in these
workloads. These measurements do not reuse the earlier `draw43`/`draw72`
instruction-share samples.

The existing full PM3 and PM4 gameplay regression tests also passed, including
VSYNC timeout retry, effects, recharge, menu music, initials, disk write-back,
score reload and record recovery. PM4 additionally passed warm reset. All
16 host Rust tests passed.

## Reproduction and artifacts

Build the before/after source snapshots with matching flags, using output
names `before-pmode3`, `after-pmode3`, `before-pmode4`, `after-pmode4`:

```sh
python3 tools/build_orbital_patrol.py --mode pmode3 --benchmark-blitter --no-wobble-opening --output build/orbital-glyph-20261224/after-pmode3
python3 tools/build_orbital_patrol.py --mode pmode4 --benchmark-blitter --no-wobble-opening --output build/orbital-glyph-20261224/after-pmode4
python3 tools/test_orbital_glyph.py --build build/orbital-glyph-20261224/after-pmode3 --output build/orbital-glyph-20261224/check-new
python3 tools/benchmark_orbital_glyph.py --build-root build/orbital-glyph-20261224 --output build/orbital-glyph-20261224/replay-new --frames 580
```

Preserved local artifacts under `build/orbital-glyph-20261224/`:

- `lettering-before.S`: exact original assembly source.
- `before-pmode3/`, `after-pmode3/`, `before-pmode4/`, `after-pmode4/`:
  disks, manifests, maps, generated assembly and build logs.
- `check-before-live/summary.json`, `check-after-live/summary.json`: kernel checks.
- `replay-final/summary.json`: paired per-update cycle samples, source/disk
  hashes, framebuffer/state hashes and wave/refill/audio/saturation subgroups.
- `game-pmode3/summary.json`, `game-pmode4/summary.json`: full regression results.

The replay helper also fixes startup synchronization: it waits for the
all-RAM game entry rather than an overlay with the same `_start` address,
prepares both title pages and holds Space until gameplay starts. Existing
blitter comparisons retain their default single-wave requirement; the new
glyph runner opts into lifecycle transitions.

## Remaining scope

This campaign extends coverage to longer PM3/PM4 gameplay, saturated enemy
caps, simulation/audio intervals, refill and a terminal screen. It is still
one input policy and two routes, with only 34–35 fully saturated cap-five
updates per mode. It does not establish exhaustive gameplay performance,
all routes or SG24 qualification.

HUD decimal formatting, smaller dirty regions, text packet setup and copies
remain candidates. No optimization of those paths is included here.
