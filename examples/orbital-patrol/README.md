# Patrulha Orbital

A shooting game for a 64 KiB CoCo with Disk BASIC. Build it from the repository
root with `python3 tools/build_orbital_patrol.py --mode pmode3`, or choose a
mode from the table. Use `--output` to preserve an existing disk and its
records. Open `orbitp3.dsk` (PMODE 3) or `orbitp4.dsk` (PMODE 4) and enter
`RUN "ORBIT"` to load the
Wobblemode cover. Space or joystick fire advances to the score menu. Press
Space or joystick fire again to begin the first wave. Release the cover's
fire button before pressing it again. `RUN "TITLE"` goes straight to the menu.
Use `--no-wobble-opening` to build a disk that starts at the menu by default.
Panic source-location metadata is omitted by default so joystick support fits
the 64 KiB PM3/PM4 layout. [Joystick controls and validation](JOYSTICK-2026-12-24.md).

The [PMODE 3/4 sprite blitter A/B report](BLITTER-BENCHMARKS.md) compares the
current specialized assembly renderer with the generic inline-assembly bitmap
API, including full-game timing and byte-exact framebuffer checks.

The original cover, route drawing, sprite sheets and MIDI files are in
[assets/](assets/).

| Mode | Video | Sprite rows per source row |
|---|---|---:|
| `pmode3` | 128 × 192, four colors | 2 |
| `pmode4` | 256 × 192, composite artifact colors | 2 |
| `sg24-orig` | 64 × 192, 4×1 physical pixels | 1 |
| `sg24-double` | 64 × 192, 4×2 physical pixels | 2 |
| `sg24-triple` | 64 × 192, 4×3 physical pixels | 3 |
| `sg24-square` | 64 × 192, 4×4 physical pixels | 4 |

All SG24 builds use the native sprite width. The square build clips a few
source rows from the dragon to fit above the ship while keeping the 4×4
pixel shape. SG24 uses white/buff on black. The primary PMODE 3 palette
uses a blue background, a green planet rim, and yellow projectiles and shield.
Its enemy poses are in
[`assets/pmode3-enemies.json`](assets/pmode3-enemies.json).
The crab has green claws, yellow legs and face, and a red shell. The beetle
has red legs and yellow antenna tips around its green shell. The red scorpion
has yellow pincers and a green stinger. The green mantis has red forelegs
with yellow tips, and the green spider has yellow legs and a red face.
The wasp has red antenna tips and wing roots, yellow wings and abdomen,
and a green thorax. The red dragon has green wings and yellow horns and tail.
Build the alternate PMODE 3 palette with
`python3 tools/build_orbital_patrol.py --mode pmode3 --alternate-palette`.
The sky and hardware border are buff. The alternate build uses dedicated
[cyan, magenta, and orange sprite poses](assets/pmode3-alternate-sprites.json).
Each color identifies the same part as it moves, such as the dragon’s cyan
wings, orange body, and magenta horns and tail.
In PMODE 4, the crab has blue claws and a white face with an orange rim.
The beetle has a blue body and orange carapace. The scorpion and mantis have
orange bodies and blue pincers. The spider has a blue body and orange face.
The wasp has a blue thorax, white wings and orange abdomen. The dragon is
orange with white horns and tail.
PMODE 4 uses original redraws for all seven enemies in
[`assets/pmode4-enemies.json`](assets/pmode4-enemies.json). The grids use `.`
for black, `o` for orange, `b` for blue and `#` for white, at 16×16 cells
per pose or 32×32 for the dragon.
The PMODE 3 and PMODE 4 ship uses the 11 poses from
[`assets/ship-sheet.png`](assets/ship-sheet.png), scaled to a
16×16 art grid. Pose 6 is neutral. Holding left runs through poses 5 to 1
and holding right runs through poses 7 to 11. Releasing the control returns
the ship toward neutral. In PMODE 3 and PMODE 4 the ship moves two logical
columns per game update. The fuselage, metal panels and canopy use separate
inks. The primary PMODE 3 ship has a yellow fuselage, red panels and a blue
canopy with a yellow rim. The alternate palette uses orange, cyan and magenta.
PMODE 4 has a white fuselage, orange panels and a blue canopy in the default
artifact phase.
Disk BASIC reloads the ship poses, compact glyphs and Kaiju poses in `SHIP.BIN`
after score I/O. SG24 uses the original ship from the shared sprite collection.

