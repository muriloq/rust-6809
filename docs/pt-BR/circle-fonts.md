[Português](../pt-BR/circle-fonts.md) · [English](../en/circle-fonts.md)

# Círculo e quatro fontes

Demonstração separada em PMODE 4, 256×192, com fundo verde e tinta preta.
As fontes monoespaçadas de 32, 40, 41 e 51 colunas aparecem **juntas na mesma
tela**, cada uma com “Olá, Crustáceos!”, centralizada e identificada.
Todas as origens de caracteres têm x par e há pelo menos um pixel de margem
entre células. 40/41 compartilham o bitmap 5×8 e avanço de seis pixels; são
duas convenções de grade, não tamanhos fracionários de pixel.

O círculo de contorno é centrado em **(128, 96)**, com raio arredondado de
**77 pixels**, conforme `192 × 0,4 = 76,8`. Ele cabe inteiro, preserva a
proporção 4:3 e não se sobrepõe à tinta dos textos. Não há rolagem, troca de
páginas ou cores aleatórias. Qualquer tecla retorna ao BASIC.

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


```sh
python3 tools/build_circle_fonts_demo.py --output build/circle-fonts-demo
python3 tools/test_circle_fonts_demo.py --build build/circle-fonts-demo \
  --output build/circle-fonts-check --publish
```

[Cargo.toml](../../examples/circle-fonts/Cargo.toml) · [Rust](../../examples/circle-fonts/src/lib.rs) · [Scene builder](../../examples/circle-fonts/build.rs) · [Pixel tests](../../tools/test_circle_fonts_demo.py)

PT: O link desliga “View → 60Hz scaling”, que alongaria o círculo verticalmente. Se usar outra sessão, desmarque essa opção para pontos quadrados.
