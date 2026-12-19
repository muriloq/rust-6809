# Console window / Janela de console

Interactive Disk BASIC / HDB-DOS demo for the CoCo 1/2 VDG. Run `RUN "DEMO"` from floppy drive 0.
The scrolling document and the fixed window frame are separate. Original UTF-8
strings remain in the program; there is no 63-column text limit or destructive
scrolling. Short lines are centered, and the text block is centered vertically
when it fits. The graphical frame spans the active screen width and is centered.

| Menu | Mode / modo | S layouts | Visible columns × rows / colunas × linhas visíveis |
|---|---|---|---|
| 1 | Native VDG | Fixed hardware font; S opens PMODE 4 | 30×10 |
| 2–5 | PMODE 4 | 32 / 40 / 42 / 51 font pitches | 31×17 / 40×17 / 42×17 / 51×16 |
| 6 | PMODE 2 | 3×5 / 5×7 | 31×9 / 20×10 |
| 7 | PMODE 3 | 3×5 / 5×7 | 31×9 / 20×10 |
| 8 | SG12 | 3×5 / 5×7 | 15×3 / 10×4 |
| 9 | SG24 | 3×5 / 5×7 | 15×4 / 10×5 |
| 10 | SG8 | 3×5 / 5×7 | 6×1 / 3×1 |

The 32/40/42/51 labels describe font layout families. The frame and its padding
reduce the visible column count where necessary. PMODE 4 glyph origins are even.
The 3×5 family includes extra rows for Portuguese diacritics and cedillas;
**only 5×7 supports lowercase and bold**. The native VDG uses its hardware font
and transliterates unsupported Portuguese letters. Graphical modes keep accents.

- Arrow keys or H/J/K/L: pan horizontally/vertically, without deleting text.
- W: toggle word wrapping. The top source line/column remains the anchor, and
  switching wrap off restores the previous horizontal offset.
- C: cycle contrasting foreground/background and the available color sets.
- S: load the next font layout, retaining the palette and W state.
- Q or Esc: return to the menu. Menu 0 returns to BASIC.

The fixed header shows `W:ON/OFF`. The original three-line ASCII box is a
`TextLine::verbatim` block, so wrapping never splits it. It scrolls as document
content; the native-pixel outer frame and its header stay fixed.

Glyphs have at least one native background pixel on the right. Below each
glyph are **one blank pixel, one decoration pixel, and one final blank pixel**.
Solid underline joins across character spacing, including spaces within its
styled run. Dashed underline is a separate attribute. It follows a consistent
three-on/one-off pattern in native horizontal pixels. Bold remains inside the
5×7 ink area, preserving spacing.

Font dots keep square physical proportions. SG8 needs 3×4 native pixels per
font dot: its native pixels correspond to 4×3 VDG dots. Readable accented text
therefore fits only one document row. Manual panning and wrapping expose the
entire original document, including the long 175-character demonstration line.

## Build and run / Compilar e executar

```sh
python3 tools/build_console_viewer.py --output build/console-window-custom
python3 tools/test_console_viewer.py --build build/console-window-custom \
  --output build/console-window-custom-check --publish
python3 tools/test_console_glyph_kernel.py --build build/console-window-custom \
  --output build/console-window-custom-kernel
```

The output folder must be new. `--reuse-build` repackages cached binaries; use
it only when the Rust/ASM sources are unchanged.

Published disk: `build/rust-coco-console-window.dsk`. The previous console disk
aliases are updated too. On Windows:

```text
L:\home\muriloq\rust-6809\build\rust-coco-console-window.dsk
```

In [XRoar Online](https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz),
insert it into floppy Drive 1 (BASIC drive 0), then `RUN "DEMO"`. Eject and
reselect the file after rebuilding: the browser imports its own disk copy.
Extended SG8/12/24 require a CoCo 1/2 VDG; CoCo 3 compatibility does not provide
these extended modes. HDB-DOS on floppy hardware can require `DRIVE OFF` and `DRIVE 0` first.

## Rendering and timing / Desenho e temporização

`DocumentView` borrows `TextLine` strings. It caches the reflow count and source
anchor and renders through `CellRenderer`. A caller-owned glyph cache plus
`LineState` entries retain visible output; unchanged cells need no VRAM write.
Cache initialization after clearing avoids painting empty margins. Custom fonts
with nonempty space glyphs use the full initial rendering path.

`RasterRenderer<M,B>` uses a native 6809 glyph kernel. Glyph lookup happens once
per character; prepared scanline planes repeat vertically. The kernel preserves
Y/U/DP and keeps S usable by IRQ. The host fallback is independently checked
against pixels, and the native kernel is tested with partial byte masks, all
font layouts, colors, attributes, bottom margins and IRQ enabled.

C transforms **every physical framebuffer byte** through a native palette
lookup, including unused margins and partial bottom rows. Glyphs stay cached;
no font drawing is required for a color change. Native VDG inversion also
inverts semigraphics border masks while preserving their ink code.

The BASIC-compatible VSYNC guard starts an update at a new frame and chains the
previous firmware handler. Full redraws exceed one blanking interval. They
continue with interrupts enabled; they are not claimed to be atomic VBlank
updates. Unsupported interrupt configurations use a bounded fallback. The
vector, PIA control and interrupt masks are restored when returning to BASIC.

