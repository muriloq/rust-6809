[Português](../pt-BR/console.md) · [English](../en/console.md)

# coco-console

`Terminal<R: CellRenderer>` implementa um terminal sem heap. O estado ANSI, cursor e conteúdo lógico não dependem de gráficos. `CellDisplay` serve para RAM/testes; `NativeVdgRenderer` usa os glifos VDG. `Os9TextScreen` permite texto nativo através de memória mapeada sem depender de graphics.

Com `video`, `NativeGlyphRenderer` mantém 32×16 nos SG4/8/12/24 repetindo os bytes de glifo pelas linhas de fetch. Esses bytes são raw, não pixels SG canônicos. Com `bitmap`, prefira `BitmapRenderer<M,B>`: o modo é estático e apenas seus kernels são vinculados. `TextRenderer`/`Framebuffer` permitem seleção dinâmica, mas incluir todos os modos pode exceder a RAM DECB; são conveniências, não a escolha para programas pequenos.

## Estado e saída

`Terminal::new(renderer)` não guarda uma segunda grade. `with_canvas(renderer, logical_columns, cells)` recebe memória do chamador de pelo menos `logical_columns*visible_rows` células e inicializa o prefixo. Cada `Cell` ocupa três bytes. Coordenadas Rust são zero-based, `(column,row)`; ANSI usa base um.

A API oferece limpeza e apagamento, posicionamento absoluto/relativo, salvar/restaurar cursor, visibilidade, caracteres, strings, linhas, inserção/remoção de caracteres e linhas, margens de rolagem, estilo, redesenho, flush, reset e close. `put_char(u8)` não interpreta escapes; `write_bytes`/`write_str` interpretam. `core::fmt::Write` aceita `write!`/`writeln!`.

`batch().at(...).text(...).down(...).left(...).finish()` executa imediatamente, mantém o primeiro erro e ignora os comandos seguintes. Não monta uma string intermediária. Escrita pode ser parcial quando ocorre erro. `reset` e `redraw` oferecem recuperação quando a grade retida está disponível.

`write_str`, `write_char` e a formatação Rust decodificam escalares UTF-8 e mapeiam U+0000–U+00FF para códigos de glifo de um byte. Assim, `"ação, café, português"` usa uma célula por letra. `write_bytes` continua orientado a bytes (códigos Latin-1 e ANSI), sem decodificação UTF-8 incremental. Escalares fora da faixa viram `?`; acentos combinantes decompostos não são normalizados. Na entrada, `read_char` converte um byte em `char` Rust. Os renderizadores VDG nativos preservam o conjunto do hardware.

## Rolagem, quebra e panning

Rolagem automática e quebra de linha são independentes e começam habilitadas. A quebra é adiada até o próximo caractere imprimível após a última coluna. Desabilitá-la permite linhas lógicas maiores que a tela quando há canvas. Ao atingir o limite lógico, novos caracteres são recortados até um movimento, CR ou LF.

Panning é manual, horizontal e comum a todas as linhas; não move o cursor lógico. O cursor fora da área visível fica oculto. Sem canvas retido, panning não está disponível. Não há seguimento automático do cursor nem histórico oculto.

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

Veja [o viewer completo](../../examples/console/src/lib.rs), [texto nativo](../../examples/console-native/src/lib.rs) e [fonte editável](../../examples/console-fonts/src/lib.rs).

## Texto bitmap, pt-BR e 42 colunas

Todas as fontes bitmap fornecidas incluem minúsculas próprias e acentos pt-BR, incluindo `áàâãéêíóôõúüç` e formas maiúsculas. O preset SG 2×6 é deliberadamente grosseiro: a baixa resolução pode fundir detalhes, mas existem glifos acentuados em vez de fallback `?`. Todos os renderizadores bitmap aplicam negrito (dilatação horizontal de um pixel) e sublinhado (última linha da fonte), isolados ou juntos. Isso cobre PMODE 4 em 32 colunas, PMODE 0–3 e texto bitmap SG8/12/24 quando a fonte cabe, além de PMODE 4 em 40/42/51 colunas. SG4 oferece um terminal bitmap de 21 colunas com seu preset 2×6 corrigido; ele não comporta 32 colunas. Renderizadores com glifos VDG nativos, inclusive os repetidos em SG, mantêm suas limitações.

No PMODE 4, 40 e 42 colunas usam células de seis pixels e deixam 16 ou quatro pixels livres à direita, respectivamente; 32 usa oito pixels e 51 usa cinco. A opção de 42 colunas é exclusiva do PMODE 4. Com altura oito são 24 linhas; com altura doze são 16 linhas. Os atributos ficam recortados na própria célula, inclusive na última coluna.

```rust
terminal.write_str("ação \x1b[1mNEGRITO áéíóú\x1b[22m \x1b[4msublinhado çãõ\x1b[24m")?;
terminal.write_str("\x1b[1;4mNegrito e sublinhado\x1b[0m")?;
```

Os mesmos atributos podem ser usados com `Style::set_bold` e `Style::set_underline` em chamadas diretas a `draw_cell`. SGR 22/24 desligam apenas o atributo correspondente; SGR 0 reinicia o estilo. Veja o [viewer completo](../../examples/console/src/lib.rs) e a [prévia da fonte](../assets/ptbr-font-5x8.png).

O preset bitmap de 21 colunas centraliza sua grade horizontalmente, inclusive
no SG4. Ele oferece as mesmas operações de desenho, cópia e cursor das outras
larguras. Veja a [demonstração gráfica HDB-DOS](graphics-tour.md).
