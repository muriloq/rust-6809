# Console window / Janela de console

Interactive Disk BASIC / HDB-DOS demo for a 64 KiB CoCo 1/2. Run `RUN "DEMO"` from floppy drive 0.
The two long Portuguese sentences scroll inside a centered rectangle that
occupies approximately one third of the active screen. The width is about
two thirds of the screen and the height is about half, rounded to whole text
cells. With wrap off, each original sentence stays on its own row.
The original Portuguese text is in [assets/](assets/).

| Menu | Mode / modo | S layouts | Window columns × rows / colunas × linhas da janela |
|---|---|---|---|
| 1 | Native VDG | Fixed hardware font; S opens PMODE 4 | 20×6 |
| 2–5 | PMODE 4 | 32 / 40 / 42 / 51 font pitches | 21×9 / 28×9 / 28×9 / 42×8 |
| 6 | PMODE 2 | 3×5 / 5×7 | 20×4 / 13×5 |
| 7 | PMODE 3 | 3×5 / 5×7 | 20×4 / 13×5 |
| 8 | SG12 | 3×5 / 5×7 | 10×2 / 6×2 |
| 9 | SG24 | 3×5 / 5×7 | 10×2 / 6×3 |
| 10 | SG8 | 3×5 / 5×7 | 4×1 / 2×1 |

The 32/40/42/51 labels describe font layout families. The frame and its padding
reduce the visible column count where necessary. PMODE 4 glyph origins are even.
The 3×5 family includes extra rows for Portuguese diacritics and cedillas;
**only 5×7 supports lowercase and bold**. The native VDG uses its hardware font
and transliterates unsupported Portuguese letters. Graphical modes keep accents.

- Arrow keys or H/J/K/L: pan horizontally or vertically. With wrap off,
  use horizontal panning for the ends of the sentences.
- **Shift+Arrow**: move by the window's full width or height in that direction.
  Horizontal paging applies with wrap off. On Disk BASIC, holding a key repeats
  it after a short delay, with a brief click for each key event.
- **Tab** switches between the window and the outer console. The window border
  is solid when focused and dashed when the outer console has focus. The outer
  console pans the whole body under the fixed first line. When focus returns
  to the window, it is centered again. The two scroll positions are retained.
- W: toggle word wrapping for the focused area. The first line shows that
  area's setting. Inside the window, wrap preserves the top source position,
  and switching it off restores the previous horizontal offset. Outside the
  window, W reflows the surrounding examples across the available text rows.
- C: cycle contrasting foreground/background and the available color sets.
- S: load the next font layout, retaining the palette and W state.
- Q or Esc: return to the menu. Menu 0 returns to BASIC.

The fixed header shows `W:ON/OFF`. The surrounding rows show the style samples
where space permits. Graphical modes draw the frame with `coco-graphics`. The
native VDG uses text characters for the frame.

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

In [XRoar Online with Tab mapped](https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz&-kbd-bind=Tab%3Dpre%3Aclear),
insert it into floppy Drive 1 (BASIC drive 0), then `RUN "DEMO"`. Eject and
reselect the file after rebuilding: the browser imports its own disk copy.
Click the emulator display before using the keyboard. On the CoCo, press
**CLEAR** to switch focus. XRoar normally maps the PC Tab and Right to the same
CoCo key. The URL above binds Tab to CLEAR. For desktop XRoar, use
`-kbd-bind Tab=pre:clear`. If an XRoar joystick
port is mapped to **Keyboard: Cursors**, unmap it so the cursor keys can reach
the CoCo keyboard. Inside the window, horizontal paging applies with `W:OFF`.
Vertical paging has an effect when the text extends beyond the window.

Extended SG8/12/24 require a CoCo 1/2 VDG; CoCo 3 compatibility does not provide
these extended modes. HDB-DOS on floppy hardware can require `DRIVE OFF` and `DRIVE 0` first.

To verify Shift+Arrow with browser keyboard events, use the local EBDT
`web-emulators` directory and Playwright:

```sh
python3 tools/test_console_viewer_browser.py \
  --disk build/console-window-custom/console-viewer.dsk \
  --emulator ../ebdt/web-emulators
```

The CoCo reader follows EBDT's keyboard scan: it drives only the column under
test low, leaves the others in high impedance, and waits for the lines to
settle before reading. It restores the PIA configuration afterward.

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
a prepared page can be recolored without redrawing its glyphs. The native VDG
uses its hardware inverse attribute for text and the border.

The demo borrows the inner rectangle through `coco_console::display::Subwindow`
and draws it with `DocumentView`. `coco_video::hdb::DoubleBuffer` owns the two
reserved pages and presents on VSYNC. `MatrixKeyboard` and `KeyRepeat` supply
the input events. The demo chooses CLEAR/Tab for focus, suppresses repeat for
that action, and clicks for each emitted event.

