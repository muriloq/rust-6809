# Compiled fonts / Fontes compiladas

PT: Exemplo PMODE 4 que desenha cada caractere chamando sua própria rotina
ASM 6809. Mostra Udzu 3×3 unicase, Another Tiny 3×5 com acentos em célula 3×8,
e rust-coco 5×7. O texto é `Hello Crustáceos!`; na fonte unicase, usa-se
`HELLO CRUSTACEOS!`. Fundo verde inicial, C inverte as cores, Esc/Break retorna
ao BASIC. O demo usa origens alinhadas a oito pixels e avanço de oito pixels,
com margens externas. Nenhuma imagem de tela pré-rasterizada é incluída.

EN: PMODE 4 example calling a separate native 6809 routine for each character.
It displays Udzu 3×3 unicase, Another Tiny 3×5 with accents in a 3×8 cell, and
rust-coco 5×7. Initial background is green; C inverts colors; Esc/Break returns
to BASIC. Character origins and advances are eight pixels in this example.
Glyphs are compiled, but positions/text/colors are selected at runtime.

```sh
python3 tools/cargo_coco.py --manifest-path examples/compiled-fonts/Cargo.toml \
  --target decb --release --console-buffer --output build/compiled-fonts/demo
python3 tools/test_compiled_fonts_demo.py --build build/compiled-fonts/demo \
  --output build/compiled-fonts/demo-check --publish
python3 tools/test_compiled_fonts.py --demo-build build/compiled-fonts/demo \
  --output build/compiled-fonts/native-check
```

The separate published floppy is `build/rust-coco-compiled-fonts.dsk`.
Use `RUN "DEMO"` in CoCo Disk BASIC/HDB-DOS. With a physical floppy under
HDB-DOS, select `DRIVE OFF` / `DRIVE 0`. A separate `.img` supports HDB-DOS IDE.
For XRoar Online, insert the `.dsk` in **File → Drive 1** using:
<https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz>.

## Generator / Gerador

`tools/compile_fonts.py` takes MSB-first glyph rows in JSON. It also accepts
the tour's `fonts.json` with `--page`. Only the Latin-1 characters in `--text`
are emitted, with a separate function for every supported alignment.

```sh
python3 tools/compile_fonts.py \
  --input build/graphics-udzu-3x3/pmode4/fonts.json --page 2 \
  --mode pmode4 --text 'Hello Crustáceos!' --x-step 2 \
  --output build/compiled-fonts/pmode4
```

Outputs: `font.S`, `font.rs`, `manifest.json`. Assemble `font.S` with
`tools/mc6809-decb-clang -mcpu=mc6809 -c`, archive using `llvm-ar`, and include
`font.rs` in a Rust module linked to that archive. This example's `build.rs`
performs all steps automatically, using the library's actual font data.
The assembler also accepts `tools/mc6809-os9-clang`; OS-9 presentation remains
the responsibility of coco-video, and this BASIC demo targets DECB only.

Supported layouts: PMODE 0–4 and SG4/8/12/24. `--scale-x/y` repeat native dots
by positive integers; square dots require the mode-specific correction.
Tour JSON already supplies that correction. No resampling or antialiasing.
`--x-step 1` supports every x; PMODE 4 can use `2` for even origins or `8`
for byte alignment. Reducing alignments/characters saves executable bytes.
Large subsets may exceed CoCo RAM; ordinary linker bounds still apply.
Native assembly uses immediate masks, no bitmap decoding or pixel loop.

Use generated `FONT.draw(memory, x, y, latin1_code, fg, bg, policy)`; it checks
buffer length, bounds, alignment, glyph coverage and palette before writing.
Coordinates are native. Opaque drawing covers the glyph rectangle; outside
pixels are preserved. Add spacing externally or include blank margins in the
input glyph bitmap. Unsupported glyphs return an error, with no replacement.
PMODE foreground/background are repeated bytes (0/255 or 0/85/170/255).
Semigraphics require `RecolorGroup` and identical ink attributes in both
packed colors; neighbors sharing an attribute may change color. SG24 uses
canonical duplicated bits, while SG4 has routines for both y parities.

No heap, second framebuffer, self-modifying code, ROM services or interrupt
masking in glyph kernels. Y/U/DP are preserved; S remains valid throughout.
Kernel stack usage is up to five bytes beyond the caller's return address.
The DECB demo uses 6144 video bytes, O2 and fat LTO. The module's function
pointer table retains the requested subset; do not compile the whole font
unless its executable footprint is acceptable. Generated code is fixed:
font edits require regeneration; editable bitmap font APIs remain available.

Font data retain their respective licenses; see `THIRD-PARTY-NOTICES.md` and
`crates/coco-graphics/fonts`. The demo disk contains `FONTS.TXT` and `OFL.TXT`.

PT: O gerador emite `font.S`, `font.rs` e um manifesto. Escolha apenas os
caracteres usados e os alinhamentos necessários para economizar bytes.
`FONT.draw` valida a chamada antes de escrever e usa coordenadas nativas;
não há recorte parcial. Nos semigráficos, `RecolorGroup` é obrigatório e a
cor do atributo deve ser compartilhada. As rotinas não usam heap nem ROM,
preservam Y/U/DP e usam até cinco bytes extras de pilha além do retorno.
Editar a fonte exige gerar novamente o código. O exemplo é para BASIC;
os kernels podem ser montados também para OS-9, separando a exibição.
