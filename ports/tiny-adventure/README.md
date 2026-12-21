# Tiny Adventure on CoCo / Tiny Adventure no CoCo

Upstream: <https://github.com/emicastro/tiny_adventure>, revision `6ef6be8`.
The separate `tiny_adventure/` checkout supplies the unchanged English CSV.
This directory supplies the Rust port, pt-BR translation and raster driver.

## Português

Jogo para **CoCo 1/2 NTSC com 64 KiB**, Disk BASIC ou HDB-DOS. A versão
principal usa uma tela mista:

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

### Variante Wobble Mode

O jogo também pode ser compilado com `--display wobble`. A arte ocupa os 144
scanlines superiores no buffer SG24 a partir de `$0E00`. O rodapé de 48
scanlines continua sendo o console gráfico PMODE 4 existente: 40 colunas,
fonte 5×7 e quatro linhas. A interface não usa células de texto do VDG.

O driver `wobble.S` mantém a temporização do raster PMODE e limita a troca SAM
V2 à região superior, alternando a fronteira entre HS 114 e 115 por campo;
restaura V1=V2=0 antes do rodapé PMODE4, no scanline 144. O buffer do console
fica em `$2000..$25FF`, separado do buffer de arte em `$0E00..$1FFF`. O raster
pausa para I/O de disco e retoma após a troca de cena. O builder recorta as
144 linhas inferiores de cada SG24 e escolhe DEFLATE por padrão para manter o
disco dentro da capacidade do DECB.

```sh
python3 tools/build_tiny_adventure.py --display wobble --output build/tiny-adventure-wobble
python3 tools/test_tiny_adventure_wobble.py --build build/tiny-adventure-wobble --images /path/to/SG24
python3 tools/test_tiny_adventure_wobble_xroar.py --build build/tiny-adventure-wobble
```

O smoke host verifica as 16 imagens recortadas, hashes, containers e a
presença do renderer PMODE4 de 40 colunas. O smoke XRoar confirma a área de
arte de 144 linhas, o rodapé PMODE4, a saída e a volta ao Disk BASIC; `Q` é
injetado no mailbox do jogo. A entrada pela matriz PIA e os pixels renderizados
ainda precisam de validação visual/interativa. Não use a suíte da tela mista
para esse layout.

### Visualizador Wobblemode em tela inteira

Para isolar o raster Wobblemode do console PMODE4, há um executável separado.
Ele mostra os framebuffers Wobblemode completos de 256×192, sem texto ou
rodapé sobreposto, e segue os links dos CSVs do jogo. **0–9** escolhe uma
opção pela ordem do CSV; **Q/Esc/Break** retorna ao Disk BASIC. Como a imagem
ocupa toda a tela, os textos das opções não são desenhados.

Os assets estão copiados em `tiny_adventure/assets`: 16 arquivos `.raw` de
6.144 bytes, previews, manifest e wrappers DECB `SCnn-WOBBLE.BIN`. O prefixo
`SCnn` usa a mesma numeração de situação dos assets SG24. Eles usam a
codificação Wobblemode real, não SG24. O driver segue o kernel de campo do
apêndice A de `wobblemode-writeup-v7.pdf` e usa dois framebuffers em RAM sob a
ROM BASIC: `$81E0..$99DF` e `$99E0..$B1DF`, com bases SAM `$8200` e `$9A00`.
Manter os quadros acima de `$8000` preserva o programa e as strings do Disk
BASIC em RAM baixa. Durante a leitura, o runtime mapeia a ROM e depois copia os
dados para o quadro oculto com RAM novamente habilitada. V2 alterna após 70/71
pulsos HS. A pilha temporária começa em `$7FE0` e cresce para baixo, abaixo do
primeiro framebuffer e fora da janela de ROM. Ao pressionar Q, a pilha original
é restaurada e a execução passa por `std_banked_resume`, que restaura a ROM e
retorna ao BASIC. A tecla `u8` retorna em B conforme o ABI MC6809. A rotina mantém
o Wobblemode ativo enquanto aguarda a soltura da tecla. Não há PMODE4 nem rotina de console
nesse binário. O builder converte os tags/links dos CSVs em uma tabela estática
e empacota os 16 frames em `WOBBLE.DAT`; o programa mantém um único arquivo
aberto e usa `Seek` por índice de cena.
O offset do arquivo é calculado em `u32` antes da multiplicação: `usize` tem
16 bits neste alvo e o bundle de imagens passa de 64 KiB.