Each video page keeps its own glyph and style cache. Drawing goes only to the
hidden page. A horizontal pan with the same vertical position skips stationary
rows, and other updates redraw only changed cell rectangles. A full repaint is
needed the first time each page is used. Color changes remap a prepared page.
For outer-console scrolling, the menu keeps a 6 KiB snapshot of the undisplaced
frame. It can copy the fixed header and the visible part of the body directly to
the hidden page while the source text stays in place.

The menu uses the 64 KiB returning loader. During the demo, IRQ/FIRQ are
masked, and the PIA's falling FS edge triggers the swap before the SAM reloads
its display address. The front page remains readable and unchanged while the
hidden page is being painted. BASIC's ROM, stack and video are restored on
return. The menu is for CoCo 1/2 with 64 KiB even when using native VDG text.

Rust uses Oz + fat LTO, one codegen unit and panic=abort. The demo allocates no heap.
The bank loader expands the viewer records into RAM as it reads them. The packed
records keep all ten options on one standard 35-track Disk BASIC image.

## Memory / Memória

| Reserved RAM | Purpose / finalidade |
|---|---|
| $0E00–$25FF | First video page |
| $2600–$3DFF | Second video page |
| $3E00–$4BFF | BASIC menu, variables and firmware stack |
| $4C00–$4C1F | Diagnostic mailbox |
| $4C20–$59DF | Independent caches, up to 1760 bytes per page |
| $5A00–$5EFF | Font bank |
| $5F00–$64DF | Application stack |
| $64F0–$64FF | Menu arguments and saved BASIC stack pointer |
| $6500 upward | Direct page and banked application image |


Standalone builds remain available through `tools/cargo_coco.py`, with `pmode4`,
`columns40`, `columns42`, `columns51`, `pmode2`, `pmode3`, `sg8`, `sg12` or `sg24`.
Add `largefont` for the 5×7 PMODE 2/3 or SG font. The menu disk targets Disk BASIC
and HDB-DOS. OS-9 standalone builds use the installed device/driver capability;
the new menu and VSYNC integration tests do not claim all OS-9 graphics devices.

## Português

As setas ou H/J/K/L movem a janela sem apagar o texto. Shift com qualquer
seta avança uma página na direção escolhida. No Disk BASIC, segurar uma tecla
ativa a repetição e cada evento toca um clique curto. Com o wrap desligado,
as duas frases longas permanecem em linhas separadas dentro do retângulo.
W alterna a quebra por palavras na área com foco. Na janela, preserva a
referência da linha original e restaura a posição horizontal ao desligar.
No console externo, reorganiza os exemplos nas linhas disponíveis. A primeira
linha mostra a configuração de wrap da área ativa. C recolore toda a área ativa, inclusive margens e
sobras abaixo da última linha, sem redesenhar fontes. S troca a fonte mantendo
cores e W. Q/Esc volta ao menu.

A moldura ocupa cerca de um terço da área ativa, com aproximadamente dois terços
da largura e metade da altura. No PMODE 4/40, cabem 28 colunas por 9 linhas dentro
da moldura. Com o foco nela, as setas rolam o texto dentro da janela. **Tab**
(**CLEAR** no CoCo) muda o foco. Quando o console externo está ativo, as setas
rolam tudo abaixo da primeira linha e a moldura fica tracejada. Outro Tab
recentraliza a janela e restaura a borda sólida. Os modos gráficos desenham
a moldura pela biblioteca gráfica. O VDG nativo usa caracteres de texto.

A fonte 3×5 usa somente maiúsculas, com acentos pt-BR; a 5×7 permite minúsculas e
negrito. Há um pixel nativo vazio à direita dos glifos. Abaixo deles ficam um
pixel vazio, a linha de sublinhado e outro pixel vazio. O sublinhado contínuo
atravessa o espaço entre letras. O tracejado é outro atributo, com padrão 3/1.
No SG8, pontos quadrados exigem expansão de 3×4 pixels nativos: há uma linha de
texto legível por vez, percorrida com as setas.

Os glifos são desenhados na página oculta, apenas nas células que mudaram.
A troca de página ocorre no VSYNC. Os testes conferem os pixels, a moldura,
o retorno ao BASIC e que a página visível permanece intacta durante o desenho.

## Compiled PMODE 4 / 40 columns · PMODE 4/40 compilado

`coco-console/compiled-fonts` adds `RasterRenderer::with_compiled_fonts` for the
5×7 font in a 40-column, six-pixel cell. Descriptors contain normal and optional
bold native ASM, including the blank sixth column. Solid/dashed underline,
inversion, Portuguese accents and the final spacing rows keep the same rules.
Missing compiled glyphs fall back to the immutable bitmap font.

```sh
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --all-ram --console-buffer --release --features compiled40 --output build/console-compiled40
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
