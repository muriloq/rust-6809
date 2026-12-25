# Patrulha Orbital

A shooting game for a 64 KiB CoCo with Disk BASIC. Build it from the repository
root with `python3 tools/build_orbital_patrol.py --mode pmode3`, or choose a
mode from the table. Use `--output` to preserve an existing disk and its
records. Open `orbital-patrol.dsk` and enter `RUN "DEMO"` to load the
Wobblemode cover. Space or joystick fire advances to the score menu. Press
Space again to begin the first wave. `RUN "TITLE"` goes straight to the menu.
Use `--no-wobble-opening` to build a disk that starts at the menu by default.

The [PMODE 3/4 sprite blitter A/B report](BLITTER-BENCHMARKS.md) compares the
current specialized assembly renderer with the generic inline-assembly bitmap
API, including full-game timing and byte-exact framebuffer checks.

Build the alternate PMODE 3 palette with
`python3 tools/build_orbital_patrol.py --mode pmode3 --alternate-palette`.
The sky and hardware border are buff. The alternate build uses dedicated
[cyan, magenta, and orange sprite poses](assets/pmode3-alternate-sprites.json).
Each color identifies the same part as it moves, such as the dragon’s cyan
wings, orange body, and magenta horns and tail.
Preview these sprites with
`python3 tools/build_orbital_sprite_gallery.py --modes pmode3 --alternate-palette --output build/orbital-alt-sprites.html`.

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
pixel shape. The ship stays cyan in SG24 and blue in PMODE 3 and PMODE 4.

PMODE 4 uses the alternate black-and-white color set and writes these
high-bit-first pairs for composite video: `00` black, `01` orange, `10` blue,
and `11` white. In XRoar the matching settings are `-tv-input cmp-rb -ccr simple`.
On an NTSC CoCo 1/2, press Reset during the cover to reopen it and give the
hardware another chance to select the desired artifact phase. In XRoar Online,
use Soft Reset to return to the cover and use View → Input to choose between
Composite (red-blue) and Composite (blue-red).
Reset also returns to the score menu while “Press Space to Begin” is on screen.
The 256 × 192 picture has a black margin on each side. On a CoCo 1/2 the
MC6847 generates its own buff overscan around that picture.

| Key | Action |
|---|---|
| Enter | Confirm three initials after a record. |
| Left or Z | Move left. |
| Right or X | Move right. |
| Space | Advance from the cover or start or restart a game. |
| Down or C | Hold to raise the shield during a wave. |
| Joystick fire | Advance from the Wobblemode cover to the score menu. |
| Left in initials entry | Erase the last letter. |
| Q or Break | Return to BASIC. Break cancels initials entry. |

The ship moves two logical columns per game update in PMODE 3 and PMODE 4.

The ship moves one horizontal pixel per update while a direction is held.
Two opposing directions cancel. The two flight frames animate continuously.
During waves, the ship fires a silent volley every eight updates after the initial
entry delay. Each side cannon launches one projectile.
The ship still responds between waves.

Enemies enter one at a time, 18 gameplay updates apart, through wider
curves. Each wave starts with Spider and follows the order below, cycling
back to Spider after Dragon. Enemy sprites keep their size. With two enemies
in flight, the oldest despawns as the next enters. Each despawn costs ten
energy. Each new wave adds one enemy, including when the wave number wraps
from 18 to 1. Enemies fire one aimed projectile at a time. A hit costs 12
energy, and the chance to fire rises with the wave and lap. Holding the shield
blocks enemy projectiles and costs one energy on activation and one every
four updates. The ship explodes at zero energy. The HUD shows Earth below
the energy bar. The first medal comes after wave 10. The lap display wraps
to 00 after 99 and adds a medal every 100 laps. The `--test-medals` build
wraps and adds lap medals every ten laps.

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
Hits burst outward in red and yellow. Departing enemies shrink in blue along
the end of the route. Both use four animation frames while the game keeps ticking.

The optional cover places the cropped Wobblemode scene above semigraphics lettering.
The footer keeps the scene's video mode and uses blank cells on both sides
to keep the composite margins black. A black video page covers the loader
handoff, then the prepared title is selected at VSYNC. The menu keeps the
DAC connected across keyboard scans.

The score menu, Game Over and optional cover play four triangle-wave voices
from `mars-the-bringer-of-war-gustav-holst-mars.mid` by default. Violin I,
Violin II and Viola each have a voice. Violoncello and Contrabass share the
fourth, which plays the lowest active bass note. The arrangement keeps the
original pitches and plays at 1.25× the original tempo. It cuts passages of at least one second without a note
at or above middle C among those parts, keeping short rests and connective
notes. Use `--triangle-music`, `--wavetable-music`, or `--square-music`
to compare waveforms with the same arrangement and sample cadence.
The optional cover uses horizontal-sync waits between the DAC writes
and passes the oscillator phases and score cursors to the title.
Use `--pcm-music` to build the earlier sampled percussion version from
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
