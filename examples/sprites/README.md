# CoCo sprites

For the PMODE 3 disk with both scenes, run
`python3 tools/build_sprites_demo.py --pmode3`. Open
`build/sprites-pmode3/sprites-demo.dsk` and enter `RUN "DEMO"`.
Select 1 for the dragon, spider and wasp or 2 for Invaders. Space switches
between the scenes, M returns to the menu, and Q/Esc exits to BASIC.
Both scenes use the default opaque renderer with on-demand caching, unrolled
word copies and dirty strips. With the locked palettes, the PMODE 3 disk
measured 18.62 FPS for the three creatures and 13.99 FPS for Invaders in XRoar.
Each run verified 48 frames, the VSYNC flip and timeout recovery.

Build with `python3 tools/build_sprites_demo.py`. The resulting disk is
`build/sprites-demo/sprites-demo.dsk`. RUN "DEMO" offers PMODE 3, PMODE 4 and
SG24. Space advances modes, M returns to the menu, Q/Esc exits to BASIC.
Both video pages are cleared before graphics starts. The three creatures animate
in separate lanes, travelling four native pixels in each axis. Horizontal
velocity is half a pixel per frame and vertical velocity is one pixel per frame.
Build the five-actor Invaders scene with
`python3 tools/build_sprites_demo.py --invaders`.
Both disks use the same controls, travel and video modes.
The background is black in PMODE 4/SG24 and native color zero (green) in PMODE 3.
Sprites are **opaque by default**. Build with `--transparent` to explicitly
request the original color-key/AND-mask compositor. That optional version retains
the collision indicators; the opaque lanes remain separated by construction.

The selected opaque path uses a demand-driven alignment cache, generated
fixed-width assembly copies, and dirty-strip erasing per sprite and video page.
See [MOTION-BENCHMARKS.md](MOTION-BENCHMARKS.md) for the two-axis retest and
[BENCHMARKS.md](BENCHMARKS.md) for the earlier horizontal-only comparison.

Frames are checked in under `generated/`; the CoCo build needs no image tools.
Regenerate both scenes with `.tools/venv/bin/python tools/convert_sprites.py`
(Pillow). The dragon uses `dragon-1.webp` through `dragon-3.webp` or a
three-frame animated `dragon.webp`. Dragon alpha is preserved through one shared
crop and nearest-neighbour sampling to 32 x 32. The dragon, spider, wasp and Invaders originals live in
[Orbital Patrol’s assets](../orbital-patrol/assets/). PNG and WebP sheets use fixed interiors
and cell-centre samples, black transparent, four 16 x 16 frames each.
`generated/preview.png` shows original samples, PMODE 3, PMODE 4, and SG24.
SG24 minimizes total squared RGB error over the two source colors; ties choose
left. Occupancy is independent of the selected pair color.
Every animation is quantized using the visible hardware colors present in its
first frame, independently in each mode. Later pixels use the nearest available
color while keeping their original opacity. PMODE 3 reserves color zero for
the green background. Palette indices per actor and mode are stored in the
generated `frames.json` files.
Pass `--invaders` to the converter to sample the five rows and four columns of
`invaders.webp`. The crab, beetle, scorpion, mantis, and defender each have four
16 × 16 frames. Their packed frames, PMODE 4 AND masks and palette preview are
under `generated/invaders/`.

## API and format

