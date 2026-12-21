# coco-video

[Português](../../docs/pt-BR/index.md) · [English](../../docs/en/index.md)

PT: Biblioteca `no_std` para o Tandy Color Computer. Consulte os guias bilíngues para contratos, configuração, limitações por plataforma e programas Rust completos.

EN: A `no_std` library for the Tandy Color Computer. See the bilingual guides for contracts, configuration, platform limitations and complete Rust programs.

- [Referência / API](../../docs/en/api.md)
- [Exemplos / Examples](../../docs/en/examples.md)
- [Validação / Validation](../../docs/en/validation.md)

## Capacidades / Capabilities

PT: Consulte `hdb::Machine::capabilities()` ou `os9::Os9Display::probe()`
antes de abrir o vídeo. Com o vídeo aberto, use `VideoMemory::capabilities()`
para consultar os modos, os conjuntos de cores e a troca no VSYNC que a
implementação oferece.

EN: Use `hdb::Machine::capabilities()` or `os9::Os9Display::probe()` before
opening the display. Once open, use `VideoMemory::capabilities()` to query the
modes, color sets and VSYNC presentation that the implementation offers.

## Duas páginas / Double buffering

PT: Em Disk BASIC, `hdb::DoubleBuffer::claim` recebe duas páginas reservadas
pelo programa, alinhadas em 512 bytes e com espaço para o modo ativo. O
empréstimo via `VideoMemory` acessa a página oculta. `present()` troca
as páginas e aplica o conjunto de cores no VSYNC. Use `back_index()` para
selecionar o cache associado à página de desenho. Se o VSYNC não chegar,
`present()` retorna `Error::TimedOut` e preserva a página visível e o conjunto
de cores pendente.

EN: On Disk BASIC, `hdb::DoubleBuffer::claim` takes two application-reserved
pages aligned to 512 bytes and sized for the active mode. `VideoMemory`
accesses the hidden page. `present()` swaps the pages and applies the color
set at VSYNC. `back_index()` identifies the drawing page for per-page caches.
`Error::TimedOut` preserves the visible page and the pending color set.

## Wobblemode

`wobble::WobbleDisplay` drives a 144-line Wobblemode scene and a 48-line
PMODE4 footer on an NTSC CoCo 1/2 with the Disk BASIC memory layout. Reserve
the fixed buffers described by `WobbleDisplay::claim()`. The application
assembles `asm/wobble_console.S` with `coco-console/asm/pmode4_40.inc` on the
include path. The Goblin port demonstrates linking the optional
`coco-runtime/asm/audio` mixer and generating its score.
