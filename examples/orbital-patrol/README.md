# Patrulha Orbital

A shooting game for a 64 KiB CoCo with Disk BASIC. Build it from the repository
root with `python3 tools/build_orbital_patrol.py --mode pmode3`, or choose
`--mode pmode4`, `--mode sg24`, or `--mode sg24-native`. Use `--output` to build a fresh disk in a
different directory while preserving an existing disk and its records.
Open the resulting `orbital-patrol.dsk` and enter `RUN "DEMO"`. The cover
uses full-screen Wobblemode in every build. Press Space or either joystick's
fire button to begin the first wave. `RUN "TITLE"` opens the score and music
menu directly.

| Mode | Native resolution | Display |
|---|---:|---|
| PMODE 3 | 128 × 192 | Four-color graphics |
| PMODE 4 | 256 × 192 | Orange title, blue start prompt, black picture margins, and composite artifact colors |
| SG24 | 64 × 192 | Aspect-adjusted sprites, shared-color pixel pairs, and a green start prompt |
| SG24 native | 64 × 192 | Unscaled sprite frames using the hardware’s 4:1 pixel aspect ratio |

All builds share the paths, controls, and record format. The native SG24 build
copies the original packed frames with one source row per scanline. Most frames
are 16 × 16 pixels, and the dragon is 32 × 32.

PMODE 4 uses the alternate black-and-white color set and writes these
high-bit-first pairs for composite video: `00` black, `01` orange, `10` blue,
and `11` white. In XRoar the matching settings are `-tv-input cmp-rb -ccr simple`.
The 256 × 192 picture has a black margin on each side. On a CoCo 1/2 the
MC6847 generates its own buff overscan around that picture.

| Key | Action |
|---|---|
| Enter | Confirm three initials after a record. |
| Left or Z | Move left. |
| Right or X | Move right. |
| Space | Start or restart. During a wave, hold it to fire again when the projectile is gone. |
| Joystick fire | Start from the Wobblemode cover. |
| Left in initials entry | Erase the last letter. |
| Q or Break | Return to BASIC. Break cancels initials entry. |

The arrows and Z/X read the same direction state and can be held with Space.
Two opposing directions cancel. The ship moves one horizontal pixel per update.
Its first two frames animate normal flight. The last two frames show the
side cannons. A shot alternates between the left and right cannon and the
ship returns to normal flight as soon as the projectile hits or leaves the
screen. The ship still responds between waves.

Enemies enter one at a time, 18 gameplay updates apart, through wider
curves. Each wave starts with Spider and follows the order below, cycling
back to Spider after Dragon. Enemy sprites keep their size. With two enemies
in flight, the oldest despawns as the next enters. Each despawn costs ten
energy. Each new wave adds one enemy, including when the wave number wraps
from 18 to 1. The HUD sits below the ship.

| Enemy | Shots | Points |
|---|---:|---:|
| Spider | 1 | 300 |
| Wasp | 2 | 350 |
| Crab | 2 | 100 |
| Beetle | 3 | 150 |
| Mantis | 3 | 250 |
| Scorpion | 4 | 200 |
| Dragon | 5 | 400 |

Destroying an enemy earns points. A perfect wave adds 500 points. Surviving a
wave restores four energy for each enemy destroyed, up to 24 per wave and
100 total. The bonus counter and bar advance one point at a time with a
rising recharge tone. The new segment is yellow in PMODE 3 and SG24 and
white in PMODE 4.
A rising sequence of DAC notes follows the remaining route of the lead enemy.
Firing, destroying an enemy and letting an enemy escape have distinct effects.
Hits burst outward in red and yellow. Departing enemies shrink in blue along
the end of the route. Both use four animation frames while the game keeps ticking.

The score menu and Game Over loop the supplied Gustav Holst Mars MIDI.
The 2:34 arrangement uses a melodic DAC voice and two independent pitched
PCM attacks for the bass and counterbass. It uses the Goblin
duration-and-phase commands and 256-byte backward-copy format, with an
extra voice. The mixer keeps the DAC connected across keyboard scans and
uses field sync to pace the score.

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

## Waves and tests

`tools/convert_orbital_routes.py` regenerates the sampled paths from ordered
anchors on the source drawing. Yellow marks entry and cyan marks the explosion
point. See [the wave overlay](generated/route-preview.png). The game reads
signed deltas from the packed paths and does no floating-point work per frame.

```sh
# The MIDI converter reuses the sibling EBDT checkout's Standard MIDI reader.
python3 tools/convert_orbital_music.py
.tools/venv/bin/python tools/convert_orbital_opening.py
.tools/venv/bin/python tools/convert_orbital_routes.py
RUSTC="$PWD/.tools/bootstrap/bin/rustc" .tools/bootstrap/bin/cargo test --offline --manifest-path examples/orbital-patrol/Cargo.toml --lib
python3 tools/test_orbital_patrol.py --build build/orbital-patrol --output build/orbital-pmode3-validation
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-pmode4 --output build/orbital-pmode4-validation
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-sg24 --output build/orbital-sg24-validation
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-sg24-native --output build/orbital-sg24-native-validation
python3 tools/test_orbital_opening.py --build build/orbital-patrol-pmode4 --input right-fire --output build/orbital-opening-validation
```

The enemy-cap benchmark uses the complete gameplay loop during 145 updates
of Wave 11 with the same movement and firing inputs. It reports full-run FPS
and separately measures the frames that reach each cap.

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
