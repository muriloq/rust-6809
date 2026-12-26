# CoCo graphics tour — selected fonts, manual controls

EN: This is the nine-mode tour: PMODE 0–4, SG4, SG8, SG12, SG24. CoCo 1/2,
64 KiB. It has **no timed transitions or artificial pauses**:

| Key | Action |
|---|---|
| Space | Next physical graphics mode; SG24 wraps to PMODE 0 |
| Enter | Next size or wrapped text page, keeping the current colors |
| C | New contrasting colors on the same page |
| Esc / Break | Restore the previous video mode and return to BASIC |

Other keys are ignored. Redrawing and loading an overlay still take actual
CPU/disk time; the former three-second timer has been removed.

The font is selected for the available resolution:

| Mode / layout | Font | Bitmap body / cell |
|---|---|---|
| SG4, SG8 | [Udzu's 3×3 unicase microfont](https://www.reddit.com/r/PixelArt/comments/ppcd19/smallest_legible_pixel_fonts/) | 3×3 |
| SG12, SG24 | Another Tiny Pixel Font, original uppercase | 3×5 |
| PMODE 0–3 | rust-coco Latin-1 font, integer zoom 1×/2× | 5×7 |
| PMODE 4, 16/32/40/41 columns | rust-coco Latin-1 font | 5×7 ink, cell padding below |
| PMODE 4, 51 columns | Another Tiny Pixel Font, PT-BR extension | 3×5 body, 3×8 cell including accents/descenders |

Udzu dedicated the linked font to the public domain. Its original 3×3 shapes
are extracted from the supplied image, without resizing; lowercase aliases
the unicase uppercase shapes. Low-resolution samples remain uppercase without
accents: “HELLO CRUSTACEOS!”. SG12/24 use the original Another Tiny uppercase
body, omitting its unused blank descender row. Text wraps onto stationary
pages when needed. The 5×7 face uses the library's original 5×8 drawings;
a one-row cedilla fits the complete accent in seven rows. Tiny5 Mono remains
available as a library font, but is no longer selected by these demos.

PMODE 4 provides these cell layouts:

| Columns | Font | Bitmap cell | Advance | Dot scale |
|---|---|---|---|---|
| 16 | rust-coco 5×7, two blank side columns | 7×7 | 16 pixels | 2×2 |
| 32 | rust-coco 5×7, two blank side columns | 7×7 | 8 pixels | 1×1 |
| 40 | rust-coco 5×7 | 5×7 | 6 pixels | 1×1 |
| 41 | rust-coco 5×7 | 5×7 | 6 pixels | 1×1 |
| 51 | Another Tiny Pixel Font, PT-BR extension | 3×8 | 4 pixels | 1×1 |

The 51-column exception was selected to retain even x origins and a blank
column: five ink columns plus a blank need six pixels and fit at most 42 columns.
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
Udzu 3×3 is public domain; Another Tiny Pixel Font and its PT-BR additions
are CC0-1.0. The original rust-coco 5×7 data are MIT OR Apache-2.0.
Tiny5 Mono remains separately available under OFL-1.1. Disks contain `OFL.TXT` and `FONTS.TXT`. Normal builds are offline
and use committed bitmap tables. Fixed samples are prerasterized on the host,
then painted with validated native mask runs and PSHU fills; S remains valid
for firmware interrupts. No heap or second framebuffer, 6144 video bytes,
one overlay at a time, O2 + fat LTO, one codegen unit and dead-section removal.
SG24 alone uses a 192-byte scanline palette. DOS ROM/workspace are preserved.

```sh
python3 tools/build_graphics_tour.py --output build/graphics-udzu-3x3
python3 tools/test_graphics_tour.py --build build/graphics-udzu-3x3 \
  --storage decb-floppy --output build/graphics-udzu-3x3-check
python3 tools/publish_graphics_tour.py --build build/graphics-udzu-3x3 \
  --checks build/graphics-udzu-3x3-check
```

PT: Tour de nove modos em CoCo 1/2: PMODE 0–4 e SG4/8/12/24. **Sem temporizador**:
Espaço muda o modo; Enter muda o tamanho/página mantendo as cores; C troca
as cores da página atual; Esc/Break restaura o vídeo e retorna ao BASIC.
Outras teclas são ignoradas. Foi removida a espera automática de três segundos.

SG4/SG8 usam a **3×3 unicase de Udzu**, extraída da imagem indicada, em domínio
público. SG12/SG24 usam **Another Tiny Pixel Font 3×5**, sem a linha vazia dos
descendentes nas maiúsculas. Mantém-se “HELLO CRUSTACEOS!” nos semigráficos.
Nos PMODEs, a fonte original **rust-coco 5×7** preserva minúsculas e acentos,
com cedilha de uma linha. PMODE 0–3 têm zoom inteiro 1×/2×. PMODE 4 mantém
16/32/40/41/51 colunas; 51 usa a fonte 3×5 com extensão pt-BR em células 3×8,
reservando espaço para acentos e descendentes. Tiny5 Mono continua disponível
na biblioteca, mas não é selecionada nestes demos.

Todas as fontes são monoespaçadas, com intervalos vazios e x par no PMODE 4.
Não há redução horizontal ou antialiasing. Os layouts 32/40/41 diferem no
preenchimento das células, preservando os mesmos desenhos. A tabela acima
mostra dimensões e avanços. Pontos quadrados, sem sobreposição nem corte.
SG24 mantém cores por scanline quando o fundo é preto; Enter não muda a
paleta e C gera novas cores contrastantes.

Use o link configurado acima. Insira `.dsk` em **File → Drive 1**, que equivale
ao drive 0 do BASIC, e execute `RUN "DEMO"`. A `.img` é somente para IDE.
Atualizar um arquivo no Windows exige ejetar e selecionar novamente no navegador.
Udzu é domínio público; as demais fontes preservam suas licenças; `OFL.TXT`/`FONTS.TXT` acompanham os
discos. Código original MIT OR Apache-2.0, sem heap, O2 + LTO completo.