Rust uses Oz + fat LTO, one codegen unit and panic=abort. Native support code
uses O2. There is no heap, full-screen backbuffer, ROM unmapping or disk swap.

## Memory / Memória

| Reserved RAM | Purpose / finalidade |
|---|---|
| $0E00–$25FF | Up to 6144 native video bytes |
| $2600–$261F | Diagnostic mailbox used by emulator tests |
| $2620–$2CFF | Glyph cache capacity, 1760 bytes; current maximum usage 816 |
| $2D00–$31FF | Font bank: 1280 bytes for 3×5; 1120 bytes for 5×7 |
| $3200–$37DF | Reserved application stack, growing down from $37E0 |
| $37F0–$37FF | Launcher action, palette, font layout, wrap state and saved BASIC S |
| $3800 upward | BASIC launcher; original S restored before returning |

The screen cache stores no hidden text. The complete document remains borrowed
from the original strings; it is not reconstructed from the visible cache.
Font changes load only a bank when code for the selected mode is already active.

Standalone builds remain available through `tools/cargo_coco.py`, with `pmode4`,
`columns40`, `columns42`, `columns51`, `pmode2`, `pmode3`, `sg8`, `sg12` or `sg24`.
Add `largefont` for the 5×7 PMODE 2/3 or SG font. The menu disk targets Disk BASIC
and HDB-DOS. OS-9 standalone builds use the installed device/driver capability;
the new menu and VSYNC integration tests do not claim all OS-9 graphics devices.

## Português

As setas ou H/J/K/L movem a janela sem apagar o texto. W alterna a quebra por
palavras, preservando a referência da linha original; desligar W restaura o
panning horizontal anterior. C recolore toda a área ativa, inclusive margens e
sobras abaixo da última linha, sem redesenhar fontes. S troca a fonte mantendo
cores e W. Q/Esc volta ao menu.

A janela gráfica ocupa quase toda a altura e toda a largura ativa. O texto fica
centralizado na grade disponível. O indicador e a moldura não participam do
word wrap. O pequeno desenho ASCII é um bloco literal e mantém suas três linhas.
A frase longa inteira continua disponível pelas setas, inclusive após W.

A fonte 3×5 usa somente maiúsculas, com acentos pt-BR; a 5×7 permite minúsculas e
negrito. Há um pixel nativo vazio à direita dos glifos. Abaixo deles ficam um
pixel vazio, a linha de sublinhado e outro pixel vazio. O sublinhado contínuo
atravessa o espaço entre letras. O tracejado é outro atributo, com padrão 3/1.
No SG8, pontos quadrados exigem expansão de 3×4 pixels nativos: há uma linha de
texto legível por vez, percorrida com as setas.

O desenho dos glifos usa ASM 6809, com a pilha S disponível para IRQ. A atualização
começa em VSYNC; um redesenho completo demora mais de um VBlank. O cache evita
reescritas de células iguais. Os testes comparam toda a memória de vídeo com
um oráculo de pixels e conferem o retorno ao BASIC, a pilha e a restauração do IRQ.

## Compiled PMODE 4 / 40 columns · PMODE 4/40 compilado

`coco-console/compiled-fonts` adds `RasterRenderer::with_compiled_fonts` for the
5×7 font in a 40-column, six-pixel cell. Descriptors contain normal and optional
bold native ASM, including the blank sixth column. Solid/dashed underline,
inversion, Portuguese accents and the final spacing rows keep the same rules.
Missing compiled glyphs fall back to the immutable bitmap font.

```sh
python3 tools/cargo_coco.py --manifest-path examples/console/Cargo.toml --target decb --all-ram --console-buffer --release --features compiled40 --output build/console-compiled40
python3 tools/test_console_compiled40.py --build build/console-compiled40 --output build/console-compiled40-check --publish
```

This standalone variant uses a **64 KiB CoCo** and the returning all-RAM loader;
firmware workspace remains reserved. ROM is mapped briefly for keyboard/file
calls. IRQ/FIRQ remain masked, so the VSYNC hook is unavailable in this profile.
It is separate from the regular ten-option viewer disk. Run `RUN"TEST"`.
The published disk is `build/rust-coco-console-compiled40.dsk`.

The default compiled subset is `Olá, Crustáceos!?`, normal and bold, at all four
even horizontal byte phases. Set `COCO_CONSOLE_COMPILED40_TEXT` when building to
choose the application-owned subset; larger subsets increase code size and the
linker enforces RAM limits. The complete PT-BR bitmap font remains available.
`tools/compile_console40.py` generates code using `tools/compile_fonts.py`.

PT: A feature `compiled40` compila glifos normais e em negrito em ASM, para
PMODE 4/40. Sublinhado contínuo, tracejado, inversão e espaçamento continuam no
renderer. Caracteres fora do subconjunto compilado usam a fonte bitmap. O demo
usa o loader de RAM de 64 KiB e retorna ao BASIC; esse perfil mantém IRQ/FIRQ
mascarados e não instala VSYNC. Use `RUN"TEST"` no disco separado
`rust-coco-console-compiled40.dsk`. A variável `COCO_CONSOLE_COMPILED40_TEXT`
seleciona o subconjunto compilado, respeitando o limite de RAM.