```sh
python3 tools/build_tiny_adventure.py --display wobble-viewer --output build/tiny-adventure-wobble-viewer
python3 tools/test_tiny_adventure_wobble_viewer.py --build build/tiny-adventure-wobble-viewer
python3 tools/test_tiny_adventure_wobble_viewer_xroar.py --build build/tiny-adventure-wobble-viewer
```

O smoke do host confere os 16 payloads contra os assets copiados. O smoke
XRoar injeta `1,0,1,0,1`, confere SC02/SC04/SC08/SC10/SC14 e valida cada troca
de base SAM no sincronismo de campo. Também verifica Q e a entrada na rotina
que restaura o modo Disk BASIC. O emulador roda sem janela neste harness, então
esse teste verifica RAM e fluxo de execução, não uma captura visual do raster.

### Cenário Wobblemode com console PMODE4

O modo `wobble-console` compõe as linhas 48–191 de cada imagem Wobblemode
nas 144 linhas superiores. O rodapé PMODE4 usa 48 linhas e quatro linhas
de texto de 40 colunas, em verde sobre fundo escuro. O SAM recebe uma base
fixa em `$1000`. O cenário começa em `$0FE0`, o bitmap do rodapé em `$2200`
e a pilha do jogo em `$37F0`, na RAM gráfica reservada por `PCLEAR 7`.
O campo adiantado repete uma linha vazia na divisão para alinhar o texto
dos dois campos. Durante a leitura de disco, o VDG exibe o cenário anterior
em cores, em uma fase estática, com a mensagem nativa `LOADING...`. O driver
prepara esse texto logo após o último rodapé PMODE4, antes de o VDG voltar
a ler essa área em modo texto. A imagem
nova passa por duas áreas temporárias: 1.792 bytes em `$2840` e 2.816 bytes no
cache de texto reaproveitado. Depois da leitura, o VDG usa uma página preta
durante a troca do rodapé nativo pelo bitmap, e o Wobblemode volta junto com
o PMODE4 no primeiro campo do cenário novo.
O disco guarda os 16 recortes em `WOBBLE.DAT` e a arte de título separada
em `TITLE.DAT`. Durante a rolagem, o driver copia as quatro linhas de texto enquanto o VDG
desenha a parte superior. O rodapé recebe uma janela completa a cada campo.
O programa volta ao BASIC pelo CRT.

Para tocar *In the Hall of the Mountain King* durante o jogo, acrescente
`--music` ao comando de build. O DAC interno toca uma adaptação do arranjo
Vortex no mixer CoCo do EBDT. A partitura pausa durante as leituras de disco.
[Arranjo, build e licença](music/README.md).


```sh
python3 tools/build_tiny_adventure.py --display wobble-console --output build/tiny-adventure-wobble-console
python3 tools/test_tiny_adventure_wobble_console.py --build build/tiny-adventure-wobble-console
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/tiny-adventure-wobble-console
```

O smoke de host verifica os 16 frames e seus recortes. No XRoar, o smoke
verifica a matriz PIA, a navegação, a rolagem, os pixels do rodapé em RAM
e a execução da linha BASIC após o `EXEC`. Para verificar também o vídeo
digital, aplique [xroar-tiny-adventure-raster.patch](../../patches/xroar-tiny-adventure-raster.patch)
ao XRoar usado pelo teste, selecione esse binário em `XROAR` e passe
`--raster-trace build/campos.bin`. Essa opção compara as duas fases do
cenário e os 256×48 pixels do rodapé, inclusive em todos os campos durante
as rolagens para baixo e para cima. A captura não simula a persistência
nem a resposta de uma saída composta real.

Omitir o clone se ele já existir. O builder usa o cache Cargo em `.tools/cargo`
e a toolchain MC6809 fixada neste repositório. O Rust comum do sistema não gera
este alvo. O sysroot all-RAM usa heap de 4 KiB e panic compacto (status 101).
O Rust usa Oz/fat LTO; o RLE é ASM nativo. O descompressor C opcional de
DEFLATE usa Oz com a mesma LLVM 6809.
Libm, quando compilado como dependência, usa O2.

Monte `build/tiny-adventure-coco.dsk` no drive 0 e execute `RUN"TEST"`.
Windows: `L:\home\muriloq\rust-6809\build\tiny-adventure-coco.dsk`.

### Teste de troca para o Disco 2 em VAULT