Generate the preview gallery with `tools/build_orbital_sprite_gallery.py`.
`tools/export_orbital_monochrome.py` also exports opaque black-and-white PNGs,
animated GIFs, 1-bit masks and native sprite packs. The source artwork retains
its original colors; the packer and gallery accept `--original-colors` to
inspect those colors.

PMODE 4 uses the alternate black-and-white color set and writes these
high-bit-first pairs for composite video: `00` black, `01` orange, `10` blue,
and `11` white. In XRoar the matching settings are `-tv-input cmp-rb -ccr simple`.
On an NTSC CoCo 1/2 or in XRoar, press Reset on the cover or use Soft Reset
while “Press Space to Begin” is on screen. Each reset swaps blue and orange
for the PMODE 4 menu and gameplay. The cover restarts in Wobblemode and
carries the selected phase into the menu.
The 256 × 192 picture has a black margin on each side. On a CoCo 1/2 the
MC6847 generates its own buff overscan around that picture.

| Key | Action |
|---|---|
| Enter | Confirm three initials after a record. |
| Left or A | Move left. |
| Right or D | Move right. |
| Space | Advance from the cover or start or restart a game. |
| Down or S | Hold to raise the shield during a wave. |
| Joystick left/right | Move left/right on either CoCo joystick port, after pressing fire once. |
| Joystick Down or fire | Hold to raise the shield. Autofire remains automatic. |
| Joystick fire | Advance from the cover; start or restart a game at the score menu. |
| Left in initials entry | Erase the last letter. |
| Q or Break | Return to BASIC. Break cancels initials entry. |

Either joystick port activates after its first fire press, keeping unplugged
analog inputs from moving the ship. The middle of the horizontal range is a
deadzone. Keyboard movement takes priority, including opposing keyboard keys
canceling each other; keyboard and joystick shield controls remain available.

In XRoar, map **Keyboard: Cursors+Alt_L,Super_L** (`kjoy0`) to either joystick
port. Press **Left Alt** once to activate that port, then use Left/Right to
move and Down or Left Alt to shield. Fire can also start the game. For pure
keyboard play, set both joystick ports to **None** and use the keyboard arrows
or A/D with Down/S. The [earlier Down-key diagnosis](SHIELD-2026-12-24.md)
describes disks from before joystick support.

Two opposing directions cancel. The ship banks in the direction of travel.
During waves, the ship fires a silent volley every eight updates after the initial
entry delay. Each side cannon launches one projectile.
The ship still responds between waves.

In PMODE 3 and PMODE 4 a Kaiju appears before every tenth wave counted across
laps. The warning stays on screen for about three seconds. The 48×48 dragon
animates through three poses at the top of the playfield. It sweeps left and
right four logical columns at a time and fires whenever its previous shot
clears. It has 20 hit points. Defeating it awards 4,000 points times the current
lap, restores energy to 100, and awards one K-shaped medal. Each medal reduces
damage from regular enemy and Kaiju shots by one, from 12 to a minimum of one.
An explosion fills the dragon's area, then a
fanfare plays as the congratulations screen appears. The pending wave starts
after the five-second congratulations screen.

Enemies enter one at a time, 18 gameplay updates apart, through wider
curves. Each wave starts with Spider and follows the order below, cycling
back to Spider after Dragon. Enemy sprites keep their size. With two enemies
in flight, the oldest despawns as the next enters. Each despawn costs ten
energy. Each new wave adds one enemy, including when the wave number wraps
from 18 to 1. Enemies fire one aimed projectile at a time. Hits start at 12
damage, and the chance to fire rises with the wave and lap. Holding the shield
blocks enemy projectiles and costs one energy on activation and one every
four updates. The ship explodes at zero energy. The HUD shows Earth below
the energy bar. The lap display wraps to 00 after 99. In SG24, the first
medal comes after wave 10 and another is awarded every 100 laps. The
`--test-medals` build shortens the lap display cycle to ten laps.

| Enemy | Shots | Points |
|---|---:|---:|
| Spider | 1 | 300 |
| Wasp | 2 | 350 |
| Crab | 2 | 100 |
| Beetle | 3 | 150 |
| Mantis | 3 | 250 |
| Scorpion | 4 | 200 |
| Dragon | 5 | 400 |

