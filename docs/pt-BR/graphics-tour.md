[Português](../pt-BR/graphics-tour.md) · [English](../en/graphics-tour.md)

# Hello Crustáceos! — HDB-DOS, MONO5

 CoCo 1/2 com 64 KiB. Escolha a imagem conforme o controlador emulado.
Para **disquete**, insira `demo.dsk` no primeiro drive, que corresponde ao
BASIC drive 0. No HDB-DOS: `DRIVE OFF`, `DRIVE 0`, `DIR`, `RUN "DEMO"`.
No Disk Extended BASIC original: `DRIVE 0`, `DIR`, `RUN "DEMO"`, sem
`DRIVE ON/OFF`. Para **IDE**, conecte `demo-hdbdos.img` como master/HD 0,
com ROM HDB-DOS compatível com endereço e offset: `DRIVE ON`, `DRIVE 0`,
`DIR`, `RUN "DEMO"`.

A `.dsk` de setores de 256 bytes não é uma imagem IDE bruta, e a `.img`
com setores de 512 bytes não é um disquete. Cartucho somente IDE não fornece
controlador de disquetes. O navegador carrega uma cópia na memória: após
atualizar o arquivo no computador, ejete e selecione o arquivo novamente.
Qualquer tecla muda o modo; BREAK restaura o vídeo e retorna ao BASIC.
São nove modos em ciclo: PMODE 0–4 e SG4/8/12/24. SG estendido exige CoCo 1/2.

No **XRoar Online**, a configuração verificada é
<https://www.6809.org.uk/xroar/online/?machine=cocous&cart=rsdos>:
**Tandy CoCo (NTSC)** e **RS-DOS**. Em **File → Drive 1 → Insert…**, escolha
`demo.dsk`; o primeiro drive da página corresponde ao drive 0 do BASIC.
Não use **HD 0 → Attach…** para `.dsk`. Digite `DIR` e `RUN "DEMO"`, sem
`DRIVE ON/OFF` nessa configuração. Ejete e selecione o arquivo novamente
quando houver atualização. Uma sessão nova do site pode iniciar como
Dragon 64 / DragonDOS, que usa outro formato de disquete.

Todas as fontes agora são **monoespaçadas**, com pelo menos cinco linhas
de bitmap e margens externas às células fixas. Espaços e pontuação estreita
têm o mesmo avanço das demais letras. Não há sobreposição nem corte.
SG4 e SG8 usam a nova `FONT_5X5_UPPER`, **5×5, somente maiúsculas**, exibindo
“HELLO CRUSTACEOS!”. A correção de proporção e as margens deixam três
caracteres por linha: cada modo mostra um título e três páginas de texto.
SG12/24 mantêm 3×5 em células fixas, com título e frase numa página; PMODE
0–3 usam 5×8 e preservam “Hello Crustáceos!”.

PMODE 4 alterna **16, 32, 40, 41 e 51 colunas**, todas monoespaçadas e com
origens de caracteres em **x par**, inclusive título e espaços. A tabela
acima mostra os avanços constantes de 16, 8, 6, 6 e 4 pixels. As grades
cabem em 256 pixels. O preset de 51 colunas usa a nova `FONT_3X8`, com
minúsculas e acentos pt-BR, numa região de 204 pixels com margens de 26.
Uma fonte de quatro pixels de largura exigiria células de seis pixels
para preservar intervalo e x par, permitindo apenas 42 colunas. A API
geral do console não muda; os presets são desta demonstração.

No **SG24 com fundo preto**, cada scanline física recebe uma cor aleatória
entre as oito tintas SG. Os pixels apagados continuam pretos. Quatro linhas
de um ponto quadrado da fonte podem ter quatro cores distintas. O kernel
atualiza os atributos e preserva a máscara e os bits duplicados canônicos.
Com fundo colorido, continuam letras pretas e uma só tinta de fundo.
As demais cores também mudam aleatoriamente, sempre com contraste entre
primeiro plano e fundo. Repetições aleatórias são permitidas.

As páginas ficam fixas por cerca de três segundos a 60 Hz, sem rolagem.
A tabela acima mostra os blocos nativos que produzem pontos quadrados.
A frase é pré-rasterizada no host; o pintor ASM usa PSHU sem trocar a pilha S.
Não há heap nem framebuffer adicional. Somente SG24 usa 192 bytes de pilha
para cores por scanline; a rotina de recoloração usa sete bytes, incluindo
retorno e excluindo chamador/IRQs. Texto arbitrário ainda precisa de layout
ou cache. Compilação O2 + LTO completo, um módulo por modo e 6144 bytes de vídeo.
A ROM e a área de trabalho do HDB-DOS são preservadas; as imagens não incluem
firmware. O publicador verifica os hashes, faz backup e atualiza todos os
caminhos compartilhados, inclusive os aliases antigos. Ejete e remonte a imagem.


| PMODE 4 columns | Bitmap cell | Fixed advance | Dot scale | Grid width |
|---|---|---|---|---|
| 16 | 7×11 | 16 pixels | 2×2 | 256 pixels |
| 32 | 7×11 | 8 pixels | 1×1 | 256 pixels |
| 40 | 5×8 | 6 pixels | 1×1 | 240 pixels |
| 41 | 5×8 | 6 pixels | 1×1 | 246 pixels |
| 51 | 3×8 | 4 pixels | 1×1 | 204 pixels |


| Mode | Native font-dot block | Reference dot |
|---|---|---|
| PMODE 0/1 | 1×1 | 2×2 |
| PMODE 2/3 | 1×2 | 2×2 |
| PMODE 4 | 1×1, or 2×2 at preset 16 | 1×1, or 2×2 |
| SG4 | 3×2 | 12×12 |
| SG8 | 3×4 | 12×12 |
| SG12 | 1×2 | 4×4 |
| SG24 | 1×4 | 4×4 |

[Rust](../../examples/graphics-tour/src/lib.rs) · [Fonts](../../examples/graphics-tour/build.rs) · [Publisher](../../tools/publish_graphics_tour.py) · [Tests](../../tools/test_graphics_tour.py)
