# Brickstorm

Development implementation of the approved SG24 game plan. Build with
`python3 tools/build_brickstorm.py`; run host tests with the bootstrap Cargo,
RUSTC and RUSTDOC under `.tools/bootstrap/bin`. Output: `build/brickstorm`.

The disk uses the existing 64 KB all-RAM loader. `RUN "TEST"` starts the game.
Left/Right or Z/X moves; Space/fire serves or releases; Q returns to BASIC;
hold T for the eight-note test. A new press is required after a life or level.
Browser instructions are in `build/brickstorm/browser/index.html`.

Implemented: fixed-point engine, resistance/scoring, independent layout and
loot PRNG state, 32 masks, five pickups, timers, multiball, smooth width changes,
ready/game-over/gate lifecycle, SG24 rendering with per-page dirty rectangles,
scoped DAC access and a bounded bell mixer. No heap or third framebuffer.

Acceptance is incomplete. Do not describe this development build as a finished
30 Hz release. See generated verification reports. Outstanding work includes:

- Optimize and measure full-game worst-case frame time, stack and RAM high water.
- Expand collision tests to the full approved matrix; correct seam/contact
  behavior where multiple normals must be resolved simultaneously.
- Measure and calibrate DAC sample timing to guarantee the 12 ms budget and
  correct pitch; verify output and simultaneous pitches audibly.
- Verify actual joystick-fire input and all keyboard bindings in the emulator.
- Capture pickup/exit scenes and verify the offline browser across viewports.
- Improve HUD layout for large level numbers, multiball attachment offsets,
  and SG24 shared-color-pair priority when objects overlap.

Host generation tests cover levels 1 through 10,000 and large level numbers.
Physical hardware remains unverified.

The current XRoar integration run boots the packaged disk, verifies initial
video page agreement, captures `ready.ppm`, advances ready/play frames, and
returns successfully through Q. Sixteen host tests pass, including comparisons
of alternating dirty pages with a fresh full render across 240 lifecycle ticks.

Rendering keeps independent previous object bounds, brick revisions, HUD and
phase state for each of the two existing 6,144-byte pages. It restores complete
SG24 bytes in old/new object rectangles, damaged brick slots and changed HUD,
label or gate regions. No full-screen copy or third framebuffer is used. An
unchanged page skips rendering. Blank playfield rectangles and capsule paddle
scanlines use byte spans; radius-six extents are a constant table.

`src/motion.rs` contains generated 32-direction first-quadrant velocities for
nine stage speeds and their slow variants, plus radius-eight capsule-contact
normals. Signs and swapped axes cover all quadrants; minimum velocity components
prevent axis-aligned trajectories. Regenerate with
`python3 tools/generate_brickstorm_tables.py`. Float arithmetic is confined to
the host generator and tests. Ordinary reflections preserve velocity magnitude;
launches, speed changes and paddle responses select table velocities. Movement
increments are calculated once per ball and refreshed only after reflection.
Brick collision broad phase visits only nearby cells, and paddle interpolation
runs only within its possible contact band.

Latest packaged-disk measurements (slow 6809 cycles):

| Sample | Cycles |
| --- | ---: |
| Ready frame | 35,005 |
| Ready-to-play second-page transition | 194,141 |
| Steady play, maximum of eight sampled frames | 119,493 |
| Typical steady simulation | 50,249–50,668 |
| Typical steady rendering/audio | 43,547–45,397 |

The previous implementation measured 43–61 million cycles around ready/launch.
Those older samples included transitions; the new report distinguishes them
from steady play. Despite the improvement, the approximately 29,830-cycle 30 Hz
budget is still exceeded. Worst-case three-ball/four-drop performance, collision
audio and browser acceptance remain unqualified. See
`build/brickstorm/emulator-verification.json` for samples tied to the disk hash.

Display fixes (2026-12-23): ball sprites occupy exactly one SG24 column and four
scanlines at every subpixel phase; the isolated pixel at each paddle tip is
removed. A 30-tick STAGE number screen now precedes each ready screen and ignores
held launch input. Initialization and restart use separate non-inlined helpers:
this reduces `coco_main`'s local stack frame from 548 to 155 bytes and simulation's
from 769 to 490 bytes, protecting the second video's final scanlines. Emulator
watchpoints verify no simulation writes anywhere in the two video pages, no
renderer writes to the displayed page, and stable last-four-line bytes in both
pages across stage, ready and sampled play frames. All 19 host tests pass.

Bricks occupy a dense 14-column by 12-row matrix flattened into `[Brick; 168]`
(336 bytes of kind and remaining-hit pairs). Collisions query those cells, never
video memory or a tree. Ball positions and velocities are signed 32-bit fixed
point with eight fractional bits (256 units per physical pixel). Other gameplay
values use integers. Target gameplay has no floating-point dependency; host
lookup-table generation and reference tests use floating point.

Cached Bresenham movement (2026-12-23): the velocity LUT was already `i16`.
The engine now caches a compact per-ball plan, rebuilt only when velocity or
substep count changes. Signed 16-bit quotient/remainder preparation produces
substeps using additions, comparisons and small error accumulators. Each
collision-free tick sums exactly to the requested Q8 velocity instead of losing
remainders through repeated truncation. Wall/brick/paddle changes invalidate the
plan before the next substep. Paddle interpolation is shared by all balls and
brick broad-phase calculations are skipped outside the brick band's radius.
The cache avoids storing expanded paths for every direction and speed.

All 21 host tests pass, including exhaustive stepper prefix/end-point checks
for signed components -1536 through +1536 and three through six substeps.
The packaged-disk benchmark's maximum steady-play sample is 89,630 cycles,
down from 119,498 (25.0 percent fewer cycles). Emulator video-write guards,
stable bottom scanlines and BASIC return pass. This sampled scenario still
exceeds the 30 Hz budget; worst-case performance remains unqualified.

See [BENCHMARK.md](BENCHMARK.md) for the calibrated seven-scenario full-game
profile and ranked optimization opportunities. It corrects an important tooling
issue: LLVM merged the old empty timing hooks, invalidating their phase splits.
The hooks now use distinct volatile stores and the profiler asserts distinct
addresses. Use that report rather than historical phase attributions above.
The benchmark feature and fixtures are excluded from the normal playable disk.
