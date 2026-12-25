[Português](../pt-BR/console.md) · [English](../en/console.md)

# coco-console

`Terminal<R: CellRenderer>` implementa um terminal sem heap. O estado ANSI, cursor e conteúdo lógico não dependem de gráficos. `CellDisplay` serve para RAM/testes; `NativeVdgRenderer` usa os glifos VDG. `Os9TextScreen` permite texto nativo através de memória mapeada sem depender de graphics.

Com `video`, `NativeGlyphRenderer` mantém 32×16 nos SG4/8/12/24 repetindo os bytes de glifo pelas linhas de fetch. Esses bytes são raw, não pixels SG canônicos. Com `bitmap`, prefira `BitmapRenderer<M,B>`: o modo é estático e apenas seus kernels são vinculados. `TextRenderer`/`Framebuffer` permitem seleção dinâmica, mas incluir todos os modos pode exceder a RAM DECB; são conveniências, não a escolha para programas pequenos.

## Estado e saída

`Terminal::new(renderer)` não guarda uma segunda grade. `with_canvas(renderer, logical_columns, cells)` recebe memória do chamador de pelo menos `logical_columns*visible_rows` células e inicializa o prefixo. `with_canvas_size(renderer, Size::new(colunas, linhas), cells)` também retém linhas fora da janela; as duas dimensões lógicas devem cobrir a tela. Cada `Cell` ocupa três bytes. Coordenadas Rust são zero-based, `(column,row)`; ANSI usa base um.

A API oferece limpeza e apagamento, posicionamento absoluto/relativo, salvar/restaurar cursor, visibilidade, caracteres, strings, linhas, inserção/remoção de caracteres e linhas, margens de rolagem, estilo, redesenho, flush, reset e close. `put_char(u8)` não interpreta escapes; `write_bytes`/`write_str` interpretam. `core::fmt::Write` aceita `write!`/`writeln!`.

`batch().at(...).text(...).down(...).left(...).finish()` executa imediatamente, mantém o primeiro erro e ignora os comandos seguintes. Não monta uma string intermediária. `.literal(texto)` emite glifos UTF-8/Latin-1 sem interpretar controles ou ANSI; `.style(estilo)` aplica atributos explicitamente. Escrita pode ser parcial quando ocorre erro. `reset` e `redraw` oferecem recuperação quando a grade retida está disponível.

`write_str`, `write_char` e a formatação Rust decodificam escalares UTF-8 e mapeiam U+0000–U+00FF para códigos de glifo de um byte. Assim, `"ação, café, português"` usa uma célula por letra. `write_bytes` continua orientado a bytes (códigos Latin-1 e ANSI), sem decodificação UTF-8 incremental. Escalares fora da faixa viram `?`; acentos combinantes decompostos não são normalizados. Na entrada, `read_char` converte um byte em `char` Rust. Os renderizadores VDG nativos preservam o conjunto do hardware.

## Rolagem, quebra e panning

Rolagem automática e quebra de linha são independentes e começam habilitadas. A quebra é adiada até o próximo caractere imprimível após a última coluna. Desabilitá-la permite linhas lógicas maiores que a tela quando há canvas. Ao atingir o limite lógico, novos caracteres são recortados até um movimento, CR ou LF.

Panning é manual nos dois eixos e não move o cursor lógico nem apaga células. Use `pan_left`/`pan_right`, `pan_up`/`pan_down` ou `set_viewport_column`/`set_viewport_row`. Os limites seguem a grade retida; o cursor fora da janela fica oculto. Panning exige canvas retido. Não há seguimento automático do cursor nem histórico além dessa grade.

`set_word_wrap(true)` reorganiza as linhas retidas por palavras na largura visível, preservando glifos e estilos. Palavras maiores que a janela são divididas. Essa opção de visualização começa desligada e é independente de `set_line_wrap`, que controla a escrita no limite lógico direito. O panning vertical passa a contar linhas visuais e o horizontal fica em zero. Alternar word wrap volta ao canto superior esquerdo; desligá-lo restaura o formato original das linhas. Não se aloca uma segunda cópia do texto. O exemplo interativo usa as quatro setas para panning e W para word wrap.

LF vai para coluna zero da próxima linha. Na última linha da região, rolagem automática desloca o conteúdo e limpa a última. Com rolagem desligada, LF permanece na última linha, coluna zero, e a próxima escrita sobrescreve o conteúdo sem apagar o restante. Rolagens explícitas continuam funcionando. `set_scroll_region(top..bottom)` usa fim exclusivo e mantém cabeçalho/rodapé externos fixos.

