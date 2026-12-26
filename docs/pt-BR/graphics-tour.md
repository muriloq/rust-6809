[Português](../pt-BR/graphics-tour.md) · [English](../en/graphics-tour.md)

# Tour gráfico — fontes selecionadas

 Tour de nove modos em CoCo 1/2: PMODE 0–4 e SG4/8/12/24. **Sem temporizador**:
Espaço muda o modo; Enter muda o tamanho/página mantendo as cores; C troca
as cores da página atual; Esc/Break restaura o vídeo e retorna ao BASIC.
Outras teclas são ignoradas. Foi removida a espera automática de três segundos.

Todos os modos de 64 pixels usam **Another Tiny Pixel Font 3×5**, de Alassë
Eärfalas, preservando a sexta linha dos descendentes e “HELLO CRUSTACEOS!”.
Nos PMODEs, **Tiny5 Mono** mantém os pixels BDF originais e células de dez
linhas para preservar acentos maiúsculos e descendentes. PMODE 0–3 têm zoom
inteiro 1×/2×. Os layouts PMODE 4 de 16/32/40/41 usam Tiny5 Mono; 51 usa a
fonte 3×5 com extensão pt-BR, conforme solicitado, em células 3×8. As letras
ASCII dessa extensão não mudam; os acentos ficam em duas linhas adicionais.

Todas as fontes são monoespaçadas, com intervalos vazios e x par no PMODE 4.
Não há redução horizontal ou antialiasing. Os layouts 32/40/41 diferem no
preenchimento das células, preservando os mesmos desenhos. A tabela acima
mostra dimensões e avanços. Pontos quadrados, sem sobreposição nem corte.
SG24 mantém cores por scanline quando o fundo é preto; Enter não muda a
paleta e C gera novas cores contrastantes.

Use o link configurado acima. Insira `.dsk` em **File → Drive 1**, que equivale
ao drive 0 do BASIC, e execute `RUN "DEMO"`. A `.img` é somente para IDE.
Atualizar um arquivo no Windows exige ejetar e selecionar novamente no navegador.
As fontes preservam CC0-1.0 e OFL-1.1; `OFL.TXT`/`FONTS.TXT` acompanham os
discos. Código original MIT OR Apache-2.0, sem heap, O2 + LTO completo.

[Rust](../../examples/graphics-tour/src/lib.rs) · [Font assets](../../crates/coco-graphics/fonts/README.md)
