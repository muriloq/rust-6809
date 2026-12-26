# coco-graphics

[Português](../../docs/pt-BR/index.md) · [English](../../docs/en/index.md)

PT: Biblioteca `no_std` para o Tandy Color Computer. Consulte os guias bilíngues para contratos, configuração, limitações por plataforma e programas Rust completos.

EN: A `no_std` library for the Tandy Color Computer. See the bilingual guides for contracts, configuration, platform limitations and complete Rust programs.

- [Referência / API](../../docs/en/api.md)
- [Exemplos / Examples](../../docs/en/examples.md)
- [Validação / Validation](../../docs/en/validation.md)

PT: Código MIT OR Apache-2.0; fontes importadas opcionais preservam CC0-1.0/OFL-1.1. Veja `fonts/sources.json` e as licenças em `fonts/`.

EN: Code is MIT OR Apache-2.0; optional imported font data retain CC0-1.0/OFL-1.1. See `fonts/sources.json` and license files under `fonts/`.

PT: `font::udzu_3x3` oferece a microfonte unicase indicada (domínio público);
`font::FONT_5X7` oferece a fonte Latin-1 original com cedilha de uma linha.
As margens ficam fora do bitmap. EN: `font::udzu_3x3` supplies the selected
public-domain unicase face; `font::FONT_5X7` supplies original Latin-1 glyphs
with a single-row cedilla. Add blank margins outside the bitmap.

PT: `line_with_poll`, `ellipse_with_poll` e `circle_with_poll` recebem um callback
que retorna `true` para cancelar. O retorno `Ok(false)` indica desenho parcial;
use um buffer oculto para descartá-lo. O callback roda a cada oito passos de
linha ou linha nativa de elipse. As elipses usam lookup de quadrados e intervalos;
linhas no espaço lógico 256×192 usam tabelas de transformação. A feature opcional
`lowram-lut` coloca essas tabelas na seção `.coco_lut.*` no 6809: requer um linker
que reserve a região, como `--graphics-double-buffer`. Sem essa feature, as
tabelas seguem o armazenamento normal de dados somente para leitura.

EN: `line_with_poll`, `ellipse_with_poll` and `circle_with_poll` take a callback
returning `true` to cancel. `Ok(false)` means partial drawing; discard the hidden
buffer if needed. The callback runs every eight line steps or native ellipse
row. Ellipses use square lookups and spans; 256×192 logical lines use transform
tables. Optional `lowram-lut` places tables in `.coco_lut.*` on 6809 and requires
a linker reserving that memory, such as `--graphics-double-buffer`. Without that
feature, tables use normal read-only storage.

PT: `VideoMode::GEOMETRY` centraliza o formato dos pixels e a escala de pontos
quadrados. `Surface::display_canvas` usa coordenadas nativas em PMODE 0/1/4 e
referência 256×192 nos demais modos. `Font::for_console`, os presets
`console_small`/`console_standard` e `ConsoleMetrics` compartilham as regras de
minúsculas, negrito, margens e sublinhado com `coco-console`.

EN: `VideoMode::GEOMETRY` centralizes pixel shape and square-dot scaling.
`Surface::display_canvas` uses native coordinates in PMODE 0/1/4 and a 256×192
reference in other modes. `Font::for_console`, `console_small`/`console_standard`
and `ConsoleMetrics` share lowercase, bold, spacing and underline rules with
`coco-console`.