## ANSI/VT100 prático

| Escape | Operação |
|---|---|
| `CSI n A/B/C/D` | Cima/baixo/direita/esquerda; omitido ou zero = 1 |
| `CSI n E/F/G`, `CSI n d` | Próxima/anterior linha, coluna absoluta, linha absoluta |
| `CSI row;column H/f` | Posição absoluta |
| `CSI 0/1/2 J/K` | Apagar até fim/início/tudo da tela ou linha |
| `CSI n S/T` | Rolar para cima/baixo |
| `CSI n @/P/X`, `CSI n L/M` | Inserir/remover/apagar caracteres; inserir/remover linhas |
| `CSI top;bottom r` | Margens inclusivas ANSI; sem parâmetros restaura a região |
| `ESC 7/8`, `CSI s/u` | Salvar/restaurar cursor e estilo |
| `ESC D/E/M` | Index, next line, reverse index |
| `CSI ?7 h/l`, `CSI ?25 h/l` | Quebra de linha e visibilidade do cursor |
| `CSI ... m` | SGR 0, 1/22, 4/24, 7/27, 30–37/39, 40–47/49 |
| `ESC c` | Reset e limpeza |

Em strings Rust, ESC é `\x1b`; por exemplo, `"abc\x1b[2B\x1b[30Ddef"`. Sequências podem atravessar escritas. O parser limita CSI a oito parâmetros de 16 bits e 64 bytes. Reconhece CR, LF/VT/FF, BS, HT de oito colunas e BEL; ignora strings de controle suportadas até terminador. Não é emulação completa de xterm/VT100: não há mouse, tela alternativa ou relatórios de terminal.

## Fontes, cores e colunas

`BitmapRenderer::<M,_>::from_video(video,font,columns,policy)` exige política explícita. O número de colunas é 21, 32, 40, 42 ou 51 e deve caber com a [correção de proporção](aspect.md). Use fontes 8/6/5×8 ou ×12 para PMODE 4; PMODE 3 normalmente usa 4×8/12. Fontes SG de 2×6 mantêm 32 colunas com menos linhas.

`AnsiPalette` torna explícita a aproximação das oito cores ANSI: índices 0/1 no monocromático, 0..3 nos PMODEs coloridos e preto/tintas no SG. Seus arrays são validados por `set_palette`. Inversão troca primeiro plano e fundo; negrito e sublinhado são aproximações bitmap. Glifos nativos têm suporte limitado a atributos.

`font_mut` edita bytes de glifos. Alterar largura/altura torna o próximo desenho inválido; o cursor usa as métricas originais para restauração segura. O cursor de software é reversível e removido antes de cópias e desenhos.

`cell(column,row)` retorna `None` sem canvas retido ou fora dos seus limites. Coordenadas e panning são limitados à grade; tamanhos e regiões inválidos retornam `InvalidInput`. Operações de desenho após `close()` retornam `Closed`; fechar novamente é permitido. Operações não suportadas pelo renderizador e falhas de I/O são propagadas por `Error`. Use `close()` explícito para observar falhas na restauração dos recursos.

## Entrada

`Keyboard<I>` oferece `try_read_byte/char/key`, `read_byte/char/key`, `input_ready`, `finish_escape`, `read_line` e `close`. `None` significa ausência momentânea de byte; EOF é `UnexpectedEof`. `read_line` usa buffer fornecido, sem eco, reconhece Enter/backspace/delete e informa Enter, EOF ou buffer cheio.

Escolha `KeyEncoding::ColorBasic`, `Os9` ou `Ansi`. Códigos nativos de setas são normalizados; bytes crus continuam acessíveis. Alguns códigos se sobrepõem a caracteres de controle. A leitura ANSI retém sequências fragmentadas; a aplicação pode encerrar Escape isolado após seu timeout com `finish_escape`. A leitura bloqueante usa três períodos de idle.

`FirmwareInput` retém lookahead de um byte para prontidão. `Os9Input` exige caminho SCF exclusivo, usa `SS.Ready`, leitura raw e restaura opções ao fechar. `ReaderInput` permite leitura bloqueante de arquivos/pipes; não inventa prontidão não bloqueante para eles.

Veja [o viewer completo](../../examples/console-demo/src/lib.rs), [texto nativo](../../examples/console-native/src/lib.rs) e [fonte editável](../../examples/console-fonts/src/lib.rs).

