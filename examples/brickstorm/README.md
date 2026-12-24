# Brickstorm

Rust SG24 brick-breaker for a 64 KB NTSC CoCo 1/2, with a Disk BASIC disk and
local XRoar browser bundle. This remains a development build: sustained 30 Hz
play and physical hardware are not qualified.

Build: `python3 tools/build_brickstorm.py`. Output: `build/brickstorm`.
Insert `brstorm.dsk` and type `RUN "BRSTORM"`. Space or joystick fire leaves the
opening. The right joystick, Left/Right or Z/X moves; Space/fire serves or
releases, Q returns to BASIC, and held T cycles the eight color notes.
The right joystick activates on its first fire press so an unplugged analog
input cannot move the keyboard-controlled paddle. Its center dead zone spans
24 through 39 on the 0–63 axis. Keyboard directions take priority; opposing
keys cancel. DAC, multiplexer and PIA state are restored after every probe.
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

The opening uses the complete supplied `examples/sprites/brickstorm.webp`
in full-frame Wobblemode. The 193-row bitmap loads at `$0FE0`; a small separate
kernel at `$2800` alternates HS delays of 68 and 71, displaying rows 0–191 and
1–192 in successive NTSC fields. It runs after the game payload is staged and
before game startup, reusing framebuffer RAM without increasing resident game
storage. Space/either fire button requires a fresh press; DAC and input
controls are restored before entering Rust.
Regenerate the asset with `../ebdt/.venv/bin/python tools/convert_brickstorm_opening.py`.
This uses the existing local EBDT converter and its MC6847 character ROM.

Opening audio follows the supplied 128-row *Sunrise* tracker pattern in
`assets/sunrise-pattern.json`: six ticks per row at 50 Hz, about 15.36 seconds.
Three independent AY-style square tone channels play the pedal, fanfare and
harmony using the supplied four-bit instrument/column volumes. Channel C brass
uses the suggested one-period detune. Timpani and cymbal definitions render
to a separate PCM voice:
timpani noise lasts two ticks with the supplied pitch drop and decay, while
the cymbal loops its last specified envelope tick through the final hold.
The four sources mix with headroom at about 2.97 kHz and finish silently.
Regenerate with `python3 tools/convert_brickstorm_tracker.py` and check the
transcription with `python3 tools/test_brickstorm_tracker.py`.
`python3 tools/test_brickstorm_opening.py` checks every channel, volume change,
PCM attack and field interval through the entire pattern in native XRoar.
The previous MIDI conversion utility remains available separately.

Leaving the cover selects a separate black SG4 page at `$4A00`, inside the
reserved game cache area. BASIC EXEC and game initialization keep it visible until both SG24 pages are ready,
eliminating the BASIC text flash. Q still returns normally to BASIC.

This test build starts with three attached balls. Ball contacts use integer
circle tests, a quantized normal from the existing LUT, normal impulse exchange
and overlap separation. Attached balls are excluded; receding pairs do not
bounce again. A post-quantization check prevents a grazing impact from leaving
the pair approaching again; unresolved direction rounding uses the incoming
directions ordered to separate. The regression checks eight later movements.
Contact positions narrow to Q4 and velocities remain Q8. A shared
16-bit direction lookup keeps all balls at the stage speed cap. The normal
byte-aligned paddle pose retains compiled stores; expanded poses and other
alignments use the compact renderer to leave room for collision code.
Soft reset is checked on XRoar Online during the cover, gameplay and launch sound;
the test requires BASIC execution, a working `DIR`, and an advancing timer
afterward.
The game installs a ROM-visible warm-reset callback that restores the BASIC
IRQ and reset vectors before chaining to Disk BASIC; Q disarms it normally.
Run it with `python3 tools/test_brickstorm_reset.py` using Playwright.
The native physics acceptance can be built with `--features physics-check`
and checked using `python3 tools/test_brickstorm_physics.py`.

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
Every stage starts at the normal 48-pixel width; expansion requires the L bonus.
Each input step moves the paddle two SG24 pixels (8 physical pixels), clamped
at the playfield edges. All eight brick colors/types are available from stage 1,
with their original bonus chances. Resistance is the original value divided
by two, rounded down, with a minimum of one: `[1,1,1,1,1,1,2,2]`.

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
ball is rounded white, 4×12 SG24 pixels (16×12 physical pixels): `.##.` on
the first and last scanline, `####` on the ten interior scanlines. Its
displayed position advances on a 4×4-physical-pixel grid anchored to the ready pose;
Q8 movement and swept collisions retain the existing speed and bounce angles.
The blue walls retain their original occupancy pattern.
Grid positions are clamped inside the walls. Its swept circular collider has an eight-pixel radius; the paddle contact
normal LUT includes the combined fourteen-pixel radius. Isolated paddle-tip pixels are omitted.
The default uses generated safe Rust sprite routines for the ball and common
byte-aligned paddle poses (normal and fully expanded), with compact fallbacks
for other alignments, resizing and clipped exits. Regenerate with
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
