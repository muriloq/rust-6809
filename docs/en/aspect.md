[Português](../pt-BR/aspect.md) · [English](../en/aspect.md)

# Coordinates and 4:3 aspect ratio

Native resolution describes addresses, not physical pixel shape. Correction assumes the active image occupies a 4:3 rectangle; television borders and individual monitor geometry are not measured automatically.

`surface.canvas(policy)` exposes logical 256×192 space. Conversion is `native_x = logical_x*WIDTH/256` and `native_y = logical_y*HEIGHT/192`, with edge rounding and clipping. PMODE 0/1 reduce both axes equally; PMODE 2/3 reduce only horizontal coordinates; SG24 reduces horizontal coordinates by four. No extra framebuffer is required.

| Mode | Physical native-pixel width/height |
|---|---:|
| PMODE 0/1/4 | 1 |
| PMODE 2/3 | 2 |
| SG4 | 2/3 |
| SG8 | 4/3 |
| SG12 | 2 |
| SG24 | 4 |

A logical 32×32 square in PMODE 3 occupies roughly 16×32 native pixels and is physically square. An SG24 circle uses many more native rows than columns to appear circular. [Complete example](../../examples/graphics-aspect/src/lib.rs).

`native_canvas(policy)` disables correction. `Surface` operations, including SG24 pair writes, remain native. Aspect correction changes neither the physical mode dimensions nor SAM configuration.

## Text

Bitmap fonts use the same logical scale on both axes. Automatic zoom is the larger of `ceil(256/WIDTH)` and `ceil(192/HEIGHT)`. A smaller explicit zoom is rejected. Low resolution still imposes quantization; correction cannot invent hardware detail.

The typed console requires integral native cell dimensions and checks that columns fit. For example, PMODE 3 with a 4×8 font gives corrected 32×12 cells, while PMODE 4 with 5×8 gives 51×24. SG 2×6 fonts in SG8/12/24 give corrected 32×8 cells. SG4 cannot provide corrected 32-column bitmap text with these presets; use native glyphs or another graphics layout.

Native VDG glyphs are not resized: they remain 32×16. Editable fonts retain their dimensions; changing metrics requires rebuilding the renderer. This protects both the buffer and cursor cleanup.
