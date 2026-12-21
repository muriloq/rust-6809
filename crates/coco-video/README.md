# coco-video

[Português](../../docs/pt-BR/index.md) · [English](../../docs/en/index.md)

PT: Biblioteca `no_std` para o Tandy Color Computer. Consulte os guias bilíngues para contratos, configuração, limitações por plataforma e programas Rust completos.

EN: A `no_std` library for the Tandy Color Computer. See the bilingual guides for contracts, configuration, platform limitations and complete Rust programs.

- [Referência / API](../../docs/en/api.md)
- [Exemplos / Examples](../../docs/en/examples.md)
- [Validação / Validation](../../docs/en/validation.md)

## Duas páginas / Double buffering

PT: Em Disk BASIC, `hdb::DoubleBuffer::claim` recebe duas páginas reservadas
pelo programa, alinhadas em 512 bytes e com espaço para o modo ativo. O
empréstimo via `VideoMemory` acessa a página oculta. `present()` troca
as páginas e aplica o conjunto de cores no VSYNC. Use `back_index()` para
selecionar o cache associado à página de desenho. Em timeout, a página
visível e o conjunto de cores pendente são preservados.

EN: On Disk BASIC, `hdb::DoubleBuffer::claim` takes two application-reserved
pages aligned to 512 bytes and sized for the active mode. `VideoMemory`
accesses the hidden page. `present()` swaps the pages and applies the color
set at VSYNC. `back_index()` identifies the drawing page for per-page caches.
A timeout preserves the visible page and the pending color set.
