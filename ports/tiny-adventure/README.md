# Tiny Adventure on CoCo / Tiny Adventure no CoCo

Upstream: <https://github.com/emicastro/tiny_adventure>, revision `6ef6be8`.
The clone remains a separate Git repository at `tiny_adventure/`. The story is
loaded from that checkout without modifying its bytes. This directory contains
the CoCo application adaptation and pinned Cargo manifests; dependency source
licenses remain with the copied crates in the build directory.

## Português

Port funcional de **The cave of the Goblins**, usando Rust `std`, o crate
**csv 1.4.0 completo**, `std::fs::File` e console PMODE 4 de 40 colunas no CoCo 1/2 de
**64 KiB**, Disk BASIC ou HDB-DOS. A ROM fica desmapeada durante a aplicação;
as chamadas de disco e teclado usam os gates já existentes do perfil all-RAM.

```sh
git clone https://github.com/emicastro/tiny_adventure
python3 tools/build_tiny_adventure.py --output build/tiny-adventure-release
python3 tools/test_tiny_adventure.py --game build/tiny-adventure-release/game --probe build/tiny-adventure-release/probe --output build/tiny-adventure-check --storage hdbdos-floppy --publish
```

Se o diretório já foi clonado, omita o primeiro comando. O builder usa o cache
Cargo em `.tools/cargo`; as versões estão fixadas nos arquivos Cargo.lock. O
sysroot all-RAM é criado com heap de 4 KiB se ainda não existir. Compile com a
mesma toolchain fixada do rust-coco; o Rust comum do sistema não gera MC6809.

Monte `build/tiny-adventure-coco.dsk` no drive 0 e execute `RUN"TEST"`.
No Windows: `L:\home\muriloq\rust-6809\build\tiny-adventure-coco.dsk`.
Na abertura, escolha `[1] Português` (ou P) ou `[2] English` (ou E).
O jogo lê `STORYPT.CSV` ou `STORY.CSV`, respectivamente. Ambos estão no disco.
A tradução UTF-8 está em `ports/tiny-adventure/story.pt-BR.csv`; tags e LIFE
são preservados. Os textos, o título e os avisos mudam conforme o idioma.
Pressione o número da opção para avançar imediatamente, sem Enter.
A tela é limpa antes de entrar em PMODE 4. Uma linha em branco segue o título
e separa as opções e o texto da história; as instruções fixas foram removidas.
Texto preto sobre fundo verde claro; setas para cima/baixo percorrem o texto,
Q ou Esc retorna ao BASIC. O arquivo `STORY.CSV` permanece no disco.
O teste separado está em `build/csv-compat-coco.dsk`, também com `RUN"TEST"`.

Adaptações concretas:

- O upstream fixa csv 1.1.6 no lockfile; suas dependências antigas requerem
  `std::sync::Once`, ausente no port. A atualização para 1.4.0 respeita a faixa
  1.x declarada pelo projeto.
- O programa lê uma cena por vez, com buffer CSV de 256 bytes, em vez de manter
  o arquivo inteiro e um HashMap de cópias de todas as strings. Cada mudança
  de cena reabre e percorre o CSV; isso troca velocidade de navegação por RAM.
- A compilação usa Oz, fat LTO e uma unidade de geração. Heap: 4096 bytes; panic compacto retorna status 101 sem formatar diagnóstico.
- O Serde interno é usado com `alloc`, sem exigir módulos de redes, relógio e
  sincronização de `std` que não existem nesse port. Seu limite constante de
  pré-alocação foi adaptado a `usize` de 16 bits.
- Quatro auxiliares de inferência de inteiros de 128 bits recebem `#[inline]`
  para não gerar código inutilizado ao compilar o leitor de strings. Isso não
  altera a leitura dos registros; o teste não qualifica desserialização i128/u128.
- O dispatcher não injeta a feature experimental de `std` em dependências que
  realmente compilam como `no_std`.

A história original contém LIFE não numérico (`fifty`, `-fifty`, `twenty`), que
continua valendo zero, e uma opção para `VAULT` sem cena correspondente, que
encerra o jogo como no original. Q ou Esc encerra a entrada.

Validação real no XRoar, sem injetar código ou resultados: parser com UTF-8,
`;` dentro de aspas, aspas duplicadas, CRLF, campo multilinha, campo vazio,
UTF-8 inválido e contagem de campos inválida. Dois percursos do jogo chegam à
morte no poço e à opção VAULT. O teste do jogo usa pressões/solturas reais na matriz de teclado do XRoar,
confere seleção imediata e fundo verde claro na imagem PMODE 4 e testa opções inválidas;
o teste confere status zero e restauração de pilha, DP e ROM antes do BASIC.

## English

