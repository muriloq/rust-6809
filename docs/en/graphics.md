[Português](../pt-BR/graphics.md) · [English](../en/graphics.md)

# coco-graphics

`Surface<M>` is an exclusive borrow of native bytes, not a device. Type `M` selects geometry, color and kernel. `Surface::new` validates size and clears; `from_bytes` preserves data and validates the format. Only the `BUFFER_BYTES` prefix is used; trailing bytes are unchanged.

| Mode | Resolution | Bytes | Bits/pixel or group |
|---|---|---:|---|
| PMODE 0 | 128×96 | 1536 | 1 |
| PMODE 1 | 128×96 | 3072 | 2 |
| PMODE 2 | 128×192 | 3072 | 1 |
| PMODE 3 | 128×192 | 6144 | 2 |
| PMODE 4 | 256×192 | 6144 | 1 |
| SG4 | 64×32 | 512 | 2×2 |
| SG8 | 64×64 | 2048 | 2×1 |
| SG12 | 64×96 | 3072 | 2×1 |
| SG24 | 64×192 | 6144 | 2×1 |

PMODE 0/2/4 use `BinaryColor::{Off,On}`. PMODE 1/3 use `Index2::new(0..3)`; out-of-range values return `None`. Physical colors depend on display CSS. `Ink` uses Green=0, Yellow=1, Blue=2, Red=3, Buff=4, Cyan=5, Magenta=6 and Orange=7. `SgColor` distinguishes black from an enabled ink. RGB requires an external quantization policy.

## Memory and raw access

In 1 bpp bitmaps the left pixel occupies the highest bit; in 2 bpp it occupies the highest pair. Stride is `WIDTH/8` or `WIDTH/4`.

SG4 uses offset `(y/2)*32+x/2`; bits 3/2 represent upper blocks and bits 1/0 lower blocks. One color attribute serves four blocks. `write_group` takes group coordinates and a four-bit mask.

SG8/12/24 use offset `y*32+x/2`. One byte represents two pixels of the same logical row with shared ink. `write_group` takes a two-bit logical mask; `write_pair` takes `left` and `right`. Kernels duplicate SG4 half bits: neither=`0`, left=`0x0A`, right=`0x05`, both=`0x0F`, always with bit 7 set and ink in bits 6–4. SG8/12 repeat a logical row for three/two scanlines; SG24 fetches a new row every scanline.

`into_raw()` consumes the surface and allows arbitrary bytes. `RawSurface::surface<M>()` only returns to typed drawing after validating size and format. Mixed alphanumeric glyphs are not canonical SG data. To switch from raw text to an SG bitmap, initialize a new surface or supply canonical bytes.

## Color conflicts

| Policy | Requesting blue in a red group |
|---|---|
| `RecolorGroup` | New ink wins; enabled neighbors may become blue |
| `PreserveGroupColor` | Occupied group retains red; the new pixel uses that ink |
| `RejectConflict` | Error if an enabled neighbor would need recoloring |

`try_set_pixel` explicitly rejects conflicts. `set_pixel_recoloring_pair` permits recoloring the neighbor. Black disables only the requested pixel and retains other pixels' ink. Errors leave the conflicting group unchanged; composite operations or `DrawTarget` may already have drawn earlier groups. There is no global rollback or hidden buffer. Drawing order can affect the resulting ink.

`clear` and native group writes replace complete units. Aligned copies transfer whole groups and their attributes with `memmove` semantics; unaligned edges use the policy. This does not preserve the old ink of a completely replaced group.

## Operations

- `pixel`, bitmap `set_pixel` and explicit-policy `write_pixel` use native coordinates and report out-of-bounds errors.
- `span` fills `[x,x+width)` on one row; aligned interiors use byte kernels.
- `copy_within` validates source, destination and size before copying, including overlap.
- `Canvas` provides clipped `pixel`, `line`, `rect`, `fill_rect`, `circle`, `ellipse`, `bitmap` and `text`.
- Rectangles are half-open. Ellipses accept dimensions up to canvas size; their position can be partially outside. Circles use diameter `2*r+1`.
- Mask bitmaps use MSB bits, explicit stride and optional transparent background. They are not RGB images.
- `AnySurface` provides runtime selection with `DynamicColor`; mismatched colors return `ColorMismatch`. Dispatch is per operation, but including multiple modes can enlarge the linked program. Prefer typed surfaces in small applications.

## Fonts and errors

`Font` borrows MSB rows with width up to eight pixels and height 1 to 32. `new` takes read-only data; `from_mut`, `set_glyph` and `data_mut` allow editing. Missing glyphs use `?` when present, otherwise remain blank. Feature `fonts` supplies ASCII variants with widths 4/5/6/8 and heights 8/12, plus the coarse SG 2×6 font.

Errors: `BufferTooSmall`, `InvalidInput`, `NonCanonical`, `ColorConflict`, `ColorMismatch` and `Unsupported`. Operations do not allocate. Memory must remain valid and exclusive while borrowed.

## Optional embedded-graphics

Feature `embedded-graphics` adds `embedded-graphics-core`, without enabling it in runtime. Bitmaps implement `DrawTarget` directly; semigraphics implement it through an explicit-policy `Canvas`. `clear`, `fill_solid` and `fill_contiguous` have specific implementations. Clipped pixels' colors are still consumed from contiguous fills. See the [complete program](../../examples/graphics-embedded/src/lib.rs).

## Expanded bitmap font data

Presets now cover slots 32–255 (`FONT_FIRST=32`, `FONT_GLYPHS=224`): ASCII/lowercase, pt-BR accents and selected additional accented Latin letters. Other extended slots use `?`, and U+00A0 is blank. Data is MSB-first and remains editable with `Font::from_mut`/`set_glyph`, including accented slots such as 0xE3 (`ã`). Tables require 1792 bytes at height eight, 2688 at height twelve and 1344 for 2×6. Only referenced presets are linked. Custom fonts keep their explicitly supplied glyph range; no accents are synthesized for them. Programs with fixed array sizes must update those sizes or infer them from the preset.