`coco_graphics::sprite` has no allocation and supports only these three modes.
`Frame::opaque(w,h,bytes)` borrows an exact-length native packed buffer and
replaces every pixel, including black. `Frame::new(w,h,bytes,transparent)` opts
into a transparent color; `Frame::<Pmode4>::masked` opts into an explicit AND mask.
The library's opaque native compositor preserves pixels outside the frame and
supports even/odd SG24 origins. Both reference and native paths are tested.
Every row starts at a byte boundary; pixels run from the most significant bit.
PMODE 3 packs four 2-bit indices; PMODE 4 packs eight bits. SG24 packs two
pixels per byte: bit 7 set, ink in 6..4, left occupancy in bits 3 and 1, right
in bits 2 and 0. SG occupancy must be duplicated canonically.
`Frame::<Pmode4>::masked` accepts an equal-length AND mask. One preserves the
destination; zero replaces it, including opaque black. Preserved sprite bits
must be zero. Drawing implements `(destination & mask) | sprite` per pixel.
Padding bits are ignored. `pixel` uses exactly the drawing opacity rules.
`draw` clips native coordinates, including negative and unaligned origins.
Frames use native pixel geometry by default. `with_square_pixels()` returns a
borrowed view that repeats rows 2x in PMODE 3 and 4x in SG24 (1x in PMODE 4).
It stores no expanded bitmap. The rendered size, drawing, clipping, and collisions
all include those repeats. The demo uses this view: a 16x16 source has a square
physical footprint in each mode, rather than appearing stretched horizontally.
The scene keeps the creatures separated so each pose remains recognizable.
SG defaults to `RecolorGroup`, with the rightmost opaque source winning each
shared destination pair. `draw_with_policy` also supports `PreserveGroupColor`
and whole-frame transactional `RejectConflict`.

`Animation::new(frames,sequence,ticks,looping)` validates nonzero duration and
sequence indices. `Sprite` owns independent timing and motion state, borrowing
an animation; x/y/vx/vy are signed 24.8 fixed point, saturating on movement.
Negative fractional positions round down. `tick` advances motion even after a
one-shot animation finishes, keeping its final frame. `collides(other,false)`
tests half-open boxes, `collides(other,true)` tests opaque pixels; touching
edges do not collide. Collision response is the caller's responsibility.

The scene uses coco-video's two 6144-byte pages at $0E00/$2600. Both pages
are burst-cleared before graphics starts. The opaque renderer owns the reserved
$4400–$4BFF scratch area. It caches the alignment actually needed, tagged by pose,
and copies complete precomposed bytes. Cache rows are not vertically expanded;
row repetition is unrolled in the generated copy kernels. The fixed-width copies
remove the byte and repeat loops, keeping only the outer 16/32-source-row loop.

Each video page remembers each sprite's previous byte rectangle. Because the
sprites occupy separate lanes on a solid background, the new rectangle can be
completely overwritten. The eraser clears exposed rows above or below the new
rectangle and exposed columns alongside its intersection with the old one. State is
recorded before presentation, so a timeout leaves the visible page unchanged and
a retry redraws a valid hidden page. This optimized demo path assumes fully
visible, non-overlapping lanes. General library drawing still supports clipping,
shared SG color policies, opaque black, and explicitly requested transparency.

Generated word copies beat the measured PSHU copy/erase variants for these small
row widths. The initial full-page clear still uses the existing PSHU burst-fill.
The real S stack remains valid for interrupts, and native kernels preserve Y/U/DP.
No heap allocation is used. Experimental variants compile out of the normal
build; `--benchmarks` enables their debugger-selected dispatch.

Reproduce the complete performance matrix:

```sh
python3 tools/build_sprites_demo.py --benchmarks --output build/new-matrix
python3 tools/benchmark_sprite_strategies.py --build build/new-matrix --output build/new-matrix-results
python3 tools/build_sprites_demo.py --reference --output build/new-pixels
python3 tools/benchmark_sprite_strategies.py --build build/new-pixels --output build/new-pixel-results --strategies 12
```

`tools/report_sprite_strategies.py` aggregates the raw frame samples and resource
measurements into Markdown and JSON. The generated assembly is retained in each
build's OUT_DIR. Ordinary builds need no image conversion or network access.

Host tests: `cargo test --manifest-path crates/coco-graphics/Cargo.toml` with a
2024-edition toolchain, and `.tools/venv/bin/python tools/test_sprite_assets.py`.
XRoar opaque delivery: `python3 tools/benchmark_sprite_strategies.py --build
build/sprites-demo --output build/new-delivery-test --strategies 8`.
For an explicitly transparent build use `python3 tools/test_sprites_demo.py
--build BUILD_DIRECTORY --output NEW_DIRECTORY`. See the generated validation summary
and delivery measurements for tested scope and performance.
