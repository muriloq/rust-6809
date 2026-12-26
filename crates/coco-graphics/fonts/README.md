# Imported console fonts

- `another-tiny/original.ttf`: Alassë Eärfalas's pixel-accurate original,
  itch.io upload 19404247, CC0-1.0. The 3×5 letter body has one descender row.
- `tiny5-mono/original.bdf`: Tiny5 Mono Regular, pinned Git commit in
  `sources.json`, OFL-1.1. Native five-column glyphs with six-pixel advances.

`src/font/another_tiny.rs` exposes the original six-row cell and an eight-row
PT-BR variant. ASCII bodies are unchanged in the variant; two upper rows
hold accents, and a cedilla is added below C/c. `src/font/tiny5_mono.rs` uses
ten rows: the BDF declares ascent 7, but some uppercase Latin-1 accents
reach 8, while cedillas reach -2. No pixels are clipped or resampled.
All tables cover Latin-1 slots 32–255, using `?` for unsupported characters.
The original 3×5 table has no Portuguese accents; use its PT-BR variant.

Normal Rust builds need no downloads or font conversion dependencies.
To regenerate or check tables, install `fonttools==4.65.0` in a development
environment and run `python3 tools/import_console_fonts.py [--check]`.
The converter checks pinned input hashes and samples the TTF's native 3-unit
pixel lattice. An independent FreeType check at 8 ppem matched all 107
imported Latin-1 glyphs. Tiny5 BDF pixels retain their original coordinates.

Code licensing stays MIT OR Apache-2.0. The imported font data keep CC0-1.0
and OFL-1.1, including the notice and full OFL in their respective folders.

`udzu/reference.png` is the exact Reddit image selected by the user. Udzu's
public-domain dedication is recorded in `udzu/LICENSE.txt`. The 52 original
3×3 letter/symbol drawings are transcribed in `glyphs.json`, with source grid
coordinates (including centered two-column symbols). Lowercase aliases the
unicase letters; additional punctuation is marked separately. Regeneration
includes `src/font/udzu_3x3.rs`. To independently compare every magnified pixel
block, run `python3 tools/check_udzu_reference.py` with Pillow installed.

The demos select Udzu 3×3 for SG4/8, original uppercase Another Tiny 3×5 for
SG12/24, original rust-coco `FONT_5X7` for PMODEs, and the eight-row PT-BR
Another Tiny variant for 51 columns. The 5×7 face is an explicit adaptation
of the original library font: a single-row cedilla replaces the two-row tail.
The original 5×8, Tiny5 Mono and other library font APIs remain available.
