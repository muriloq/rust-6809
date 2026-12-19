# Hello Crustáceos! — HDB-DOS, MONO5

EN: CoCo 1/2, 64 KiB. Choose the image for the emulated controller:

- **Floppy controller:** insert `demo.dsk` in its first floppy drive (BASIC
  drive 0). With HDB-DOS, use `DRIVE OFF`, `DRIVE 0`, `DIR`, then `RUN "DEMO"`.
  With stock Disk Extended BASIC, use `DRIVE 0`, `DIR`, `RUN "DEMO"` without
  `DRIVE ON/OFF`.
- **IDE controller:** attach `demo-hdbdos.img` as IDE master / HD 0, with an
  HDB-DOS ROM matching the controller's IDE address and volume offset. Use
  `DRIVE ON`, `DRIVE 0`, `DIR`, then `RUN "DEMO"`.

Do not mount the 256-byte-sector `.dsk` as a raw IDE disk or the padded
512-byte-sector `.img` as a floppy. An IDE-only cartridge has no floppy
controller. A browser imports a copy into memory: replacing the host file
requires ejecting and selecting it again in the browser.

Any key advances the physical graphics mode; BREAK restores the previous
video mode and returns to BASIC. Mode order: PMODE 0–4, SG4, SG8, SG12, SG24,
then PMODE 0. Extended SG requires a CoCo 1/2.

Verified browser recipe for XRoar Online:

1. Open <https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos>.
   This explicitly selects **Tandy CoCo (NTSC)** and **RS-DOS**, rather than
   the site's fresh-session default Dragon 64 / DragonDOS combination.
2. In **File → Drive 1 → Insert…**, choose `demo.dsk`. The web UI's first
   floppy slot is BASIC drive 0. Do not use **HD 0 → Attach…** for this file.
3. Focus the emulated screen and type `DIR`, then `RUN "DEMO"`.
   This RS-DOS configuration does not use HDB-DOS `DRIVE ON/OFF` commands.
4. When replacing a build, eject the old browser disk and select the file
   again. Updating the file on Windows alone does not update browser memory.

The current DSK was verified by directory listing and actual demo execution
on that public page. Native verification also covers HDB-DOS IDE, HDB-DOS
with a floppy controller, and stock Disk Extended BASIC floppy loading.
The HDB-DOS floppy test keeps the unused IDE probe at FF70 to avoid aliasing
the RS-DOS controller's mirrored FF50 decode. Cartridge hardware must match
its firmware; an IDE-only emulated cartridge cannot access floppy media.

All fonts are **monospaced** and at least five bitmap rows high, with blank
margins outside their fixed-width cells. Spaces and narrow punctuation advance
exactly as far as other characters. No ink overlaps or is clipped.

SG4 and SG8 use the new original **5×5 uppercase** `FONT_5X5_UPPER`, showing
“HELLO CRUSTACEOS!” without lowercase or accents. The grid has three characters
per line after square-dot scaling and spacing. Each mode needs a title page
and three text pages. SG12/24 keep uppercase 3×5 bitmaps in fixed-width cells
and show title plus phrase on one page. PMODE 0–3 use monospaced 5×8 bitmaps
with the original “Hello Crustáceos!” phrase.

PMODE 4 cycles **16 → 32 → 40 → 41 → 51 columns**, preserving mixed case and
the accent. Every character origin, including headers and spaces, is at an
**even native x coordinate**. A single constant advance applies throughout
each page, and every advertised grid fits inside the 256-pixel width.

| PMODE 4 columns | Bitmap cell | Fixed advance | Dot scale | Grid width |
|---|---|---|---|---|
| 16 | 7×11 | 16 pixels | 2×2 | 256 pixels |
| 32 | 7×11 | 8 pixels | 1×1 | 256 pixels |
| 40 | 5×8 | 6 pixels | 1×1 | 240 pixels |
| 41 | 5×8 | 6 pixels | 1×1 | 246 pixels |
| 51 | 3×8 | 4 pixels | 1×1 | 204 pixels |

