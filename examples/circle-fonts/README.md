# Olá, Crustáceos! — círculo e quatro fontes / circle and four fonts

PT: Demonstração separada em PMODE 4, 256×192, com fundo verde e tinta preta.
As fontes monoespaçadas de 32, 40, 41 e 51 colunas aparecem **juntas na mesma
tela**, cada uma com “Olá, Crustáceos!”, centralizada e identificada.
Todas as origens de caracteres têm x par e há pelo menos um pixel de margem
entre células. 40/41 compartilham o bitmap rust-coco 5×7 e avanço de seis pixels; são
duas convenções de grade, não tamanhos fracionários de pixel.

O círculo de contorno é centrado em **(128, 96)**, com raio arredondado de
**77 pixels**, conforme `192 × 0,4 = 76,8`. Ele cabe inteiro, preserva a
proporção 4:3 e não se sobrepõe à tinta dos textos. Não há rolagem, troca de
páginas. O fundo inicial é verde; C alterna polaridade e conjunto de cores. C muda as cores; Esc/Break retorna ao BASIC.

Abra <https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz>.
Em **File → Drive 1 → Insert…**, escolha `circle-fonts.dsk` (ou
`rust-coco-circle-fonts.dsk`), depois digite `DIR` e `RUN "DEMO"`.
O primeiro drive da página é o drive 0 do BASIC. Não use HD 0 para `.dsk`.
Com HDB-DOS e controlador de disquete: `DRIVE OFF`, `DRIVE 0` e `RUN "DEMO"`.
A imagem IDE separada `circle-fonts.img` exige controlador e ROM HDB-DOS
compatíveis: conecte em HD 0 e use `DRIVE ON`, `DRIVE 0`, `RUN "DEMO"`.

A cena fixa é construída no host com `coco-graphics`, inclusive `Canvas::circle`,
e pintada no CoCo com máscaras nativas comprimidas. Não exige heap nem um
segundo framebuffer. RAM de vídeo: 6144 bytes em $0E00. ROM e área de trabalho
do DOS são preservadas. O2, LTO completo, uma unidade de geração, panic abort,
remoção de seções não usadas e ausência de depuração/asserts de overflow.

EN: Separate PMODE 4 demo: all four monospaced font layouts (32/40/41/51)
on **one** green screen, black text, and a centered outline circle. Radius
is 77 pixels, rounded from `192 × 0.4`, at (128,96). The circle stays entirely
on-screen; text ink does not overlap its outline. Character origins have
even x coordinates. 40/41 use the same rust-coco 5×7 bitmap with six-pixel advances.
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

Fonts / fontes: original rust-coco 5×7 (MIT OR Apache-2.0) in 32/40/41
layouts and all headers; Another Tiny Pixel Font 3×5 (CC0-1.0), with the
PT-BR accent extension in an eight-row cell, in 51 columns. The 5×7 font uses
a one-row cedilla; the 32-column cell adds two blank columns without stretching.
`OFL.TXT` and `FONTS.TXT` are included on disk; source hashes are in
`fonts/sources.json`. Tiny5 Mono remains available separately in the library.
