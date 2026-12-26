# Pixel It! CoCo compiled-font tour / Tour de fontes compiladas

PT: Demo para CoCo 1/2 com 64 KiB e Disk BASIC/HDB-DOS. Inclui PMODE 0–4 e
SG4/8/12/24, com Another Tiny 3×5, rust-coco 5×7 e as três variantes originais
**Pixel It! 5×4, 5×5 e 7×5**, de Maria Beatrice Barberis / NOW IN TIME.
A fonte 3×3 foi removida de todas as páginas, inclusive dos títulos.

**Não há troca automática de cores nem avanço automático.** A tela é
redesenhada somente quando se muda fonte/página ou se aperta C.

| Tecla / Key | Ação / Action |
|---|---|
| Espaço / Space | Próximo modo / next mode |
| Enter | Próxima fonte, grade ou parte do texto / next font, grid or text part |
| C | Próximas cores contrastantes / next contrasting colors |
| Esc / Break | Retorna ao BASIC / return to BASIC |

PMODE 4 mantém as grades de 16, 32, 40, 41 e 51 colunas. Enter preserva as
cores escolhidas, inclusive ao carregar o outro banco de fontes. Cada modo
usa dois bancos, carregados automaticamente para caber abaixo da ROM.
A troca de banco exige uma leitura do disco. O título `P5X4`, `P5X5` ou
`P7X5` identifica as fontes Pixel It; os títulos são desenhados em 3×5.

As fontes Pixel It não contêm acentos portugueses. Seus desenhos originais
são preservados: elas mostram `Hello Crustaceos!`; Another Tiny e rust-coco
mostram `Hello Crustáceos!` nos PMODEs. Semigráficos usam maiúsculas sem
acentos. Textos que não cabem são divididos em páginas fixas.

Os pontos são quadrados na referência 256×192; as células são monoespaçadas,
com margens e sem sobreposição. PMODE 4 usa origens x pares. A nomenclatura
Pixel It é altura × largura; as células preservam duas linhas adicionais
para descendentes (7/7/9 linhas). Não há redução nem deformação dos glifos.
As rotinas ASM por caractere continuam em uso, com U-stack blasting,
preservação de Y/U/DP e pilha S válida para interrupções.

EN: Nine-mode CoCo 1/2 demo with Another Tiny 3×5, original rust-coco 5×7,
and Pixel It! 5x4, 5x5, 7x5. No 3×3 font, including headers. Colors and pages
remain stationary until a key is pressed. Space selects modes; Enter selects
fonts/grids/wrapped pages; C changes colors; Esc/Break returns to BASIC.
The two banks per mode are loaded automatically; Enter retains the selected
colors. Pixel It lacks Portuguese accented letters and uses the unmodified
phrase `Hello Crustaceos!`. Low-resolution samples are uppercase/unaccented.
Glyph dots are square, with monospaced cells and even PMODE 4 origins.

```sh
python3 tools/build_compiled_tour.py --output build/pixel-it-tour
python3 tools/test_compiled_tour.py --build build/pixel-it-tour \
  --output build/pixel-it-check --publish
```

Use `build/rust-coco-pixel-it.dsk`, insert in floppy **Drive 1** (BASIC drive
0), then `RUN "DEMO"`. Eject/reselect browser disks after updating them.
HDB-DOS floppy: `DRIVE OFF`, `DRIVE 0`. `.img` is a separate HDB-DOS IDE
image. For square pixels in XRoar Online:
<https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz>.
The previously shared `rust-coco-compiled-colors.dsk` is updated to this same
manual-color version so the old path does not retain automatic color changes.

O2 + fat LTO, no heap, at most 6144 video bytes, no second framebuffer.
Screen clearing occurs only on page changes. DOS ROM/workspace are preserved.
The code remains MIT OR Apache-2.0. Pixel It data are separate demo assets
under the author's CC BY-NC-ND terms; see fonts/pixel-it/ORIGINAL-README.txt.
Their original archives accompany `build/rust-coco-pixel-it-demo.zip`.
Pixel It is excluded from the default MIT/Apache graphics library font set.