Use um build atual que contenha o `goblin.dsk` inicializável. O disco de teste
carrega um programa BASIC que grava uma assinatura depois de exibir a mensagem.

```sh
python3 tools/setup_input_devices.py
disk1=build/tiny-adventure-goblin-disk1-current
fixture=build/tiny-adventure-goblin-disk2-test/goblin-disk2-test.dsk
python3 tools/build_goblin_disk2_fixture.py "$disk1/goblin.dsk" "$fixture"
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build "$disk1" --disk2-fixture "$fixture"
```

No XRoar interativo, selecione `0` em `VAULT`, monte o disco de teste no
drive 0 e pressione Enter. A mensagem esperada é `GOBLIN - DISK 2 SWAP TEST`.

### Imagens e associação às situações

`--images` aponta para a pasta com os arquivos SG24 DECB completos de 6.144
bytes de pixels, mais cabeçalho LOADM em `$0E00`. Os nomes correspondem ao número
do registro `SITUATION` no CSV, contando o cabeçalho como registro 1:

`SC02.BIN`, `SC04.BIN`, `SC07.BIN`, `SC08.BIN`, `SC10.BIN`, `SC13.BIN`,
`SC14.BIN`, `SC17.BIN`, `SC20.BIN`, `SC21.BIN`, `SC24.BIN`, `SC26.BIN`,
`SC30.BIN`, `SC33.BIN`, `SC35.BIN`, `SC37.BIN`.

A história atual também exige `SC39.BIN` (VAULT) nos modos SG24
(`mixed` e `wobble`). O arquivo `SC39-WOBBLE.BIN` serve aos modos
`wobble-viewer` e `wobble-console`. O builder verifica os assets do modo
selecionado antes de compilar, com o nome, número do registro e tag quando
um arquivo de cena está ausente ou inválido.

Por exemplo, BEGINNING usa SC02, ENTRY usa SC04 e DROP usa SC07. O builder
extrai as linhas 48–191 de cada imagem e usa **RLE/PackBits por padrão**.
O arquivo `SCnn.RLE` contém um tamanho comprimido de 16 bits big-endian,
seguido do payload PackBits:

| Controle | Operação |
|---|---|
| 0–127 | Copia os próximos controle + 1 bytes |
| 128 | Nenhuma operação |
| 129–255 | Repete o próximo byte 257 − controle vezes |

Cada stream produz exatamente 4.608 bytes. Os 16 payloads somam **56.022
bytes**, contra 73.728 bytes sem compressão: economia de **24,0%**. Incluindo
os cabeçalhos de dois bytes, são 56.054 bytes. O maior payload atual tem
4.415 bytes; o loader aceita até 4.644, suficiente para qualquer recorte.
Os originais permanecem intactos. O builder confere o roundtrip e registra
formatos, tamanhos e hashes em `images.json`.

O disco RLE contém jogo, dois CSVs e as 16 imagens, usando **53 de 68 grânulos**.
O arquivo DSK mantém 161.280 bytes (35 trilhas, 18 setores de 256 bytes).
DEFLATE continua disponível com `--compression deflate` no builder e a feature
Cargo `deflate` no port. Essa opção gera `SCnn.SGZ`, com o mesmo cabeçalho de
tamanho e streams DEFLATE puros (`wbits=-15`): 28.598 bytes de payload,
28.630 com cabeçalhos, economia de 61,21% e 42 grânulos.

```sh
python3 tools/build_tiny_adventure.py --images /path/to/SG24 --output build/tiny-adventure-deflate --compression deflate
python3 tools/hdbdos.py prepare --disk build/tiny-adventure-release/test.dsk --output build/tiny-adventure-miniide --volumes 4 --ide-base 0xff50
```

O segundo comando cria um arquivo `miniide.img` para IDE/HDB-DOS LBA; não grava
um cartão físico. A validação IDE usa o dispositivo emulado do XRoar em `$FF50`.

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
3.072 bytes ficam em uma área estática e a cauda usa temporariamente o heap
(até 1.343 bytes nos arquivos atuais). O cache de texto também está pronto
antes da publicação. Depois de fechar o arquivo, a tela auxiliar em `$0400`
é selecionada com os 512 bytes em `$80` (semigráfico preto), e `rle.S`
descomprime diretamente na área de vídeo. A cauda é liberada antes de retomar
a apresentação mista. Ao sair, a tela auxiliar volta aos espaços `$60` do BASIC.

