# Tiny Adventure on CoCo / Tiny Adventure no CoCo

Upstream: <https://github.com/emicastro/tiny_adventure>, revision `6ef6be8`.
The separate `tiny_adventure/` checkout supplies the unchanged English CSV.
This directory supplies the Rust port, pt-BR translation and raster driver.

## Português

Jogo para **CoCo 1/2 NTSC com 64 KiB**, Disk BASIC ou HDB-DOS. A apresentação
usa sempre uma tela mista; não há seleção de modo de vídeo:

| Região | Conteúdo |
|---|---|
| Linhas 0–143 | 144 linhas inferiores da imagem SG24 da `SITUATION` |
| Linhas 144–191 | Quatro linhas PMODE 4, 40 colunas, fonte 5×7 |

A imagem é recortada, sem redimensionamento ou deformação. O texto começa na
primeira linha do rodapé, sem título nem linha em branco inicial. Minúsculas,
acentos e quebra de palavras são preservados. O fundo do rodapé é verde-escuro,
com letras verdes (conjunto de cores CSS0 do PMODE 4). Há um pixel de separação horizontal entre os caracteres.

Na abertura, escolha **1/P: Português** ou **2/E: English**. O jogo lê
`STORYPT.CSV` ou `STORY.CSV`. As tags, opções e valores LIFE são os mesmos.
As palavras `fifty`, `-fifty` e `twenty` do LIFE original continuam valendo zero;
a opção VAULT sem situação correspondente encerra a história.

Controles:

- **0–9:** escolhe a opção imediatamente, sem Enter.
- **Cima/baixo:** percorre uma linha de texto.
- **Espaço/direita:** avança quatro linhas; **esquerda:** volta quatro linhas.
- **Enter:** continua quando a situação não tem opções.
- **Q / Esc / Break:** retorna ao BASIC.

O texto e as opções fora da janela continuam disponíveis por rolagem.
Não há linhas em branco separando o parágrafo e as opções, nem entre opções.

```sh
git clone https://github.com/emicastro/tiny_adventure
python3 tools/build_tiny_adventure.py --images /path/to/SG24 --output build/tiny-adventure-release
python3 tools/test_tiny_adventure.py --game build/tiny-adventure-release/game --probe build/tiny-adventure-release/probe --output build/tiny-adventure-check --storage hdbdos-floppy --publish
```

Omitir o clone se ele já existir. O builder usa o cache Cargo em `.tools/cargo`
e a toolchain MC6809 fixada neste repositório. O Rust comum do sistema não gera
este alvo. O sysroot all-RAM usa heap de 4 KiB e panic compacto (status 101).
O Rust usa Oz/fat LTO; o descompressor C usa Oz com a mesma LLVM 6809.
Libm, quando compilado como dependência, usa O2.

Monte `build/tiny-adventure-coco.dsk` no drive 0 e execute `RUN"TEST"`.
Windows: `L:\home\muriloq\rust-6809\build\tiny-adventure-coco.dsk`.

### Imagens e associação às situações

`--images` aponta para a pasta com os arquivos SG24 DECB completos de 6.144
bytes de pixels, mais cabeçalho LOADM em `$0E00`. Os nomes correspondem ao número
do registro `SITUATION` no CSV, contando o cabeçalho como registro 1:

`SC02.BIN`, `SC04.BIN`, `SC07.BIN`, `SC08.BIN`, `SC10.BIN`, `SC13.BIN`,
`SC14.BIN`, `SC17.BIN`, `SC20.BIN`, `SC21.BIN`, `SC24.BIN`, `SC26.BIN`,
`SC30.BIN`, `SC33.BIN`, `SC35.BIN`, `SC37.BIN`.

Por exemplo, BEGINNING usa SC02, ENTRY usa SC04 e DROP usa SC07. O builder
extrai as linhas 48–191 de cada imagem e comprime cada recorte separadamente
com DEFLATE puro (`zlib`, nível 9, `wbits=-15`). O arquivo `SCnn.SGZ` contém:

| Bytes | Conteúdo |
|---|---|
| 0–1 | Tamanho comprimido, inteiro de 16 bits big-endian |
| 2 em diante | Stream DEFLATE, sem wrapper zlib/gzip |

Cada stream produz exatamente 4.608 bytes. Os 16 payloads somam **28.598
bytes**, contra 73.728 bytes sem compressão: economia de **61,21%**. Incluindo
os cabeçalhos de dois bytes, são 28.630 bytes. O maior payload atual tem 2.421
bytes; o loader aceita até 2.560. Os originais permanecem intactos. O builder
confere a descompressão usando zlib e registra tamanhos e hashes em `images.json`.

