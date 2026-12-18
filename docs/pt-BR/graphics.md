[Português](../pt-BR/graphics.md) · [English](../en/graphics.md)

# coco-graphics

`Surface<M>` representa bytes nativos com empréstimo exclusivo, não um dispositivo. O tipo `M` escolhe geometria, cor e kernel. `Surface::new` valida o tamanho e limpa; `from_bytes` preserva os dados e valida o formato. O prefixo `BUFFER_BYTES` é usado e o restante não é alterado.

| Modo | Resolução | Bytes | Bits/pixel ou grupo |
|---|---|---:|---|
| PMODE 0 | 128×96 | 1536 | 1 |
| PMODE 1 | 128×96 | 3072 | 2 |
| PMODE 2 | 128×192 | 3072 | 1 |
| PMODE 3 | 128×192 | 6144 | 2 |
| PMODE 4 | 256×192 | 6144 | 1 |
| SG4 | 64×32 | 512 | 2×2 |
| SG8 | 64×64 | 2048 | 2×1 |
| SG12 | 64×96 | 3072 | 2×1 |
| SG24 | 64×192 | 6144 | 2×1 |

PMODE 0/2/4 usam `BinaryColor::{Off,On}`. PMODE 1/3 usam `Index2::new(0..3)`; valores fora da faixa retornam `None`. As cores físicas dependem do CSS na exibição. `Ink` usa Green=0, Yellow=1, Blue=2, Red=3, Buff=4, Cyan=5, Magenta=6 e Orange=7. `SgColor` distingue preto de uma tinta acesa. RGB exige uma política externa de quantização.

## Memória e acesso raw

Em bitmaps de 1 bpp, o pixel da esquerda ocupa o bit mais alto. Em 2 bpp, ocupa o par mais alto. O stride é `WIDTH/8` ou `WIDTH/4`.

Em SG4, o offset é `(y/2)*32+x/2`; os bits 3/2 representam os blocos superiores e 1/0 os inferiores. Um atributo de cor serve aos quatro blocos. `write_group` recebe coordenadas de grupo e máscara de quatro bits.

Nos SG8/12/24, o offset é `y*32+x/2`. Um byte corresponde a dois pixels da mesma linha lógica, com uma tinta compartilhada. `write_group` usa máscara lógica de dois bits; `write_pair` recebe `left` e `right`. Os kernels duplicam os bits nas metades SG4: nenhum=`0`, esquerdo=`0x0A`, direito=`0x05`, ambos=`0x0F`, sempre com bit 7 e tinta nos bits 6–4. SG8/12 repetem cada linha lógica por três/duas scanlines; SG24 lê uma nova linha em cada scanline.

`into_raw()` consome a superfície e permite bytes arbitrários. `RawSurface::surface<M>()` só volta ao desenho tipado após validar tamanho e formato. Glifos alfanuméricos misturados não são dados SG canônicos. Para mudar de texto raw para bitmap SG, inicialize uma superfície nova ou forneça bytes canônicos.

## Conflitos de cor

| Política | Resultado de pedir azul num grupo vermelho |
|---|---|
| `RecolorGroup` | A nova tinta vence; vizinhos acesos podem ficar azuis |
| `PreserveGroupColor` | Grupo ocupado mantém vermelho; o novo pixel usa essa tinta |
| `RejectConflict` | Erro se um vizinho aceso precisar mudar de cor |

`try_set_pixel` usa rejeição explícita. `set_pixel_recoloring_pair` permite recolorir o vizinho. Preto desliga somente o pixel solicitado e conserva a tinta dos demais. Um erro não altera o grupo conflitante; uma operação composta ou `DrawTarget` pode já ter desenhado grupos anteriores. Não há rollback global nem buffer oculto. A ordem de desenho pode influenciar a tinta final.

`clear` e escrita nativa de grupos substituem unidades completas. Cópias alinhadas transferem grupos completos e seus atributos com semântica de `memmove`; bordas não alinhadas usam a política. Isso não equivale a preservar a tinta antiga de um grupo inteiramente substituído.

## Operações

- `pixel`, `set_pixel` nos bitmaps e `write_pixel` com política trabalham em coordenadas nativas e retornam erro fora da superfície.
- `span` preenche `[x,x+width)` numa linha; interiores alinhados usam kernels de bytes.
- `copy_within` valida origem, destino e tamanho antes de copiar, inclusive com sobreposição.
- `Canvas` oferece `pixel`, `line`, `rect`, `fill_rect`, `circle`, `ellipse`, `bitmap` e `text`, com recorte.
- Retângulos são semiabertos. Elipses admitem dimensões até o canvas; a posição pode ficar parcialmente fora dele. Círculos usam diâmetro `2*r+1`.
- Bitmaps de máscara usam bits MSB, stride explícito e fundo opcional transparente. Não são imagens RGB.
- `AnySurface` oferece seleção dinâmica com `DynamicColor`; cor incompatível retorna `ColorMismatch`. O despacho ocorre por operação, mas incluir vários modos pode aumentar o programa vinculado. Prefira superfícies tipadas em programas pequenos.

## Fontes e erros

`Font` empresta linhas MSB com até oito pixels de largura e altura de 1 a 32. `new` aceita dados somente leitura; `from_mut`, `set_glyph` e `data_mut` permitem edição. Glifos ausentes usam `?` se ele existir, caso contrário ficam vazios. A feature `fonts` fornece variantes ASCII de 4/5/6/8 pixels e alturas 8/12, além da fonte SG de 2×6.

Erros: `BufferTooSmall`, `InvalidInput`, `NonCanonical`, `ColorConflict`, `ColorMismatch` e `Unsupported`. Nenhuma operação aloca. A memória deve continuar válida e exclusiva enquanto emprestada.

## embedded-graphics opcional

A feature `embedded-graphics` adiciona `embedded-graphics-core`, sem habilitá-la no runtime. Bitmaps implementam `DrawTarget` diretamente; semigráficos o implementam através de `Canvas` com política. `clear`, `fill_solid` e `fill_contiguous` têm implementações específicas. Cores de pixels recortados ainda são consumidas de um preenchimento contíguo. Veja [o programa completo](../../examples/graphics-embedded/src/lib.rs).

## Dados ampliados das fontes bitmap

Os presets agora cobrem os códigos 32–255 (`FONT_FIRST=32`, `FONT_GLYPHS=224`): ASCII/minúsculas, acentos pt-BR e algumas letras latinas acentuadas adicionais. Os demais códigos estendidos usam `?`; U+00A0 é branco. Os dados MSB-first continuam editáveis com `Font::from_mut`/`set_glyph`, inclusive posições como 0xE3 (`ã`). As tabelas ocupam 1792 bytes com altura oito, 2688 com altura doze e 1344 em 2×6. Apenas presets referenciados são vinculados. Fontes próprias mantêm o intervalo fornecido explicitamente, sem síntese automática de acentos. Programas com arrays de tamanho fixo precisam atualizar os tamanhos ou inferi-los do preset.