Each enemy can fire one shot, and only while its firing point is in the upper
half of the screen. In PMODE 3 and 4 the projectile appears as a small dot.

Destroying an enemy earns points. A perfect wave adds 500 points. Surviving a
wave restores four energy for each enemy destroyed, up to 24 per wave and
100 total. The bonus counter and bar advance one point at a time with a
rising recharge tone. The new segment is yellow in PMODE 3 and SG24 and
white in PMODE 4.
Short rising DAC cues follow the remaining route of the lead enemy.
Destroying an enemy and letting one escape have distinct sound effects.
Hits burst outward in the sprite foreground color. Departing enemies shrink along
the end of the route. Both use four animation frames while the game keeps ticking.

The optional cover places the cropped Wobblemode scene above semigraphics lettering.
The footer keeps the scene's video mode and uses blank cells on both sides
to keep the composite margins black. A black video page covers the loader
handoff, then the prepared title is selected at VSYNC. The menu keeps the
DAC connected across keyboard scans.

The score menu, Game Over and optional cover loop the first 42 bars of
`Mars-The-Bringer-Of-War.mid`. The four tone voices play the highest active
note from the flute, strings and clarinet group, the horn and brass group,
and the pizzicato strings, plus the lowest active note from the tuba,
bassoon and trombone group. The pitched PCM timpani has priority at the
DAC for the duration of each strike. The tone phases keep advancing and
resume when the strike ends. The loop lasts 63 seconds at 1.25× the MIDI tempo.
Use `--triangle-music`, `--wavetable-music`, or `--square-music` to compare
tone waveforms with the same arrangement and sample cadence. Regenerate
the tracker and PCM lane with `python3 tools/convert_orbital_triangles.py`.
The optional cover uses horizontal-sync waits between the DAC writes
and passes the oscillator phases and score cursors to the title.
Use `--pcm-music` to build the earlier percussion-only version from
`mars-drumline.mid`.

The title and Game Over screens show the five best scores. Enter three initials
for a qualifying score. The graphics screen displays “Saving high score...”
while the disk write completes. Use a writable copy of the disk and enable
disk write-back in the emulator to retain records after closing it.
Menu lettering has one pixel between the ink of adjacent letters. The centered
`Enter to save` prompt stays in place while the three-initial field updates.

## Libraries demonstrated

- `coco-graphics` borrows the animation frames from the sprite example in their
  mode-specific packed formats and supplies the bitmap fonts. The flat background lets
  the renderer reuse packed word copies from the sprite benchmark. Both the
  byte-level collision check and the renderer use the same enemy frames.
  Packed glyph masks avoid per-pixel drawing during initials entry.
- `coco-video` owns both framebuffers and switches them at VSYNC. Each page has
  its own old sprite rectangles. The renderer erases them and redraws the
  current objects. Once the new frame is prepared, a VSYNC timeout retries the
  presentation with the same game state.
- `coco-runtime` scans the physical keyboard matrix and owns the PIA access.
  Its audio guard lends the DAC to a short PCM burst before restoring the mux.
  The separate record program uses its bounded `fs` and `io` APIs to update
  the older of two records in `SCORES.DAT`. Each record occupies a separate
  sector and can be checked independently. Disk BASIC invokes this program with
  ROM mapped, before gameplay and after a new record. While saving, the game
  parks the visible screen in the first video page, which BASIC and the reload
  gate leave reserved.

The game uses the banked DECB loader to use the upper RAM while reserving
12,288 bytes for video, 240 bytes for the ship's packed sprite cache and 1,792
bytes for the game's private stack. The runtime restores the ROM mapping and
the BASIC stack before returning to Disk BASIC. Both programs use fixed
buffers and require no heap.

The XRoar harness verifies staggered arrivals, movement during effects and
between waves, the centered prompt, initials entry, and persistent records.
It watches the visible page and the video selectors during the disk write and
reload. It reports gameplay and input timing at the NTSC slow CPU clock.
The field test also compares every scanline fetched by the VDG with the
visible framebuffer. This catches flashes from a partially written SAM page
address even when both framebuffers contain the correct pixels.

## Waves and tests

`tools/convert_orbital_routes.py` regenerates the sampled paths from ordered
anchors on the source drawing. Yellow marks entry and cyan marks the explosion
point. See [the wave overlay](generated/route-preview.png). The game reads
signed deltas from the packed paths and does no floating-point work per frame.