The new narrow `FONT_3X8` includes lowercase and pt-BR accents. It allows a
51-column region with even x origins and a blank column per cell, centered
with 26 pixels on each side. Four-pixel-wide glyphs plus a margin would need
six-pixel advances for alignment and could fit only 42 columns. The 40/41
presets share the same glyphs, with different reserved grid widths; centering
may move left by one pixel to keep every origin even. These demo layouts do
not change the general console API.

The larger 7×11 bitmaps are generated on the host from the 5×8 design.
Each page stays still for about three seconds at 60 Hz; there is no scrolling.
Long text wraps or continues on another page. Any key still advances the
physical mode, while PMODE 4 cycles its size presets automatically.

All font dots are square in a 256×192 reference raster displayed at 4:3.
The integer native-pixel blocks are:

| Mode | Native font-dot block | Reference dot |
|---|---|---|
| PMODE 0/1 | 1×1 | 2×2 |
| PMODE 2/3 | 1×2 | 2×2 |
| PMODE 4 | 1×1, or 2×2 at preset 16 | 1×1, or 2×2 |
| SG4 | 3×2 | 12×12 |
| SG8 | 3×4 | 12×12 |
| SG12 | 1×2 | 4×4 |
| SG24 | 1×4 | 4×4 |

Colors are randomized on page/mode transitions with different foreground and
background. On **black-background SG24 pages**, each of the 192 physical
scanlines gets a random ink from the eight SG colors. All lit pixels in that
scanline share the ink; four scanlines inside one square font dot can have
four different colors. Unlit pixels remain black. A dedicated byte kernel
preserves the pixel masks and canonical duplicated SG bits while updating
attributes. Colored-background SG24 pages keep black letters and a single
background ink. Other SG modes use one ink against black, with either polarity.
Repeated random choices are allowed. PMODEs vary indices, polarity and CSS.

The fixed phrase is rasterized at build time into native packed masks and
run compressed. `coco_graphics::packed::paint_mask_runs` validates the entire
stream before writing. The 6809 painter uses PSHU fills, retaining the normal
S stack for firmware interrupts. This fast path is for packed/cached text;
arbitrary editable text still needs layout/rasterization. There is no heap
or second framebuffer. SG24 alone adds a 192-byte stack array of scanline
attributes. The recoloring leaf uses seven stack bytes including its return
address, excluding callers and IRQ frames.

Rust O2, fat LTO, one codegen unit, panic abort, no debug data/assertions or
overflow checks, dead-section removal. A single overlay resides in RAM;
6144 video bytes start at $0E00. HDB-DOS ROM/workspace remain mapped/preserved.
Images contain no firmware. Build, verify, then publish to all shared paths:

```sh
python3 tools/build_graphics_tour.py --output build/graphics-mono5
python3 tools/test_graphics_tour.py --build build/graphics-mono5 \
  --output build/graphics-mono5-check
python3 tools/publish_graphics_tour.py --build build/graphics-mono5 \
  --checks build/graphics-mono5-check
```

The publisher checks the tested disk hash and embedded modules, keeps backups,
and updates `graphics-tour-final`, `graphics-square-final`, their `*-demo` paths,
`rust-coco-demo-mono5.dsk/.img` and the previous `proportional5` / `tiny-fonts` aliases.
Eject and remount the disk image after updating it.

PT: CoCo 1/2 com 64 KiB. Escolha a imagem conforme o controlador emulado.
Para **disquete**, insira `demo.dsk` no primeiro drive, que corresponde ao
BASIC drive 0. No HDB-DOS: `DRIVE OFF`, `DRIVE 0`, `DIR`, `RUN "DEMO"`.
No Disk Extended BASIC original: `DRIVE 0`, `DIR`, `RUN "DEMO"`, sem
`DRIVE ON/OFF`. Para **IDE**, conecte `demo-hdbdos.img` como master/HD 0,
com ROM HDB-DOS compatível com endereço e offset: `DRIVE ON`, `DRIVE 0`,
`DIR`, `RUN "DEMO"`.

