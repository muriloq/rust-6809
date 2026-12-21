# CoCo sprites

Build with `python3 tools/build_sprites_demo.py`. The resulting disk is
`build/sprites-demo/sprites-demo.dsk`. RUN "DEMO" offers PMODE 3, PMODE 4 and
SG24. Space advances modes, M returns to the menu, Q/Esc exits to BASIC.
Both video pages are cleared before graphics starts. The three creatures animate
on a solid background in separate lanes, with bounded motion that keeps them apart.
The background is black in PMODE 4/SG24 and native color zero (green) in PMODE 3.
The first byte at the top left lights when the dragon and spider have an
opaque-pixel collision (the adjacent byte shows bounding-box overlap).

Frames are checked in under `generated/`; the CoCo build needs no image tools.
Regenerate with `.tools/venv/bin/python tools/convert_sprites.py` (Pillow).
PNG and WebP sources are accepted. Dragon alpha is preserved through one shared
crop and nearest-neighbour sampling to 32 x 32. Sheets use fixed panel interiors
and cell-centre samples, black transparent, four 16 x 16 frames each.
`generated/preview.png` shows original samples, PMODE 3, PMODE 4, and SG24.
SG24 minimizes total squared RGB error over the two source colors; ties choose
left. Occupancy is independent of the selected pair color.

## API and format

`coco_graphics::sprite` has no allocation and supports only these three modes.
`Frame::new(w,h,bytes,transparent)` borrows an exact-length native packed buffer.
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

The scene uses coco-video's two 6144-byte pages at $0E00/$2600. Both are
cleared with the assembly burst-fill kernel before selecting graphics. Every
frame clears the whole hidden page with that same kernel, then draws sprites.
This avoids the previous scalar dirty-region restoration and SG revalidation.
Failed presentation retains the visible page; retry clears and redraws the
hidden page. `DoubleBuffer` waits for FS with interrupts masked before changing
SAM. Mailbox $4C1E remains a one-shot failed-presentation injection for tests.

Fully visible sprites whose width fills source bytes use `coco_gfx_sprite`, a
6809 assembly compositor. It processes packed bytes, applies masks/color keys,
shifts data and masks for unaligned origins, and repeats rows without expanding
the frame data. Fully transparent bytes are skipped; shifts are unrolled in
registers. SG24 supports both even and odd origins, preserving background
occupancy and the rightmost opaque color rule. Y/U/DP are preserved and S stays
valid for interrupts. Clipped edges, partial final bytes and strict SG conflict
policies retain the portable pixel renderer. There is no claim of a globally
optimal instruction sequence.

For a fair speed comparison, build the same clean, separated scene using
`python3 tools/build_sprites_demo.py --reference --output build/sprites-reference`.
This selects a pixel-by-pixel reference renderer with the same source poses,
square-pixel row repeats, motion and burst-cleared background. The XRoar tester
measures both drawing and full present-to-present intervals, and checks 60
synthetic assembly packets covering alignment, row repetition, transparency,
masks, full-buffer byte equality, and preserved registers. It also saves actual
first-frame VRAM for visual inspection.

Host tests: `cargo test --manifest-path crates/coco-graphics/Cargo.toml` with a
2024-edition toolchain, and `.tools/venv/bin/python tools/test_sprite_assets.py`.
XRoar: `python3 tools/test_sprites_demo.py`. See the generated validation summary
and delivery measurements for tested scope and performance.