## Texto bitmap, pt-BR e 42 colunas

Os presets do terminal incluem minúsculas próprias e acentos pt-BR, incluindo `áàâãéêíóôõúüç` e formas maiúsculas. O preset SG 2×6 é deliberadamente grosseiro: a baixa resolução pode fundir detalhes, mas existem glifos acentuados em vez de fallback `?`. Os renderizadores bitmap do terminal aplicam negrito (dilatação horizontal de um pixel) quando a fonte o anuncia e desenham o sublinhado na última linha de tinta. Isso cobre PMODE 4 em 32 colunas, PMODE 0–3 e texto bitmap SG8/12/24 quando a fonte cabe, além de PMODE 4 em 40/42/51 colunas. SG4 oferece um terminal bitmap de 21 colunas com seu preset 2×6 corrigido; ele não comporta 32 colunas. Renderizadores com glifos VDG nativos, inclusive os repetidos em SG, mantêm suas limitações.

No PMODE 4, 40 e 42 colunas usam células de seis pixels e deixam 16 ou quatro pixels livres à direita, respectivamente; 32 usa oito pixels e 51 usa cinco. A opção de 42 colunas é exclusiva do PMODE 4. Com altura oito são 24 linhas; com altura doze são 16 linhas. Os atributos ficam recortados na própria célula, inclusive na última coluna.

```rust
terminal.write_str("ação \x1b[1mNEGRITO áéíóú\x1b[22m \x1b[4msublinhado çãõ\x1b[24m")?;
terminal.write_str("\x1b[1;4mNegrito e sublinhado\x1b[0m")?;
```

Os mesmos atributos podem ser usados com `Style::set_bold` e `Style::set_underline` em chamadas diretas a `draw_cell`. SGR 22/24 desligam apenas o atributo correspondente; SGR 0 reinicia o estilo. Veja o [viewer completo](../../examples/console-demo/src/lib.rs) e a [prévia da fonte](../assets/ptbr-font-5x8.png).

O preset bitmap de 21 colunas centraliza sua grade horizontalmente, inclusive
no SG4. Ele oferece as mesmas operações de desenho, cópia e cursor das outras
larguras. Veja a [demonstração gráfica HDB-DOS](graphics-tour.md).

As fontes podem reservar margens de fundo com `Font::with_margins(direita, inferior)`. As métricas da célula permanecem iguais; `ink_width`/`ink_height` excluem as margens. Os dois renderizadores bitmap limitam os glifos, negrito e sublinhado à área de tinta. O disco interativo inclui uma coluna e uma linha vazias, mostra `WRAP:ON/OFF` numa linha separada e preserva W ao mudar a fonte com S. SG12/24 usam 16 ou 10 colunas para acomodar glifos legíveis com espaçamento.

## Janelas de documentos centralizadas

`document::DocumentView` empresta um array de `TextLine`, com referência ao texto,
estilo e política de quebra por linha. As strings originais permanecem intactas,
inclusive fora da janela. `TextLine::verbatim` preserva as linhas dos desenhos
ASCII. Linhas curtas ficam centralizadas; o documento também é centralizado na
vertical quando cabe. `pan(dx,dy)` move somente a janela. `set_word_wrap`
preserva a linha/coluna original no topo e recupera o deslocamento horizontal
anterior ao desligar a quebra. A entrada é texto UTF-8/Latin-1 por linha;
`Terminal` oferece interpretação de fluxo ANSI e caracteres de controle.

O desenho recebe caches do chamador: bytes de glifos e linhas `LineState`.
Inicialize as linhas com `LineState::EMPTY`. Após preencher a tela com
`Cell::BLANK`, `reset_cache_after_clear` permite ignorar margens vazias no
primeiro desenho. `draw` retorna a quantidade de células alteradas; glifos e
estilos efetivos iguais não geram chamadas de desenho. Comprimentos e contagem
de linhas reorganizadas ficam em cache. Veja o [programa completo](../../examples/console-demo/src/lib.rs)
e os layouts no [guia do demo](../../examples/console-demo/README.md).