A `.dsk` de setores de 256 bytes não é uma imagem IDE bruta, e a `.img`
com setores de 512 bytes não é um disquete. Cartucho somente IDE não fornece
controlador de disquetes. O navegador carrega uma cópia na memória: após
atualizar o arquivo no computador, ejete e selecione o arquivo novamente.
Qualquer tecla muda o modo; BREAK restaura o vídeo e retorna ao BASIC.
São nove modos em ciclo: PMODE 0–4 e SG4/8/12/24. SG estendido exige CoCo 1/2.

No **XRoar Online**, a configuração verificada é
<https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos>:
**Tandy CoCo (NTSC)** e **RS-DOS**. Em **File → Drive 1 → Insert…**, escolha
`demo.dsk`; o primeiro drive da página corresponde ao drive 0 do BASIC.
Não use **HD 0 → Attach…** para `.dsk`. Digite `DIR` e `RUN "DEMO"`, sem
`DRIVE ON/OFF` nessa configuração. Ejete e selecione o arquivo novamente
quando houver atualização. Uma sessão nova do site pode iniciar como
Dragon 64 / DragonDOS, que usa outro formato de disquete.

Todas as fontes agora são **monoespaçadas**, com pelo menos cinco linhas
de bitmap e margens externas às células fixas. Espaços e pontuação estreita
têm o mesmo avanço das demais letras. Não há sobreposição nem corte.
SG4 e SG8 usam a nova `FONT_5X5_UPPER`, **5×5, somente maiúsculas**, exibindo
“HELLO CRUSTACEOS!”. A correção de proporção e as margens deixam três
caracteres por linha: cada modo mostra um título e três páginas de texto.
SG12/24 mantêm 3×5 em células fixas, com título e frase numa página; PMODE
0–3 usam 5×8 e preservam “Hello Crustáceos!”.

PMODE 4 alterna **16, 32, 40, 41 e 51 colunas**, todas monoespaçadas e com
origens de caracteres em **x par**, inclusive título e espaços. A tabela
acima mostra os avanços constantes de 16, 8, 6, 6 e 4 pixels. As grades
cabem em 256 pixels. O preset de 51 colunas usa a nova `FONT_3X8`, com
minúsculas e acentos pt-BR, numa região de 204 pixels com margens de 26.
Uma fonte de quatro pixels de largura exigiria células de seis pixels
para preservar intervalo e x par, permitindo apenas 42 colunas. A API
geral do console não muda; os presets são desta demonstração.

No **SG24 com fundo preto**, cada scanline física recebe uma cor aleatória
entre as oito tintas SG. Os pixels apagados continuam pretos. Quatro linhas
de um ponto quadrado da fonte podem ter quatro cores distintas. O kernel
atualiza os atributos e preserva a máscara e os bits duplicados canônicos.
Com fundo colorido, continuam letras pretas e uma só tinta de fundo.
As demais cores também mudam aleatoriamente, sempre com contraste entre
primeiro plano e fundo. Repetições aleatórias são permitidas.

As páginas ficam fixas por cerca de três segundos a 60 Hz, sem rolagem.
A tabela acima mostra os blocos nativos que produzem pontos quadrados.
A frase é pré-rasterizada no host; o pintor ASM usa PSHU sem trocar a pilha S.
Não há heap nem framebuffer adicional. Somente SG24 usa 192 bytes de pilha
para cores por scanline; a rotina de recoloração usa sete bytes, incluindo
retorno e excluindo chamador/IRQs. Texto arbitrário ainda precisa de layout
ou cache. Compilação O2 + LTO completo, um módulo por modo e 6144 bytes de vídeo.
A ROM e a área de trabalho do HDB-DOS são preservadas; as imagens não incluem
firmware. O publicador verifica os hashes, faz backup e atualiza todos os
caminhos compartilhados, inclusive os aliases antigos. Ejete e remonte a imagem.
