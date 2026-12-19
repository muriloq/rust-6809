# Primitivas aleatórias / Random primitives

## Português

Demo para CoCo 1/2, Disk BASIC ou HDB-DOS. Usa `coco-graphics` para desenhar
continuamente linhas e círculos com origem, destino, raio e cor pseudoaleatórios.
A correção usa o formato físico dos pixels de cada modo, com **double buffering
e VSYNC**.

O menu oferece **1–5: PMODE 0–4; 6: SG4; 7: SG8; 8: SG12; 9: SG24; 0: BASIC**.
Durante o desenho:

- **Espaço:** próximo modo, ciclando os nove modos.
- **Enter:** próxima paleta, preservando todas as formas já apresentadas.
- **M:** retorna ao menu para selecionar qualquer modo.
- **Q/Esc/Break:** sai para o BASIC.

Nos PMODEs, Enter alterna os dois conjuntos CSS. Nos SGs, gira as oito tintas;
preto permanece preto. Cada transição de modo limpa a tela. Os desenhos se
acumulam; preto pode apagar formas anteriores. A política SG explícita é
`RecolorGroup`: uma tinta nova pode recolorir pixels vizinhos do mesmo atributo.
Círculos de raio 1–40 (1–20 nos modos 128×96) podem ser recortados nas bordas.
O LFSR de 16 bits é
reproduzível e reinicia a cada entrada num modo.

Nos modos com pixels quadrados, as coordenadas são nativas e não há
transformação dos eixos. Nos demais, o canvas 256×192 representa a área de
vídeo 4:3 e converte os dois eixos conforme a resolução nativa:

| Modo | Resolução nativa | Pixel em pontos VDG | Coordenadas do demo |
|---|---|---|---|
| PMODE 0/1 | 128×96 | 2×2 | Nativas: 128×96 |
| PMODE 2/3 | 128×192 | 2×1 | 256×192, corrigidas |
| PMODE 4 | 256×192 | 1×1 | Nativas: 256×192 |
| SG4 | 64×32 | 4×6 | 256×192, corrigidas |
| SG8 | 64×64 | 4×3 | 256×192, corrigidas |
| SG12 | 64×96 | 4×2 | 256×192, corrigidas |
| SG24 | 64×192 | 4×1 | 256×192, corrigidas |

