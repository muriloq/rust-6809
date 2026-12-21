# Patrulha Orbital

A PMODE 3 shooting game for a 64 KiB CoCo with Disk BASIC. Build it from the
repository root with `python3 tools/build_orbital_patrol.py`, open
`build/orbital-patrol/orbital-patrol.dsk`, and enter `RUN "DEMO"`.

| Key | Action |
|---|---|
| Enter | Start or restart. Confirm three initials after a record. |
| Left or Z | Move left. |
| Right or X | Move right. |
| Space | Shoot. Holding it repeats fire. |
| Left in initials entry | Erase the last letter. |
| Q or Break | Return to BASIC. Break cancels initials entry. |

The arrows and Z/X read the same direction state and can be held with Space.
Two opposing directions cancel. Every stage plays one route, with one enemy at
a time. After route 18, route 1 returns with more enemies than in the preceding
lap. A hit earns the enemy's points and costs five energy. A perfect stage adds
500 points. Surviving a stage restores eight energy per hit up to 100. The bar
turns yellow and grows to the new value before play resumes.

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
  The separate record program uses its bounded `fs` and `io` APIs to update
  the older of two records in `SCORES.DAT`. Each record occupies a separate
  sector and can be checked independently. Disk BASIC invokes this program with
  ROM mapped, before gameplay and after a new record. Its memory overlaps the
  video pages only while the game has returned them to BASIC.

The game uses the banked DECB loader to use the upper RAM while reserving
12,288 bytes for video and 1,728 bytes for the packed sprite cache. The runtime
restores the ROM mapping before returning to Disk BASIC. Both programs use
fixed buffers and require no heap.

The NTSC XRoar run at the slow CPU clock averaged 26.15 FPS over 24 gameplay
frames in the first stage while moving and firing. The O2/Fat LTO build loads
33,467 bytes for gameplay and 16,734 bytes for the separate score overlay.
The XRoar harness also verifies reopening saved records, fallback from a
corrupted record, and a write-protected disk.

## Routes and tests

`tools/convert_orbital_routes.py` regenerates the sampled paths from ordered
anchors on the source drawing. Yellow marks entry and cyan marks the explosion
point. See [the route overlay](generated/route-preview.png). The game reads
signed deltas from the packed paths and does no floating-point work per frame.

```sh
.tools/venv/bin/python tools/convert_orbital_routes.py
.tools/bootstrap/bin/rustc --edition=2024 --test examples/orbital-patrol/src/lib.rs -o /tmp/orbital-rules
/tmp/orbital-rules
python3 tools/test_orbital_patrol.py --output build/orbital-patrol-validation
python3 tools/test_orbital_patrol.py --write-protected --output build/orbital-patrol-protected
```