`display::RasterRenderer<M,B>` fornece moldura em pixels nativos e um caminho
rápido de glifos em ASM 6809 para esses documentos. Usa escalas inteiras para
pontos quadrados, um pixel vazio abaixo do glifo, uma linha de decoração e outro
pixel vazio ao final. Aceita passos 4/6/8; a grade visível se ajusta para manter
a origem centralizada e par. SG8 usa 3×4 pixels nativos por ponto da fonte.
O índice 0 usa o fundo configurado; índices 1–7 usam a tinta. Nos semigráficos,
uma das duas cores deve ser preto. `clear_screen` cobre todos os bytes físicos.
`recolor` transforma todos os bytes entre pares contrastantes de cores sem
redesenhar o texto; a tela atual deve usar o par atual. `frame` desenha a moldura
fixa; `update_status` altera somente o indicador. Esse renderizador de documentos
aceita cursor oculto e retorna `Unsupported` para cópia de células ou cursor
visível. `BitmapRenderer` fornece a grade de terminal editável com cursor,
inserção/remoção e paletas ANSI.

`Font::with_capabilities(minusculas,negrito)` declara as capacidades da fonte.
Sem minúsculas, a consulta converte para maiúsculas Latin-1; sem negrito, o
atributo é ignorado. `glyph_rows` resolve glifo/fallback uma vez; os
renderizadores respeitam `ink_width`/`ink_height`. O demo habilita minúsculas e
negrito somente na fonte 5×7. A 3×5 preserva maiúsculas com acentos portugueses.

### Subjanelas e teclado

`display::Subwindow::new(&mut renderer, origin, size)` empresta um retângulo
validado em coordenadas locais. Use o tamanho da subjanela ao criar um
`DocumentView` para que a quebra e a rolagem fiquem dentro dela. Fechar a
subjanela oculta o cursor e atualiza a saída. O renderizador pai continua aberto.

Em Disk BASIC, `platform::MatrixKeyboard` devolve a identidade da tecla física,
o estado de Shift e o byte que o BASIC conseguiu decodificar. A varredura ativa
uma coluna por vez. `KeyRepeat` recebe os ticks do programa e emite
`KeyEvent::Press` ou `KeyEvent::Repeat`. A aplicação escolhe os atalhos, quais
ações podem se repetir e quais eventos emitem som.

### Consulta de atributos

Use `terminal.capabilities()` ou consulte o renderizador configurado por
`CellRenderer::capabilities()`. O resultado considera o modo, o renderizador
e a fonte ativa. Renderizadores externos anunciam zero atributos por padrão.
`CellDisplay` preserva os glifos e atributos originais no buffer de células.

```rust
let caps = terminal.capabilities();
if caps.bold {
    terminal.write_str("\x1b[1mNegrito\x1b[22m")?;
}
```

| Renderizador da demo | Minúsculas | Negrito | Sublinhado | Tracejado | Inverso |
|---|---|---|---|---|---|
| Glifos VDG nativos | Não | Não | Não | Não | Sim |
| Raster PMODE 2/3/4 ou SG8/12/24, fonte compacta | Não | Não | Sim | Sim | Sim |
| Raster PMODE 2/3/4 ou SG8/12/24, fonte 5×7 | Sim | Sim | Sim | Sim | Sim |

Em `BitmapRenderer` e `TextRenderer` com fonte bitmap, as minúsculas e o negrito
seguem os atributos da fonte ativa. Nesse caminho, a margem direita da fonte
permite distinguir o tracejado do sublinhado contínuo. Com glifos nativos, esses
renderizadores anunciam somente vídeo inverso. O raster reserva uma linha de
pixels para a decoração e aplica seu próprio padrão tracejado.

Sublinhado contínuo e tracejado são distintos: `Style::set_underline(true)`
seleciona contínuo e desliga tracejado; `set_dashed_underline(true)` faz o
contrário. Os setters com false desligam o respectivo atributo. `CSI 4 m` e
`CSI 4:1 m` selecionam contínuo; `CSI 4:5 m`, tracejado; `CSI 24 m` e
`CSI 4:0 m` desligam ambos. O contínuo atravessa os espaços entre caracteres do
trecho; o tracejado nativo usa padrão de três pixels acesos e um apagado.
Glifo, espaço inferior, sublinhado e margem final não dividem a mesma scanline.

O renderer raster aplica `Font::for_console()`: a aplicação não precisa repetir
a restrição de minúsculas/negrito a 5×7. `ConsoleMetrics` e `VideoMode::GEOMETRY`
compartilham o cálculo de pontos quadrados e linhas separadas de margem e
sublinhado. O VDG nativo translitera português para as maiúsculas do hardware.
Com `compiled-fonts`, `with_compiled_fonts(regular, bold)` permite ASM opcional
em PMODE 4/40, preservando atributos e usando bitmap nos glifos ausentes. Veja
[o exemplo compilado](../../examples/console-demo/README.md).
