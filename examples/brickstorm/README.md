# Brickstorm

Rust SG24 brick-breaker for a 64 KB NTSC CoCo 1/2, with a Disk BASIC disk and
local XRoar browser bundle. This remains a development build: sustained 30 Hz
play and physical hardware are not qualified.

Build: `python3 tools/build_brickstorm.py`. Output: `build/brickstorm`.
Insert `brstorm.dsk` and type `RUN "BRSTORM"`. Left/Right or Z/X moves, Space/fire
serves or releases, Q returns to BASIC, and held T cycles the eight color notes.
For the offline browser, run `python3 build/brickstorm/browser/serve.py` and open
`http://localhost:8000`. The bundled launcher selects the 64 KB CoCo before
XRoar initializes; the RAM option must apply to the CoCo configuration.
The controller helper is included because XRoar calls it before its main loop.
`python3 tools/test_brickstorm_browser.py --chromium /path/to/chromium` checks
the shipped launcher, 64 KB RAM, unmodified disk startup, ball geometry,
keyboard serving and return to BASIC. This test requires Playwright.

For [XRoar Online](https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos),
open a fresh page with Tandy CoCo (NTSC) and RS-DOS selected. Use **Drive 1 →
Insert** for `brstorm.dsk`, then type `RUN "BRSTORM"`. Loading takes about
22 seconds in the tested browser. Test that public page with
`python3 tools/test_brickstorm_browser.py --url 'https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos'`.
The browser check verifies that insertion alone keeps the CoCo timer running
and that `DIR` works before starting the game; online results are saved separately.

A stage-number screen precedes READY PLAYER ONE; a fresh fire press is required.
Starting a round with Space/fire plays D4–E4–C4–C3–G3 before the ball moves.
At 66 BPM the durations are 1–1–1–1–4 beats, about 7.27 seconds total.
The phrase uses a compact triangle oscillator and plays once per ready-to-play
transition; holding fire or releasing a sticky ball does not replay it.
The paddle has orange/red caps with a thin cyan center stripe, white highlights and a silver body
approximated with white/black dithering because SG24 has no gray. Black
separators divide the color regions. Rasterization and shading are mirrored
about the paddle center. L grows only the central body, keeping both endcaps
unchanged, from 48 to 80 physical pixels in centered 8-pixel width steps.
For testing, each new stage previews this expansion and shrinks back to 48
pixels during the stage banner. It does not activate L or run after losing a
life; normal play begins at the normal width.
Each input step moves the paddle two SG24 pixels (8 physical pixels), clamped
at the playfield edges. All eight brick colors/types are available from stage 1,
with their usual hit points and bonus chances.

Bonus bricks show eight differently colored scanlines. Contents are selected
before play from a separate deterministic loot stream and released on destruction.
Bonus glyphs collect on first contact with the paddle capsule, including top
and side contact. Collection checks the entire 12×10 glyph bounds and the
paddle movement during the step.
Bricks use a dense 14×12 array of kind/hit pairs, with a parallel bonus array.
Collisions query game state, never video memory or a tree.

Positions and velocities use integer Q8 fixed point. Motion uses integer LUTs
and cached Bresenham substeps. Hot cell indexing and rendering use narrow
integer/byte operations; contact products retain 32-bit precision. Regenerate
motion tables with `python3 tools/generate_brickstorm_tables.py`.
Ball speed starts at 4 physical pixels per update, rises by 0.25 every eight
stages and caps at 6 from stage 65. Slow reduces these speeds by 25%; paddle
impacts change direction while normalizing back to the current speed.

Rendering uses two 6,144-byte SG24 pages with separate dirty-rectangle histories,
brick byte templates, partial HUD updates and adaptive sprite repainting. The
ball is a symmetric hollow outline, 4×8 SG24 pixels (16×8 physical pixels).
The first and last scanlines light the middle two columns; the six
intervening scanlines light the outer columns. Black regions are opaque. Its
displayed position advances on a 4×4-physical-pixel grid anchored to the ready pose;
Q8 movement and swept collisions retain the existing speed and bounce angles.
Grid positions are clamped inside the walls. Its capsule collider has an
eight-pixel horizontal extent and a four-pixel vertical radius. Isolated paddle-tip pixels are omitted.
The default uses generated safe Rust sprite routines for the ball and common
paddle poses, with compact fallbacks while resizing or exiting. Regenerate with
`python3 tools/compile_brickstorm_sprites.py`. A separate safe borrowed-bitmap
API in `bitmap.rs` provides the tested MC6809 inline-assembly blitter for general
packed images, masks, strides and clipping.
A game-local field IRQ schedules presentation and restores its RAM trampoline
and PIA state on exit. No heap or third framebuffer is allocated.

Sound is monophonic: the most recently resolved impact replaces earlier events,
regardless of pitch. Precomputed triangle-based bell samples avoid runtime
synthesis and mixing for impacts. Impact DAC playback is bounded to 48 samples
and measured below 12 ms; complete audio handling also includes scoped PIA
setup/restoration. The round-start phrase uses a separate eight-step triangle
oscillator for about 7.27 seconds while the ball waits; the field IRQ stays active.

All 42 host unit tests and the public-API doctest pass. XRoar checks boot, video-memory writes, stable bottom
scanlines, input-driven BASIC return and IRQ/PIA restoration. Read
[SPRITE-BENCHMARKS.md](SPRITE-BENCHMARKS.md) for the earlier 4×4-ball comparisons.
The current 16×8-ball build samples about 20 updates/s in the eight-frame XRoar
free-flight check, using fixed eight-row clears for ball dirt in the blank lower
field ([integration record](benchmarks/2026-12-24-symmetric-expansion.json)). Crowded
resize/drop scenes have not been remeasured for this ball size.
The generic inline blitter passes 398 target cases,
including 16-bit widths/heights. Earlier optimizations are preserved in
[OPTIMIZATION-RESULTS.md](OPTIMIZATION-RESULTS.md).