```sh
# The MIDI converter reuses the sibling EBDT checkout's Standard MIDI reader.
python3 tools/convert_orbital_music.py
python3 tools/convert_orbital_triangles.py
.tools/venv/bin/python tools/convert_orbital_opening.py
.tools/venv/bin/python tools/convert_orbital_routes.py
RUSTC="$PWD/.tools/bootstrap/bin/rustc" .tools/bootstrap/bin/cargo test --offline --manifest-path examples/orbital-patrol/Cargo.toml --lib
python3 tools/test_orbital_patrol.py --build build/orbital-patrol --output build/orbital-pmode3-validation
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-pmode4 --title-reset --output build/orbital-pmode4-validation
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-sg24-double --output build/orbital-sg24-validation
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-sg24-orig --output build/orbital-sg24-orig-validation
python3 tools/test_orbital_fields.py --build build/orbital-patrol-pmode4 --output build/orbital-field-validation --xroar /path/to/raster-tracing/xroar
python3 tools/test_orbital_opening.py --build build/orbital-patrol-pmode4 --input right-fire --warm-reset --output build/orbital-opening-validation
```

The [2026-12-24 glyph optimization follow-up](OPTIMIZATION-2026-12-24.md)
selects alignment once per glyph and saves eight linked bytes. Matched PM3/PM4
replays cover 476–580 updates per run, including refill and subsequent waves,
with byte-exact paired screens and 0.266–0.333% fewer full-loop cycles.

The [decimal formatting follow-up](OPTIMIZATION-DECIMAL-2026-12-24.md)
saves another 198–200 linked bytes and measures 1.221–1.439% fewer full-loop
cycles against that glyph baseline. It also documents the renamed
`orbitp3.dsk`/`orbitp4.dsk` releases and the `RUN "ORBIT"` entry point.

The [dirty-region follow-up](OPTIMIZATION-DIRTY-2026-12-24.md) separates
object groups while reusing the same history storage. It saves another
30 linked bytes and measures 4.107–4.611% fewer full-loop cycles on the
standard replays; held-left stress runs improve by 1.298–3.598%.

The [score-save loader update](SAVE-RELOAD-2026-12-24.md) replaces the full
post-save reload with a native load of the overwritten RAM prefix. In the
PM3 `RUN "ORBIT"` test, saving and returning to the menu takes about 15
seconds at normal emulator speed, down from about 50 seconds. The full
regression now covers saving after the opening as well as `RUN "TITLE"`.

The [batched text setup follow-up](OPTIMIZATION-TEXT-2026-12-24.md) sends a
whole string to the native renderer with one reusable glyph packet. Regular
releases save another 172 bytes in PM3 and 170 in PM4. Matched gameplay
replays measure 0.071–0.150% fewer full-loop cycles, with identical screens.

The [five-area campaign](OPTIMIZATION-ALL-2026-12-24.md) implements bounded
pitch math, partial score redraw/copy, four-sprite batches, adaptive dirty
clusters and compact/deduplicated glyph records. All 80 paired scenarios
match their reference screens and markers, with 3.746% fewer aggregate
full-loop cycles. Keeping all five costs 270 release bytes in PM3 and 268
in PM4; the report details RAM/stack costs and the expanded 18-route coverage.

The historical enemy-cap benchmark used the complete gameplay loop during 145 updates
of Wave 11 with the same movement and firing inputs. It reports full-run FPS
and separately measures the frames that reach each cap. The table predates the four aspect-ratio variants.

```sh
python3 tools/benchmark_orbital_patrol.py --build build/orbital-patrol-pmode4 --output build/orbital-cap-pmode4
```

| Mode | Cap 2 | Cap 3 | Cap 4 | Cap 5 |
|---|---:|---:|---:|---:|
| PMODE 3 | 15.68 FPS | 12.32 FPS | 11.51 FPS | 11.23 FPS |
| PMODE 4 | 15.32 FPS | 11.94 FPS | 11.15 FPS | 10.90 FPS |
| SG24 | 15.80 FPS | 12.63 FPS | 11.71 FPS | 11.49 FPS |
| SG24 native | 15.19 FPS | 12.52 FPS | 11.79 FPS | 11.79 FPS |

The native SG24 run reached four enemies with cap five. At cap two the 95th
percentile for saturated updates was about 83 ms in all four modes.
