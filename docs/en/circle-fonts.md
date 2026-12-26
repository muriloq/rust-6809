[Português](../pt-BR/circle-fonts.md) · [English](../en/circle-fonts.md)

Separate PMODE 4 demo: all four monospaced font layouts (32/40/41/51)
on **one** green screen, black text, and a centered outline circle. Radius
is 77 pixels, rounded from `192 × 0.4`, at (128,96). The circle stays entirely
on-screen; text ink does not overlap its outline. Character origins have
even x coordinates. 40/41 use the same Tiny5 Mono 5×10 bitmap with six-pixel advances.
C cycles colors; Esc/Break returns to BASIC. All four sizes remain visible.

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

PT: O link desliga “View → 60Hz scaling”, que alongaria o círculo verticalmente. Se usar outra sessão, desmarque essa opção para pontos quadrados.

EN: The link disables “View → 60Hz scaling”, which would stretch the circle vertically. Disable that option in other sessions to retain square pixels.

Fonts / fontes: Tiny5 Mono (OFL-1.1) in 32/40/41 layouts and all headers;
Another Tiny Pixel Font 3×5 (CC0-1.0), with the PT-BR accent extension, in
51 columns. Original bitmap shapes are retained. `OFL.TXT` and `FONTS.TXT`
are included on the disk; source hashes are in `fonts/sources.json`.
Tiny5 Mono uses ten rows to retain all Latin-1 accents/descenders; its body
is five pixels tall. Its 32-column cell adds two blank columns (no stretching).

[Rust](../../examples/circle-fonts/src/lib.rs) · [Font assets](../../crates/coco-graphics/fonts/README.md)