O decodificador RLE tem **139 bytes de código 6809**, sem alocação, tabelas ou
janela auxiliar, com até 16 bytes de pilha incluindo o retorno. Aceita entrada
em duas partes, valida os limites das duas entradas e da saída e exige o tamanho
final exato; entradas truncadas ou dados extras que produziriam pixels são
rejeitados. Uma falha mostra uma mensagem de erro. O heap permanece em 4 KiB.

Na medição por ciclos do 6809 a 894.886 Hz, as 16 imagens levaram **198–293 ms**
para descomprimir (média de 264 ms). Isso mede somente o codec. As duas primeiras
trocas completas no IDE emulado levaram **6,19 e 7,09 s**, incluindo leitura,
CSV e preparação do texto; no disquete emulado, 9,30 e 11,03 s. A rolagem ficou
em 16,7–16,9 ms. Não são medições de um CompactFlash físico.

DEFLATE é opcional e usa `inflate.c`/`inflate.S`, com tabelas Huffman na pilha e
a própria saída como histórico LZ77. Aceita blocos armazenados, fixos e dinâmicos,
com validações de limites, árvores, distâncias e tamanho final. Nesse perfil,
a área estática é de 1.024 bytes e a cauda atual chega a 1.397 bytes.

Não há chamadas à ROM, disco, alocador ou Rust dentro
da IRQ. Ao sair, a IRQ anterior, os controles da PIA e o vídeo do BASIC são
restaurados antes de remapear a ROM. PAL, CoCo 3 e OS-9 não estão qualificados
para esta apresentação mista.

### Índice do CSV com a std

O builder gera `source/src/story_index.rs` e o relatório `story-index.json`.
Cada uma das 16 entradas contém tag, número original da imagem e pares de
posição/tamanho em bytes para inglês e português. Os CSVs no disco continuam
intactos e **sem compressão**. A tabela é incorporada ao executável; não é
necessário abrir outro arquivo de índice ou carregar a história inteira na RAM.

A busca usa `std::fs::File::open`, `std::io::Seek::seek(SeekFrom::Start(...))` e
`std::io::Read::read_exact`. Lê somente o bloco da situação e suas opções em
um `Vec<u8>` temporário, depois passa esse trecho ao crate `csv` completo,
com `has_headers(false)`. O maior bloco atual tem 450 bytes em inglês e
413 em português. O arquivo é fechado e o bloco liberado após a interpretação,
antes de carregar a imagem. A indexação é por bytes UTF-8, não por caracteres;
aspas, CRLF e quebras de linha dentro de campos são respeitados pelo builder.

**Depois de editar um CSV, gere novamente o disco:** os índices pertencem aos
bytes exatos usados no build. O número da imagem continua sendo o registro
SITUATION no arquivo original, mesmo lendo um trecho isolado. Uma tag ausente,
como VAULT na história original, encerra a história sem varrer o CSV.

Na comparação pelo mesmo IDE emulado, a busca/leitura/interpretação de CORPSE
caiu de 11,39 para 6,46 s; STONE caiu de 11,72 para 6,39 s. A primeira situação
subiu de 5,26 para 6,36 s. O ganho cresce ao evitar os registros anteriores;
a construção e execução do parser CSV continuam custosas no 6809. Os tempos
incluem abrir/fechar o arquivo e interpretar o CSV, mas não carregar a imagem
nem desenhar o texto. As primeiras trocas completas ficaram em 7,28 e 8,29 s
no IDE emulado, com rolagem de 16,7–16,9 ms. Esses valores substituem os tempos
da versão RLE anterior citados acima.

```sh
python3 tools/test_tiny_adventure_index.py
```

O teste host confere os dois arquivos, UTF-8, CRLF, campos entre aspas com
quebras de linha e arquivo sem newline final. O teste completo do jogo observa
as chamadas reais de seek/read na interface da std, comparando a posição e o
tamanho solicitado de todas as situações com um índice calculado separadamente.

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
and stores scanlines 48–191 as independent **RLE/PackBits streams** in SCnn.RLE
files by default. Each file starts with a two-byte big-endian payload length;
the decoded image is always 4,608 bytes. PackBits controls 0–127 copy the next
control + 1 bytes, 129–255 repeat the next byte 257 − control times, and 128 is
a no-op. The 16 payloads total **56,022 bytes** (24.0% smaller), or 56,054 bytes
including headers. The disk uses **53 of 68 granules**; its DSK size stays
161,280 bytes. Run `RUN"TEST"` in drive 0.