A working 64 KiB CoCo 1/2 port using real `std`, the full csv 1.4.0 crate,
external `STORY.CSV`, filesystem I/O and a PMODE 4/40 graphics console with immediate keyboard choices. Commands
above build the game and a CSV probe, then test and publish both disks. Run
`RUN"TEST"` in drive 0. Choose `[1] Português` (P) or `[2] English` (E).
The game loads `STORYPT.CSV` or the unchanged original `STORY.CSV`. Both files
are on the disk. UTF-8 accents render as single Latin-1 font cells, including
word wrapping. The title and messages follow the selected language.
Press an option number to select immediately, without Enter.
Text is black on a light green background. The framebuffer is cleared before
entering PMODE 4. A blank line follows the title and separates the options
and story text. Persistent instruction lines are omitted.

The original locked csv 1.1.6 requires unsupported synchronization through old
dependencies. The compatible 1.x update uses alloc-only Serde with a 16-bit-safe
preallocation limit. Unused 128-bit inference helpers are deferred with inline
annotations; numeric i128/u128 deserialization is not qualified. The compiler
dispatcher avoids injecting the custom std feature into no_std dependencies.

One scene is streamed at a time with a 256-byte CSV buffer and a 4 KiB heap.
Oz/fat LTO keeps code/data within the returning all-RAM profile. Reopening the
story trades disk navigation time for RAM. Original story health parsing and
the undefined VAULT destination are preserved; Q or Esc exits gracefully.

The actual csv Reader/StringRecord parser passes UTF-8, quoted delimiters,
escaped quotes, CRLF, multiline/empty fields and invalid input cases in XRoar.
Physical keyboard events test immediate choices, light green background, invalid choices and the death/VAULT routes.
The game returns to BASIC with restored stack, DP and ROM.
Up/Down scroll retained wrapped text; Q/Esc quits.
The compact panic handler exits with status 101 without formatting diagnostics.
Full logs, transcripts, disk/source hashes and build metadata remain under the
selected build and test output directories.

### RAM layout / Mapa de RAM

PMODE 4 framebuffer: `$0E00..$25FF`; UI state/cache: `$2600..$29FF`;
application stack grows down from `$37E0` (saved caller stack at `$37F0`);
compiler direct page: `$3F00`; all-RAM code, data and 4096-byte heap: `$4000..$FDFF`.
BASIC/HDB-DOS workspace is preserved, with ROM mapped only for firmware calls.
The game uses `coco-console`'s bank-aware firmware keyboard wrapper for immediate single-key choices. CSV parsing still uses the full `csv` crate.

## PMODE 4 / SG24

`RUN"TEST"` agora abre um menu de vídeo: **1 = PMODE 4/40**, **2 = SG24**.
Depois, escolha o idioma. As duas versões estão no mesmo disco, com os mesmos
arquivos CSV e regras do jogo. O SG24 usa a fonte 3×8 em maiúsculas, incluindo
acentos, em uma janela de 15 colunas; os pontos da fonte são quadrados
(1×4 pixels SG24). O texto completo é preservado: cima/baixo percorre uma linha,
Espaço/direita avança uma página, esquerda volta uma página. Os números escolhem
a opção imediatamente, inclusive quando ela estiver fora da janela visível.

`RUN"TEST"` first offers **1 = PMODE 4/40** or **2 = SG24**, followed by language
selection. Both versions and CSV files share one floppy. SG24 uses the existing
3×8 uppercase font, including Portuguese accents, with square font dots and
15 columns. Up/Down scroll one line; Space/Right advance a page; Left goes back.
Hidden text is retained. The full `csv` parser is used in both versions. Each
mode has its own executable so the 64 KiB machine does not need both renderers
resident in RAM together.

## SG24 image conversion / Conversão de imagens

```sh
python3 -m pip install Pillow numpy
python3 tools/convert_sg24_images.py --source /path/to/images --output build/sg24-images
python3 tools/test_sg24_gallery.py --assets build/sg24-images --output build/sg24-images-check --storage hdbdos-floppy
```

The converter reads PNG files without changing originals. It creates raw
`.sg24` framebuffers, `SCxx.BIN` DECB files, previews, a contact sheet, a ZIP and
`sg24-gallery.dsk`. Mount that separate artwork disk and use `RUN"TEST"`.
Space advances, Left goes back and Q returns to BASIC. The gallery displays
converted artwork; the game disk supplies the two text console modes.

O conversor preserva as proporções na referência 256×192 e codifica 64×192
pixels SG24 (cada pixel equivale a 4×1 pontos VDG). Cada arquivo raw tem
6.144 bytes: 192 linhas de 32 bytes. Cada par horizontal compartilha uma das
oito tintas, além do preto; não existe buffer separado de atributos. Bits
canônicos duplicados permitem mover linhas sem depender da fase vertical do
VDG. O dithering respeita a cor compartilhada e preserva tons neutros. As
cores dos previews RGB são aproximadas; a saída de vídeo composto pode variar.
