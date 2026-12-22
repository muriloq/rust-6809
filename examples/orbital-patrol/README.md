# Patrulha Orbital

A PMODE 3 shooting game for a 64 KiB CoCo with Disk BASIC. Build it from the
repository root with
`python3 tools/build_orbital_patrol.py --output build/orbital-patrol-synchronized`,
open `build/orbital-patrol-synchronized/orbital-patrol.dsk`, and enter `RUN "DEMO"`.

| Key | Action |
|---|---|
| Enter | Start or restart. Confirm three initials after a record. |
| Left or Z | Move left. |
| Right or X | Move right. |
| Space | Shoot. Holding it fires again when the current projectile is gone. |
| Left in initials entry | Erase the last letter. |
| Q or Break | Return to BASIC. Break cancels initials entry. |

The arrows and Z/X read the same direction state and can be held with Space.
Two opposing directions cancel. The ship moves one horizontal pixel per update.
Its first two frames animate normal flight. Its last two stay active while
the trigger is held or a projectile is in flight. There is only one player
projectile in flight, and the ship still responds between waves.

The full wave appears on the same frame and follows one route clock. Larger
formations use compact sprites arranged in rows. Past 24 enemies, multiple
enemies share a position in the grid. Their remaining members are active from
the start of the wave. Each new wave adds one enemy, including when the route
wraps from 18 to 1. The HUD sits immediately below the ship.

| Enemy | Shots | Points |
|---|---:|---:|
| Crab | 2 | 100 |
| Beetle | 3 | 150 |
| Scorpion | 4 | 200 |
| Mantis | 3 | 250 |
| Spider | 1 | 300 |
| Wasp | 2 | 350 |
| Dragon | 5 | 400 |

Destroying an enemy earns points. Each enemy that escapes costs five energy.
A perfect wave adds 500 points. Surviving a wave restores eight energy for each
enemy destroyed, up to 100. The bar turns yellow and grows before play resumes.
A rising sequence of DAC notes follows each formation's remaining route.
Firing, destroying an enemy and letting a formation escape have distinct effects.
Hits burst outward in red and yellow. Departing enemies shrink in blue along
the end of the route. Both use four animation frames while the game keeps ticking.

The title and Game Over screens show the five best scores. Enter three initials
for a qualifying score. Use a writable copy of the disk and enable disk
write-back in the emulator to retain scores after closing it.
Menu lettering has one pixel between the ink of adjacent letters. The centered
`Enter to save` prompt stays in place while the three-initial field updates.

## Libraries demonstrated

- `coco-graphics` borrows the animation frames from the sprite example in their
  packed PMODE 3 format and supplies the bitmap fonts. The flat background lets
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
  ROM mapped, before gameplay and after a new record. Its memory overlaps the
  video pages only while the game has returned them to BASIC.

The game uses the banked DECB loader to use the upper RAM while reserving
12,288 bytes for video, 240 bytes for the ship's packed sprite cache and 1,792
bytes for the game's private stack. The runtime restores the ROM mapping and
the BASIC stack before returning to Disk BASIC. Both programs use fixed
buffers and require no heap.

The XRoar harness verifies simultaneous appearance, movement during effects and
between waves, the centered prompt, visible initials after each key, fallback
from a corrupted record, and a write-protected disk. It reports gameplay and
input timing at the NTSC slow CPU clock.
In the opening-wave run, initials appeared 36–46 ms after each key and the next
frame after a blast appeared after 47 ms. Gameplay averaged 17.45 FPS over the
12 measured frames, including a destruction frame. The game loads 43,457
bytes and the score overlay loads 16,734 bytes.

## Routes and tests

`tools/convert_orbital_routes.py` regenerates the sampled paths from ordered
anchors on the source drawing. Yellow marks entry and cyan marks the explosion
point. See [the route overlay](generated/route-preview.png). The game reads
signed deltas from the packed paths and does no floating-point work per frame.

```sh
.tools/venv/bin/python tools/convert_orbital_routes.py
RUSTC="$PWD/.tools/bootstrap/bin/rustc" .tools/bootstrap/bin/cargo test --offline --manifest-path examples/orbital-patrol/Cargo.toml --lib
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-synchronized --output build/orbital-sync-validation
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-synchronized --write-protected --output build/orbital-sync-protected
```