Use `--compression deflate` to build the optional raw-DEFLATE version, using
SCnn.SGZ files with the same length prefix (28,598 payload bytes, 61.21% smaller,
42 granules). The corresponding Cargo feature is `deflate`. The `hdbdos.py
prepare` command above creates an IDE image without writing a physical card.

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
native VDG “LOADING...” footer. The compressed RLE image is staged before
publication: 3,072 bytes in static RAM and the remainder temporarily in the heap
(up to 1,343 bytes for these images). After closing the file, with the text cache
ready, the display is blanked to black using SG4 bytes `$80` in the auxiliary
`$0400` screen, and the decoder writes directly into video RAM. On exit, BASIC
spaces (`$60`) are restored. The compressed tail is freed before restarting the
mixed raster. The **139-byte native 6809 decoder** uses no heap or tables and
at most 16 stack bytes including its return address. It validates both source
fragments, output bounds and exact decoded length. Rust uses Oz/fat LTO.
Optional DEFLATE uses the original bounded C/ASM decoder, Huffman tables on the
stack, a 1,024-byte static input head and up to 1,397 heap bytes for these images.

Production RLE decoding takes **198–293 ms** per image (264 ms average), measured
in emulated 894,886 Hz CPU cycles. Complete first scene changes on emulated IDE
take **6.19 and 7.09 seconds**, including file I/O, CSV and text preparation;
emulated floppy takes 9.30 and 11.03 seconds. These are not physical CF timings.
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

### Indexed CSV using Rust std

The builder emits `source/src/story_index.rs` and `story-index.json`. The
16-entry table contains tags, original image record numbers and separate UTF-8
byte offsets/lengths for both languages. It is linked into the executable;
the external CSV files stay unchanged and **uncompressed**.

Lookup uses `std::fs::File` and `std::io::{Seek, SeekFrom, Read}` to seek and
read exactly one scene block, including its options, into a temporary `Vec<u8>`.
The full `csv` crate parses that block with `has_headers(false)`. Maximum block
sizes are 450 English bytes and 413 Portuguese bytes. The file and temporary
block are released before loading the illustration. The builder handles quoted
multiline fields, CRLF and UTF-8 byte positions. **Rebuild the disk after editing
a CSV.** Missing tags such as VAULT do not trigger a sequential scan.

On the same emulated IDE, CSV lookup/read/parse time for CORPSE fell from
11.39 to 6.46 s, and STONE from 11.72 to 6.39 s. BEGINNING increased from 5.26
to 6.36 s; CSV parser construction/execution remains expensive. These timings
exclude image loading and text rendering. Complete first scene changes now
take 7.28 and 8.29 s, superseding the previous RLE build timings above; scrolling
remains 16.7–16.9 ms. Native game tests observe actual std-backed seek/read
calls and verify their offsets and requested lengths for all scenes in both
languages, alongside all image, footer, keyboard and restoration checks.

### RLE validation / Validação RLE

```sh
python3 tools/test_tiny_adventure_rle.py --build build/tiny-adventure-release/game --output build/rle-codec
python3 tools/test_tiny_adventure.py --game build/tiny-adventure-release/game --probe build/tiny-adventure-release/probe --output build/rle-ide --storage hdbdos
```

O teste do codec passou em 95 verificações host e 320 chamadas ao ASM real no
CoCo emulado, incluindo as 16 imagens, limites entre fragmentos, dados inválidos,
truncamentos e guardas de memória. O jogo completo passou em disquete e IDE
HDB-DOS, nos dois idiomas. O teste do navegador verifica também a tela preta
congelando apenas a CPU do emulador durante a publicação; o jogo não tem pausa
artificial.

The codec test passed 95 host checks and 320 calls to the actual 6809 ASM,
covering real images, fragment boundaries, malformed/truncated data and guards.
Full game routes passed under both HDB-DOS floppy and IDE in both languages.
The browser test freezes only the emulator CPU to inspect the short black redraw;
no artificial delay is added to the game.

### Optional DEFLATE validation / Validação DEFLATE opcional

```sh
python3 tools/test_tiny_adventure_deflate.py --disk build/tiny-adventure-deflate/test.dsk --output build/deflate-host
python3 tools/test_tiny_adventure_deflate_coco.py --build build/tiny-adventure-deflate/game --output build/deflate-coco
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