O disco contém jogo, dois CSVs e as 16 imagens recortadas e comprimidas. A
versão DEFLATE usa 42 de 68 grânulos do disquete de 35 trilhas; o arquivo DSK
mantém o tamanho padrão de 161.536 bytes, com mais espaço livre internamente.

### Memória, raster e entrada

| Área | Uso |
|---|---|
| `$0E00..$1FFF` | Imagem SG24, 144 linhas de 32 bytes |
| `$2000..$25FF` | Rodapé PMODE 4, 48 linhas de 32 bytes |
| `$2600..$261F` | Diagnóstico, teclado e controle de publicação do rodapé |
| `$2600 = 3` | Tela preta durante a descompressão/publicação |
| `$2620..$2627` | Quatro ponteiros para as linhas visíveis |
| `$2628` | Contador de transições prontas para publicação |
| `$2629` | Status da última descompressão: zero indica sucesso |
| `$262A..$262D` | Ponteiro da cauda comprimida e tamanho total do payload |
| `$2640..$27FF` | Cache bitmap das linhas de texto 6 e 7 |
| `$2800..$2D3F` | Cache bitmap das primeiras seis linhas do texto |
| `$2D40..$2DFF` | Tabela dos endereços das linhas do documento |
| `$2E00..$2E1F` | Guarda de pilha usada pela validação |
| `$37E0` | Topo da pilha da aplicação; pilha chamadora salva em `$37F0` |
| `$3F00` | Página direta do compilador |
| `$4000..$FDFF` | Código, dados e heap all-RAM |

A IRQ da borda de subida de sincronismo vertical aponta pelo trampoline RAM `$010C` para
`raster.S`. O handler salva o estado da CPU pelo frame de IRQ, usa DP `$FF`
e não altera os registradores virtuais do Rust em DP `$3F`. O SAM permanece
no modo 6. Nas 48 scanlines do rodapé, uma rotina ASM sincronizada por HS
mantém AG desligado durante as bordas e ligado nos pixels do texto. As margens
vazias do bitmap permitem a transição com dados externos do VDG, preservando
todos os glifos. Isso mantém as quatro bordas pretas e o fundo do texto
verde-escuro, inclusive durante o jogo. O sincronismo usa `SYNC` com a IRQ HS
mascarada, sem empilhar um frame de interrupção por linha.

O Rust prepara a quebra de palavras e desenha o texto inteiro uma única vez
por situação. Cada linha guarda sete scanlines de 32 bytes (224 bytes); os
três scanlines de espaçamento não ocupam cache. As oito primeiras linhas usam
a RAM já reservada em `$2800` e `$2640`; as restantes usam o heap de 4 KiB. Na
história original, o maior texto tem 12 linhas, exigindo no máximo 896 bytes
de cache no heap. A fonte 5×7 é desenhada por um kernel ASM com tabela de 256 bytes. Uma
segunda tabela em `$2D40` guarda os endereços das linhas prontas; publicar
quatro linhas durante a rolagem usa apenas cargas e escritas nativas de palavras.

Rolar o texto não faz alocações, formatação, quebra de palavras ou desenho de
glifos: a aplicação publica apenas quatro ponteiros. A IRQ copia as quatro
linhas prontas antes de o VDG chegar ao rodapé, mantendo os intervalos vazios
entre scanlines na cor de fundo. A cópia leva exatamente 112 períodos HS; o restante
do sincronismo mantém a mudança de modo no mesmo ponto, com ou sem cópia.
A CPU principal executa no intervalo de apagamento vertical; FIRQ fica mascarada. O teclado
é lido diretamente pela IRQ, com detecção de nova tecla e repetição da rolagem.

A medição por ciclos do XRoar caiu de cerca de 6,3–6,8 segundos para 16,7–16,9 ms
entre o enfileiramento da tecla e o próximo estado pronto. A leitura física
pode acrescentar até um quadro (~16,7 ms). Esse ganho refere-se à rolagem;
o benchmark também registra separadamente os acessos a disco entre situações.

```sh
python3 tools/benchmark_tiny_adventure_scroll.py --build build/tiny-adventure-release/game --output build/scroll-benchmark --max-scroll-ms 40
```

O conjunto CSS0 fornece fundo verde-escuro e letras verdes, evitando as
franjas de cor NTSC das letras brancas. A rotina muda AG duas vezes em cada scanline do rodapé, usando as margens
vazias para preservar os pixels das letras e manter as bordas pretas. A IRQ usa a borda de subida FS no
início do sincronismo vertical, evitando uma troca de modo instável na
primeira linha da borda inferior.
O teste de navegador exige preto nas quatro bordas e compara oito capturas
de quadros diferentes, além de conferir todos os pixels do texto.

