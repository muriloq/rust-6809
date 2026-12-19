# Tiny Adventure on CoCo / Tiny Adventure no CoCo

Upstream: <https://github.com/emicastro/tiny_adventure>, revision `6ef6be8`.
The clone remains a separate Git repository at `tiny_adventure/`. The story is
loaded from that checkout without modifying its bytes. This directory contains
the CoCo application adaptation and pinned Cargo manifests; dependency source
licenses remain with the copied crates in the build directory.

## Português

Port funcional de **The cave of the Goblins**, usando Rust `std`, o crate
**csv 1.4.0 completo**, `std::fs::File` e `stdin().read_line()` no CoCo 1/2 de
**64 KiB**, Disk BASIC ou HDB-DOS. A ROM fica desmapeada durante a aplicação;
as chamadas de disco e teclado usam os gates já existentes do perfil all-RAM.

```sh
git clone https://github.com/emicastro/tiny_adventure
python3 tools/build_tiny_adventure.py --output build/tiny-adventure-release
python3 tools/test_tiny_adventure.py --game build/tiny-adventure-release/game --probe build/tiny-adventure-release/probe --output build/tiny-adventure-check --storage hdbdos-floppy --publish
```

Se o diretório já foi clonado, omita o primeiro comando. O builder usa o cache
Cargo em `.tools/cargo`; as versões estão fixadas nos arquivos Cargo.lock. O
sysroot all-RAM é criado com heap de 8 KiB se ainda não existir. Compile com a
mesma toolchain fixada do rust-coco; o Rust comum do sistema não gera MC6809.

Monte `build/tiny-adventure-coco.dsk` no drive 0 e execute `RUN"TEST"`.
No Windows: `L:\home\muriloq\rust-6809\build\tiny-adventure-coco.dsk`.
Digite o número da opção e Enter. O arquivo `STORY.CSV` permanece no disco.
O teste separado está em `build/csv-compat-coco.dsk`, também com `RUN"TEST"`.

Adaptações concretas:

- O upstream fixa csv 1.1.6 no lockfile; suas dependências antigas requerem
  `std::sync::Once`, ausente no port. A atualização para 1.4.0 respeita a faixa
  1.x declarada pelo projeto.
- O programa lê uma cena por vez, com buffer CSV de 256 bytes, em vez de manter
  o arquivo inteiro e um HashMap de cópias de todas as strings. Cada mudança
  de cena reabre e percorre o CSV; isso troca velocidade de navegação por RAM.
- A compilação usa Oz, fat LTO e uma unidade de geração. Heap: 8192 bytes.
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
encerra o jogo como no original. EOF também encerra a entrada.

Validação real no XRoar, sem injetar código ou resultados: parser com UTF-8,
`;` dentro de aspas, aspas duplicadas, CRLF, campo multilinha, campo vazio,
UTF-8 inválido e contagem de campos inválida. Dois percursos do jogo chegam à
morte no poço e à opção VAULT. Os transcripts registram a saída do firmware;
o teste confere status zero e restauração de pilha, DP e ROM antes do BASIC.

## English

A working 64 KiB CoCo 1/2 port using real `std`, the full csv 1.4.0 crate,
external `STORY.CSV`, filesystem I/O and line-based keyboard input. Commands
above build the game and a CSV probe, then test and publish both disks. Run
`RUN"TEST"` in drive 0. Choose a number and press Enter.

The original locked csv 1.1.6 requires unsupported synchronization through old
dependencies. The compatible 1.x update uses alloc-only Serde with a 16-bit-safe
preallocation limit. Unused 128-bit inference helpers are deferred with inline
annotations; numeric i128/u128 deserialization is not qualified. The compiler
dispatcher avoids injecting the custom std feature into no_std dependencies.

One scene is streamed at a time with a 256-byte CSV buffer and an 8 KiB heap.
Oz/fat LTO keeps code/data within the returning all-RAM profile. Reopening the
story trades disk navigation time for RAM. Original story health parsing and
the undefined VAULT destination are preserved; EOF exits gracefully.

The actual csv Reader/StringRecord parser passes UTF-8, quoted delimiters,
escaped quotes, CRLF, multiline/empty fields and invalid input cases in XRoar.
Game death and VAULT routes return to BASIC with restored stack, DP and ROM.
Full logs, transcripts, disk/source hashes and build metadata remain under the
selected build and test output directories.
