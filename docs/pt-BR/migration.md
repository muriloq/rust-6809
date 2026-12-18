[Português](../pt-BR/migration.md) · [English](../en/migration.md)

# Migração da API

| Antes | Agora |
|---|---|
| `coco_runtime::console::Terminal` | `coco_console::Terminal` |
| Trait `console::Display` | `coco_console::CellRenderer` |
| Renderizadores e fontes no runtime | Renderizadores em console; `Font` em graphics |
| `HdbDisplay`/`Os9Display` recebem renderizador | Guards em video possuem memória/dispositivo, sem células ou fontes |
| `Mode` escolhe pixels num único renderer | `Surface<M>` e `BitmapRenderer<M,B>` selecionam kernels estáticos |
| Features runtime `console-pmode`, `console-sg`, `console-fonts` | Features console `video`, `bitmap`, `fonts` |
| Cor SG implícita | Política explícita ao construir canvas/renderizador |
| Geometria bitmap sem correção | Canvas lógico 256×192 e fontes com proporção corrigida |

`coco_runtime::io::Console` e streams simples continuam no runtime. Não adicione graphics a um programa que só usa arquivos ou `stdout`.

Nos bitmaps, construa `MemoryBuffer` para RAM ou um guard de vídeo para exibição; passe-o a `BitmapRenderer::<Modo,_>::from_video`. Para glifos VDG em semigráficos use `NativeGlyphRenderer`; para VDG básico sem dependências gráficas use `NativeVdgRenderer`.

O pacote do viewer passa a `coco-console-demo`, evitando colisão com o crate `coco-console`. Seus argumentos `columns40`, `columns42`, `columns51` e `os9-level2` continuam explícitos. A API não oferece 80 colunas.

As dimensões de célula e o número de linhas bitmap podem mudar pela correção de proporção. Consulte as dimensões do renderizador em vez de assumir 24 linhas em todos os modos. Forneça canvas com `logical_columns * visible_rows` células.

O runtime não reexporta o novo console: isso introduziria dependências indesejadas. Atualize imports, manifestos e locks; compile com o wrapper do projeto. Os relatórios antigos continuam como evidência histórica de suas fontes originais.
