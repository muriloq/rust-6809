# Sprite rendering measurements

Measured in XRoar CoCo 1/2, SAM slow clock (~0.895 MHz), O2, fat LTO.
The three sprites remain in separate lanes over a cleared, solid background.
Artwork has square physical pixels: source rows repeat 2x in PMODE 3 and 4x
in SG24. PMODE 4 uses one output row per source row.

Drawing measurements include the full hidden-page burst clear, all three sprites,
and both collision indicators. The comparison build uses the identical scene
and clears the same pages, drawing individual pixels in Rust. Speedup uses mean
draw cycles across 14 poses/positions. Full frame rate additionally includes
keyboard polling, animation/movement, collision checks, and VSYNC presentation;
the deliberately timed-out presentation interval is excluded.

| Mode | Linked payload | DECB file | Draw cycles (min–max) | Pixel reference mean | Mean speedup | Full scene FPS |
|---|---:|---:|---:|---:|---:|---:|
| pmode3 | 9,599 | 9,609 | 138,302–172,059 | 2,727,408 | 17.20x | 4.79 |
| pmode4 | 10,041 | 10,051 | 89,226–111,229 | 1,510,331 | 14.26x | 6.72 |
| sg24 | 11,239 | 11,249 | 151,431–233,570 | 4,843,934 | 25.24x | 4.13 |

The former pixel renderer also squashed SG24 artwork horizontally. These timings
compare corrected geometry in both builds, rather than timing the smaller,
incorrect old image. Full-frame performance is approximately 4–7 FPS at the
normal CoCo clock; faster animation is still possible with additional tradeoffs.

The packed-byte assembly path skips transparent bytes, applies masks/color keys,
unrolls register shifts, and repeats rows without allocating expanded art. SG24
handles both even and odd origins and preserves the rightmost opaque color.
It is used for fully visible sprites with complete source bytes and RecolorGroup
in SG24. Clipped edges, partial final bytes and strict SG policies retain the
portable pixel fallback; their speed is not represented by the table.

Writable static application/runtime: 3 bytes `.data` + 2 bytes `.bss` + the
256-byte reserved DP = 261 bytes. Code and read-only art also live in RAM and
are included in linked payload. Video: 12,288 bytes; heap: zero. The reserved
2 KiB LUT region remains unused. No shifted-frame cache or background buffer.

Traced first draws reached S=$4177; measured drawing stack, including
the caller return address, is at most 438 bytes relative to coco_main entry.
This is an observed peak across those samples, not a proof of all paths.

Validation passed:

- 60 native packets: every alignment, all bitmap color keys, explicit PMODE 4
  masks including opaque black, 1x/2x/4x row repeats, full-buffer equality,
  and preservation of Y/U/DP and stack balance.
- 14 presented frames in each of three modes, compared byte for byte to an
  independent pixel oracle, with displayed-page write watchpoints.
- Both pages clear before graphics starts; all sprite pairs retain a gap.
- A new FS edge is observed with IRQ/FIRQ masked before the SAM page write.
- The real bounded hardware wait times out when its status load is suppressed
  in emulator RAM; restoring it recovers without changing the visible page.
- Space is injected through the real ROM keyboard scanner to advance modes.
- All host coco-graphics tests/doctests, six sprite tests and three converter
  tests pass. No physical CoCo test has been performed.

FS edge to first SAM write (CPU cycles): pmode3=136, pmode4=130, sg24=128.

The DECB builder checks an empty-LUT map and corrects the flat writer load
origin from $4400 to $4D00 before packaging the delivery disk. No toolchain
sources are changed.

Evidence: `build/sprites-tuned-final-validation/summary.json`, first-frame VRAM
captures and instruction trace; equivalent pixel reference under
`build/sprites-pixel-reference-validation/`. Rebuild the baseline using
`tools/build_sprites_demo.py --reference --output NEW_DIRECTORY`.
