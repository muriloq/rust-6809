[Português](../pt-BR/circle-fonts.md) · [English](../en/circle-fonts.md)

# Circle and four fonts

Separate PMODE 4 demo: all four monospaced font layouts (32/40/41/51)
on **one** green screen, black text, and a centered outline circle. Radius
is 77 pixels, rounded from `192 × 0.4`, at (128,96). The circle stays entirely
on-screen; text ink does not overlap its outline. Character origins have
even x coordinates. 40/41 use the same 5×8 bitmap with six-pixel advances.
Any key returns to BASIC; no scrolling or page changes.

Use the configured XRoar Online link above, insert the `.dsk` in **File →
Drive 1**, and run `RUN "DEMO"`. The `.img` is an IDE container, not a floppy.
The fixed scene is generated on the host with coco-graphics and compressed;
the CoCo paints native masks. No heap or second framebuffer, 6144 video bytes,
O2 + fat LTO, preserved DOS ROM/workspace. Images contain no firmware.


```sh
python3 tools/build_circle_fonts_demo.py --output build/circle-fonts-demo
python3 tools/test_circle_fonts_demo.py --build build/circle-fonts-demo \
  --output build/circle-fonts-check --publish
```

[Cargo.toml](../../examples/circle-fonts/Cargo.toml) · [Rust](../../examples/circle-fonts/src/lib.rs) · [Scene builder](../../examples/circle-fonts/build.rs) · [Pixel tests](../../tools/test_circle_fonts_demo.py)

EN: The link disables “View → 60Hz scaling”, which would stretch the circle vertically. Disable that option in other sessions to retain square pixels.