A rotina é suspensa antes de ler CSVs ou imagens. Durante o acesso à ROM,
a ilustração anterior permanece visível em SG24 estático, com um rodapé VDG
nativo temporário “LOADING...”; a IRQ de tela mista não pode executar durante
as rotinas de disquete da ROM. A nova imagem comprimida é carregada antes de alterar os pixels visíveis:
1.536 bytes ficam em uma área estática e a cauda usa temporariamente o heap
(até 885 bytes nos arquivos atuais). O cache de texto também está pronto
antes da publicação. Somente depois de fechar o arquivo, a tela auxiliar em `$0400` é selecionada, com os 512 bytes em `$80`
(semigráfico nativo com todos os blocos desligados: preto), e `inflate.c` descomprime diretamente na área de vídeo; ela própria
serve como histórico LZ77, sem janela adicional de 32 KiB. A cauda comprimida
é liberada antes de retomar a apresentação mista. Ao sair, a tela auxiliar
volta ao espaço normal `$60` antes de retornar ao BASIC.

O descompressor não aloca: suas tabelas Huffman ficam na pilha. O código C
cuida dos blocos e da validação; `inflate.S` implementa a leitura de bits e
a busca Huffman com registradores nativos do 6809. Aceita blocos
armazenados, Huffman fixo e Huffman dinâmico. Confere limites de entrada/saída,
distâncias, árvores e tamanho final. Uma falha de descompressão durante o jogo
mostra uma mensagem de erro, em vez de usar a imagem parcial. O teste nativo
confirma que os 4.608 bytes da imagem anterior ficam intactos até o início
dessa publicação. O heap permanece com 4 KiB.

Não há chamadas à ROM, disco, alocador ou Rust dentro
da IRQ. Ao sair, a IRQ anterior, os controles da PIA e o vídeo do BASIC são
restaurados antes de remapear a ROM. PAL, CoCo 3 e OS-9 não estão qualificados
para esta apresentação mista.

### CSV e validação

O port usa `std::fs::File`, `std::io::Read` e o crate **csv 1.4.0 completo**,
lendo uma situação por vez com buffer CSV de 256 bytes. O Serde interno usa
`alloc`, seu limite de pré-alocação é seguro em `usize` de 16 bits e quatro
auxiliares de inferência i128 recebem `#[inline]` para não gerar código morto
incompatível com o backend. Desserialização i128/u128 não está qualificada.
O teste independente está em `build/csv-compat-coco.dsk` (`RUN"TEST"`).

Os testes percorrem todas as 16 situações nos dois idiomas. Conferem os bytes
de cada imagem, todos os pixels do rodapé, rolagem até todas as opções e de
volta, teclas físicas, período do raster, guarda de pilha e retorno ao BASIC.
O teste de navegador compara também os pixels efetivamente exibidos em SG24
e PMODE 4 durante rolagem e troca de situação. A rede é desligada antes de
abrir o disco local no navegador.

## English

This 64 KiB **NTSC CoCo 1/2** port runs under Disk BASIC/HDB-DOS with one fixed
mixed display: 144 SG24 scanlines showing the bottom three quarters of the
current situation's illustration, then 48 PMODE 4 scanlines holding four rows
of 40-column text. There is no video-mode menu, game title or leading blank
text row. The footer uses green text on dark green (CSS0), with no blank separator
rows. Lowercase, Portuguese accents and word wrapping are supported.

Choose **1/P for Portuguese** or **2/E for English**. Number keys select options
immediately. Up/Down scroll one line, Space/Right advance four lines, Left goes
back four lines and Q/Esc/Break returns to BASIC. Hidden text and options are
retained. Enter continues situations that have no choices. Original scene
links and health parsing are preserved, including the missing VAULT situation.

Build/test with the commands above. Source images must use the SCnn.BIN names
listed above, matching SITUATION record numbers. The builder preserves originals
and stores scanlines 48–191 as independent raw-DEFLATE streams in SCnn.SGZ
files. Each file starts with a two-byte big-endian compressed payload length;
the decoded image is always 4,608 bytes. The 16 payloads total 28,598 bytes
(61.21% less than raw pixels), or 28,630 bytes including those headers.
The disk uses 42 of 68 granules; its standard DSK file size stays 161,536 bytes.
Everything fits one standard 35-track disk. Run `RUN"TEST"` in drive 0.

