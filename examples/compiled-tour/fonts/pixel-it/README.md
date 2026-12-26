# Pixel It! original assets (demo only)

Author: Maria Beatrice Barberis (Beatrice Barberis).
Copyright: Domus Vestae LLC, doing business as NOW IN TIME.
Source: https://nowintime.itch.io/pixel-it-gameboy-font

The three unchanged original ZIPs include all the files provided by their
author. Read `ORIGINAL-README.txt`. The included license is CC BY-NC-ND 3.0;
the itch page's metadata instead identifies 4.0. These assets retain their
own noncommercial/no-derivatives terms; they are NOT MIT or Apache licensed
and are not part of the coco-graphics crate or its default fonts.

`bitmaps.json` records the native integer-grid glyphs, with no antialiasing,
outline editing, invented accents or resampling. Font files are converted
only as technically necessary for display on the 6809. Fixed-width display
cells and margins are application layout, not edits to the original glyphs.
All 99 glyphs in each source, including descenders, are preserved. The files
contain no Portuguese accented letters, so these demo pages use the exact
original characters in `Hello Crustaceos!` (uppercase in semigraphics).

The author's names 5x4/5x5/7x5 describe body height x typical width. The
preserved bitmap cells have heights 7/7/9 including two descender rows.
The GB Studio download supplies alternate image encodings of the font;
this demo uses the three TTF faces, preserving original pixel outlines.

Regenerate with fonttools installed:
`PYTHONPATH=build/font-import/python python3 tools/import_pixel_it.py [--check]`.
Normal offline builds use the committed JSON and need no font parser.

Independent pixel check with Pillow: `python3 tools/check_pixel_it_reference.py`.
