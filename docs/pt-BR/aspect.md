[Português](../pt-BR/aspect.md) · [English](../en/aspect.md)

# Coordenadas e proporção 4:3

A resolução nativa descreve endereços, não o formato físico do pixel. A correção assume que a área ativa da imagem ocupa um retângulo 4:3; bordas do televisor e geometria de um monitor específico não são medidas automaticamente.

`surface.canvas(policy)` expõe uma área lógica 256×192. As conversões são `x_nativo = x_lógico*WIDTH/256` e `y_nativo = y_lógico*HEIGHT/192`, com arredondamento de bordas e recorte. PMODE 0/1 reduzem os dois eixos igualmente; PMODE 2/3 reduzem apenas o horizontal; SG24 reduz o horizontal por quatro. Nenhum framebuffer adicional é necessário.

| Modo | Largura/altura física de um pixel nativo |
|---|---:|
| PMODE 0/1/4 | 1 |
| PMODE 2/3 | 2 |
| SG4 | 2/3 |
| SG8 | 4/3 |
| SG12 | 2 |
| SG24 | 4 |

Um quadrado lógico de 32×32 em PMODE 3 ocupa aproximadamente 16×32 pixels nativos e tem proporção física quadrada. Um círculo SG24 usa muito mais linhas que colunas nativas para aparecer circular. [Exemplo completo](../../examples/graphics-aspect/src/lib.rs).

`native_canvas(policy)` desliga a correção. As operações de `Surface`, inclusive pares SG24, permanecem nativas. Não se altera a dimensão física do modo nem a configuração do SAM para corrigir proporções.

## Saída do XRoar

Para conferir pixels quadrados no XRoar Online, use [este endereço](https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos&-no-vo-scale-60hz) ou
desative **60Hz Scaling**. Por padrão, o vídeo de 60 Hz é esticado verticalmente
em 20%, como documentado no [manual do XRoar](https://www.6809.org.uk/xroar/doc/xroar.pdf#page=35). Isso é uma transformação
da saída do emulador: um círculo de 155×155 na RAM foi medido como 310×372 com
a opção e 310×310 sem ela. Os bytes de vídeo não mudam. O teste de navegador
`tools/test_xroar_pixel_aspect.py` confere as duas capturas contra a mesma RAM.

## Texto

Fontes bitmap são desenhadas com a mesma escala lógica nos dois eixos. O zoom automático é o maior entre `ceil(256/WIDTH)` e `ceil(192/HEIGHT)`. Um zoom explícito menor é rejeitado. A baixa resolução ainda impõe quantização; a correção não cria detalhes ausentes no hardware.

O console tipado exige dimensões de célula nativas inteiras e valida se o número de colunas cabe. Por exemplo, PMODE 3 com fonte 4×8 forma 32×12 células corrigidas, enquanto PMODE 4 com 5×8 forma 51×24. Fontes SG 2×6 nos SG8/12/24 formam 32×8 células corrigidas. SG4 oferece um console bitmap corrigido de 21×5 com o preset 2×6; 32 colunas não cabem.

Glifos nativos VDG não passam por redimensionamento: permanecem 32×16. Fontes editáveis mantêm suas dimensões; substituir as métricas requer reconstruir o renderizador. Isso protege tanto o buffer quanto a limpeza do cursor.

## Geometria compartilhada do modo

`VideoMode::GEOMETRY` / `PixelGeometry::for_mode(mode)` centraliza `pixel_dots()`,
`is_square()`, `logical_size()` e `square_dot_scale()`.
`surface.display_canvas(policy)` usa coordenadas nativas em PMODE 0/1/4 e a grade
256×192 nos demais modos. A aplicação não precisa duplicar condições por modo.
`canvas(policy)` mantém a referência fixa; `native_canvas(policy)` não transforma.
A escala adicional do emulador é configurada separadamente, conforme explicado acima.

`Font::for_console()` restringe minúsculas/negrito a 5×7, preservando capacidades
explicitamente desativadas. `Font::console_small()` e `Font::console_standard()`
fornecem presets pt-BR com `fonts` habilitada.
`ConsoleMetrics::new(&font, M::GEOMETRY, pitch)` calcula pontos quadrados, margem
direita, linha vazia abaixo do corpo, linha contínua de sublinhado e margem
inferior. `coco-console::RasterRenderer` usa essas mesmas métricas.