No SG24, raio lógico R corresponde aproximadamente a raios nativos R/4 na
horizontal e R na vertical. A largura física de cada pixel compensa essa
diferença. SG24 é 64×192: 256/4=64. O manual técnico documenta essa
[geometria dos semigráficos](https://www.bighole.nl/pub/mirror/homepage.ntlworld.com/kryten_droid/coco/coco_tm_s3.htm).

As linhas usam coordenadas nativas ou tabelas de transformação 256×192, evitando
multiplicar/dividir coordenadas em cada passo. Círculos/elipses usam uma tabela
de quadrados e limites por linha, emitindo intervalos de pixels sem testar toda
a área do retângulo. Essas otimizações preservam os pixels das primitivas.

O teclado é consultado a cada **oito passos de linha**, **linha nativa de
círculo** e **bloco de 256 bytes copiado**. Uma tecla de controle pode cancelar
a primitiva oculta; o quadro incompleto é descartado. Enter apresenta apenas a
mudança de paleta antes de continuar o desenho. A espera de apresentação dura
até o próximo VSYNC; o desenho inteiro não precisa caber num VBlank.

Compile e teste:

```sh
python3 tools/build_graphics_random.py --output build/graphics-random
python3 tools/test_graphics_random.py --build build/graphics-random --output build/graphics-random-check --publish
```

Aplicação e primitivas usam **O2 + fat LTO**, uma unidade de geração. Os pacotes
de firmware e vídeo usam `opt-level="z"` para caber abaixo da ROM junto com os
dois buffers. Não há heap nem fontes. O binário em disco inclui as tabelas e o
espaço entre suas seções; seu tamanho não corresponde ao código executável.

Monte `build/rust-coco-graphics-random.dsk` no drive 0 e execute `RUN"DEMO"`.
No Windows: `L:\home\muriloq\rust-6809\build\rust-coco-graphics-random.dsk`.

No XRoar Online, abra [a configuração com pixels quadrados](https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz) e monte o
mesmo DSK. A opção **60Hz Scaling** estica verticalmente a imagem NTSC em 20%;
desative-a para usar a hipótese de pixels quadrados do PMODE 4. Em uma captura
de referência, um círculo nativo de 155×155 virou 310×372 com a opção ligada e
310×310 com ela desligada, sem alterar os bytes de vídeo. A opção também afeta
os demais modos. Esse comportamento é documentado no [manual do XRoar](https://www.6809.org.uk/xroar/doc/xroar.pdf#page=35).

O perfil `--graphics-double-buffer` usa `PCLEAR 8:CLEAR 200,&H43FF`:

| Região | Uso |
|---|---|
| `$0E00..$25FF` / `$2600..$3DFF` | Dois buffers de 6 KiB |
| `$3E00..$43FF` | Programa/variáveis BASIC e pilha |
| `$4400..$497F` | até 1.408 bytes de tabelas do modo ativo |
| `$4C00..$4C1D` | Diagnóstico do desenho |
| `$4D00..$4DFF` | Direct page |
| `$4E00..$7FFF` | Código/dados; limite conferido pelo linker |

A feature `coco-graphics/lowram-lut` coloca as tabelas na seção reservada por
esse perfil; não a use com outro linker sem reservar essa região. Os nove
binários são overlays, e somente o modo ativo permanece carregado. A área de
trabalho do firmware abaixo de `$0E00` e a ROM mapeada são preservadas.

O teste geométrico mede os diâmetros em unidades físicas, tolerando a
quantização de um pixel nativo. O teste de execução compara todos os bytes
de vídeo com um oráculo Python independente,
usa teclas reais para o menu e para interromper círculos, protege o buffer
visível com watchpoint, confere VSYNC e a restauração de BASIC/IRQ/pilha. Os
tempos de desenho ficam em `timings.json`. Para testar HDB-DOS, acrescente
`--storage hdbdos-floppy`.

## English

Live CoCo 1/2 Disk BASIC/HDB-DOS demo using actual `coco-graphics` primitives.
The menu selects **PMODE 0–4 (1–5), SG4 (6), SG8 (7), SG12 (8), SG24 (9)**;
**0** exits. During drawing, **Space** selects the next mode, **Enter** changes
palette, **M** returns to the menu and **Q/Esc/Break** exits to BASIC.

Square-pixel modes use native coordinates: 128×96 in PMODE 0/1 and 256×192
in PMODE 4. Other modes use a 256×192 logical canvas mapped to their native
resolution for a 4:3 display. SG24 is 64×192 with 4×1 reference dots per pixel:
a logical radius R becomes R/4 horizontally and R vertically in native units.
The mode table above lists every physical pixel shape. Two buffers present
complete images at VSYNC. Shapes accumulate. Black strokes erase, and SG `RecolorGroup` can
recolor neighboring pixels sharing an attribute. Radius is 1–40 (1–20 at 128×96); circles can
clip at screen edges. A reproducible 16-bit LFSR restarts per mode.

Lines use transformed-coordinate lookup tables. Ellipses use a square table and
row spans, retaining identical pixels while avoiding per-pixel wide arithmetic
across the entire bounding box. Input is polled every eight line steps, every
native ellipse row and every 256 copied bytes. Control keys can abort a hidden
primitive without showing partial work; Enter presents the palette change first.
Only the completed buffer swap waits for VSYNC. There are no artificial delays.

The commands above build and test nine overlays. Application and drawing use
O2/fat LTO; firmware/display packages use size optimization to fit below ROM.
There is no heap or font data. The memory table above describes both buffers,
BASIC/stack reservation, up to 1,408 bytes of mode-specific tables, DP and code.
`lowram-lut` requires a linker reserving its section, as this profile does.

Geometry tests compare physical diameters, allowing native-pixel quantization.
Execution tests verify full framebuffers, real keyboard/menu input, cancellation, VSYNC
page flips, front-buffer write protection and BASIC/IRQ/stack restoration.
Add `--storage hdbdos-floppy` for HDB-DOS. Draw timings are saved as JSON.
Mount the published DSK in drive 0 and run `RUN"DEMO"`.

For XRoar Online, use [the square-pixel URL](https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz). Disable **60Hz Scaling**
when validating this 4:3 active-image geometry. Its default NTSC vertical stretch
is 20%: a reference circle measured 310×372 with scaling and 310×310 without it,
while VRAM stayed identical. See `tools/test_xroar_pixel_aspect.py` for the browser
regression using the stationary PMODE 4 circle/font reference disk.
