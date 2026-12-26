[Português](../pt-BR/graphics-tour.md) · [English](../en/graphics-tour.md)

# CoCo graphics tour — selected fonts, manual controls

This is the nine-mode tour: PMODE 0–4, SG4, SG8, SG12, SG24. CoCo 1/2,
64 KiB. It has **no timed transitions or artificial pauses**:

| Key | Action |
|---|---|
| Space | Next physical graphics mode; SG24 wraps to PMODE 0 |
| Enter | Next size or wrapped text page, keeping the current colors |
| C | New contrasting colors on the same page |
| Esc / Break | Restore the previous video mode and return to BASIC |

Other keys are ignored. Redrawing and loading an overlay still take actual
CPU/disk time; the former three-second timer has been removed.

All 64-pixel-wide modes (SG4/8/12/24) use **Another Tiny Pixel Font**, the
pixel-accurate original 3×5 face by Alassë Eärfalas:
<https://alasseearfalas.itch.io/another-tiny-pixel-font-mono-3x5>.
Its native cell includes a sixth row for descenders. The low-resolution sample
remains uppercase without accents: “HELLO CRUSTACEOS!”. Text wraps onto
stationary pages, including a mode title when it cannot fit with the phrase.

PMODE 0–4 use the native **Tiny5 Mono Regular BDF**, by The Tiny5 Project Authors:
<https://github.com/Gissio/font_Tiny5Mono>. No antialiasing, merged dots or
horizontal resampling is used. Capitals have a five-pixel body. A ten-row
cell retains the tallest Latin-1 capital accents and the two descender rows.
PMODE 0–3 provide integer zoom 1× and 2×. PMODE 4 provides these cell layouts:

| Columns | Font | Bitmap cell | Advance | Dot scale |
|---|---|---|---|---|
| 16 | Tiny5 Mono, two blank side columns | 7×10 | 16 pixels | 2×2 |
| 32 | Tiny5 Mono, two blank side columns | 7×10 | 8 pixels | 1×1 |
| 40 | Tiny5 Mono | 5×10 | 6 pixels | 1×1 |
| 41 | Tiny5 Mono | 5×10 | 6 pixels | 1×1 |
| 51 | Another Tiny Pixel Font, PT-BR extension | 3×8 | 4 pixels | 1×1 |

The 51-column exception was selected to retain even x origins and a blank
column: original Tiny5 Mono needs six pixels and fits at most 42 columns.
The 3×5 extension keeps original ASCII bodies, adds two upper accent rows,
and synthesizes Portuguese diacritics. PMODE samples retain “Hello Crustáceos!”.
Font cells are monospaced, with at least one blank logical dot between cells
and lines. All PMODE 4 character origins, including headers, have even x.
32/40/41 change cell padding; they do not distort the chosen font's pixels.

Font dots are square in the 256×192 reference raster: PMODE 0/1 use native
1×1 blocks, PMODE 2/3 use 1×2, PMODE 4 uses 1×1 (2×2 at 16 columns),
SG4 uses 3×2, SG8 uses 3×4, SG12 uses 1×2 and SG24 uses 1×4.
On black-background SG24 pages, every physical scanline gets a random ink;
unlit pixels remain black. Colored-background SG24 pages keep black letters.
C regenerates colors; Enter preserves both color polarity and scanline inks.

For XRoar Online, use this verified square-pixel setup:
<https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz>.
Insert the `.dsk` in **File → Drive 1 → Insert…** (BASIC drive 0), then
`DIR` and `RUN "DEMO"`. The web page's HD 0 slot is for raw IDE images, not
`.dsk` floppy files. Eject/reselect files after updating them on Windows.
With HDB-DOS plus a floppy controller use `DRIVE OFF`, `DRIVE 0` first.
The separate `.img` requires compatible IDE hardware/ROM and `DRIVE ON`.

Font sources and checksums are pinned in `crates/coco-graphics/fonts/sources.json`.
Another Tiny Pixel Font and its PT-BR additions are CC0-1.0; Tiny5 Mono data
retain OFL-1.1. Disks contain `OFL.TXT` and `FONTS.TXT`. Normal builds are offline
and use committed bitmap tables. Fixed samples are prerasterized on the host,
then painted with validated native mask runs and PSHU fills; S remains valid
for firmware interrupts. No heap or second framebuffer, 6144 video bytes,
one overlay at a time, O2 + fat LTO, one codegen unit and dead-section removal.
SG24 alone uses a 192-byte scanline palette. DOS ROM/workspace are preserved.

```sh
python3 tools/build_graphics_tour.py --output build/graphics-selected-fonts
python3 tools/test_graphics_tour.py --build build/graphics-selected-fonts \
  --storage decb-floppy --output build/selected-fonts-controls-check
python3 tools/publish_graphics_tour.py --build build/graphics-selected-fonts \
  --checks build/selected-fonts-controls-check
```

[Rust](../../examples/graphics-tour/src/lib.rs) · [Font assets](../../crates/coco-graphics/fonts/README.md)
