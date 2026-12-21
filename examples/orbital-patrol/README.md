# Patrulha Orbital

A PMODE 3 shooting game for a 64 KiB CoCo with Disk BASIC. Build it from the
repository root with
`python3 tools/build_orbital_patrol.py --output build/orbital-patrol-formations`,
open `build/orbital-patrol-formations/orbital-patrol.dsk`, and enter `RUN "DEMO"`.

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
Its first two frames animate normal flight, and its last two show the firing
sequence. There is only one player projectile in flight.

Enemies enter together in formations of two or three. Larger waves send several
formations along the same route. Each new wave adds one enemy, including when
the route wraps from 18 to 1. The horizontal excursion scales to fit the
formation. The HUD sits immediately below the ship.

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

The title and Game Over screens show the five best scores. Enter three initials
for a qualifying score. Use a writable copy of the disk and enable disk
write-back in the emulator to retain scores after closing it.

## Libraries demonstrated

- `coco-graphics` borrows the animation frames from the sprite example in their
  packed PMODE 3 format. The game uses `Frame::pixel` for swept bullet collisions
  and the canvas and font APIs for text. The flat background lets the renderer
  reuse the sprite benchmark's cached packed word copies. Shots are drawn
  after the sprites, including through transparent holes.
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
12,288 bytes for video and 1,152 bytes for the packed sprite cache. The runtime
restores the ROM mapping before returning to Disk BASIC. Both programs use
fixed buffers and require no heap.

The XRoar harness verifies the title and HUD, formation entry, persistent
records, fallback from a corrupted record, and a write-protected disk. It
also reports gameplay timing with audio enabled at the NTSC slow CPU clock.
The formation build averaged 19.17 FPS over 24 frames of the opening wave.
It loads 41,229 bytes for gameplay and 16,734 bytes for the score overlay.

## Routes and tests

`tools/convert_orbital_routes.py` regenerates the sampled paths from ordered
anchors on the source drawing. Yellow marks entry and cyan marks the explosion
point. See [the route overlay](generated/route-preview.png). The game reads
signed deltas from the packed paths and does no floating-point work per frame.

```sh
.tools/venv/bin/python tools/convert_orbital_routes.py
.tools/bootstrap/bin/rustc --edition=2024 --test examples/orbital-patrol/src/lib.rs -o /tmp/orbital-rules
/tmp/orbital-rules
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-formations --output build/orbital-patrol-formation-validation
python3 tools/test_orbital_patrol.py --build build/orbital-patrol-formations --write-protected --output build/orbital-patrol-formation-protected
```