An ASM VSYNC IRQ controls the mixed raster and scans the keyboard. Each of
the 48 footer scanlines uses a masked-HS `SYNC` loop to keep AG off over the
borders and on over the text. Empty bitmap edge bytes allow those transitions
without damaging glyphs. All four borders remain black while the text keeps
its dark green background. No per-line interrupt stack frames are added. Rust
wraps and renders each situation once into cached bitmap rows. The first eight
rows use reserved RAM and overflow rows use the unchanged 4 KiB heap. Scrolling
only publishes four precomputed pointers through a native ASM helper; the IRQ copies those rows before the beam reaches
the footer. It performs no allocation, wrapping, formatting or glyph rendering
per scroll. An ASM glyph kernel and a 256-byte lookup table prepare the cache. The handler does not call firmware or Rust
and preserves the compiler's virtual registers. Disk/CSV access pauses the
raster while retaining the old illustration in static SG24 with a temporary
native VDG “LOADING...” footer. The compressed image is staged before publication: 1,536 bytes in static RAM
and the remaining bytes temporarily in the heap (up to 885 bytes for these
images). After closing the file, with the text cache ready, the display is
blanked to black using native SG4 bytes `$80` in the auxiliary `$0400`
screen, and the C decoder inflates into video RAM. On exit, normal BASIC
spaces (`$60`) are restored. That output buffer
also supplies the LZ77 history; no separate 32 KiB window is needed. Huffman
tables use the guarded application stack, with no decoder heap allocations.
The compressed tail is freed before restarting the mixed raster. Stored,
fixed-Huffman and dynamic-Huffman blocks are supported, with input/output,
tree, distance and final-size checks. Rust uses Oz/fat LTO and the C helper
uses Oz with the same LLVM 6809 toolchain. Native ASM implements the hot bit
and Huffman-symbol loops, preserving the C ABI and compiler virtual registers.
The previous IRQ trampoline, PIA settings and BASIC video are restored on exit.
This display is not qualified for PAL, CoCo 3 or OS-9.

The full csv crate remains in use, with one scene streamed at a time and a
4 KiB reclaiming heap. Native tests cover every situation in both languages,
all image/footer bytes, physical input, retained scrolling, stack guards,
raster timing and BASIC restoration. Browser tests additionally verify actual
mixed-raster pixels, arrow keys, scrolling and image changes with networking
disabled before the local disk is opened.

The cycle benchmark measures roughly 16.7–16.9 ms from IRQ key enqueue to input
ready, compared with 6.3–6.8 seconds previously; physical scanning can add up to
one 60 Hz field. Scene disk loads are reported separately. CSS0 provides a dark green
background and green glyphs. The footer switches AG for each scanline to keep all four borders black. Native tests
check exact glyph bits and that the old image survives disk reads unchanged;
browser tests check the displayed pixels, loading view, black overscan
borders and stability across eight frames.

### DEFLATE validation / Validação DEFLATE

```sh
python3 tools/test_tiny_adventure_deflate.py --disk build/tiny-adventure-release/test.dsk --output build/deflate-host
python3 tools/test_tiny_adventure_deflate_coco.py --build build/tiny-adventure-release/game --output build/deflate-coco
```

O primeiro teste compara `inflate.c` com zlib, usando os 16 arquivos reais,
blocos armazenados/fixos/dinâmicos, entradas truncadas ou alteradas, duas partes
de entrada e guardas de saída; roda com UBSan. O segundo chama o código ligado
no CoCo emulado, verificando também inteiros de 16 bits e a guarda da pilha.
Os testes completos do jogo continuam cobrindo as 16 situações nos dois idiomas.

The host test compares the actual C decoder with zlib, including real images,
all block types, split inputs, truncated/mutated streams and output guards,
with UBSan enabled. The target test calls the linked decoder on the emulated
6809 to check its 16-bit arithmetic, output guards and stack guard. Full game
tests still visit every situation in both languages.

DEFLATE é uma troca de espaço por CPU nesta máquina. Na medição inicial com
ASM, a publicação (descompressão e retomada do raster) levou aproximadamente
1,9–4,8 segundos, conforme a imagem. Nas duas primeiras trocas medidas, o
tempo completo ficou próximo da versão sem compressão; a rolagem continua
em cerca de 17 ms. A imagem anterior fica visível durante a leitura do disco;
a publicação ocorre com a tela apagada. A economia de 61,21% refere-se aos
payloads, não a uma aceleração equivalente do jogo.

DEFLATE trades disk space for CPU time on this machine. With the native ASM
helpers, the initial measurements show about 1.9–4.8 seconds to inflate and
resume the raster, depending on the image. The first two measured complete
scene changes were close to the uncompressed build; scrolling remains about
17 ms. The old illustration remains visible during disk reads; publication
is blanked. The 61.21% saving applies to image payload size, not game speed.

A técnica de bordas foi validada no perfil CoCo US com MC6847 padrão do
XRoar Online. MC6847T1, PAL e CoCo 3 não estão qualificados para esse raster.
The border technique is qualified for XRoar Online's CoCo US profile with the
original MC6847; MC6847T1, PAL and CoCo 3 are not qualified.
